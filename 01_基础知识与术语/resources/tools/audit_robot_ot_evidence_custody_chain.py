#!/usr/bin/env python3
"""Offline hash-linked chain-of-custody ledger auditor for Robot OT evidence."""
from __future__ import annotations
import argparse, hashlib, json, os, re, stat, sys
from datetime import datetime
from pathlib import Path
from typing import Any

TASK_ID = "56.182"
SCHEMA_VERSION = "1.0"
DECISION = "CUSTODY_CHAIN_LINKED_EXTERNAL_PROOFS_NOT_REVALIDATED"
MAX_INPUT_BYTES = 16 * 1024 * 1024
SHA = re.compile(r"^[0-9a-f]{64}$")
ZERO = "0" * 64
ORDER = {"COLLECTED":1,"PACKAGED":2,"SIGNED":3,"TIMESTAMPED":4,
         "TRANSPARENCY_LOGGED":4,"TRANSFERRED":5,"RECEIVED":6,
         "VERIFIED":7,"STORED_IMMUTABLE":8,"READBACK_VERIFIED":9,
         "ACCESSED":10,"RETENTION_REVIEWED":11,"RELEASED":12}

class CustodyError(ValueError):
    pass

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CustodyError("duplicate JSON key: " + key)
        result[key] = value
    return result

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def is_sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None

def parse_time(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None and dt.utcoffset() is not None else None
    except ValueError:
        return None

def read_regular(path):
    try:
        meta = path.lstat()
    except OSError as exc:
        raise CustodyError("cannot stat input: " + str(exc)) from exc
    if stat.S_ISLNK(meta.st_mode) or not stat.S_ISREG(meta.st_mode):
        raise CustodyError("input must be a non-symlink regular file")
    if meta.st_size > MAX_INPUT_BYTES:
        raise CustodyError("input exceeds 16 MiB")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        data = stream.read(MAX_INPUT_BYTES + 1)
        after = os.fstat(stream.fileno())
    signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if signature(before) != signature(after) or len(data) != before.st_size:
        raise CustodyError("input changed while being read")
    if len(data) > MAX_INPUT_BYTES:
        raise CustodyError("input exceeds 16 MiB")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique_pairs)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise CustodyError("invalid UTF-8 JSON: " + str(exc)) from exc

def write_new(path, data):
    path = path.absolute()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                 getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if os.name == "posix":
        os.chmod(path, 0o600)
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)

def header(ledger):
    return {k: ledger.get(k) for k in (
        "schema_version","ledger_id","created_at","manifest_sha256",
        "key_lifecycle_sha256","timestamp_assertions_sha256","storage_assertions_sha256")}

def seal_ledger(draft):
    ledger = json.loads(json.dumps(draft))
    if ledger.get("schema_version") != SCHEMA_VERSION:
        raise CustodyError("schema_version must be 1.0")
    for field in ("ledger_id","created_at"):
        if not isinstance(ledger.get(field), str) or not ledger[field]:
            raise CustodyError(field + " is required")
    if not is_sha(ledger.get("manifest_sha256")):
        raise CustodyError("manifest_sha256 must be lowercase SHA-256")
    for field in ("key_lifecycle","timestamp_assertions","storage_assertions","events","external_anchors"):
        if not isinstance(ledger.get(field), list):
            raise CustodyError(field + " must be an array")
    for field in ("key_lifecycle","timestamp_assertions","storage_assertions"):
        ledger[field + "_sha256"] = digest(ledger[field])
    ledger["header_sha256"] = digest(header(ledger))
    previous = ledger["header_sha256"]
    for seq, event in enumerate(ledger["events"], 1):
        if not isinstance(event, dict):
            raise CustodyError("every event must be an object")
        event["sequence"] = seq
        event["previous_event_sha256"] = previous
        event.pop("event_sha256", None)
        event["event_sha256"] = digest({k:v for k,v in event.items() if k != "event_sha256"})
        previous = event["event_sha256"]
    ledger["ledger_head_sha256"] = previous
    return ledger

def validate_keys(records, add):
    states, facts, times = {}, {}, {}
    transitions = {
        "CREATED": (None,"PRE_OPERATIONAL"),
        "ACTIVATED": ("PRE_OPERATIONAL","ACTIVE"),
        "SUSPENDED": ("ACTIVE","SUSPENDED"),
        "RESUMED": ("SUSPENDED","ACTIVE"),
        "RETIRED": (("ACTIVE","SUSPENDED"),"DEACTIVATED"),
        "REVOKED": (("ACTIVE","SUSPENDED","DEACTIVATED","COMPROMISED"),"REVOKED"),
        "COMPROMISED": (("ACTIVE","SUSPENDED","DEACTIVATED"),"COMPROMISED"),
        "DESTROYED": (("DEACTIVATED","REVOKED","COMPROMISED"),"DESTROYED")}
    for n, record in enumerate(records, 1):
        if not isinstance(record, dict):
            add("KEY_RECORD", f"key record {n} must be an object"); continue
        key_id, signer, alg, fp, action = (record.get(k) for k in
            ("key_id","signer_id","algorithm","spki_sha256","action"))
        dt = parse_time(record.get("occurred_at"))
        if not all(isinstance(x,str) and x for x in (key_id,signer,alg,action)):
            add("KEY_FIELDS", f"key record {n} lacks identity/action fields"); continue
        if not is_sha(fp):
            add("KEY_FINGERPRINT", f"key {key_id} requires SPKI SHA-256")
        if dt is None:
            add("KEY_TIME", f"key {key_id} time must include timezone")
        elif key_id in times and dt < times[key_id]:
            add("KEY_TIME_ORDER", f"key {key_id} lifecycle times are not monotonic")
        if dt is not None: times[key_id] = dt
        if key_id in facts and facts[key_id] != (signer,alg,fp):
            add("KEY_IDENTITY_DRIFT", f"key {key_id} identity/fingerprint changed")
        facts[key_id] = (signer,alg,fp)
        if action not in transitions:
            add("KEY_ACTION", f"unsupported action {action}"); continue
        expected, new = transitions[action]
        old = states.get(key_id)
        allowed = old == expected if isinstance(expected,str) or expected is None else old in expected
        if not allowed:
            add("KEY_STATE_TRANSITION", f"key {key_id}: {action} invalid from {old or 'ABSENT'}")
        else:
            states[key_id] = new
        if action == "RETIRED" and record.get("successor_key_id") == key_id:
            add("KEY_ROTATION", f"key {key_id} cannot be its own successor")
    return facts

def key_active_at(records, key_id, when):
    state = None
    history = [r for r in records if isinstance(r,dict) and r.get("key_id") == key_id]
    history.sort(key=lambda r: parse_time(r.get("occurred_at")) or when)
    mapped = {"CREATED":"PRE_OPERATIONAL","ACTIVATED":"ACTIVE","SUSPENDED":"SUSPENDED",
              "RESUMED":"ACTIVE","RETIRED":"DEACTIVATED","REVOKED":"REVOKED",
              "COMPROMISED":"COMPROMISED","DESTROYED":"DESTROYED"}
    for record in history:
        at = parse_time(record.get("occurred_at"))
        if at is None or at > when: break
        state = mapped.get(record.get("action"),state)
    return state == "ACTIVE"

def validate_ledger(ledger, require_complete=False):
    errors, warnings = [], []
    def add(code, message, severity="error"):
        (errors if severity == "error" else warnings).append({"code":code,"message":message})
    if not isinstance(ledger,dict):
        add("ROOT_TYPE","ledger root must be an object")
        return report({},errors,warnings,False,require_complete)
    if ledger.get("schema_version") != SCHEMA_VERSION: add("SCHEMA_VERSION","schema_version must be 1.0")
    if not isinstance(ledger.get("ledger_id"),str) or not ledger.get("ledger_id"): add("LEDGER_ID","ledger_id is required")
    if not is_sha(ledger.get("manifest_sha256")): add("MANIFEST_DIGEST","manifest_sha256 must be SHA-256")
    arrays = ("key_lifecycle","timestamp_assertions","storage_assertions","events","external_anchors")
    for f in arrays:
        if not isinstance(ledger.get(f),list): add("ARRAY_REQUIRED",f + " must be an array")
    if errors: return report(ledger,errors,warnings,False,require_complete)
    for field in ("key_lifecycle","timestamp_assertions","storage_assertions"):
        if ledger.get(field + "_sha256") != digest(ledger[field]):
            add("LEDGER_SECTION_DIGEST",field + " digest mismatch")
    head_hash = digest(header(ledger))
    if ledger.get("header_sha256") != head_hash: add("HEADER_DIGEST","header digest mismatch")
    previous, prev_time, prev_stage = head_hash, None, 0
    types, ids = [], set()
    signed_envelope = None
    transfers, receipts = {}, {}
    timestamp_map = {x.get("assertion_id"):x for x in ledger["timestamp_assertions"] if isinstance(x,dict)}
    storage_map = {x.get("assertion_id"):x for x in ledger["storage_assertions"] if isinstance(x,dict)}
    for seq,event in enumerate(ledger["events"],1):
        if not isinstance(event,dict): add("EVENT_TYPE",f"event {seq} must be an object"); continue
        eid, etype = event.get("event_id"), event.get("event_type")
        if not isinstance(eid,str) or not eid: add("EVENT_ID",f"event {seq} has no ID")
        elif eid in ids: add("DUPLICATE_EVENT_ID","duplicate event ID " + eid)
        else: ids.add(eid)
        if etype not in ORDER: add("EVENT_TYPE",f"event {seq} has unsupported type"); continue
        types.append(etype)
        if event.get("sequence") != seq: add("SEQUENCE",f"event {seq} sequence mismatch")
        if event.get("previous_event_sha256") != previous: add("PREVIOUS_HASH",f"event {seq} previous hash mismatch")
        current = digest({k:v for k,v in event.items() if k != "event_sha256"})
        if event.get("event_sha256") != current: add("EVENT_HASH",f"event {seq} hash mismatch")
        previous = current
        if event.get("manifest_sha256") != ledger.get("manifest_sha256"): add("EVENT_MANIFEST",f"event {seq} manifest digest mismatch")
        dt = parse_time(event.get("occurred_at"))
        if dt is None: add("EVENT_TIME",f"event {seq} time needs timezone")
        elif prev_time is not None and dt < prev_time: add("TIME_ORDER",f"event {seq} time is not monotonic")
        if dt is not None: prev_time = dt
        stage = ORDER[etype]
        if stage < prev_stage: add("EVENT_ORDER",f"event {seq} violates lifecycle order")
        prev_stage = max(prev_stage,stage)
        if not event.get("actor_id"): add("ACTOR_REQUIRED",f"event {seq} actor_id required")
        if not event.get("actor_role"): add("ROLE_REQUIRED",f"event {seq} actor_role required")
        details = event.get("details",{})
        if not isinstance(details,dict): add("EVENT_DETAILS",f"event {seq} details must be object"); details={}
        if etype == "SIGNED":
            if not details.get("key_id") or not details.get("signer_id") or not is_sha(details.get("envelope_sha256")):
                add("SIGNATURE_BINDING","SIGNED requires key_id, signer_id and envelope_sha256")
            else: signed_envelope = details["envelope_sha256"]
        if etype in ("TIMESTAMPED","TRANSPARENCY_LOGGED"):
            assertion = timestamp_map.get(details.get("assertion_id"))
            if assertion is None: add("TIMESTAMP_ASSERTION_MISSING",etype + " references unknown assertion")
            elif assertion.get("target_kind") != "DSSE_ENVELOPE" or assertion.get("target_sha256") != signed_envelope:
                add("TIMESTAMP_TARGET","timestamp must bind the exact signed DSSE envelope")
        if etype == "TRANSFERRED":
            tid = details.get("transfer_id")
            if not all(details.get(k) for k in ("transfer_id","from_actor","to_actor","channel")):
                add("TRANSFER_FIELDS","TRANSFERRED requires transfer_id/from/to/channel")
            if not is_sha(details.get("payload_sha256")): add("TRANSFER_DIGEST","TRANSFERRED requires payload SHA-256")
            if tid in transfers: add("DUPLICATE_TRANSFER","duplicate transfer ID")
            if tid: transfers[tid] = details
        if etype == "RECEIVED":
            tid = details.get("transfer_id")
            if not tid: add("RECEIPT_FIELDS","RECEIVED requires transfer_id")
            elif tid in receipts: add("DUPLICATE_RECEIPT","duplicate receipt")
            else: receipts[tid] = details
        if etype == "VERIFIED":
            if details.get("verification_status") != "VERIFIED_EXTERNALLY": add("VERIFICATION_ASSERTION","VERIFIED needs external verifier assertion")
            if not is_sha(details.get("trust_policy_sha256")): add("TRUST_POLICY_DIGEST","trust policy digest required")
            if not is_sha(details.get("verification_report_sha256")): add("VERIFICATION_REPORT_DIGEST","verification report digest required")
        if etype == "STORED_IMMUTABLE":
            a = storage_map.get(details.get("storage_assertion_id"))
            if a is None: add("STORAGE_ASSERTION_MISSING","unknown storage assertion")
            elif a.get("object_sha256") != details.get("object_sha256"): add("STORAGE_TARGET","stored digest differs from storage record")
        if etype == "READBACK_VERIFIED":
            a = storage_map.get(details.get("storage_assertion_id"))
            if a is None or a.get("object_sha256") != details.get("readback_sha256"):
                add("READBACK_DIGEST","read-back SHA-256 must match object SHA-256")
    if ledger.get("ledger_head_sha256") != previous: add("HEAD_DIGEST","ledger head digest mismatch")
    if parse_time(ledger.get("created_at")) is None: add("CREATED_AT","created_at must include timezone")
    for tid, transfer in transfers.items():
        receipt = receipts.get(tid)
        if receipt is None: add("TRANSFER_UNACKNOWLEDGED","transfer " + str(tid) + " has no receipt")
        elif receipt.get("payload_sha256") != transfer.get("payload_sha256") or receipt.get("receiver") != transfer.get("to_actor") or receipt.get("accepted") is not True:
            add("TRANSFER_RECEIPT_MISMATCH","receipt does not match transfer " + str(tid))
    for tid in receipts:
        if tid not in transfers: add("ORPHAN_RECEIPT","receipt references unknown transfer " + str(tid))

    key_facts = validate_keys(ledger["key_lifecycle"],add)
    signed = next((e for e in ledger["events"] if isinstance(e,dict) and e.get("event_type")=="SIGNED"),None)
    if signed:
        d = signed.get("details",{})
        kid, sid = d.get("key_id"), d.get("signer_id")
        if kid not in key_facts: add("SIGNING_KEY_UNKNOWN","SIGNED key missing from lifecycle records")
        elif key_facts[kid][0] != sid: add("SIGNER_ID_MISMATCH","signer ID differs from lifecycle record")
        elif parse_time(signed.get("occurred_at")) and not key_active_at(ledger["key_lifecycle"],kid,parse_time(signed["occurred_at"])):
            add("SIGNING_KEY_NOT_ACTIVE","signing key was not ACTIVE at signing time")

    for a in ledger["timestamp_assertions"]:
        if not isinstance(a,dict): add("TIMESTAMP_RECORD","timestamp assertion must be object"); continue
        kind = a.get("kind")
        if not a.get("assertion_id") or kind not in ("RFC3161","REKOR_V1","REKOR_V2"): add("TIMESTAMP_RECORD","invalid timestamp assertion ID/kind")
        if a.get("target_kind") != "DSSE_ENVELOPE" or not is_sha(a.get("target_sha256")): add("TIMESTAMP_BINDING","timestamp target must be DSSE envelope SHA-256")
        if parse_time(a.get("asserted_time")) is None: add("TIMESTAMP_TIME","asserted_time must include timezone")
        if not is_sha(a.get("proof_sha256")) or not is_sha(a.get("verification_report_sha256")): add("TIMESTAMP_PROOF_DIGEST","proof and report SHA-256 required")
        if a.get("verification_status") != "VERIFIED_EXTERNALLY": add("TIMESTAMP_NOT_VERIFIED","timestamp has no external verification claim","warning")
        d = a.get("details",{})
        if not isinstance(d,dict): add("TIMESTAMP_DETAILS","timestamp details must be object"); continue
        if kind == "RFC3161":
            for f in ("tsa_certificate_sha256","policy_oid","nonce_present","signature_verified","certificate_path_verified","revocation_checked"):
                if f not in d: add("RFC3161_FIELD","RFC3161 missing " + f)
            if not isinstance(d.get("nonce_present"), bool):
                add("RFC3161_NONCE_FLAG","RFC3161 nonce_present must be boolean")
            elif d.get("nonce_present") is True and d.get("nonce_verified") is not True:
                add("RFC3161_CHECK","RFC3161 nonce was requested but not verified")
            for f in ("signature_verified","certificate_path_verified","revocation_checked"):
                if d.get(f) is not True: add("RFC3161_CHECK","RFC3161 check not asserted true: " + f)
            if not is_sha(d.get("tsa_certificate_sha256")): add("RFC3161_CERT","TSA certificate SHA-256 required")
        if kind in ("REKOR_V1","REKOR_V2"):
            for f in ("log_id","log_index","inclusion_proof_sha256","checkpoint_sha256","checkpoint_signature_verified","consistency_verified","consistency_proof_sha256","witness_id","witness_proof_sha256"):
                if f not in d: add("REKOR_FIELD","Rekor missing " + f)
            if not isinstance(d.get("log_index"),int) or d.get("log_index",-1)<0: add("REKOR_INDEX","Rekor log_index must be non-negative integer")
            for f in ("checkpoint_signature_verified","consistency_verified"):
                if d.get(f) is not True: add("REKOR_CHECK","Rekor check not asserted true: " + f)
            for f in ("inclusion_proof_sha256","checkpoint_sha256","consistency_proof_sha256","witness_proof_sha256"):
                if not is_sha(d.get(f)): add("REKOR_DIGEST","Rekor requires SHA-256 " + f)
            if kind == "REKOR_V1": add("REKOR_V1_CLOCK","Rekor v1 integratedTime is not an independent TSA timestamp; retain separate RFC 3161 proof","warning")

    for a in ledger["storage_assertions"]:
        if not isinstance(a,dict): add("STORAGE_RECORD","storage assertion must be object"); continue
        provider = a.get("provider")
        if provider not in ("AWS_S3","AZURE_BLOB"): add("STORAGE_PROVIDER","provider must be AWS_S3 or AZURE_BLOB")
        for f in ("object_version_id","retention_mode","scope","independent_admin_domain"):
            if not isinstance(a.get(f),str) or not a[f]: add("STORAGE_FIELD","storage assertion requires " + f)
        if not is_sha(a.get("object_sha256")): add("STORAGE_DIGEST","object SHA-256 required")
        if a.get("readback_sha256") != a.get("object_sha256"): add("STORAGE_READBACK","readback hash must equal object hash")
        if provider == "AWS_S3":
            if parse_time(a.get("retain_until")) is None: add("STORAGE_RETENTION_TIME","AWS S3 retain_until needs timezone")
            if a.get("retention_mode") not in ("GOVERNANCE","COMPLIANCE"):
                add("S3_RETENTION_MODE","S3 mode must be GOVERNANCE or COMPLIANCE")
        if provider == "AZURE_BLOB":
            mode = a.get("retention_mode")
            if mode == "TIME_BASED":
                if parse_time(a.get("retain_until")) is None: add("STORAGE_RETENTION_TIME","Azure time-based retain_until needs timezone")
            elif mode == "LEGAL_HOLD":
                if a.get("legal_hold") is not True: add("AZURE_LEGAL_HOLD","Azure LEGAL_HOLD mode requires legal_hold=true")
            else:
                add("AZURE_RETENTION_MODE","Azure mode must be TIME_BASED or LEGAL_HOLD")
            if a.get("scope") == "VERSION" and a.get("versioning_enabled") is not True: add("AZURE_VERSIONING","Azure version-level WORM requires versioning")
        for f in ("overwrite_denied","delete_denied","bypass_permissions_reviewed"):
            if a.get(f) is not True: add("STORAGE_NEGATIVE_TEST","storage assertion requires " + f)
        if not is_sha(a.get("audit_log_sha256")) or not is_sha(a.get("verification_report_sha256")):
            add("STORAGE_AUDIT_DIGEST","audit and verification report SHA-256 required")
        if a.get("verification_status") != "VERIFIED_EXTERNALLY": add("STORAGE_NOT_VERIFIED","WORM status not externally verified","warning")

    if require_complete:
        for assertion in ledger["timestamp_assertions"]:
            if isinstance(assertion,dict) and assertion.get("verification_status") != "VERIFIED_EXTERNALLY":
                add("COMPLETE_TIMESTAMP_NOT_VERIFIED","--require-complete requires external verification for each timestamp/transparency assertion")
        for assertion in ledger["storage_assertions"]:
            if isinstance(assertion,dict) and assertion.get("verification_status") != "VERIFIED_EXTERNALLY":
                add("COMPLETE_STORAGE_NOT_VERIFIED","--require-complete requires external verification for each WORM storage assertion")
    matched_anchor = any(isinstance(a,dict) and a.get("anchored_head_sha256")==previous and
                         a.get("verification_status")=="VERIFIED_EXTERNALLY" and is_sha(a.get("proof_sha256"))
                         for a in ledger["external_anchors"])
    if not ledger["external_anchors"]: add("EXTERNAL_ANCHOR_MISSING","no external chain-head anchor registered","warning")
    if require_complete:
        for etype in ("COLLECTED","PACKAGED","SIGNED","TRANSFERRED","RECEIVED","VERIFIED","STORED_IMMUTABLE","READBACK_VERIFIED"):
            if etype not in types: add("LIFECYCLE_INCOMPLETE","missing lifecycle event " + etype)
        if not ({"TIMESTAMPED","TRANSPARENCY_LOGGED"} & set(types)): add("TIME_PROOF_MISSING","requires TIMESTAMPED or TRANSPARENCY_LOGGED")
        if not matched_anchor: add("ANCHOR_NOT_VERIFIED","requires externally verified detached anchor matching ledger head")
        if "SIGNED" in types and not ledger["key_lifecycle"]: add("KEY_LIFECYCLE_MISSING","key lifecycle records required")
        if "STORED_IMMUTABLE" in types and not ledger["storage_assertions"]: add("WORM_RECORD_MISSING","storage assertions required")
    warnings.append({"code":"HASH_CHAIN_LIMIT","message":"A local hash chain can be wholly rewritten by an actor who can replace the ledger; anchor the head in an independent trust domain."})
    warnings.append({"code":"EXTERNAL_PROOFS_NOT_REVALIDATED","message":"The tool checks evidence linkage and declared status fields only; it does not cryptographically verify RFC 3161, Rekor, signer identity, or cloud WORM state."})
    if require_complete and not errors:
        warnings.append({"code":"COMPLETE_IS_NOT_RELEASE","message":"A complete ledger is not a safety case, legal determination, physical validation, or production release authorization."})
    return report(ledger,errors,warnings,not errors,require_complete)

def report(ledger,errors,warnings,ok,complete):
    events = ledger.get("events",[]) if isinstance(ledger.get("events",[]),list) else []
    return {"task_id":TASK_ID,"schema_version":SCHEMA_VERSION,"decision":DECISION,
            "ledger_id":ledger.get("ledger_id"),"manifest_sha256":ledger.get("manifest_sha256"),
            "event_count":len(events),"ledger_head_sha256":ledger.get("ledger_head_sha256"),
            "chain_integrity":"PASS" if ok else "FAIL",
            "lifecycle_mode":"COMPLETE_REQUESTED" if complete else "PARTIAL_ALLOWED",
            "cryptographic_timestamp_verified_by_tool":False,"rekor_proof_verified_by_tool":False,
            "provider_worm_state_verified_by_tool":False,"signer_legal_identity_verified_by_tool":False,
            "production_release_authorized":False,"errors":errors,"warnings":warnings}

def main(argv=None):
    parser = argparse.ArgumentParser(description="Seal and audit Robot OT evidence custody ledgers")
    sub = parser.add_subparsers(dest="command",required=True)
    p = sub.add_parser("seal"); p.add_argument("--input",required=True,type=Path); p.add_argument("--output",required=True,type=Path)
    p = sub.add_parser("verify"); p.add_argument("--input",required=True,type=Path); p.add_argument("--output",type=Path); p.add_argument("--require-complete",action="store_true")
    args = parser.parse_args(argv)
    try:
        ledger = read_regular(args.input)
        if not isinstance(ledger,dict): raise CustodyError("ledger root must be object")
        if args.command == "seal":
            sealed = seal_ledger(ledger)
            write_new(args.output,canonical(sealed)+b"\n")
            print(json.dumps({"status":"SEALED","ledger_head_sha256":sealed["ledger_head_sha256"],"event_count":len(sealed["events"])}))
            return 0
        result = validate_ledger(ledger,args.require_complete)
        rendered = json.dumps(result,ensure_ascii=False,indent=2)+"\n"
        if args.output: write_new(args.output,rendered.encode("utf-8"))
        else: sys.stdout.write(rendered)
        return 0 if result["chain_integrity"] == "PASS" else 2
    except (CustodyError,OSError) as exc:
        print("error: " + str(exc),file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations
import hashlib
import unittest
from audit_robot_ot_evidence_custody_chain import CustodyError, seal_ledger, validate_ledger

def sha(s): return hashlib.sha256(s.encode()).hexdigest()

def draft():
    manifest, envelope = sha("manifest"), sha("dsse")
    transfer_hash = sha("transfer")
    key = {"key_id":"key-1","signer_id":"alice","algorithm":"Ed25519","spki_sha256":sha("pub"),
           "action":"CREATED","occurred_at":"2026-12-09T09:00:00Z","event_ref":"key-event-1"}
    active = dict(key,action="ACTIVATED",occurred_at="2026-12-09T09:01:00Z")
    tsa = {"assertion_id":"tsa-1","kind":"RFC3161","target_kind":"DSSE_ENVELOPE",
           "target_sha256":envelope,"asserted_time":"2026-12-09T09:03:00Z",
           "verification_status":"VERIFIED_EXTERNALLY","proof_sha256":sha("tsr"),
           "verification_report_sha256":sha("tsa-report"),
           "details":{"tsa_certificate_sha256":sha("cert"),"policy_oid":"1.2.3",
             "nonce_present":True,"nonce_verified":True,"signature_verified":True,
             "certificate_path_verified":True,"revocation_checked":True}}
    worm = {"assertion_id":"worm-1","provider":"AWS_S3","object_version_id":"version-1",
            "object_sha256":manifest,"readback_sha256":manifest,"retention_mode":"COMPLIANCE",
            "scope":"OBJECT_VERSION","retain_until":"2030-12-09T00:00:00Z","legal_hold":False,
            "overwrite_denied":True,"delete_denied":True,"bypass_permissions_reviewed":True,
            "audit_log_sha256":sha("audit"),"independent_admin_domain":"security-account",
            "verification_status":"VERIFIED_EXTERNALLY","verification_report_sha256":sha("worm-report")}
    def ev(i,t,when,details=None,actor="alice",role="evidence-owner"):
        return {"event_id":"e"+str(i),"event_type":t,"occurred_at":when,"actor_id":actor,
                "actor_role":role,"manifest_sha256":manifest,"details":details or {}}
    events = [
      ev(1,"COLLECTED","2026-12-09T09:00:10Z"),
      ev(2,"PACKAGED","2026-12-09T09:01:10Z"),
      ev(3,"SIGNED","2026-12-09T09:02:00Z",{"key_id":"key-1","signer_id":"alice","envelope_sha256":envelope}),
      ev(4,"TIMESTAMPED","2026-12-09T09:03:10Z",{"assertion_id":"tsa-1"}),
      ev(5,"TRANSFERRED","2026-12-09T09:04:00Z",{"transfer_id":"tx-1","from_actor":"alice",
         "to_actor":"bob","channel":"controlled-share","payload_sha256":transfer_hash}),
      ev(6,"RECEIVED","2026-12-09T09:05:00Z",{"transfer_id":"tx-1","receiver":"bob",
         "payload_sha256":transfer_hash,"accepted":True},"bob","independent-reviewer"),
      ev(7,"VERIFIED","2026-12-09T09:06:00Z",{"verification_status":"VERIFIED_EXTERNALLY",
         "trust_policy_sha256":sha("policy"),"verification_report_sha256":sha("verify-report")},"bob","independent-reviewer"),
      ev(8,"STORED_IMMUTABLE","2026-12-09T09:07:00Z",{"storage_assertion_id":"worm-1",
         "object_sha256":manifest},"storage-admin","storage-operator"),
      ev(9,"READBACK_VERIFIED","2026-12-09T09:08:00Z",{"storage_assertion_id":"worm-1",
         "readback_sha256":manifest},"bob","independent-reviewer")]
    return {"schema_version":"1.0","ledger_id":"ledger-56.182-001","created_at":"2026-12-09T09:00:00Z",
            "manifest_sha256":manifest,"key_lifecycle":[key,active],"timestamp_assertions":[tsa],
            "storage_assertions":[worm],"events":events,
            "external_anchors":[{"anchor_kind":"RFC3161","anchored_head_sha256":"0"*64,
              "proof_sha256":sha("anchor"),"verification_status":"VERIFIED_EXTERNALLY"}]}

def sealed():
    value = seal_ledger(draft())
    value["external_anchors"][0]["anchored_head_sha256"] = value["ledger_head_sha256"]
    return seal_ledger(value)

class CustodyChainTests(unittest.TestCase):
    def test_complete_chain_passes_and_never_grants_release(self):
        r=validate_ledger(sealed(),True)
        self.assertEqual(r["chain_integrity"],"PASS",r["errors"])
        self.assertFalse(r["production_release_authorized"])
        self.assertFalse(r["cryptographic_timestamp_verified_by_tool"])
        self.assertFalse(r["provider_worm_state_verified_by_tool"])
    def test_event_tampering_detected(self):
        x=sealed(); x["events"][0]["actor_id"]="attacker"
        self.assertIn("EVENT_HASH",{e["code"] for e in validate_ledger(x)["errors"]})
    def test_previous_hash_tampering_detected(self):
        x=sealed(); x["events"][1]["previous_event_sha256"]="1"*64
        self.assertIn("PREVIOUS_HASH",{e["code"] for e in validate_ledger(x)["errors"]})
    def test_header_tampering_detected(self):
        x=sealed(); x["ledger_id"]="changed"
        self.assertIn("HEADER_DIGEST",{e["code"] for e in validate_ledger(x)["errors"]})
    def test_key_section_tampering_detected(self):
        x=sealed(); x["key_lifecycle"][0]["signer_id"]="mallory"
        self.assertIn("LEDGER_SECTION_DIGEST",{e["code"] for e in validate_ledger(x)["errors"]})
    def test_duplicate_event_id_detected(self):
        x=draft(); x["events"][1]["event_id"]="e1"
        self.assertIn("DUPLICATE_EVENT_ID",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_event_time_must_be_monotonic(self):
        x=draft(); x["events"][4]["occurred_at"]="2026-12-09T08:59:00Z"
        self.assertIn("TIME_ORDER",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_event_time_must_have_timezone(self):
        x=draft(); x["events"][0]["occurred_at"]="2026-12-09T09:00:10"
        self.assertIn("EVENT_TIME",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_transfer_receipt_digest_must_match(self):
        x=draft(); x["events"][5]["details"]["payload_sha256"]=sha("different")
        self.assertIn("TRANSFER_RECEIPT_MISMATCH",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_timestamp_must_bind_exact_envelope(self):
        x=draft(); x["timestamp_assertions"][0]["target_sha256"]=sha("wrong")
        self.assertIn("TIMESTAMP_TARGET",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_rfc3161_claim_requires_nonce_and_certificate_checks(self):
        x=draft(); x["timestamp_assertions"][0]["details"]["nonce_verified"]=False
        self.assertIn("RFC3161_CHECK",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_rfc3161_nonce_is_optional_when_request_did_not_include_it(self):
        x=draft(); d=x["timestamp_assertions"][0]["details"]
        d["nonce_present"]=False
        d.pop("nonce_verified")
        errors=validate_ledger(seal_ledger(x))["errors"]
        self.assertNotIn("RFC3161_CHECK",{e["code"] for e in errors})
    def test_rekor_requires_consistency_proof_digest(self):
        x=draft(); a=x["timestamp_assertions"][0]
        a.update({"kind":"REKOR_V1","details":{"log_id":"log-1","log_index":2,
          "inclusion_proof_sha256":sha("proof"),"checkpoint_sha256":sha("checkpoint"),
          "checkpoint_signature_verified":True,"consistency_verified":True,
          "witness_id":"witness","witness_proof_sha256":sha("witness-proof")}})
        self.assertIn("REKOR_FIELD",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_rekor_v1_integrated_time_is_not_tsa_time(self):
        x=draft(); a=x["timestamp_assertions"][0]
        a.update({"kind":"REKOR_V1","details":{"log_id":"log-1","log_index":2,
          "inclusion_proof_sha256":sha("proof"),"checkpoint_sha256":sha("checkpoint"),
          "checkpoint_signature_verified":True,"consistency_verified":True,
          "consistency_proof_sha256":sha("consistency-proof"),
          "witness_id":"witness","witness_proof_sha256":sha("witness-proof")}})
        self.assertIn("REKOR_V1_CLOCK",{w["code"] for w in validate_ledger(seal_ledger(x))["warnings"]})
    def test_key_cannot_be_activated_without_creation(self):
        x=draft(); x["key_lifecycle"]=[x["key_lifecycle"][1]]
        self.assertIn("KEY_STATE_TRANSITION",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_key_must_be_active_at_signing(self):
        x=draft(); x["key_lifecycle"].append(dict(x["key_lifecycle"][1],action="REVOKED",
            occurred_at="2026-12-09T09:01:30Z"))
        self.assertIn("SIGNING_KEY_NOT_ACTIVE",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_storage_readback_must_match(self):
        x=draft(); x["storage_assertions"][0]["readback_sha256"]=sha("bad")
        self.assertIn("STORAGE_READBACK",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_azure_legal_hold_can_be_indefinite_without_retain_until(self):
        x=draft(); a=x["storage_assertions"][0]
        a.update({"provider":"AZURE_BLOB","retention_mode":"LEGAL_HOLD",
                  "scope":"CONTAINER","legal_hold":True})
        a.pop("retain_until")
        errors=validate_ledger(seal_ledger(x))["errors"]
        self.assertNotIn("STORAGE_RETENTION_TIME",{e["code"] for e in errors})
        self.assertNotIn("AZURE_LEGAL_HOLD",{e["code"] for e in errors})
    def test_azure_time_based_retention_requires_retain_until(self):
        x=draft(); a=x["storage_assertions"][0]
        a.update({"provider":"AZURE_BLOB","retention_mode":"TIME_BASED","scope":"CONTAINER"})
        a.pop("retain_until")
        self.assertIn("STORAGE_RETENTION_TIME",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_azure_version_worm_requires_versioning(self):
        x=draft(); a=x["storage_assertions"][0]
        a.update({"provider":"AZURE_BLOB","retention_mode":"TIME_BASED","scope":"VERSION","versioning_enabled":False})
        self.assertIn("AZURE_VERSIONING",{e["code"] for e in validate_ledger(seal_ledger(x))["errors"]})
    def test_complete_requires_detached_head_anchor(self):
        x=draft(); x["external_anchors"]=[]
        self.assertIn("ANCHOR_NOT_VERIFIED",{e["code"] for e in validate_ledger(seal_ledger(x),True)["errors"]})
    def test_complete_requires_all_lifecycle_stages(self):
        x=draft(); x["events"]=x["events"][:3]
        self.assertIn("LIFECYCLE_INCOMPLETE",{e["code"] for e in validate_ledger(seal_ledger(x),True)["errors"]})
    def test_complete_rejects_unverified_timestamp_assertion(self):
        x=draft(); x["timestamp_assertions"][0]["verification_status"]="NOT_VERIFIED"
        self.assertIn("COMPLETE_TIMESTAMP_NOT_VERIFIED",
            {e["code"] for e in validate_ledger(seal_ledger(x),True)["errors"]})
    def test_complete_rejects_unverified_worm_assertion(self):
        x=draft(); x["storage_assertions"][0]["verification_status"]="NOT_VERIFIED"
        self.assertIn("COMPLETE_STORAGE_NOT_VERIFIED",
            {e["code"] for e in validate_ledger(seal_ledger(x),True)["errors"]})
    def test_seal_rejects_missing_required_array(self):
        x=draft(); del x["events"]
        with self.assertRaises(CustodyError): seal_ledger(x)

if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Sign and verify Robot OT evidence bundles with DSSE/in-toto and Ed25519.

Requires OpenSSL 3.x. Trust policy and public keys must be provisioned outside
the evidence package and independently anchored by the verifier.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from robot_ot_evidence_bundle import BundleError, verify_bundle

TASK_ID = "56.181"
SCHEMA_VERSION = "1.0"
PAYLOAD_TYPE = "application/vnd.in-toto+json"
DSSE_PAYLOAD_TYPE = PAYLOAD_TYPE
STATEMENT_TYPE = "https://in-toto.io/Statement/v1"
PREDICATE_TYPE = "https://rexyll.github.io/RobotServoSystem/attestations/robot-ot-evidence-bundle/v1"
PURPOSE = "robot-ot-evidence-bundle-authenticity"
DECISION = "AUTHENTICITY_VERIFIED_AGAINST_EXTERNAL_TRUST_POLICY_NO_TRUSTED_TIMESTAMP"
ED25519_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")
MAX_KEY_BYTES = 1024 * 1024
MAX_POLICY_BYTES = 2 * 1024 * 1024
MAX_ENVELOPE_BYTES = 32 * 1024 * 1024


class AttestationError(ValueError):
    """Invalid attestation, policy, or signing operation."""


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise AttestationError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_regular(path: Path, max_bytes: int, *, private: bool = False) -> bytes:
    try:
        metadata = path.lstat()
    except OSError as exc:
        raise AttestationError(f"cannot stat {path}: {exc}") from exc
    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISREG(metadata.st_mode):
        raise AttestationError(f"file must be a non-symlink regular file: {path}")
    if metadata.st_size > max_bytes:
        raise AttestationError(f"file exceeds size limit: {path}")
    if private and os.name == "posix" and stat.S_IMODE(metadata.st_mode) & 0o077:
        raise AttestationError(f"private key permissions must be 0600 or stricter: {path}")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        data = stream.read(max_bytes + 1)
        after = os.fstat(stream.fileno())
    a = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
    b = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
    if a != b or len(data) != before.st_size:
        raise AttestationError(f"file changed while being read: {path}")
    if len(data) > max_bytes:
        raise AttestationError(f"file exceeds size limit: {path}")
    return data


def parse_json(data: bytes, label: str) -> dict[str, Any]:
    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise AttestationError(f"{label} is invalid UTF-8 JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise AttestationError(f"{label} root must be an object")
    return value


def write_new(path: Path, data: bytes, mode: int) -> None:
    path = path.absolute()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), mode)
    except FileExistsError as exc:
        raise AttestationError(f"refusing to overwrite existing file: {path}") from exc
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if os.name == "posix":
        os.chmod(path, mode)
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)


def write_replace(path: Path, data: bytes, mode: int = 0o600) -> None:
    path = path.absolute()
    if path.is_symlink():
        raise AttestationError(f"refusing to replace symlink: {path}")
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temp = Path(temp_name)
    try:
        if os.name == "posix":
            os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        if os.name == "posix":
            os.chmod(path, mode)
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except Exception:
        temp.unlink(missing_ok=True)
        raise


def openssl_binary() -> str:
    binary = shutil.which("openssl")
    if not binary:
        raise AttestationError("OpenSSL executable was not found on PATH")
    result = subprocess.run([binary, "version"], capture_output=True, text=True, timeout=10)
    match = re.search(r"OpenSSL\s+(\d+)\.", result.stdout)
    if result.returncode or not match or int(match.group(1)) < 3:
        raise AttestationError(f"OpenSSL 3.x or newer is required; found {result.stdout.strip()}")
    return binary


def passin_args(env_name: str | None) -> list[str]:
    if env_name is None:
        return []
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", env_name) or env_name not in os.environ:
        raise AttestationError("passphrase environment variable is invalid or unset")
    return ["-passin", f"env:{env_name}"]


def run_openssl(args: list[str], timeout: int = 30) -> bytes:
    result = subprocess.run([openssl_binary(), *args], capture_output=True, timeout=timeout)
    if result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise AttestationError(f"OpenSSL operation failed: {message}")
    return result.stdout


def public_der_from_private(path: Path, passphrase_env: str | None) -> bytes:
    read_regular(path, MAX_KEY_BYTES, private=True)
    der = run_openssl(["pkey", "-in", str(path), "-pubout", "-outform", "DER", *passin_args(passphrase_env)])
    if not der.startswith(ED25519_SPKI_PREFIX) or len(der) != len(ED25519_SPKI_PREFIX) + 32:
        raise AttestationError("private key must be Ed25519")
    return der


def public_der_from_pem(path: Path) -> bytes:
    read_regular(path, MAX_KEY_BYTES)
    der = run_openssl(["pkey", "-pubin", "-in", str(path), "-outform", "DER"])
    if not der.startswith(ED25519_SPKI_PREFIX) or len(der) != len(ED25519_SPKI_PREFIX) + 32:
        raise AttestationError(f"trusted key must be Ed25519: {path}")
    return der


def fingerprint(der: bytes) -> str:
    return hashlib.sha256(der).hexdigest()


def generate_keypair(private_out: Path, public_out: Path, passphrase_env: str | None = None) -> dict[str, str]:
    if private_out.absolute() == public_out.absolute():
        raise AttestationError("private and public output paths must differ")
    if any(p.exists() or p.is_symlink() for p in (private_out, public_out)):
        raise AttestationError("key output already exists; refusing to overwrite")
    if any(not p.parent.exists() for p in (private_out, public_out)):
        raise AttestationError("key output parent directories must already exist")
    with tempfile.TemporaryDirectory(prefix="robot-ot-keygen-") as temp_name:
        root = Path(temp_name)
        if os.name == "posix":
            os.chmod(root, 0o700)
        private_tmp, public_tmp = root / "private.pem", root / "public.pem"
        args = ["genpkey", "-algorithm", "ED25519"]
        if passphrase_env:
            passin_args(passphrase_env)
            args += ["-aes-256-cbc", "-pass", f"env:{passphrase_env}"]
        run_openssl(args + ["-out", str(private_tmp)], timeout=60)
        if os.name == "posix":
            os.chmod(private_tmp, 0o600)
        run_openssl(["pkey", "-in", str(private_tmp), "-pubout", "-out", str(public_tmp), *passin_args(passphrase_env)])
        if os.name == "posix":
            os.chmod(public_tmp, 0o644)
        private_data = read_regular(private_tmp, MAX_KEY_BYTES, private=True)
        public_data = read_regular(public_tmp, MAX_KEY_BYTES)
        kid = fingerprint(public_der_from_private(private_tmp, passphrase_env))
        write_new(private_out, private_data, 0o600)
        try:
            write_new(public_out, public_data, 0o644)
        except Exception:
            private_out.unlink(missing_ok=True)
            raise
    return {"keyid": kid, "algorithm": "Ed25519"}


def pae(payload_type: str, body: bytes) -> bytes:
    pt = payload_type.encode("utf-8")
    return b"DSSEv1 " + str(len(pt)).encode() + b" " + pt + b" " + str(len(body)).encode() + b" " + body


def decode_base64(value: Any, label: str) -> bytes:
    if not isinstance(value, str) or not value:
        raise AttestationError(f"{label} must be non-empty base64")
    normal = value.replace("-", "+").replace("_", "/")
    try:
        return base64.b64decode(normal + "=" * ((-len(normal)) % 4), validate=True)
    except (ValueError, base64.binascii.Error) as exc:
        raise AttestationError(f"{label} is invalid base64") from exc


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def ensure_aware_utc(value: Any, label: str) -> None:
    if not isinstance(value, str):
        raise AttestationError(f"{label} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AttestationError(f"{label} is not ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise AttestationError(f"{label} must include a timezone")


def assert_external(path: Path, bundle_root: Path, label: str) -> Path:
    if path.is_symlink():
        raise AttestationError(f"{label} must not be a symlink")
    try:
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise AttestationError(f"{label} is unavailable: {exc}") from exc
    try:
        resolved.relative_to(bundle_root)
    except ValueError:
        return resolved
    raise AttestationError(f"{label} must be stored outside the evidence package")


def load_bundle(bundle_dir: Path) -> tuple[dict[str, Any], str]:
    result = verify_bundle(bundle_dir)
    data = read_regular(bundle_dir / "manifest.json", 64 * 1024 * 1024)
    manifest = parse_json(data, "56.180 manifest")
    digest = hashlib.sha256(data).hexdigest()
    if digest != result.get("manifest_sha256"):
        raise AttestationError("manifest changed after 56.180 integrity verification")
    if manifest.get("production_release_authorized") is not False:
        raise AttestationError("bundle must keep production_release_authorized=false")
    return manifest, digest


def build_statement(manifest: dict[str, Any], digest: str) -> dict[str, Any]:
    bundle_id, case_id = manifest.get("bundle_id"), manifest.get("case_id")
    artifacts = manifest.get("artifacts")
    if not isinstance(bundle_id, str) or not bundle_id or not isinstance(case_id, str) or not case_id:
        raise AttestationError("manifest bundle_id/case_id are invalid")
    if not isinstance(artifacts, list):
        raise AttestationError("manifest artifacts must be an array")
    return {
        "_type": STATEMENT_TYPE,
        "subject": [{
            "name": f"robot-ot-evidence-bundle:{bundle_id}",
            "digest": {"sha256": digest},
        }],
        "predicateType": PREDICATE_TYPE,
        "predicate": {
            "taskId": "56.180",
            "bundleId": bundle_id,
            "caseId": case_id,
            "manifestPath": "manifest.json",
            "manifestSha256": digest,
            "artifactCount": len(artifacts),
            "purpose": PURPOSE,
            "issuedAt": utc_now(),
            "issuedAtTrust": "SELF_ASSERTED_SIGNER_CLOCK_NOT_TRUSTED_TIMESTAMP",
            "signatureAlgorithm": "Ed25519",
            "trustModel": "EXTERNALLY_PINNED_PUBLIC_KEY_POLICY",
        },
    }


def validate_statement(statement: dict[str, Any], manifest: dict[str, Any], digest: str) -> None:
    if statement.get("_type") != STATEMENT_TYPE or statement.get("predicateType") != PREDICATE_TYPE:
        raise AttestationError("unsupported in-toto Statement or predicate type")
    subject = statement.get("subject")
    expected_name = f"robot-ot-evidence-bundle:{manifest.get('bundle_id')}"
    if not isinstance(subject, list) or len(subject) != 1 or subject[0].get("name") != expected_name:
        raise AttestationError("in-toto subject does not identify this evidence bundle")
    if subject[0].get("digest") != {"sha256": digest}:
        raise AttestationError("in-toto subject digest does not match manifest.json")
    predicate = statement.get("predicate")
    if not isinstance(predicate, dict):
        raise AttestationError("in-toto predicate must be an object")
    expected = {
        "taskId": "56.180", "bundleId": manifest.get("bundle_id"), "caseId": manifest.get("case_id"),
        "manifestPath": "manifest.json", "manifestSha256": digest,
        "artifactCount": len(manifest.get("artifacts", [])), "purpose": PURPOSE,
        "issuedAtTrust": "SELF_ASSERTED_SIGNER_CLOCK_NOT_TRUSTED_TIMESTAMP",
        "signatureAlgorithm": "Ed25519", "trustModel": "EXTERNALLY_PINNED_PUBLIC_KEY_POLICY",
    }
    for name, value in expected.items():
        if predicate.get(name) != value:
            raise AttestationError(f"in-toto predicate field mismatch: {name}")
    ensure_aware_utc(predicate.get("issuedAt"), "issuedAt")


def parse_envelope(raw: bytes) -> tuple[str, bytes, list[dict[str, Any]]]:
    envelope = parse_json(raw, "DSSE envelope")
    if envelope.get("payloadType") != PAYLOAD_TYPE:
        raise AttestationError("unsupported DSSE payloadType")
    body = decode_base64(envelope.get("payload"), "DSSE payload")
    signatures = envelope.get("signatures")
    if not isinstance(signatures, list) or not signatures:
        raise AttestationError("DSSE envelope needs at least one signature")
    for item in signatures:
        if not isinstance(item, dict) or not isinstance(item.get("keyid"), str):
            raise AttestationError("invalid DSSE signature entry")
        decode_base64(item.get("sig"), "DSSE signature")
    return PAYLOAD_TYPE, body, signatures


def sign_bundle(
    bundle_dir: Path,
    private_keys: list[Path],
    envelope_out: Path,
    *,
    passphrase_env: str | None = None,
    append: bool = False,
) -> dict[str, Any]:
    manifest, digest = load_bundle(bundle_dir)
    root = bundle_dir.resolve(strict=True)
    envelope_out.parent.mkdir(parents=True, exist_ok=True)
    output = envelope_out.parent.resolve(strict=True) / envelope_out.name
    try:
        output.relative_to(root)
    except ValueError:
        pass
    else:
        raise AttestationError("DSSE envelope must be stored outside the 56.180 package directory")
    if not private_keys:
        raise AttestationError("at least one private key is required")

    if output.exists() or output.is_symlink():
        if not append:
            raise AttestationError("envelope exists; use --append to add a signature")
        old_raw = read_regular(output, MAX_ENVELOPE_BYTES)
        _, body, old_sigs = parse_envelope(old_raw)
        validate_statement(parse_json(body, "existing DSSE payload"), manifest, digest)
        signatures = [{"keyid": item["keyid"], "sig": item["sig"]} for item in old_sigs]
    else:
        body = (json.dumps(build_statement(manifest, digest), sort_keys=True, ensure_ascii=False, separators=(",", ":"))).encode("utf-8")
        signatures = []

    seen = {item["keyid"] for item in signatures}
    with tempfile.TemporaryDirectory(prefix="robot-ot-dsse-sign-") as temp_name:
        temp = Path(temp_name)
        if os.name == "posix":
            os.chmod(temp, 0o700)
        input_path = temp / "pae.bin"
        input_path.write_bytes(pae(PAYLOAD_TYPE, body))
        for index, key_path in enumerate(private_keys):
            kid = fingerprint(public_der_from_private(key_path, passphrase_env))
            if kid in seen:
                raise AttestationError(f"duplicate signing key: {kid}")
            sig_path = temp / f"signature-{index}.bin"
            run_openssl([
                "pkeyutl", "-sign", "-rawin", "-inkey", str(key_path),
                *passin_args(passphrase_env), "-in", str(input_path), "-out", str(sig_path),
            ])
            signature = read_regular(sig_path, 4096)
            signatures.append({"keyid": kid, "sig": base64.b64encode(signature).decode("ascii")})
            seen.add(kid)

    data = (json.dumps({
        "payloadType": PAYLOAD_TYPE,
        "payload": base64.b64encode(body).decode("ascii"),
        "signatures": signatures,
    }, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if append and output.exists():
        write_replace(output, data)
    else:
        write_new(output, data, 0o600)
    if verify_bundle(bundle_dir).get("manifest_sha256") != digest:
        raise AttestationError("bundle manifest changed while signing")
    return {
        "ok": True, "bundle_id": manifest["bundle_id"], "manifest_sha256": digest,
        "envelope": str(output), "payload_type": PAYLOAD_TYPE,
        "signature_count": len(signatures), "keyids": sorted(seen),
        "decision": "SIGNED_BUT_NOT_YET_VERIFIED_BY_RECIPIENT_POLICY",
        "timestamp_status": "NO_TRUSTED_TIMESTAMP", "production_release_authorized": False,
    }


def load_policy(path: Path, expected_digest: str, bundle_root: Path) -> tuple[dict[str, Any], str, dict[str, dict[str, Any]]]:
    raw = read_regular(path, MAX_POLICY_BYTES)
    digest = hashlib.sha256(raw).hexdigest()
    if not re.fullmatch(r"[0-9a-f]{64}", expected_digest) or digest != expected_digest:
        raise AttestationError("trust policy SHA-256 does not match the independently supplied expected value")
    policy = parse_json(raw, "trust policy")
    if policy.get("schema_version") != SCHEMA_VERSION or not isinstance(policy.get("policy_id"), str):
        raise AttestationError("trust policy schema_version/policy_id is invalid")
    if policy.get("purpose") != PURPOSE:
        raise AttestationError("trust policy purpose is not authorized")
    threshold = policy.get("minimum_signatures")
    if not isinstance(threshold, int) or isinstance(threshold, bool) or threshold < 1:
        raise AttestationError("minimum_signatures must be a positive integer")
    required_roles = policy.get("required_roles", [])
    if not isinstance(required_roles, list) or any(not isinstance(x, str) or not x for x in required_roles) or len(set(required_roles)) != len(required_roles):
        raise AttestationError("required_roles must be a unique string array")
    entries = policy.get("keys")
    if not isinstance(entries, list) or not entries:
        raise AttestationError("trust policy keys must be a non-empty array")

    trusted: dict[str, dict[str, Any]] = {}
    for entry in entries:
        kid, signer_id = entry.get("keyid"), entry.get("signer_id")
        roles, purposes = entry.get("roles", []), entry.get("allowed_purposes")
        if not isinstance(kid, str) or not re.fullmatch(r"[0-9a-f]{64}", kid) or kid in trusted:
            raise AttestationError("keyid must be a unique SHA-256 fingerprint")
        if not isinstance(signer_id, str) or not signer_id:
            raise AttestationError("signer_id must be non-empty")
        if entry.get("algorithm") != "Ed25519":
            raise AttestationError(f"unsupported signer algorithm for {signer_id}")
        if entry.get("status") != "ACTIVE":
            raise AttestationError(f"signing key is not active: {signer_id}")
        if not isinstance(purposes, list) or PURPOSE not in purposes:
            raise AttestationError(f"signer not authorized for evidence bundle purpose: {signer_id}")
        if not isinstance(roles, list) or any(not isinstance(x, str) or not x for x in roles) or len(set(roles)) != len(roles):
            raise AttestationError(f"signer roles invalid: {signer_id}")
        key_text = entry.get("public_key_path")
        if not isinstance(key_text, str) or not key_text:
            raise AttestationError(f"public_key_path missing: {signer_id}")
        key_path = Path(key_text)
        if not key_path.is_absolute():
            key_path = path.parent / key_path
        key_path = key_path.absolute()
        try:
            key_path.resolve(strict=True).relative_to(bundle_root)
        except ValueError:
            pass
        else:
            raise AttestationError("trusted public keys must be stored outside the evidence package")
        if fingerprint(public_der_from_pem(key_path)) != kid:
            raise AttestationError(f"trusted public key fingerprint mismatch: {signer_id}")
        trusted[kid] = {"signer_id": signer_id, "roles": roles, "public_key": key_path}
    if threshold > len(trusted):
        raise AttestationError("minimum_signatures exceeds active trusted keys")
    policy["_validated_required_roles"] = required_roles
    return policy, digest, trusted


def verify_signature(public_key: Path, body: bytes, signature: bytes, temp: Path) -> None:
    message_path, sig_path = temp / "message.bin", temp / "signature.bin"
    message_path.write_bytes(pae(PAYLOAD_TYPE, body))
    sig_path.write_bytes(signature)
    result = subprocess.run([
        openssl_binary(), "pkeyutl", "-verify", "-pubin", "-inkey", str(public_key),
        "-rawin", "-in", str(message_path), "-sigfile", str(sig_path),
    ], capture_output=True, timeout=20)
    if result.returncode:
        raise AttestationError("Ed25519 DSSE signature verification failed")


def verify_attestation(
    bundle_dir: Path,
    envelope_path: Path,
    trust_policy_path: Path,
    expected_policy_sha256: str,
) -> dict[str, Any]:
    integrity = verify_bundle(bundle_dir)
    manifest_bytes = read_regular(bundle_dir / "manifest.json", 64 * 1024 * 1024)
    manifest = parse_json(manifest_bytes, "56.180 manifest")
    digest = hashlib.sha256(manifest_bytes).hexdigest()
    if digest != integrity.get("manifest_sha256"):
        raise AttestationError("manifest changed after 56.180 verification")
    root = bundle_dir.resolve(strict=True)
    assert_external(envelope_path, root, "DSSE envelope")
    assert_external(trust_policy_path, root, "trust policy")
    policy, policy_digest, trusted = load_policy(trust_policy_path, expected_policy_sha256, root)

    envelope_raw = read_regular(envelope_path, MAX_ENVELOPE_BYTES)
    _, body, signatures = parse_envelope(envelope_raw)
    verified: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="robot-ot-dsse-verify-") as temp_name:
        temp = Path(temp_name)
        if os.name == "posix":
            os.chmod(temp, 0o700)
        for item in signatures:
            kid = item["keyid"]
            if kid in seen_keys:
                raise AttestationError(f"duplicate DSSE signature keyid: {kid}")
            entry = trusted.get(kid)
            if entry is None:
                raise AttestationError(f"DSSE keyid is not trusted by policy: {kid}")
            verify_signature(entry["public_key"], body, decode_base64(item["sig"], "DSSE signature"), temp)
            seen_keys.add(kid)
            verified.append({"keyid": kid, "signer_id": entry["signer_id"], "roles": entry["roles"]})

    identities = {item["signer_id"] for item in verified}
    if len(identities) != len(verified):
        raise AttestationError("signature threshold must be met by distinct signer identities")
    if len(verified) < policy["minimum_signatures"]:
        raise AttestationError(f"signature threshold not met: {len(verified)}/{policy['minimum_signatures']}")
    covered = {role for item in verified for role in item["roles"]}
    missing = sorted(set(policy["_validated_required_roles"]) - covered)
    if missing:
        raise AttestationError(f"required signer roles not present: {missing}")

    # DSSE rule: parse and consume the exact byte sequence that was just verified.
    statement = parse_json(body, "verified DSSE payload")
    validate_statement(statement, manifest, digest)
    if statement["predicate"].get("purpose") != policy["purpose"]:
        raise AttestationError("attestation purpose is not authorized by policy")
    if verify_bundle(bundle_dir).get("manifest_sha256") != digest:
        raise AttestationError("bundle changed during signature verification")

    return {
        "ok": True, "bundle_id": manifest.get("bundle_id"), "case_id": manifest.get("case_id"),
        "manifest_sha256": digest, "envelope_sha256": hashlib.sha256(envelope_raw).hexdigest(),
        "trust_policy_id": policy["policy_id"], "trust_policy_sha256": policy_digest,
        "trust_policy_anchor": "MATCHED_EXTERNAL_EXPECTED_SHA256",
        "verified_signatures": len(verified), "required_signatures": policy["minimum_signatures"],
        "verified_signers": sorted(verified, key=lambda item: item["signer_id"]),
        "signature_status": "VERIFIED", "timestamp_status": "NO_TRUSTED_TIMESTAMP",
        "immutability_status": "NOT_ASSESSED", "decision": DECISION,
        "production_release_authorized": False,
        "limitations": [
            "Signer identities are administrator-managed mappings from public-key fingerprints to signer IDs and roles in an independently anchored trust policy.",
            "A valid signature proves possession/control of a private key, not that a human's legal identity was independently authenticated.",
            "issuedAt is self-asserted signer time; no RFC 3161 TSA token or Sigstore transparency timestamp was verified.",
            "Retired and revoked keys are rejected. Historical acceptance requires verifiable trusted time and retained revocation evidence, not implemented here.",
            "No HSM, PKCS#11 signer, Sigstore certificate/OIDC identity, Rekor proof, WORM cloud storage, or production evidence was integrated.",
            "Signature verification does not prove the underlying observation is factually true or grant production readiness.",
        ],
    }


def policy_template(path: Path, signer_id: str, keyid: str, public_key_path: str) -> None:
    template = {
        "schema_version": "1.0", "policy_id": "REPLACE_WITH_ORGANIZATION_POLICY_ID",
        "purpose": PURPOSE, "minimum_signatures": 1, "required_roles": [],
        "keys": [{
            "keyid": keyid or "REPLACE_WITH_SHA256_SPKI_DER_FINGERPRINT",
            "signer_id": signer_id or "REPLACE_WITH_APPROVED_IDENTITY",
            "roles": ["evidence_owner"], "algorithm": "Ed25519",
            "public_key_path": public_key_path or "keys/robot-ot-signer-public.pem",
            "status": "ACTIVE", "allowed_purposes": [PURPOSE],
        }],
        "policy_note": "Store and distribute this policy through a trusted channel separate from the evidence package; pin its exact SHA-256 independently.",
    }
    write_new(path, (json.dumps(template, sort_keys=True, indent=2) + "\n").encode(), 0o600)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    keygen = subs.add_parser("keygen")
    keygen.add_argument("--private-key-out", required=True, type=Path)
    keygen.add_argument("--public-key-out", required=True, type=Path)
    keygen.add_argument("--passphrase-env")
    tmpl = subs.add_parser("policy-template")
    tmpl.add_argument("--output", required=True, type=Path)
    tmpl.add_argument("--signer-id", default="")
    tmpl.add_argument("--keyid", default="")
    tmpl.add_argument("--public-key-path", default="")
    sign = subs.add_parser("sign")
    sign.add_argument("--bundle", required=True, type=Path)
    sign.add_argument("--private-key", required=True, action="append", type=Path)
    sign.add_argument("--passphrase-env")
    sign.add_argument("--envelope-out", required=True, type=Path)
    sign.add_argument("--append", action="store_true")
    verify = subs.add_parser("verify")
    verify.add_argument("--bundle", required=True, type=Path)
    verify.add_argument("--envelope", required=True, type=Path)
    verify.add_argument("--trust-policy", required=True, type=Path)
    verify.add_argument("--expected-policy-sha256", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "keygen":
            result = generate_keypair(args.private_key_out, args.public_key_out, args.passphrase_env)
        elif args.command == "policy-template":
            policy_template(args.output, args.signer_id, args.keyid, args.public_key_path)
            result = {"ok": True, "output": str(args.output.absolute()), "must_be_edited_and_independently_anchored": True}
        elif args.command == "sign":
            result = sign_bundle(
                args.bundle, args.private_key, args.envelope_out,
                passphrase_env=args.passphrase_env, append=args.append,
            )
        else:
            result = verify_attestation(
                args.bundle, args.envelope, args.trust_policy, args.expected_policy_sha256,
            )
    except (OSError, BundleError, AttestationError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

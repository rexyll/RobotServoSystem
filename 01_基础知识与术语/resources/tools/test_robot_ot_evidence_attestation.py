from __future__ import annotations

import base64
import csv
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from robot_ot_evidence_bundle import build_bundle
from robot_ot_evidence_attestation import (
    AttestationError, DSSE_PAYLOAD_TYPE, PURPOSE,
    generate_keypair, sign_bundle, verify_attestation,
)


class EvidenceAttestationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.keys = self.root / "keys"
        self.keys.mkdir()
        self.policy_dir = self.root / "policy"
        self.policy_dir.mkdir()
        self.bundle = self.root / "bundle"
        self.envelope = self.root / "bundle.dsse.json"
        self.private1, self.public1 = self.keys / "one-private.pem", self.keys / "one-public.pem"
        self.private2, self.public2 = self.keys / "two-private.pem", self.keys / "two-public.pem"
        os.environ["ROBOT_OT_TEST_KEY_PASS"] = "TestOnly-NotProduction-KeyPass"

        self.host = self._json("host.json", {
            "schema_version":"1.0","task_id":"56.175","evidence_class":"READ_ONLY_HOST_OBSERVATION",
            "collected_at_utc":"2026-12-09T00:00:00Z","profile_id":"host-A","scope":{"network_calls":0}})
        self.csi = self._json("csi.json", {
            "schema_version":"1.0","task_id":"56.176","evidence_class":"OFFLINE_READ_ONLY_INVENTORY",
            "decision":"INVENTORY_ONLY_NO_READINESS_VERDICT","production_release_authorized":False,
            "collected_at_utc":"2026-12-09T00:01:00Z","cluster_id":"cluster-A"})
        self.node = self._json("node.json", {
            "schema_version":"1.0","task_id":"56.178",
            "evidence_class":"READ_ONLY_NODE_AND_PROCESS_MOUNT_OBSERVATION",
            "decision":"NODE_VIEW_CAPTURE_ONLY_NO_READINESS_VERDICT","production_release_authorized":False,
            "collected_at_utc":"2026-12-09T00:02:00Z"})
        self.mapping = self.source / "mapping.csv"
        self.mapping.write_text("mapping_id,pod_uid\nmap-1,pod-uid-1\n",encoding="utf-8")
        hashes={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in {
            "host_report":self.host,"csi_report":self.csi,"node_report":self.node,"mapping_csv":self.mapping}.items()}
        self.correlation = self._json("correlation.json", {
            "schema_version":"1.0","task_id":"56.179",
            "evidence_class":"OFFLINE_FOUR_LAYER_CROSS_LAYER_CORRELATION",
            "decision":"CORRELATION_ONLY_NO_READINESS_VERDICT","production_release_authorized":False,
            "generated_at_utc":"2026-12-09T00:03:00Z",
            "source_reports":{
                "host_task_id":"56.175","host_evidence_class":"READ_ONLY_HOST_OBSERVATION",
                "host_collected_at_utc":"2026-12-09T00:00:00Z","csi_task_id":"56.176",
                "csi_collected_at_utc":"2026-12-09T00:01:00Z","node_task_id":"56.178",
                "node_collected_at_utc":"2026-12-09T00:02:00Z",
                "node_report_sha256":hashes["node_report"]},
            "input_files":{k:{"sha256":v} for k,v in hashes.items()},
            "correlation_policy":{"container_mount_path_is_host_path":False}})
        build_bundle(Namespace(
            bundle_id="bundle-001",case_id="case-001",host_report=self.host,csi_report=self.csi,
            node_report=self.node,mapping_csv=self.mapping,correlation_report=self.correlation,
            attachment_index=None,output_dir=self.bundle,max_file_bytes=1024*1024,max_total_bytes=2*1024*1024))
        generate_keypair(self.private1,self.public1,"ROBOT_OT_TEST_KEY_PASS")
        generate_keypair(self.private2,self.public2,"ROBOT_OT_TEST_KEY_PASS")
        self.kid1,self.kid2=self._kid(self.public1),self._kid(self.public2)
        self.policy=self.policy_dir/"trust-policy.json"
        self._write_policy([self._entry(self.kid1,"owner",self.public1,["evidence_owner"])])

    def tearDown(self) -> None:
        os.environ.pop("ROBOT_OT_TEST_KEY_PASS",None)
        self.temp.cleanup()

    def _json(self,name,value):
        path=self.source/name
        path.write_text(json.dumps(value,sort_keys=True),encoding="utf-8")
        return path

    def _kid(self,pub):
        der=subprocess.run(["openssl","pkey","-pubin","-in",str(pub),"-outform","DER"],
                           check=True,capture_output=True).stdout
        return hashlib.sha256(der).hexdigest()

    def _entry(self,kid,signer,pub,roles,status="ACTIVE"):
        return {"keyid":kid,"signer_id":signer,"roles":roles,"algorithm":"Ed25519",
                "public_key_path":str(pub),"status":status,"allowed_purposes":[PURPOSE]}

    def _write_policy(self,keys,threshold=1,required_roles=None):
        obj={"schema_version":"1.0","policy_id":"unit-test-policy","purpose":PURPOSE,
             "minimum_signatures":threshold,"required_roles":required_roles or [],"keys":keys}
        data=(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
        self.policy.write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    def _verify(self):
        return verify_attestation(self.bundle,self.envelope,self.policy,
                                  hashlib.sha256(self.policy.read_bytes()).hexdigest())

    def test_keygen_sign_and_verify_dsse_in_toto(self):
        self.assertEqual(self.private1.stat().st_mode & 0o777,0o600)
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        result=self._verify()
        self.assertEqual(result["signature_status"],"VERIFIED")
        self.assertEqual(result["verified_signers"][0]["signer_id"],"owner")
        self.assertEqual(result["timestamp_status"],"NO_TRUSTED_TIMESTAMP")
        envelope=json.loads(self.envelope.read_text())
        self.assertEqual(envelope["payloadType"],DSSE_PAYLOAD_TYPE)
        self.assertEqual(json.loads(base64.b64decode(envelope["payload"]))["_type"],
                         "https://in-toto.io/Statement/v1")

    def test_trust_policy_requires_independent_expected_digest(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        with self.assertRaisesRegex(AttestationError,"independently supplied"):
            verify_attestation(self.bundle,self.envelope,self.policy,"0"*64)

    def test_untrusted_or_wrong_key_is_rejected(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        self._write_policy([self._entry(self.kid2,"other",self.public2,["evidence_owner"])])
        with self.assertRaisesRegex(AttestationError,"not trusted"):
            self._verify()

    def test_revoked_or_retired_key_is_rejected(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        self._write_policy([self._entry(self.kid1,"owner",self.public1,["evidence_owner"],"REVOKED")])
        with self.assertRaisesRegex(AttestationError,"not active"):
            self._verify()

    def test_signature_tampering_is_rejected(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        obj=json.loads(self.envelope.read_text())
        sig=bytearray(base64.b64decode(obj["signatures"][0]["sig"]))
        sig[0]^=1
        obj["signatures"][0]["sig"]=base64.b64encode(sig).decode()
        self.envelope.write_text(json.dumps(obj))
        with self.assertRaisesRegex(AttestationError,"signature verification failed"):
            self._verify()

    def test_bundle_manifest_substitution_is_rejected(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        manifest=self.bundle/"manifest.json"
        manifest.write_text(manifest.read_text().replace("case-001","case-002"))
        with self.assertRaises(Exception):
            self._verify()

    def test_two_distinct_signers_and_required_roles_meet_threshold(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        sign_bundle(self.bundle,[self.private2],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS",append=True)
        self._write_policy([
            self._entry(self.kid1,"owner",self.public1,["evidence_owner"]),
            self._entry(self.kid2,"reviewer",self.public2,["independent_reviewer"]),
        ],2,["evidence_owner","independent_reviewer"])
        result=self._verify()
        self.assertEqual(result["verified_signatures"],2)
        self.assertEqual({x["signer_id"] for x in result["verified_signers"]},{"owner","reviewer"})

    def test_insufficient_signature_threshold_is_rejected(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        self._write_policy([
            self._entry(self.kid1,"owner",self.public1,["evidence_owner"]),
            self._entry(self.kid2,"reviewer",self.public2,["independent_reviewer"]),
        ],2)
        with self.assertRaisesRegex(AttestationError,"threshold not met"):
            self._verify()

    def test_two_keys_for_same_identity_do_not_satisfy_two_person_rule(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        sign_bundle(self.bundle,[self.private2],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS",append=True)
        self._write_policy([
            self._entry(self.kid1,"same-person",self.public1,["evidence_owner"]),
            self._entry(self.kid2,"same-person",self.public2,["evidence_reviewer"]),
        ],2)
        with self.assertRaisesRegex(AttestationError,"distinct signer identities"):
            self._verify()

    def test_required_roles_must_be_covered(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        self._write_policy([self._entry(self.kid1,"owner",self.public1,["evidence_owner"])],
                           1,["independent_reviewer"])
        with self.assertRaisesRegex(AttestationError,"required signer roles"):
            self._verify()

    def test_policy_key_fingerprint_must_match_key_file(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        self._write_policy([self._entry("0"*64,"owner",self.public1,["evidence_owner"])])
        with self.assertRaisesRegex(AttestationError,"fingerprint mismatch"):
            self._verify()

    def test_private_key_group_other_permissions_are_rejected(self):
        if os.name=="posix":
            self.private1.chmod(0o644)
            with self.assertRaisesRegex(AttestationError,"permissions"):
                sign_bundle(self.bundle,[self.private1],self.envelope)

    def test_envelope_inside_bundle_and_existing_output_are_rejected(self):
        with self.assertRaisesRegex(AttestationError,"outside"):
            sign_bundle(self.bundle,[self.private1],self.bundle/"signature.dsse.json",
                        passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        with self.assertRaisesRegex(AttestationError,"--append"):
            sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")

    def test_duplicate_signature_keyids_are_rejected(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        obj=json.loads(self.envelope.read_text())
        obj["signatures"].append(obj["signatures"][0])
        self.envelope.write_text(json.dumps(obj))
        with self.assertRaisesRegex(AttestationError,"duplicate DSSE signature"):
            self._verify()

    def test_unsupported_payload_type_is_rejected(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        obj=json.loads(self.envelope.read_text())
        obj["payloadType"]="application/json"
        self.envelope.write_text(json.dumps(obj))
        with self.assertRaisesRegex(AttestationError,"unsupported DSSE payloadType"):
            self._verify()

    def test_symlinked_envelope_or_policy_is_rejected(self):
        sign_bundle(self.bundle,[self.private1],self.envelope,passphrase_env="ROBOT_OT_TEST_KEY_PASS")
        p_link=self.policy_dir/"policy-link.json"
        p_link.symlink_to(self.policy)
        with self.assertRaisesRegex(AttestationError,"must not be a symlink"):
            verify_attestation(self.bundle,self.envelope,p_link,hashlib.sha256(self.policy.read_bytes()).hexdigest())
        e_link=self.root/"envelope-link.json"
        e_link.symlink_to(self.envelope)
        with self.assertRaisesRegex(AttestationError,"must not be a symlink"):
            verify_attestation(self.bundle,e_link,self.policy,hashlib.sha256(self.policy.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main(verbosity=2)

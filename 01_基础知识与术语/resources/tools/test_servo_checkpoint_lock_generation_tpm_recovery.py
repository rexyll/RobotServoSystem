#!/usr/bin/env python3
"""TPM clear/replacement recovery boundaries for an authenticated registry.

All TPM objects, NV counters and recovery authority state below are test doubles.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import unittest

DOMAIN = b"RobotServoSystem/lock-generation-registry/tpm-recovery/v1\x00"
RECOVERY_DOMAIN = b"RobotServoSystem/lock-generation-registry/offline-recovery/v1\x00"


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def fixture_name(public_material: bytes) -> str:
    """Shape-compatible fixture only; this is not the TPM Name algorithm."""
    return "000b" + hashlib.sha256(public_material).hexdigest()


class TpmFixture:
    def __init__(self, ek_identity: str, nv_platform_created: bool = False,
                 nv_raw_counter: int = 0x3344556677889900):
        self.ek_identity = ek_identity
        self.nv_name = fixture_name((ek_identity + ":nv-index-public").encode())
        self.nv_raw_counter: int | None = nv_raw_counter
        self.nv_platform_created = nv_platform_created
        self.objects: dict[str, dict] = {}
        self.loaded: set[str] = set()
        self.sps_epoch = 1

    def create_hmac_key(self, seed: bytes, hierarchy: str = "owner",
                        persistent: bool = True) -> str:
        key = hashlib.sha256(b"fixture-key:" + seed).digest()
        name = fixture_name(b"key-public:" + seed)
        self.objects[name] = {"key": key, "hierarchy": hierarchy, "persistent": persistent}
        self.loaded.add(name)
        return name

    def startup(self) -> None:
        self.loaded = {name for name, item in self.objects.items() if item["persistent"]}

    def load_persistent(self, name: str) -> bytes:
        item = self.objects.get(name)
        if item is None or not item["persistent"]:
            raise PermissionError("persistent key object unavailable")
        self.loaded.add(name)
        return item["key"]

    def key(self, name: str) -> bytes:
        item = self.objects.get(name)
        if item is None:
            raise PermissionError("TPM HMAC key object missing")
        if item["persistent"] and name not in self.loaded:
            raise PermissionError("persistent object has not been loaded")
        return item["key"]

    def increment_nv(self) -> int:
        if self.nv_name is None or self.nv_raw_counter is None:
            raise PermissionError("NV witness is unavailable")
        self.nv_raw_counter += 1
        return self.nv_raw_counter

    def clear(self) -> None:
        self.objects = {
            name: item for name, item in self.objects.items()
            if item["hierarchy"] == "platform"
        }
        self.loaded = set()
        if not self.nv_platform_created:
            self.nv_name = None
            self.nv_raw_counter = None
        self.sps_epoch += 1


class OfflineRecoveryAuthority:
    """Test double for an off-device signer plus monotonic one-time recovery epochs."""
    def __init__(self, secret: bytes):
        if len(secret) < 32:
            raise ValueError("recovery secret must contain at least 256 bits")
        self._secret = secret
        self.last_epoch = 0

    def issue(self, *, old_ek: str, old_nv_name: str | None,
              old_nv_counter: int | None, snapshot: dict,
              new_ek: str, new_nv_name: str, new_nv_counter: int,
              new_key_name: str, epoch: int) -> dict:
        fields = {
            "version": 1,
            "old_ek_identity": old_ek,
            "old_nv_name": old_nv_name,
            "old_nv_counter": old_nv_counter,
            "snapshot_sha256": hashlib.sha256(canonical(snapshot)).hexdigest(),
            "new_ek_identity": new_ek,
            "new_nv_name": new_nv_name,
            "new_nv_counter": new_nv_counter,
            "new_key_name": new_key_name,
            "recovery_epoch": epoch,
        }
        tag = hmac.new(self._secret, RECOVERY_DOMAIN + canonical(fields), hashlib.sha256).hexdigest()
        return dict(fields, tag=tag)

    def verify_and_consume(self, permit: dict) -> None:
        required = {
            "version", "old_ek_identity", "old_nv_name", "old_nv_counter",
            "snapshot_sha256", "new_ek_identity", "new_nv_name", "new_nv_counter",
            "new_key_name", "recovery_epoch", "tag",
        }
        if not isinstance(permit, dict) or set(permit) != required:
            raise ValueError("recovery permit schema mismatch")
        if type(permit["recovery_epoch"]) is not int or permit["recovery_epoch"] != self.last_epoch + 1:
            raise PermissionError("recovery permit epoch is stale, replayed or skipped")
        fields = {k: v for k, v in permit.items() if k != "tag"}
        expected = hmac.new(self._secret, RECOVERY_DOMAIN + canonical(fields), hashlib.sha256).hexdigest()
        if not isinstance(permit["tag"], str) or not hmac.compare_digest(expected, permit["tag"]):
            raise PermissionError("recovery permit authentication failed")
        self.last_epoch = permit["recovery_epoch"]


def seal_registry(registry: dict, tpm: TpmFixture, key_name: str) -> dict:
    key = tpm.key(key_name)
    binding = {
        "ek_identity": tpm.ek_identity,
        "nv_index_name": tpm.nv_name,
        "raw_counter": tpm.nv_raw_counter,
        "key_object_name": key_name,
    }
    payload = {"version": 1, "algorithm": "HMAC-SHA-256",
               "binding": binding, "registry": registry}
    tag = hmac.new(key, DOMAIN + canonical(payload), hashlib.sha256).hexdigest()
    return dict(payload, tag=tag)


def verify_registry(envelope: dict, tpm: TpmFixture) -> dict:
    required = {"version", "algorithm", "binding", "registry", "tag"}
    if not isinstance(envelope, dict) or set(envelope) != required:
        raise ValueError("authenticated registry schema mismatch")
    if envelope["version"] != 1 or envelope["algorithm"] != "HMAC-SHA-256":
        raise ValueError("unsupported registry envelope")
    binding = envelope["binding"]
    if not isinstance(binding, dict) or set(binding) != {
        "ek_identity", "nv_index_name", "raw_counter", "key_object_name"
    }:
        raise ValueError("TPM binding schema mismatch")
    if binding["ek_identity"] != tpm.ek_identity:
        raise PermissionError("TPM endorsement identity mismatch")
    if binding["nv_index_name"] != tpm.nv_name:
        raise PermissionError("TPM NV Index Name mismatch")
    if binding["raw_counter"] != tpm.nv_raw_counter:
        raise PermissionError("TPM monotonic witness value mismatch")
    if binding["nv_index_name"] is None or binding["raw_counter"] is None:
        raise PermissionError("TPM monotonic witness unavailable")
    key = tpm.key(binding["key_object_name"])
    payload = {k: v for k, v in envelope.items() if k != "tag"}
    expected = hmac.new(key, DOMAIN + canonical(payload), hashlib.sha256).hexdigest()
    if not isinstance(envelope["tag"], str) or not hmac.compare_digest(expected, envelope["tag"]):
        raise PermissionError("registry HMAC verification failed")
    registry = envelope["registry"]
    if not isinstance(registry, dict) or set(registry) != {"version", "revision", "active_generation"}:
        raise ValueError("registry body schema mismatch")
    if registry["version"] != 2 or type(registry["revision"]) is not int or type(registry["active_generation"]) is not int:
        raise ValueError("registry revision schema invalid")
    return registry


def migrate_with_offline_authority(snapshot: dict, new_tpm: TpmFixture,
                                   permit: dict, authority: OfflineRecoveryAuthority) -> dict:
    expected_digest = hashlib.sha256(canonical(snapshot)).hexdigest()
    fields = {k: v for k, v in permit.items() if k != "tag"}
    if fields["snapshot_sha256"] != expected_digest:
        raise PermissionError("recovery permit does not authorize this registry snapshot")
    if fields["new_ek_identity"] != new_tpm.ek_identity:
        raise PermissionError("new TPM identity does not match recovery permit")
    if fields["new_nv_name"] != new_tpm.nv_name or fields["new_nv_counter"] != new_tpm.nv_raw_counter:
        raise PermissionError("new TPM NV witness does not match recovery permit")
    key_name = fields["new_key_name"]
    new_tpm.key(key_name)
    if fields["recovery_epoch"] != authority.last_epoch + 1:
        raise PermissionError("recovery epoch is stale or skipped")
    migrated = dict(snapshot, revision=snapshot["revision"] + 1)
    new_envelope = seal_registry(migrated, new_tpm, key_name)
    authority.verify_and_consume(permit)
    return new_envelope


class TpmClearAndReplacementRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.old_tpm = TpmFixture("ek-old-device-identity", nv_platform_created=False)
        self.old_key_name = self.old_tpm.create_hmac_key(b"old device HMAC key", hierarchy="owner", persistent=True)
        self.registry_body = {"version": 2, "revision": 8, "active_generation": 4}
        self.old_envelope = seal_registry(self.registry_body, self.old_tpm, self.old_key_name)

    def test_normal_startup_flushes_transient_handles_but_keeps_persistent_key_and_witness(self):
        self.old_tpm.startup()
        self.assertIn(self.old_key_name, self.old_tpm.objects)
        self.assertEqual(verify_registry(self.old_envelope, self.old_tpm), self.registry_body)

    def test_tpm_clear_removes_owner_key_and_owner_created_nv_witness(self):
        old_nv_name = self.old_tpm.nv_name
        self.old_tpm.clear()
        self.assertNotIn(self.old_key_name, self.old_tpm.objects)
        self.assertIsNone(self.old_tpm.nv_name)
        with self.assertRaises(PermissionError):
            verify_registry(self.old_envelope, self.old_tpm)
        self.assertNotEqual(old_nv_name, self.old_tpm.nv_name)

    def test_platform_created_nv_survives_clear_but_owner_key_does_not(self):
        tpm = TpmFixture("ek-owner-nv-platform-key", nv_platform_created=True)
        key_name = tpm.create_hmac_key(b"owner key", hierarchy="owner", persistent=True)
        envelope = seal_registry(self.registry_body, tpm, key_name)
        old_nv = tpm.nv_name
        old_counter = tpm.nv_raw_counter
        tpm.clear()
        self.assertEqual(tpm.nv_name, old_nv)
        self.assertEqual(tpm.nv_raw_counter, old_counter)
        self.assertNotIn(key_name, tpm.objects)
        with self.assertRaises(PermissionError):
            verify_registry(envelope, tpm)

    def test_tpm_replacement_with_same_registry_and_revision_is_not_automatic_trust(self):
        replacement = TpmFixture("ek-new-device-identity", nv_platform_created=True,
                                 nv_raw_counter=self.old_tpm.nv_raw_counter)
        replacement_key = replacement.create_hmac_key(b"replacement key", hierarchy="owner", persistent=True)
        self.assertNotEqual(replacement_key, self.old_key_name)
        with self.assertRaises(PermissionError):
            verify_registry(self.old_envelope, replacement)

    def test_same_key_material_and_object_name_on_different_tpm_still_needs_ek_binding(self):
        cloned = TpmFixture("ek-cloned-device-identity", nv_platform_created=True,
                            nv_raw_counter=self.old_tpm.nv_raw_counter)
        cloned.objects[self.old_key_name] = {
            "key": self.old_tpm.objects[self.old_key_name]["key"],
            "hierarchy": "owner", "persistent": True,
        }
        cloned.loaded.add(self.old_key_name)
        self.assertEqual(cloned.key(self.old_key_name), self.old_tpm.key(self.old_key_name))
        with self.assertRaises(PermissionError):
            verify_registry(self.old_envelope, cloned)

    def test_clear_then_offline_authorized_migration_reseals_to_new_tpm_and_key(self):
        recovery = OfflineRecoveryAuthority(b"offline-migration-authority-key-32bytes!!")
        new_tpm = TpmFixture("ek-replacement-authorized", nv_platform_created=True,
                             nv_raw_counter=0x77889900AABBCCDD)
        new_key = new_tpm.create_hmac_key(b"new TPM registry HMAC key", hierarchy="owner", persistent=True)
        permit = recovery.issue(
            old_ek=self.old_tpm.ek_identity,
            old_nv_name=self.old_tpm.nv_name,
            old_nv_counter=self.old_tpm.nv_raw_counter,
            snapshot=self.registry_body,
            new_ek=new_tpm.ek_identity,
            new_nv_name=new_tpm.nv_name,
            new_nv_counter=new_tpm.nv_raw_counter,
            new_key_name=new_key,
            epoch=1,
        )
        new_envelope = migrate_with_offline_authority(self.registry_body, new_tpm, permit, recovery)
        new_registry = verify_registry(new_envelope, new_tpm)
        self.assertEqual(new_registry["revision"], 9)
        self.assertEqual(new_envelope["binding"]["ek_identity"], new_tpm.ek_identity)
        self.assertEqual(new_envelope["binding"]["key_object_name"], new_key)
        self.assertEqual(recovery.last_epoch, 1)

    def test_offline_recovery_permit_cannot_authorize_different_snapshot(self):
        recovery = OfflineRecoveryAuthority(b"offline-migration-authority-key-32bytes!!")
        new_tpm = TpmFixture("ek-authorized", nv_platform_created=True, nv_raw_counter=99)
        new_key = new_tpm.create_hmac_key(b"K3")
        permit = recovery.issue(
            old_ek=self.old_tpm.ek_identity, old_nv_name=self.old_tpm.nv_name,
            old_nv_counter=self.old_tpm.nv_raw_counter, snapshot=self.registry_body,
            new_ek=new_tpm.ek_identity, new_nv_name=new_tpm.nv_name,
            new_nv_counter=new_tpm.nv_raw_counter, new_key_name=new_key, epoch=1,
        )
        altered = dict(self.registry_body, active_generation=999)
        with self.assertRaises(PermissionError):
            migrate_with_offline_authority(altered, new_tpm, permit, recovery)
        self.assertEqual(recovery.last_epoch, 0)

    def test_offline_recovery_permit_is_bound_to_new_device_nv_and_key(self):
        recovery = OfflineRecoveryAuthority(b"offline-migration-authority-key-32bytes!!")
        new_tpm = TpmFixture("ek-authorized", nv_platform_created=True, nv_raw_counter=101)
        new_key = new_tpm.create_hmac_key(b"K3")
        permit = recovery.issue(
            old_ek=self.old_tpm.ek_identity, old_nv_name=self.old_tpm.nv_name,
            old_nv_counter=self.old_tpm.nv_raw_counter, snapshot=self.registry_body,
            new_ek=new_tpm.ek_identity, new_nv_name=new_tpm.nv_name,
            new_nv_counter=new_tpm.nv_raw_counter, new_key_name=new_key, epoch=1,
        )
        other_tpm = TpmFixture("other-ek", nv_platform_created=True, nv_raw_counter=101)
        other_tpm.create_hmac_key(b"K3")
        with self.assertRaises(PermissionError):
            migrate_with_offline_authority(self.registry_body, other_tpm, permit, recovery)
        self.assertEqual(recovery.last_epoch, 0)

    def test_recovery_epoch_replay_is_rejected(self):
        recovery = OfflineRecoveryAuthority(b"offline-migration-authority-key-32bytes!!")
        new_tpm = TpmFixture("ek-once", nv_platform_created=True, nv_raw_counter=200)
        new_key = new_tpm.create_hmac_key(b"K3")
        permit = recovery.issue(
            old_ek=self.old_tpm.ek_identity, old_nv_name=self.old_tpm.nv_name,
            old_nv_counter=self.old_tpm.nv_raw_counter, snapshot=self.registry_body,
            new_ek=new_tpm.ek_identity, new_nv_name=new_tpm.nv_name,
            new_nv_counter=new_tpm.nv_raw_counter, new_key_name=new_key, epoch=1,
        )
        migrate_with_offline_authority(self.registry_body, new_tpm, permit, recovery)
        with self.assertRaises(PermissionError):
            migrate_with_offline_authority(self.registry_body, new_tpm, permit, recovery)
        self.assertEqual(recovery.last_epoch, 1)

    def test_missing_old_hmac_key_and_missing_external_recovery_authority_means_no_auto_recovery(self):
        self.old_tpm.clear()
        with self.assertRaises(PermissionError):
            verify_registry(self.old_envelope, self.old_tpm)
        self.assertIsNone(self.old_tpm.nv_raw_counter)
        replacement = TpmFixture("ek-unprovisioned-replacement")
        replacement.create_hmac_key(b"fresh but unrelated key")
        with self.assertRaises(PermissionError):
            verify_registry(self.old_envelope, replacement)


if __name__ == "__main__":
    unittest.main(verbosity=2)

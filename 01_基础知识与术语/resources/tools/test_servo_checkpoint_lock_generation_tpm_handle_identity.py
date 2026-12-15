#!/usr/bin/env python3
"""TPM persistent object handle identity and lifecycle recovery model.

This is a deterministic fake-TPM model. It exercises application policy around
TPM handles, Names, Startup and Clear; it is not a TPM implementation.
"""
from __future__ import annotations

import copy
import hashlib
import json
import unittest

OWNER = "owner"
PLATFORM = "platform"
ENDORSEMENT = "endorsement"


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


class FakeTPM:
    """Small state model with opaque test Names, not TCG Name computation."""

    def __init__(self, device_binding: str = "test-device-A") -> None:
        self.device_binding = device_binding
        self.transient: dict[int, dict[str, object]] = {}
        self.persistent: dict[int, dict[str, object]] = {}
        self.nv: dict[str, dict[str, object]] = {}
        self.next_transient = 0x80000000
        self.storage_seed_epoch = 1

    @staticmethod
    def _make_object(key_id: str, secret: bytes, hierarchy: str,
                     parent_qname: str) -> dict[str, object]:
        public = {
            "type": "keyedhash",
            "name_alg": "sha256",
            "attributes": ["fixedTPM", "fixedParent", "sign", "userWithAuth"],
            "key_id": key_id,
            "test_unique": hashlib.sha256(secret).hexdigest(),
        }
        name = hashlib.sha256(canonical(public)).hexdigest()
        qualified_name = hashlib.sha256(
            (parent_qname + ":" + name).encode("utf-8")
        ).hexdigest()
        return {
            "public": public,
            "name": name,
            "qualified_name": qualified_name,
            "hierarchy": hierarchy,
            "secret_for_test_only": bytes(secret),
        }

    def create_transient(self, key_id: str, secret: bytes,
                         hierarchy: str = OWNER,
                         parent_qname: str = "test-storage-parent") -> int:
        handle = self.next_transient
        self.next_transient += 1
        self.transient[handle] = self._make_object(key_id, secret, hierarchy, parent_qname)
        return handle

    def evict_control(self, transient_handle: int, persistent_handle: int) -> None:
        obj = self.transient.get(transient_handle)
        if obj is None:
            raise KeyError("transient handle missing")
        if persistent_handle in self.persistent:
            raise FileExistsError("persistent handle already occupied")
        self.persistent[persistent_handle] = copy.deepcopy(obj)

    def evict_persistent(self, persistent_handle: int) -> None:
        if persistent_handle not in self.persistent:
            raise KeyError("persistent handle missing")
        del self.persistent[persistent_handle]

    def read_public(self, persistent_handle: int) -> dict[str, object]:
        obj = self.persistent.get(persistent_handle)
        if obj is None:
            raise KeyError("persistent handle missing")
        return {
            "public": copy.deepcopy(obj["public"]),
            "name": obj["name"],
            "qualified_name": obj["qualified_name"],
            "hierarchy": obj["hierarchy"],
        }

    def get_persistent_handles(self) -> list[int]:
        return sorted(self.persistent)

    def create_nv(self, nv_name: str, platform_create: bool) -> None:
        if nv_name in self.nv:
            raise FileExistsError(nv_name)
        self.nv[nv_name] = {"platform_create": bool(platform_create), "value": 1}

    def startup(self) -> None:
        self.transient.clear()

    def clear(self) -> None:
        self.transient.clear()
        self.persistent = {
            handle: obj for handle, obj in self.persistent.items()
            if obj["hierarchy"] == PLATFORM
        }
        self.nv = {
            name: entry for name, entry in self.nv.items()
            if entry["platform_create"]
        }
        self.storage_seed_epoch += 1


def make_record(tpm: FakeTPM, handle: int, nv_name: str) -> dict[str, object]:
    public = tpm.read_public(handle)
    return {
        "device_binding": tpm.device_binding,
        "nv_index_name": nv_name,
        "persistent_handle": handle,
        "object_name": public["name"],
        "qualified_name": public["qualified_name"],
        "public_area": public["public"],
        "hierarchy": public["hierarchy"],
    }


def reconcile_key_object(tpm: FakeTPM, record: dict[str, object]) -> tuple[str, int | None]:
    """Verify device, witness and unique TPM object identity; handle is locator only."""
    if tpm.device_binding != record["device_binding"]:
        return "TPM_DEVICE_BINDING_MISMATCH", None
    if record["nv_index_name"] not in tpm.nv:
        return "WITNESS_INDEX_MISSING", None

    try:
        at_recorded_handle = tpm.read_public(int(record["persistent_handle"]))
    except KeyError:
        at_recorded_handle = None

    matches: list[int] = []
    for handle in tpm.get_persistent_handles():
        public = tpm.read_public(handle)
        if (public["name"] == record["object_name"]
                and public["qualified_name"] == record["qualified_name"]
                and public["public"] == record["public_area"]
                and public["hierarchy"] == record["hierarchy"]):
            matches.append(handle)

    if len(matches) > 1:
        return "DUPLICATE_OBJECT_IDENTITY_AMBIGUOUS", None
    if not matches:
        if at_recorded_handle is not None:
            return "RECORDED_HANDLE_REUSED_FOR_DIFFERENT_OBJECT", None
        return "PERSISTENT_OBJECT_MISSING", None

    found = matches[0]
    if at_recorded_handle is not None and found == int(record["persistent_handle"]):
        return "VERIFIED_AT_RECORDED_HANDLE", found
    return "SAME_OBJECT_FOUND_AT_NEW_HANDLE_UPDATE_LOCATOR", found


class PersistentObjectLifecycleTests(unittest.TestCase):
    def provision(self, tpm: FakeTPM | None = None):
        tpm = tpm or FakeTPM()
        tpm.create_nv("nv-name-witness-A", platform_create=True)
        transient = tpm.create_transient("registry-HMAC-K2", b"fixture-key-K2", OWNER)
        handle = 0x81010042
        tpm.evict_control(transient, handle)
        return tpm, transient, handle, make_record(tpm, handle, "nv-name-witness-A")

    def test_startup_flushes_transient_but_preserves_persistent_object(self):
        tpm, transient, handle, record = self.provision()
        self.assertIn(transient, tpm.transient)
        self.assertIn(handle, tpm.persistent)
        tpm.startup()
        self.assertNotIn(transient, tpm.transient)
        self.assertIn(handle, tpm.persistent)
        self.assertEqual(reconcile_key_object(tpm, record),
                         ("VERIFIED_AT_RECORDED_HANDLE", handle))

    def test_raw_handle_is_verified_against_name_qualified_name_and_public_area(self):
        tpm, _, handle, record = self.provision()
        public = tpm.read_public(handle)
        self.assertEqual(public["name"], record["object_name"])
        self.assertEqual(public["qualified_name"], record["qualified_name"])
        self.assertEqual(public["public"], record["public_area"])
        self.assertEqual(reconcile_key_object(tpm, record)[0], "VERIFIED_AT_RECORDED_HANDLE")

    def test_reused_persistent_handle_for_different_key_fails_closed(self):
        tpm, _, handle, record = self.provision()
        tpm.evict_persistent(handle)
        other = tpm.create_transient("unrelated-key", b"different-secret", OWNER)
        tpm.evict_control(other, handle)
        self.assertEqual(reconcile_key_object(tpm, record),
                         ("RECORDED_HANDLE_REUSED_FOR_DIFFERENT_OBJECT", None))

    def test_missing_persistent_object_fails_closed_without_old_key_fallback(self):
        tpm, _, handle, record = self.provision()
        tpm.evict_persistent(handle)
        self.assertEqual(reconcile_key_object(tpm, record),
                         ("PERSISTENT_OBJECT_MISSING", None))

    def test_same_object_at_new_handle_can_only_update_locator_after_unique_name_match(self):
        tpm, _, old_handle, record = self.provision()
        obj = copy.deepcopy(tpm.persistent[old_handle])
        tpm.evict_persistent(old_handle)
        new_handle = 0x81010043
        tpm.persistent[new_handle] = obj
        self.assertEqual(reconcile_key_object(tpm, record),
                         ("SAME_OBJECT_FOUND_AT_NEW_HANDLE_UPDATE_LOCATOR", new_handle))

    def test_duplicate_persistent_copies_with_same_identity_are_ambiguous(self):
        tpm, _, handle, record = self.provision()
        tpm.persistent[0x81010044] = copy.deepcopy(tpm.persistent[handle])
        self.assertEqual(reconcile_key_object(tpm, record),
                         ("DUPLICATE_OBJECT_IDENTITY_AMBIGUOUS", None))

    def test_persistent_slot_collision_is_not_overwritten(self):
        tpm, transient, handle, _ = self.provision()
        another = tpm.create_transient("another", b"another-secret", OWNER)
        with self.assertRaises(FileExistsError):
            tpm.evict_control(another, handle)
        self.assertEqual(tpm.persistent[handle]["public"]["key_id"], "registry-HMAC-K2")
        self.assertIn(another, tpm.transient)
        self.assertIn(transient, tpm.transient)

    def test_clear_removes_owner_objects_and_non_platform_nv_but_preserves_platform_objects(self):
        tpm = FakeTPM()
        tpm.create_nv("owner-nv-witness", platform_create=False)
        owner_transient = tpm.create_transient("owner-key", b"owner-secret", OWNER)
        owner_handle = 0x81010042
        tpm.evict_control(owner_transient, owner_handle)
        platform_transient = tpm.create_transient("platform-anchor", b"platform-secret", PLATFORM)
        platform_handle = 0x81810042
        tpm.evict_control(platform_transient, platform_handle)
        tpm.create_nv("platform-created-index", platform_create=True)
        tpm.clear()
        self.assertNotIn(owner_handle, tpm.persistent)
        self.assertIn(platform_handle, tpm.persistent)
        self.assertNotIn("owner-nv-witness", tpm.nv)
        self.assertIn("platform-created-index", tpm.nv)

    def test_platform_created_witness_does_not_rescue_missing_owner_hierarchy_key(self):
        tpm, _, handle, record = self.provision()
        tpm.clear()
        self.assertIn(record["nv_index_name"], tpm.nv)
        self.assertNotIn(handle, tpm.persistent)
        self.assertEqual(reconcile_key_object(tpm, record),
                         ("PERSISTENT_OBJECT_MISSING", None))

    def test_identical_nv_index_name_on_another_device_is_not_device_identity(self):
        _, _, handle, record = self.provision(FakeTPM("device-A-attested-id"))
        tpm_b = FakeTPM("device-B-attested-id")
        tpm_b.create_nv(record["nv_index_name"], platform_create=True)
        transient = tpm_b.create_transient("registry-HMAC-K2", b"fixture-key-K2", OWNER)
        tpm_b.evict_control(transient, handle)
        self.assertEqual(tpm_b.read_public(handle)["name"], record["object_name"])
        self.assertEqual(reconcile_key_object(tpm_b, record),
                         ("TPM_DEVICE_BINDING_MISMATCH", None))


if __name__ == "__main__":
    unittest.main(verbosity=2)

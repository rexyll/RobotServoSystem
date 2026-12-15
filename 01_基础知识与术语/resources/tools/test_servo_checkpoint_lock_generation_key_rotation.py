#!/usr/bin/env python3
"""Transactional HMAC key rotation for authenticated lock-generation registries.

The Keyring below is an in-memory test double, not TPM key storage.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
import unittest

DOMAIN = b"RobotServoSystem/lock-generation-registry/key-rotation/v1\x00"
REGISTRY = "lock-generation-registry.auth.json"
PREPARED_PREFIX = ".lock-generation-registry.rotation-"
NV_NAME = "000b" + "c" * 64
INITIAL_COUNTER = 0x1020304050607080


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def fixture_tpm_name(label: bytes) -> str:
    """A shape-compatible fixture identifier; not a real TPM-computed Name."""
    return "000b" + hashlib.sha256(label).hexdigest()


def seal_envelope(registry: dict, key_id: str, key: bytes,
                  nv_name: str, raw_counter: int) -> dict:
    payload = {
        "version": 1,
        "algorithm": "HMAC-SHA-256",
        "key_id": key_id,
        "witness": {
            "nv_index_name": nv_name,
            "raw_counter": raw_counter,
            "counter_policy": "TPMA_NV_ORDERLY_CLEAR",
        },
        "registry": registry,
    }
    tag = hmac.new(key, DOMAIN + canonical(payload), hashlib.sha256).hexdigest()
    return dict(payload, tag=tag)


class TestKeyring:
    STATES = {"active", "pending", "verify-only", "revoked"}

    def __init__(self, old_id: str, old_key: bytes):
        self.entries = {old_id: {"key": old_key, "state": "active"}}
        self.active_id = old_id

    def add_pending(self, key_id: str, key: bytes) -> None:
        if key_id in self.entries:
            raise ValueError("key ID already exists; IDs are immutable")
        if key_id == self.active_id or not isinstance(key, bytes) or len(key) < 32:
            raise ValueError("invalid new HMAC key")
        self.entries[key_id] = {"key": key, "state": "pending"}

    def resolve(self, key_id: str, allow_pending: bool = False) -> bytes:
        entry = self.entries.get(key_id)
        if entry is None or entry["state"] == "revoked":
            raise PermissionError("HMAC key unavailable or revoked")
        if entry["state"] == "pending" and not allow_pending:
            raise PermissionError("pending key cannot authenticate active registry")
        if entry["key"] is None:
            raise PermissionError("HMAC key material unavailable")
        return entry["key"]

    def activate_rotation(self, new_id: str) -> None:
        new = self.entries.get(new_id)
        if new is None or new["state"] != "pending":
            raise PermissionError("new HMAC key is not pending")
        old_id = self.active_id
        self.entries[old_id]["state"] = "verify-only"
        new["state"] = "active"
        self.active_id = new_id

    def reconcile_from_active_envelope(self, key_id: str) -> None:
        entry = self.entries.get(key_id)
        if entry is None or entry["state"] == "revoked":
            raise PermissionError("active envelope key is unavailable")
        if entry["state"] == "pending":
            self.activate_rotation(key_id)
        elif entry["state"] == "verify-only":
            raise PermissionError("active envelope refers to verify-only key")
        elif entry["state"] == "active":
            self.active_id = key_id

    def revoke(self, key_id: str, retention_complete: bool = False) -> None:
        entry = self.entries.get(key_id)
        if entry is None:
            raise KeyError(key_id)
        if key_id == self.active_id or entry["state"] == "active":
            raise PermissionError("cannot revoke active signing key")
        if entry["state"] == "pending":
            raise PermissionError("pending key must be resolved or abandoned explicitly")
        if entry["state"] == "verify-only" and not retention_complete:
            raise PermissionError("old key is still in verification-retention window")
        entry["state"] = "revoked"
        entry["key"] = None


def verify_envelope(envelope: object, keyring: TestKeyring,
                    allow_pending: bool = False) -> dict:
    required = {"version", "algorithm", "key_id", "witness", "registry", "tag"}
    if not isinstance(envelope, dict) or set(envelope) != required:
        raise ValueError("envelope schema mismatch")
    if type(envelope["version"]) is not int or envelope["version"] != 1:
        raise ValueError("unsupported envelope version")
    if envelope["algorithm"] != "HMAC-SHA-256":
        raise ValueError("unsupported HMAC algorithm")
    witness = envelope["witness"]
    if not isinstance(witness, dict) or set(witness) != {
        "nv_index_name", "raw_counter", "counter_policy"
    }:
        raise ValueError("witness binding schema mismatch")
    if witness["counter_policy"] != "TPMA_NV_ORDERLY_CLEAR":
        raise ValueError("unsupported counter policy")
    if not isinstance(witness["nv_index_name"], str) or len(witness["nv_index_name"]) != 68:
        raise ValueError("invalid NV Index Name shape")
    bytes.fromhex(witness["nv_index_name"])
    if type(witness["raw_counter"]) is not int or not 0 <= witness["raw_counter"] < (1 << 64):
        raise ValueError("invalid raw counter")
    key = keyring.resolve(envelope["key_id"], allow_pending=allow_pending)
    payload = {k: v for k, v in envelope.items() if k != "tag"}
    expected = hmac.new(key, DOMAIN + canonical(payload), hashlib.sha256).hexdigest()
    if not isinstance(envelope["tag"], str) or not hmac.compare_digest(expected, envelope["tag"]):
        raise PermissionError("HMAC verification failed")
    registry = envelope["registry"]
    if not isinstance(registry, dict) or set(registry) != {
        "version", "revision", "active_generation", "inventory_digest"
    }:
        raise ValueError("registry schema mismatch")
    if type(registry["version"]) is not int or registry["version"] != 2:
        raise ValueError("unsupported registry schema version")
    if type(registry["revision"]) is not int or registry["revision"] < 1:
        raise ValueError("invalid revision")
    if type(registry["active_generation"]) is not int or registry["active_generation"] < 1:
        raise ValueError("invalid active generation")
    if not isinstance(registry["inventory_digest"], str) or len(registry["inventory_digest"]) != 64:
        raise ValueError("invalid inventory digest")
    bytes.fromhex(registry["inventory_digest"])
    return registry


def write_json(root: str, name: str, value: dict, exclusive: bool = True) -> None:
    path = os.path.join(root, name)
    flags = os.O_WRONLY | os.O_CREAT | (os.O_EXCL if exclusive else os.O_TRUNC)
    fd = os.open(path, flags, 0o600)
    try:
        raw = canonical(value)
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if n <= 0:
                raise OSError("short write")
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)


def read_json(root: str, name: str) -> dict:
    with open(os.path.join(root, name), "rb") as stream:
        value = json.loads(stream.read().decode("ascii"))
    if not isinstance(value, dict):
        raise ValueError("JSON root must be object")
    return value


def initial_registry() -> dict:
    return {
        "version": 2,
        "revision": 1,
        "active_generation": 1,
        "inventory_digest": hashlib.sha256(b"generation-inventory-v1").hexdigest(),
    }


def prepare_rotation(root: str, keyring: TestKeyring, new_id: str,
                     nv_name: str, raw_counter: int) -> str:
    current = read_json(root, REGISTRY)
    verify_envelope(current, keyring)
    if new_id == keyring.active_id:
        raise ValueError("rotation must use a distinct TPM key Name")
    entry = keyring.entries.get(new_id)
    if entry is None or entry["state"] != "pending":
        raise PermissionError("new key must be provisioned and pending before prepare")
    if current["witness"]["nv_index_name"] != nv_name or current["witness"]["raw_counter"] != raw_counter:
        raise PermissionError("current witness identity/value mismatch")
    candidate_registry = dict(current["registry"], revision=current["registry"]["revision"] + 1)
    prepared = seal_envelope(candidate_registry, new_id, keyring.resolve(new_id, allow_pending=True),
                             nv_name, raw_counter + 1)
    name = f"{PREPARED_PREFIX}{raw_counter + 1}.json"
    write_json(root, name, prepared)
    dfd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
    return name


def recover_rotation(root: str, keyring: TestKeyring,
                     observed_nv_name: str, observed_counter: int) -> str:
    current = read_json(root, REGISTRY)
    current_registry = verify_envelope(current, keyring, allow_pending=True)
    binding = current["witness"]
    if observed_nv_name != binding["nv_index_name"]:
        return "WITNESS_NAME_MISMATCH_FAIL_CLOSED"
    if type(observed_counter) is not int or not 0 <= observed_counter < (1 << 64):
        return "WITNESS_VALUE_INVALID_FAIL_CLOSED"
    bound = binding["raw_counter"]
    if observed_counter == bound:
        prepared_name = f"{PREPARED_PREFIX}{bound + 1}.json"
        return "CURRENT_WITH_PREPARED_ORPHAN" if os.path.exists(os.path.join(root, prepared_name)) else "CONSISTENT"
    if observed_counter < bound:
        return "REGISTRY_AHEAD_OF_WITNESS_FAIL_CLOSED"
    if observed_counter > bound + 1:
        return "WITNESS_GAP_FAIL_CLOSED"
    prepared_name = f"{PREPARED_PREFIX}{observed_counter}.json"
    try:
        prepared = read_json(root, prepared_name)
    except FileNotFoundError:
        return "WITNESS_AHEAD_PREPARED_MISSING_FAIL_CLOSED"
    except (OSError, ValueError):
        return "PREPARED_KEY_OR_MAC_UNAVAILABLE_FAIL_CLOSED"
    try:
        next_registry = verify_envelope(prepared, keyring, allow_pending=True)
    except (OSError, ValueError, PermissionError):
        return "PREPARED_KEY_OR_MAC_UNAVAILABLE_FAIL_CLOSED"
    if prepared["key_id"] == current["key_id"]:
        return "ROTATION_KEY_ID_NOT_CHANGED_FAIL_CLOSED"
    if prepared["witness"]["nv_index_name"] != observed_nv_name or prepared["witness"]["raw_counter"] != observed_counter:
        return "PREPARED_WITNESS_MISMATCH_FAIL_CLOSED"
    if next_registry["revision"] != current_registry["revision"] + 1:
        return "PREPARED_REVISION_MISMATCH_FAIL_CLOSED"
    if next_registry["active_generation"] != current_registry["active_generation"]:
        return "PREPARED_GENERATION_MISMATCH_FAIL_CLOSED"
    if next_registry["inventory_digest"] != current_registry["inventory_digest"]:
        return "PREPARED_INVENTORY_MISMATCH_FAIL_CLOSED"
    os.replace(os.path.join(root, prepared_name), os.path.join(root, REGISTRY))
    dfd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
    keyring.activate_rotation(prepared["key_id"])
    return "ROTATION_COMMITTED"


def reconcile_keyring_after_replace(root: str, keyring: TestKeyring,
                                    observed_nv_name: str, observed_counter: int) -> str:
    active = read_json(root, REGISTRY)
    verify_envelope(active, keyring, allow_pending=True)
    if active["witness"]["nv_index_name"] != observed_nv_name:
        return "WITNESS_NAME_MISMATCH_FAIL_CLOSED"
    if active["witness"]["raw_counter"] != observed_counter:
        return "WITNESS_COUNTER_MISMATCH_FAIL_CLOSED"
    if active["key_id"] in keyring.entries and keyring.entries[active["key_id"]]["state"] == "pending":
        keyring.activate_rotation(active["key_id"])
    return "KEYRING_STATE_RECONCILED"


class HmacKeyRotationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="servo-key-rotation-")
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.old_id = fixture_tpm_name(b"old keyed-hash public and sensitive object")
        self.new_id = fixture_tpm_name(b"new keyed-hash public and sensitive object")
        self.assertNotEqual(self.old_id, self.new_id)
        self.old_key = os.urandom(32)
        self.new_key = os.urandom(32)
        self.keyring = TestKeyring(self.old_id, self.old_key)
        self.keyring.add_pending(self.new_id, self.new_key)
        self.registry = initial_registry()
        initial = seal_envelope(self.registry, self.old_id, self.old_key, NV_NAME, INITIAL_COUNTER)
        write_json(self.root, REGISTRY, initial)

    def test_prepare_does_not_promote_or_rotate_before_counter_advances(self):
        prepared = prepare_rotation(self.root, self.keyring, self.new_id, NV_NAME, INITIAL_COUNTER)
        current = read_json(self.root, REGISTRY)
        self.assertEqual(current["key_id"], self.old_id)
        self.assertEqual(self.keyring.active_id, self.old_id)
        self.assertEqual(self.keyring.entries[self.new_id]["state"], "pending")
        self.assertTrue(os.path.exists(os.path.join(self.root, prepared)))
        self.assertEqual(recover_rotation(self.root, self.keyring, NV_NAME, INITIAL_COUNTER),
                         "CURRENT_WITH_PREPARED_ORPHAN")

    def test_rotation_commits_exact_next_snapshot_then_keeps_old_key_verify_only(self):
        prepare_rotation(self.root, self.keyring, self.new_id, NV_NAME, INITIAL_COUNTER)
        result = recover_rotation(self.root, self.keyring, NV_NAME, INITIAL_COUNTER + 1)
        self.assertEqual(result, "ROTATION_COMMITTED")
        active = read_json(self.root, REGISTRY)
        self.assertEqual(active["key_id"], self.new_id)
        self.assertEqual(active["registry"]["revision"], 2)
        self.assertEqual(self.keyring.active_id, self.new_id)
        self.assertEqual(self.keyring.entries[self.old_id]["state"], "verify-only")
        self.assertEqual(verify_envelope(active, self.keyring)["revision"], 2)

    def test_witness_advanced_but_new_key_missing_fails_closed_without_old_key_fallback(self):
        prepared = prepare_rotation(self.root, self.keyring, self.new_id, NV_NAME, INITIAL_COUNTER)
        self.keyring.entries[self.new_id]["key"] = None
        self.assertEqual(recover_rotation(self.root, self.keyring, NV_NAME, INITIAL_COUNTER + 1),
                         "PREPARED_KEY_OR_MAC_UNAVAILABLE_FAIL_CLOSED")
        active = read_json(self.root, REGISTRY)
        self.assertEqual(active["key_id"], self.old_id)
        self.assertEqual(active["registry"]["revision"], 1)
        self.assertTrue(os.path.exists(os.path.join(self.root, prepared)))
        self.assertEqual(self.keyring.active_id, self.old_id)

    def test_old_snapshot_replay_with_verify_only_key_is_stopped_by_monotonic_witness(self):
        with open(os.path.join(self.root, REGISTRY), "rb") as stream:
            old_raw = stream.read()
        prepare_rotation(self.root, self.keyring, self.new_id, NV_NAME, INITIAL_COUNTER)
        self.assertEqual(recover_rotation(self.root, self.keyring, NV_NAME, INITIAL_COUNTER + 1),
                         "ROTATION_COMMITTED")
        old_envelope = json.loads(old_raw.decode("ascii"))
        self.assertEqual(verify_envelope(old_envelope, self.keyring)["revision"], 1)
        write_json(self.root, REGISTRY, old_envelope, exclusive=False)
        current = read_json(self.root, REGISTRY)
        self.assertEqual(current["key_id"], self.old_id)
        self.assertEqual(current["witness"]["raw_counter"], INITIAL_COUNTER)
        self.assertGreater(INITIAL_COUNTER + 1, current["witness"]["raw_counter"])
        # The rotation recovery classifier observes the witness is ahead but has no next snapshot.
        self.assertEqual(recover_rotation(self.root, self.keyring, NV_NAME, INITIAL_COUNTER + 1),
                         "WITNESS_AHEAD_PREPARED_MISSING_FAIL_CLOSED")

    def test_replace_completed_but_keyring_state_not_promoted_can_be_reconciled(self):
        prepared = prepare_rotation(self.root, self.keyring, self.new_id, NV_NAME, INITIAL_COUNTER)
        os.replace(os.path.join(self.root, prepared), os.path.join(self.root, REGISTRY))
        dfd = os.open(self.root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
        self.assertEqual(self.keyring.active_id, self.old_id)
        self.assertEqual(self.keyring.entries[self.new_id]["state"], "pending")
        self.assertEqual(reconcile_keyring_after_replace(self.root, self.keyring, NV_NAME, INITIAL_COUNTER + 1),
                         "KEYRING_STATE_RECONCILED")
        self.assertEqual(self.keyring.active_id, self.new_id)
        self.assertEqual(self.keyring.entries[self.old_id]["state"], "verify-only")

    def test_old_key_cannot_be_revoked_before_retention_policy_allows_it(self):
        prepare_rotation(self.root, self.keyring, self.new_id, NV_NAME, INITIAL_COUNTER)
        recover_rotation(self.root, self.keyring, NV_NAME, INITIAL_COUNTER + 1)
        with self.assertRaises(PermissionError):
            self.keyring.revoke(self.new_id, retention_complete=True)
        with self.assertRaises(PermissionError):
            self.keyring.revoke(self.old_id, retention_complete=False)
        self.keyring.revoke(self.old_id, retention_complete=True)
        self.assertEqual(self.keyring.entries[self.old_id]["state"], "revoked")
        active = read_json(self.root, REGISTRY)
        self.assertEqual(verify_envelope(active, self.keyring)["revision"], 2)
        old = seal_envelope(self.registry, self.old_id, self.old_key, NV_NAME, INITIAL_COUNTER)
        with self.assertRaises(PermissionError):
            verify_envelope(old, self.keyring)

    def test_active_key_cannot_be_replaced_by_unknown_or_same_name_key(self):
        with self.assertRaises(ValueError):
            self.keyring.add_pending(self.old_id, os.urandom(32))
        with self.assertRaises(PermissionError):
            prepare_rotation(self.root, self.keyring, "unknown-key-name", NV_NAME, INITIAL_COUNTER)

    def test_verify_only_old_key_remains_verifier_but_cannot_become_active_signer(self):
        prepare_rotation(self.root, self.keyring, self.new_id, NV_NAME, INITIAL_COUNTER)
        self.assertEqual(recover_rotation(self.root, self.keyring, NV_NAME, INITIAL_COUNTER + 1),
                         "ROTATION_COMMITTED")
        old_envelope = seal_envelope(self.registry, self.old_id, self.old_key, NV_NAME, INITIAL_COUNTER)
        self.assertEqual(verify_envelope(old_envelope, self.keyring)["revision"], 1)
        with self.assertRaises(ValueError):
            self.keyring.add_pending(self.old_id, os.urandom(32))
        with self.assertRaises(PermissionError):
            prepare_rotation(self.root, self.keyring, self.old_id, NV_NAME, INITIAL_COUNTER + 1)
        self.assertEqual(self.keyring.active_id, self.new_id)
        self.assertEqual(self.keyring.entries[self.old_id]["state"], "verify-only")

    def test_key_name_and_mac_are_both_required_for_prepared_snapshot(self):
        prepared = prepare_rotation(self.root, self.keyring, self.new_id, NV_NAME, INITIAL_COUNTER)
        env = read_json(self.root, prepared)
        forged = dict(env, key_id=self.old_id)  # key ID is part of the MAC input
        write_json(self.root, prepared, forged, exclusive=False)
        self.assertEqual(recover_rotation(self.root, self.keyring, NV_NAME, INITIAL_COUNTER + 1),
                         "PREPARED_KEY_OR_MAC_UNAVAILABLE_FAIL_CLOSED")
        self.assertEqual(read_json(self.root, REGISTRY)["key_id"], self.old_id)

    def test_wrong_nv_name_and_counter_gap_fail_closed_during_rotation(self):
        prepare_rotation(self.root, self.keyring, self.new_id, NV_NAME, INITIAL_COUNTER)
        self.assertEqual(recover_rotation(self.root, self.keyring, "000b" + "d" * 64, INITIAL_COUNTER + 1),
                         "WITNESS_NAME_MISMATCH_FAIL_CLOSED")
        self.assertEqual(recover_rotation(self.root, self.keyring, NV_NAME, INITIAL_COUNTER + 2),
                         "WITNESS_GAP_FAIL_CLOSED")


if __name__ == "__main__":
    unittest.main(verbosity=2)

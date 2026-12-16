"""Deterministic tests for cross-host lease and fencing protocol properties."""
from __future__ import annotations
import unittest

from servo_distributed_writer_fencing_model import (
    FenceNotInstalled,
    FencedResourceModel,
    LeaseAuthorityModel,
    OperationReplayConflict,
    StaleFence,
    UnconditionalNVIncrementModel,
    UnfencedSideEffectModel,
)

class DistributedWriterFencingTests(unittest.TestCase):
    def test_expired_lease_can_be_reassigned_while_old_process_remains_alive(self) -> None:
        authority = LeaseAuthorityModel()
        old_owner = authority.acquire("host-a", now=100.0, ttl=10.0)
        old_process_alive = True
        new_owner = authority.acquire("host-b", now=111.0, ttl=10.0)
        self.assertTrue(old_process_alive)
        self.assertFalse(authority.is_valid(old_owner, now=111.0))
        self.assertTrue(authority.is_valid(new_owner, now=111.0))
        self.assertGreater(new_owner.fencing_token, old_owner.fencing_token)

    def test_client_side_lease_check_does_not_fence_later_tpm_command(self) -> None:
        authority = LeaseAuthorityModel()
        old_owner = authority.acquire("host-a", now=0.0, ttl=10.0)
        self.assertTrue(authority.is_valid(old_owner, now=9.0))
        new_owner = authority.acquire("host-b", now=11.0, ttl=10.0)
        self.assertFalse(authority.is_valid(old_owner, now=11.0))
        # The NV increment interface has no application epoch parameter.
        tpm = UnconditionalNVIncrementModel(initial=100)
        self.assertEqual(tpm.increment(), 101)  # delayed host A request
        self.assertEqual(tpm.increment(), 102)  # current host B request
        self.assertEqual(tpm.value, 102)
        self.assertGreater(new_owner.fencing_token, old_owner.fencing_token)

    def test_unfenced_resource_accepts_stale_owner_after_takeover(self) -> None:
        authority = LeaseAuthorityModel()
        old_owner = authority.acquire("host-a", now=0.0, ttl=5.0)
        new_owner = authority.acquire("host-b", now=6.0, ttl=5.0)
        resource = UnfencedSideEffectModel()
        resource.apply(old_owner.owner, old_owner.fencing_token, "old-write")
        resource.apply(new_owner.owner, new_owner.fencing_token, "new-write")
        self.assertEqual(resource.value, 2)
        self.assertEqual(resource.accepted[0][1], old_owner.fencing_token)

    def test_activated_new_epoch_rejects_stale_owner(self) -> None:
        authority = LeaseAuthorityModel()
        old_owner = authority.acquire("host-a", now=0.0, ttl=5.0)
        resource = FencedResourceModel()
        resource.activate_epoch(old_owner.fencing_token)
        resource.apply(old_owner.fencing_token, "old-before-takeover")
        new_owner = authority.acquire("host-b", now=6.0, ttl=5.0)
        resource.activate_epoch(new_owner.fencing_token)
        with self.assertRaises(StaleFence):
            resource.apply(old_owner.fencing_token, "delayed-old-write")
        result, replayed = resource.apply(new_owner.fencing_token, "new-owner-write")
        self.assertEqual(result, 2)
        self.assertFalse(replayed)
        self.assertEqual(resource.high_water, new_owner.fencing_token)

    def test_new_epoch_must_be_activated_before_resource_effect(self) -> None:
        resource = FencedResourceModel()
        resource.activate_epoch(5)
        with self.assertRaises(FenceNotInstalled):
            resource.apply(6, "not-yet-activated")

    def test_same_epoch_multiple_operations_and_exact_replay_are_idempotent(self) -> None:
        resource = FencedResourceModel()
        resource.activate_epoch(7)
        first, replayed_first = resource.apply(7, "op-1")
        replayed, replayed_flag = resource.apply(7, "op-1")
        second, replayed_second = resource.apply(7, "op-2")
        self.assertEqual(first, 1)
        self.assertEqual(replayed, first)
        self.assertTrue(replayed_flag)
        self.assertEqual(second, 2)
        self.assertFalse(replayed_first)
        self.assertFalse(replayed_second)
        self.assertEqual(resource.value, 2)

    def test_operation_id_cannot_be_replayed_under_new_epoch(self) -> None:
        resource = FencedResourceModel()
        resource.activate_epoch(3)
        resource.apply(3, "same-operation")
        resource.activate_epoch(4)
        with self.assertRaises(OperationReplayConflict):
            resource.apply(4, "same-operation")

    def test_fencing_high_water_survives_snapshot_restore(self) -> None:
        resource = FencedResourceModel()
        resource.activate_epoch(8)
        resource.apply(8, "committed-at-8")
        restored = FencedResourceModel.from_snapshot(resource.snapshot())
        with self.assertRaises(StaleFence):
            restored.apply(7, "stale-after-restart")
        self.assertEqual(restored.high_water, 8)

if __name__ == "__main__":
    unittest.main(verbosity=2)

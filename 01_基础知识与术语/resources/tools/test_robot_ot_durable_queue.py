import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from robot_ot_durable_queue import (
    QueueLeaseLost,
    QueuePayloadConflict,
    SQLiteDurableQueue,
)


TOOLS = Path(__file__).resolve().parent
RECOVERY_SCRIPT = TOOLS / "simulate_robot_ot_durable_queue_recovery.py"


class DurableQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.db = Path(self.temp_dir.name) / "queue.sqlite"

    def test_database_uses_wal_and_full_synchronous(self):
        with SQLiteDurableQueue(self.db) as queue:
            self.assertEqual(queue.journal_mode, "wal")
            self.assertEqual(queue.synchronous, 2)
            self.assertTrue(queue.integrity_check()["ok"])

    def test_enqueue_is_idempotent_and_rejects_event_id_payload_conflict(self):
        with SQLiteDurableQueue(self.db) as queue:
            self.assertTrue(queue.enqueue("evt-1", {"x": 1}))
            self.assertFalse(queue.enqueue("evt-1", {"x": 1}))
            with self.assertRaises(QueuePayloadConflict):
                queue.enqueue("evt-1", {"x": 2})
            self.assertEqual(queue.counts()["total"], 1)

    def test_expired_lease_is_reclaimed_and_stale_token_is_fenced(self):
        with SQLiteDurableQueue(self.db) as queue:
            queue.enqueue("evt-1", {"x": 1}, now=100.0)
            first = queue.claim_next("worker-a", lease_seconds=5, now=100.0)
            self.assertEqual(first["attempts"], 1)
            with self.assertRaises(QueueLeaseLost):
                queue.acknowledge("evt-1", first["lease_token"], now=106.0)
            self.assertEqual(queue.recover_expired_leases(now=106.0), 1)
            second = queue.claim_next("worker-b", lease_seconds=5, now=107.0)
            self.assertEqual(second["attempts"], 2)
            with self.assertRaises(QueueLeaseLost):
                queue.acknowledge("evt-1", first["lease_token"], now=108.0)
            self.assertTrue(queue.acknowledge("evt-1", second["lease_token"], now=108.0))
            self.assertFalse(queue.acknowledge("evt-1", second["lease_token"], now=109.0))
            self.assertEqual(queue.get_event("evt-1")["state"], "acked")

    def test_simulated_sink_uses_event_id_as_idempotency_key(self):
        with SQLiteDurableQueue(self.db) as queue:
            self.assertTrue(queue.record_sink_effect("evt-1", {"x": 1}, now=10))
            self.assertFalse(queue.record_sink_effect("evt-1", {"x": 1}, now=11))
            with self.assertRaises(QueuePayloadConflict):
                queue.record_sink_effect("evt-1", {"x": 99}, now=12)
            self.assertEqual(queue.counts()["sink_receipts"], 1)

    def test_uncommitted_enqueue_is_rolled_back_after_abrupt_process_exit(self):
        with SQLiteDurableQueue(self.db):
            pass
        result = subprocess.run([
            sys.executable, str(RECOVERY_SCRIPT), "--worker", "--db", str(self.db),
            "--crash-at", "before-enqueue-commit", "--event-id", "evt-uncommitted",
            "--payload-json", json.dumps({"x": 1}),
        ], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 74, result.stderr)
        with SQLiteDurableQueue(self.db) as queue:
            self.assertIsNone(queue.get_event("evt-uncommitted"))
            self.assertTrue(queue.integrity_check()["ok"])

    def test_full_recovery_demo_covers_all_crash_windows(self):
        report_path = Path(self.temp_dir.name) / "recovery-report.json"
        result = subprocess.run([
            sys.executable, str(RECOVERY_SCRIPT), "--demo",
            "--db", str(self.db), "--output", str(report_path),
        ], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertTrue(report["all_expected_behaviors_observed"])
        self.assertEqual(report["storage"]["journal_mode"], "wal")
        self.assertEqual(report["storage"]["synchronous"], 2)
        self.assertFalse(report["scenarios"]["uncommitted_enqueue"]["event_present_after_restart"])
        side_effect = report["scenarios"]["crash_after_sink_effect_before_ack"]
        self.assertEqual(side_effect["delivery_attempts"], 2)
        self.assertEqual(side_effect["sink_receipts_after_retry"], 2)
        self.assertEqual(report["scenarios"]["crash_after_ack_commit"]["event_state_after_restart"], "acked")

    def test_claim_returns_none_when_only_acked_events_remain(self):
        with SQLiteDurableQueue(self.db) as queue:
            queue.enqueue("evt-1", {"x": 1})
            claimed = queue.claim_next("worker", lease_seconds=10)
            queue.acknowledge("evt-1", claimed["lease_token"])
            self.assertIsNone(queue.claim_next("worker", lease_seconds=10))


if __name__ == "__main__":
    unittest.main()

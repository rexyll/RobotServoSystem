import unittest

from generate_robot_ot_synthetic_telemetry import build_records
from simulate_robot_ot_poc_pipeline import run_pipeline, validate_event


class PipelineSimulationTests(unittest.TestCase):
    def test_normal_pipeline_fans_out_without_control_writes(self):
        rows, _ = build_records(10, "normal", seed=4)
        accepted, summary = run_pipeline(rows)
        self.assertEqual(len(accepted), 10)
        self.assertEqual(summary["fanout_deliveries"], 30)
        self.assertEqual(summary["control_write_count"], 0)
        self.assertEqual(summary["network_calls"], 0)

    def test_duplicate_events_are_idempotently_filtered(self):
        rows, _ = build_records(10, "duplicate", seed=4)
        accepted, summary = run_pipeline(rows)
        self.assertEqual(summary["duplicates"], 2)
        self.assertEqual(len(accepted), 10)

    def test_outage_buffer_replay_and_capacity_limit(self):
        rows, _ = build_records(8, "normal", seed=4)
        accepted, summary = run_pipeline(rows, queue_capacity=2, outage_start=1, outage_count=5)
        self.assertEqual(summary["replayed_after_outage"], 2)
        self.assertEqual(summary["dropped_queue_full"], 3)
        self.assertEqual(len(accepted), 5)

    def test_invalid_schema_is_rejected(self):
        rows, _ = build_records(4, "corrupt_schema", seed=4)
        accepted, summary = run_pipeline(rows)
        self.assertEqual(summary["rejected"], 1)
        self.assertEqual(len(accepted), 3)

    def test_schema_validator_rejects_missing_provenance(self):
        rows, _ = build_records(1, "normal", seed=4)
        rows[0]["data_origin"] = "production"
        self.assertIn("SYNTHETIC_PROVENANCE_REQUIRED", validate_event(rows[0]))

    def test_secret_and_control_fields_are_rejected(self):
        rows, _ = build_records(1, "normal", seed=4)
        rows[0]["payload"]["password"] = "not-a-real-password"
        rows[0]["payload"]["motion_command"] = "move"
        errors = validate_event(rows[0])
        self.assertIn("SECRET_FIELD_PROHIBITED", errors)
        self.assertIn("CONTROL_COMMAND_FIELD_PROHIBITED", errors)

    def test_drop_scenario_reports_sequence_gaps(self):
        rows, _ = build_records(11, "drop", seed=4)
        _, summary = run_pipeline(rows)
        self.assertEqual(summary["sequence_gaps"], 2)
        self.assertEqual(summary["result"], "partial")

    def test_partial_quality_is_quarantined_from_accepted_fanout(self):
        rows, _ = build_records(3, "normal", seed=4)
        rows[0]["quality_status"] = "partial"
        accepted, summary = run_pipeline(rows)
        self.assertEqual(summary["partial"], 1)
        self.assertEqual(len(accepted), 2)
        self.assertEqual(len(summary["partial_event_ids"]), 1)
        self.assertEqual(summary["fanout_deliveries"], 6)

    def test_naive_timestamp_without_timezone_is_rejected(self):
        rows, _ = build_records(1, "normal", seed=4)
        rows[0]["occurred_at"] = "2026-12-08T00:00:00.000"
        self.assertIn("INVALID_OCCURRED_AT", validate_event(rows[0]))

    def test_out_of_order_is_counted(self):
        rows, _ = build_records(10, "out_of_order", seed=4)
        _, summary = run_pipeline(rows)
        self.assertGreater(summary["out_of_order"], 0)


if __name__ == "__main__":
    unittest.main()

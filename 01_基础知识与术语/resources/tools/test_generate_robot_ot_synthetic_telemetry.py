import unittest

from generate_robot_ot_synthetic_telemetry import build_records


class SyntheticTelemetryTests(unittest.TestCase):
    def test_generation_is_deterministic_and_tagged(self):
        first, _ = build_records(8, "normal", seed=12)
        second, _ = build_records(8, "normal", seed=12)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 8)
        self.assertTrue(all(row["data_origin"] == "SYNTHETIC" for row in first))
        self.assertTrue(all(row["evidence_class"] == "synthetic" for row in first))
        self.assertTrue(all(row["read_only"] is True for row in first))

    def test_duplicate_scenario_preserves_event_identity(self):
        rows, summary = build_records(10, "duplicate", seed=2)
        self.assertEqual(summary["duplicated"], 2)
        self.assertEqual(rows[4]["event_id"], rows[5]["event_id"])

    def test_drop_scenario_is_deterministic(self):
        rows, summary = build_records(10, "drop", seed=2)
        self.assertEqual(summary["dropped"], 2)
        self.assertEqual(len(rows), 8)

    def test_out_of_order_scenario_reorders_sequence(self):
        rows, _ = build_records(10, "out_of_order", seed=2)
        self.assertNotEqual([r["sequence_no"] for r in rows], sorted(r["sequence_no"] for r in rows))

    def test_clock_skew_is_visible(self):
        rows, _ = build_records(3, "clock_skew", seed=2)
        self.assertTrue(all(r["time_quality"]["status"] == "degraded" for r in rows))
        self.assertTrue(all(r["time_quality"]["offset_ms"] == 275 for r in rows))

    def test_corrupt_schema_scenario_is_rejected_by_schema_validator(self):
        from simulate_robot_ot_poc_pipeline import validate_event
        rows, _ = build_records(4, "corrupt_schema", seed=2)
        self.assertIn("UNSUPPORTED_SCHEMA_VERSION", validate_event(rows[0]))

    def test_invalid_count_is_rejected(self):
        with self.assertRaises(ValueError):
            build_records(-1, "normal", seed=1)


if __name__ == "__main__":
    unittest.main()

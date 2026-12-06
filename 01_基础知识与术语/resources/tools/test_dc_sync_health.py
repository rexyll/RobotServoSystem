import unittest

from dc_sync_health import Limits, classify


LIMITS = Limits(
    dc_soft_ns=100,
    dc_hard_ns=500,
    drift_soft_ppb=10,
    drift_hard_ppb=50,
    host_lateness_soft_ns=1000,
    host_lateness_hard_ns=5000,
    max_sample_age_ns=1_000_000,
    max_pdo_freshness_cycles=0,
    consecutive_soft_samples=2,
    drive_latch_hard_ns=100,
    axis_skew_hard_ns=80,
)


def row(**changes):
    data = {
        "sample_age_ns": "100",
        "dc_offset_ns": "20",
        "estimated_drift_ppb": "2",
        "host_deadline_lateness_ns": "50",
        "pdo_freshness_cycles": "0",
        "drive_latch_phase_ns": "10",
        "axis_skew_ns": "5",
        "wkc_ok": "true",
        "dc_sync_ok": "true",
        "reference_clock_ok": "true",
    }
    data.update({k: str(v) for k, v in changes.items()})
    return data


class HealthTests(unittest.TestCase):
    def test_healthy(self):
        self.assertEqual(classify(row(), LIMITS)["state"], "HEALTHY")

    def test_missing_measurement_is_unknown(self):
        self.assertEqual(classify({"sample_age_ns": "1"}, LIMITS)["state"], "UNKNOWN")

    def test_stale_sample_is_unknown(self):
        self.assertEqual(classify(row(sample_age_ns=2_000_000), LIMITS)["state"], "UNKNOWN")

    def test_dc_sync_fault(self):
        self.assertEqual(classify(row(dc_sync_ok="false"), LIMITS)["state"], "UNSYNCHRONIZED")

    def test_host_deadline_fault_is_separate(self):
        self.assertEqual(classify(row(host_deadline_lateness_ns=6000), LIMITS)["state"],
                         "HOST_DEADLINE_FAULT")

    def test_soft_limit_uses_consecutive_samples(self):
        first = classify(row(dc_offset_ns=150), LIMITS)
        self.assertEqual(first["state"], "HEALTHY")
        second = classify(row(dc_offset_ns=150), LIMITS, first["soft_streak"])
        self.assertEqual(second["state"], "DEGRADED")

    def test_drive_latch_fault_is_separate(self):
        self.assertEqual(classify(row(drive_latch_phase_ns=120), LIMITS)["state"],
                         "DRIVE_EXECUTION_FAULT")

    def test_axis_skew_fault_is_separate(self):
        self.assertEqual(classify(row(axis_skew_ns=90), LIMITS)["state"],
                         "DRIVE_EXECUTION_FAULT")

    def test_invalid_threshold_order(self):
        bad = Limits(500, 100, 1, 2, 3, 4, 100, 0)
        with self.assertRaises(ValueError):
            bad.validate()


if __name__ == "__main__":
    unittest.main()

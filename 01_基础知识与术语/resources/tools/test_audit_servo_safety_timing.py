import unittest

from audit_servo_safety_timing import (
    SafetyDecisionRequired,
    audit_policy_rows,
    audit_timing_rows,
    resolve_stop_profile,
)


def timing_row(path="A1", axis="A1", stage="S1", order="1", value="5", limit="100", **overrides):
    row = {
        "system_safety_function_id": "SF-STOP",
        "measure_kind": "safety-response",
        "path_id": path,
        "axis_id": axis,
        "required_terminal_state": "STO_ACTIVE",
        "sequence_order": order,
        "concurrency_group": "SERIAL",
        "stage_id": stage,
        "stage_name": stage,
        "component_id": "COMP-" + stage,
        "stage_max_ms": value,
        "requirement_limit_ms": limit,
        "operating_corner_id": "CORNER-1",
        "data_basis": "certified",
        "evidence_id": "CERT-1",
        "configuration_id": "CFG-1",
    }
    row.update(overrides)
    return row


def policy_row(request="ESTOP", rank="1", profile="SS1_TO_STO", **overrides):
    row = {
        "system_safety_function_id": "SF-STOP",
        "request_id": request,
        "priority_rank": rank,
        "stop_profile": profile,
        "scope": "robot-cell",
        "conflict_domain": "GROUP_STOP",
        "conflict_resolution_profile": "",
        "reset_condition": "manual_reset_after_safe_state",
        "srs_action_ref": "SRS-SF-STOP-01",
        "configuration_id": "SAFETY-PROJECT-R1",
        "evidence_id": "SAFETY-MANUAL-1",
        "review_status": "approved",
    }
    row.update(overrides)
    return row


def error_codes(report):
    return {item["code"] for item in report["errors"]}


def warning_codes(report):
    return {item["code"] for item in report["warnings"]}


class TimingAuditTests(unittest.TestCase):
    def test_serial_stages_are_summed(self):
        report = audit_timing_rows([
            timing_row(stage="S1", order="1", value="5"),
            timing_row(stage="S2", order="2", value="7"),
        ])
        self.assertTrue(report["ok"])
        self.assertEqual(report["summary"][0]["worst_path_time_ms"], 12.0)

    def test_concurrent_stages_at_same_order_use_maximum_not_sum(self):
        report = audit_timing_rows([
            timing_row(stage="PLC", order="1", value="8", concurrency_group="PARALLEL-A"),
            timing_row(stage="BRAKE", order="1", value="20", concurrency_group="PARALLEL-A"),
            timing_row(stage="JOIN", order="2", value="3"),
        ])
        self.assertTrue(report["ok"])
        self.assertEqual(report["summary"][0]["worst_path_time_ms"], 23.0)

    def test_group_uses_slowest_axis_path_not_sum_or_average(self):
        report = audit_timing_rows([
            timing_row(path="A1", axis="A1", stage="A", value="20"),
            timing_row(path="A2", axis="A2", stage="B", value="55"),
        ])
        self.assertTrue(report["ok"])
        self.assertEqual(report["summary"][0]["worst_path_time_ms"], 55.0)
        self.assertEqual(report["summary"][0]["critical_axis_id"], "A2")

    def test_budget_exceedance_is_error(self):
        report = audit_timing_rows([timing_row(value="101", limit="100")])
        self.assertIn("TIME_BUDGET_EXCEEDED", error_codes(report))

    def test_duplicate_stage_in_path_is_error(self):
        report = audit_timing_rows([
            timing_row(stage="S1", value="5"),
            timing_row(stage="S1", order="2", value="7"),
        ])
        self.assertIn("DUPLICATE_STAGE_ID", error_codes(report))

    def test_inconsistent_limits_in_path_are_error(self):
        report = audit_timing_rows([
            timing_row(stage="S1", order="1", value="5", limit="100"),
            timing_row(stage="S2", order="2", value="7", limit="120"),
        ])
        self.assertIn("INCONSISTENT_PATH_LIMIT", error_codes(report))

    def test_ambiguous_parallel_group_is_error(self):
        report = audit_timing_rows([
            timing_row(stage="S1", order="1", value="5", concurrency_group="PAR-A"),
            timing_row(stage="S2", order="1", value="7", concurrency_group="PAR-B"),
        ])
        self.assertIn("AMBIGUOUS_PARALLEL_GROUP", error_codes(report))

    def test_negative_time_is_error(self):
        report = audit_timing_rows([timing_row(value="-1")])
        self.assertIn("INVALID_TIME_VALUE", error_codes(report))

    def test_synthetic_inputs_are_flagged_as_warning(self):
        report = audit_timing_rows([timing_row(data_basis="synthetic", evidence_id="SYNTHETIC", configuration_id="SYNTHETIC")])
        self.assertIn("NON_VALIDATED_TIME_BASIS", warning_codes(report))


class ArbitrationTests(unittest.TestCase):
    def test_lower_numeric_rank_wins(self):
        policy = [policy_row("ESTOP", "1", "ESTOP_PROFILE"), policy_row("GUARD", "2", "GUARD_PROFILE")]
        result = resolve_stop_profile(["GUARD", "ESTOP"], policy)
        self.assertEqual(result["selected_profile"], "ESTOP_PROFILE")
        self.assertEqual(result["priority_rank"], 1)

    def test_latched_request_prevents_silent_downgrade(self):
        policy = [policy_row("ESTOP", "1", "ESTOP_PROFILE"), policy_row("GUARD", "2", "GUARD_PROFILE")]
        result = resolve_stop_profile(["GUARD"], policy, latched_request_ids=["ESTOP"])
        self.assertEqual(result["selected_profile"], "ESTOP_PROFILE")
        self.assertIn("ESTOP", result["all_latched_request_ids"])

    def test_conflicting_same_rank_without_fallback_fails_closed(self):
        policy = [policy_row("E1", "1", "PROFILE_A"), policy_row("E2", "1", "PROFILE_B")]
        with self.assertRaises(SafetyDecisionRequired):
            resolve_stop_profile(["E1", "E2"], policy)

    def test_conflicting_same_rank_uses_explicit_common_profile(self):
        policy = [
            policy_row("E1", "1", "PROFILE_A", conflict_resolution_profile="APPROVED_FALLBACK"),
            policy_row("E2", "1", "PROFILE_B", conflict_resolution_profile="APPROVED_FALLBACK"),
        ]
        result = resolve_stop_profile(["E1", "E2"], policy)
        self.assertTrue(result["conflict_resolution_used"])
        self.assertEqual(result["selected_profile"], "APPROVED_FALLBACK")

    def test_tbd_conflict_profile_fails_closed(self):
        policy = [
            policy_row("E1", "1", "PROFILE_A", conflict_resolution_profile="TBD_APPROVED_FALLBACK"),
            policy_row("E2", "1", "PROFILE_B", conflict_resolution_profile="TBD_APPROVED_FALLBACK"),
        ]
        with self.assertRaises(SafetyDecisionRequired):
            resolve_stop_profile(["E1", "E2"], policy)

    def test_unapproved_policy_cannot_resolve(self):
        with self.assertRaises(SafetyDecisionRequired):
            resolve_stop_profile(["ESTOP"], [policy_row(review_status="draft")])

    def test_unknown_request_is_rejected(self):
        with self.assertRaises(ValueError):
            resolve_stop_profile(["UNKNOWN"], [policy_row()])

    def test_empty_request_set_returns_none(self):
        self.assertIsNone(resolve_stop_profile([], [policy_row()]))

    def test_policy_audit_reports_unapproved_mapping(self):
        report = audit_policy_rows([policy_row(review_status="draft")])
        self.assertIn("POLICY_NOT_APPROVED", warning_codes(report))


if __name__ == "__main__":
    unittest.main(verbosity=2)

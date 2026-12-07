import unittest

from audit_robot_ssm import (
    audit_response_rows,
    audit_speed_envelope_rows,
    audit_transition_rows,
)


def response_row(component="SENSOR", order="1", delay="5", **updates):
    row = {
        "scenario_id": "SCN-1", "configuration_id": "CFG-1",
        "path_id": "SSM-PATH", "phase_order": order,
        "concurrency_group": "SERIAL", "component_id": component,
        "component_name": component, "delay_max_ms": delay,
        "data_basis": "measured", "evidence_id": "EVID-1",
        "clock_id": "CLOCK-1", "measurement_or_calculation_ref": "TRACE-1",
    }
    row.update(updates)
    return row


def speed_row(distance="500", speed="100", **updates):
    row = {
        "profile_id": "PROFILE-1", "scenario_id": "SCN-1",
        "configuration_id": "CFG-1", "pose_class": "POSE-1",
        "payload_tool_class": "PAYLOAD-1", "approach_direction": "+X",
        "external_axis_state": "PARKED",
        "available_distance_lower_mm": distance,
        "speed_limit_upper_mm_s": speed,
        "monitored_speed_point_set": "TCP;ELBOW;TOOL;AXES",
        "stop_function": "SS1",
        "stopping_time_upper_ms": "250",
        "stopping_distance_upper_mm": "300",
        "validity_basis": "validated-measurement",
        "evidence_id": "EVID-1", "review_status": "approved",
    }
    row.update(updates)
    return row


def transition_row(source, event, target, **updates):
    row = {
        "from_state": source, "event": event,
        "guard_condition": "approved_guard",
        "to_state": target,
        "ordinary_motion_request": "request",
        "safety_monitored_speed_state": "active",
        "protective_field_state": "retain_large_field",
        "fail_safe_action": "protective_stop_and_latch",
        "automatic_restart_allowed": "no",
        "risk_assessment_ref": "RA-1", "srs_ref": "SRS-1",
        "evidence_id": "EVID-1", "review_status": "approved",
    }
    row.update(updates)
    return row


class ResponseBudgetTests(unittest.TestCase):
    def test_serial_response_stages_are_summed(self):
        report = audit_response_rows([
            response_row("SENSOR", "1", "10"),
            response_row("SAFETY_LOGIC", "2", "5"),
            response_row("ROBOT", "3", "15"),
        ])
        self.assertTrue(report["ok"])
        self.assertEqual(report["paths"][0]["total_max_path_ms"], 30.0)

    def test_parallel_detection_stages_take_maximum(self):
        report = audit_response_rows([
            response_row("PSD", "1", "20", concurrency_group="PARALLEL"),
            response_row("TRACK", "1", "15", concurrency_group="PARALLEL"),
            response_row("LOGIC", "2", "5"),
        ])
        self.assertTrue(report["ok"])
        self.assertEqual(report["paths"][0]["total_max_path_ms"], 25.0)

    def test_ambiguous_concurrency_fails(self):
        report = audit_response_rows([
            response_row("A", "1", "10", concurrency_group="PAR-A"),
            response_row("B", "1", "20", concurrency_group="PAR-B"),
        ])
        self.assertIn("AMBIGUOUS_CONCURRENCY", {e["code"] for e in report["errors"]})

    def test_tbd_evidence_is_warning(self):
        report = audit_response_rows([response_row(evidence_id="TBD", data_basis="TBD")])
        self.assertIn("TIMING_TRACEABILITY_INCOMPLETE", {w["code"] for w in report["warnings"]})
        self.assertIn("TIMING_NOT_VALIDATED", {w["code"] for w in report["warnings"]})


class SpeedEnvelopeTests(unittest.TestCase):
    def test_speed_limit_is_monotonic_with_distance(self):
        report = audit_speed_envelope_rows([
            speed_row("300", "80"),
            speed_row("500", "120"),
            speed_row("800", "180"),
        ])
        self.assertTrue(report["ok"])

    def test_speed_must_not_increase_when_distance_decreases(self):
        report = audit_speed_envelope_rows([
            speed_row("300", "120"),
            speed_row("500", "100"),
        ])
        self.assertIn("NON_MONOTONIC_SPEED_ENVELOPE", {e["code"] for e in report["errors"]})

    def test_tbd_speed_does_not_produce_valid_profile(self):
        report = audit_speed_envelope_rows([speed_row("TBD", "100")])
        self.assertFalse(report["ok"])

    def test_unapproved_profile_is_warning(self):
        report = audit_speed_envelope_rows([speed_row(review_status="draft")])
        self.assertIn("SPEED_PROFILE_NOT_APPROVED", {w["code"] for w in report["warnings"]})


class TransitionPolicyTests(unittest.TestCase):
    def required_transitions(self):
        return [
            transition_row("REDUCED_SPEED_PENDING", "reduced_speed_confirmed", "REDUCED_SPEED_MONITORED",
                           guard_condition="actual_speed_confirmed_within_validated_limit",
                           safety_monitored_speed_state="active",
                           protective_field_state="only_after_confirmed_speed"),
            transition_row("ANY_ACTIVE", "sensor_track_or_comms_fault", "PROTECTIVE_STOP_LATCHED"),
            transition_row("REDUCED_SPEED_PENDING", "speed_timeout_or_invalid_data", "PROTECTIVE_STOP_LATCHED"),
            transition_row("REDUCED_SPEED_MONITORED", "separation_violation_or_overspeed", "PROTECTIVE_STOP_LATCHED"),
        ]

    def test_complete_fail_safe_state_machine_passes(self):
        report = audit_transition_rows(self.required_transitions())
        self.assertTrue(report["ok"])

    def test_speed_field_cannot_shrink_before_confirmation(self):
        rows = self.required_transitions()
        rows[0]["guard_condition"] = "speed_request_sent"
        report = audit_transition_rows(rows)
        self.assertIn("UNCONFIRMED_SPEED_FIELD_SWITCH", {e["code"] for e in report["errors"]})

    def test_sensor_fault_must_latch_protective_stop(self):
        rows = self.required_transitions()
        rows[1]["to_state"] = "WARNING_APPROACH"
        report = audit_transition_rows(rows)
        self.assertIn("FAIL_SAFE_TRANSITION_MISSING", {e["code"] for e in report["errors"]})

    def test_auto_restart_needs_risk_and_srs_approval(self):
        rows = self.required_transitions()
        rows[0]["automatic_restart_allowed"] = "yes"
        rows[0]["risk_assessment_ref"] = "TBD"
        report = audit_transition_rows(rows)
        self.assertIn("AUTO_RESTART_WITHOUT_APPROVAL", {e["code"] for e in report["errors"]})

    def test_missing_fail_safe_event_is_error(self):
        rows = self.required_transitions()[:-1]
        report = audit_transition_rows(rows)
        self.assertIn("MISSING_REQUIRED_FAIL_SAFE_EVENTS", {e["code"] for e in report["errors"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)

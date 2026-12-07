import unittest

from audit_safety_interface_chain import (
    REQUIRED_FAULTS,
    audit_contract_rows,
    audit_fault_rows,
    audit_trace_rows,
)


def contract_row(interface_id="IF-1", role="safety_related", layer="safety_input", **updates):
    row = {
        "interface_id": interface_id, "producer": "SPE-1", "consumer": "SAFE-IO-1",
        "producer_model_hw_fw": "MFG/MODEL/HW1/FW1",
        "consumer_model_hw_fw": "PLC/MODEL/HW1/FW1",
        "signal_or_connection": "OSSD1_OSSD2", "safety_role": role,
        "interface_layer": layer, "channels_or_connection_id": "dual",
        "normal_state": "high", "safe_or_fault_state": "off",
        "signal_or_protocol_semantics": "product_defined_dual_channel",
        "test_pulse_or_watchdog_ref": "MANUAL-1",
        "diagnostic_method": "channel_discrepancy_and_test_pulse",
        "diagnostic_reaction_ref": "SRS-1", "response_budget_ref": "BUDGET-1",
        "configuration_id": "CFG-1", "configuration_sha256": "a" * 64,
        "evidence_ref": "EVID-1", "review_status": "approved", "notes": "",
    }
    row.update(updates)
    return row


def fault_rows():
    return [{
        "scenario_id": f"FI-{i:03d}", "fault_class": fault,
        "affected_interface": "IF-1", "precondition": "approved_test_setup",
        "fault_observation": "controlled_fault", "expected_diagnostic": "expected_diag",
        "expected_safe_reaction": "SRS_DEFINED_SAFE_REACTION",
        "expected_latch": "yes", "reset_requalification_required": "yes",
        "test_status": "not_run", "configuration_sha256": "TBD",
        "response_evidence_ref": "TBD", "observed_diagnostic": "TBD",
        "observed_safe_reaction": "TBD", "reviewer": "TBD", "notes": "",
    } for i, fault in enumerate(sorted(REQUIRED_FAULTS), start=1)]


def trace_row(**updates):
    row = {
        "event_id": "EVT-1", "fault_id": "F-1", "safety_function_id": "SF-1",
        "timestamp": "2026-12-07T10:00:00Z", "clock_id": "CLOCK-1",
        "clock_quality": "synchronized_with_uncertainty",
        "producer_node": "SPE-1", "consumer_node": "SAFE-PLC-1",
        "channel_or_connection_id": "CH-1", "device_model_hw_fw": "MODEL/HW1/FW1",
        "software_project_crc": "CRC-1", "parameter_mapping_checksum": "SUM-1",
        "configuration_sha256": "b" * 64, "raw_diagnostic_code": "D-1",
        "raw_diagnostic_text": "test event", "expected_safe_state": "STOP_LATCHED",
        "observed_safe_state": "STOP_LATCHED", "detection_latency_ms": "5",
        "response_latency_ms": "12", "drive_or_standstill_evidence_ref": "EVID-1",
        "latched": "yes", "root_cause": "test", "cleared_at": "TBD",
        "error_ack_by": "TBD", "reset_by": "TBD", "restart_authorized_by": "TBD",
        "evidence_uri": "artifact://trace", "evidence_sha256": "c" * 64,
        "review_status": "validated", "notes": "",
    }
    row.update(updates)
    return row


class InterfaceContractTests(unittest.TestCase):
    def test_valid_safety_interface_passes(self):
        self.assertTrue(audit_contract_rows([contract_row()])["ok"])

    def test_duplicate_interface_id_fails(self):
        report = audit_contract_rows([contract_row(), contract_row()])
        self.assertIn("MISSING_OR_DUPLICATE_INTERFACE_ID", {e["code"] for e in report["errors"]})

    def test_invalid_role_fails(self):
        report = audit_contract_rows([contract_row(role="maybe")])
        self.assertIn("INVALID_SAFETY_ROLE", {e["code"] for e in report["errors"]})

    def test_ordinary_status_must_not_be_safety_input(self):
        report = audit_contract_rows([contract_row(
            role="standard_information_only", layer="safety_input"
        )])
        self.assertIn("STANDARD_SIGNAL_MISCLASSIFIED_LAYER", {e["code"] for e in report["errors"]})


class FaultMatrixTests(unittest.TestCase):
    def test_complete_fault_matrix_with_not_run_records_is_warning_only(self):
        report = audit_fault_rows(fault_rows())
        self.assertTrue(report["ok"])
        self.assertIn("FAULT_TEST_NOT_CLOSED", {w["code"] for w in report["warnings"]})

    def test_missing_fault_class_fails(self):
        report = audit_fault_rows(fault_rows()[:-1])
        self.assertIn("REQUIRED_FAULT_CLASSES_MISSING", {e["code"] for e in report["errors"]})

    def test_failed_fault_test_fails_closed(self):
        rows = fault_rows()
        rows[0]["test_status"] = "fail"
        report = audit_fault_rows(rows)
        self.assertIn("FAULT_TEST_FAILED", {e["code"] for e in report["errors"]})

    def test_pass_requires_evidence_and_matching_reaction(self):
        rows = fault_rows()
        rows[0].update({
            "test_status": "pass", "configuration_sha256": "d" * 64,
            "response_evidence_ref": "EVID-1", "observed_diagnostic": "expected_diag",
            "observed_safe_reaction": "different", "reviewer": "reviewer-1",
        })
        report = audit_fault_rows(rows)
        self.assertIn("SAFE_REACTION_MISMATCH", {e["code"] for e in report["errors"]})

    def test_pass_with_missing_evidence_fails(self):
        rows = fault_rows()
        rows[0].update({"test_status": "pass", "configuration_sha256": "TBD"})
        report = audit_fault_rows(rows)
        self.assertIn("PASS_WITHOUT_EVIDENCE", {e["code"] for e in report["errors"]})


class DiagnosticTraceTests(unittest.TestCase):
    def test_valid_diagnostic_event_passes(self):
        self.assertTrue(audit_trace_rows([trace_row()])["ok"])

    def test_invalid_latency_fails(self):
        report = audit_trace_rows([trace_row(response_latency_ms="-1")])
        self.assertIn("INVALID_LATENCY", {e["code"] for e in report["errors"]})

    def test_tbd_clock_is_warning(self):
        report = audit_trace_rows([trace_row(clock_quality="TBD")])
        self.assertIn("TIME_TRACEABILITY_INCOMPLETE", {w["code"] for w in report["warnings"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)

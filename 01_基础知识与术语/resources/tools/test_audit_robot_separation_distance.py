import unittest

from audit_robot_separation_distance import audit_distance_rows, audit_uncertainty_rows


DISTANCE_BASE = {
    "scenario_id": "SCN-1",
    "model_id": "MODEL-1",
    "model_mode": "annex_l_scalar_1d",
    "stop_function": "SSM_PROTECTIVE_STOP",
    "approach_direction_id": "+X",
    "t0_definition": "PSD trip event",
    "tr_ms": "30",
    "ts_ms": "220",
    "sh_human_approach_mm": "400",
    "sr_robot_reaction_mm": "40",
    "ss_robot_stopping_mm": "300",
    "intrusion_c_mm": "100",
    "operator_position_uncertainty_zd_mm": "20",
    "robot_position_uncertainty_zr_mm": "15",
    "legacy_robot_stop_distance_additional_mm": "0",
    "measured_available_separation_mm": "1000",
    "required_distance_expanded_uncertainty_mm": "25",
    "available_distance_expanded_uncertainty_mm": "15",
    "required_distance_coverage_factor": "2",\n    "available_distance_coverage_factor": "2",
    "uncertainty_method": "GUM linear; independence confirmed",
    "stop_variability_upper_bound_basis": "separate validated fixed-scenario upper tolerance bound",
    "data_basis": "measured",
    "safety_standard_reference": "ISO 10218-2:2025 Annex L",
    "sh_evidence_id": "SH-1",\n    "sr_evidence_id": "SR-1",\n    "ss_evidence_id": "SS-1",\n    "c_evidence_id": "C-1",\n    "zd_evidence_id": "ZD-1",\n    "zr_evidence_id": "ZR-1",\n    "evidence_id": "EVID-1",
    "configuration_id": "CFG-1",
    "geometry_manifest_id": "GEOM-1",
    "review_status": "validated",
}


def distance_row(**updates):
    row = dict(DISTANCE_BASE)
    row.update(updates)
    return row


def uncertainty_row(source, u, c, **updates):
    row = {
        "measurand_id": "S_p",
        "source_id": source,
        "input_quantity": source,
        "standard_uncertainty_value": str(u),
        "input_unit": "mm",
        "sensitivity_coefficient": str(c),
        "distribution": "normal",
        "degrees_freedom": "30",
        "correlation_status": "independent_verified",
        "correlation_group": source,
        "uncertainty_model": "linear_independent",
        "coverage_factor": "2",
        "reported_expanded_uncertainty_mm": "",
        "calculation_evidence": "",
        "calibration_or_model_reference": "CAL-1",
        "configuration_id": "CFG-1",
    }
    row.update(updates)
    return row


class SeparationDistanceTests(unittest.TestCase):
    def test_six_annex_l_components_are_summed_once(self):
        report = audit_distance_rows([distance_row()])
        self.assertTrue(report["ok"])
        result = report["results"][0]
        self.assertEqual(result["required_distance_mm"], 875.0)
        self.assertEqual(result["required_distance_upper_mm"], 900.0)
        self.assertEqual(result["available_separation_lower_mm"], 985.0)
        self.assertEqual(result["decision_margin_mm"], 85.0)

    def test_legacy_full_stop_distance_double_count_is_error(self):
        report = audit_distance_rows([distance_row(legacy_robot_stop_distance_additional_mm="300")])
        self.assertIn("POSSIBLE_DUPLICATE_STOP_DISTANCE", {e["code"] for e in report["errors"]})

    def test_negative_component_is_error(self):
        report = audit_distance_rows([distance_row(ss_robot_stopping_mm="-1")])
        self.assertIn("INVALID_OR_TBD_DISTANCE_VALUE", {e["code"] for e in report["errors"]})

    def test_tbd_inputs_do_not_produce_a_number(self):
        report = audit_distance_rows([distance_row(ss_robot_stopping_mm="TBD")])
        self.assertFalse(report["ok"])
        self.assertEqual(report["results"], [])

    def test_negative_margin_is_warning_not_pass(self):
        report = audit_distance_rows([distance_row(measured_available_separation_mm="800")])
        self.assertIn("SEPARATION_BUDGET_MARGIN_NEGATIVE", {w["code"] for w in report["warnings"]})
        self.assertFalse(report["results"][0]["screening_within_budget"])

    def test_synthetic_data_is_flagged(self):
        report = audit_distance_rows([distance_row(data_basis="synthetic")])
        self.assertIn("NON_VALIDATED_DISTANCE_BASIS", {w["code"] for w in report["warnings"]})


    def test_available_and_required_distance_can_use_different_coverage_factors(self):
        report = audit_distance_rows([distance_row(
            required_distance_coverage_factor="2.5",
            available_distance_coverage_factor="1.96",
        )])
        self.assertTrue(report["ok"])
        self.assertEqual(report["results"][0]["required_distance_coverage_factor"], 2.5)
        self.assertEqual(report["results"][0]["available_distance_coverage_factor"], 1.96)
\n    def test_duplicate_scenario_direction_is_error(self):
        report = audit_distance_rows([distance_row(), distance_row()])
        self.assertIn("DUPLICATE_SCENARIO_MODEL_DIRECTION", {e["code"] for e in report["errors"]})


class UncertaintyBudgetTests(unittest.TestCase):
    def test_linear_independent_uncertainty_uses_rss_and_declared_k(self):
        report = audit_uncertainty_rows([
            uncertainty_row("u1", 3, 1),
            uncertainty_row("u2", 4, 1),
        ])
        self.assertTrue(report["ok"])
        self.assertAlmostEqual(report["measurands"][0]["combined_standard_uncertainty_mm"], 5.0)
        self.assertAlmostEqual(report["measurands"][0]["expanded_uncertainty_mm"], 10.0)

    def test_correlated_or_unknown_inputs_fail_closed(self):
        report = audit_uncertainty_rows([
            uncertainty_row("u1", 3, 1, correlation_status="unknown"),
            uncertainty_row("u2", 4, 1, correlation_status="unknown"),
        ])
        self.assertIn("CORRELATION_MODEL_REQUIRED", {e["code"] for e in report["errors"]})

    def test_monte_carlo_external_requires_evidence(self):
        report = audit_uncertainty_rows([
            uncertainty_row("u1", 3, 1, uncertainty_model="monte_carlo_external", correlation_status="correlated", reported_expanded_uncertainty_mm="", calculation_evidence=""),
        ])
        self.assertIn("EXTERNAL_UNCERTAINTY_EVIDENCE_REQUIRED", {e["code"] for e in report["errors"]})

    def test_monte_carlo_external_accepts_documented_result_for_review(self):
        report = audit_uncertainty_rows([
            uncertainty_row("u1", 3, 1, uncertainty_model="monte_carlo_external", correlation_status="correlated", reported_expanded_uncertainty_mm="12.3", calculation_evidence="MC-REPORT-1"),
        ])
        self.assertTrue(report["ok"])
        self.assertTrue(report["measurands"][0]["external_review_required"])

    def test_invalid_coverage_factor_is_error(self):
        report = audit_uncertainty_rows([uncertainty_row("u1", 3, 1, coverage_factor="0")])
        self.assertIn("INVALID_COVERAGE_FACTOR", {e["code"] for e in report["errors"]})

    def test_negative_uncertainty_is_error(self):
        report = audit_uncertainty_rows([uncertainty_row("u1", -1, 1)])
        self.assertIn("INVALID_UNCERTAINTY_INPUT", {e["code"] for e in report["errors"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)

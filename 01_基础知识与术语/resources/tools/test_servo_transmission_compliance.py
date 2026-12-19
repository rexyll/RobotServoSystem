import math
import unittest

from servo_transmission_compliance import (
    TorsionalStiffnessBand,
    assess_transmission_compliance,
    make_config,
    make_sample,
    make_state,
    validate_compliance_config,
)

class ComplianceConfigurationTests(unittest.TestCase):
    def test_default_compliance_config_is_valid(self):
        self.assertEqual(validate_compliance_config(make_config()),
                         (True, "transmission_compliance_config_valid"))

    def test_empty_stiffness_profile_is_rejected(self):
        self.assertEqual(validate_compliance_config(
            make_config(stiffness_bands=()))[1],
            "missing_gearbox_or_stiffness_profile")

    def test_stiffness_bands_must_increase_torque_limit(self):
        bands = (TorsionalStiffnessBand(20.0, 1e4),
                 TorsionalStiffnessBand(10.0, 2e4))
        self.assertEqual(validate_compliance_config(
            make_config(stiffness_bands=bands))[1],
            "torsional_stiffness_bands_not_increasing")

    def test_non_positive_stiffness_is_rejected(self):
        bands = (TorsionalStiffnessBand(20.0, 0.0),)
        self.assertEqual(validate_compliance_config(
            make_config(stiffness_bands=bands))[1],
            "invalid_torsional_stiffness_band")

    def test_backlash_and_hysteresis_must_be_nonnegative(self):
        self.assertEqual(validate_compliance_config(
            make_config(backlash_arcmin=-0.1))[1],
            "invalid_transmission_compliance_parameter")

    def test_non_finite_config_parameter_is_rejected(self):
        self.assertEqual(validate_compliance_config(
            make_config(load_inertia_output_kg_m2=float("nan")))[1],
            "non_finite_transmission_compliance_parameter")

    def test_control_bandwidth_review_requires_both_parameters(self):
        self.assertEqual(validate_compliance_config(
            make_config(control_bandwidth_hz=100.0))[1],
            "incomplete_control_bandwidth_review_profile")

    def test_invalid_control_bandwidth_is_rejected(self):
        self.assertEqual(validate_compliance_config(
            make_config(control_bandwidth_hz=0.0,
                        minimum_resonance_bandwidth_ratio=2.0))[1],
            "invalid_control_bandwidth")

    def test_invalid_minimum_resonance_ratio_is_rejected(self):
        self.assertEqual(validate_compliance_config(
            make_config(control_bandwidth_hz=100.0,
                        minimum_resonance_bandwidth_ratio=0.0))[1],
            "invalid_resonance_bandwidth_ratio")

class TorsionalTwistTests(unittest.TestCase):
    def test_torque_in_first_stiffness_band_calculates_elastic_twist(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(output_torque_nm=5.0))
        expected = math.degrees(5.0 / 2.0e4) * 60.0
        self.assertTrue(result.accepted)
        self.assertAlmostEqual(result.elastic_twist_arcmin, expected)
        self.assertEqual(result.selected_stiffness_nm_per_rad, 2.0e4)

    def test_torque_in_second_stiffness_band_is_piecewise(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(output_torque_nm=12.0))
        expected_rad = 10.0 / 2.0e4 + 2.0 / 5.0e4
        self.assertAlmostEqual(
            result.elastic_twist_arcmin, math.degrees(expected_rad) * 60.0)
        self.assertEqual(result.selected_stiffness_nm_per_rad, 5.0e4)

    def test_torque_outside_stiffness_profile_is_indeterminate(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(output_torque_nm=101.0))
        self.assertFalse(result.accepted)
        self.assertEqual(result.reason, "torque_outside_stiffness_profile")

    def test_zero_torque_has_zero_elastic_twist(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(output_torque_nm=0.0))
        self.assertEqual(result.elastic_twist_arcmin, 0.0)

    def test_hysteresis_loss_is_reported_separately(self):
        config = make_config(backlash_arcmin=1.5,
                             hysteresis_loss_arcmin=0.7)
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(output_torque_nm=5.0))
        self.assertEqual(result.hysteresis_loss_arcmin, 0.7)
        self.assertEqual(result.reversal_backlash_budget_arcmin, 0.0)

    def test_hysteresis_is_not_added_to_elastic_twist(self):
        config_a = make_config(hysteresis_loss_arcmin=0.0)
        config_b = make_config(hysteresis_loss_arcmin=3.0)
        a = assess_transmission_compliance(
            config_a, make_state(config_a), make_sample())
        b = assess_transmission_compliance(
            config_b, make_state(config_b), make_sample())
        self.assertAlmostEqual(a.elastic_twist_arcmin, b.elastic_twist_arcmin)
        self.assertNotEqual(a.hysteresis_loss_arcmin, b.hysteresis_loss_arcmin)

class BacklashDirectionTests(unittest.TestCase):
    def test_first_direction_sample_does_not_invent_reversal(self):
        config = make_config(backlash_arcmin=2.0)
        result = assess_transmission_compliance(
            config, make_state(config, last_direction=None),
            make_sample(output_direction="CW"))
        self.assertFalse(result.direction_reversal_detected)
        self.assertEqual(result.reversal_backlash_budget_arcmin, 0.0)

    def test_same_direction_does_not_add_backlash(self):
        config = make_config(backlash_arcmin=2.0)
        result = assess_transmission_compliance(
            config, make_state(config, last_direction="CW"),
            make_sample(output_direction="CW"))
        self.assertFalse(result.direction_reversal_detected)
        self.assertEqual(result.reversal_backlash_budget_arcmin, 0.0)

    def test_direction_reversal_reports_catalog_backlash_separately(self):
        config = make_config(backlash_arcmin=2.0)
        result = assess_transmission_compliance(
            config, make_state(config, last_direction="CW"),
            make_sample(output_direction="CCW"))
        self.assertTrue(result.direction_reversal_detected)
        self.assertEqual(result.reversal_backlash_budget_arcmin, 2.0)

    def test_hold_does_not_overwrite_last_rotation_direction(self):
        config = make_config(backlash_arcmin=1.25)
        state = make_state(config, last_direction="CW")
        hold = assess_transmission_compliance(
            config, state, make_sample(output_direction="HOLD"))
        reverse = assess_transmission_compliance(
            config, hold.next_state,
            make_sample(sequence=12, output_direction="CCW"))
        self.assertTrue(reverse.direction_reversal_detected)
        self.assertEqual(reverse.reversal_backlash_budget_arcmin, 1.25)

class ResonanceEstimateTests(unittest.TestCase):
    def test_reflected_and_reduced_inertia_are_calculated(self):
        config = make_config(ratio=10.0, motor_inertia_kg_m2=0.01,
                             load_inertia_output_kg_m2=0.5)
        result = assess_transmission_compliance(
            config, make_state(config), make_sample())
        self.assertAlmostEqual(result.reflected_motor_inertia_output_kg_m2, 1.0)
        self.assertAlmostEqual(result.reduced_inertia_kg_m2, (1.0 * 0.5) / 1.5)

    def test_two_mass_torsional_natural_frequency_is_estimated(self):
        config = make_config(ratio=10.0, motor_inertia_kg_m2=0.01,
                             load_inertia_output_kg_m2=0.5)
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(output_torque_nm=5.0))
        reduced = (1.0 * 0.5) / 1.5
        expected = math.sqrt(2.0e4 / reduced) / (2.0 * math.pi)
        self.assertAlmostEqual(result.torsional_natural_frequency_hz, expected)

    def test_resonance_bandwidth_ratio_review_is_reported(self):
        config = make_config(control_bandwidth_hz=100.0,
                             minimum_resonance_bandwidth_ratio=0.5)
        result = assess_transmission_compliance(
            config, make_state(config), make_sample())
        self.assertEqual(result.status, "RESONANCE_MARGIN_REVIEW")
        self.assertLess(result.resonance_to_bandwidth_ratio, 0.5)

    def test_declared_resonance_ratio_is_reported_without_stability_claim(self):
        config = make_config(control_bandwidth_hz=100.0,
                             minimum_resonance_bandwidth_ratio=0.2)
        result = assess_transmission_compliance(
            config, make_state(config), make_sample())
        self.assertEqual(result.status, "DECLARED_RESONANCE_RATIO_MET")
        self.assertIn("not_stability_proof", result.reason)

class StateContinuityTests(unittest.TestCase):
    def test_successive_samples_advance_state_and_direction(self):
        config = make_config()
        state = make_state(config)
        first = assess_transmission_compliance(config, state, make_sample())
        second = assess_transmission_compliance(config, first.next_state,
            make_sample(sequence=12, output_direction="CW"))
        self.assertTrue(second.accepted)
        self.assertEqual(second.next_state.last_sequence, 12)
        self.assertEqual(second.next_state.last_direction, "CW")

    def test_operation_epoch_mismatch_is_rejected(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config),
            make_sample(operation_epoch="old-epoch"))
        self.assertEqual(result.reason, "operation_epoch_mismatch")

    def test_sample_window_mismatch_is_rejected(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config),
            make_sample(sample_window_id="window-old"))
        self.assertEqual(result.reason, "sample_window_mismatch")

    def test_sequence_gap_is_rejected(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(sequence=12))
        self.assertEqual(result.reason, "transmission_sequence_gap_or_regression")

    def test_gearbox_identity_mismatch_is_rejected(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(gearbox_id="gearbox-B"))
        self.assertEqual(result.reason, "gearbox_identity_mismatch")

    def test_gearbox_revision_mismatch_is_rejected(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(model_revision="gear-r0"))
        self.assertEqual(result.reason, "gearbox_revision_mismatch")

    def test_unknown_direction_is_rejected(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(output_direction="UNKNOWN"))
        self.assertEqual(result.reason, "unknown_output_direction")

    def test_negative_torque_is_rejected(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(output_torque_nm=-1.0))
        self.assertEqual(result.reason, "invalid_output_torque")

    def test_non_finite_torque_is_rejected(self):
        config = make_config()
        result = assess_transmission_compliance(
            config, make_state(config), make_sample(output_torque_nm=float("nan")))
        self.assertEqual(result.reason, "invalid_output_torque")

if __name__ == "__main__":
    unittest.main()

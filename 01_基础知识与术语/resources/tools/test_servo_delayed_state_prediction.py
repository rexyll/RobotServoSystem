import math
import unittest

from servo_delayed_state_prediction import predict_delayed_state


class ConstantVelocityPredictionTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            position_at_sample=1.0,
            velocity_at_sample=2.0,
            prediction_horizon_ns=100_000_000,
            horizon_uncertainty_ns=10_000_000,
            max_prediction_horizon_ns=150_000_000,
            position_uncertainty_bound=0.01,
            velocity_uncertainty_bound=0.02,
            max_position_error_bound=0.10,
            max_velocity_error_bound=0.20,
            model="CONSTANT_VELOCITY",
            max_abs_acceleration=1.0,
        )
        args.update(overrides)
        return predict_delayed_state(**args)

    def test_cv_position_prediction(self):
        self.assertAlmostEqual(self.assess().predicted_position, 1.2)

    def test_cv_velocity_prediction(self):
        self.assertAlmostEqual(self.assess().predicted_velocity, 2.0)

    def test_cv_position_error_bound(self):
        result = self.assess()
        expected = 0.01 + 0.02 * 0.11 + 0.5 * 1.0 * 0.11**2 + 2.0 * 0.01
        self.assertAlmostEqual(result.position_error_bound, expected)

    def test_cv_velocity_error_bound(self):
        result = self.assess()
        self.assertAlmostEqual(result.velocity_error_bound, 0.02 + 1.0 * 0.11)

    def test_cv_horizon_interval(self):
        result = self.assess()
        self.assertEqual(result.lower_horizon_ns, 90_000_000)
        self.assertEqual(result.upper_horizon_ns, 110_000_000)

    def test_cv_within_budgets(self):
        result = self.assess()
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "WITHIN_DECLARED_PREDICTION_BUDGET")

    def test_cv_horizon_budget_uses_upper_bound(self):
        result = self.assess(max_prediction_horizon_ns=109_999_999)
        self.assertFalse(result.accepted)
        self.assertIn("prediction_horizon_budget_exceeded", result.violations)

    def test_cv_position_error_budget_exceeded(self):
        result = self.assess(max_position_error_bound=0.01)
        self.assertFalse(result.accepted)
        self.assertIn("position_error_bound_exceeded", result.violations)

    def test_cv_velocity_error_budget_exceeded(self):
        result = self.assess(max_velocity_error_bound=0.01)
        self.assertFalse(result.accepted)
        self.assertIn("velocity_error_bound_exceeded", result.violations)

    def test_cv_multiple_budget_violations(self):
        result = self.assess(
            max_prediction_horizon_ns=1,
            max_position_error_bound=0.0,
            max_velocity_error_bound=0.0,
        )
        self.assertEqual(len(result.violations), 3)

    def test_cv_horizon_uncertainty_zero(self):
        result = self.assess(horizon_uncertainty_ns=0)
        self.assertEqual(result.lower_horizon_ns, 100_000_000)
        self.assertEqual(result.upper_horizon_ns, 100_000_000)
        self.assertAlmostEqual(result.position_error_bound, 0.01 + 0.02*0.1 + 0.5*0.1**2)

    def test_cv_zero_horizon(self):
        result = self.assess(
            prediction_horizon_ns=0,
            horizon_uncertainty_ns=0,
            max_abs_acceleration=0,
        )
        self.assertAlmostEqual(result.predicted_position, 1.0)
        self.assertAlmostEqual(result.predicted_velocity, 2.0)

    def test_cv_negative_velocity_is_supported(self):
        result = self.assess(velocity_at_sample=-2.0)
        self.assertAlmostEqual(result.predicted_position, 0.8)
        self.assertGreaterEqual(result.position_error_bound, 0.0)

    def test_cv_rejects_missing_acceleration_bound(self):
        result = self.assess(max_abs_acceleration=None)
        self.assertEqual(result.reason, "invalid_max_abs_acceleration")

    def test_cv_rejects_acceleration_only_inputs(self):
        result = self.assess(acceleration_at_sample=0.0)
        self.assertEqual(result.reason, "constant_velocity_model_has_acceleration_only_inputs")


class ConstantAccelerationPredictionTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            position_at_sample=1.0,
            velocity_at_sample=2.0,
            prediction_horizon_ns=100_000_000,
            horizon_uncertainty_ns=10_000_000,
            max_prediction_horizon_ns=150_000_000,
            position_uncertainty_bound=0.01,
            velocity_uncertainty_bound=0.02,
            max_position_error_bound=0.10,
            max_velocity_error_bound=0.20,
            model="CONSTANT_ACCELERATION",
            acceleration_at_sample=3.0,
            acceleration_uncertainty_bound=0.2,
            jerk_bound=1.0,
        )
        args.update(overrides)
        return predict_delayed_state(**args)

    def test_ca_position_prediction(self):
        self.assertAlmostEqual(self.assess().predicted_position, 1.215)

    def test_ca_velocity_prediction(self):
        self.assertAlmostEqual(self.assess().predicted_velocity, 2.3)

    def test_ca_position_error_bound(self):
        result = self.assess()
        t_upper = 0.11
        t_lower = 0.09
        horizon_delta = max(0.1**2 - t_lower**2, t_upper**2 - 0.1**2)
        expected = (
            0.01 + 0.02*t_upper + 0.5*0.2*t_upper**2
            + t_upper**3/6 + 2.0*0.01 + 0.5*3.0*horizon_delta
        )
        self.assertAlmostEqual(result.position_error_bound, expected)

    def test_ca_velocity_error_bound(self):
        result = self.assess()
        expected = 0.02 + 0.2*0.11 + 0.5*0.11**2 + 3.0*0.01
        self.assertAlmostEqual(result.velocity_error_bound, expected)

    def test_ca_zero_jerk(self):
        result = self.assess(jerk_bound=0.0)
        self.assertAlmostEqual(
            result.velocity_error_bound,
            0.02 + 0.2*0.11 + 3.0*0.01,
        )

    def test_ca_zero_horizon_uncertainty(self):
        result = self.assess(horizon_uncertainty_ns=0)
        self.assertEqual(result.lower_horizon_ns, 100_000_000)
        self.assertEqual(result.upper_horizon_ns, 100_000_000)
        self.assertAlmostEqual(
            result.position_error_bound,
            0.01 + 0.02*0.1 + 0.5*0.2*0.1**2 + 1.0*0.1**3/6,
        )

    def test_ca_rejects_missing_acceleration(self):
        result = self.assess(acceleration_at_sample=None)
        self.assertEqual(result.reason, "invalid_acceleration_at_sample")

    def test_ca_rejects_missing_jerk_bound(self):
        result = self.assess(jerk_bound=None)
        self.assertEqual(result.reason, "invalid_jerk_bound")

    def test_ca_rejects_cv_only_input(self):
        result = self.assess(max_abs_acceleration=1.0)
        self.assertEqual(result.reason, "constant_acceleration_model_has_cv_only_input")

    def test_ca_signed_acceleration(self):
        result = self.assess(acceleration_at_sample=-3.0)
        self.assertAlmostEqual(result.predicted_position, 1.185)
        self.assertAlmostEqual(result.predicted_velocity, 1.7)
        self.assertGreaterEqual(result.position_error_bound, 0.0)


class PredictionInputValidationTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            position_at_sample=0.0,
            velocity_at_sample=0.0,
            prediction_horizon_ns=10,
            horizon_uncertainty_ns=0,
            max_prediction_horizon_ns=10,
            position_uncertainty_bound=0.0,
            velocity_uncertainty_bound=0.0,
            max_position_error_bound=1.0,
            max_velocity_error_bound=1.0,
            model="CONSTANT_VELOCITY",
            max_abs_acceleration=0.0,
        )
        args.update(overrides)
        return predict_delayed_state(**args)

    def test_invalid_position_nan(self):
        self.assertEqual(self.assess(position_at_sample=math.nan).reason, "invalid_position_at_sample")

    def test_invalid_velocity_infinite(self):
        self.assertEqual(self.assess(velocity_at_sample=math.inf).reason, "invalid_velocity_at_sample")

    def test_invalid_boolean_position(self):
        self.assertEqual(self.assess(position_at_sample=True).reason, "invalid_position_at_sample")

    def test_invalid_boolean_horizon(self):
        self.assertEqual(self.assess(prediction_horizon_ns=True).reason, "invalid_prediction_horizon")

    def test_negative_horizon_uncertainty(self):
        self.assertEqual(self.assess(horizon_uncertainty_ns=-1).reason, "invalid_horizon_uncertainty")

    def test_invalid_boolean_max_horizon(self):
        self.assertEqual(self.assess(max_prediction_horizon_ns=True).reason, "invalid_max_prediction_horizon")

    def test_negative_position_uncertainty(self):
        self.assertEqual(self.assess(position_uncertainty_bound=-1.0).reason, "invalid_position_uncertainty_bound")

    def test_nan_velocity_uncertainty(self):
        self.assertEqual(self.assess(velocity_uncertainty_bound=math.nan).reason, "invalid_velocity_uncertainty_bound")

    def test_invalid_position_budget(self):
        self.assertEqual(self.assess(max_position_error_bound=math.inf).reason, "invalid_max_position_error_bound")

    def test_invalid_model(self):
        self.assertEqual(self.assess(model="KALMAN").reason, "unsupported_prediction_model")

    def test_nan_acceleration_estimate(self):
        result = self.assess(model="CONSTANT_ACCELERATION", max_abs_acceleration=None,
                             acceleration_at_sample=math.nan,
                             acceleration_uncertainty_bound=0.0, jerk_bound=0.0)
        self.assertEqual(result.reason, "invalid_acceleration_at_sample")

    def test_negative_jerk_bound(self):
        result = self.assess(model="CONSTANT_ACCELERATION", max_abs_acceleration=None,
                             acceleration_at_sample=0.0,
                             acceleration_uncertainty_bound=0.0, jerk_bound=-1.0)
        self.assertEqual(result.reason, "invalid_jerk_bound")

    def test_prediction_is_never_a_measurement(self):
        self.assertFalse(self.assess().predicted_state_is_measurement)


if __name__ == "__main__":
    unittest.main()

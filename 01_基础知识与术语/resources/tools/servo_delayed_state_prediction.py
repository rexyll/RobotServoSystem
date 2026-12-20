"""Deterministic bounded state extrapolation for delayed feedback.

This is an offline mathematical model. It is not a Kalman filter, state observer,
real-time controller, trajectory generator, or control-command interface.
All uncertainty inputs are deterministic absolute bounds, not covariances.
"""
from dataclasses import dataclass
import math
from typing import Optional, Tuple


@dataclass(frozen=True)
class PredictionAssessment:
    accepted: bool
    status: str
    reason: str
    model: str
    predicted_position: float
    predicted_velocity: float
    nominal_horizon_ns: int
    lower_horizon_ns: int
    upper_horizon_ns: int
    position_error_bound: float
    velocity_error_bound: float
    max_prediction_horizon_ns: int
    predicted_state_is_measurement: bool
    violations: Tuple[str, ...]


def _valid_nonnegative_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _finite_real(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _invalid(reason, model=""):
    return PredictionAssessment(
        False,
        "INDETERMINATE",
        reason,
        model,
        0.0,
        0.0,
        0,
        0,
        0,
        0.0,
        0.0,
        0,
        False,
        (reason,),
    )


def predict_delayed_state(
    position_at_sample,
    velocity_at_sample,
    prediction_horizon_ns,
    horizon_uncertainty_ns,
    max_prediction_horizon_ns,
    position_uncertainty_bound,
    velocity_uncertainty_bound,
    max_position_error_bound,
    max_velocity_error_bound,
    model="CONSTANT_VELOCITY",
    max_abs_acceleration=None,
    acceleration_at_sample=None,
    acceleration_uncertainty_bound=None,
    jerk_bound=None,
):
    """Extrapolate a stale sample with a deterministic error envelope.

    Horizon uncertainty is a symmetric absolute time bound:
      T_actual in [max(0, T_nominal - T_uncertainty),
                   T_nominal + T_uncertainty].

    CONSTANT_VELOCITY:
      q_hat = q0 + v0*T_nominal
      v_hat = v0
      position error includes initial q/v bounds, maximum absolute acceleration,
      and the horizon mismatch term |v0|*delta_T.
      velocity error includes initial v bound and max acceleration over T_upper.

    CONSTANT_ACCELERATION:
      q_hat = q0 + v0*T_nominal + 0.5*a0*T_nominal**2
      v_hat = v0 + a0*T_nominal
      error bounds additionally include acceleration-estimation uncertainty and
      a deterministic absolute jerk bound. Horizon mismatch is bounded over both
      endpoints of the declared time interval.

    The uncertainty values are deterministic absolute bounds, not standard
    deviations or covariance values. All position/velocity/time derivatives
    must use mutually consistent units. The predicted state is never a measured
    feedback sample and must not overwrite or conceal the raw sample.
    """
    if not _finite_real(position_at_sample):
        return _invalid("invalid_position_at_sample", model)
    if not _finite_real(velocity_at_sample):
        return _invalid("invalid_velocity_at_sample", model)
    for value, reason in (
        (prediction_horizon_ns, "invalid_prediction_horizon"),
        (horizon_uncertainty_ns, "invalid_horizon_uncertainty"),
        (max_prediction_horizon_ns, "invalid_max_prediction_horizon"),
    ):
        if not _valid_nonnegative_int(value):
            return _invalid(reason, model)
    for value, reason in (
        (position_uncertainty_bound, "invalid_position_uncertainty_bound"),
        (velocity_uncertainty_bound, "invalid_velocity_uncertainty_bound"),
        (max_position_error_bound, "invalid_max_position_error_bound"),
        (max_velocity_error_bound, "invalid_max_velocity_error_bound"),
    ):
        if not _finite_real(value) or value < 0:
            return _invalid(reason, model)

    if model not in ("CONSTANT_VELOCITY", "CONSTANT_ACCELERATION"):
        return _invalid("unsupported_prediction_model", model)

    nominal_s = prediction_horizon_ns / 1_000_000_000.0
    lower_ns = max(0, prediction_horizon_ns - horizon_uncertainty_ns)
    upper_ns = prediction_horizon_ns + horizon_uncertainty_ns
    lower_s = lower_ns / 1_000_000_000.0
    upper_s = upper_ns / 1_000_000_000.0
    delta_s = horizon_uncertainty_ns / 1_000_000_000.0
    q0 = float(position_at_sample)
    v0 = float(velocity_at_sample)
    q_unc = float(position_uncertainty_bound)
    v_unc = float(velocity_uncertainty_bound)

    if model == "CONSTANT_VELOCITY":
        if max_abs_acceleration is None or not _finite_real(max_abs_acceleration):
            return _invalid("invalid_max_abs_acceleration", model)
        if max_abs_acceleration < 0:
            return _invalid("invalid_max_abs_acceleration", model)
        if acceleration_at_sample is not None or acceleration_uncertainty_bound is not None or jerk_bound is not None:
            return _invalid("constant_velocity_model_has_acceleration_only_inputs", model)

        a_bound = float(max_abs_acceleration)
        predicted_position = q0 + v0 * nominal_s
        predicted_velocity = v0
        position_bound = (
            q_unc
            + v_unc * upper_s
            + 0.5 * a_bound * upper_s * upper_s
            + abs(v0) * delta_s
        )
        velocity_bound = v_unc + a_bound * upper_s

    else:
        if max_abs_acceleration is not None:
            return _invalid("constant_acceleration_model_has_cv_only_input", model)
        if not _finite_real(acceleration_at_sample):
            return _invalid("invalid_acceleration_at_sample", model)
        if (not _finite_real(acceleration_uncertainty_bound)
                or acceleration_uncertainty_bound < 0):
            return _invalid("invalid_acceleration_uncertainty_bound", model)
        if not _finite_real(jerk_bound) or jerk_bound < 0:
            return _invalid("invalid_jerk_bound", model)

        a0 = float(acceleration_at_sample)
        a_unc = float(acceleration_uncertainty_bound)
        jerk = float(jerk_bound)
        predicted_position = q0 + v0 * nominal_s + 0.5 * a0 * nominal_s * nominal_s
        predicted_velocity = v0 + a0 * nominal_s
        horizon_position_mismatch = max(
            nominal_s * nominal_s - lower_s * lower_s,
            upper_s * upper_s - nominal_s * nominal_s,
        )
        position_bound = (
            q_unc
            + v_unc * upper_s
            + 0.5 * a_unc * upper_s * upper_s
            + jerk * upper_s * upper_s * upper_s / 6.0
            + abs(v0) * delta_s
            + 0.5 * abs(a0) * horizon_position_mismatch
        )
        velocity_bound = (
            v_unc
            + a_unc * upper_s
            + 0.5 * jerk * upper_s * upper_s
            + abs(a0) * delta_s
        )

    violations = []
    if upper_ns > max_prediction_horizon_ns:
        violations.append("prediction_horizon_budget_exceeded")
    if position_bound > max_position_error_bound:
        violations.append("position_error_bound_exceeded")
    if velocity_bound > max_velocity_error_bound:
        violations.append("velocity_error_bound_exceeded")

    accepted = not violations
    status = (
        "WITHIN_DECLARED_PREDICTION_BUDGET"
        if accepted else "PREDICTION_BUDGET_EXCEEDED"
    )
    reason = (
        "prediction_horizon_and_error_bounds_within_declared_budgets"
        if accepted else ";".join(violations)
    )
    return PredictionAssessment(
        accepted,
        status,
        reason,
        model,
        predicted_position,
        predicted_velocity,
        prediction_horizon_ns,
        lower_ns,
        upper_ns,
        position_bound,
        velocity_bound,
        max_prediction_horizon_ns,
        False,
        tuple(violations),
    )

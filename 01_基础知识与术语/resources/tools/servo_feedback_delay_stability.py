"""Offline feedback-delay phase-margin and stale-sample error model.

This module evaluates a declared incremental pure delay against an explicitly
provided baseline loop phase margin and gain-crossover frequency. It is not a
closed-loop simulator, Nyquist analysis, controller tuner, or safety function.
All numerical examples are synthetic.
"""
from dataclasses import dataclass
import math
from typing import Optional, Tuple


@dataclass(frozen=True)
class FeedbackDelayAssessment:
    accepted: bool
    status: str
    reason: str
    incremental_delay_ns: int
    delay_upper_bound_ns: int
    gain_crossover_frequency_hz: float
    phase_loss_deg_nominal: float
    phase_loss_deg_upper: float
    phase_margin_nominal_deg: float
    phase_margin_conservative_deg: float
    minimum_required_phase_margin_deg: float
    delay_budget_ns_to_minimum: float
    position_change_since_sample: Optional[float]
    velocity_change_since_sample: Optional[float]
    position_error_upper_bound: Optional[float]
    violations: Tuple[str, ...]


def _valid_nonnegative_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _finite_real(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def assess_feedback_delay(
    baseline_phase_margin_deg,
    gain_crossover_frequency_hz,
    incremental_delay_ns,
    delay_variation_bound_ns,
    minimum_required_phase_margin_deg,
    single_gain_crossover_confirmed,
    velocity_at_sample=None,
    acceleration=None,
):
    """Assess phase-margin consumption by an additional pure loop delay.

    The baseline phase margin must describe the same loop before adding the
    declared incremental delay. Existing sensing, filter, digital, sample/hold,
    and actuator dynamics must not be counted twice. Frequency response is
    reduced to a single declared gain-crossover point only when the caller has
    confirmed that assumption.

    The conservative delay is incremental_delay_ns + delay_variation_bound_ns.
    No statistical independence is assumed for the variation bound.

    Optional motion terms use a constant-acceleration local approximation:
      delta_position = v_sample * T + 0.5 * a * T**2
      delta_velocity = a * T
    Position and velocity units are caller-defined but must be consistent.
    """
    def invalid(reason):
        return FeedbackDelayAssessment(
            False, "INDETERMINATE", reason, 0, 0, 0.0, 0.0, 0.0,
            0.0, 0.0, 0.0, 0.0, None, None, None, (reason,)
        )

    if not _finite_real(baseline_phase_margin_deg):
        return invalid("invalid_baseline_phase_margin")
    if not 0.0 <= baseline_phase_margin_deg <= 180.0:
        return invalid("baseline_phase_margin_out_of_range")
    if not _finite_real(gain_crossover_frequency_hz) or gain_crossover_frequency_hz <= 0:
        return invalid("invalid_gain_crossover_frequency")
    if not _valid_nonnegative_int(incremental_delay_ns):
        return invalid("invalid_incremental_delay")
    if not _valid_nonnegative_int(delay_variation_bound_ns):
        return invalid("invalid_delay_variation_bound")
    if not _finite_real(minimum_required_phase_margin_deg):
        return invalid("invalid_minimum_phase_margin")
    if not 0.0 <= minimum_required_phase_margin_deg <= 180.0:
        return invalid("minimum_phase_margin_out_of_range")
    if not isinstance(single_gain_crossover_confirmed, bool):
        return invalid("invalid_single_gain_crossover_flag")
    if not single_gain_crossover_confirmed:
        return invalid("single_gain_crossover_assumption_not_confirmed")
    if (velocity_at_sample is None) != (acceleration is None):
        return invalid("motion_velocity_and_acceleration_must_be_paired")
    if velocity_at_sample is not None:
        if not _finite_real(velocity_at_sample):
            return invalid("invalid_velocity_at_sample")
        if not _finite_real(acceleration):
            return invalid("invalid_acceleration")

    delay_upper = incremental_delay_ns + delay_variation_bound_ns
    phase_factor = 360.0 * float(gain_crossover_frequency_hz) / 1_000_000_000.0
    phase_loss_nominal = phase_factor * incremental_delay_ns
    phase_loss_upper = phase_factor * delay_upper
    pm_nominal = float(baseline_phase_margin_deg) - phase_loss_nominal
    pm_conservative = float(baseline_phase_margin_deg) - phase_loss_upper
    delay_budget = (
        (float(baseline_phase_margin_deg) - float(minimum_required_phase_margin_deg))
        / phase_factor
    )

    violations = []
    if baseline_phase_margin_deg < minimum_required_phase_margin_deg:
        violations.append("baseline_phase_margin_below_required")
    if pm_conservative < minimum_required_phase_margin_deg:
        violations.append("phase_margin_budget_exceeded")

    position_change = None
    velocity_change = None
    position_error_upper = None
    if velocity_at_sample is not None:
        nominal_t = incremental_delay_ns / 1_000_000_000.0
        upper_t = delay_upper / 1_000_000_000.0
        position_change = (
            float(velocity_at_sample) * nominal_t
            + 0.5 * float(acceleration) * nominal_t * nominal_t
        )
        velocity_change = float(acceleration) * nominal_t
        position_error_upper = (
            abs(float(velocity_at_sample)) * upper_t
            + 0.5 * abs(float(acceleration)) * upper_t * upper_t
        )

    accepted = not violations
    status = (
        "WITHIN_DECLARED_PHASE_BUDGET"
        if accepted else "PHASE_MARGIN_BUDGET_EXCEEDED"
    )
    reason = (
        "conservative_phase_margin_meets_declared_minimum"
        if accepted else ";".join(violations)
    )
    return FeedbackDelayAssessment(
        accepted,
        status,
        reason,
        incremental_delay_ns,
        delay_upper,
        float(gain_crossover_frequency_hz),
        phase_loss_nominal,
        phase_loss_upper,
        pm_nominal,
        pm_conservative,
        float(minimum_required_phase_margin_deg),
        delay_budget,
        position_change,
        velocity_change,
        position_error_upper,
        tuple(violations),
    )

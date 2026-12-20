"""Offline quantization-error budget gate for M/T encoder velocity estimates."""
from dataclasses import dataclass
import math

from servo_encoder_mt_velocity import VelocityEstimate


@dataclass(frozen=True)
class ErrorBudgetAssessment:
    assessment_valid: bool
    eligible: bool | None
    status: str
    reason: str
    method: str
    velocity_estimate_rad_s: float | None
    quantization_error_bound_rad_s: float | None
    allowed_error_budget_rad_s: float | None
    remaining_budget_rad_s: float | None
    interval_duration_ns: int | None
    reference_time_ns: int | None


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _finite_number(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def _invalid(reason, method="NONE", budget=None, duration=None, reference=None):
    return ErrorBudgetAssessment(
        False, None, "INDETERMINATE", reason, method, None, None,
        budget, None, duration, reference,
    )


def assess_velocity_candidate(estimate, allowed_error_budget_rad_s):
    """Compare an accepted M/T quantization bound with an allocated budget.

    The bound is relative to the estimate's own interval-average velocity.
    Dynamic representativeness, clock mapping/drift, encoder geometry, and
    edge-capture bias are separate budget terms and are not included here.
    """
    if not _finite_number(allowed_error_budget_rad_s):
        return _invalid("invalid_allowed_error_budget")
    budget = float(allowed_error_budget_rad_s)
    if budget < 0.0:
        return _invalid("negative_allowed_error_budget")
    if not isinstance(estimate, VelocityEstimate):
        return _invalid("estimate_type_mismatch", budget=budget)
    if not isinstance(estimate.accepted, bool) or not estimate.accepted:
        return _invalid("estimate_not_accepted", method=estimate.method, budget=budget)
    if estimate.status != "ESTIMATE_AVAILABLE":
        return _invalid("estimate_status_not_available", method=estimate.method, budget=budget)
    if estimate.method not in ("M", "T"):
        return _invalid("unsupported_estimation_method", method=estimate.method, budget=budget)

    start = estimate.interval_start_ns
    end = estimate.interval_end_ns
    reference = estimate.reference_time_ns
    if not all(_integer(v) for v in (start, end, reference)):
        return _invalid("invalid_estimate_time_fields", method=estimate.method, budget=budget)
    if start < 0 or end <= start or end > 2**53 or reference > 2**53:
        return _invalid("invalid_estimate_interval", method=estimate.method, budget=budget)
    duration = end - start
    expected_reference = start + duration // 2
    if reference != expected_reference:
        return _invalid(
            "reference_time_not_interval_midpoint",
            method=estimate.method,
            budget=budget,
            duration=duration,
            reference=reference,
        )

    if (
        not _integer(estimate.counts_delta)
        or estimate.counts_delta == 0
        or not _integer(estimate.counts_per_revolution)
        or estimate.counts_per_revolution <= 0
        or not _integer(estimate.measured_period_ns)
        or estimate.measured_period_ns != duration
    ):
        return _invalid(
            "invalid_estimate_measurement_metadata",
            estimate.method,
            budget,
            duration,
            reference,
        )
    if estimate.method == "M":
        if (
            not _integer(estimate.timer_tick_ns)
            or not _integer(estimate.timer_period_uncertainty_ns)
            or estimate.timer_tick_ns != 0
            or estimate.timer_period_uncertainty_ns != 0
        ):
            return _invalid("invalid_m_method_timer_metadata", estimate.method, budget, duration, reference)
    else:
        if (
            not _integer(estimate.timer_tick_ns)
            or estimate.timer_tick_ns <= 0
            or not _integer(estimate.timer_period_uncertainty_ns)
            or estimate.timer_period_uncertainty_ns != estimate.timer_tick_ns
            or duration <= estimate.timer_period_uncertainty_ns
        ):
            return _invalid("invalid_t_method_timer_metadata", estimate.method, budget, duration, reference)

    values = (
        estimate.velocity_rad_s,
        estimate.velocity_lower_bound_rad_s,
        estimate.velocity_upper_bound_rad_s,
    )
    if not all(_finite_number(v) for v in values):
        return _invalid(
            "non_finite_velocity_bound", estimate.method, budget, duration, reference
        )
    velocity, lower, upper = (float(v) for v in values)
    if lower > upper:
        return _invalid(
            "velocity_interval_reversed", estimate.method, budget, duration, reference
        )
    if not lower <= velocity <= upper:
        return _invalid(
            "velocity_estimate_outside_bounds", estimate.method, budget, duration, reference
        )

    # Use the larger side of the interval, including asymmetric T-method bounds.
    quantization_bound = max(velocity - lower, upper - velocity)
    if not math.isfinite(quantization_bound) or quantization_bound < 0.0:
        return _invalid(
            "quantization_bound_arithmetic_invalid", estimate.method, budget, duration, reference
        )
    remaining = budget - quantization_bound
    if not math.isfinite(remaining):
        return _invalid(
            "budget_margin_arithmetic_overflow", estimate.method, budget, duration, reference
        )

    eligible = remaining >= 0.0
    status = "WITHIN_BUDGET" if eligible else "OVER_BUDGET"
    reason = (
        "quantization_bound_within_allocated_budget"
        if eligible else "quantization_bound_exceeds_allocated_budget"
    )
    return ErrorBudgetAssessment(
        True,
        eligible,
        status,
        reason,
        estimate.method,
        velocity,
        quantization_bound,
        budget,
        remaining,
        duration,
        reference,
    )

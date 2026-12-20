"""Offline total velocity-error envelope at an uncertain common reference time."""
from dataclasses import dataclass
import math

from servo_encoder_error_budget import ErrorBudgetAssessment
from servo_encoder_mt_velocity import VelocityEstimate


@dataclass(frozen=True)
class TotalVelocityErrorBudget:
    assessment_valid: bool
    eligible: bool | None
    status: str
    reason: str
    method: str
    quantization_error_bound_rad_s: float | None
    dynamic_alignment_error_bound_rad_s: float | None
    mean_absolute_time_distance_s: float | None
    total_error_bound_rad_s: float | None
    allowed_total_error_budget_rad_s: float | None
    remaining_budget_rad_s: float | None
    measurement_interval_start_ns: int | None
    measurement_interval_end_ns: int | None
    common_reference_time_ns: int | None
    reference_time_uncertainty_ns: int | None


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _finite_number(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def _label(value):
    return (
        isinstance(value, str)
        and bool(value)
        and value == value.strip()
        and len(value) <= 128
        and not any(ord(char) < 32 or ord(char) == 127 for char in value)
    )


def _invalid(reason, method="NONE", budget=None, start=None, end=None, reference=None, uncertainty=None):
    return TotalVelocityErrorBudget(
        False, None, "INDETERMINATE", reason, method,
        None, None, None, None, budget, None,
        start, end, reference, uncertainty,
    )


def _mean_absolute_distance_ns(start, end, reference):
    """Exact-form piecewise mean(|t-reference|) over a uniform time interval."""
    duration = end - start
    if reference <= start:
        return (start + end - 2 * reference) / 2.0
    if reference >= end:
        return (2 * reference - start - end) / 2.0
    left = reference - start
    right = end - reference
    return (left * left + right * right) / (2.0 * duration)


def assess_total_velocity_error_budget(
    estimate,
    quantization_assessment,
    common_reference_time_ns,
    reference_time_uncertainty_ns,
    max_abs_acceleration_rad_s2,
    allowed_total_error_budget_rad_s,
    estimate_reference_clock_id,
    target_reference_clock_id,
    estimate_alignment_revision,
    target_alignment_revision,
    estimate_positive_direction_convention,
    target_positive_direction_convention,
):
    """Build a deterministic total-error envelope at a common reference time.

    The quantization bound is consumed from the 56.474 assessment. The
    interval-average-to-reference-time allowance is computed using the
    56.472 mean absolute time distance and a caller-declared acceleration
    bound that must cover the entire measurement-to-target time span.

    Target-reference uncertainty is an interval [t_ref-u, t_ref+u]. Since
    mean absolute time distance is convex in t_ref, its maximum on that
    interval is attained at one of the two endpoints. Component bounds are
    combined with the triangle inequality; no independence/RSS assumption
    is made. This is a single-candidate envelope, not an M/T comparison.
    """
    if not _finite_number(allowed_total_error_budget_rad_s):
        return _invalid("invalid_total_error_budget")
    budget = float(allowed_total_error_budget_rad_s)
    if budget < 0.0:
        return _invalid("negative_total_error_budget")

    if not isinstance(estimate, VelocityEstimate):
        return _invalid("estimate_type_mismatch", budget=budget)
    if not isinstance(quantization_assessment, ErrorBudgetAssessment):
        return _invalid("quantization_assessment_type_mismatch", estimate.method, budget)
    if estimate.method not in ("M", "T"):
        return _invalid("unsupported_estimation_method", estimate.method, budget)
    if estimate.accepted is not True or estimate.status != "ESTIMATE_AVAILABLE":
        return _invalid("estimate_not_accepted", estimate.method, budget)
    if quantization_assessment.assessment_valid is not True:
        return _invalid("quantization_assessment_invalid", estimate.method, budget)
    if not isinstance(quantization_assessment.eligible, bool):
        return _invalid("quantization_assessment_eligibility_invalid", estimate.method, budget)
    expected_quant_status = "WITHIN_BUDGET" if quantization_assessment.eligible else "OVER_BUDGET"
    if quantization_assessment.status != expected_quant_status:
        return _invalid("quantization_assessment_status_inconsistent", estimate.method, budget)
    if quantization_assessment.method != estimate.method:
        return _invalid("quantization_method_mismatch", estimate.method, budget)

    start = estimate.interval_start_ns
    end = estimate.interval_end_ns
    estimate_reference = estimate.reference_time_ns
    if not all(_integer(value) for value in (start, end, estimate_reference)):
        return _invalid("invalid_estimate_time_fields", estimate.method, budget)
    if start < 0 or end <= start or end > 2**53 or estimate_reference < 0 or estimate_reference > 2**53:
        return _invalid("invalid_measurement_interval", estimate.method, budget, start, end)
    duration = end - start
    if estimate_reference != start + duration // 2:
        return _invalid("estimate_reference_not_interval_midpoint", estimate.method, budget, start, end, estimate_reference)
    if quantization_assessment.interval_duration_ns != duration:
        return _invalid("quantization_duration_mismatch", estimate.method, budget, start, end, estimate_reference)
    if quantization_assessment.reference_time_ns != estimate_reference:
        return _invalid("quantization_reference_time_mismatch", estimate.method, budget, start, end, estimate_reference)
    if (
        not _finite_number(estimate.velocity_rad_s)
        or not _finite_number(quantization_assessment.velocity_estimate_rad_s)
        or float(estimate.velocity_rad_s) != float(quantization_assessment.velocity_estimate_rad_s)
    ):
        return _invalid("quantization_estimate_value_mismatch", estimate.method, budget, start, end, estimate_reference)
    if not _finite_number(quantization_assessment.quantization_error_bound_rad_s):
        return _invalid("invalid_quantization_error_bound", estimate.method, budget, start, end, estimate_reference)
    quantization_bound = float(quantization_assessment.quantization_error_bound_rad_s)
    if quantization_bound < 0.0:
        return _invalid("negative_quantization_error_bound", estimate.method, budget, start, end, estimate_reference)

    if not _integer(common_reference_time_ns) or not 0 <= common_reference_time_ns <= 2**53:
        return _invalid("invalid_common_reference_time", estimate.method, budget, start, end)
    if not _integer(reference_time_uncertainty_ns) or reference_time_uncertainty_ns < 0:
        return _invalid("invalid_reference_time_uncertainty", estimate.method, budget, start, end, common_reference_time_ns)
    reference_low = common_reference_time_ns - reference_time_uncertainty_ns
    reference_high = common_reference_time_ns + reference_time_uncertainty_ns
    if reference_low < 0 or reference_high > 2**53:
        return _invalid("reference_time_uncertainty_out_of_range", estimate.method, budget, start, end, common_reference_time_ns, reference_time_uncertainty_ns)

    if not _finite_number(max_abs_acceleration_rad_s2):
        return _invalid("invalid_acceleration_bound", estimate.method, budget, start, end, common_reference_time_ns, reference_time_uncertainty_ns)
    acceleration = float(max_abs_acceleration_rad_s2)
    if acceleration < 0.0:
        return _invalid("negative_acceleration_bound", estimate.method, budget, start, end, common_reference_time_ns, reference_time_uncertainty_ns)

    labels = (
        estimate_reference_clock_id, target_reference_clock_id,
        estimate_alignment_revision, target_alignment_revision,
        estimate_positive_direction_convention, target_positive_direction_convention,
    )
    if not all(_label(value) for value in labels):
        return _invalid("invalid_alignment_or_direction_metadata", estimate.method, budget, start, end, common_reference_time_ns, reference_time_uncertainty_ns)
    if estimate_reference_clock_id != target_reference_clock_id:
        return _invalid("reference_clock_mismatch", estimate.method, budget, start, end, common_reference_time_ns, reference_time_uncertainty_ns)
    if estimate_alignment_revision != target_alignment_revision:
        return _invalid("alignment_revision_mismatch", estimate.method, budget, start, end, common_reference_time_ns, reference_time_uncertainty_ns)
    if estimate_positive_direction_convention != target_positive_direction_convention:
        return _invalid("positive_direction_convention_mismatch", estimate.method, budget, start, end, common_reference_time_ns, reference_time_uncertainty_ns)

    # Convexity means the maximum over the uncertain target-time interval
    # occurs at one of its endpoints; both are evaluated explicitly.
    distance_low_ns = _mean_absolute_distance_ns(start, end, reference_low)
    distance_high_ns = _mean_absolute_distance_ns(start, end, reference_high)
    mean_distance_s = max(distance_low_ns, distance_high_ns) / 1e9
    dynamic_bound = acceleration * mean_distance_s
    total_bound = quantization_bound + dynamic_bound
    if not all(math.isfinite(value) for value in (mean_distance_s, dynamic_bound, total_bound)):
        return _invalid("total_error_bound_arithmetic_overflow", estimate.method, budget, start, end, common_reference_time_ns, reference_time_uncertainty_ns)
    remaining = budget - total_bound
    if not math.isfinite(remaining):
        return _invalid("total_budget_margin_arithmetic_overflow", estimate.method, budget, start, end, common_reference_time_ns, reference_time_uncertainty_ns)

    eligible = remaining >= 0.0
    status = "WITHIN_TOTAL_BUDGET" if eligible else "OVER_TOTAL_BUDGET"
    reason = "combined_quantization_and_dynamic_bound_within_budget" if eligible else "combined_bound_exceeds_total_budget"
    return TotalVelocityErrorBudget(
        True, eligible, status, reason, estimate.method,
        quantization_bound, dynamic_bound, mean_distance_s, total_bound,
        budget, remaining, start, end, common_reference_time_ns,
        reference_time_uncertainty_ns,
    )

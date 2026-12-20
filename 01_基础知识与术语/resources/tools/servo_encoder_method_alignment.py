"""Offline common-time comparison for M/T incremental-encoder velocity estimates."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class MethodComparison:
    accepted: bool
    status: str
    reason: str
    common_reference_time_ns: int
    method_a: str
    method_b: str
    mean_time_distance_a_s: float
    mean_time_distance_b_s: float
    dynamic_allowance_a_rad_s: float
    dynamic_allowance_b_rad_s: float
    aligned_lower_a_rad_s: float
    aligned_upper_a_rad_s: float
    aligned_lower_b_rad_s: float
    aligned_upper_b_rad_s: float
    overlap_rad_s: float
    separation_gap_rad_s: float


def _invalid(reason, common_time=0, method_a="NONE", method_b="NONE"):
    return MethodComparison(False, "INDETERMINATE", reason, common_time,
        method_a, method_b, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)


def _int_ns(v):
    return not isinstance(v, bool) and isinstance(v, int) and -2**53 <= v <= 2**53


def _label(v):
    return isinstance(v, str) and bool(v) and v == v.strip() and len(v) <= 128 and not any(ord(c) < 32 or ord(c) == 127 for c in v)


def _finite(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(float(v))


def _interval(method, start, end, lower, upper):
    if method not in ("M", "T"):
        return "invalid_estimator_method"
    if not _int_ns(start) or not _int_ns(end) or end <= start:
        return "invalid_measurement_interval"
    if not _finite(lower) or not _finite(upper) or lower > upper:
        return "invalid_velocity_interval"
    if not all(math.isfinite(float(v)) for v in (lower, upper)):
        return "invalid_velocity_interval"
    return None


def _mean_abs_time_distance_ns(start, end, reference):
    duration = end - start
    midpoint_twice = start + end
    if reference <= start:
        return (midpoint_twice / 2.0 - reference)
    if reference >= end:
        return (reference - midpoint_twice / 2.0)
    left = reference - start
    right = end - reference
    return (left * left + right * right) / (2.0 * duration)


def _one_side(start, end, reference, lower, upper, acceleration_bound):
    mean_distance_s = _mean_abs_time_distance_ns(start, end, reference) / 1e9
    allowance = acceleration_bound * mean_distance_s
    lo = float(lower) - allowance
    hi = float(upper) + allowance
    return mean_distance_s, allowance, lo, hi


def compare_method_estimates(
    method_a, interval_start_a_ns, interval_end_a_ns,
    velocity_lower_a_rad_s, velocity_upper_a_rad_s,
    method_b, interval_start_b_ns, interval_end_b_ns,
    velocity_lower_b_rad_s, velocity_upper_b_rad_s,
    common_reference_time_ns, max_abs_acceleration_rad_s2,
    reference_clock_id_a, reference_clock_id_b,
    alignment_revision_a, alignment_revision_b,
    positive_direction_convention_a, positive_direction_convention_b,
):
    """Expand each interval-average speed interval to a common time using |a|<=A.

    The deterministic allowance is A * mean(|t-t_ref|) over the sample interval.
    This is a comparison bound, not an extrapolated speed estimate.
    """
    if not _int_ns(common_reference_time_ns):
        return _invalid("invalid_common_reference_time")
    if not _finite(max_abs_acceleration_rad_s2) or float(max_abs_acceleration_rad_s2) < 0.0:
        return _invalid("invalid_acceleration_bound", common_reference_time_ns)
    if not all(_label(v) for v in (
        reference_clock_id_a, reference_clock_id_b,
        alignment_revision_a, alignment_revision_b,
        positive_direction_convention_a, positive_direction_convention_b,
    )):
        return _invalid("invalid_time_or_direction_metadata", common_reference_time_ns)
    if reference_clock_id_a != reference_clock_id_b:
        return _invalid("reference_clock_mismatch", common_reference_time_ns)
    if alignment_revision_a != alignment_revision_b:
        return _invalid("alignment_revision_mismatch", common_reference_time_ns)
    if positive_direction_convention_a != positive_direction_convention_b:
        return _invalid("positive_direction_convention_mismatch", common_reference_time_ns)

    err_a = _interval(method_a, interval_start_a_ns, interval_end_a_ns, velocity_lower_a_rad_s, velocity_upper_a_rad_s)
    if err_a:
        return _invalid("method_a_" + err_a, common_reference_time_ns, method_a if isinstance(method_a, str) else "NONE", method_b if isinstance(method_b, str) else "NONE")
    err_b = _interval(method_b, interval_start_b_ns, interval_end_b_ns, velocity_lower_b_rad_s, velocity_upper_b_rad_s)
    if err_b:
        return _invalid("method_b_" + err_b, common_reference_time_ns, method_a, method_b)

    acceleration = float(max_abs_acceleration_rad_s2)
    da, aa, alo, ahi = _one_side(interval_start_a_ns, interval_end_a_ns, common_reference_time_ns, velocity_lower_a_rad_s, velocity_upper_a_rad_s, acceleration)
    db, ab, blo, bhi = _one_side(interval_start_b_ns, interval_end_b_ns, common_reference_time_ns, velocity_lower_b_rad_s, velocity_upper_b_rad_s, acceleration)
    values = (da, db, aa, ab, alo, ahi, blo, bhi)
    if not all(math.isfinite(v) for v in values):
        return _invalid("alignment_bound_arithmetic_overflow", common_reference_time_ns, method_a, method_b)

    overlap = max(0.0, min(ahi, bhi) - max(alo, blo))
    gap = max(0.0, max(alo, blo) - min(ahi, bhi))
    status = "COMPATIBLE_WITHIN_DECLARED_BOUNDS" if gap == 0.0 else "DISJOINT_AFTER_DECLARED_ALIGNMENT_BOUNDS"
    reason = "aligned_velocity_intervals_overlap" if gap == 0.0 else "aligned_velocity_intervals_do_not_overlap"
    return MethodComparison(True, status, reason, common_reference_time_ns,
        method_a, method_b, da, db, aa, ab, alo, ahi, blo, bhi, overlap, gap)

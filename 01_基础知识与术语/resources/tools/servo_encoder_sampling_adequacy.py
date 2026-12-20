"""Offline sampling-adequacy bound for quadrature A/B state observation."""
from dataclasses import dataclass
from fractions import Fraction

_MAX_EXACT_INTEGER = 2**53
_MAX_SAMPLES = 100_000


@dataclass(frozen=True)
class SamplingGapAssessment:
    sample_index: int
    observed_gap_ns: int
    worst_case_gap_ns: int
    status: str
    margin_ns: Fraction


@dataclass(frozen=True)
class QuadratureSamplingAdequacy:
    accepted: bool
    status: str
    reason: str
    line_cycles_per_revolution: int | None
    max_abs_speed_rpm: int | None
    max_state_transition_rate_hz: Fraction | None
    minimum_edge_interval_ns: Fraction | None
    per_timestamp_uncertainty_ns: int | None
    gaps: tuple[SamplingGapAssessment, ...]
    guaranteed_gap_count: int
    unproven_gap_count: int


def _invalid(reason):
    return QuadratureSamplingAdequacy(
        False, "INDETERMINATE", reason, None, None, None, None, None, (), 0, 0
    )


def _bounded_positive_integer(value):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and 0 < value <= _MAX_EXACT_INTEGER
    )


def assess_quadrature_sampling_adequacy(
    sample_timestamps_ns,
    line_cycles_per_revolution,
    max_abs_speed_rpm,
    per_timestamp_uncertainty_ns=0,
):
    """Check if each worst-case sample gap is shorter than one A/B state period.

    Full quadrature decoding observes four state changes per encoder line cycle.
    Thus f_state_max = 4 * line_cycles_per_revolution * max_abs_speed_rpm / 60.
    A sample gap receives a guarantee only when the measured gap plus twice
    the per-sample timestamp uncertainty is strictly below 1 / f_state_max.
    """
    if not _bounded_positive_integer(line_cycles_per_revolution):
        return _invalid("invalid_line_cycles_per_revolution")
    if not _bounded_positive_integer(max_abs_speed_rpm):
        return _invalid("invalid_max_abs_speed_rpm")
    if (
        not isinstance(per_timestamp_uncertainty_ns, int)
        or isinstance(per_timestamp_uncertainty_ns, bool)
        or per_timestamp_uncertainty_ns < 0
        or per_timestamp_uncertainty_ns > _MAX_EXACT_INTEGER
    ):
        return _invalid("invalid_per_timestamp_uncertainty")
    if not isinstance(sample_timestamps_ns, (tuple, list)):
        return _invalid("sample_timestamps_must_be_tuple_or_list")
    if len(sample_timestamps_ns) < 2:
        return _invalid("at_least_two_sample_timestamps_required")
    if len(sample_timestamps_ns) > _MAX_SAMPLES:
        return _invalid("sample_limit_exceeded")
    if any(
        not isinstance(value, int)
        or isinstance(value, bool)
        or value < 0
        or value > _MAX_EXACT_INTEGER
        for value in sample_timestamps_ns
    ):
        return _invalid("invalid_sample_timestamp")
    if any(
        right <= left
        for left, right in zip(sample_timestamps_ns, sample_timestamps_ns[1:])
    ):
        return _invalid("sample_timestamps_not_strictly_increasing")

    max_rate_hz = Fraction(
        4 * line_cycles_per_revolution * max_abs_speed_rpm,
        60,
    )
    minimum_edge_interval_ns = Fraction(1_000_000_000, 1) / max_rate_hz
    gaps = []
    guaranteed_count = 0
    unproven_count = 0

    for sample_index, (left, right) in enumerate(
        zip(sample_timestamps_ns, sample_timestamps_ns[1:]), start=1
    ):
        observed_gap = right - left
        worst_case_gap = observed_gap + 2 * per_timestamp_uncertainty_ns
        margin = minimum_edge_interval_ns - worst_case_gap
        guaranteed = Fraction(worst_case_gap, 1) < minimum_edge_interval_ns
        gaps.append(
            SamplingGapAssessment(
                sample_index,
                observed_gap,
                worst_case_gap,
                "GUARANTEED_AT_MOST_ONE_STATE_CHANGE"
                if guaranteed
                else "NOT_GUARANTEED",
                margin,
            )
        )
        if guaranteed:
            guaranteed_count += 1
        else:
            unproven_count += 1

    all_guaranteed = unproven_count == 0
    return QuadratureSamplingAdequacy(
        True,
        "SUFFICIENT_FOR_AT_MOST_ONE_STATE_CHANGE"
        if all_guaranteed
        else "NOT_GUARANTEED",
        "all_sample_gaps_below_minimum_edge_interval"
        if all_guaranteed
        else "one_or_more_sample_gaps_do_not_exclude_multiple_state_changes",
        line_cycles_per_revolution,
        max_abs_speed_rpm,
        max_rate_hz,
        minimum_edge_interval_ns,
        per_timestamp_uncertainty_ns,
        tuple(gaps),
        guaranteed_count,
        unproven_count,
    )

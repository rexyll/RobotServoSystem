"""Offline RS-422 stub electrical-length heuristic calculator."""
from dataclasses import dataclass
from fractions import Fraction

_MAX_EXACT_INTEGER = 2**53
_SPEED_OF_LIGHT_M_PER_S = 299_792_458
_GUIDELINE_DENOMINATOR = 8


@dataclass(frozen=True)
class RS422StubTimingAssessment:
    valid: bool
    status: str
    reason: str
    stub_length_mm: int | None
    cable_velocity_factor_permille: int | None
    rise_time_ns_at_tap: int | None
    fall_time_ns_at_tap: int | None
    fastest_edge_time_ns_at_tap: int | None
    one_way_stub_delay_ns: Fraction
    round_trip_stub_delay_ns: Fraction
    guideline_one_way_delay_limit_ns: Fraction
    maximum_stub_length_mm: Fraction
    transition_time_fraction: Fraction
    guideline_limit_utilization_basis_points: Fraction


def _invalid(reason):
    return RS422StubTimingAssessment(
        False, "INDETERMINATE", reason,
        None, None, None, None, None,
        Fraction(0), Fraction(0), Fraction(0), Fraction(0),
        Fraction(0), Fraction(0),
    )


def _is_integer(value, minimum=0, maximum=_MAX_EXACT_INTEGER):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and minimum <= value <= maximum
    )


def assess_rs422_stub_timing(
    stub_length_mm,
    cable_velocity_factor_permille,
    rise_time_ns_at_tap,
    fall_time_ns_at_tap,
):
    """Compare one-way stub propagation to the fastest local 0%-100% edge.

    TI AN-1031 §9 gives a typical guideline: a stub may be considered a
    transmission line when its one-way propagation delay exceeds 1/8 of the
    transition time. The transition time is measured from 0% to 100% at the
    stub interconnect, using whichever of rise/fall is faster.

    This is a topology screening heuristic, not a pass/fail signal-integrity
    guarantee. The caller must provide edge bounds at the actual tap. Using a
    driver-pin edge time for a distant tap is not generally equivalent because
    the trunk can slow the edge as it propagates.
    """
    if not _is_integer(stub_length_mm, 0):
        return _invalid("invalid_stub_length_mm")
    if not _is_integer(cable_velocity_factor_permille, 1, 1000):
        return _invalid("invalid_cable_velocity_factor_permille")
    if not _is_integer(rise_time_ns_at_tap, 1):
        return _invalid("invalid_rise_time_ns_at_tap")
    if not _is_integer(fall_time_ns_at_tap, 1):
        return _invalid("invalid_fall_time_ns_at_tap")

    fastest = min(rise_time_ns_at_tap, fall_time_ns_at_tap)
    one_way = Fraction(
        stub_length_mm * 1_000_000_000,
        _SPEED_OF_LIGHT_M_PER_S * cable_velocity_factor_permille,
    )
    round_trip = 2 * one_way
    limit = Fraction(fastest, _GUIDELINE_DENOMINATOR)
    max_length = Fraction(
        fastest * _SPEED_OF_LIGHT_M_PER_S * cable_velocity_factor_permille,
        _GUIDELINE_DENOMINATOR * 1_000_000_000,
    )
    transition_fraction = one_way / fastest
    utilization = one_way / limit * 10_000

    within = one_way <= limit
    return RS422StubTimingAssessment(
        True,
        "WITHIN_TIA_AN1031_TYPICAL_GUIDELINE"
        if within else "EXCEEDS_TIA_AN1031_TYPICAL_GUIDELINE",
        "one_way_stub_delay_at_or_below_one_eighth_fastest_local_edge"
        if within else "one_way_stub_delay_exceeds_one_eighth_fastest_local_edge",
        stub_length_mm,
        cable_velocity_factor_permille,
        rise_time_ns_at_tap,
        fall_time_ns_at_tap,
        fastest,
        one_way,
        round_trip,
        limit,
        max_length,
        transition_fraction,
        utilization,
    )

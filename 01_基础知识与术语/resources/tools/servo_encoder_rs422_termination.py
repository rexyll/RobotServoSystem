"""Offline RS-422 termination matching and receiver-load calculator."""
from dataclasses import dataclass
from fractions import Fraction

_MAX_EXACT_INTEGER = 2**53


@dataclass(frozen=True)
class RS422TerminationAssessment:
    valid: bool
    status: str
    reason: str
    termination_min_milliohm: Fraction | None
    termination_max_milliohm: Fraction | None
    worst_case_relative_impedance_error: Fraction | None
    worst_case_reflection_coefficient: Fraction
    worst_case_reflection_basis_points: Fraction
    receiver_branch_min_milliohm: Fraction | None
    receiver_load_min_milliohm: Fraction | None
    bias_load_min_milliohm: Fraction | None
    total_differential_load_min_milliohm: Fraction
    driver_reference_test_load_milliohm: int
    driver_load_relation: str


def _invalid(reason):
    return RS422TerminationAssessment(
        False, "INDETERMINATE", reason,
        None, None, None, Fraction(1), Fraction(10_000),
        None, None, None, Fraction(0), 0, "UNKNOWN",
    )


def _is_integer(value, minimum=0, maximum=_MAX_EXACT_INTEGER):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and minimum <= value <= maximum
    )


def _worst_corner_metric(rt_min, rt_max, z_min, z_max, metric):
    return max(
        metric(rt_min, z_min), metric(rt_min, z_max),
        metric(rt_max, z_min), metric(rt_max, z_max),
    )


def assess_rs422_termination_load(
    cable_differential_impedance_min_milliohm,
    cable_differential_impedance_max_milliohm,
    termination_nominal_milliohm,
    termination_tolerance_basis_points,
    receiver_differential_input_resistance_min_milliohm,
    receiver_count,
    driver_reference_test_load_milliohm,
    bias_network_differential_resistance_min_milliohm=None,
):
    """Calculate mismatch and lumped differential load using exact fractions.

    Resistances use integer mΩ. Cable impedance is differential characteristic
    impedance, not conductor resistance or single-ended impedance to ground.
    termination_nominal_milliohm=None models an unterminated cable end.
    Receiver resistance must be an explicit differential minimum; a
    single-input-to-ground datasheet parameter is not silently converted.
    The driver reference load is a comparison point only, not a VOD guarantee
    extrapolation to another load.
    """
    z0_min = cable_differential_impedance_min_milliohm
    z0_max = cable_differential_impedance_max_milliohm
    if not _is_integer(z0_min, 1) or not _is_integer(z0_max, 1):
        return _invalid("invalid_cable_differential_impedance")
    if z0_min > z0_max:
        return _invalid("reversed_cable_differential_impedance_range")

    if termination_nominal_milliohm is None:
        if not _is_integer(termination_tolerance_basis_points, 0, 0):
            return _invalid("tolerance_requires_termination_resistor")
        rt_min = rt_max = None
        gamma = Fraction(1, 1)
        relative_error = None
    else:
        if not _is_integer(termination_nominal_milliohm, 1):
            return _invalid("invalid_termination_nominal")
        if not _is_integer(termination_tolerance_basis_points, 0, 9_999):
            return _invalid("invalid_termination_tolerance_basis_points")
        tolerance = Fraction(termination_tolerance_basis_points, 10_000)
        nominal = Fraction(termination_nominal_milliohm, 1)
        rt_min = nominal * (1 - tolerance)
        rt_max = nominal * (1 + tolerance)
        z_min = Fraction(z0_min, 1)
        z_max = Fraction(z0_max, 1)
        gamma = _worst_corner_metric(
            rt_min, rt_max, z_min, z_max,
            lambda rt, z: abs((rt - z) / (rt + z)),
        )
        relative_error = _worst_corner_metric(
            rt_min, rt_max, z_min, z_max,
            lambda rt, z: abs(rt - z) / z,
        )

    receiver_ri = receiver_differential_input_resistance_min_milliohm
    if not _is_integer(receiver_ri, 1):
        return _invalid("invalid_receiver_differential_input_resistance_min")
    if not _is_integer(receiver_count, 0, 64):
        return _invalid("invalid_receiver_count")
    if not _is_integer(driver_reference_test_load_milliohm, 1):
        return _invalid("invalid_driver_reference_test_load")
    if bias_network_differential_resistance_min_milliohm is not None:
        if not _is_integer(bias_network_differential_resistance_min_milliohm, 1):
            return _invalid("invalid_bias_network_differential_resistance_min")

    conductance = Fraction(0, 1)
    if rt_min is not None:
        conductance += Fraction(1, 1) / rt_min

    receiver_branch = None
    receiver_load = None
    if receiver_count:
        receiver_branch = Fraction(receiver_ri, 1)
        conductance += Fraction(receiver_count, 1) / receiver_branch
        receiver_load = receiver_branch / receiver_count

    bias_load = None
    if bias_network_differential_resistance_min_milliohm is not None:
        bias_load = Fraction(bias_network_differential_resistance_min_milliohm, 1)
        conductance += Fraction(1, 1) / bias_load

    if conductance <= 0:
        return _invalid("no_differential_load_path")

    total_load = Fraction(1, 1) / conductance
    reference = Fraction(driver_reference_test_load_milliohm, 1)
    if total_load < reference:
        relation = "HEAVIER_THAN_REFERENCE_TEST_LOAD"
    elif total_load > reference:
        relation = "LIGHTER_THAN_REFERENCE_TEST_LOAD"
    else:
        relation = "EQUAL_TO_REFERENCE_TEST_LOAD"

    return RS422TerminationAssessment(
        True, "CALCULATED", "termination_reflection_and_lumped_load_calculated",
        rt_min, rt_max, relative_error, gamma, gamma * 10_000,
        receiver_branch, receiver_load, bias_load, total_load,
        driver_reference_test_load_milliohm, relation,
    )

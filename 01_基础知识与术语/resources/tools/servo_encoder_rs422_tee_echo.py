"""Offline first-order RS-422 T-stub reflection and echo budget model.

Ideal lossless three-port junction. All impedances are differential-mode
characteristic/load impedances expressed in milliohms. No waveform solver,
loss, dispersion, connector parasitics, source/load re-reflections, or
multi-stub interactions are modeled.
"""
from dataclasses import dataclass
from fractions import Fraction

_MAX = 2**53
_C_M_PER_S = 299_792_458


@dataclass(frozen=True)
class RS422TeeEchoAssessment:
    valid: bool
    status: str
    reason: str
    stub_length_mm: int | None
    velocity_factor_permille: int | None
    z_left_milliohm: int | None
    z_right_milliohm: int | None
    z_stub_milliohm: int | None
    load_milliohm: int | None
    rise_time_ns: int | None
    fall_time_ns: int | None
    fastest_edge_ns: int | None
    one_way_delay_ns: Fraction
    round_trip_delay_ns: Fraction
    tee_reflection_coefficient: Fraction
    launch_voltage_coefficient_into_stub: Fraction
    load_reflection_coefficient: Fraction
    return_junction_reflection_coefficient: Fraction
    first_echo_coefficient_left: Fraction
    first_echo_coefficient_right: Fraction
    first_echo_relative_to_initial_right_trunk_launch: Fraction
    next_echo_to_first_echo_ratio: Fraction
    echo_arrival_to_edge_ratio: Fraction
    first_echo_timing_status: str


def _invalid(reason):
    return RS422TeeEchoAssessment(
        valid=False,
        status="INDETERMINATE",
        reason=reason,
        stub_length_mm=None,
        velocity_factor_permille=None,
        z_left_milliohm=None,
        z_right_milliohm=None,
        z_stub_milliohm=None,
        load_milliohm=None,
        rise_time_ns=None,
        fall_time_ns=None,
        fastest_edge_ns=None,
        one_way_delay_ns=Fraction(0),
        round_trip_delay_ns=Fraction(0),
        tee_reflection_coefficient=Fraction(0),
        launch_voltage_coefficient_into_stub=Fraction(0),
        load_reflection_coefficient=Fraction(0),
        return_junction_reflection_coefficient=Fraction(0),
        first_echo_coefficient_left=Fraction(0),
        first_echo_coefficient_right=Fraction(0),
        first_echo_relative_to_initial_right_trunk_launch=Fraction(0),
        next_echo_to_first_echo_ratio=Fraction(0),
        echo_arrival_to_edge_ratio=Fraction(0),
        first_echo_timing_status="INDETERMINATE",
    )


def _is_int(value, minimum=0):
    return isinstance(value, int) and not isinstance(value, bool) and minimum <= value <= _MAX


def _parallel(*values):
    return Fraction(1, sum((Fraction(1, value) for value in values), Fraction(0)))


def _gamma(z_load, z_line):
    if z_load is None:
        return Fraction(1)
    if z_load == 0:
        return Fraction(-1)
    return Fraction(z_load - z_line, z_load + z_line)


def assess_rs422_tee_stub_echo(
    stub_length_mm,
    velocity_factor_permille,
    z_left_milliohm,
    z_right_milliohm,
    z_stub_milliohm,
    load_milliohm,
    rise_time_ns,
    fall_time_ns,
):
    """Calculate the initial tee reflection and first open/short/load echo.

    A wave arrives from the left main trunk. The right trunk and stub are the
    two outgoing ports at the tee. After one stub round trip, the load-reflected
    wave returns to the tee and launches an echo into each main-trunk branch.

    None means an open-circuit stub end; zero means a short; a positive integer
    is a resistive differential termination. Values are synthetic model inputs.
    """
    if not _is_int(stub_length_mm):
        return _invalid("invalid_stub_length_mm")
    if not _is_int(velocity_factor_permille, 1) or velocity_factor_permille > 1000:
        return _invalid("invalid_velocity_factor_permille")
    if not all(_is_int(z, 1) for z in (z_left_milliohm, z_right_milliohm, z_stub_milliohm)):
        return _invalid("invalid_characteristic_impedance_milliohm")
    if load_milliohm is not None and not _is_int(load_milliohm):
        return _invalid("invalid_load_milliohm")
    if not _is_int(rise_time_ns, 1) or not _is_int(fall_time_ns, 1):
        return _invalid("invalid_edge_time_ns")

    fastest = min(rise_time_ns, fall_time_ns)
    one_way = Fraction(stub_length_mm * 1_000_000_000,
                       _C_M_PER_S * velocity_factor_permille)
    round_trip = 2 * one_way

    z_out_from_left = _parallel(z_right_milliohm, z_stub_milliohm)
    gamma_tee = (z_out_from_left - z_left_milliohm) / (z_out_from_left + z_left_milliohm)
    launch_stub = 1 + gamma_tee
    gamma_load = _gamma(load_milliohm, z_stub_milliohm)

    z_out_from_stub = _parallel(z_left_milliohm, z_right_milliohm)
    gamma_return = (z_out_from_stub - z_stub_milliohm) / (z_out_from_stub + z_stub_milliohm)
    transmit_from_stub = 1 + gamma_return

    first_left = launch_stub * gamma_load * transmit_from_stub
    first_right = first_left
    # The right-trunk comparator is the wave first launched into that trunk
    # by the original left-incident event. There is no initial "forward-left"
    # wave: the original incident wave travels toward the tee from the left.
    relative_to_initial_right = (
        first_right / launch_stub if launch_stub else Fraction(0)
    )
    next_ratio = gamma_load * gamma_return
    echo_edge_ratio = round_trip / fastest
    timing = "ARRIVES_WITHIN_FASTEST_EDGE_TIME" if round_trip <= fastest else "ARRIVES_AFTER_FASTEST_EDGE_TIME"

    return RS422TeeEchoAssessment(
        True, "CALCULATED_FIRST_ORDER_IDEAL_TEE_MODEL",
        "ideal_lossless_single_stub_first_echo_only",
        stub_length_mm, velocity_factor_permille,
        z_left_milliohm, z_right_milliohm, z_stub_milliohm,
        load_milliohm, rise_time_ns, fall_time_ns, fastest,
        one_way, round_trip, gamma_tee, launch_stub, gamma_load,
        gamma_return, first_left, first_right, relative_to_initial_right,
        next_ratio, echo_edge_ratio, timing,
    )

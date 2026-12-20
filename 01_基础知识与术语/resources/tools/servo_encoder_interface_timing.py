"""Offline A/B quadrature encoder-to-receiver timing contract assessment."""
from dataclasses import dataclass
from fractions import Fraction

_MAX_EXACT_INTEGER = 2**53


@dataclass(frozen=True)
class TimingConstraint:
    name: str
    unit: str
    observed: Fraction
    required: Fraction
    margin: Fraction
    status: str


@dataclass(frozen=True)
class QuadratureInterfaceTimingAssessment:
    accepted: bool
    status: str
    reason: str
    line_cycles_per_revolution: int | None
    max_abs_speed_rpm: int | None
    cycle_rate_hz: Fraction | None
    quadrature_edge_rate_hz: Fraction | None
    cycle_period_ns: Fraction | None
    minimum_high_pulse_ns: Fraction | None
    minimum_low_pulse_ns: Fraction | None
    minimum_ab_phase_separation_ns: Fraction | None
    phase_separation_after_skew_ns: Fraction | None
    effective_receiver_min_high_ns: int | None
    effective_receiver_min_low_ns: int | None
    constraints: tuple[TimingConstraint, ...]


def _invalid(reason):
    return QuadratureInterfaceTimingAssessment(
        False, "INDETERMINATE", reason,
        None, None, None, None, None, None, None, None, None,
        None, None, (),
    )


def _is_integer(value, minimum=0):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and minimum <= value <= _MAX_EXACT_INTEGER
    )


def _constraint(name, unit, observed, required, relation):
    if relation == "max":
        margin = required - observed
        passed = observed <= required
    else:
        margin = observed - required
        passed = observed >= required
    return TimingConstraint(
        name, unit, observed, required, margin, "PASS" if passed else "FAIL"
    )


def assess_quadrature_interface_timing(
    line_cycles_per_revolution,
    max_abs_speed_rpm,
    duty_cycle_min_basis_points,
    duty_cycle_max_basis_points,
    minimum_ab_phase_separation_millidegrees,
    encoder_max_cycle_rate_hz,
    receiver_max_quadrature_edge_rate_hz,
    receiver_min_high_pulse_ns,
    receiver_min_low_pulse_ns,
    receiver_min_ab_phase_separation_ns,
    input_filter_min_pulse_ns=0,
    max_relative_channel_skew_ns=0,
):
    """Compare declared encoder timing bounds with declared receiver requirements.

    10000 duty basis points means 100%. Phase angle is electrical millidegrees.
    Inputs must be guaranteed worst-case specification bounds for the intended
    operating envelope. Filter threshold is treated as a minimum pulse width
    that must pass. Relative A/B path skew is subtracted from phase separation.
    This is arithmetic contract checking, not circuit simulation or HIL.
    """
    positive = (
        ("line_cycles_per_revolution", line_cycles_per_revolution),
        ("max_abs_speed_rpm", max_abs_speed_rpm),
        ("encoder_max_cycle_rate_hz", encoder_max_cycle_rate_hz),
        ("receiver_max_quadrature_edge_rate_hz", receiver_max_quadrature_edge_rate_hz),
        ("receiver_min_high_pulse_ns", receiver_min_high_pulse_ns),
        ("receiver_min_low_pulse_ns", receiver_min_low_pulse_ns),
        ("receiver_min_ab_phase_separation_ns", receiver_min_ab_phase_separation_ns),
    )
    for name, value in positive:
        if not _is_integer(value, 1):
            return _invalid(f"invalid_{name}")

    if (
        not _is_integer(duty_cycle_min_basis_points, 1)
        or duty_cycle_min_basis_points >= 10_000
    ):
        return _invalid("invalid_duty_cycle_min_basis_points")
    if (
        not _is_integer(duty_cycle_max_basis_points, 1)
        or duty_cycle_max_basis_points >= 10_000
        or duty_cycle_min_basis_points > duty_cycle_max_basis_points
    ):
        return _invalid("invalid_duty_cycle_max_basis_points_or_order")
    if (
        not _is_integer(minimum_ab_phase_separation_millidegrees, 1)
        or minimum_ab_phase_separation_millidegrees > 180_000
    ):
        return _invalid("invalid_minimum_ab_phase_separation")
    if not _is_integer(input_filter_min_pulse_ns, 0):
        return _invalid("invalid_input_filter_min_pulse_ns")
    if not _is_integer(max_relative_channel_skew_ns, 0):
        return _invalid("invalid_max_relative_channel_skew_ns")

    cycle_rate = Fraction(
        line_cycles_per_revolution * max_abs_speed_rpm, 60
    )
    edge_rate = 4 * cycle_rate
    period = Fraction(
        60_000_000_000,
        line_cycles_per_revolution * max_abs_speed_rpm,
    )
    high_min = period * Fraction(duty_cycle_min_basis_points, 10_000)
    low_min = period * Fraction(10_000 - duty_cycle_max_basis_points, 10_000)
    phase_min = period * Fraction(
        minimum_ab_phase_separation_millidegrees, 360_000
    )
    phase_usable = phase_min - max_relative_channel_skew_ns
    effective_high = max(receiver_min_high_pulse_ns, input_filter_min_pulse_ns)
    effective_low = max(receiver_min_low_pulse_ns, input_filter_min_pulse_ns)

    constraints = (
        _constraint("encoder_cycle_rate", "Hz", cycle_rate,
                    Fraction(encoder_max_cycle_rate_hz, 1), "max"),
        _constraint("receiver_quadrature_edge_rate", "Hz", edge_rate,
                    Fraction(receiver_max_quadrature_edge_rate_hz, 1), "max"),
        _constraint("receiver_high_pulse_width", "ns", high_min,
                    Fraction(effective_high, 1), "min"),
        _constraint("receiver_low_pulse_width", "ns", low_min,
                    Fraction(effective_low, 1), "min"),
        _constraint("receiver_ab_phase_separation", "ns", phase_usable,
                    Fraction(receiver_min_ab_phase_separation_ns, 1), "min"),
    )
    compatible = all(item.status == "PASS" for item in constraints)
    return QuadratureInterfaceTimingAssessment(
        True,
        "COMPATIBLE" if compatible else "INCOMPATIBLE",
        "all_declared_timing_constraints_satisfied"
        if compatible else "one_or_more_declared_timing_constraints_violated",
        line_cycles_per_revolution,
        max_abs_speed_rpm,
        cycle_rate,
        edge_rate,
        period,
        high_min,
        low_min,
        phase_min,
        phase_usable,
        effective_high,
        effective_low,
        constraints,
    )

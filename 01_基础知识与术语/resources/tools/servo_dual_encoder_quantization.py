"""Deterministic dual-encoder quantization budget for aligned sampled positions."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class QuantizationAssessment:
    accepted: bool
    status: str
    reason: str
    reference_clock_id: str
    alignment_revision: str
    motor_counts_per_motor_revolution: int
    load_counts_per_load_revolution: int
    gear_ratio_motor_per_load: float
    sample_period_ns: int
    sample_rate_hz: float
    motor_output_angle_lsb_rad: float
    load_angle_lsb_rad: float
    motor_position_error_bound_rad: float
    load_position_error_bound_rad: float
    position_residual_quantization_bound_rad: float
    velocity_residual_quantization_bound_rad_s: float
    acceleration_residual_quantization_bound_rad_s2: float
    position_budget_rad: float
    velocity_budget_rad_s: float
    acceleration_budget_rad_s2: float
    violations: tuple
    bound_method: str
    statistical_independence_assumed: bool


def incremental_quadrature_counts_per_revolution(line_cycles_per_revolution, decode_multiplier=4):
    """Return decoded counts/rev from incremental line cycles and x1/x2/x4 decoding."""
    if isinstance(line_cycles_per_revolution, bool) or not isinstance(line_cycles_per_revolution, int):
        raise ValueError("line_cycles_per_revolution_must_be_integer")
    if line_cycles_per_revolution <= 0 or line_cycles_per_revolution > (2**53):
        raise ValueError("line_cycles_per_revolution_out_of_range")
    if isinstance(decode_multiplier, bool) or not isinstance(decode_multiplier, int) or decode_multiplier not in (1, 2, 4):
        raise ValueError("decode_multiplier_must_be_1_2_or_4")
    result = line_cycles_per_revolution * decode_multiplier
    if result > 2**53:
        raise ValueError("decoded_count_resolution_exceeds_exact_float_range")
    return result


def _finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def _label(value):
    return (
        isinstance(value, str) and bool(value) and value == value.strip()
        and len(value) <= 128
        and not any(ord(ch) < 32 or ord(ch) == 127 for ch in value)
    )


def _invalid(reason):
    return QuantizationAssessment(
        False, "INDETERMINATE", reason, "", "", 0, 0, 0.0, 0, 0.0,
        0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
        (reason,), "deterministic_worst_case_sum", False
    )


def assess_dual_encoder_quantization(
    motor_counts_per_motor_revolution,
    load_counts_per_load_revolution,
    gear_ratio_motor_per_load,
    sample_period_ns,
    motor_quantization_error_fraction_lsb,
    load_quantization_error_fraction_lsb,
    motor_reference_clock_id,
    load_reference_clock_id,
    motor_alignment_revision,
    load_alignment_revision,
    position_residual_budget_rad,
    velocity_residual_budget_rad_s,
    acceleration_residual_budget_rad_s2,
):
    """Bound position/velocity/acceleration quantization for uniformly sampled pairs.

    Counts/revolution are effective decoded counts at the controller interface.
    Incremental encoder line cycles must first be converted with the helper
    above; absolute encoder counts/revolution can be supplied directly.

    The gear-ratio convention is motor revolutions per load revolution. The
    motor encoder LSB is reflected to the output axis by dividing by that ratio.

    Assume both encoder position sequences have already been aligned to the
    same event timestamps, reference clock, alignment revision and uniform
    sample period. Each channel uses fixed-period first differences for
    velocity and the centered second difference for acceleration.

    If each quantized position sample error is bounded by alpha*LSB, then:
      position residual bound = alpha_m*LSB_m_out + alpha_l*LSB_l
      velocity residual bound = 2*position_bound / T
      acceleration residual bound = 4*position_bound / T^2

    The sum is deterministic worst-case interval addition, not RSS. The alpha
    factors are explicit caller declarations (e.g. 0.5 for nearest-count
    quantization or 1.0 for a one-sided full-count bound). This model excludes
    interpolation, event-period estimators, observer filters, timestamp error,
    encoder nonlinearity, mechanical errors and all other noise sources.
    """
    for value, reason in (
        (motor_counts_per_motor_revolution, "invalid_motor_counts_per_revolution"),
        (load_counts_per_load_revolution, "invalid_load_counts_per_revolution"),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0 or value > 2**53:
            return _invalid(reason)
    if not _finite(gear_ratio_motor_per_load) or gear_ratio_motor_per_load <= 0:
        return _invalid("invalid_gear_ratio")
    if isinstance(sample_period_ns, bool) or not isinstance(sample_period_ns, int) or sample_period_ns <= 0 or sample_period_ns > 2**53:
        return _invalid("invalid_sample_period")
    for value, reason in (
        (motor_reference_clock_id, "invalid_motor_reference_clock_id"),
        (load_reference_clock_id, "invalid_load_reference_clock_id"),
        (motor_alignment_revision, "invalid_motor_alignment_revision"),
        (load_alignment_revision, "invalid_load_alignment_revision"),
    ):
        if not _label(value):
            return _invalid(reason)
    if motor_reference_clock_id != load_reference_clock_id:
        return _invalid("reference_clock_mismatch")
    if motor_alignment_revision != load_alignment_revision:
        return _invalid("alignment_revision_mismatch")

    for value, reason in (
        (motor_quantization_error_fraction_lsb, "invalid_motor_quantization_error_fraction"),
        (load_quantization_error_fraction_lsb, "invalid_load_quantization_error_fraction"),
    ):
        if not _finite(value) or value < 0 or value > 1:
            return _invalid(reason)
    for value, reason in (
        (position_residual_budget_rad, "invalid_position_residual_budget"),
        (velocity_residual_budget_rad_s, "invalid_velocity_residual_budget"),
        (acceleration_residual_budget_rad_s2, "invalid_acceleration_residual_budget"),
    ):
        if not _finite(value) or value < 0:
            return _invalid(reason)

    ratio = float(gear_ratio_motor_per_load)
    motor_denominator = float(motor_counts_per_motor_revolution) * ratio
    if not math.isfinite(motor_denominator) or motor_denominator <= 0:
        return _invalid("motor_output_resolution_overflow")
    motor_lsb = (2.0 * math.pi) / motor_denominator
    load_lsb = (2.0 * math.pi) / float(load_counts_per_load_revolution)
    motor_error = float(motor_quantization_error_fraction_lsb) * motor_lsb
    load_error = float(load_quantization_error_fraction_lsb) * load_lsb
    position_bound = motor_error + load_error
    period_s = float(sample_period_ns) / 1_000_000_000.0
    sample_rate = 1.0 / period_s
    velocity_bound = 2.0 * position_bound / period_s
    acceleration_bound = 4.0 * position_bound / (period_s * period_s)
    calculated = (
        motor_lsb, load_lsb, motor_error, load_error, position_bound,
        period_s, sample_rate, velocity_bound, acceleration_bound,
    )
    if not all(math.isfinite(value) for value in calculated):
        return _invalid("quantization_budget_arithmetic_overflow")

    violations = []
    if position_bound > float(position_residual_budget_rad):
        violations.append("position_residual_quantization_budget_exceeded")
    if velocity_bound > float(velocity_residual_budget_rad_s):
        violations.append("velocity_residual_quantization_budget_exceeded")
    if acceleration_bound > float(acceleration_residual_budget_rad_s2):
        violations.append("acceleration_residual_quantization_budget_exceeded")

    accepted = not violations
    return QuantizationAssessment(
        accepted,
        "WITHIN_DECLARED_QUANTIZATION_BUDGETS" if accepted else "QUANTIZATION_BUDGET_EXCEEDED",
        "all_declared_quantization_budgets_satisfied" if accepted else "one_or_more_quantization_budgets_exceeded",
        motor_reference_clock_id,
        motor_alignment_revision,
        motor_counts_per_motor_revolution,
        load_counts_per_load_revolution,
        ratio,
        sample_period_ns,
        sample_rate,
        motor_lsb,
        load_lsb,
        motor_error,
        load_error,
        position_bound,
        velocity_bound,
        acceleration_bound,
        float(position_residual_budget_rad),
        float(velocity_residual_budget_rad_s),
        float(acceleration_residual_budget_rad_s2),
        tuple(violations),
        "deterministic_worst_case_sum",
        False,
    )

"""Dynamic residual analysis for time-aligned motor/load encoder sequences.

This offline model derives residual features from aligned samples. It does not
identify a fault cause, fit a mechanical model, tune a controller, or switch
feedback sources.
"""
from dataclasses import dataclass
import math
from typing import Tuple


@dataclass(frozen=True)
class AlignedEncoderPair:
    timestamp_ns: int
    motor_position: float
    load_position: float


@dataclass(frozen=True)
class DualEncoderDynamicAssessment:
    accepted: bool
    status: str
    reason: str
    reference_clock_id: str
    alignment_id: str
    angle_unit: str
    coordinate_frame_id: str
    direction_sign: int
    gear_ratio_motor_per_load: float
    sample_count: int
    position_residuals: Tuple[float, ...]
    velocity_residuals: Tuple[float, ...]
    acceleration_residuals: Tuple[float, ...]
    position_residual_rms: float
    velocity_residual_rms: float
    acceleration_residual_rms: float
    max_abs_position_residual: float
    max_abs_velocity_residual: float
    max_abs_acceleration_residual: float
    position_violation_indices: Tuple[int, ...]
    velocity_violation_interval_indices: Tuple[int, ...]
    acceleration_violation_midpoint_indices: Tuple[int, ...]
    reversal_sample_indices: Tuple[int, ...]
    reversal_position_residual_abs_max: float
    position_residual_limit: float
    velocity_residual_limit: float
    acceleration_residual_limit: float
    velocity_direction_deadband: float
    violations: Tuple[str, ...]
    fault_cause_identified: bool
    feedback_switch_recommended: bool


def _finite(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _nonnegative_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _valid_label(value):
    return (
        isinstance(value, str)
        and bool(value)
        and value == value.strip()
        and len(value) <= 128
        and not any(ord(char) < 32 or ord(char) == 127 for char in value)
    )


def _rms(values):
    if not values:
        return 0.0
    return math.sqrt(sum(value * value for value in values) / len(values))


def _invalid(reason):
    return DualEncoderDynamicAssessment(
        False, "INDETERMINATE", reason, "", "", "", "", 1, 0.0, 0,
        (), (), (), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
        (), (), (), (), 0.0, 0.0, 0.0, 0.0, 0.0,
        (reason,), False, False,
    )


def analyze_dual_encoder_dynamics(
    samples,
    reference_clock_id,
    alignment_id,
    angle_unit,
    coordinate_frame_id,
    gear_ratio_motor_per_load,
    direction_sign,
    zero_offset,
    position_residual_limit,
    velocity_residual_limit,
    acceleration_residual_limit,
    velocity_direction_deadband,
):
    """Compute aligned dual-encoder residual sequences and threshold features.

    Position residual:
      r_q[k] = q_load[k] - (direction_sign*q_motor[k]/gear_ratio + offset)

    Interval velocity residual uses the actual adjacent timestamp difference:
      r_v[k] = delta(q_load)/dt - direction_sign*delta(q_motor)/(N*dt)

    Acceleration residual is the difference between adjacent interval velocity
    residuals divided by the time between their interval midpoints. It is a
    finite-difference diagnostic feature, not a calibrated accelerometer.

    Reversal indices mark the sample at the end of the interval where the
    non-deadband motor-derived output direction changes. This is a temporal
    feature only; it does not diagnose backlash or any other physical cause.

    All samples must already be aligned at the same event timestamp in one
    reference clock and alignment revision. Timestamps must be strictly
    increasing. Positions are unwrapped, use one common angle unit and output
    coordinate frame. No interpolation, filtering or resampling is performed.
    """
    for value, reason in (
        (reference_clock_id, "invalid_reference_clock_id"),
        (alignment_id, "invalid_alignment_id"),
        (angle_unit, "invalid_angle_unit"),
        (coordinate_frame_id, "invalid_coordinate_frame_id"),
    ):
        if not _valid_label(value):
            return _invalid(reason)

    if not isinstance(samples, (tuple, list)) or len(samples) < 3:
        return _invalid("at_least_three_aligned_samples_required")
    if not _finite(gear_ratio_motor_per_load) or gear_ratio_motor_per_load <= 0:
        return _invalid("invalid_gear_ratio")
    if not _finite(direction_sign) or direction_sign not in (-1, 1):
        return _invalid("invalid_direction_sign")
    if not _finite(zero_offset):
        return _invalid("invalid_zero_offset")
    for value, reason in (
        (position_residual_limit, "invalid_position_residual_limit"),
        (velocity_residual_limit, "invalid_velocity_residual_limit"),
        (acceleration_residual_limit, "invalid_acceleration_residual_limit"),
        (velocity_direction_deadband, "invalid_velocity_direction_deadband"),
    ):
        if not _finite(value) or value < 0:
            return _invalid(reason)

    timestamps = []
    motor_positions = []
    load_positions = []
    previous_timestamp = -1
    for sample in samples:
        if not isinstance(sample, AlignedEncoderPair):
            return _invalid("invalid_aligned_sample_type")
        if not _nonnegative_int(sample.timestamp_ns):
            return _invalid("invalid_sample_timestamp")
        if sample.timestamp_ns <= previous_timestamp:
            return _invalid("sample_timestamps_not_strictly_increasing")
        if not _finite(sample.motor_position):
            return _invalid("invalid_motor_position")
        if not _finite(sample.load_position):
            return _invalid("invalid_load_position")
        timestamps.append(sample.timestamp_ns)
        motor_positions.append(float(sample.motor_position))
        load_positions.append(float(sample.load_position))
        previous_timestamp = sample.timestamp_ns

    ratio = float(gear_ratio_motor_per_load)
    sign = int(direction_sign)
    offset = float(zero_offset)
    predicted_positions = tuple(
        sign * motor_position / ratio + offset
        for motor_position in motor_positions
    )
    position_residuals = tuple(
        load_position - predicted
        for load_position, predicted in zip(load_positions, predicted_positions)
    )
    if not all(math.isfinite(value) for value in position_residuals):
        return _invalid("position_residual_arithmetic_overflow")

    dt_seconds = tuple(
        (timestamps[index + 1] - timestamps[index]) / 1_000_000_000.0
        for index in range(len(timestamps) - 1)
    )
    motor_output_velocities = tuple(
        sign * (motor_positions[index + 1] - motor_positions[index]) / ratio / dt
        for index, dt in enumerate(dt_seconds)
    )
    load_velocities = tuple(
        (load_positions[index + 1] - load_positions[index]) / dt
        for index, dt in enumerate(dt_seconds)
    )
    velocity_residuals = tuple(
        load_velocity - motor_velocity
        for load_velocity, motor_velocity in zip(load_velocities, motor_output_velocities)
    )
    if not all(math.isfinite(value) for value in velocity_residuals):
        return _invalid("velocity_residual_arithmetic_overflow")

    midpoint_dt_seconds = tuple(
        (dt_seconds[index] + dt_seconds[index + 1]) / 2.0
        for index in range(len(dt_seconds) - 1)
    )
    acceleration_residuals = tuple(
        (velocity_residuals[index + 1] - velocity_residuals[index]) / midpoint_dt
        for index, midpoint_dt in enumerate(midpoint_dt_seconds)
    )
    if not all(math.isfinite(value) for value in acceleration_residuals):
        return _invalid("acceleration_residual_arithmetic_overflow")

    reversal_indices = []
    previous_direction = 0
    for interval_index, velocity in enumerate(motor_output_velocities):
        current_direction = (
            1 if velocity > velocity_direction_deadband
            else -1 if velocity < -velocity_direction_deadband
            else 0
        )
        if current_direction == 0:
            continue
        if previous_direction != 0 and current_direction != previous_direction:
            reversal_indices.append(interval_index + 1)
        previous_direction = current_direction
    reversal_residual_peak = max(
        (abs(position_residuals[index]) for index in reversal_indices),
        default=0.0,
    )

    position_limit = float(position_residual_limit)
    velocity_limit = float(velocity_residual_limit)
    acceleration_limit = float(acceleration_residual_limit)
    position_violations = tuple(
        index for index, value in enumerate(position_residuals)
        if abs(value) > position_limit
    )
    velocity_violations = tuple(
        index for index, value in enumerate(velocity_residuals)
        if abs(value) > velocity_limit
    )
    acceleration_violations = tuple(
        index + 1 for index, value in enumerate(acceleration_residuals)
        if abs(value) > acceleration_limit
    )
    violations = []
    if position_violations:
        violations.append("position_residual_budget_exceeded")
    if velocity_violations:
        violations.append("velocity_residual_budget_exceeded")
    if acceleration_violations:
        violations.append("acceleration_residual_budget_exceeded")

    accepted = not violations
    status = (
        "WITHIN_DECLARED_DYNAMIC_CONSISTENCY_BOUNDS"
        if accepted else "DYNAMIC_ENCODER_DISAGREEMENT"
    )
    reason = (
        "all_position_velocity_acceleration_residuals_within_limits"
        if accepted else ";".join(violations)
    )
    return DualEncoderDynamicAssessment(
        accepted=accepted,
        status=status,
        reason=reason,
        reference_clock_id=reference_clock_id,
        alignment_id=alignment_id,
        angle_unit=angle_unit,
        coordinate_frame_id=coordinate_frame_id,
        direction_sign=sign,
        gear_ratio_motor_per_load=ratio,
        sample_count=len(samples),
        position_residuals=position_residuals,
        velocity_residuals=velocity_residuals,
        acceleration_residuals=acceleration_residuals,
        position_residual_rms=_rms(position_residuals),
        velocity_residual_rms=_rms(velocity_residuals),
        acceleration_residual_rms=_rms(acceleration_residuals),
        max_abs_position_residual=max(abs(v) for v in position_residuals),
        max_abs_velocity_residual=max((abs(v) for v in velocity_residuals), default=0.0),
        max_abs_acceleration_residual=max((abs(v) for v in acceleration_residuals), default=0.0),
        position_violation_indices=position_violations,
        velocity_violation_interval_indices=velocity_violations,
        acceleration_violation_midpoint_indices=acceleration_violations,
        reversal_sample_indices=tuple(reversal_indices),
        reversal_position_residual_abs_max=reversal_residual_peak,
        position_residual_limit=position_limit,
        velocity_residual_limit=velocity_limit,
        acceleration_residual_limit=acceleration_limit,
        velocity_direction_deadband=float(velocity_direction_deadband),
        violations=tuple(violations),
        fault_cause_identified=False,
        feedback_switch_recommended=False,
    )

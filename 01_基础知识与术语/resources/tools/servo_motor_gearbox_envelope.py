#!/usr/bin/env python3
"""Isolated motor/gearbox torque-speed envelope checker; no hardware I/O."""
from __future__ import annotations

from dataclasses import dataclass
import math

POWER_FLOWS = {"MOTOR_TO_LOAD", "LOAD_TO_MOTOR"}
PEAK_CLASSES = {"CONTINUOUS", "REPEATED_PEAK", "MOMENTARY_PEAK"}
AVERAGE_TORQUE_METRICS = {"TIME_WEIGHTED_ABSOLUTE", "RMS_EQUIVALENT"}

@dataclass(frozen=True)
class MotorTorquePoint:
    speed_rpm: float
    continuous_torque_nm: float
    intermittent_torque_nm: float

@dataclass(frozen=True)
class MotorEnvelope:
    motor_id: str
    model_revision: str
    torque_speed_points: tuple[MotorTorquePoint, ...]
    max_intermittent_time_per_cycle_s: float | None

@dataclass(frozen=True)
class GearboxEnvelope:
    gearbox_id: str
    model_revision: str
    ratio: float
    efficiency_motor_to_load: float
    efficiency_load_to_motor: float
    max_input_speed_rpm: float
    max_average_input_speed_rpm: float
    rated_output_torque_nm: float
    average_output_torque_limit_nm: float
    repeated_peak_output_torque_nm: float
    momentary_peak_output_torque_nm: float
    average_torque_metric: str

@dataclass(frozen=True)
class AxisTorqueSegment:
    motor_id: str
    gearbox_id: str
    motor_revision: str
    gearbox_revision: str
    operation_epoch: str
    sample_window_id: str
    sequence: int
    duration_s: float
    motor_speed_rpm: float
    motor_torque_nm: float
    power_flow: str
    peak_class: str

@dataclass(frozen=True)
class SegmentAssessment:
    sequence: int
    motor_continuous_limit_nm: float
    motor_intermittent_limit_nm: float
    motor_zone: str
    gearbox_output_torque_nm: float
    gearbox_torque_limit_nm: float
    power_flow: str
    accepted: bool
    reason: str

@dataclass(frozen=True)
class TrajectoryAssessment:
    accepted: bool
    status: str
    reason: str
    motor_intermittent_time_s: float
    total_cycle_time_s: float
    average_motor_speed_rpm: float
    average_gearbox_output_torque_nm: float
    maximum_gearbox_output_torque_nm: float
    segment_assessments: tuple[SegmentAssessment, ...]

def _finite_nonnegative(name: str, value: float) -> tuple[bool, str]:
    if not math.isfinite(value):
        return False, f"non_finite_{name}"
    if value < 0:
        return False, f"negative_{name}"
    return True, f"{name}_valid"

def validate_motor_envelope(motor: MotorEnvelope) -> tuple[bool, str]:
    if not motor.motor_id or not motor.model_revision or not motor.torque_speed_points:
        return False, "missing_motor_envelope_identity_or_points"
    speeds = []
    for point in motor.torque_speed_points:
        values = (point.speed_rpm, point.continuous_torque_nm,
                  point.intermittent_torque_nm)
        if any(not math.isfinite(value) for value in values):
            return False, "non_finite_motor_torque_speed_point"
        if point.speed_rpm < 0 or point.continuous_torque_nm < 0 or point.intermittent_torque_nm < 0:
            return False, "negative_motor_torque_speed_point"
        if point.intermittent_torque_nm < point.continuous_torque_nm:
            return False, "intermittent_torque_below_continuous_torque"
        speeds.append(point.speed_rpm)
    if any(right <= left for left, right in zip(speeds, speeds[1:])):
        return False, "motor_speed_points_not_strictly_increasing"
    if (motor.max_intermittent_time_per_cycle_s is not None and
            (not math.isfinite(motor.max_intermittent_time_per_cycle_s) or
             motor.max_intermittent_time_per_cycle_s <= 0)):
        return False, "invalid_motor_intermittent_time_budget"
    return True, "motor_envelope_valid"

def validate_gearbox_envelope(gearbox: GearboxEnvelope) -> tuple[bool, str]:
    if not gearbox.gearbox_id or not gearbox.model_revision:
        return False, "missing_gearbox_identity"
    numeric = (
        gearbox.ratio, gearbox.efficiency_motor_to_load,
        gearbox.efficiency_load_to_motor, gearbox.max_input_speed_rpm,
        gearbox.max_average_input_speed_rpm, gearbox.rated_output_torque_nm,
        gearbox.average_output_torque_limit_nm,
        gearbox.repeated_peak_output_torque_nm,
        gearbox.momentary_peak_output_torque_nm,
    )
    if any(not math.isfinite(value) for value in numeric):
        return False, "non_finite_gearbox_rating"
    if (gearbox.ratio <= 0 or gearbox.max_input_speed_rpm <= 0 or
            gearbox.max_average_input_speed_rpm <= 0):
        return False, "invalid_gear_ratio_or_speed_limit"
    if not 0 < gearbox.efficiency_motor_to_load <= 1:
        return False, "invalid_motor_to_load_efficiency"
    if not 0 < gearbox.efficiency_load_to_motor <= 1:
        return False, "invalid_load_to_motor_efficiency"
    if any(value <= 0 for value in (
        gearbox.rated_output_torque_nm,
        gearbox.average_output_torque_limit_nm,
        gearbox.repeated_peak_output_torque_nm,
        gearbox.momentary_peak_output_torque_nm,
    )):
        return False, "invalid_gearbox_torque_rating"
    if gearbox.repeated_peak_output_torque_nm > gearbox.momentary_peak_output_torque_nm:
        return False, "repeated_peak_exceeds_momentary_peak"
    if gearbox.average_torque_metric not in AVERAGE_TORQUE_METRICS:
        return False, "unknown_average_torque_metric"
    return True, "gearbox_envelope_valid"

def _interpolate_motor_limits(
    motor: MotorEnvelope, speed_rpm: float
) -> tuple[bool, str, float | None, float | None]:
    points = motor.torque_speed_points
    if speed_rpm < points[0].speed_rpm or speed_rpm > points[-1].speed_rpm:
        return False, "motor_speed_outside_supplied_curve", None, None
    if speed_rpm == points[-1].speed_rpm:
        point = points[-1]
        return True, "motor_curve_point", point.continuous_torque_nm, point.intermittent_torque_nm
    for left, right in zip(points, points[1:]):
        if left.speed_rpm <= speed_rpm <= right.speed_rpm:
            fraction = ((speed_rpm - left.speed_rpm) /
                        (right.speed_rpm - left.speed_rpm))
            continuous = (
                left.continuous_torque_nm +
                fraction * (right.continuous_torque_nm - left.continuous_torque_nm)
            )
            intermittent = (
                left.intermittent_torque_nm +
                fraction * (right.intermittent_torque_nm - left.intermittent_torque_nm)
            )
            return True, "motor_curve_interpolated", continuous, intermittent
    return False, "motor_speed_outside_supplied_curve", None, None

def _gearbox_torque_limit(gearbox: GearboxEnvelope, peak_class: str) -> float:
    if peak_class == "CONTINUOUS":
        return gearbox.rated_output_torque_nm
    if peak_class == "REPEATED_PEAK":
        return gearbox.repeated_peak_output_torque_nm
    return gearbox.momentary_peak_output_torque_nm

def _average(values: list[tuple[float, float]], metric: str) -> float:
    total_time = sum(duration for _, duration in values)
    if metric == "RMS_EQUIVALENT":
        return math.sqrt(sum(value * value * duration for value, duration in values) / total_time)
    return sum(value * duration for value, duration in values) / total_time

def assess_motor_gearbox_trajectory(
    motor: MotorEnvelope,
    gearbox: GearboxEnvelope,
    segments: tuple[AxisTorqueSegment, ...],
) -> TrajectoryAssessment:
    motor_ok, motor_reason = validate_motor_envelope(motor)
    gearbox_ok, gearbox_reason = validate_gearbox_envelope(gearbox)
    if not motor_ok:
        return TrajectoryAssessment(False, "INDETERMINATE", motor_reason, 0, 0, 0, 0, 0, ())
    if not gearbox_ok:
        return TrajectoryAssessment(False, "INDETERMINATE", gearbox_reason, 0, 0, 0, 0, 0, ())
    if not segments:
        return TrajectoryAssessment(False, "INDETERMINATE", "missing_trajectory_segments", 0, 0, 0, 0, 0, ())

    total_time = 0.0
    intermittent_time = 0.0
    input_speed_time = 0.0
    output_torque_values: list[tuple[float, float]] = []
    assessments = []
    identity = None
    expected_sequence = None
    max_output_torque = 0.0

    for segment in segments:
        if identity is None:
            identity = (
                segment.motor_id, segment.gearbox_id, segment.motor_revision,
                segment.gearbox_revision, segment.operation_epoch,
                segment.sample_window_id,
            )
            expected_sequence = segment.sequence
        current_identity = (
            segment.motor_id, segment.gearbox_id, segment.motor_revision,
            segment.gearbox_revision, segment.operation_epoch,
            segment.sample_window_id,
        )
        if (not segment.operation_epoch or not segment.sample_window_id or
                isinstance(segment.sequence, bool) or
                not isinstance(segment.sequence, int) or segment.sequence < 0):
            return TrajectoryAssessment(False, "INDETERMINATE",
                "missing_trajectory_identity_or_invalid_sequence", intermittent_time,
                total_time, 0, 0, max_output_torque, tuple(assessments))
        if current_identity != identity:
            return TrajectoryAssessment(False, "INDETERMINATE",
                "mixed_asset_revision_epoch_or_sample_window", intermittent_time,
                total_time, 0, 0, max_output_torque, tuple(assessments))
        if segment.sequence != expected_sequence:
            return TrajectoryAssessment(False, "INDETERMINATE",
                "trajectory_sequence_gap_or_regression", intermittent_time,
                total_time, 0, 0, max_output_torque, tuple(assessments))
        expected_sequence += 1
        if segment.motor_id != motor.motor_id or segment.motor_revision != motor.model_revision:
            return TrajectoryAssessment(False, "INDETERMINATE",
                "motor_asset_or_revision_mismatch", intermittent_time,
                total_time, 0, 0, max_output_torque, tuple(assessments))
        if segment.gearbox_id != gearbox.gearbox_id or segment.gearbox_revision != gearbox.model_revision:
            return TrajectoryAssessment(False, "INDETERMINATE",
                "gearbox_asset_or_revision_mismatch", intermittent_time,
                total_time, 0, 0, max_output_torque, tuple(assessments))
        if segment.power_flow not in POWER_FLOWS:
            return TrajectoryAssessment(False, "INDETERMINATE",
                "unknown_power_flow_direction", intermittent_time,
                total_time, 0, 0, max_output_torque, tuple(assessments))
        if segment.peak_class not in PEAK_CLASSES:
            return TrajectoryAssessment(False, "INDETERMINATE",
                "unknown_peak_class", intermittent_time,
                total_time, 0, 0, max_output_torque, tuple(assessments))
        vals = (segment.duration_s, segment.motor_speed_rpm, segment.motor_torque_nm)
        if any(not math.isfinite(value) for value in vals):
            return TrajectoryAssessment(False, "INDETERMINATE",
                "non_finite_trajectory_value", intermittent_time,
                total_time, 0, 0, max_output_torque, tuple(assessments))
        if segment.duration_s <= 0 or segment.motor_speed_rpm < 0 or segment.motor_torque_nm < 0:
            return TrajectoryAssessment(False, "INDETERMINATE",
                "invalid_duration_speed_or_motor_torque", intermittent_time,
                total_time, 0, 0, max_output_torque, tuple(assessments))
        if segment.motor_speed_rpm > gearbox.max_input_speed_rpm:
            return TrajectoryAssessment(False, "OUTSIDE_GEARBOX_SPEED_LIMIT",
                "gearbox_max_input_speed_exceeded", intermittent_time,
                total_time + segment.duration_s, 0, 0, max_output_torque, tuple(assessments))

        ok, reason, cont_limit, intermittent_limit = _interpolate_motor_limits(
            motor, segment.motor_speed_rpm
        )
        if not ok:
            return TrajectoryAssessment(False, "OUTSIDE_MOTOR_CURVE",
                reason, intermittent_time, total_time + segment.duration_s,
                0, 0, max_output_torque, tuple(assessments))
        if segment.motor_torque_nm <= cont_limit:
            motor_zone = "CONTINUOUS_ZONE"
        elif segment.motor_torque_nm <= intermittent_limit:
            motor_zone = "INTERMITTENT_ZONE"
            intermittent_time += segment.duration_s
        else:
            motor_zone = "OUTSIDE_MOTOR_ENVELOPE"

        if segment.power_flow == "MOTOR_TO_LOAD":
            output_torque = (
                segment.motor_torque_nm * gearbox.ratio *
                gearbox.efficiency_motor_to_load
            )
        else:
            output_torque = (
                segment.motor_torque_nm * gearbox.ratio /
                gearbox.efficiency_load_to_motor
            )
        peak_limit = _gearbox_torque_limit(gearbox, segment.peak_class)
        segment_ok = True
        segment_reason = "within_motor_and_gearbox_segment_limits"
        if motor_zone == "OUTSIDE_MOTOR_ENVELOPE":
            segment_ok = False
            segment_reason = "motor_torque_exceeds_interpolated_intermittent_limit"
        elif motor_zone == "INTERMITTENT_ZONE" and segment.peak_class == "CONTINUOUS":
            segment_ok = False
            segment_reason = "intermittent_motor_torque_marked_as_continuous_duty"
        elif (motor_zone == "INTERMITTENT_ZONE" and
              motor.max_intermittent_time_per_cycle_s is None):
            segment_ok = False
            segment_reason = "motor_intermittent_time_budget_missing"
        elif output_torque > gearbox.momentary_peak_output_torque_nm:
            segment_ok = False
            segment_reason = "gearbox_momentary_peak_torque_exceeded"
        elif output_torque > peak_limit:
            segment_ok = False
            segment_reason = "gearbox_peak_class_torque_limit_exceeded"

        assessments.append(SegmentAssessment(
            sequence=segment.sequence,
            motor_continuous_limit_nm=cont_limit,
            motor_intermittent_limit_nm=intermittent_limit,
            motor_zone=motor_zone,
            gearbox_output_torque_nm=output_torque,
            gearbox_torque_limit_nm=peak_limit,
            power_flow=segment.power_flow,
            accepted=segment_ok,
            reason=segment_reason,
        ))
        if not segment_ok:
            return TrajectoryAssessment(
                False, "OUTSIDE_COMBINED_ENVELOPE", segment_reason,
                intermittent_time, total_time + segment.duration_s,
                0, 0, max(max_output_torque, output_torque),
                tuple(assessments),
            )
        total_time += segment.duration_s
        input_speed_time += segment.motor_speed_rpm * segment.duration_s
        output_torque_values.append((output_torque, segment.duration_s))
        max_output_torque = max(max_output_torque, output_torque)

    average_input_speed = input_speed_time / total_time
    average_output_torque = _average(
        output_torque_values, gearbox.average_torque_metric
    )
    if average_input_speed > gearbox.max_average_input_speed_rpm:
        return TrajectoryAssessment(
            False, "OUTSIDE_GEARBOX_SPEED_LIMIT",
            "gearbox_average_input_speed_exceeded",
            intermittent_time, total_time, average_input_speed,
            average_output_torque, max_output_torque, tuple(assessments),
        )
    if average_output_torque > gearbox.average_output_torque_limit_nm:
        return TrajectoryAssessment(
            False, "OUTSIDE_GEARBOX_AVERAGE_TORQUE_LIMIT",
            "gearbox_average_output_torque_exceeded",
            intermittent_time, total_time, average_input_speed,
            average_output_torque, max_output_torque, tuple(assessments),
        )
    if (motor.max_intermittent_time_per_cycle_s is not None and
            intermittent_time > motor.max_intermittent_time_per_cycle_s):
        return TrajectoryAssessment(
            False, "OUTSIDE_MOTOR_INTERMITTENT_BUDGET",
            "motor_intermittent_time_per_cycle_exceeded",
            intermittent_time, total_time, average_input_speed,
            average_output_torque, max_output_torque, tuple(assessments),
        )
    any_intermittent = intermittent_time > 0
    return TrajectoryAssessment(
        True, "INTERMITTENT_PROFILE_USED" if any_intermittent else "CONTINUOUS_ENVELOPE",
        "trajectory_within_supplied_motor_and_gearbox_profiles",
        intermittent_time, total_time, average_input_speed,
        average_output_torque, max_output_torque, tuple(assessments),
    )

def make_motor(**overrides) -> MotorEnvelope:
    values = dict(
        motor_id="motor-A", model_revision="motor-r1",
        torque_speed_points=(
            MotorTorquePoint(0.0, 10.0, 20.0),
            MotorTorquePoint(1000.0, 9.0, 18.0),
            MotorTorquePoint(2000.0, 6.0, 12.0),
            MotorTorquePoint(3000.0, 3.0, 6.0),
        ),
        max_intermittent_time_per_cycle_s=5.0,
    )
    values.update(overrides)
    return MotorEnvelope(**values)

def make_gearbox(**overrides) -> GearboxEnvelope:
    values = dict(
        gearbox_id="gearbox-A", model_revision="gearbox-r1",
        ratio=10.0, efficiency_motor_to_load=0.9,
        efficiency_load_to_motor=0.8,
        max_input_speed_rpm=3000.0, max_average_input_speed_rpm=2500.0,
        rated_output_torque_nm=70.0, average_output_torque_limit_nm=65.0,
        repeated_peak_output_torque_nm=120.0,
        momentary_peak_output_torque_nm=160.0,
        average_torque_metric="TIME_WEIGHTED_ABSOLUTE",
    )
    values.update(overrides)
    return GearboxEnvelope(**values)

def make_segment(**overrides) -> AxisTorqueSegment:
    values = dict(
        motor_id="motor-A", gearbox_id="gearbox-A",
        motor_revision="motor-r1", gearbox_revision="gearbox-r1",
        operation_epoch="epoch-1", sample_window_id="cycle-1",
        sequence=1, duration_s=2.0, motor_speed_rpm=1000.0,
        motor_torque_nm=5.0, power_flow="MOTOR_TO_LOAD",
        peak_class="CONTINUOUS",
    )
    values.update(overrides)
    return AxisTorqueSegment(**values)

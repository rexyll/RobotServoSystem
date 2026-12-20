"""Dual-encoder motor/load consistency assessment for one geared axis.

This offline model compares two unwrapped angular measurements already aligned
to the same reference timestamp. It uses interval arithmetic over declared
absolute uncertainty bounds. It does not select a trusted sensor, switch
feedback sources, compensate mechanics, or produce control commands.
"""
from dataclasses import dataclass
import math
from typing import Tuple


@dataclass(frozen=True)
class DualEncoderAssessment:
    accepted: bool
    status: str
    reason: str
    motor_encoder_id: str
    load_encoder_id: str
    reference_clock_id: str
    alignment_id: str
    measurement_timestamp_ns: int
    angle_unit: str
    coordinate_frame_id: str
    direction_sign: int
    gear_ratio_motor_per_load: float
    predicted_load_position_nominal: float
    predicted_load_position_min: float
    predicted_load_position_max: float
    measured_load_position: float
    measured_load_position_min: float
    measured_load_position_max: float
    residual_nominal: float
    residual_min: float
    residual_max: float
    residual_uncertainty_half_width: float
    mechanical_allowance: float
    distance_to_mechanical_band: float
    max_residual_uncertainty_bound: float
    source_selection_performed: bool
    feedback_switch_recommended: bool
    violations: Tuple[str, ...]


def _finite_real(value):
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


def _invalid(reason, **known):
    defaults = dict(
        accepted=False,
        status="INDETERMINATE",
        reason=reason,
        motor_encoder_id="",
        load_encoder_id="",
        reference_clock_id="",
        alignment_id="",
        measurement_timestamp_ns=0,
        angle_unit="",
        coordinate_frame_id="",
        direction_sign=1,
        gear_ratio_motor_per_load=0.0,
        predicted_load_position_nominal=0.0,
        predicted_load_position_min=0.0,
        predicted_load_position_max=0.0,
        measured_load_position=0.0,
        measured_load_position_min=0.0,
        measured_load_position_max=0.0,
        residual_nominal=0.0,
        residual_min=0.0,
        residual_max=0.0,
        residual_uncertainty_half_width=0.0,
        mechanical_allowance=0.0,
        distance_to_mechanical_band=0.0,
        max_residual_uncertainty_bound=0.0,
        source_selection_performed=False,
        feedback_switch_recommended=False,
        violations=(reason,),
    )
    defaults.update(known)
    return DualEncoderAssessment(**defaults)


def assess_dual_encoder_consistency(
    motor_encoder_id,
    load_encoder_id,
    reference_clock_id,
    motor_alignment_id,
    load_alignment_id,
    motor_timestamp_ns,
    load_timestamp_ns,
    expected_aligned_timestamp_ns,
    motor_angle_unit,
    load_angle_unit,
    coordinate_frame_id,
    motor_position,
    load_position,
    gear_ratio_motor_per_load,
    direction_sign,
    zero_offset,
    motor_position_error_bound,
    load_position_error_bound,
    gear_ratio_error_bound,
    zero_offset_error_bound,
    mechanical_allowance,
    max_residual_uncertainty_bound,
):
    """Compare motor-derived and load encoder positions using exact intervals.

    Convention:
      predicted_load = direction_sign * motor_position / gear_ratio + zero_offset
      residual = load_position - predicted_load

    The gear ratio means motor-side revolutions per load-side revolution; it
    must be positive. direction_sign must be exactly +1 or -1. Angles and all
    angle-valued bounds/offsets use the same declared angle unit. Coordinates
    are already represented in the declared output-axis frame; no unit or
    coordinate transformation is inferred by this function.

    Uncertainty intervals:
      motor in [m-u_m, m+u_m]
      ratio in [N-u_N, N+u_N], with N-u_N strictly positive
      offset in [o-u_o, o+u_o]
      load in [l-u_l, l+u_l]

    The predicted motor-derived load interval is evaluated at all motor/ratio
    endpoint combinations and both offset endpoints. The residual interval is:
      [load_min - predicted_load_max,
       load_max - predicted_load_min]

    No RSS or statistical-independence assumption is used. A residual interval
    is mechanically compatible when it intersects the declared symmetric
    mechanical allowance band. A separate uncertainty-width budget prevents an
    excessively broad interval from appearing consistent by default.
    """
    labels = (
        (motor_encoder_id, "invalid_motor_encoder_id"),
        (load_encoder_id, "invalid_load_encoder_id"),
        (reference_clock_id, "invalid_reference_clock_id"),
        (motor_alignment_id, "invalid_motor_alignment_id"),
        (load_alignment_id, "invalid_load_alignment_id"),
        (motor_angle_unit, "invalid_motor_angle_unit"),
        (load_angle_unit, "invalid_load_angle_unit"),
        (coordinate_frame_id, "invalid_coordinate_frame_id"),
    )
    for value, reason in labels:
        if not _valid_label(value):
            return _invalid(reason)
    if motor_encoder_id == load_encoder_id:
        return _invalid("encoder_ids_must_be_distinct")
    if motor_alignment_id != load_alignment_id:
        return _invalid("alignment_id_mismatch")
    if motor_angle_unit != load_angle_unit:
        return _invalid("angle_unit_mismatch")

    for value, reason in (
        (motor_timestamp_ns, "invalid_motor_timestamp"),
        (load_timestamp_ns, "invalid_load_timestamp"),
        (expected_aligned_timestamp_ns, "invalid_expected_aligned_timestamp"),
    ):
        if not _nonnegative_int(value):
            return _invalid(reason)
    if motor_timestamp_ns != load_timestamp_ns:
        return _invalid("encoder_timestamps_not_equal")
    if motor_timestamp_ns != expected_aligned_timestamp_ns:
        return _invalid("encoder_timestamp_not_at_expected_alignment")

    if not _finite_real(direction_sign) or direction_sign not in (-1, 1):
        return _invalid("invalid_direction_sign")
    if not _finite_real(gear_ratio_motor_per_load) or gear_ratio_motor_per_load <= 0:
        return _invalid("invalid_gear_ratio")
    if not _finite_real(gear_ratio_error_bound) or gear_ratio_error_bound < 0:
        return _invalid("invalid_gear_ratio_error_bound")
    if gear_ratio_error_bound >= gear_ratio_motor_per_load:
        return _invalid("gear_ratio_interval_includes_zero")

    for value, reason in (
        (motor_position, "invalid_motor_position"),
        (load_position, "invalid_load_position"),
        (zero_offset, "invalid_zero_offset"),
    ):
        if not _finite_real(value):
            return _invalid(reason)
    for value, reason in (
        (motor_position_error_bound, "invalid_motor_position_error_bound"),
        (load_position_error_bound, "invalid_load_position_error_bound"),
        (zero_offset_error_bound, "invalid_zero_offset_error_bound"),
        (mechanical_allowance, "invalid_mechanical_allowance"),
        (max_residual_uncertainty_bound, "invalid_max_residual_uncertainty_bound"),
    ):
        if not _finite_real(value) or value < 0:
            return _invalid(reason)

    m = float(motor_position)
    l = float(load_position)
    n = float(gear_ratio_motor_per_load)
    s = int(direction_sign)
    offset = float(zero_offset)
    um = float(motor_position_error_bound)
    ul = float(load_position_error_bound)
    un = float(gear_ratio_error_bound)
    uo = float(zero_offset_error_bound)
    mechanical = float(mechanical_allowance)
    max_uncertainty = float(max_residual_uncertainty_bound)

    motor_min, motor_max = m - um, m + um
    ratio_min, ratio_max = n - un, n + un
    offset_min, offset_max = offset - uo, offset + uo
    load_min, load_max = l - ul, l + ul

    predicted_nominal = s * m / n + offset
    predicted_candidates = (
        s * motor_min / ratio_min + offset_min,
        s * motor_min / ratio_max + offset_min,
        s * motor_max / ratio_min + offset_min,
        s * motor_max / ratio_max + offset_min,
        s * motor_min / ratio_min + offset_max,
        s * motor_min / ratio_max + offset_max,
        s * motor_max / ratio_min + offset_max,
        s * motor_max / ratio_max + offset_max,
    )
    if not all(math.isfinite(value) for value in predicted_candidates):
        return _invalid("interval_arithmetic_overflow")

    predicted_min = min(predicted_candidates)
    predicted_max = max(predicted_candidates)
    residual = l - predicted_nominal
    residual_min = load_min - predicted_max
    residual_max = load_max - predicted_min
    if not all(math.isfinite(value) for value in (
        predicted_nominal, predicted_min, predicted_max, residual,
        residual_min, residual_max,
    )):
        return _invalid("residual_interval_overflow")

    uncertainty_half_width = max(
        abs(residual - residual_min),
        abs(residual_max - residual),
    )
    if residual_min > mechanical:
        distance = residual_min - mechanical
    elif residual_max < -mechanical:
        distance = -mechanical - residual_max
    else:
        distance = 0.0

    common = dict(
        motor_encoder_id=motor_encoder_id,
        load_encoder_id=load_encoder_id,
        reference_clock_id=reference_clock_id,
        alignment_id=motor_alignment_id,
        measurement_timestamp_ns=motor_timestamp_ns,
        angle_unit=motor_angle_unit,
        coordinate_frame_id=coordinate_frame_id,
        direction_sign=s,
        gear_ratio_motor_per_load=n,
        predicted_load_position_nominal=predicted_nominal,
        predicted_load_position_min=predicted_min,
        predicted_load_position_max=predicted_max,
        measured_load_position=l,
        measured_load_position_min=load_min,
        measured_load_position_max=load_max,
        residual_nominal=residual,
        residual_min=residual_min,
        residual_max=residual_max,
        residual_uncertainty_half_width=uncertainty_half_width,
        mechanical_allowance=mechanical,
        distance_to_mechanical_band=distance,
        max_residual_uncertainty_bound=max_uncertainty,
        source_selection_performed=False,
        feedback_switch_recommended=False,
    )

    if uncertainty_half_width > max_uncertainty:
        return _invalid("residual_uncertainty_budget_exceeded", **common)
    if distance > 0.0:
        return DualEncoderAssessment(
            False,
            "DUAL_ENCODER_DISAGREEMENT",
            "residual_interval_outside_declared_mechanical_band",
            violations=("residual_interval_outside_declared_mechanical_band",),
            **common,
        )
    return DualEncoderAssessment(
        True,
        "WITHIN_DECLARED_CONSISTENCY_BAND",
        "residual_interval_intersects_declared_mechanical_band",
        violations=(),
        **common,
    )

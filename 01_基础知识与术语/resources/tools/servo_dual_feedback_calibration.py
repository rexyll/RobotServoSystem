#!/usr/bin/env python3
"""Isolated motor/load dual-feedback coordinate consistency checks."""
from __future__ import annotations
from dataclasses import dataclass, replace
import math

QUALITIES = {"VALID", "STALE", "FAULT", "UNKNOWN"}

def real_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)

@dataclass(frozen=True)
class DualFeedbackCalibration:
    axis_id: str
    motor_encoder_id: str
    load_encoder_id: str
    calibration_revision: str
    motor_counts_per_revolution: float
    load_counts_per_unit: float
    axis_units_per_motor_revolution: float
    motor_direction: int = 1
    load_direction: int = 1
    motor_zero_count: float = 0.0
    load_zero_count: float = 0.0
    position_tolerance_units: float = 0.02
    delta_tolerance_units: float = 0.02
    max_timestamp_skew_ns: int = 100_000

@dataclass(frozen=True)
class DualFeedbackState:
    axis_id: str
    motor_encoder_id: str
    load_encoder_id: str
    calibration_revision: str
    operation_epoch: str
    last_sample_window_id: str
    last_sequence: int
    previous_motor_count: int | None
    previous_load_count: int | None

@dataclass(frozen=True)
class DualFeedbackSample:
    axis_id: str
    motor_encoder_id: str
    load_encoder_id: str
    calibration_revision: str
    operation_epoch: str
    sample_window_id: str
    sequence: int
    motor_count: int
    load_count: int
    motor_timestamp_ns: int
    load_timestamp_ns: int
    motor_clock_domain: str
    load_clock_domain: str
    motor_clock_epoch: str
    load_clock_epoch: str
    motor_quality: str = "VALID"
    load_quality: str = "VALID"

@dataclass(frozen=True)
class DualFeedbackAssessment:
    accepted: bool
    status: str
    reason: str
    motor_position_units: float | None
    load_position_units: float | None
    position_error_units: float | None
    motor_delta_units: float | None
    load_delta_units: float | None
    delta_error_units: float | None
    next_state: DualFeedbackState | None

def validate_calibration(config: DualFeedbackCalibration) -> tuple[bool, str]:
    ids = (config.axis_id, config.motor_encoder_id,
           config.load_encoder_id, config.calibration_revision)
    if any(not isinstance(v, str) or not v for v in ids):
        return False, "missing_axis_encoder_or_calibration_identity"
    numbers = (config.motor_counts_per_revolution, config.load_counts_per_unit,
               config.axis_units_per_motor_revolution, config.motor_zero_count,
               config.load_zero_count, config.position_tolerance_units,
               config.delta_tolerance_units)
    if any(not real_number(v) or not math.isfinite(v) for v in numbers):
        return False, "non_finite_dual_feedback_calibration"
    if min(config.motor_counts_per_revolution, config.load_counts_per_unit,
           config.axis_units_per_motor_revolution) <= 0:
        return False, "non_positive_encoder_scale"
    for sign in (config.motor_direction, config.load_direction):
        if isinstance(sign, bool) or not isinstance(sign, int) or sign not in (-1, 1):
            return False, "invalid_feedback_direction_sign"
    if config.position_tolerance_units <= 0 or config.delta_tolerance_units <= 0:
        return False, "invalid_feedback_tolerance"
    if (isinstance(config.max_timestamp_skew_ns, bool) or
            not isinstance(config.max_timestamp_skew_ns, int) or
            config.max_timestamp_skew_ns < 0):
        return False, "invalid_max_timestamp_skew"
    return True, "dual_feedback_calibration_valid"

def calibrate_reference_offsets(config: DualFeedbackCalibration, *,
                                motor_count: int, load_count: int,
                                reference_position_units: float
                                ) -> tuple[bool, str, DualFeedbackCalibration | None]:
    """Derive offsets at a user-confirmed common mechanical datum; no hardware writes."""
    valid, reason = validate_calibration(config)
    if not valid:
        return False, reason, None
    if (isinstance(motor_count, bool) or not isinstance(motor_count, int) or
            isinstance(load_count, bool) or not isinstance(load_count, int)):
        return False, "invalid_reference_encoder_count", None
    if (not real_number(reference_position_units) or
            not math.isfinite(reference_position_units)):
        return False, "invalid_reference_axis_position", None
    motor_counts_per_unit = (config.motor_counts_per_revolution /
                             config.axis_units_per_motor_revolution)
    motor_zero = motor_count - (
        reference_position_units * motor_counts_per_unit / config.motor_direction)
    load_zero = load_count - (
        reference_position_units * config.load_counts_per_unit / config.load_direction)
    return True, "reference_offsets_calculated_not_written_to_hardware", replace(
        config, motor_zero_count=motor_zero, load_zero_count=load_zero)

def initialize_dual_feedback_state(
    config: DualFeedbackCalibration, *, operation_epoch: str,
    last_sample_window_id: str, last_sequence: int = 0,
    previous_motor_count: int | None = None,
    previous_load_count: int | None = None,
) -> tuple[bool, str, DualFeedbackState | None]:
    valid, reason = validate_calibration(config)
    if not valid:
        return False, reason, None
    if not operation_epoch or not last_sample_window_id:
        return False, "missing_dual_feedback_state_identity", None
    if isinstance(last_sequence, bool) or not isinstance(last_sequence, int) or last_sequence < 0:
        return False, "invalid_dual_feedback_sequence", None
    if (previous_motor_count is None) != (previous_load_count is None):
        return False, "incomplete_previous_feedback_pair", None
    for count in (previous_motor_count, previous_load_count):
        if count is not None and (isinstance(count, bool) or not isinstance(count, int)):
            return False, "invalid_previous_feedback_count", None
    return True, "dual_feedback_state_initialized", DualFeedbackState(
        config.axis_id, config.motor_encoder_id, config.load_encoder_id,
        config.calibration_revision, operation_epoch, last_sample_window_id,
        last_sequence, previous_motor_count, previous_load_count)

def invalid(reason: str) -> DualFeedbackAssessment:
    return DualFeedbackAssessment(False, "INDETERMINATE", reason,
                                  None, None, None, None, None, None, None)

def motor_position(config: DualFeedbackCalibration, count: int) -> float:
    return ((count - config.motor_zero_count) /
            config.motor_counts_per_revolution *
            config.axis_units_per_motor_revolution * config.motor_direction)

def load_position(config: DualFeedbackCalibration, count: int) -> float:
    return ((count - config.load_zero_count) /
            config.load_counts_per_unit * config.load_direction)

def assess_dual_feedback(config: DualFeedbackCalibration,
                         state: DualFeedbackState,
                         sample: DualFeedbackSample) -> DualFeedbackAssessment:
    valid, reason = validate_calibration(config)
    if not valid:
        return invalid(reason)
    expected = (config.axis_id, config.motor_encoder_id,
                config.load_encoder_id, config.calibration_revision)
    state_ids = (state.axis_id, state.motor_encoder_id,
                 state.load_encoder_id, state.calibration_revision)
    sample_ids = (sample.axis_id, sample.motor_encoder_id,
                  sample.load_encoder_id, sample.calibration_revision)
    if state_ids != expected:
        return invalid("dual_feedback_state_calibration_identity_mismatch")
    if sample_ids != expected:
        return invalid("dual_feedback_sample_identity_mismatch")
    if sample.operation_epoch != state.operation_epoch:
        return invalid("operation_epoch_mismatch")
    if not sample.sample_window_id or sample.sample_window_id == state.last_sample_window_id:
        return invalid("missing_or_duplicate_sample_window")
    if (isinstance(sample.sequence, bool) or
            not isinstance(sample.sequence, int) or
            sample.sequence != state.last_sequence + 1):
        return invalid("dual_feedback_sequence_gap_or_regression")
    if not isinstance(sample.motor_quality, str) or sample.motor_quality not in QUALITIES:
        return invalid("unknown_motor_feedback_quality")
    if not isinstance(sample.load_quality, str) or sample.load_quality not in QUALITIES:
        return invalid("unknown_load_feedback_quality")
    if sample.motor_quality != "VALID":
        return invalid("motor_feedback_" + sample.motor_quality.lower())
    if sample.load_quality != "VALID":
        return invalid("load_feedback_" + sample.load_quality.lower())
    for stamp in (sample.motor_timestamp_ns, sample.load_timestamp_ns):
        if isinstance(stamp, bool) or not isinstance(stamp, int) or stamp < 0:
            return invalid("invalid_feedback_timestamp")
    clock_fields = (sample.motor_clock_domain, sample.load_clock_domain,
                    sample.motor_clock_epoch, sample.load_clock_epoch)
    if any(not isinstance(v, str) or not v for v in clock_fields):
        return invalid("missing_feedback_clock_identity")
    if sample.motor_clock_domain != sample.load_clock_domain:
        return invalid("feedback_clock_domain_mismatch")
    if sample.motor_clock_epoch != sample.load_clock_epoch:
        return invalid("feedback_clock_epoch_mismatch")
    if abs(sample.motor_timestamp_ns - sample.load_timestamp_ns) > config.max_timestamp_skew_ns:
        return invalid("feedback_timestamp_skew_exceeded")
    for count in (sample.motor_count, sample.load_count):
        if isinstance(count, bool) or not isinstance(count, int):
            return invalid("invalid_feedback_position_count")

    mp = motor_position(config, sample.motor_count)
    lp = load_position(config, sample.load_count)
    pos_error = mp - lp
    if not all(math.isfinite(v) for v in (mp, lp, pos_error)):
        return invalid("non_finite_normalized_feedback_position")
    next_state = DualFeedbackState(
        state.axis_id, state.motor_encoder_id, state.load_encoder_id,
        state.calibration_revision, state.operation_epoch,
        sample.sample_window_id, sample.sequence,
        sample.motor_count, sample.load_count)
    if state.previous_motor_count is None:
        return DualFeedbackAssessment(True, "BASELINE_ONLY",
            "first_valid_paired_feedback_sample", mp, lp, pos_error,
            None, None, None, next_state)

    md = mp - motor_position(config, state.previous_motor_count)
    ld = lp - load_position(config, state.previous_load_count)
    delta_error = md - ld
    if not all(math.isfinite(v) for v in (md, ld, delta_error)):
        return invalid("non_finite_feedback_delta")
    if (md * ld < 0 and abs(md) > config.delta_tolerance_units and
            abs(ld) > config.delta_tolerance_units):
        status, result_reason = "DIRECTION_MISMATCH", "normalized_feedback_directions_disagree"
    elif abs(delta_error) > config.delta_tolerance_units:
        status, result_reason = ("SCALE_OR_MECHANICAL_DELTA_MISMATCH",
                                 "feedback_increment_disagreement_not_cause_diagnosis")
    elif abs(pos_error) > config.position_tolerance_units:
        status, result_reason = ("POSITION_OFFSET_MISMATCH",
                                 "absolute_coordinate_residual_with_matching_increments")
    else:
        status, result_reason = ("POSITION_COORDINATES_MATCH",
                                 "normalized_position_and_increment_within_declared_tolerances")
    return DualFeedbackAssessment(True, status, result_reason, mp, lp,
                                  pos_error, md, ld, delta_error, next_state)

def make_calibration(**overrides) -> DualFeedbackCalibration:
    values = dict(axis_id="axis-A", motor_encoder_id="motor-encoder-A",
        load_encoder_id="load-encoder-A", calibration_revision="cal-r1",
        motor_counts_per_revolution=10_000.0, load_counts_per_unit=1_000.0,
        axis_units_per_motor_revolution=10.0, motor_direction=1, load_direction=1,
        motor_zero_count=0.0, load_zero_count=0.0,
        position_tolerance_units=0.02, delta_tolerance_units=0.02,
        max_timestamp_skew_ns=100_000)
    values.update(overrides)
    return DualFeedbackCalibration(**values)

def make_state(config: DualFeedbackCalibration, **overrides) -> DualFeedbackState:
    values = dict(operation_epoch="epoch-1", last_sample_window_id="window-10",
        last_sequence=10, previous_motor_count=10_000, previous_load_count=10_000)
    values.update(overrides)
    ok, reason, state = initialize_dual_feedback_state(config, **values)
    if not ok:
        raise ValueError(reason)
    return state

def make_sample(**overrides) -> DualFeedbackSample:
    values = dict(axis_id="axis-A", motor_encoder_id="motor-encoder-A",
        load_encoder_id="load-encoder-A", calibration_revision="cal-r1",
        operation_epoch="epoch-1", sample_window_id="window-11", sequence=11,
        motor_count=20_000, load_count=20_000, motor_timestamp_ns=1_000_000,
        load_timestamp_ns=1_000_500, motor_clock_domain="CLOCK_MONOTONIC",
        load_clock_domain="CLOCK_MONOTONIC", motor_clock_epoch="clock-epoch-1",
        load_clock_epoch="clock-epoch-1", motor_quality="VALID", load_quality="VALID")
    values.update(overrides)
    return DualFeedbackSample(**values)

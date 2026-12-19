#!/usr/bin/env python3
"""Isolated Abbe/cosine geometry model for one linear servo axis.

Coordinate convention: nominal travel is +X; pitch is a right-handed rotation
about +Y with a signed Z lever arm; yaw is a right-handed rotation about +Z
with a signed Y lever arm. Pitch and yaw contributions are evaluated as
separate planar terms and superposed. This is not a general 3-D rigid-body
rotation solver and does not include finite-angle cross-axis coupling.
All inputs are synthetic geometry metadata; this module never commands motion.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class AxisGeometryConfig:
    geometry_id: str
    calibration_revision: str
    pitch_abbe_offset_mm: float
    yaw_abbe_offset_mm: float
    encoder_alignment_angle_rad: float = 0.0
    max_position_error_budget_mm: float | None = None


@dataclass(frozen=True)
class AxisGeometryState:
    geometry_id: str
    calibration_revision: str
    operation_epoch: str
    last_sample_window_id: str
    last_sequence: int


@dataclass(frozen=True)
class AxisGeometrySample:
    geometry_id: str
    calibration_revision: str
    operation_epoch: str
    sample_window_id: str
    sequence: int
    nominal_axis_travel_mm: float
    pitch_start_rad: float
    pitch_end_rad: float
    yaw_start_rad: float
    yaw_end_rad: float


@dataclass(frozen=True)
class AxisGeometryAssessment:
    accepted: bool
    status: str
    reason: str
    cosine_reading_error_mm: float | None
    pitch_abbe_error_mm: float | None
    yaw_abbe_error_mm: float | None
    total_abbe_error_mm: float | None
    encoder_reported_travel_mm: float | None
    working_point_travel_mm: float | None
    encoder_minus_working_point_error_mm: float | None
    conservative_error_bound_mm: float | None
    next_state: AxisGeometryState | None


def _is_finite_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def validate_geometry_config(config: AxisGeometryConfig) -> tuple[bool, str]:
    if (not isinstance(config.geometry_id, str) or not config.geometry_id or
            not isinstance(config.calibration_revision, str) or
            not config.calibration_revision):
        return False, "missing_axis_geometry_identity"
    numbers = (
        config.pitch_abbe_offset_mm,
        config.yaw_abbe_offset_mm,
        config.encoder_alignment_angle_rad,
    )
    if any(not _is_finite_number(value) for value in numbers):
        return False, "non_finite_axis_geometry_parameter"
    if abs(config.encoder_alignment_angle_rad) >= math.pi / 2.0:
        return False, "encoder_alignment_angle_outside_projection_domain"
    if config.max_position_error_budget_mm is not None:
        if (not _is_finite_number(config.max_position_error_budget_mm) or
                config.max_position_error_budget_mm < 0):
            return False, "invalid_position_error_budget"
    return True, "axis_geometry_config_valid"


def initialize_axis_geometry_state(
    config: AxisGeometryConfig,
    *,
    operation_epoch: str,
    last_sample_window_id: str,
    last_sequence: int = 0,
) -> tuple[bool, str, AxisGeometryState | None]:
    valid, reason = validate_geometry_config(config)
    if not valid:
        return False, reason, None
    if (not isinstance(operation_epoch, str) or not operation_epoch or
            not isinstance(last_sample_window_id, str) or not last_sample_window_id):
        return False, "missing_axis_geometry_state_identity", None
    if (isinstance(last_sequence, bool) or
            not isinstance(last_sequence, int) or last_sequence < 0):
        return False, "invalid_axis_geometry_sequence", None
    return True, "axis_geometry_state_initialized", AxisGeometryState(
        config.geometry_id,
        config.calibration_revision,
        operation_epoch,
        last_sample_window_id,
        last_sequence,
    )


def _invalid(reason: str) -> AxisGeometryAssessment:
    return AxisGeometryAssessment(
        False, "INDETERMINATE", reason,
        None, None, None, None, None, None, None, None, None,
    )


def assess_axis_geometry(
    config: AxisGeometryConfig,
    state: AxisGeometryState,
    sample: AxisGeometrySample,
) -> AxisGeometryAssessment:
    valid, reason = validate_geometry_config(config)
    if not valid:
        return _invalid(reason)
    if (not isinstance(state.operation_epoch, str) or not state.operation_epoch or
            not isinstance(state.last_sample_window_id, str) or
            not state.last_sample_window_id or
            isinstance(state.last_sequence, bool) or
            not isinstance(state.last_sequence, int) or state.last_sequence < 0):
        return _invalid("invalid_axis_geometry_state_continuity_metadata")
    expected_identity = (config.geometry_id, config.calibration_revision)
    if (state.geometry_id, state.calibration_revision) != expected_identity:
        return _invalid("axis_geometry_state_identity_mismatch")
    if (sample.geometry_id, sample.calibration_revision) != expected_identity:
        return _invalid("axis_geometry_sample_identity_mismatch")
    if not isinstance(sample.operation_epoch, str) or not sample.operation_epoch:
        return _invalid("missing_sample_operation_epoch")
    if sample.operation_epoch != state.operation_epoch:
        return _invalid("operation_epoch_mismatch")
    if (not isinstance(sample.sample_window_id, str) or
            not sample.sample_window_id or
            sample.sample_window_id == state.last_sample_window_id):
        return _invalid("missing_or_duplicate_sample_window")
    if (isinstance(sample.sequence, bool) or
            not isinstance(sample.sequence, int) or
            sample.sequence != state.last_sequence + 1):
        return _invalid("axis_geometry_sequence_gap_or_regression")

    angles = (
        sample.pitch_start_rad, sample.pitch_end_rad,
        sample.yaw_start_rad, sample.yaw_end_rad,
        sample.nominal_axis_travel_mm,
    )
    if any(not _is_finite_number(value) for value in angles):
        return _invalid("non_finite_axis_geometry_sample")
    if any(abs(value) >= math.pi / 2.0 for value in angles[:4]):
        return _invalid("stage_angular_orientation_outside_model_domain")

    # Incremental X displacement caused by the signed vertical/lateral
    # lever arms and the change in stage orientation over this sample window.
    pitch_error = config.pitch_abbe_offset_mm * (
        math.sin(sample.pitch_end_rad) - math.sin(sample.pitch_start_rad)
    )
    yaw_error = -config.yaw_abbe_offset_mm * (
        math.sin(sample.yaw_end_rad) - math.sin(sample.yaw_start_rad)
    )
    total_abbe = pitch_error + yaw_error

    # A separate projection term: encoder and motion axes are misaligned
    # by alpha, so the encoder reports signed travel multiplied by cos(alpha).
    cosine_error = sample.nominal_axis_travel_mm * (
        math.cos(config.encoder_alignment_angle_rad) - 1.0
    )
    encoder_travel = sample.nominal_axis_travel_mm + cosine_error
    working_point_travel = sample.nominal_axis_travel_mm + total_abbe
    encoder_minus_workpoint = encoder_travel - working_point_travel
    conservative_bound = (
        abs(cosine_error) + abs(pitch_error) + abs(yaw_error)
    )
    values = (
        pitch_error, yaw_error, total_abbe, cosine_error, encoder_travel,
        working_point_travel, encoder_minus_workpoint, conservative_bound,
    )
    if any(not math.isfinite(value) for value in values):
        return _invalid("non_finite_axis_geometry_result")

    next_state = AxisGeometryState(
        state.geometry_id,
        state.calibration_revision,
        state.operation_epoch,
        sample.sample_window_id,
        sample.sequence,
    )
    if config.max_position_error_budget_mm is None:
        status = "GEOMETRY_ERROR_BUDGET_NOT_CONFIGURED"
        result_reason = "geometry_terms_calculated_without_acceptance_budget"
    elif conservative_bound > config.max_position_error_budget_mm:
        status = "GEOMETRY_ERROR_BUDGET_EXCEEDED"
        result_reason = "conservative_sum_of_absolute_geometry_terms_exceeds_budget"
    else:
        status = "WITHIN_DECLARED_GEOMETRY_ERROR_BUDGET"
        result_reason = "conservative_sum_of_absolute_geometry_terms_within_budget"

    return AxisGeometryAssessment(
        True,
        status,
        result_reason,
        cosine_error,
        pitch_error,
        yaw_error,
        total_abbe,
        encoder_travel,
        working_point_travel,
        encoder_minus_workpoint,
        conservative_bound,
        next_state,
    )


def make_config(**overrides) -> AxisGeometryConfig:
    values = dict(
        geometry_id="axis-X-geometry",
        calibration_revision="geometry-r1",
        pitch_abbe_offset_mm=100.0,
        yaw_abbe_offset_mm=50.0,
        encoder_alignment_angle_rad=0.0,
        max_position_error_budget_mm=0.01,
    )
    values.update(overrides)
    return AxisGeometryConfig(**values)


def make_state(config: AxisGeometryConfig, **overrides) -> AxisGeometryState:
    values = dict(
        operation_epoch="epoch-1",
        last_sample_window_id="window-10",
        last_sequence=10,
    )
    values.update(overrides)
    ok, reason, state = initialize_axis_geometry_state(config, **values)
    if not ok:
        raise ValueError(reason)
    return state


def make_sample(**overrides) -> AxisGeometrySample:
    values = dict(
        geometry_id="axis-X-geometry",
        calibration_revision="geometry-r1",
        operation_epoch="epoch-1",
        sample_window_id="window-11",
        sequence=11,
        nominal_axis_travel_mm=100.0,
        pitch_start_rad=0.0,
        pitch_end_rad=0.0,
        yaw_start_rad=0.0,
        yaw_end_rad=0.0,
    )
    values.update(overrides)
    return AxisGeometrySample(**values)

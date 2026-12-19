#!/usr/bin/env python3
"""Per-motor/per-drive thermal evidence gate; inputs are already estimated/read values."""
from __future__ import annotations

from dataclasses import dataclass
import math

SENSOR_TYPES = {"NONE", "PTC_SWITCH", "KTY", "PT100", "PT1000"}
SENSOR_STATES = {"NOT_PRESENT", "NORMAL", "TRIPPED", "OPEN", "SHORT", "UNKNOWN"}
COOLING_STATES = {"NORMAL", "RESTRICTED", "UNKNOWN"}
INITIALIZATION_BASES = {
    "PERSISTED_MODEL_STATE",
    "SUPPORTED_TEMPERATURE_SENSOR",
    "CONSERVATIVE_AMBIENT_INITIALIZATION",
}

@dataclass(frozen=True)
class ThermalMonitorConfig:
    motor_id: str
    drive_id: str
    model_revision: str
    warning_limit_pct: float = 80.0
    trip_limit_pct: float = 100.0
    drive_warning_limit_pct: float = 80.0
    drive_trip_limit_pct: float = 100.0
    sensor_type: str = "NONE"
    sensor_coverage: str = "NONE"
    sensor_supported_by_drive: bool = False
    sensor_trip_temperature_c: float | None = None

@dataclass(frozen=True)
class ThermalMonitorState:
    motor_id: str
    drive_id: str
    model_revision: str
    operation_epoch: str
    last_sequence: int
    last_sample_window_id: str
    initialization_basis: str

@dataclass(frozen=True)
class ThermalSnapshot:
    motor_id: str
    drive_id: str
    model_revision: str
    operation_epoch: str
    sample_window_id: str
    sequence: int
    motor_model_utilization_pct: float
    drive_thermal_utilization_pct: float
    motor_sensor_state: str = "NOT_PRESENT"
    motor_sensor_temperature_c: float | None = None
    cooling_state: str = "NORMAL"
    ambient_temperature_c: float = 25.0

@dataclass(frozen=True)
class ThermalAssessment:
    accepted: bool
    overall_status: str
    motor_status: str
    drive_status: str
    reason: str
    sensor_coverage: str
    next_state: ThermalMonitorState | None

def _invalid(reason: str, coverage: str = "UNKNOWN") -> ThermalAssessment:
    return ThermalAssessment(False, "INDETERMINATE", "INDETERMINATE",
                             "INDETERMINATE", reason, coverage, None)

def validate_config(config: ThermalMonitorConfig) -> tuple[bool, str]:
    if not config.motor_id or not config.drive_id or not config.model_revision:
        return False, "missing_thermal_asset_identity"
    values = (config.warning_limit_pct, config.trip_limit_pct,
              config.drive_warning_limit_pct, config.drive_trip_limit_pct)
    if any(not math.isfinite(value) for value in values):
        return False, "non_finite_thermal_threshold"
    if (config.warning_limit_pct <= 0 or
            config.trip_limit_pct <= config.warning_limit_pct or
            config.drive_warning_limit_pct <= 0 or
            config.drive_trip_limit_pct <= config.drive_warning_limit_pct):
        return False, "invalid_thermal_warning_trip_thresholds"
    if config.sensor_type not in SENSOR_TYPES:
        return False, "unknown_motor_sensor_type"
    if config.sensor_type == "NONE":
        if config.sensor_supported_by_drive or config.sensor_trip_temperature_c is not None:
            return False, "sensor_metadata_without_sensor"
        if config.sensor_coverage != "NONE":
            return False, "sensor_coverage_without_sensor"
    else:
        if not config.sensor_supported_by_drive:
            return False, "motor_sensor_not_supported_by_drive"
        if not config.sensor_coverage:
            return False, "missing_motor_sensor_coverage"
        if config.sensor_type in {"KTY", "PT100", "PT1000"}:
            if (config.sensor_trip_temperature_c is None or
                    not math.isfinite(config.sensor_trip_temperature_c)):
                return False, "missing_analog_sensor_trip_threshold"
        elif config.sensor_trip_temperature_c is not None:
            return False, "ptc_switch_has_no_analog_temperature_threshold"
    return True, "thermal_monitor_configuration_valid"

def initialize_monitor_state(
    config: ThermalMonitorConfig, *, operation_epoch: str,
    last_sequence: int, last_sample_window_id: str,
    initialization_basis: str,
) -> tuple[bool, str, ThermalMonitorState | None]:
    valid, reason = validate_config(config)
    if not valid:
        return False, reason, None
    if not operation_epoch or not last_sample_window_id:
        return False, "missing_thermal_monitor_state_identity", None
    if (isinstance(last_sequence, bool) or
            not isinstance(last_sequence, int) or last_sequence < 0):
        return False, "invalid_thermal_monitor_sequence", None
    if initialization_basis not in INITIALIZATION_BASES:
        return False, "untrusted_thermal_initialization_basis", None
    if (config.sensor_type == "PTC_SWITCH" and
            initialization_basis == "SUPPORTED_TEMPERATURE_SENSOR"):
        return False, "ptc_switch_cannot_initialize_absolute_temperature", None
    if (config.sensor_type == "NONE" and
            initialization_basis == "SUPPORTED_TEMPERATURE_SENSOR"):
        return False, "temperature_sensor_initialization_without_sensor", None
    return True, "thermal_monitor_state_initialized", ThermalMonitorState(
        motor_id=config.motor_id,
        drive_id=config.drive_id,
        model_revision=config.model_revision,
        operation_epoch=operation_epoch,
        last_sequence=last_sequence,
        last_sample_window_id=last_sample_window_id,
        initialization_basis=initialization_basis,
    )

def assess_thermal_snapshot(
    config: ThermalMonitorConfig,
    state: ThermalMonitorState,
    sample: ThermalSnapshot,
) -> ThermalAssessment:
    valid, reason = validate_config(config)
    if not valid:
        return _invalid(reason, config.sensor_coverage)
    if sample.motor_id != config.motor_id or state.motor_id != config.motor_id:
        return _invalid("motor_identity_mismatch", config.sensor_coverage)
    if sample.drive_id != config.drive_id or state.drive_id != config.drive_id:
        return _invalid("drive_identity_mismatch", config.sensor_coverage)
    if sample.model_revision != config.model_revision or state.model_revision != config.model_revision:
        return _invalid("thermal_model_revision_mismatch", config.sensor_coverage)
    if sample.operation_epoch != state.operation_epoch:
        return _invalid("thermal_operation_epoch_mismatch_preserve_model_state",
                        config.sensor_coverage)
    if not sample.sample_window_id or sample.sample_window_id == state.last_sample_window_id:
        return _invalid("missing_or_duplicate_thermal_sample_window", config.sensor_coverage)
    if (isinstance(sample.sequence, bool) or
            not isinstance(sample.sequence, int) or
            sample.sequence != state.last_sequence + 1):
        return _invalid("thermal_sequence_gap_or_regression", config.sensor_coverage)
    if (not math.isfinite(sample.motor_model_utilization_pct) or
            sample.motor_model_utilization_pct < 0 or
            not math.isfinite(sample.drive_thermal_utilization_pct) or
            sample.drive_thermal_utilization_pct < 0 or
            not math.isfinite(sample.ambient_temperature_c)):
        return _invalid("invalid_thermal_snapshot_numeric_value", config.sensor_coverage)
    if sample.cooling_state not in COOLING_STATES:
        return _invalid("unknown_cooling_state", config.sensor_coverage)
    if sample.cooling_state == "UNKNOWN":
        return _invalid("cooling_state_unknown", config.sensor_coverage)
    if sample.motor_sensor_state not in SENSOR_STATES:
        return _invalid("unknown_motor_sensor_state", config.sensor_coverage)

    sensor_trip = False
    if config.sensor_type == "NONE":
        if (sample.motor_sensor_state != "NOT_PRESENT" or
                sample.motor_sensor_temperature_c is not None):
            return _invalid("unexpected_sensor_data_without_configured_sensor",
                            config.sensor_coverage)
    elif config.sensor_type == "PTC_SWITCH":
        if sample.motor_sensor_temperature_c is not None:
            return _invalid("ptc_switch_is_not_analog_temperature_measurement",
                            config.sensor_coverage)
        if sample.motor_sensor_state in {"OPEN", "SHORT", "UNKNOWN", "NOT_PRESENT"}:
            return _invalid("ptc_switch_feedback_invalid_or_missing",
                            config.sensor_coverage)
        sensor_trip = sample.motor_sensor_state == "TRIPPED"
    else:
        if sample.motor_sensor_state in {"OPEN", "SHORT", "UNKNOWN", "NOT_PRESENT", "TRIPPED"}:
            return _invalid("analog_motor_sensor_feedback_invalid",
                            config.sensor_coverage)
        if (sample.motor_sensor_temperature_c is None or
                not math.isfinite(sample.motor_sensor_temperature_c)):
            return _invalid("analog_motor_sensor_reading_missing_or_non_finite",
                            config.sensor_coverage)
        sensor_trip = (
            sample.motor_sensor_temperature_c >= config.sensor_trip_temperature_c
        )

    motor_status = "NORMAL"
    if sensor_trip or sample.motor_model_utilization_pct >= config.trip_limit_pct:
        motor_status = "TRIP"
    elif sample.motor_model_utilization_pct >= config.warning_limit_pct:
        motor_status = "WARNING"

    drive_status = "NORMAL"
    if sample.drive_thermal_utilization_pct >= config.drive_trip_limit_pct:
        drive_status = "TRIP"
    elif sample.drive_thermal_utilization_pct >= config.drive_warning_limit_pct:
        drive_status = "WARNING"

    if motor_status == "TRIP" or drive_status == "TRIP":
        overall = "TRIP"
        reason = ("motor_thermal_trip" if motor_status == "TRIP"
                  else "drive_thermal_trip")
    elif motor_status == "WARNING" or drive_status == "WARNING" or sample.cooling_state == "RESTRICTED":
        overall = "WARNING"
        reason = "thermal_warning_or_cooling_restriction"
    else:
        overall = "NORMAL"
        reason = "motor_and_drive_thermal_evidence_within_declared_limits"
    next_state = ThermalMonitorState(
        motor_id=state.motor_id,
        drive_id=state.drive_id,
        model_revision=state.model_revision,
        operation_epoch=state.operation_epoch,
        last_sequence=sample.sequence,
        last_sample_window_id=sample.sample_window_id,
        initialization_basis=state.initialization_basis,
    )
    return ThermalAssessment(True, overall, motor_status, drive_status,
                             reason, config.sensor_coverage, next_state)

def make_config(**overrides) -> ThermalMonitorConfig:
    values = dict(
        motor_id="motor-A", drive_id="drive-A", model_revision="thermal-db-r1",
        warning_limit_pct=80.0, trip_limit_pct=100.0,
        drive_warning_limit_pct=80.0, drive_trip_limit_pct=100.0,
        sensor_type="NONE", sensor_coverage="NONE",
        sensor_supported_by_drive=False, sensor_trip_temperature_c=None,
    )
    values.update(overrides)
    return ThermalMonitorConfig(**values)

def make_state(config: ThermalMonitorConfig, **overrides) -> ThermalMonitorState:
    values = dict(operation_epoch="epoch-1", last_sequence=10,
                  last_sample_window_id="window-10",
                  initialization_basis="PERSISTED_MODEL_STATE")
    values.update(overrides)
    ok, reason, state = initialize_monitor_state(config, **values)
    if not ok:
        raise ValueError(reason)
    return state

def make_snapshot(**overrides) -> ThermalSnapshot:
    values = dict(
        motor_id="motor-A", drive_id="drive-A",
        model_revision="thermal-db-r1", operation_epoch="epoch-1",
        sample_window_id="window-11", sequence=11,
        motor_model_utilization_pct=50.0,
        drive_thermal_utilization_pct=40.0,
        motor_sensor_state="NOT_PRESENT",
        motor_sensor_temperature_c=None,
        cooling_state="NORMAL", ambient_temperature_c=25.0,
    )
    values.update(overrides)
    return ThermalSnapshot(**values)

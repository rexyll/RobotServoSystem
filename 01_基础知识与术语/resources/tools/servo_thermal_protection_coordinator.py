#!/usr/bin/env python3
"""Isolated thermal warning/derating/trip/recovery coordinator; no drive I/O."""
from __future__ import annotations

from dataclasses import dataclass
import math

SENSOR_STATES = {"NOT_PRESENT", "NORMAL", "TRIPPED", "OPEN", "SHORT", "UNKNOWN"}
COOLING_STATES = {"NORMAL", "RESTRICTED", "UNKNOWN"}

@dataclass(frozen=True)
class ThermalProtectionConfig:
    motor_id: str
    drive_id: str
    policy_revision: str
    motor_warning_pct: float = 80.0
    motor_trip_pct: float = 100.0
    motor_recovery_pct: float = 70.0
    drive_warning_pct: float = 80.0
    drive_trip_pct: float = 100.0
    drive_recovery_pct: float = 70.0
    recovery_dwell_s: float = 30.0
    motor_sensor_required: bool = False

@dataclass(frozen=True)
class ThermalProtectionState:
    motor_id: str
    drive_id: str
    policy_revision: str
    operation_epoch: str
    last_sequence: int
    last_sample_window_id: str
    trip_latched: bool = False
    fault_acknowledged: bool = False
    recovery_elapsed_s: float = 0.0

@dataclass(frozen=True)
class ThermalProtectionSample:
    motor_id: str
    drive_id: str
    policy_revision: str
    operation_epoch: str
    sample_window_id: str
    sequence: int
    duration_s: float
    motor_utilization_pct: float
    drive_utilization_pct: float
    motor_sensor_state: str = "NOT_PRESENT"
    cooling_state: str = "NORMAL"
    motor_current_scale_from_oem_profile: float = 1.0
    drive_current_scale_from_oem_profile: float = 1.0
    drive_trip_active: bool = False
    acknowledge_fault: bool = False
    reset_completed_feedback: bool = False

@dataclass(frozen=True)
class ThermalProtectionAssessment:
    accepted: bool
    status: str
    motor_status: str
    drive_status: str
    effective_current_scale: float | None
    trip_latched: bool
    fault_acknowledged: bool
    reset_request_permitted: bool
    recovery_elapsed_s: float
    reason: str
    next_state: ThermalProtectionState | None

def validate_policy(config: ThermalProtectionConfig) -> tuple[bool, str]:
    if not config.motor_id or not config.drive_id or not config.policy_revision:
        return False, "missing_motor_drive_or_policy_identity"
    thresholds = (
        config.motor_warning_pct, config.motor_trip_pct, config.motor_recovery_pct,
        config.drive_warning_pct, config.drive_trip_pct, config.drive_recovery_pct,
        config.recovery_dwell_s,
    )
    if any(not math.isfinite(value) for value in thresholds):
        return False, "non_finite_thermal_policy_threshold"
    if (config.motor_recovery_pct < 0 or
            config.motor_warning_pct <= config.motor_recovery_pct or
            config.motor_trip_pct <= config.motor_warning_pct):
        return False, "invalid_motor_warning_trip_recovery_order"
    if (config.drive_recovery_pct < 0 or
            config.drive_warning_pct <= config.drive_recovery_pct or
            config.drive_trip_pct <= config.drive_warning_pct):
        return False, "invalid_drive_warning_trip_recovery_order"
    if config.recovery_dwell_s <= 0:
        return False, "invalid_recovery_dwell"
    return True, "thermal_protection_policy_valid"

def initialize_protection_state(
    config: ThermalProtectionConfig, *, operation_epoch: str,
    last_sequence: int, last_sample_window_id: str,
    trip_latched: bool = False, fault_acknowledged: bool = False,
    recovery_elapsed_s: float = 0.0,
) -> tuple[bool, str, ThermalProtectionState | None]:
    valid, reason = validate_policy(config)
    if not valid:
        return False, reason, None
    if not operation_epoch or not last_sample_window_id:
        return False, "missing_thermal_protection_state_identity", None
    if (isinstance(last_sequence, bool) or
            not isinstance(last_sequence, int) or last_sequence < 0):
        return False, "invalid_thermal_protection_sequence", None
    if not math.isfinite(recovery_elapsed_s) or recovery_elapsed_s < 0:
        return False, "invalid_recovery_elapsed_time", None
    if not trip_latched and (fault_acknowledged or recovery_elapsed_s > 0):
        return False, "recovery_metadata_without_latched_trip", None
    return True, "thermal_protection_state_initialized", ThermalProtectionState(
        motor_id=config.motor_id,
        drive_id=config.drive_id,
        policy_revision=config.policy_revision,
        operation_epoch=operation_epoch,
        last_sequence=last_sequence,
        last_sample_window_id=last_sample_window_id,
        trip_latched=trip_latched,
        fault_acknowledged=fault_acknowledged,
        recovery_elapsed_s=recovery_elapsed_s,
    )

def _invalid(reason: str, state: ThermalProtectionState) -> ThermalProtectionAssessment:
    return ThermalProtectionAssessment(
        False, "INDETERMINATE", "INDETERMINATE", "INDETERMINATE",
        None, state.trip_latched, state.fault_acknowledged, False,
        state.recovery_elapsed_s, reason, None,
    )

def _new_state(state: ThermalProtectionState, sample: ThermalProtectionSample,
               *, trip_latched: bool, acknowledged: bool,
               recovery_elapsed_s: float) -> ThermalProtectionState:
    return ThermalProtectionState(
        motor_id=state.motor_id,
        drive_id=state.drive_id,
        policy_revision=state.policy_revision,
        operation_epoch=state.operation_epoch,
        last_sequence=sample.sequence,
        last_sample_window_id=sample.sample_window_id,
        trip_latched=trip_latched,
        fault_acknowledged=acknowledged,
        recovery_elapsed_s=recovery_elapsed_s,
    )

def assess_thermal_protection(
    config: ThermalProtectionConfig,
    state: ThermalProtectionState,
    sample: ThermalProtectionSample,
) -> ThermalProtectionAssessment:
    valid, reason = validate_policy(config)
    if not valid:
        return _invalid(reason, state)
    if state.motor_id != config.motor_id or sample.motor_id != config.motor_id:
        return _invalid("motor_identity_mismatch", state)
    if state.drive_id != config.drive_id or sample.drive_id != config.drive_id:
        return _invalid("drive_identity_mismatch", state)
    if (state.policy_revision != config.policy_revision or
            sample.policy_revision != config.policy_revision):
        return _invalid("thermal_policy_revision_mismatch", state)
    if sample.operation_epoch != state.operation_epoch:
        return _invalid("operation_epoch_mismatch_preserve_latched_state", state)
    if not sample.sample_window_id or sample.sample_window_id == state.last_sample_window_id:
        return _invalid("missing_or_duplicate_sample_window", state)
    if (isinstance(sample.sequence, bool) or
            not isinstance(sample.sequence, int) or
            sample.sequence != state.last_sequence + 1):
        return _invalid("thermal_sequence_gap_or_regression", state)
    numeric = (
        sample.duration_s, sample.motor_utilization_pct,
        sample.drive_utilization_pct,
        sample.motor_current_scale_from_oem_profile,
        sample.drive_current_scale_from_oem_profile,
    )
    if any(not math.isfinite(value) for value in numeric):
        return _invalid("non_finite_thermal_protection_sample", state)
    if sample.duration_s <= 0:
        return _invalid("invalid_sample_duration", state)
    if sample.motor_utilization_pct < 0 or sample.drive_utilization_pct < 0:
        return _invalid("negative_thermal_utilization", state)
    if not (0 <= sample.motor_current_scale_from_oem_profile <= 1 and
            0 <= sample.drive_current_scale_from_oem_profile <= 1):
        return _invalid("invalid_oem_derating_profile_scale", state)
    if sample.motor_sensor_state not in SENSOR_STATES:
        return _invalid("unknown_motor_sensor_state", state)
    if sample.cooling_state not in COOLING_STATES:
        return _invalid("unknown_cooling_state", state)
    if (not isinstance(sample.drive_trip_active, bool) or
            not isinstance(sample.acknowledge_fault, bool) or
            not isinstance(sample.reset_completed_feedback, bool)):
        return _invalid("invalid_thermal_protection_event_flag_type", state)
    if (not isinstance(state.trip_latched, bool) or
            not isinstance(state.fault_acknowledged, bool)):
        return _invalid("invalid_thermal_protection_state_flag_type", state)
    if config.motor_sensor_required and sample.motor_sensor_state in {"NOT_PRESENT", "UNKNOWN", "OPEN", "SHORT"}:
        return _invalid("required_motor_sensor_unavailable", state)
    if sample.motor_sensor_state in {"UNKNOWN", "OPEN", "SHORT"}:
        return _invalid("motor_sensor_feedback_invalid", state)
    if sample.cooling_state == "UNKNOWN":
        return _invalid("cooling_state_unknown", state)

    current_scale = min(
        sample.motor_current_scale_from_oem_profile,
        sample.drive_current_scale_from_oem_profile,
    )
    motor_status = (
        "TRIP" if sample.motor_sensor_state == "TRIPPED" or
        sample.motor_utilization_pct >= config.motor_trip_pct
        else "WARNING" if sample.motor_utilization_pct >= config.motor_warning_pct
        else "NORMAL"
    )
    drive_status = (
        "TRIP" if sample.drive_trip_active or
        sample.drive_utilization_pct >= config.drive_trip_pct
        else "WARNING" if sample.drive_utilization_pct >= config.drive_warning_pct
        else "NORMAL"
    )
    new_trip = motor_status == "TRIP" or drive_status == "TRIP"
    if new_trip:
        next_state = _new_state(
            state, sample, trip_latched=True, acknowledged=False,
            recovery_elapsed_s=0.0,
        )
        reason = (
            "motor_thermal_trip_latched" if motor_status == "TRIP"
            else "drive_thermal_trip_latched"
        )
        return ThermalProtectionAssessment(
            True, "TRIPPED_LATCHED", motor_status, drive_status,
            current_scale, True, False, False, 0.0, reason, next_state,
        )

    if state.trip_latched:
        recovery_conditions = (
            sample.motor_utilization_pct <= config.motor_recovery_pct and
            sample.drive_utilization_pct <= config.drive_recovery_pct and
            sample.motor_sensor_state in {"NORMAL", "NOT_PRESENT"} and
            sample.cooling_state == "NORMAL"
        )
        recovery_elapsed = (
            state.recovery_elapsed_s + sample.duration_s
            if recovery_conditions else 0.0
        )
        acknowledged = state.fault_acknowledged or sample.acknowledge_fault
        recovery_complete = recovery_elapsed >= config.recovery_dwell_s
        reset_permitted = acknowledged and recovery_complete

        if sample.reset_completed_feedback and not reset_permitted:
            next_state = _new_state(
                state, sample, trip_latched=True, acknowledged=acknowledged,
                recovery_elapsed_s=recovery_elapsed,
            )
            return ThermalProtectionAssessment(
                True, "TRIPPED_LATCHED", motor_status, drive_status,
                current_scale, True, acknowledged, False, recovery_elapsed,
                "reset_completion_feedback_without_ack_and_thermal_recovery_evidence",
                next_state,
            )

        if sample.reset_completed_feedback and reset_permitted:
            next_state = _new_state(
                state, sample, trip_latched=False, acknowledged=False,
                recovery_elapsed_s=0.0,
            )
            status = "DERATED" if current_scale < 1.0 else (
                "WARNING" if motor_status == "WARNING" or drive_status == "WARNING"
                else "NORMAL"
            )
            return ThermalProtectionAssessment(
                True, status, motor_status, drive_status, current_scale,
                False, False, False, 0.0,
                "external_reset_completion_feedback_confirmed",
                next_state,
            )

        next_state = _new_state(
            state, sample, trip_latched=True, acknowledged=acknowledged,
            recovery_elapsed_s=recovery_elapsed,
        )
        if reset_permitted:
            status = "RESET_ELIGIBLE"
            reason = "cooldown_and_acknowledgement_requirements_met_reset_not_performed"
        elif recovery_conditions:
            status = "COOLING_RECOVERY"
            reason = (
                "cooldown_dwell_in_progress"
                if not recovery_complete else "fault_acknowledgement_required"
            )
        else:
            status = "TRIPPED_LATCHED"
            reason = "thermal_recovery_conditions_not_met"
        return ThermalProtectionAssessment(
            True, status, motor_status, drive_status, current_scale,
            True, acknowledged, reset_permitted, recovery_elapsed,
            reason, next_state,
        )

    if sample.reset_completed_feedback:
        return _invalid("unexpected_reset_completion_without_latched_trip", state)
    if sample.acknowledge_fault:
        return _invalid("fault_acknowledgement_without_latched_trip", state)

    derating_active = (
        current_scale < 1.0 or sample.cooling_state == "RESTRICTED"
    )
    if sample.cooling_state == "RESTRICTED" and current_scale >= 1.0:
        return _invalid("cooling_restriction_without_oem_derating_profile", state)

    if derating_active:
        status = "DERATED"
        reason = "oem_derating_profile_or_cooling_restriction_active"
    elif motor_status == "WARNING" or drive_status == "WARNING":
        status = "WARNING"
        reason = "thermal_warning_threshold_reached"
    else:
        status = "NORMAL"
        reason = "thermal_utilization_within_declared_policy"

    next_state = _new_state(
        state, sample, trip_latched=False, acknowledged=False,
        recovery_elapsed_s=0.0,
    )
    return ThermalProtectionAssessment(
        True, status, motor_status, drive_status, current_scale,
        False, False, False, 0.0, reason, next_state,
    )

def make_config(**overrides) -> ThermalProtectionConfig:
    values = dict(
        motor_id="motor-A", drive_id="drive-A", policy_revision="policy-r1",
        motor_warning_pct=80.0, motor_trip_pct=100.0, motor_recovery_pct=70.0,
        drive_warning_pct=80.0, drive_trip_pct=100.0, drive_recovery_pct=70.0,
        recovery_dwell_s=30.0, motor_sensor_required=False,
    )
    values.update(overrides)
    return ThermalProtectionConfig(**values)

def make_state(config: ThermalProtectionConfig, **overrides) -> ThermalProtectionState:
    values = dict(operation_epoch="epoch-1", last_sequence=10,
                  last_sample_window_id="window-10", trip_latched=False,
                  fault_acknowledged=False, recovery_elapsed_s=0.0)
    values.update(overrides)
    ok, reason, state = initialize_protection_state(config, **values)
    if not ok:
        raise ValueError(reason)
    return state

def make_sample(**overrides) -> ThermalProtectionSample:
    values = dict(
        motor_id="motor-A", drive_id="drive-A", policy_revision="policy-r1",
        operation_epoch="epoch-1", sample_window_id="window-11", sequence=11,
        duration_s=1.0, motor_utilization_pct=50.0, drive_utilization_pct=45.0,
        motor_sensor_state="NOT_PRESENT", cooling_state="NORMAL",
        motor_current_scale_from_oem_profile=1.0,
        drive_current_scale_from_oem_profile=1.0,
        drive_trip_active=False, acknowledge_fault=False,
        reset_completed_feedback=False,
    )
    values.update(overrides)
    return ThermalProtectionSample(**values)

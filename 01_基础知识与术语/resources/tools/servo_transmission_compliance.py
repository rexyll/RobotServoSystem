#!/usr/bin/env python3
"""Isolated gearbox backlash, torsional compliance and resonance estimate."""
from __future__ import annotations

from dataclasses import dataclass
import math

DIRECTIONS = {"CW", "CCW", "HOLD"}

@dataclass(frozen=True)
class TorsionalStiffnessBand:
    max_torque_nm: float
    stiffness_nm_per_rad: float

@dataclass(frozen=True)
class TransmissionComplianceConfig:
    gearbox_id: str
    model_revision: str
    ratio: float
    backlash_arcmin: float
    hysteresis_loss_arcmin: float
    stiffness_bands: tuple[TorsionalStiffnessBand, ...]
    motor_inertia_kg_m2: float
    load_inertia_output_kg_m2: float
    control_bandwidth_hz: float | None = None
    minimum_resonance_bandwidth_ratio: float | None = None

@dataclass(frozen=True)
class TransmissionComplianceState:
    gearbox_id: str
    model_revision: str
    operation_epoch: str
    sample_window_id: str
    last_sequence: int
    last_direction: str | None

@dataclass(frozen=True)
class TransmissionSample:
    gearbox_id: str
    model_revision: str
    operation_epoch: str
    sample_window_id: str
    sequence: int
    output_torque_nm: float
    output_direction: str

@dataclass(frozen=True)
class TransmissionAssessment:
    accepted: bool
    status: str
    reason: str
    elastic_twist_arcmin: float | None
    reversal_backlash_budget_arcmin: float
    hysteresis_loss_arcmin: float
    selected_stiffness_nm_per_rad: float | None
    reflected_motor_inertia_output_kg_m2: float | None
    reduced_inertia_kg_m2: float | None
    torsional_natural_frequency_hz: float | None
    resonance_to_bandwidth_ratio: float | None
    direction_reversal_detected: bool
    next_state: TransmissionComplianceState | None

def validate_compliance_config(
    config: TransmissionComplianceConfig,
) -> tuple[bool, str]:
    if not config.gearbox_id or not config.model_revision or not config.stiffness_bands:
        return False, "missing_gearbox_or_stiffness_profile"
    values = (
        config.ratio, config.backlash_arcmin, config.hysteresis_loss_arcmin,
        config.motor_inertia_kg_m2, config.load_inertia_output_kg_m2,
    )
    if any(not math.isfinite(value) for value in values):
        return False, "non_finite_transmission_compliance_parameter"
    if (config.ratio <= 0 or config.backlash_arcmin < 0 or
            config.hysteresis_loss_arcmin < 0 or
            config.motor_inertia_kg_m2 <= 0 or
            config.load_inertia_output_kg_m2 <= 0):
        return False, "invalid_transmission_compliance_parameter"
    limits = []
    for band in config.stiffness_bands:
        if (not math.isfinite(band.max_torque_nm) or
                not math.isfinite(band.stiffness_nm_per_rad)):
            return False, "non_finite_torsional_stiffness_band"
        if band.max_torque_nm <= 0 or band.stiffness_nm_per_rad <= 0:
            return False, "invalid_torsional_stiffness_band"
        limits.append(band.max_torque_nm)
    if any(right <= left for left, right in zip(limits, limits[1:])):
        return False, "torsional_stiffness_bands_not_increasing"
    if ((config.control_bandwidth_hz is None) !=
            (config.minimum_resonance_bandwidth_ratio is None)):
        return False, "incomplete_control_bandwidth_review_profile"
    if config.control_bandwidth_hz is not None:
        if (not math.isfinite(config.control_bandwidth_hz) or
                config.control_bandwidth_hz <= 0):
            return False, "invalid_control_bandwidth"
        if (not math.isfinite(config.minimum_resonance_bandwidth_ratio) or
                config.minimum_resonance_bandwidth_ratio <= 0):
            return False, "invalid_resonance_bandwidth_ratio"
    return True, "transmission_compliance_config_valid"

def initialize_transmission_state(
    config: TransmissionComplianceConfig, *, operation_epoch: str,
    sample_window_id: str, last_sequence: int = 0,
    last_direction: str | None = None,
) -> tuple[bool, str, TransmissionComplianceState | None]:
    valid, reason = validate_compliance_config(config)
    if not valid:
        return False, reason, None
    if not operation_epoch or not sample_window_id:
        return False, "missing_transmission_state_identity", None
    if (isinstance(last_sequence, bool) or
            not isinstance(last_sequence, int) or last_sequence < 0):
        return False, "invalid_transmission_sequence", None
    if last_direction is not None and last_direction not in {"CW", "CCW"}:
        return False, "invalid_last_direction", None
    return True, "transmission_state_initialized", TransmissionComplianceState(
        gearbox_id=config.gearbox_id, model_revision=config.model_revision,
        operation_epoch=operation_epoch, sample_window_id=sample_window_id,
        last_sequence=last_sequence, last_direction=last_direction,
    )

def _invalid(reason: str, state: TransmissionComplianceState) -> TransmissionAssessment:
    return TransmissionAssessment(
        False, "INDETERMINATE", reason, None, 0.0, 0.0,
        None, None, None, None, None, False, None,
    )

def _torsional_response(
    config: TransmissionComplianceConfig, torque_nm: float,
) -> tuple[bool, str, float | None, float | None]:
    prior_limit = 0.0
    elastic_twist = 0.0
    for band in config.stiffness_bands:
        if torque_nm <= band.max_torque_nm:
            elastic_twist += (torque_nm - prior_limit) / band.stiffness_nm_per_rad
            return True, "torsional_profile_interpolated", elastic_twist, band.stiffness_nm_per_rad
        elastic_twist += (band.max_torque_nm - prior_limit) / band.stiffness_nm_per_rad
        prior_limit = band.max_torque_nm
    return False, "torque_outside_stiffness_profile", None, None

def assess_transmission_compliance(
    config: TransmissionComplianceConfig,
    state: TransmissionComplianceState,
    sample: TransmissionSample,
) -> TransmissionAssessment:
    valid, reason = validate_compliance_config(config)
    if not valid:
        return _invalid(reason, state)
    if state.gearbox_id != config.gearbox_id or sample.gearbox_id != config.gearbox_id:
        return _invalid("gearbox_identity_mismatch", state)
    if state.model_revision != config.model_revision or sample.model_revision != config.model_revision:
        return _invalid("gearbox_revision_mismatch", state)
    if sample.operation_epoch != state.operation_epoch:
        return _invalid("operation_epoch_mismatch", state)
    if sample.sample_window_id != state.sample_window_id:
        return _invalid("sample_window_mismatch", state)
    if (isinstance(sample.sequence, bool) or
            not isinstance(sample.sequence, int) or
            sample.sequence != state.last_sequence + 1):
        return _invalid("transmission_sequence_gap_or_regression", state)
    if sample.output_direction not in DIRECTIONS:
        return _invalid("unknown_output_direction", state)
    if not math.isfinite(sample.output_torque_nm) or sample.output_torque_nm < 0:
        return _invalid("invalid_output_torque", state)

    ok, reason, twist_rad, selected_stiffness = _torsional_response(
        config, sample.output_torque_nm
    )
    if not ok:
        return _invalid(reason, state)

    reflected_motor_inertia = config.motor_inertia_kg_m2 * config.ratio ** 2
    reduced_inertia = (
        reflected_motor_inertia * config.load_inertia_output_kg_m2 /
        (reflected_motor_inertia + config.load_inertia_output_kg_m2)
    )
    natural_frequency = (
        math.sqrt(selected_stiffness / reduced_inertia) / (2.0 * math.pi)
    )
    if not math.isfinite(natural_frequency):
        return _invalid("invalid_torsional_natural_frequency", state)

    last_direction = state.last_direction
    reversal = (
        sample.output_direction in {"CW", "CCW"} and
        last_direction is not None and sample.output_direction != last_direction
    )
    next_direction = (
        sample.output_direction if sample.output_direction in {"CW", "CCW"}
        else last_direction
    )
    next_state = TransmissionComplianceState(
        gearbox_id=state.gearbox_id, model_revision=state.model_revision,
        operation_epoch=state.operation_epoch, sample_window_id=state.sample_window_id,
        last_sequence=sample.sequence, last_direction=next_direction,
    )
    resonance_ratio = None
    status = "COMPLIANCE_ESTIMATED"
    result_reason = "elastic_twist_backlash_and_hysteresis_reported_separately"
    if config.control_bandwidth_hz is not None:
        resonance_ratio = natural_frequency / config.control_bandwidth_hz
        if resonance_ratio < config.minimum_resonance_bandwidth_ratio:
            status = "RESONANCE_MARGIN_REVIEW"
            result_reason = "torsional_mode_below_declared_resonance_bandwidth_ratio"
        else:
            status = "DECLARED_RESONANCE_RATIO_MET"
            result_reason = "resonance_ratio_meets_declared_review_profile_not_stability_proof"
    twist_arcmin = math.degrees(twist_rad) * 60.0
    return TransmissionAssessment(
        True, status, result_reason, twist_arcmin,
        config.backlash_arcmin if reversal else 0.0,
        config.hysteresis_loss_arcmin, selected_stiffness,
        reflected_motor_inertia, reduced_inertia, natural_frequency,
        resonance_ratio, reversal, next_state,
    )

def make_config(**overrides) -> TransmissionComplianceConfig:
    values = dict(
        gearbox_id="gearbox-A", model_revision="gear-r1", ratio=100.0,
        backlash_arcmin=1.0, hysteresis_loss_arcmin=0.5,
        stiffness_bands=(
            TorsionalStiffnessBand(10.0, 2.0e4),
            TorsionalStiffnessBand(100.0, 5.0e4),
        ),
        motor_inertia_kg_m2=0.001,
        load_inertia_output_kg_m2=0.5,
        control_bandwidth_hz=None,
        minimum_resonance_bandwidth_ratio=None,
    )
    values.update(overrides)
    return TransmissionComplianceConfig(**values)

def make_state(config: TransmissionComplianceConfig, **overrides) -> TransmissionComplianceState:
    values = dict(operation_epoch="epoch-1", sample_window_id="window-1",
                  last_sequence=10, last_direction=None)
    values.update(overrides)
    ok, reason, state = initialize_transmission_state(config, **values)
    if not ok:
        raise ValueError(reason)
    return state

def make_sample(**overrides) -> TransmissionSample:
    values = dict(
        gearbox_id="gearbox-A", model_revision="gear-r1",
        operation_epoch="epoch-1", sample_window_id="window-1",
        sequence=11, output_torque_nm=5.0, output_direction="CW",
    )
    values.update(overrides)
    return TransmissionSample(**values)

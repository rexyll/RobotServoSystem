"""Synthetic absolute encoder decoding and bounded modular counter unwrapping."""
from __future__ import annotations
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class AbsoluteEncoderSpec:
    single_turn_counts: int
    multiturn_capacity: int = 1
    direction: int = 1
    gear_ratio: float = 1.0
    location: str = "JOINT_OUTPUT"
    allow_warning: bool = False

@dataclass(frozen=True)
class AbsoluteEncoderFrame:
    single_turn_count: int
    multiturn_count: int | None
    multiturn_valid: bool
    multiturn_integrity_confirmed: bool
    communication_crc_valid: bool
    position_error: bool
    position_warning: bool
    power_cycle_id: str
    sequence: int
    sample_window_id: str

@dataclass(frozen=True)
class AbsoluteDecodeResult:
    accepted: bool
    status: str
    reason: str
    encoder_position_count: int | None
    within_turn_joint_rad: float | None
    joint_position_rad: float | None
    multiturn_position_known: bool
    warning_present: bool
    power_cycle_id: str | None

@dataclass(frozen=True)
class ModularCounterSpec:
    modulus: int
    max_abs_delta_counts_per_sample: int
    direction: int = 1
    gear_ratio: float = 1.0
    location: str = "JOINT_OUTPUT"

@dataclass(frozen=True)
class ModularCounterState:
    operation_epoch: str
    last_sample_window_id: str
    last_sequence: int
    last_raw_count: int
    unwrapped_encoder_counts: int
    absolute_position_valid: bool

@dataclass(frozen=True)
class ModularCounterResult:
    accepted: bool
    status: str
    reason: str
    delta_encoder_counts: int | None
    unwrapped_encoder_counts: int | None
    joint_position_rad: float | None
    absolute_position_valid: bool
    next_state: ModularCounterState | None

def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def _int(x):
    return isinstance(x, int) and not isinstance(x, bool)

def _bad_abs(reason, warning=False, epoch=None):
    return AbsoluteDecodeResult(False, "INDETERMINATE", reason, None, None, None, False, warning, epoch)

def _valid_abs_spec(s):
    if not isinstance(s, AbsoluteEncoderSpec): return "invalid_absolute_encoder_spec"
    if not _int(s.single_turn_counts) or s.single_turn_counts < 2: return "invalid_single_turn_resolution"
    if not _int(s.multiturn_capacity) or s.multiturn_capacity < 1: return "invalid_multiturn_capacity"
    if not _int(s.direction) or s.direction not in (-1, 1): return "invalid_encoder_direction"
    if not _finite(s.gear_ratio) or s.gear_ratio <= 0: return "invalid_gear_ratio"
    if s.location not in ("MOTOR_SHAFT", "JOINT_OUTPUT"): return "invalid_encoder_location"
    if s.location == "JOINT_OUTPUT" and abs(s.gear_ratio - 1.0) > 1e-12:
        return "joint_output_encoder_requires_unit_gear_ratio"
    if not isinstance(s.allow_warning, bool): return "invalid_warning_policy"
    return None

def decode_absolute_frame(spec, frame):
    reason = _valid_abs_spec(spec)
    if reason: return _bad_abs(reason)
    if not isinstance(frame, AbsoluteEncoderFrame): return _bad_abs("invalid_absolute_frame_type")
    if not _int(frame.single_turn_count) or not 0 <= frame.single_turn_count < spec.single_turn_counts:
        return _bad_abs("single_turn_count_out_of_range")
    if not isinstance(frame.power_cycle_id, str) or not frame.power_cycle_id:
        return _bad_abs("missing_power_cycle_identity")
    if not _int(frame.sequence) or frame.sequence < 1: return _bad_abs("invalid_frame_sequence", epoch=frame.power_cycle_id)
    if not isinstance(frame.sample_window_id, str) or not frame.sample_window_id:
        return _bad_abs("missing_sample_window", epoch=frame.power_cycle_id)
    if not isinstance(frame.communication_crc_valid, bool): return _bad_abs("invalid_communication_integrity_flag", epoch=frame.power_cycle_id)
    if not frame.communication_crc_valid: return _bad_abs("communication_crc_invalid", epoch=frame.power_cycle_id)
    if not isinstance(frame.position_error, bool) or not isinstance(frame.position_warning, bool):
        return _bad_abs("invalid_encoder_diagnostic_flags", epoch=frame.power_cycle_id)
    if frame.position_error: return _bad_abs("encoder_reports_position_error", frame.position_warning, frame.power_cycle_id)
    if frame.position_warning and not spec.allow_warning:
        return _bad_abs("encoder_warning_requires_explicit_policy", True, frame.power_cycle_id)
    if not isinstance(frame.multiturn_valid, bool) or not isinstance(frame.multiturn_integrity_confirmed, bool):
        return _bad_abs("invalid_multiturn_validity_flags", frame.position_warning, frame.power_cycle_id)
    within = spec.direction * (2.0 * math.pi * frame.single_turn_count) / (spec.single_turn_counts * spec.gear_ratio)
    if spec.multiturn_capacity == 1:
        if frame.multiturn_count is not None and (not _int(frame.multiturn_count) or frame.multiturn_count != 0):
            return _bad_abs("unexpected_multiturn_count_for_singleturn_encoder", frame.position_warning, frame.power_cycle_id)
        return AbsoluteDecodeResult(True, "SINGLE_TURN_ONLY", "absolute_angle_within_one_revolution_only",
                                    frame.single_turn_count, within, None, False, frame.position_warning, frame.power_cycle_id)
    if not _int(frame.multiturn_count) or not 0 <= frame.multiturn_count < spec.multiturn_capacity:
        return _bad_abs("multiturn_count_out_of_range", frame.position_warning, frame.power_cycle_id)
    if not frame.multiturn_valid: return _bad_abs("multiturn_count_not_valid", frame.position_warning, frame.power_cycle_id)
    if not frame.multiturn_integrity_confirmed:
        return _bad_abs("multiturn_integrity_not_confirmed_after_power_cycle", frame.position_warning, frame.power_cycle_id)
    full = frame.multiturn_count * spec.single_turn_counts + frame.single_turn_count
    joint = spec.direction * (2.0 * math.pi * full) / (spec.single_turn_counts * spec.gear_ratio)
    status = "ABSOLUTE_MULTITURN_WITH_WARNING" if frame.position_warning else "ABSOLUTE_MULTITURN_POSITION_VALID"
    return AbsoluteDecodeResult(True, status, "absolute_multiturn_position_decoded", full,
                                within, joint, True, frame.position_warning, frame.power_cycle_id)

def _valid_counter_spec(s):
    if not isinstance(s, ModularCounterSpec): return "invalid_modular_counter_spec"
    if not _int(s.modulus) or s.modulus < 3: return "invalid_counter_modulus"
    if not _int(s.max_abs_delta_counts_per_sample) or s.max_abs_delta_counts_per_sample < 1:
        return "invalid_max_delta_bound"
    if 2 * s.max_abs_delta_counts_per_sample >= s.modulus:
        return "max_delta_bound_must_be_strictly_below_half_modulus"
    if not _int(s.direction) or s.direction not in (-1, 1): return "invalid_encoder_direction"
    if not _finite(s.gear_ratio) or s.gear_ratio <= 0: return "invalid_gear_ratio"
    if s.location not in ("MOTOR_SHAFT", "JOINT_OUTPUT"): return "invalid_encoder_location"
    if s.location == "JOINT_OUTPUT" and abs(s.gear_ratio - 1.0) > 1e-12:
        return "joint_output_encoder_requires_unit_gear_ratio"
    return None

def _counter_bad(reason, absolute=False, status="INDETERMINATE"):
    return ModularCounterResult(False, status, reason, None, None, None, absolute, None)

def seed_modular_counter(spec, raw_count, operation_epoch, sample_window_id, sequence=1, absolute_anchor_counts=None):
    reason = _valid_counter_spec(spec)
    if reason: return _counter_bad(reason)
    if not _int(raw_count) or not 0 <= raw_count < spec.modulus: return _counter_bad("raw_counter_out_of_range")
    if not isinstance(operation_epoch, str) or not operation_epoch: return _counter_bad("missing_operation_epoch")
    if not isinstance(sample_window_id, str) or not sample_window_id: return _counter_bad("missing_sample_window")
    if not _int(sequence) or sequence < 1: return _counter_bad("invalid_sequence")
    if absolute_anchor_counts is not None and not _int(absolute_anchor_counts): return _counter_bad("invalid_absolute_anchor")
    if absolute_anchor_counts is not None and absolute_anchor_counts % spec.modulus != raw_count:
        return _counter_bad("absolute_anchor_inconsistent_with_raw_count")
    unwrapped = absolute_anchor_counts if absolute_anchor_counts is not None else 0
    absolute = absolute_anchor_counts is not None
    angle = spec.direction * (2.0 * math.pi * unwrapped) / (spec.modulus * spec.gear_ratio)
    state = ModularCounterState(operation_epoch, sample_window_id, sequence, raw_count, unwrapped, absolute)
    status = "TRACKING_ABSOLUTE" if absolute else "TRACKING_RELATIVE_ONLY"
    reason = "seeded_from_explicit_absolute_anchor" if absolute else "relative_origin_seeded_absolute_position_unknown"
    return ModularCounterResult(True, status, reason, 0, unwrapped, angle, absolute, state)

def unwrap_modular_counter(spec, state, raw_count, operation_epoch, sample_window_id, sequence):
    reason = _valid_counter_spec(spec)
    if reason: return _counter_bad(reason)
    if not isinstance(state, ModularCounterState): return _counter_bad("invalid_counter_state")
    if (not isinstance(state.operation_epoch, str) or not state.operation_epoch or
        not isinstance(state.last_sample_window_id, str) or not state.last_sample_window_id or
        not _int(state.last_sequence) or state.last_sequence < 1 or
        not _int(state.last_raw_count) or not 0 <= state.last_raw_count < spec.modulus or
        not _int(state.unwrapped_encoder_counts) or not isinstance(state.absolute_position_valid, bool) or
        (state.absolute_position_valid and state.unwrapped_encoder_counts % spec.modulus != state.last_raw_count)):
        return _counter_bad("invalid_counter_state")
    if not _int(raw_count) or not 0 <= raw_count < spec.modulus:
        return _counter_bad("raw_counter_out_of_range", state.absolute_position_valid)
    if not isinstance(operation_epoch, str) or not operation_epoch:
        return _counter_bad("missing_operation_epoch", state.absolute_position_valid)
    if operation_epoch != state.operation_epoch:
        return _counter_bad("operation_epoch_changed_reanchor_required", state.absolute_position_valid, "REANCHOR_REQUIRED")
    if not isinstance(sample_window_id, str) or not sample_window_id or sample_window_id == state.last_sample_window_id:
        return _counter_bad("missing_or_duplicate_sample_window", state.absolute_position_valid)
    if not _int(sequence) or sequence != state.last_sequence + 1:
        return _counter_bad("sequence_gap_or_regression", state.absolute_position_valid)
    forward = (raw_count - state.last_raw_count) % spec.modulus
    if spec.modulus % 2 == 0 and forward == spec.modulus // 2:
        return _counter_bad("exact_half_modulus_delta_has_two_directions", state.absolute_position_valid, "AMBIGUOUS_WRAP")
    delta = forward if 2 * forward < spec.modulus else forward - spec.modulus
    if abs(delta) > spec.max_abs_delta_counts_per_sample:
        return ModularCounterResult(False, "MOTION_BOUND_EXCEEDED", "unwrapped_delta_exceeds_declared_sample_motion_bound",
                                    delta, None, None, state.absolute_position_valid, None)
    unwrapped = state.unwrapped_encoder_counts + delta
    angle = spec.direction * (2.0 * math.pi * unwrapped) / (spec.modulus * spec.gear_ratio)
    ns = ModularCounterState(operation_epoch, sample_window_id, sequence, raw_count,
                             unwrapped, state.absolute_position_valid)
    status = "TRACKING_ABSOLUTE" if state.absolute_position_valid else "TRACKING_RELATIVE_ONLY"
    return ModularCounterResult(True, status, "modular_delta_unwrapped_within_declared_bound",
                                delta, unwrapped, angle, state.absolute_position_valid, ns)

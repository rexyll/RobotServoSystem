#!/usr/bin/env python3
"""Encoder/reference validity model for servo restart recovery; no hardware I/O."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import unittest

ENCODER_KINDS = {"incremental", "single_turn", "multi_turn", "absolute_linear"}


def _require_int(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")


def decode_unsigned_counter(raw: int, bits: int) -> int:
    _require_int(raw, "raw")
    _require_int(bits, "bits")
    if bits < 2:
        raise ValueError("bits must be >= 2")
    if raw < 0 or raw >= (1 << bits):
        raise ValueError("raw counter outside bit width")
    return raw


def decode_signed_counter(raw: int, bits: int) -> int:
    raw = decode_unsigned_counter(raw, bits)
    sign_bit = 1 << (bits - 1)
    return raw - (1 << bits) if raw & sign_bit else raw


def unwrap_modulo(previous_extended: int, raw: int, bits: int,
                  max_abs_delta: int) -> int:
    """Extend modulo counts only under a strict half-range sampling bound."""
    _require_int(previous_extended, "previous_extended")
    _require_int(max_abs_delta, "max_abs_delta")
    raw = decode_unsigned_counter(raw, bits)
    modulus = 1 << bits
    previous_raw = previous_extended % modulus
    delta = raw - previous_raw
    half = modulus // 2
    if abs(delta) == half:
        raise ValueError("half-range delta is ambiguous")
    if delta > half:
        delta -= modulus
    elif delta < -half:
        delta += modulus
    if abs(delta) > max_abs_delta:
        raise ValueError("counter delta exceeds configured movement bound")
    return previous_extended + delta


def count_to_joint_units(count: int, zero_count: int, *,
                         counts_per_motor_rev: int,
                         motor_revs_per_output_rev: float,
                         units_per_output_rev: float,
                         direction: int,
                         zero_offset_units: float = 0.0) -> float:
    """Convert feedback counts with explicit decode and mechanical conventions.

    counts_per_motor_rev must describe the actual feedback convention at this
    interface. Electronic gearing/vendor scaling must be resolved and
    versioned at that boundary, not blindly multiplied a second time here.
    """
    _require_int(count, "count")
    _require_int(zero_count, "zero_count")
    _require_int(counts_per_motor_rev, "counts_per_motor_rev")
    if counts_per_motor_rev <= 0:
        raise ValueError("counts_per_motor_rev must be positive")
    if direction not in (-1, 1):
        raise ValueError("direction must be -1 or +1")
    for name, value in (
        ("motor_revs_per_output_rev", motor_revs_per_output_rev),
        ("units_per_output_rev", units_per_output_rev),
        ("zero_offset_units", zero_offset_units),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be numeric")
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite")
    if motor_revs_per_output_rev <= 0 or units_per_output_rev <= 0:
        raise ValueError("mechanical ratio and units per output revolution must be positive")
    motor_revolutions = (count - zero_count) / counts_per_motor_rev
    output_revolutions = motor_revolutions / motor_revs_per_output_rev
    return zero_offset_units + direction * output_revolutions * units_per_output_rev


def canonical_digest(value: dict) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def evaluate_homing(*, done: bool, error: bool, standstill: bool,
                    reference_signal: bool, feedback_trusted: bool) -> tuple[bool, str]:
    """Application-level completion gate, not a vendor homing sequence."""
    if error:
        return False, "homing_error"
    if not done:
        return False, "homing_not_done"
    if not standstill:
        return False, "axis_not_at_standstill"
    if not reference_signal:
        return False, "reference_signal_not_confirmed"
    if not feedback_trusted:
        return False, "feedback_not_trusted"
    return True, "referenced"


@dataclass(frozen=True)
class AxisReference:
    axis_id: str
    encoder_id: str
    encoder_kind: str
    reference_valid: bool
    axis_reference_epoch: int
    group_reference_epoch: int
    config_digest: str
    calibration_revision: str
    mechanical_revision: str
    battery_required: bool = False
    zero_offset_units: float = 0.0


@dataclass(frozen=True)
class RestartEvidence:
    encoder_id: str
    feedback_fresh: bool
    absolute_position_valid: bool
    battery_ok: bool | None
    mechanical_integrity_ok: bool
    config_digest: str
    calibration_revision: str
    mechanical_revision: str
    axis_reference_epoch: int
    group_reference_epoch: int


def validate_restart(reference: AxisReference,
                     evidence: RestartEvidence) -> tuple[bool, str]:
    """Retain a reference only if all required post-restart evidence agrees."""
    if reference.encoder_kind not in ENCODER_KINDS:
        return False, "unknown_encoder_kind"
    if reference.encoder_kind == "incremental":
        return False, "incremental_encoder_requires_homing_after_restart"
    if reference.encoder_kind == "single_turn":
        return False, "single_turn_value_not_unique_over_full_axis_travel"
    if not reference.reference_valid:
        return False, "persisted_reference_not_valid"
    if not evidence.feedback_fresh:
        return False, "feedback_stale"
    if not evidence.absolute_position_valid:
        return False, "absolute_position_invalid"
    if reference.battery_required and evidence.battery_ok is not True:
        return False, "required_encoder_backup_not_valid"
    if evidence.encoder_id != reference.encoder_id:
        return False, "encoder_identity_changed"
    if not evidence.mechanical_integrity_ok:
        return False, "mechanical_reference_integrity_unconfirmed"
    if evidence.config_digest != reference.config_digest:
        return False, "position_configuration_changed"
    if evidence.calibration_revision != reference.calibration_revision:
        return False, "calibration_revision_changed"
    if evidence.mechanical_revision != reference.mechanical_revision:
        return False, "mechanical_revision_changed"
    if evidence.axis_reference_epoch != reference.axis_reference_epoch:
        return False, "axis_reference_epoch_mismatch"
    if evidence.group_reference_epoch != reference.group_reference_epoch:
        return False, "group_reference_epoch_mismatch"
    return True, "reference_retained"


def validate_group_references(
    references: dict[str, AxisReference],
    evidence: dict[str, RestartEvidence],
    expected_axes: set[str],
    expected_group_epoch: int,
) -> tuple[bool, str]:
    """Require the complete expected axis set and one common group epoch."""
    if set(references) != expected_axes or set(evidence) != expected_axes:
        return False, "axis_set_incomplete_or_unexpected"
    for axis_id in sorted(expected_axes):
        reference = references[axis_id]
        observed = evidence[axis_id]
        if reference.axis_id != axis_id:
            return False, f"{axis_id}:axis_identity_mismatch"
        if reference.group_reference_epoch != expected_group_epoch:
            return False, f"{axis_id}:checkpoint_group_epoch_mismatch"
        if observed.group_reference_epoch != expected_group_epoch:
            return False, f"{axis_id}:observed_group_epoch_mismatch"
        valid, reason = validate_restart(reference, observed)
        if not valid:
            return False, f"{axis_id}:{reason}"
    return True, "group_reference_valid"


def make_reference(**overrides) -> AxisReference:
    values = dict(
        axis_id="joint_1", encoder_id="enc-001", encoder_kind="multi_turn",
        reference_valid=True, axis_reference_epoch=4, group_reference_epoch=12,
        config_digest="cfg-a", calibration_revision="cal-7",
        mechanical_revision="mech-3", battery_required=True,
        zero_offset_units=0.0,
    )
    values.update(overrides)
    return AxisReference(**values)


def make_evidence(reference: AxisReference, **overrides) -> RestartEvidence:
    values = dict(
        encoder_id=reference.encoder_id, feedback_fresh=True,
        absolute_position_valid=True, battery_ok=True,
        mechanical_integrity_ok=True, config_digest=reference.config_digest,
        calibration_revision=reference.calibration_revision,
        mechanical_revision=reference.mechanical_revision,
        axis_reference_epoch=reference.axis_reference_epoch,
        group_reference_epoch=reference.group_reference_epoch,
    )
    values.update(overrides)
    return RestartEvidence(**values)


class CounterAndScalingTests(unittest.TestCase):
    def test_signed_twos_complement_decode(self):
        self.assertEqual(decode_signed_counter(0xFF, 8), -1)
        self.assertEqual(decode_signed_counter(0x80, 8), -128)
        self.assertEqual(decode_signed_counter(0x7F, 8), 127)

    def test_raw_counter_range_is_checked(self):
        with self.assertRaises(ValueError):
            decode_unsigned_counter(256, 8)

    def test_positive_counter_wrap(self):
        self.assertEqual(unwrap_modulo(250, 3, 8, 20), 259)

    def test_negative_counter_wrap(self):
        self.assertEqual(unwrap_modulo(3, 250, 8, 20), -6)

    def test_half_range_wrap_is_rejected_as_ambiguous(self):
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            unwrap_modulo(0, 128, 8, 127)

    def test_unexpected_large_counter_jump_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "movement bound"):
            unwrap_modulo(10, 80, 8, 20)

    def test_gear_ratio_and_direction_scaling(self):
        result = count_to_joint_units(
            2000, 0, counts_per_motor_rev=1000,
            motor_revs_per_output_rev=2, units_per_output_rev=2 * math.pi,
            direction=-1,
        )
        self.assertAlmostEqual(result, -2 * math.pi)

    def test_zero_count_and_application_offset(self):
        result = count_to_joint_units(
            1250, 250, counts_per_motor_rev=1000,
            motor_revs_per_output_rev=1, units_per_output_rev=10,
            direction=1, zero_offset_units=3.5,
        )
        self.assertAlmostEqual(result, 13.5)

    def test_linear_axis_screw_pitch_scaling(self):
        result = count_to_joint_units(
            500, 0, counts_per_motor_rev=1000,
            motor_revs_per_output_rev=2, units_per_output_rev=5,
            direction=1,
        )
        self.assertAlmostEqual(result, 1.25)

    def test_invalid_or_nonfinite_scaling_is_rejected(self):
        with self.assertRaises(ValueError):
            count_to_joint_units(1, 0, counts_per_motor_rev=0,
                                 motor_revs_per_output_rev=1,
                                 units_per_output_rev=1, direction=1)
        with self.assertRaises(ValueError):
            count_to_joint_units(1, 0, counts_per_motor_rev=100,
                                 motor_revs_per_output_rev=float("nan"),
                                 units_per_output_rev=1, direction=1)


class HomingStateTests(unittest.TestCase):
    def test_homing_requires_all_completion_evidence(self):
        self.assertEqual(
            evaluate_homing(done=True, error=False, standstill=True,
                            reference_signal=True, feedback_trusted=True),
            (True, "referenced"),
        )

    def test_homing_error_never_marks_reference_valid(self):
        self.assertEqual(
            evaluate_homing(done=True, error=True, standstill=True,
                            reference_signal=True, feedback_trusted=True)[0],
            False,
        )

    def test_done_without_reference_signal_is_rejected(self):
        self.assertEqual(
            evaluate_homing(done=True, error=False, standstill=True,
                            reference_signal=False, feedback_trusted=True)[1],
            "reference_signal_not_confirmed",
        )

    def test_done_while_moving_is_rejected(self):
        self.assertEqual(
            evaluate_homing(done=True, error=False, standstill=False,
                            reference_signal=True, feedback_trusted=True)[1],
            "axis_not_at_standstill",
        )

    def test_untrusted_feedback_cannot_complete_homing(self):
        self.assertEqual(
            evaluate_homing(done=True, error=False, standstill=True,
                            reference_signal=True, feedback_trusted=False)[1],
            "feedback_not_trusted",
        )


class RestartReferenceTests(unittest.TestCase):
    def test_valid_multiturn_reference_can_be_retained_with_full_evidence(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference)),
                         (True, "reference_retained"))

    def test_incremental_encoder_requires_rehoming_after_restart(self):
        reference = make_reference(encoder_kind="incremental", battery_required=False)
        self.assertEqual(validate_restart(reference, make_evidence(reference))[1],
                         "incremental_encoder_requires_homing_after_restart")

    def test_single_turn_encoder_is_not_unique_over_full_axis_travel(self):
        reference = make_reference(encoder_kind="single_turn", battery_required=False)
        self.assertEqual(validate_restart(reference, make_evidence(reference))[1],
                         "single_turn_value_not_unique_over_full_axis_travel")

    def test_required_battery_backup_failure_invalidates_reference(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, battery_ok=False))[1],
                         "required_encoder_backup_not_valid")

    def test_encoder_identity_change_invalidates_reference(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, encoder_id="enc-new"))[1],
                         "encoder_identity_changed")

    def test_stale_feedback_invalidates_reference(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, feedback_fresh=False))[1],
                         "feedback_stale")

    def test_absolute_position_invalid_flag_invalidates_reference(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, absolute_position_valid=False))[1],
                         "absolute_position_invalid")

    def test_changed_position_configuration_invalidates_reference(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, config_digest="cfg-b"))[1],
                         "position_configuration_changed")

    def test_changed_calibration_revision_invalidates_reference(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, calibration_revision="cal-8"))[1],
                         "calibration_revision_changed")

    def test_changed_mechanical_revision_invalidates_reference(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, mechanical_revision="mech-4"))[1],
                         "mechanical_revision_changed")

    def test_mechanical_integrity_must_be_confirmed(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, mechanical_integrity_ok=False))[1],
                         "mechanical_reference_integrity_unconfirmed")

    def test_axis_reference_epoch_must_match(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, axis_reference_epoch=5))[1],
                         "axis_reference_epoch_mismatch")

    def test_old_group_reference_epoch_must_match(self):
        reference = make_reference()
        self.assertEqual(validate_restart(reference, make_evidence(reference, group_reference_epoch=11))[1],
                         "group_reference_epoch_mismatch")

    def test_invalid_persisted_reference_is_not_resurrected(self):
        reference = make_reference(reference_valid=False)
        self.assertEqual(validate_restart(reference, make_evidence(reference))[1],
                         "persisted_reference_not_valid")


class MultiAxisReferenceTests(unittest.TestCase):
    def test_group_requires_all_axes_at_same_reference_epoch(self):
        first = make_reference(axis_id="joint_1")
        second = make_reference(axis_id="joint_2", encoder_id="enc-002",
                                axis_reference_epoch=6)
        refs = {"joint_1": first, "joint_2": second}
        evidence = {key: make_evidence(value) for key, value in refs.items()}
        self.assertEqual(validate_group_references(refs, evidence,
                         {"joint_1", "joint_2"}, 12), (True, "group_reference_valid"))

    def test_rehomed_axis_invalidates_old_group_checkpoint(self):
        first = make_reference(axis_id="joint_1")
        second = make_reference(axis_id="joint_2", encoder_id="enc-002",
                                group_reference_epoch=13)
        refs = {"joint_1": first, "joint_2": second}
        evidence = {key: make_evidence(value) for key, value in refs.items()}
        valid, reason = validate_group_references(refs, evidence,
                                                  {"joint_1", "joint_2"}, 12)
        self.assertFalse(valid)
        self.assertIn("checkpoint_group_epoch_mismatch", reason)

    def test_missing_axis_feedback_invalidates_group(self):
        first = make_reference(axis_id="joint_1")
        second = make_reference(axis_id="joint_2", encoder_id="enc-002")
        refs = {"joint_1": first, "joint_2": second}
        evidence = {"joint_1": make_evidence(first)}
        self.assertEqual(validate_group_references(refs, evidence,
                         {"joint_1", "joint_2"}, 12)[1],
                         "axis_set_incomplete_or_unexpected")

    def test_one_axis_stale_reference_invalidates_entire_group(self):
        first = make_reference(axis_id="joint_1")
        second = make_reference(axis_id="joint_2", encoder_id="enc-002")
        refs = {"joint_1": first, "joint_2": second}
        evidence = {
            "joint_1": make_evidence(first),
            "joint_2": make_evidence(second, feedback_fresh=False),
        }
        valid, reason = validate_group_references(refs, evidence,
                                                  {"joint_1", "joint_2"}, 12)
        self.assertFalse(valid)
        self.assertIn("joint_2:feedback_stale", reason)

    def test_unknown_encoder_kind_fails_closed(self):
        reference = make_reference(encoder_kind="vendor_magic")
        self.assertEqual(validate_restart(reference, make_evidence(reference))[1],
                         "unknown_encoder_kind")


class FingerprintTests(unittest.TestCase):
    def test_fingerprint_is_independent_of_mapping_key_order(self):
        self.assertEqual(canonical_digest({"a": 1, "b": 2}),
                         canonical_digest({"b": 2, "a": 1}))

    def test_fingerprint_rejects_nonfinite_numbers(self):
        with self.assertRaises(ValueError):
            canonical_digest({"scale": float("inf")})


if __name__ == "__main__":
    unittest.main()

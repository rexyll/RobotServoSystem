#!/usr/bin/env python3
"""Feedback sample freshness and clock-domain fencing; no hardware I/O."""
from __future__ import annotations

from dataclasses import dataclass
import unittest

ALLOWED_CLOCK_STATES = {"LOCKED", "HOLDOVER"}


def _integer(value: int, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer")


def unwrap_clock_counter(previous_extended: int, raw: int, bits: int,
                         max_delta: int) -> int:
    """Unwrap a modulo timestamp counter under a strict half-range bound."""
    for value, label in ((previous_extended, "previous_extended"),
                         (raw, "raw"), (bits, "bits"), (max_delta, "max_delta")):
        _integer(value, label)
    if bits < 2 or max_delta < 0:
        raise ValueError("invalid counter width or maximum delta")
    modulus = 1 << bits
    if raw < 0 or raw >= modulus:
        raise ValueError("raw timestamp outside counter width")
    delta = raw - (previous_extended % modulus)
    half = modulus // 2
    if abs(delta) == half:
        raise ValueError("half-range timestamp delta is ambiguous")
    if delta > half:
        delta -= modulus
    elif delta < -half:
        delta += modulus
    if abs(delta) > max_delta:
        raise ValueError("timestamp delta exceeds configured bound")
    result = previous_extended + delta
    if result < previous_extended:
        raise ValueError("timestamp moved backwards after unwrapping")
    return result


@dataclass(frozen=True)
class ClockMapping:
    source_clock_domain: str
    local_clock_domain: str
    source_clock_epoch: str
    local_clock_epoch: str
    offset_ns: int
    uncertainty_ns: int
    state: str


@dataclass(frozen=True)
class FeedbackSample:
    axis_id: str
    source_id: str
    source_clock_domain: str
    source_clock_epoch: str
    sequence: int
    timestamp_ns: int
    valid: bool = True
    quality: str = "GOOD"


def validate_feedback_sample(
    sample: FeedbackSample,
    mapping: ClockMapping,
    *,
    now_local_ns: int,
    expected_local_clock_domain: str,
    expected_local_clock_epoch: str,
    expected_source_clock_epoch: str,
    expected_source_id: str,
    last_sequence: int | None,
    max_age_ns: int,
    max_clock_uncertainty_ns: int,
    max_future_ns: int = 0,
    allow_holdover: bool = False,
) -> tuple[bool, str]:
    """Validate identity, epochs, order, clock lock, uncertainty and age."""
    for value, label in (
        (now_local_ns, "now_local_ns"),
        (max_age_ns, "max_age_ns"),
        (max_clock_uncertainty_ns, "max_clock_uncertainty_ns"),
        (max_future_ns, "max_future_ns"),
        (mapping.offset_ns, "offset_ns"),
        (mapping.uncertainty_ns, "uncertainty_ns"),
        (sample.sequence, "sequence"),
        (sample.timestamp_ns, "timestamp_ns"),
    ):
        _integer(value, label)
    if max_age_ns < 0 or max_clock_uncertainty_ns < 0 or max_future_ns < 0:
        return False, "invalid_age_policy"
    if not sample.valid:
        return False, "sample_invalid"
    if sample.quality != "GOOD":
        return False, "sample_quality_not_good"
    if not sample.axis_id or not sample.source_id:
        return False, "missing_source_identity"
    if sample.source_id != expected_source_id:
        return False, "source_identity_mismatch"
    if sample.source_clock_domain != mapping.source_clock_domain:
        return False, "source_clock_domain_mismatch"
    if mapping.local_clock_domain != expected_local_clock_domain:
        return False, "local_clock_domain_mismatch"
    if sample.source_clock_epoch != expected_source_clock_epoch:
        return False, "source_clock_epoch_changed"
    if mapping.source_clock_epoch != sample.source_clock_epoch:
        return False, "mapping_source_epoch_mismatch"
    if mapping.local_clock_epoch != expected_local_clock_epoch:
        return False, "local_clock_epoch_changed"
    if mapping.state == "HOLDOVER" and not allow_holdover:
        return False, "clock_holdover_not_allowed"
    if mapping.state not in ALLOWED_CLOCK_STATES:
        return False, "clock_not_synchronized"
    if mapping.uncertainty_ns < 0 or mapping.uncertainty_ns > max_clock_uncertainty_ns:
        return False, "clock_uncertainty_exceeds_budget"
    if sample.sequence < 0:
        return False, "invalid_sequence"
    if last_sequence is not None:
        _integer(last_sequence, "last_sequence")
        if sample.sequence <= last_sequence:
            return False, "duplicate_or_regressed_sequence"
        if sample.sequence != last_sequence + 1:
            return False, "feedback_sequence_gap"

    mapped_sample_ns = sample.timestamp_ns + mapping.offset_ns
    age_ns = now_local_ns - mapped_sample_ns
    age_min_ns = age_ns - mapping.uncertainty_ns
    age_max_ns = age_ns + mapping.uncertainty_ns
    if age_min_ns < -max_future_ns:
        return False, "sample_timestamp_in_future"
    if age_max_ns > max_age_ns:
        return False, "sample_stale_or_age_uncertain"
    return True, "fresh"


def validate_group_feedback(
    samples: dict[str, FeedbackSample],
    mappings: dict[str, ClockMapping],
    *,
    expected_axes: set[str],
    now_local_ns: int,
    expected_local_clock_domain: str,
    expected_local_clock_epoch: str,
    expected_source_epochs: dict[str, str],
    expected_source_ids: dict[str, str],
    last_sequences: dict[str, int | None],
    max_age_ns: int,
    max_clock_uncertainty_ns: int,
    max_axis_skew_ns: int,
    max_future_ns: int = 0,
    allow_holdover: bool = False,
) -> tuple[bool, str]:
    """Require a complete, fresh, sequence-contiguous and time-coherent group."""
    if (set(samples) != expected_axes or set(mappings) != expected_axes
            or set(expected_source_epochs) != expected_axes
            or set(expected_source_ids) != expected_axes
            or set(last_sequences) != expected_axes):
        return False, "axis_set_incomplete_or_unexpected"
    mapped_times: list[int] = []
    for axis_id in sorted(expected_axes):
        sample = samples[axis_id]
        mapping = mappings[axis_id]
        if sample.axis_id != axis_id:
            return False, f"{axis_id}:axis_identity_mismatch"
        ok, reason = validate_feedback_sample(
            sample, mapping,
            now_local_ns=now_local_ns,
            expected_local_clock_domain=expected_local_clock_domain,
            expected_local_clock_epoch=expected_local_clock_epoch,
            expected_source_clock_epoch=expected_source_epochs[axis_id],
            expected_source_id=expected_source_ids[axis_id],
            last_sequence=last_sequences[axis_id],
            max_age_ns=max_age_ns,
            max_clock_uncertainty_ns=max_clock_uncertainty_ns,
            max_future_ns=max_future_ns,
            allow_holdover=allow_holdover,
        )
        if not ok:
            return False, f"{axis_id}:{reason}"
        mapped_times.append(sample.timestamp_ns + mapping.offset_ns)
    if max_axis_skew_ns < 0:
        return False, "invalid_axis_skew_policy"
    if max(mapped_times) - min(mapped_times) > max_axis_skew_ns:
        return False, "cross_axis_sample_skew_exceeds_budget"
    return True, "group_feedback_fresh_and_coherent"


def make_mapping(**overrides) -> ClockMapping:
    values = dict(
        source_clock_domain="DRIVE_DC",
        local_clock_domain="CLOCK_BOOTTIME",
        source_clock_epoch="drive-boot-12",
        local_clock_epoch="host-boot-9",
        offset_ns=1000,
        uncertainty_ns=100,
        state="LOCKED",
    )
    values.update(overrides)
    return ClockMapping(**values)


def make_sample(**overrides) -> FeedbackSample:
    values = dict(
        axis_id="joint_1", source_id="drive-1",
        source_clock_domain="DRIVE_DC",
        source_clock_epoch="drive-boot-12",
        sequence=101, timestamp_ns=9_999_000,
        valid=True, quality="GOOD",
    )
    values.update(overrides)
    return FeedbackSample(**values)


class TimestampCounterTests(unittest.TestCase):
    def test_32_bit_nanosecond_clock_wrap_is_extended(self):
        self.assertEqual(unwrap_clock_counter((1 << 32) - 5, 7, 32, 20),
                         (1 << 32) + 7)

    def test_half_range_timestamp_difference_is_ambiguous(self):
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            unwrap_clock_counter(0, 128, 8, 127)

    def test_large_timestamp_jump_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "configured bound"):
            unwrap_clock_counter(10, 100, 8, 20)

    def test_invalid_raw_timestamp_range_is_rejected(self):
        with self.assertRaises(ValueError):
            unwrap_clock_counter(0, 256, 8, 20)

    def test_timestamp_must_not_move_backwards_after_unwrapping(self):
        with self.assertRaisesRegex(ValueError, "moved backwards"):
            unwrap_clock_counter(100, 99, 16, 10)


class SingleSampleFreshnessTests(unittest.TestCase):
    def setUp(self):
        self.sample = make_sample()
        self.mapping = make_mapping()
        self.policy = dict(
            now_local_ns=10_001_000,
            expected_local_clock_domain="CLOCK_BOOTTIME",
            expected_local_clock_epoch="host-boot-9",
            expected_source_clock_epoch="drive-boot-12",
            expected_source_id="drive-1",
            last_sequence=100,
            max_age_ns=5_000,
            max_clock_uncertainty_ns=500,
            max_future_ns=100,
        )

    def test_fresh_locked_sample_is_accepted(self):
        self.assertEqual(validate_feedback_sample(self.sample, self.mapping,
                         **self.policy), (True, "fresh"))

    def test_age_uncertainty_crossing_max_age_is_rejected(self):
        sample = make_sample(timestamp_ns=9_995_000)
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "sample_stale_or_age_uncertain")

    def test_stale_sample_is_rejected(self):
        sample = make_sample(timestamp_ns=9_000_000)
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "sample_stale_or_age_uncertain")

    def test_timestamp_too_far_in_future_is_rejected(self):
        sample = make_sample(timestamp_ns=10_010_000)
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "sample_timestamp_in_future")

    def test_uncertainty_above_budget_is_rejected(self):
        mapping = make_mapping(uncertainty_ns=800)
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **self.policy)[1], "clock_uncertainty_exceeds_budget")

    def test_unlocked_clock_is_rejected(self):
        mapping = make_mapping(state="UNLOCKED")
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **self.policy)[1], "clock_not_synchronized")

    def test_faulted_clock_is_rejected(self):
        mapping = make_mapping(state="FAULT")
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **self.policy)[1], "clock_not_synchronized")

    def test_bounded_holdover_is_accepted(self):
        mapping = make_mapping(state="HOLDOVER", uncertainty_ns=200)
        policy = dict(self.policy, allow_holdover=True)
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **policy), (True, "fresh"))

    def test_excessive_holdover_uncertainty_is_rejected(self):
        mapping = make_mapping(state="HOLDOVER", uncertainty_ns=800)
        policy = dict(self.policy, allow_holdover=True)
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **policy)[1], "clock_uncertainty_exceeds_budget")

    def test_holdover_is_rejected_without_explicit_policy(self):
        mapping = make_mapping(state="HOLDOVER", uncertainty_ns=100)
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **self.policy)[1], "clock_holdover_not_allowed")

    def test_wrong_source_identity_is_rejected(self):
        sample = make_sample(source_id="other-drive")
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "source_identity_mismatch")

    def test_duplicate_sequence_is_rejected(self):
        sample = make_sample(sequence=100)
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "duplicate_or_regressed_sequence")

    def test_regressed_sequence_is_rejected(self):
        sample = make_sample(sequence=99)
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "duplicate_or_regressed_sequence")

    def test_sequence_gap_is_rejected(self):
        sample = make_sample(sequence=102)
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "feedback_sequence_gap")

    def test_source_reboot_epoch_change_is_rejected(self):
        sample = make_sample(source_clock_epoch="drive-boot-13")
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "source_clock_epoch_changed")

    def test_local_host_reboot_epoch_change_is_rejected(self):
        mapping = make_mapping(local_clock_epoch="host-boot-8")
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **self.policy)[1], "local_clock_epoch_changed")

    def test_clock_domain_mismatch_is_rejected(self):
        mapping = make_mapping(source_clock_domain="CLOCK_REALTIME")
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **self.policy)[1], "source_clock_domain_mismatch")

    def test_local_clock_domain_mismatch_is_rejected(self):
        mapping = make_mapping(local_clock_domain="CLOCK_REALTIME")
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **self.policy)[1], "local_clock_domain_mismatch")

    def test_invalid_sample_bit_is_rejected(self):
        sample = make_sample(valid=False)
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "sample_invalid")

    def test_bad_sample_quality_is_rejected(self):
        sample = make_sample(quality="UNCERTAIN")
        self.assertEqual(validate_feedback_sample(sample, self.mapping,
                         **self.policy)[1], "sample_quality_not_good")

    def test_mapping_epoch_mismatch_is_rejected(self):
        mapping = make_mapping(source_clock_epoch="drive-boot-11")
        self.assertEqual(validate_feedback_sample(self.sample, mapping,
                         **self.policy)[1], "mapping_source_epoch_mismatch")

    def test_wrong_expected_local_clock_epoch_is_rejected(self):
        policy = dict(self.policy, expected_local_clock_epoch="other-host-boot")
        self.assertEqual(validate_feedback_sample(self.sample, self.mapping,
                         **policy)[1], "local_clock_epoch_changed")


class MultiAxisCoherenceTests(unittest.TestCase):
    def make_group(self):
        axes = {"joint_1", "joint_2", "joint_3"}
        samples = {
            axis: make_sample(
                axis_id=axis, source_id=f"drive-{index}",
                sequence=51, timestamp_ns=9_999_000 + index * 100,
                source_clock_epoch=f"drive-boot-{index}",
            )
            for index, axis in enumerate(sorted(axes), start=1)
        }
        mappings = {
            axis: make_mapping(source_clock_epoch=samples[axis].source_clock_epoch)
            for axis in axes
        }
        return axes, samples, mappings

    def group_args(self, axes, samples):
        return dict(
            expected_axes=axes, now_local_ns=10_001_000,
            expected_local_clock_domain="CLOCK_BOOTTIME",
            expected_local_clock_epoch="host-boot-9",
            expected_source_epochs={
                axis: samples[axis].source_clock_epoch if axis in samples
                else f"drive-boot-{index}"
                for index, axis in enumerate(sorted(axes), start=1)
            },
            expected_source_ids={
                axis: samples[axis].source_id if axis in samples
                else f"drive-{index}"
                for index, axis in enumerate(sorted(axes), start=1)
            },
            last_sequences={axis: 50 for axis in axes},
            max_age_ns=5_000, max_clock_uncertainty_ns=500,
            max_axis_skew_ns=500, max_future_ns=100,
        )

    def test_fresh_coherent_group_is_accepted(self):
        axes, samples, mappings = self.make_group()
        self.assertEqual(validate_group_feedback(samples, mappings,
                         **self.group_args(axes, samples)),
                         (True, "group_feedback_fresh_and_coherent"))

    def test_missing_axis_invalidates_group(self):
        axes, samples, mappings = self.make_group()
        samples.pop("joint_3")
        self.assertEqual(validate_group_feedback(samples, mappings,
                         **self.group_args(axes, samples))[1],
                         "axis_set_incomplete_or_unexpected")

    def test_one_stale_axis_invalidates_group(self):
        axes, samples, mappings = self.make_group()
        samples["joint_2"] = make_sample(
            axis_id="joint_2", source_id="drive-2", sequence=51,
            timestamp_ns=9_000_000, source_clock_epoch="drive-boot-2")
        self.assertEqual(validate_group_feedback(samples, mappings,
                         **self.group_args(axes, samples))[1],
                         "joint_2:sample_stale_or_age_uncertain")

    def test_cross_axis_skew_over_budget_invalidates_group(self):
        axes, samples, mappings = self.make_group()
        samples["joint_3"] = make_sample(
            axis_id="joint_3", source_id="drive-3", sequence=51,
            timestamp_ns=9_997_000, source_clock_epoch="drive-boot-3")
        self.assertEqual(validate_group_feedback(samples, mappings,
                         **self.group_args(axes, samples))[1],
                         "cross_axis_sample_skew_exceeds_budget")

    def test_one_axis_sequence_gap_invalidates_group(self):
        axes, samples, mappings = self.make_group()
        samples["joint_1"] = make_sample(
            axis_id="joint_1", source_id="drive-1", sequence=52,
            timestamp_ns=9_999_000, source_clock_epoch="drive-boot-1")
        self.assertEqual(validate_group_feedback(samples, mappings,
                         **self.group_args(axes, samples))[1],
                         "joint_1:feedback_sequence_gap")

    def test_axis_mapping_to_different_local_epoch_invalidates_group(self):
        axes, samples, mappings = self.make_group()
        mappings["joint_2"] = make_mapping(
            source_clock_epoch=samples["joint_2"].source_clock_epoch,
            local_clock_epoch="other-host-boot")
        self.assertEqual(validate_group_feedback(samples, mappings,
                         **self.group_args(axes, samples))[1],
                         "joint_2:local_clock_epoch_changed")


if __name__ == "__main__":
    unittest.main()

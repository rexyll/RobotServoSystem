#!/usr/bin/env python3
"""CiA 402 state/mode echo coherence model; deterministic, no hardware I/O."""
from __future__ import annotations
from dataclasses import dataclass
import unittest

@dataclass(frozen=True)
class StatePattern:
    name: str
    mask: int
    value: int

STANDARD_STATE_PATTERNS = (
    StatePattern("NOT_READY_TO_SWITCH_ON", 0x004F, 0x0000),
    StatePattern("SWITCH_ON_DISABLED", 0x004F, 0x0040),
    StatePattern("READY_TO_SWITCH_ON", 0x006F, 0x0021),
    StatePattern("SWITCHED_ON", 0x006F, 0x0023),
    StatePattern("OPERATION_ENABLED", 0x006F, 0x0027),
    StatePattern("QUICK_STOP_ACTIVE", 0x006F, 0x0007),
    StatePattern("FAULT_REACTION_ACTIVE", 0x004F, 0x000F),
    StatePattern("FAULT", 0x004F, 0x0008),
)

def _u16(value: int, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFFFF:
        raise ValueError(f"{label} must be an unsigned 16-bit integer")

def decode_state(statusword: int,
                 patterns: tuple[StatePattern, ...] = STANDARD_STATE_PATTERNS) -> tuple[bool, str]:
    """Decode profile-adapted state bits; vendor-specific bits stay opaque."""
    _u16(statusword, "statusword")
    matches = [p.name for p in patterns if (statusword & p.mask) == p.value]
    if not matches:
        return False, "unknown_statusword_state"
    if len(matches) != 1:
        return False, "ambiguous_statusword_state"
    return True, matches[0]

@dataclass(frozen=True)
class DriveSnapshot:
    axis_id: str
    source_id: str
    drive_epoch: str
    adapter_id: str
    adapter_version: str
    pdo_mapping_revision: str
    group_cycle_id: str
    sequence: int
    sample_valid: bool
    freshness_valid: bool
    statusword: int
    mode_command: int
    mode_display: int
    actual_value_mode: int
    status_cycle_id: str
    mode_cycle_id: str
    actual_cycle_id: str
    supported_modes: frozenset[int] | None = None
    # Included to prove a sent controlword is not status evidence.
    controlword_sent: int = 0x000F

@dataclass(frozen=True)
class DriveContract:
    axis_id: str
    source_id: str
    drive_epoch: str
    adapter_id: str
    adapter_version: str
    pdo_mapping_revision: str
    expected_mode: int
    expected_state: str = "OPERATION_ENABLED"
    state_patterns: tuple[StatePattern, ...] = STANDARD_STATE_PATTERNS

def validate_drive_snapshot(sample: DriveSnapshot, contract: DriveContract,
                            *, last_sequence: int | None = None) -> tuple[bool, str]:
    """Validate identity, freshness, drive state, mode echo and PDO cycle."""
    if not sample.sample_valid:
        return False, "sample_invalid"
    if not sample.freshness_valid:
        return False, "sample_stale"
    if sample.axis_id != contract.axis_id:
        return False, "axis_identity_mismatch"
    if sample.source_id != contract.source_id:
        return False, "source_identity_mismatch"
    if sample.drive_epoch != contract.drive_epoch:
        return False, "drive_epoch_changed"
    if sample.adapter_id != contract.adapter_id:
        return False, "adapter_identity_mismatch"
    if sample.adapter_version != contract.adapter_version:
        return False, "adapter_version_mismatch"
    if sample.pdo_mapping_revision != contract.pdo_mapping_revision:
        return False, "pdo_mapping_revision_mismatch"
    if isinstance(sample.sequence, bool) or not isinstance(sample.sequence, int) or sample.sequence < 0:
        return False, "invalid_sequence"
    if last_sequence is not None:
        if isinstance(last_sequence, bool) or not isinstance(last_sequence, int) or last_sequence < 0:
            return False, "invalid_last_sequence"
        if sample.sequence <= last_sequence:
            return False, "duplicate_or_regressed_sequence"
        if sample.sequence != last_sequence + 1:
            return False, "sequence_gap"
    try:
        state_ok, state = decode_state(sample.statusword, contract.state_patterns)
    except ValueError:
        return False, "invalid_statusword"
    if not state_ok:
        return False, state
    if state in {"FAULT", "FAULT_REACTION_ACTIVE"}:
        return False, "drive_fault_state"
    if state != contract.expected_state:
        return False, "drive_state_mismatch"
    for value, label in (
        (contract.expected_mode, "expected_mode"),
        (sample.mode_command, "mode_command"),
        (sample.mode_display, "mode_display"),
        (sample.actual_value_mode, "actual_value_mode"),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            return False, f"invalid_{label}"
    if sample.mode_command != contract.expected_mode:
        return False, "mode_request_mismatch"
    if sample.mode_display != contract.expected_mode:
        return False, "mode_display_mismatch"
    if sample.actual_value_mode != sample.mode_display:
        return False, "feedback_mode_mismatch"
    if sample.supported_modes is not None and contract.expected_mode not in sample.supported_modes:
        return False, "mode_not_supported"
    cycle_ids = (sample.status_cycle_id, sample.mode_cycle_id, sample.actual_cycle_id)
    if not sample.group_cycle_id or any(not item for item in cycle_ids):
        return False, "missing_cycle_identity"
    if len(set(cycle_ids)) != 1:
        return False, "pdo_cycle_mismatch"
    return True, "state_mode_feedback_coherent"

def validate_group(samples: dict[str, DriveSnapshot], contracts: dict[str, DriveContract],
                   *, last_sequences: dict[str, int | None],
                   common_mode: int | None = None) -> tuple[bool, str]:
    """Require complete axes from one controller PDO-image generation."""
    axes = set(contracts)
    if set(samples) != axes or set(last_sequences) != axes:
        return False, "axis_set_incomplete_or_unexpected"
    group_cycles = {s.group_cycle_id for s in samples.values()}
    if "" in group_cycles or len(group_cycles) != 1:
        return False, "group_cycle_mismatch"
    for axis in sorted(axes):
        ok, reason = validate_drive_snapshot(
            samples[axis], contracts[axis], last_sequence=last_sequences[axis])
        if not ok:
            return False, f"{axis}:{reason}"
    if common_mode is not None and any(
        c.expected_mode != common_mode for c in contracts.values()
    ):
        return False, "group_mode_mismatch"
    return True, "group_state_mode_feedback_coherent"

def make_contract(**overrides) -> DriveContract:
    values = dict(
        axis_id="joint_1", source_id="drive-1", drive_epoch="boot-7",
        adapter_id="vendor-x/product-y", adapter_version="adapter-3",
        pdo_mapping_revision="pdo-map-12", expected_mode=8,
        expected_state="OPERATION_ENABLED")
    values.update(overrides)
    return DriveContract(**values)

def make_snapshot(**overrides) -> DriveSnapshot:
    values = dict(
        axis_id="joint_1", source_id="drive-1", drive_epoch="boot-7",
        adapter_id="vendor-x/product-y", adapter_version="adapter-3",
        pdo_mapping_revision="pdo-map-12", group_cycle_id="cycle-204",
        sequence=204, sample_valid=True, freshness_valid=True,
        statusword=0x0027, mode_command=8, mode_display=8,
        actual_value_mode=8, status_cycle_id="cycle-204",
        mode_cycle_id="cycle-204", actual_cycle_id="cycle-204",
        supported_modes=frozenset({1, 6, 8, 9, 10}), controlword_sent=0x000F)
    values.update(overrides)
    return DriveSnapshot(**values)

class StateWordDecodeTests(unittest.TestCase):
    def test_operation_enabled_decodes(self):
        self.assertEqual(decode_state(0x0027), (True, "OPERATION_ENABLED"))
    def test_switched_on_is_not_operation_enabled(self):
        self.assertEqual(decode_state(0x0023), (True, "SWITCHED_ON"))
    def test_quick_stop_active_decodes_separately(self):
        self.assertEqual(decode_state(0x0007), (True, "QUICK_STOP_ACTIVE"))
    def test_fault_and_fault_reaction_decode_separately(self):
        self.assertEqual(decode_state(0x0008), (True, "FAULT"))
        self.assertEqual(decode_state(0x000F), (True, "FAULT_REACTION_ACTIVE"))
    def test_vendor_extension_bits_do_not_change_base_state_decode(self):
        self.assertEqual(decode_state(0x8027), (True, "OPERATION_ENABLED"))
    def test_invalid_statusword_width_is_rejected(self):
        for value in (-1, 0x10000, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    decode_state(value)
    def test_unknown_state_pattern_is_rejected(self):
        self.assertEqual(decode_state(0x0048), (False, "unknown_statusword_state"))
    def test_ambiguous_adapter_patterns_are_rejected(self):
        patterns = (StatePattern("A", 0x0001, 0x0001),
                    StatePattern("B", 0x0003, 0x0001))
        self.assertEqual(decode_state(0x0001, patterns),
                         (False, "ambiguous_statusword_state"))
    def test_vendor_adapter_can_supply_its_own_state_pattern(self):
        patterns = (StatePattern("VENDOR_READY", 0x00FF, 0x0055),)
        self.assertEqual(decode_state(0x1255, patterns), (True, "VENDOR_READY"))

class DriveSnapshotGateTests(unittest.TestCase):
    def setUp(self):
        self.contract = make_contract()
        self.sample = make_snapshot()
    def test_matching_state_and_mode_are_accepted(self):
        self.assertEqual(validate_drive_snapshot(self.sample, self.contract),
                         (True, "state_mode_feedback_coherent"))
    def test_controlword_enable_request_does_not_prove_operation_enabled(self):
        s = make_snapshot(statusword=0x0023, controlword_sent=0x000F)
        self.assertEqual(validate_drive_snapshot(s, self.contract)[1],
                         "drive_state_mismatch")
    def test_fault_state_is_rejected(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(statusword=0x0008), self.contract)[1], "drive_fault_state")
    def test_fault_reaction_state_is_rejected(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(statusword=0x000F), self.contract)[1], "drive_fault_state")
    def test_quick_stop_active_is_not_operation_enabled(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(statusword=0x0007), self.contract)[1], "drive_state_mismatch")
    def test_switched_on_is_not_operation_enabled(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(statusword=0x0023), self.contract)[1], "drive_state_mismatch")
    def test_sample_invalid_is_rejected(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(sample_valid=False), self.contract)[1], "sample_invalid")
    def test_stale_sample_is_rejected(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(freshness_valid=False), self.contract)[1], "sample_stale")
    def test_wrong_axis_or_source_is_rejected(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(axis_id="joint_2"), self.contract)[1], "axis_identity_mismatch")
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(source_id="drive-other"), self.contract)[1], "source_identity_mismatch")
    def test_drive_restart_epoch_invalidates_snapshot(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(drive_epoch="boot-8"), self.contract)[1], "drive_epoch_changed")
    def test_adapter_identity_and_revision_are_pinned(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(adapter_id="other"), self.contract)[1], "adapter_identity_mismatch")
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(adapter_version="adapter-4"), self.contract)[1], "adapter_version_mismatch")
    def test_pdo_mapping_revision_mismatch_is_rejected(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(pdo_mapping_revision="pdo-map-13"), self.contract)[1],
            "pdo_mapping_revision_mismatch")
    def test_duplicate_or_regressed_sequence_is_rejected(self):
        self.assertEqual(validate_drive_snapshot(
            self.sample, self.contract, last_sequence=204)[1],
            "duplicate_or_regressed_sequence")
    def test_sequence_gap_is_rejected(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(sequence=206), self.contract, last_sequence=204)[1], "sequence_gap")
    def test_mode_command_must_match_expected_mode(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(mode_command=9), self.contract)[1], "mode_request_mismatch")
    def test_mode_display_must_echo_expected_mode(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(mode_display=9, actual_value_mode=9), self.contract)[1],
            "mode_display_mismatch")
    def test_actual_value_mode_must_match_displayed_mode(self):
        self.assertEqual(validate_drive_snapshot(
            make_snapshot(actual_value_mode=9), self.contract)[1], "feedback_mode_mismatch")
    def test_mode_must_be_in_reported_supported_modes(self):
        s = make_snapshot(supported_modes=frozenset({1, 6, 9}))
        self.assertEqual(validate_drive_snapshot(s, self.contract)[1], "mode_not_supported")
    def test_missing_capability_object_uses_pinned_adapter_contract(self):
        s = make_snapshot(supported_modes=None)
        self.assertEqual(validate_drive_snapshot(s, self.contract),
                         (True, "state_mode_feedback_coherent"))
    def test_status_mode_and_actual_values_must_share_pdo_cycle(self):
        s = make_snapshot(actual_cycle_id="cycle-203")
        self.assertEqual(validate_drive_snapshot(s, self.contract)[1], "pdo_cycle_mismatch")
    def test_missing_cycle_identity_is_rejected(self):
        s = make_snapshot(mode_cycle_id="")
        self.assertEqual(validate_drive_snapshot(s, self.contract)[1], "missing_cycle_identity")
    def test_requested_mode_change_without_echo_is_rejected(self):
        s = make_snapshot(mode_command=9, mode_display=8, actual_value_mode=8)
        self.assertEqual(validate_drive_snapshot(s, make_contract(expected_mode=9))[1],
                         "mode_display_mismatch")
    def test_non_enabled_state_can_be_explicitly_expected(self):
        s = make_snapshot(statusword=0x0023)
        c = make_contract(expected_state="SWITCHED_ON")
        self.assertEqual(validate_drive_snapshot(s, c),
                         (True, "state_mode_feedback_coherent"))

class MultiAxisGroupGateTests(unittest.TestCase):
    def make_group(self):
        contracts = {
            "joint_1": make_contract(axis_id="joint_1", source_id="drive-1"),
            "joint_2": make_contract(axis_id="joint_2", source_id="drive-2")}
        samples = {
            axis: make_snapshot(
                axis_id=axis, source_id=f"drive-{index}", sequence=300,
                group_cycle_id="group-cycle-300", status_cycle_id="group-cycle-300",
                mode_cycle_id="group-cycle-300", actual_cycle_id="group-cycle-300")
            for index, axis in enumerate(sorted(contracts), start=1)}
        return contracts, samples
    def test_coherent_multi_axis_group_is_accepted(self):
        c, s = self.make_group()
        self.assertEqual(validate_group(s, c,
            last_sequences={"joint_1": 299, "joint_2": 299}, common_mode=8),
            (True, "group_state_mode_feedback_coherent"))
    def test_missing_axis_invalidates_group(self):
        c, s = self.make_group()
        s.pop("joint_2")
        self.assertEqual(validate_group(s, c,
            last_sequences={"joint_1": 299, "joint_2": 299})[1],
            "axis_set_incomplete_or_unexpected")
    def test_unexpected_axis_invalidates_group(self):
        c, s = self.make_group()
        s["joint_3"] = make_snapshot(axis_id="joint_3")
        self.assertEqual(validate_group(s, c,
            last_sequences={"joint_1": 299, "joint_2": 299})[1],
            "axis_set_incomplete_or_unexpected")
    def test_different_group_cycle_ids_invalidate_group(self):
        c, s = self.make_group()
        s["joint_2"] = make_snapshot(axis_id="joint_2", source_id="drive-2",
                                      group_cycle_id="group-cycle-299")
        self.assertEqual(validate_group(s, c,
            last_sequences={"joint_1": 299, "joint_2": 299})[1], "group_cycle_mismatch")
    def test_faulted_axis_invalidates_group(self):
        c, s = self.make_group()
        s["joint_2"] = make_snapshot(axis_id="joint_2", source_id="drive-2",
            statusword=0x0008, sequence=300, group_cycle_id="group-cycle-300")
        self.assertEqual(validate_group(s, c,
            last_sequences={"joint_1": 299, "joint_2": 299})[1],
            "joint_2:drive_fault_state")
    def test_mixed_expected_modes_fail_common_group_mode(self):
        c, s = self.make_group()
        c["joint_2"] = make_contract(axis_id="joint_2", source_id="drive-2", expected_mode=9)
        s["joint_2"] = make_snapshot(axis_id="joint_2", source_id="drive-2",
            mode_command=9, mode_display=9, actual_value_mode=9, sequence=300,
            group_cycle_id="group-cycle-300", status_cycle_id="group-cycle-300",
            mode_cycle_id="group-cycle-300", actual_cycle_id="group-cycle-300")
        self.assertEqual(validate_group(s, c,
            last_sequences={"joint_1": 299, "joint_2": 299}, common_mode=8)[1],
            "group_mode_mismatch")
    def test_one_axis_mode_echo_mismatch_invalidates_group(self):
        c, s = self.make_group()
        s["joint_2"] = make_snapshot(axis_id="joint_2", source_id="drive-2",
            mode_display=9, actual_value_mode=9, sequence=300, group_cycle_id="group-cycle-300",
            status_cycle_id="group-cycle-300", mode_cycle_id="group-cycle-300",
            actual_cycle_id="group-cycle-300")
        self.assertEqual(validate_group(s, c,
            last_sequences={"joint_1": 299, "joint_2": 299})[1],
            "joint_2:mode_display_mismatch")

if __name__ == "__main__":
    unittest.main()

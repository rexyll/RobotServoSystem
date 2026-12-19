#!/usr/bin/env python3
"""Drive diagnostic event history and recovery evidence model; no hardware I/O."""
from __future__ import annotations
from dataclasses import dataclass
import unittest

VALID_SEVERITIES = {"INFO", "WARNING", "ERROR"}
VALID_KINDS = {
    "RAISED", "CLEARED", "INFO", "ACKNOWLEDGED",
    "RESET_REQUESTED", "RESET_COMPLETED",
}

@dataclass(frozen=True)
class DiagnosticEvent:
    event_id: str
    source_id: str
    device_epoch: str
    stream_sequence: int
    axis_id: int
    code_namespace: str
    code: int
    severity: str
    kind: str
    timestamp_ns: int | None = None
    clock_domain: str | None = None
    clock_epoch: str | None = None
    related_event_id: str | None = None

@dataclass(frozen=True)
class DiagnosticHistory:
    source_id: str
    device_epoch: str
    events: tuple[DiagnosticEvent, ...]
    capacity: int
    overwritten: bool = False
    history_complete: bool = True
    expected_first_sequence: int | None = None

@dataclass(frozen=True)
class ActiveCondition:
    source_id: str
    axis_id: int
    code_namespace: str
    code: int
    severity: str
    asserted_event_id: str

@dataclass(frozen=True)
class RecoveryEvidence:
    history: DiagnosticHistory
    latest_error_code: int | None
    error_register_active: bool
    drive_fault_state_active: bool
    root_cause_reviewed: bool
    reset_completed: bool
    acknowledged_event_ids: frozenset[str] = frozenset()

@dataclass(frozen=True)
class RecoveryPolicy:
    require_acknowledgement: bool = True
    blocking_warning_codes: frozenset[tuple[str, int]] = frozenset()

def validate_history(history: DiagnosticHistory) -> tuple[bool, str]:
    """Validate completeness, provenance, sequence and comparable timestamps."""
    if not history.source_id or not history.device_epoch:
        return False, "missing_history_identity"
    if isinstance(history.capacity, bool) or not isinstance(history.capacity, int) or history.capacity <= 0:
        return False, "invalid_history_capacity"
    if len(history.events) > history.capacity:
        return False, "history_exceeds_capacity"
    if history.overwritten or not history.history_complete:
        return False, "history_incomplete_or_overwritten"
    if history.expected_first_sequence is not None:
        if (isinstance(history.expected_first_sequence, bool)
                or not isinstance(history.expected_first_sequence, int)
                or history.expected_first_sequence < 0):
            return False, "invalid_expected_sequence"

    seen_ids: set[str] = set()
    previous_sequence: int | None = None
    previous_time: tuple[str, str, int] | None = None
    for index, event in enumerate(history.events):
        if not event.event_id or event.event_id in seen_ids:
            return False, "duplicate_or_missing_event_id"
        seen_ids.add(event.event_id)
        if event.source_id != history.source_id:
            return False, "source_identity_mismatch"
        if event.device_epoch != history.device_epoch:
            return False, "device_epoch_changed"
        if (isinstance(event.stream_sequence, bool)
                or not isinstance(event.stream_sequence, int)
                or event.stream_sequence < 0):
            return False, "invalid_event_sequence"
        if index == 0 and history.expected_first_sequence is not None:
            if event.stream_sequence != history.expected_first_sequence:
                return False, "event_sequence_gap"
        if previous_sequence is not None and event.stream_sequence != previous_sequence + 1:
            return False, "event_sequence_gap"
        previous_sequence = event.stream_sequence

        if isinstance(event.axis_id, bool) or not isinstance(event.axis_id, int) or event.axis_id < 0:
            return False, "invalid_axis_scope"
        if not event.code_namespace:
            return False, "missing_code_namespace"
        if isinstance(event.code, bool) or not isinstance(event.code, int) or not 0 <= event.code <= 0xFFFFFFFF:
            return False, "invalid_diagnostic_code"
        if event.severity not in VALID_SEVERITIES:
            return False, "unknown_diagnostic_severity"
        if event.kind not in VALID_KINDS:
            return False, "unknown_event_kind"
        if event.kind == "ACKNOWLEDGED" and not event.related_event_id:
            return False, "acknowledgement_missing_target"

        if event.timestamp_ns is not None:
            if (isinstance(event.timestamp_ns, bool)
                    or not isinstance(event.timestamp_ns, int)
                    or event.timestamp_ns < 0):
                return False, "invalid_event_timestamp"
            if not event.clock_domain or not event.clock_epoch:
                return False, "timestamp_clock_metadata_missing"
            if previous_time is not None:
                prev_domain, prev_epoch, prev_timestamp = previous_time
                if (event.clock_domain == prev_domain
                        and event.clock_epoch == prev_epoch
                        and event.timestamp_ns < prev_timestamp):
                    return False, "event_timestamp_regressed"
            previous_time = (event.clock_domain, event.clock_epoch, event.timestamp_ns)
    return True, "history_complete_and_ordered"

def reduce_active_conditions(history: DiagnosticHistory) -> tuple[bool, str, dict[tuple, ActiveCondition]]:
    """Reduce assertion/clear events; acknowledgements and reset requests do not clear."""
    valid, reason = validate_history(history)
    if not valid:
        return False, reason, {}
    active: dict[tuple, ActiveCondition] = {}
    for event in history.events:
        key = (event.source_id, event.axis_id, event.code_namespace, event.code)
        if event.kind == "RAISED":
            active[key] = ActiveCondition(
                event.source_id, event.axis_id, event.code_namespace,
                event.code, event.severity, event.event_id)
        elif event.kind == "CLEARED":
            if key not in active:
                return False, "clear_without_matching_active_event", {}
            del active[key]
    return True, "conditions_reduced", active

def acknowledged_targets(history: DiagnosticHistory) -> frozenset[str]:
    return frozenset(
        event.related_event_id for event in history.events
        if event.kind == "ACKNOWLEDGED" and event.related_event_id is not None
    )

def authorize_recovery(evidence: RecoveryEvidence,
                       policy: RecoveryPolicy = RecoveryPolicy()) -> tuple[bool, str]:
    """Fail closed on active faults, incomplete history, missing review or reset evidence."""
    valid, reason, active = reduce_active_conditions(evidence.history)
    if not valid:
        return False, reason
    if evidence.error_register_active:
        return False, "error_register_still_active"
    if evidence.drive_fault_state_active:
        return False, "drive_fault_state_still_active"
    blocking = [
        condition for condition in active.values()
        if condition.severity == "ERROR"
        or (condition.severity == "WARNING"
            and (condition.code_namespace, condition.code) in policy.blocking_warning_codes)
    ]
    if blocking:
        return False, "blocking_diagnostic_condition_active"
    if not evidence.root_cause_reviewed:
        return False, "root_cause_not_reviewed"
    if not evidence.reset_completed:
        return False, "fault_reset_not_completed"
    if policy.require_acknowledgement:
        targets = acknowledged_targets(evidence.history)
        required = {
            event.event_id for event in evidence.history.events
            if event.kind == "RAISED" and event.severity in {"WARNING", "ERROR"}
        }
        if not required.issubset(set(evidence.acknowledged_event_ids) | set(targets)):
            return False, "diagnostic_review_not_acknowledged"
    # latest_error_code is retained as last-event evidence; it is not a current-active bit.
    return True, "recovery_evidence_complete"

def make_event(sequence: int, **overrides) -> DiagnosticEvent:
    values = dict(
        event_id=f"evt-{sequence}", source_id="drive-1", device_epoch="boot-4",
        stream_sequence=sequence, axis_id=1, code_namespace="CIA402_EEC",
        code=0x2310, severity="ERROR", kind="RAISED",
        timestamp_ns=sequence * 1_000_000, clock_domain="DRIVE_LOCAL",
        clock_epoch="drive-clock-boot-4")
    values.update(overrides)
    return DiagnosticEvent(**values)

def make_history(events: tuple[DiagnosticEvent, ...],
                 **overrides) -> DiagnosticHistory:
    values = dict(
        source_id="drive-1", device_epoch="boot-4",
        events=events, capacity=16, overwritten=False,
        history_complete=True, expected_first_sequence=None)
    values.update(overrides)
    return DiagnosticHistory(**values)

class HistoryValidationTests(unittest.TestCase):
    def test_contiguous_history_is_accepted(self):
        h = make_history((make_event(10), make_event(11)))
        self.assertEqual(validate_history(h), (True, "history_complete_and_ordered"))

    def test_empty_complete_history_is_accepted_as_empty_evidence(self):
        self.assertEqual(validate_history(make_history(())),
                         (True, "history_complete_and_ordered"))

    def test_missing_history_identity_is_rejected(self):
        self.assertEqual(validate_history(make_history((), source_id=""))[1],
                         "missing_history_identity")

    def test_nonpositive_capacity_is_rejected(self):
        self.assertEqual(validate_history(make_history((), capacity=0))[1],
                         "invalid_history_capacity")

    def test_history_larger_than_capacity_is_rejected(self):
        events = tuple(make_event(i) for i in range(1, 4))
        self.assertEqual(validate_history(make_history(events, capacity=2))[1],
                         "history_exceeds_capacity")

    def test_overwritten_history_is_rejected(self):
        self.assertEqual(validate_history(make_history(
            (make_event(3),), overwritten=True))[1],
            "history_incomplete_or_overwritten")

    def test_explicitly_incomplete_history_is_rejected(self):
        self.assertEqual(validate_history(make_history(
            (make_event(3),), history_complete=False))[1],
            "history_incomplete_or_overwritten")

    def test_internal_event_sequence_gap_is_rejected(self):
        h = make_history((make_event(10), make_event(12)))
        self.assertEqual(validate_history(h)[1], "event_sequence_gap")

    def test_expected_first_sequence_detects_unread_gap(self):
        h = make_history((make_event(11),), expected_first_sequence=10)
        self.assertEqual(validate_history(h)[1], "event_sequence_gap")

    def test_duplicate_event_id_is_rejected(self):
        first = make_event(10)
        second = make_event(11, event_id=first.event_id)
        self.assertEqual(validate_history(make_history((first, second)))[1],
                         "duplicate_or_missing_event_id")

    def test_wrong_source_is_rejected(self):
        self.assertEqual(validate_history(make_history(
            (make_event(10, source_id="other-drive"),)))[1],
            "source_identity_mismatch")

    def test_device_epoch_change_is_rejected(self):
        self.assertEqual(validate_history(make_history(
            (make_event(10, device_epoch="boot-5"),)))[1],
            "device_epoch_changed")

    def test_timestamp_regression_in_same_clock_epoch_is_rejected(self):
        first = make_event(10, timestamp_ns=10_000)
        second = make_event(11, timestamp_ns=9_000)
        self.assertEqual(validate_history(make_history((first, second)))[1],
                         "event_timestamp_regressed")

    def test_clock_epoch_change_does_not_compare_raw_timestamps(self):
        first = make_event(10, timestamp_ns=10_000)
        second = make_event(11, timestamp_ns=1,
                            clock_epoch="new-clock-epoch")
        self.assertEqual(validate_history(make_history((first, second))),
                         (True, "history_complete_and_ordered"))

    def test_timestamp_requires_clock_domain_and_epoch(self):
        event = make_event(10, clock_epoch=None)
        self.assertEqual(validate_history(make_history((event,)))[1],
                         "timestamp_clock_metadata_missing")

    def test_unknown_code_namespace_or_severity_is_rejected(self):
        self.assertEqual(validate_history(make_history(
            (make_event(10, code_namespace=""),)))[1], "missing_code_namespace")
        self.assertEqual(validate_history(make_history(
            (make_event(10, severity="CRITICAL_UNKNOWN"),)))[1],
            "unknown_diagnostic_severity")

class ActiveConditionReductionTests(unittest.TestCase):
    def test_asserted_event_creates_active_condition(self):
        valid, reason, active = reduce_active_conditions(
            make_history((make_event(1),)))
        self.assertTrue(valid)
        self.assertEqual(len(active), 1)

    def test_matching_clear_event_removes_active_condition(self):
        raised = make_event(1)
        cleared = make_event(2, kind="CLEARED")
        self.assertEqual(reduce_active_conditions(make_history((raised, cleared))),
                         (True, "conditions_reduced", {}))

    def test_clear_without_matching_raise_is_anomaly(self):
        cleared = make_event(1, kind="CLEARED")
        self.assertEqual(reduce_active_conditions(make_history((cleared,)))[1],
                         "clear_without_matching_active_event")

    def test_acknowledgement_does_not_clear_active_condition(self):
        raised = make_event(1)
        ack = make_event(2, kind="ACKNOWLEDGED", related_event_id=raised.event_id,
                         code=0, severity="INFO")
        valid, _, active = reduce_active_conditions(make_history((raised, ack)))
        self.assertTrue(valid)
        self.assertEqual(len(active), 1)

    def test_reset_completed_event_does_not_clear_fault_without_clear_event(self):
        raised = make_event(1)
        reset = make_event(2, kind="RESET_COMPLETED", code=0, severity="INFO")
        valid, _, active = reduce_active_conditions(make_history((raised, reset)))
        self.assertTrue(valid)
        self.assertEqual(len(active), 1)

    def test_same_code_on_distinct_axes_is_distinct_condition(self):
        events = (
            make_event(1, axis_id=1),
            make_event(2, axis_id=2),
        )
        valid, _, active = reduce_active_conditions(make_history(events))
        self.assertTrue(valid)
        self.assertEqual(len(active), 2)

    def test_same_numeric_code_in_different_namespaces_is_distinct(self):
        events = (
            make_event(1, code_namespace="CIA402_EEC", code=0x06090031),
            make_event(2, code_namespace="SDO_ABORT", code=0x06090031),
        )
        valid, _, active = reduce_active_conditions(make_history(events))
        self.assertTrue(valid)
        self.assertEqual(len(active), 2)

    def test_device_scope_axis_zero_is_supported(self):
        valid, _, active = reduce_active_conditions(
            make_history((make_event(1, axis_id=0),)))
        self.assertTrue(valid)
        self.assertEqual(next(iter(active.values())).axis_id, 0)

class RecoveryAuthorizationTests(unittest.TestCase):
    def base_evidence(self, events, **overrides):
        history = make_history(tuple(events))
        values = dict(
            history=history, latest_error_code=0x2310,
            error_register_active=False, drive_fault_state_active=False,
            root_cause_reviewed=True, reset_completed=True,
            acknowledged_event_ids=frozenset(
                e.event_id for e in events if e.kind == "RAISED"))
        values.update(overrides)
        return RecoveryEvidence(**values)

    def test_cleared_and_reviewed_fault_can_be_reconciled_even_if_last_error_code_remains(self):
        events = (make_event(1), make_event(2, kind="CLEARED"))
        self.assertEqual(authorize_recovery(self.base_evidence(events)),
                         (True, "recovery_evidence_complete"))

    def test_nonzero_last_error_code_alone_does_not_mean_active_fault(self):
        events = (make_event(1), make_event(2, kind="CLEARED"))
        e = self.base_evidence(events, latest_error_code=0x4310)
        self.assertEqual(authorize_recovery(e), (True, "recovery_evidence_complete"))

    def test_active_error_blocks_recovery(self):
        self.assertEqual(authorize_recovery(self.base_evidence((make_event(1),)))[1],
                         "blocking_diagnostic_condition_active")

    def test_error_register_active_blocks_even_if_event_was_cleared(self):
        events = (make_event(1), make_event(2, kind="CLEARED"))
        e = self.base_evidence(events, error_register_active=True)
        self.assertEqual(authorize_recovery(e)[1], "error_register_still_active")

    def test_drive_fault_state_blocks_recovery(self):
        events = (make_event(1), make_event(2, kind="CLEARED"))
        e = self.base_evidence(events, drive_fault_state_active=True)
        self.assertEqual(authorize_recovery(e)[1], "drive_fault_state_still_active")

    def test_unreviewed_root_cause_blocks_recovery(self):
        events = (make_event(1), make_event(2, kind="CLEARED"))
        e = self.base_evidence(events, root_cause_reviewed=False)
        self.assertEqual(authorize_recovery(e)[1], "root_cause_not_reviewed")

    def test_missing_reset_completion_blocks_recovery(self):
        events = (make_event(1), make_event(2, kind="CLEARED"))
        e = self.base_evidence(events, reset_completed=False)
        self.assertEqual(authorize_recovery(e)[1], "fault_reset_not_completed")

    def test_missing_acknowledgement_blocks_when_policy_requires_it(self):
        events = (make_event(1), make_event(2, kind="CLEARED"))
        e = self.base_evidence(events, acknowledged_event_ids=frozenset())
        self.assertEqual(authorize_recovery(e)[1], "diagnostic_review_not_acknowledged")

    def test_acknowledgement_does_not_override_active_fault(self):
        e = self.base_evidence((make_event(1),))
        self.assertEqual(authorize_recovery(e)[1],
                         "blocking_diagnostic_condition_active")

    def test_history_overwrite_blocks_even_when_no_active_fault_is_visible(self):
        events = (make_event(1), make_event(2, kind="CLEARED"))
        h = make_history(events, overwritten=True)
        e = self.base_evidence(events, history=h)
        self.assertEqual(authorize_recovery(e)[1],
                         "history_incomplete_or_overwritten")

    def test_blocking_warning_policy_is_explicit(self):
        warning = make_event(1, severity="WARNING", code=0x2351)
        policy = RecoveryPolicy(
            require_acknowledgement=False,
            blocking_warning_codes=frozenset({("CIA402_EEC", 0x2351)}))
        e = self.base_evidence((warning,), acknowledged_event_ids=frozenset())
        self.assertEqual(authorize_recovery(e, policy)[1],
                         "blocking_diagnostic_condition_active")

    def test_nonblocking_warning_is_not_an_error_state(self):
        warning = make_event(1, severity="WARNING", code=0x2351)
        events = (warning, make_event(2, kind="CLEARED", severity="WARNING", code=0x2351))
        e = self.base_evidence(events)
        self.assertEqual(authorize_recovery(e),
                         (True, "recovery_evidence_complete"))

if __name__ == "__main__":
    unittest.main()

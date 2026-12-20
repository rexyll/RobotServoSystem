"""Deterministic gate for delayed and out-of-sequence feedback measurements.

The module classifies timestamp ordering, retained-history eligibility and
absolute residual consistency. It does not implement a Kalman update, retrodict
a state, replay controls, or issue control commands.
"""
from dataclasses import dataclass
import math
from typing import Tuple


@dataclass(frozen=True)
class StateHistoryEntry:
    timestamp_ns: int
    predicted_position: float
    predicted_position_error_bound: float


@dataclass(frozen=True)
class DelayedMeasurementDecision:
    accepted: bool
    status: str
    reason: str
    source_id: str
    sequence_number: int
    measurement_timestamp_ns: int
    arrival_timestamp_ns: int
    estimator_timestamp_ns: int
    measurement_age_ns: int
    out_of_sequence_lag_ns: int
    residual: float
    absolute_residual: float
    prediction_error_bound: float
    measurement_error_bound: float
    combined_uncertainty_bound: float
    applied_residual_gate: float
    history_index: int
    replay_required: bool
    state_correction_applied: bool
    packet_key: Tuple[str, int]


def _valid_nonnegative_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _finite_real(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _decision(
    accepted,
    status,
    reason,
    source_id="",
    sequence_number=0,
    measurement_timestamp_ns=0,
    arrival_timestamp_ns=0,
    estimator_timestamp_ns=0,
    measurement_age_ns=0,
    out_of_sequence_lag_ns=0,
    residual=0.0,
    absolute_residual=0.0,
    prediction_error_bound=0.0,
    measurement_error_bound=0.0,
    combined_uncertainty_bound=0.0,
    applied_residual_gate=0.0,
    history_index=-1,
    replay_required=False,
):
    return DelayedMeasurementDecision(
        accepted,
        status,
        reason,
        source_id,
        sequence_number,
        measurement_timestamp_ns,
        arrival_timestamp_ns,
        estimator_timestamp_ns,
        measurement_age_ns,
        out_of_sequence_lag_ns,
        residual,
        absolute_residual,
        prediction_error_bound,
        measurement_error_bound,
        combined_uncertainty_bound,
        applied_residual_gate,
        history_index,
        replay_required,
        False,
        (source_id, sequence_number),
    )


def assess_delayed_measurement(
    source_id,
    sequence_number,
    measurement_timestamp_ns,
    arrival_timestamp_ns,
    estimator_timestamp_ns,
    measured_position,
    measurement_error_bound,
    history,
    max_history_age_ns,
    max_absolute_residual_gate,
    seen_packet_keys=(),
):
    """Decide whether a timestamped measurement is safe to pass to an estimator.

    All timestamps must already share the reference clock established by the
    upstream time-alignment stage. arrival_timestamp_ns describes delivery;
    measurement_timestamp_ns describes the physical measurement event;
    estimator_timestamp_ns describes the newest state represented by history.

    The history must contain an exact checkpoint for the measurement epoch and
    end exactly at estimator_timestamp_ns. Interpolation is intentionally not
    inferred. Residual acceptance uses a deterministic absolute bound:
      gate = min(prediction_error_bound + measurement_error_bound,
                 max_absolute_residual_gate)

    An accepted OOSM is only marked replay_required=True; this function does
    not perform filter-specific state correction or forward replay. The caller
    must use the correct historical process inputs and chronological event log.
    """
    if not isinstance(source_id, str) or not source_id.strip():
        return _decision(False, "INDETERMINATE", "invalid_source_id")
    if not _valid_nonnegative_int(sequence_number):
        return _decision(False, "INDETERMINATE", "invalid_sequence_number", source_id)
    for value, reason in (
        (measurement_timestamp_ns, "invalid_measurement_timestamp"),
        (arrival_timestamp_ns, "invalid_arrival_timestamp"),
        (estimator_timestamp_ns, "invalid_estimator_timestamp"),
        (max_history_age_ns, "invalid_max_history_age"),
    ):
        if not _valid_nonnegative_int(value):
            return _decision(False, "INDETERMINATE", reason, source_id, sequence_number)
    if not _finite_real(measured_position):
        return _decision(False, "INDETERMINATE", "invalid_measured_position",
                         source_id, sequence_number)
    if not _finite_real(measurement_error_bound) or measurement_error_bound < 0:
        return _decision(False, "INDETERMINATE", "invalid_measurement_error_bound",
                         source_id, sequence_number)
    if not _finite_real(max_absolute_residual_gate) or max_absolute_residual_gate < 0:
        return _decision(False, "INDETERMINATE", "invalid_max_absolute_residual_gate",
                         source_id, sequence_number)
    if measurement_timestamp_ns > arrival_timestamp_ns:
        return _decision(
            False, "INDETERMINATE", "measurement_timestamp_after_arrival",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns,
        )
    if not isinstance(seen_packet_keys, (tuple, list, set, frozenset)):
        return _decision(
            False, "INDETERMINATE", "invalid_seen_packet_keys",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns,
        )
    for key in seen_packet_keys:
        if (not isinstance(key, tuple) or len(key) != 2
                or not isinstance(key[0], str)
                or not _valid_nonnegative_int(key[1])):
            return _decision(
                False, "INDETERMINATE", "invalid_seen_packet_key",
                source_id, sequence_number, measurement_timestamp_ns,
                arrival_timestamp_ns, estimator_timestamp_ns,
            )
    if (source_id, sequence_number) in seen_packet_keys:
        return _decision(
            False, "REJECT_DUPLICATE", "duplicate_source_sequence",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns,
        )
    if not isinstance(history, (tuple, list)) or not history:
        return _decision(
            False, "INDETERMINATE", "invalid_or_empty_state_history",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns,
        )

    previous_timestamp = -1
    for entry in history:
        if not isinstance(entry, StateHistoryEntry):
            return _decision(
                False, "INDETERMINATE", "invalid_state_history_entry_type",
                source_id, sequence_number, measurement_timestamp_ns,
                arrival_timestamp_ns, estimator_timestamp_ns,
            )
        if not _valid_nonnegative_int(entry.timestamp_ns):
            return _decision(
                False, "INDETERMINATE", "invalid_history_timestamp",
                source_id, sequence_number, measurement_timestamp_ns,
                arrival_timestamp_ns, estimator_timestamp_ns,
            )
        if entry.timestamp_ns <= previous_timestamp:
            return _decision(
                False, "INDETERMINATE", "history_timestamps_not_strictly_increasing",
                source_id, sequence_number, measurement_timestamp_ns,
                arrival_timestamp_ns, estimator_timestamp_ns,
            )
        if entry.timestamp_ns > estimator_timestamp_ns:
            return _decision(
                False, "INDETERMINATE", "history_contains_future_state",
                source_id, sequence_number, measurement_timestamp_ns,
                arrival_timestamp_ns, estimator_timestamp_ns,
            )
        if not _finite_real(entry.predicted_position):
            return _decision(
                False, "INDETERMINATE", "invalid_history_predicted_position",
                source_id, sequence_number, measurement_timestamp_ns,
                arrival_timestamp_ns, estimator_timestamp_ns,
            )
        if (not _finite_real(entry.predicted_position_error_bound)
                or entry.predicted_position_error_bound < 0):
            return _decision(
                False, "INDETERMINATE", "invalid_history_prediction_error_bound",
                source_id, sequence_number, measurement_timestamp_ns,
                arrival_timestamp_ns, estimator_timestamp_ns,
            )
        previous_timestamp = entry.timestamp_ns

    if history[-1].timestamp_ns != estimator_timestamp_ns:
        return _decision(
            False, "INDETERMINATE", "history_does_not_end_at_estimator_time",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns,
        )

    measurement_age = arrival_timestamp_ns - measurement_timestamp_ns
    lag = estimator_timestamp_ns - measurement_timestamp_ns
    if measurement_timestamp_ns > estimator_timestamp_ns:
        return _decision(
            False, "WAIT_FOR_ESTIMATOR_TIME", "measurement_epoch_is_ahead_of_estimator",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns, measurement_age, 0,
        )

    oldest_timestamp = history[0].timestamp_ns
    if measurement_timestamp_ns < oldest_timestamp or lag > max_history_age_ns:
        return _decision(
            False, "REJECT_OUTSIDE_HISTORY", "measurement_epoch_outside_retained_history",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns, measurement_age, lag,
        )

    history_index = -1
    historical_entry = None
    for index, entry in enumerate(history):
        if entry.timestamp_ns == measurement_timestamp_ns:
            history_index = index
            historical_entry = entry
            break
    if historical_entry is None:
        return _decision(
            False, "INDETERMINATE", "measurement_epoch_not_in_history",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns, measurement_age, lag,
        )

    residual = float(measured_position) - float(historical_entry.predicted_position)
    absolute_residual = abs(residual)
    prediction_bound = float(historical_entry.predicted_position_error_bound)
    measurement_bound = float(measurement_error_bound)
    combined_bound = prediction_bound + measurement_bound
    gate = min(combined_bound, float(max_absolute_residual_gate))
    if absolute_residual > gate:
        return _decision(
            False, "REJECT_RESIDUAL_GATE", "absolute_residual_exceeds_declared_gate",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns, measurement_age, lag,
            residual, absolute_residual, prediction_bound, measurement_bound,
            combined_bound, gate, history_index,
        )

    if lag == 0:
        return _decision(
            True, "ACCEPT_IN_SEQUENCE", "measurement_matches_current_estimator_epoch",
            source_id, sequence_number, measurement_timestamp_ns,
            arrival_timestamp_ns, estimator_timestamp_ns, measurement_age, lag,
            residual, absolute_residual, prediction_bound, measurement_bound,
            combined_bound, gate, history_index,
        )

    return _decision(
        True, "ACCEPT_FOR_RETRO_REPLAY", "historical_measurement_passed_residual_gate",
        source_id, sequence_number, measurement_timestamp_ns,
        arrival_timestamp_ns, estimator_timestamp_ns, measurement_age, lag,
        residual, absolute_residual, prediction_bound, measurement_bound,
        combined_bound, gate, history_index, replay_required=True,
    )

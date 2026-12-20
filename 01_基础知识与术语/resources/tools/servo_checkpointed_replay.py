"""Checkpointed incremental replay for delayed alpha-beta measurements."""
from dataclasses import dataclass
import hashlib
import json
import math

from servo_chronological_replay import MeasurementEvent, ReplayStep

MODEL_ID = "scalar-alpha-beta-cv-v1"
_PREFIX_SEED = b"servo-replay-prefix-v1"


@dataclass(frozen=True)
class ReplayCheckpoint:
    event_count: int
    timestamp_ns: int
    position: float
    velocity: float
    prefix_digest: str
    state_digest: str
    model_id: str
    alpha: float
    beta: float
    initial_timestamp_ns: int
    initial_position: float
    initial_velocity: float


@dataclass(frozen=True)
class CheckpointBuildResult:
    accepted: bool
    status: str
    reason: str
    checkpoint_interval_count: int
    processed_event_count: int
    checkpoints: tuple


@dataclass(frozen=True)
class CheckpointedReplayAssessment:
    accepted: bool
    status: str
    reason: str
    is_out_of_sequence: bool
    current_timestamp_ns: int
    checkpoint_interval_count: int
    checkpoint_count: int
    selected_checkpoint_event_count: int
    replay_from_timestamp_ns: int
    reprocessed_event_count: int
    affected_suffix_event_count: int
    pre_insert_replayed_event_count: int
    final_position: float
    final_velocity: float
    processing_order: tuple
    replay_steps: tuple
    checkpoint_prefix_validated: bool
    state_estimate_recomputed: bool


def _valid_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _valid_gain(value):
    return _finite(value) and 0.0 <= value <= 1.0


def _invalid_build(reason, interval=0):
    return CheckpointBuildResult(False, "INDETERMINATE", reason, interval, 0, ())


def _invalid_replay(reason, current=0, interval=0, count=0):
    return CheckpointedReplayAssessment(
        False, "INDETERMINATE", reason, False, current, interval, count,
        0, 0, 0, 0, 0, 0.0, 0.0, (), (), False, False
    )


def _valid_event(event, initial_timestamp_ns):
    return (
        isinstance(event, MeasurementEvent)
        and _valid_int(event.measurement_timestamp_ns)
        and _valid_int(event.arrival_timestamp_ns)
        and isinstance(event.source_id, str)
        and bool(event.source_id.strip())
        and _valid_int(event.sequence_number)
        and _finite(event.measured_position)
        and event.measurement_timestamp_ns > initial_timestamp_ns
        and event.measurement_timestamp_ns <= event.arrival_timestamp_ns
    )


def _event_payload(event):
    return {
        "measurement_timestamp_ns": event.measurement_timestamp_ns,
        "arrival_timestamp_ns": event.arrival_timestamp_ns,
        "source_id": event.source_id,
        "sequence_number": event.sequence_number,
        "measured_position_hex": float(event.measured_position).hex(),
    }


def _prefix_digests(events):
    digest = hashlib.sha256(_PREFIX_SEED)
    result = [digest.hexdigest()]
    for event in events:
        encoded = json.dumps(
            _event_payload(event), sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
        result.append(digest.hexdigest())
    return result


def _state_digest(checkpoint):
    payload = {
        "model_id": checkpoint.model_id,
        "event_count": checkpoint.event_count,
        "timestamp_ns": checkpoint.timestamp_ns,
        "position": float(checkpoint.position).hex(),
        "velocity": float(checkpoint.velocity).hex(),
        "prefix_digest": checkpoint.prefix_digest,
        "alpha": float(checkpoint.alpha).hex(),
        "beta": float(checkpoint.beta).hex(),
        "initial_timestamp_ns": checkpoint.initial_timestamp_ns,
        "initial_position": float(checkpoint.initial_position).hex(),
        "initial_velocity": float(checkpoint.initial_velocity).hex(),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _make_checkpoint(count, timestamp, position, velocity, prefix_digest,
                     alpha, beta, initial_timestamp, initial_position, initial_velocity):
    item = ReplayCheckpoint(
        count, timestamp, position, velocity, prefix_digest, "", MODEL_ID,
        alpha, beta, initial_timestamp, initial_position, initial_velocity
    )
    return ReplayCheckpoint(
        item.event_count, item.timestamp_ns, item.position, item.velocity,
        item.prefix_digest, _state_digest(item), item.model_id, item.alpha,
        item.beta, item.initial_timestamp_ns, item.initial_position, item.initial_velocity
    )


def _advance(position, velocity, previous_timestamp_ns, event, alpha, beta):
    delta_ns = event.measurement_timestamp_ns - previous_timestamp_ns
    if delta_ns <= 0:
        raise ValueError("non_positive_replay_interval")
    dt = delta_ns / 1_000_000_000.0
    predicted_position = position + velocity * dt
    predicted_velocity = velocity
    residual = float(event.measured_position) - predicted_position
    corrected_position = predicted_position + alpha * residual
    corrected_velocity = predicted_velocity + beta * residual / dt
    values = (predicted_position, residual, corrected_position, corrected_velocity)
    if not all(math.isfinite(value) for value in values):
        raise OverflowError("replay_arithmetic_overflow")
    step = ReplayStep(
        event.source_id, event.sequence_number, event.measurement_timestamp_ns,
        delta_ns, predicted_position, predicted_velocity, residual,
        corrected_position, corrected_velocity
    )
    return corrected_position, corrected_velocity, event.measurement_timestamp_ns, step


def build_replay_checkpoints(initial_timestamp_ns, initial_position, initial_velocity,
                             prior_events, alpha, beta, checkpoint_interval_count):
    """Build baseline, periodic, and final snapshots from an ordered event log."""
    if not _valid_int(initial_timestamp_ns):
        return _invalid_build("invalid_initial_timestamp", checkpoint_interval_count)
    if not _finite(initial_position):
        return _invalid_build("invalid_initial_position", checkpoint_interval_count)
    if not _finite(initial_velocity):
        return _invalid_build("invalid_initial_velocity", checkpoint_interval_count)
    if not _valid_gain(alpha):
        return _invalid_build("invalid_alpha_gain", checkpoint_interval_count)
    if not _valid_gain(beta):
        return _invalid_build("invalid_beta_gain", checkpoint_interval_count)
    if not _valid_int(checkpoint_interval_count) or checkpoint_interval_count == 0:
        return _invalid_build("invalid_checkpoint_interval_count", checkpoint_interval_count)
    if not isinstance(prior_events, (tuple, list)):
        return _invalid_build("invalid_prior_events", checkpoint_interval_count)

    seen_keys, seen_times = set(), set()
    previous = initial_timestamp_ns
    for event in prior_events:
        if not _valid_event(event, initial_timestamp_ns):
            return _invalid_build("invalid_prior_event", checkpoint_interval_count)
        if event.measurement_timestamp_ns <= previous:
            return _invalid_build("prior_events_not_strictly_chronological", checkpoint_interval_count)
        key = (event.source_id, event.sequence_number)
        if key in seen_keys:
            return _invalid_build("duplicate_source_sequence", checkpoint_interval_count)
        if event.measurement_timestamp_ns in seen_times:
            return _invalid_build("duplicate_measurement_epoch", checkpoint_interval_count)
        seen_keys.add(key)
        seen_times.add(event.measurement_timestamp_ns)
        previous = event.measurement_timestamp_ns

    digests = _prefix_digests(prior_events)
    position, velocity, timestamp = float(initial_position), float(initial_velocity), initial_timestamp_ns
    snapshots = [_make_checkpoint(
        0, timestamp, position, velocity, digests[0], float(alpha), float(beta),
        initial_timestamp_ns, float(initial_position), float(initial_velocity)
    )]
    for count, event in enumerate(prior_events, start=1):
        try:
            position, velocity, timestamp, _ = _advance(
                position, velocity, timestamp, event, float(alpha), float(beta)
            )
        except (ValueError, OverflowError) as exc:
            return _invalid_build(str(exc), checkpoint_interval_count)
        if count % checkpoint_interval_count == 0:
            snapshots.append(_make_checkpoint(
                count, timestamp, position, velocity, digests[count], float(alpha), float(beta),
                initial_timestamp_ns, float(initial_position), float(initial_velocity)
            ))
    if prior_events and snapshots[-1].event_count != len(prior_events):
        snapshots.append(_make_checkpoint(
            len(prior_events), timestamp, position, velocity, digests[-1],
            float(alpha), float(beta), initial_timestamp_ns,
            float(initial_position), float(initial_velocity)
        ))
    return CheckpointBuildResult(
        True, "CHECKPOINTS_BUILT", "baseline_and_periodic_checkpoints_built",
        checkpoint_interval_count, len(prior_events), tuple(snapshots)
    )


def replay_with_checkpoints(initial_timestamp_ns, initial_position, initial_velocity,
                            current_timestamp_ns, prior_events, new_event, checkpoints,
                            alpha, beta, max_history_age_ns, max_replay_event_count,
                            checkpoint_interval_count):
    """Replay only the suffix after the latest checkpoint preceding the insertion."""
    for value, reason in (
        (initial_timestamp_ns, "invalid_initial_timestamp"),
        (current_timestamp_ns, "invalid_current_timestamp"),
        (max_history_age_ns, "invalid_max_history_age"),
    ):
        if not _valid_int(value):
            return _invalid_replay(reason, current_timestamp_ns, checkpoint_interval_count)
    if current_timestamp_ns < initial_timestamp_ns:
        return _invalid_replay("current_time_before_initial_state", current_timestamp_ns, checkpoint_interval_count)
    if not _finite(initial_position):
        return _invalid_replay("invalid_initial_position", current_timestamp_ns, checkpoint_interval_count)
    if not _finite(initial_velocity):
        return _invalid_replay("invalid_initial_velocity", current_timestamp_ns, checkpoint_interval_count)
    if not _valid_gain(alpha):
        return _invalid_replay("invalid_alpha_gain", current_timestamp_ns, checkpoint_interval_count)
    if not _valid_gain(beta):
        return _invalid_replay("invalid_beta_gain", current_timestamp_ns, checkpoint_interval_count)
    if not _valid_int(checkpoint_interval_count) or checkpoint_interval_count == 0:
        return _invalid_replay("invalid_checkpoint_interval_count", current_timestamp_ns, checkpoint_interval_count)
    if not _valid_int(max_replay_event_count) or max_replay_event_count == 0:
        return _invalid_replay("invalid_max_replay_event_count", current_timestamp_ns, checkpoint_interval_count)
    if not isinstance(prior_events, (tuple, list)):
        return _invalid_replay("invalid_prior_events", current_timestamp_ns, checkpoint_interval_count)
    if not isinstance(new_event, MeasurementEvent):
        return _invalid_replay("invalid_new_event_type", current_timestamp_ns, checkpoint_interval_count)
    if not isinstance(checkpoints, (tuple, list)) or not checkpoints:
        return _invalid_replay("invalid_or_empty_checkpoints", current_timestamp_ns, checkpoint_interval_count)

    seen_keys, seen_times = set(), set()
    previous, max_prior_arrival = initial_timestamp_ns, -1
    for event in prior_events:
        if not _valid_event(event, initial_timestamp_ns):
            return _invalid_replay("invalid_prior_event", current_timestamp_ns, checkpoint_interval_count)
        if event.measurement_timestamp_ns <= previous:
            return _invalid_replay("prior_events_not_strictly_chronological", current_timestamp_ns, checkpoint_interval_count)
        key = (event.source_id, event.sequence_number)
        if key in seen_keys:
            return _invalid_replay("duplicate_source_sequence", current_timestamp_ns, checkpoint_interval_count)
        if event.measurement_timestamp_ns in seen_times:
            return _invalid_replay("duplicate_measurement_epoch", current_timestamp_ns, checkpoint_interval_count)
        seen_keys.add(key)
        seen_times.add(event.measurement_timestamp_ns)
        previous = event.measurement_timestamp_ns
        max_prior_arrival = max(max_prior_arrival, event.arrival_timestamp_ns)

    if not _valid_event(new_event, initial_timestamp_ns):
        return _invalid_replay("invalid_new_event", current_timestamp_ns, checkpoint_interval_count)
    if (new_event.source_id, new_event.sequence_number) in seen_keys:
        return _invalid_replay("duplicate_source_sequence", current_timestamp_ns, checkpoint_interval_count)
    if new_event.measurement_timestamp_ns in seen_times:
        return _invalid_replay("duplicate_measurement_epoch", current_timestamp_ns, checkpoint_interval_count)
    if new_event.arrival_timestamp_ns < max_prior_arrival:
        return _invalid_replay("new_event_is_not_latest_arrival", current_timestamp_ns, checkpoint_interval_count)

    events = list(prior_events) + [new_event]
    if any(e.arrival_timestamp_ns > current_timestamp_ns or
           e.measurement_timestamp_ns > current_timestamp_ns for e in events):
        return CheckpointedReplayAssessment(
            False, "WAIT_FOR_CURRENT_TIME", "event_after_current_estimator_time",
            False, current_timestamp_ns, checkpoint_interval_count, len(checkpoints),
            0, 0, 0, 0, 0, 0.0, 0.0, (), (), False, False
        )
    if current_timestamp_ns - new_event.measurement_timestamp_ns > max_history_age_ns:
        return CheckpointedReplayAssessment(
            False, "REJECT_HISTORY_WINDOW", "new_measurement_exceeds_history_age",
            False, current_timestamp_ns, checkpoint_interval_count, len(checkpoints),
            0, 0, 0, 0, 0, 0.0, 0.0, (), (), False, False
        )

    chronological = sorted(events, key=lambda e: e.measurement_timestamp_ns)
    key = (new_event.source_id, new_event.sequence_number)
    inserted_index = next(i for i, e in enumerate(chronological)
                          if (e.source_id, e.sequence_number) == key)
    is_oosm = inserted_index < len(prior_events)
    digests = _prefix_digests(prior_events)

    validated, last_count = [], -1
    for cp in checkpoints:
        if not isinstance(cp, ReplayCheckpoint):
            return _invalid_replay("invalid_checkpoint_type", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        count = cp.event_count
        if not _valid_int(count) or count > len(prior_events):
            return _invalid_replay("invalid_checkpoint_event_count", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        if count <= last_count:
            return _invalid_replay("checkpoints_not_strictly_increasing", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        if count and count != len(prior_events) and count % checkpoint_interval_count:
            return _invalid_replay("checkpoint_interval_mismatch", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        expected_time = initial_timestamp_ns if count == 0 else prior_events[count - 1].measurement_timestamp_ns
        if cp.timestamp_ns != expected_time:
            return _invalid_replay("checkpoint_timestamp_mismatch", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        if cp.prefix_digest != digests[count]:
            return _invalid_replay("checkpoint_prefix_digest_mismatch", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        if cp.model_id != MODEL_ID:
            return _invalid_replay("checkpoint_model_mismatch", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        if cp.alpha != float(alpha) or cp.beta != float(beta):
            return _invalid_replay("checkpoint_gain_mismatch", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        if (cp.initial_timestamp_ns != initial_timestamp_ns or
            cp.initial_position != float(initial_position) or
            cp.initial_velocity != float(initial_velocity)):
            return _invalid_replay("checkpoint_baseline_mismatch", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        if not _finite(cp.position) or not _finite(cp.velocity):
            return _invalid_replay("invalid_checkpoint_state", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        if cp.state_digest != _state_digest(cp):
            return _invalid_replay("checkpoint_state_digest_mismatch", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
        validated.append(cp)
        last_count = count

    if not validated or validated[0].event_count != 0:
        return _invalid_replay("baseline_checkpoint_missing", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
    candidates = [cp for cp in validated if cp.event_count <= inserted_index]
    if not candidates:
        return _invalid_replay("no_checkpoint_before_inserted_event", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))
    selected = candidates[-1]
    suffix = chronological[selected.event_count:]
    if len(suffix) > max_replay_event_count:
        return CheckpointedReplayAssessment(
            False, "REJECT_REPLAY_BUDGET", "reprocessed_suffix_exceeds_budget",
            is_oosm, current_timestamp_ns, checkpoint_interval_count, len(checkpoints),
            selected.event_count, selected.timestamp_ns, len(suffix),
            len(chronological) - inserted_index, inserted_index - selected.event_count,
            0.0, 0.0, (), (), True, False
        )

    position, velocity, timestamp, steps = selected.position, selected.velocity, selected.timestamp_ns, []
    try:
        for event in suffix:
            position, velocity, timestamp, step = _advance(
                position, velocity, timestamp, event, float(alpha), float(beta)
            )
            steps.append(step)
    except (ValueError, OverflowError) as exc:
        return _invalid_replay(str(exc), current_timestamp_ns, checkpoint_interval_count, len(checkpoints))

    final_dt = (current_timestamp_ns - timestamp) / 1_000_000_000.0
    final_position = position + velocity * final_dt
    if not math.isfinite(final_position) or not math.isfinite(velocity):
        return _invalid_replay("final_state_arithmetic_overflow", current_timestamp_ns, checkpoint_interval_count, len(checkpoints))

    return CheckpointedReplayAssessment(
        True, "REPLAY_COMPLETED", "checkpointed_chronological_replay_completed",
        is_oosm, current_timestamp_ns, checkpoint_interval_count, len(checkpoints),
        selected.event_count, selected.timestamp_ns, len(suffix),
        len(chronological) - inserted_index, inserted_index - selected.event_count,
        final_position, velocity,
        tuple((e.source_id, e.sequence_number) for e in chronological),
        tuple(steps), True, True
    )

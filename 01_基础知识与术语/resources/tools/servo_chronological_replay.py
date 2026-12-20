"""Deterministic chronological replay for delayed position measurements.

This reference implementation uses a scalar fixed-gain alpha-beta observer.
It replays accepted synthetic measurements in measurement-time order from a
declared baseline state. It is not a Kalman filter or a production controller.
"""
from dataclasses import dataclass
import math
from typing import Tuple


@dataclass(frozen=True)
class MeasurementEvent:
    measurement_timestamp_ns: int
    arrival_timestamp_ns: int
    source_id: str
    sequence_number: int
    measured_position: float


@dataclass(frozen=True)
class ReplayStep:
    source_id: str
    sequence_number: int
    measurement_timestamp_ns: int
    delta_ns: int
    predicted_position: float
    predicted_velocity: float
    residual: float
    corrected_position: float
    corrected_velocity: float


@dataclass(frozen=True)
class ReplayAssessment:
    accepted: bool
    status: str
    reason: str
    is_out_of_sequence: bool
    initial_timestamp_ns: int
    current_timestamp_ns: int
    replay_from_timestamp_ns: int
    total_reprocessed_event_count: int
    affected_suffix_event_count: int
    final_position: float
    final_velocity: float
    processing_order: Tuple[Tuple[str, int], ...]
    replay_steps: Tuple[ReplayStep, ...]
    state_estimate_recomputed: bool


def _valid_nonnegative_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _finite_real(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _invalid(reason, initial_timestamp_ns=0, current_timestamp_ns=0):
    return ReplayAssessment(
        False, "INDETERMINATE", reason, False,
        initial_timestamp_ns, current_timestamp_ns, 0,
        0, 0, 0.0, 0.0, (), (), False,
    )


def replay_delayed_measurements(
    initial_timestamp_ns,
    initial_position,
    initial_velocity,
    current_timestamp_ns,
    prior_events,
    new_event,
    alpha,
    beta,
    max_history_age_ns,
    max_replay_event_count,
):
    """Recompute the scalar state after inserting a newly arrived measurement.

    prior_events are previously accepted measurements; new_event is the packet
    that has just arrived. All times share one reference clock. The new event
    must have an arrival timestamp no earlier than any prior event arrival.

    All events are sorted by physical measurement timestamp, not arrival time.
    Equal measurement timestamps are rejected because this scalar example has
    no same-epoch multi-sensor fusion rule.

    Between measurements, the state follows a constant-velocity model:
      q_pred = q_prev + v_prev * dt
      v_pred = v_prev
      residual = z - q_pred
      q_corr = q_pred + alpha * residual
      v_corr = v_pred + beta * residual / dt

    This is a fixed-gain alpha-beta observer with dt in seconds. The gains are
    constrained to [0,1] as this implementation's declared convention. That
    range is not a general stability proof. The caller must tune gains for the
    intended sampling interval and motion/noise characteristics.

    The complete retained event window is reprocessed from the baseline state.
    max_replay_event_count bounds that full recomputation workload. The result
    is an offline state estimate at current_timestamp_ns; it does not write a
    drive/controller state or generate a command.
    """
    for value, reason in (
        (initial_timestamp_ns, "invalid_initial_timestamp"),
        (current_timestamp_ns, "invalid_current_timestamp"),
        (max_history_age_ns, "invalid_max_history_age"),
    ):
        if not _valid_nonnegative_int(value):
            return _invalid(reason)
    if not _valid_nonnegative_int(max_replay_event_count) or max_replay_event_count == 0:
        return _invalid("invalid_max_replay_event_count")
    if current_timestamp_ns < initial_timestamp_ns:
        return _invalid("current_time_before_initial_state", initial_timestamp_ns, current_timestamp_ns)
    if not _finite_real(initial_position):
        return _invalid("invalid_initial_position", initial_timestamp_ns, current_timestamp_ns)
    if not _finite_real(initial_velocity):
        return _invalid("invalid_initial_velocity", initial_timestamp_ns, current_timestamp_ns)
    if not _finite_real(alpha) or not 0.0 <= alpha <= 1.0:
        return _invalid("invalid_alpha_gain", initial_timestamp_ns, current_timestamp_ns)
    if not _finite_real(beta) or not 0.0 <= beta <= 1.0:
        return _invalid("invalid_beta_gain", initial_timestamp_ns, current_timestamp_ns)
    if not isinstance(prior_events, (tuple, list)):
        return _invalid("invalid_prior_events", initial_timestamp_ns, current_timestamp_ns)
    if not isinstance(new_event, MeasurementEvent):
        return _invalid("invalid_new_event_type", initial_timestamp_ns, current_timestamp_ns)

    events = list(prior_events) + [new_event]
    seen_keys = set()
    seen_timestamps = set()
    max_prior_arrival = -1
    max_prior_measurement = -1

    for index, event in enumerate(events):
        if not isinstance(event, MeasurementEvent):
            return _invalid("invalid_measurement_event_type", initial_timestamp_ns, current_timestamp_ns)
        if not _valid_nonnegative_int(event.measurement_timestamp_ns):
            return _invalid("invalid_measurement_timestamp", initial_timestamp_ns, current_timestamp_ns)
        if not _valid_nonnegative_int(event.arrival_timestamp_ns):
            return _invalid("invalid_arrival_timestamp", initial_timestamp_ns, current_timestamp_ns)
        if not isinstance(event.source_id, str) or not event.source_id.strip():
            return _invalid("invalid_event_source_id", initial_timestamp_ns, current_timestamp_ns)
        if not _valid_nonnegative_int(event.sequence_number):
            return _invalid("invalid_event_sequence_number", initial_timestamp_ns, current_timestamp_ns)
        if not _finite_real(event.measured_position):
            return _invalid("invalid_event_position", initial_timestamp_ns, current_timestamp_ns)
        if event.measurement_timestamp_ns <= initial_timestamp_ns:
            return _invalid("measurement_not_after_initial_state", initial_timestamp_ns, current_timestamp_ns)
        if event.measurement_timestamp_ns > event.arrival_timestamp_ns:
            return _invalid("measurement_time_after_arrival", initial_timestamp_ns, current_timestamp_ns)

        key = (event.source_id, event.sequence_number)
        if key in seen_keys:
            return _invalid("duplicate_source_sequence", initial_timestamp_ns, current_timestamp_ns)
        seen_keys.add(key)
        if event.measurement_timestamp_ns in seen_timestamps:
            return _invalid("duplicate_measurement_epoch", initial_timestamp_ns, current_timestamp_ns)
        seen_timestamps.add(event.measurement_timestamp_ns)

        if index < len(prior_events):
            max_prior_arrival = max(max_prior_arrival, event.arrival_timestamp_ns)
            max_prior_measurement = max(max_prior_measurement, event.measurement_timestamp_ns)

    if new_event.arrival_timestamp_ns < max_prior_arrival:
        return _invalid("new_event_is_not_latest_arrival", initial_timestamp_ns, current_timestamp_ns)

    if any(event.arrival_timestamp_ns > current_timestamp_ns for event in events):
        return ReplayAssessment(
            False, "WAIT_FOR_CURRENT_TIME", "event_arrival_after_current_estimator_time",
            False, initial_timestamp_ns, current_timestamp_ns, 0,
            0, 0, 0.0, 0.0, (), (), False,
        )
    if any(event.measurement_timestamp_ns > current_timestamp_ns for event in events):
        return ReplayAssessment(
            False, "WAIT_FOR_CURRENT_TIME", "measurement_epoch_after_current_estimator_time",
            False, initial_timestamp_ns, current_timestamp_ns, 0,
            0, 0, 0.0, 0.0, (), (), False,
        )

    age = current_timestamp_ns - new_event.measurement_timestamp_ns
    if age > max_history_age_ns:
        return ReplayAssessment(
            False, "REJECT_HISTORY_WINDOW", "new_measurement_exceeds_history_age",
            False, initial_timestamp_ns, current_timestamp_ns, 0,
            0, 0, 0.0, 0.0, (), (), False,
        )

    is_oosm = (
        max_prior_measurement >= 0
        and new_event.measurement_timestamp_ns < max_prior_measurement
    )
    chronological = sorted(events, key=lambda item: item.measurement_timestamp_ns)
    if len(chronological) > max_replay_event_count:
        return ReplayAssessment(
            False, "REJECT_REPLAY_BUDGET", "event_count_exceeds_replay_budget",
            is_oosm, initial_timestamp_ns, current_timestamp_ns,
            new_event.measurement_timestamp_ns, len(chronological),
            0, 0.0, 0.0, (), (), False,
        )

    inserted_index = next(
        index for index, event in enumerate(chronological)
        if event.source_id == new_event.source_id
        and event.sequence_number == new_event.sequence_number
    )
    affected_suffix = len(chronological) - inserted_index
    position = float(initial_position)
    velocity = float(initial_velocity)
    previous_timestamp = initial_timestamp_ns
    steps = []

    for event in chronological:
        delta_ns = event.measurement_timestamp_ns - previous_timestamp
        if delta_ns <= 0:
            return _invalid("non_positive_replay_interval", initial_timestamp_ns, current_timestamp_ns)
        delta_s = delta_ns / 1_000_000_000.0
        predicted_position = position + velocity * delta_s
        predicted_velocity = velocity
        residual = float(event.measured_position) - predicted_position
        corrected_position = predicted_position + float(alpha) * residual
        corrected_velocity = predicted_velocity + float(beta) * residual / delta_s
        if not all(math.isfinite(value) for value in (
            predicted_position, predicted_velocity, residual,
            corrected_position, corrected_velocity,
        )):
            return _invalid("replay_arithmetic_overflow", initial_timestamp_ns, current_timestamp_ns)
        steps.append(ReplayStep(
            event.source_id,
            event.sequence_number,
            event.measurement_timestamp_ns,
            delta_ns,
            predicted_position,
            predicted_velocity,
            residual,
            corrected_position,
            corrected_velocity,
        ))
        position = corrected_position
        velocity = corrected_velocity
        previous_timestamp = event.measurement_timestamp_ns

    final_delta_s = (current_timestamp_ns - previous_timestamp) / 1_000_000_000.0
    final_position = position + velocity * final_delta_s
    final_velocity = velocity
    if not math.isfinite(final_position) or not math.isfinite(final_velocity):
        return _invalid("final_state_arithmetic_overflow", initial_timestamp_ns, current_timestamp_ns)

    return ReplayAssessment(
        True,
        "REPLAY_COMPLETED",
        "chronological_measurement_replay_completed",
        is_oosm,
        initial_timestamp_ns,
        current_timestamp_ns,
        new_event.measurement_timestamp_ns,
        len(chronological),
        affected_suffix,
        final_position,
        final_velocity,
        tuple((event.source_id, event.sequence_number) for event in chronological),
        tuple(steps),
        True,
    )

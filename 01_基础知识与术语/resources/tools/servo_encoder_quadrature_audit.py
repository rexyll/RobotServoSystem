"""Offline A/B quadrature Gray-code transition audit with discontinuity epochs."""
from dataclasses import dataclass


_MAX_EXACT_INTEGER = 2**53
_MAX_SAMPLES = 100_000
_DEFAULT_POSITIVE_SEQUENCE = (0, 1, 3, 2)


@dataclass(frozen=True)
class QuadratureTransition:
    sample_index: int
    timestamp_ns: int
    previous_state: int
    current_state: int
    classification: str
    count_delta: int | None
    continuity_epoch: int
    relative_count: int
    elapsed_since_last_edge_ns: int | None


@dataclass(frozen=True)
class QuadratureAudit:
    accepted: bool
    status: str
    reason: str
    positive_state_sequence: tuple[int, ...]
    transitions: tuple[QuadratureTransition, ...]
    invalid_transition_indices: tuple[int, ...]
    legal_transition_count: int
    no_change_sample_count: int


def _invalid(reason, positive_sequence=()):
    return QuadratureAudit(
        False,
        "INDETERMINATE",
        reason,
        tuple(positive_sequence),
        (),
        (),
        0,
        0,
    )


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_positive_sequence(sequence):
    if not isinstance(sequence, (tuple, list)):
        return None, "positive_sequence_must_be_tuple_or_list"
    if len(sequence) != 4:
        return None, "positive_sequence_must_contain_four_states"
    if not all(_is_int(value) and 0 <= value <= 3 for value in sequence):
        return None, "positive_sequence_state_out_of_range"
    normalized = tuple(sequence)
    if len(set(normalized)) != 4:
        return None, "positive_sequence_states_must_be_unique"
    for left, right in zip(normalized, normalized[1:] + normalized[:1]):
        if (left ^ right).bit_count() != 1:
            return None, "positive_sequence_is_not_a_gray_cycle"
    return normalized, None


def audit_quadrature_samples(samples, positive_state_sequence=_DEFAULT_POSITIVE_SEQUENCE):
    """Classify sampled 2-bit A/B states without claiming hardware diagnosis.

    State encoding is (A << 1) | B. A legal one-bit transition increments or
    decrements a local signed count according to positive_state_sequence.
    Repeated states mean no observed edge. A two-bit diagonal transition is
    ambiguous: direction and missing intermediate transitions cannot be
    reconstructed, so the audit starts a new local continuity epoch there.
    """
    sequence, error = _validate_positive_sequence(positive_state_sequence)
    if error is not None:
        return _invalid(error)
    if not isinstance(samples, (tuple, list)):
        return _invalid("samples_must_be_tuple_or_list", sequence)
    if len(samples) < 2:
        return _invalid("at_least_two_samples_required", sequence)
    if len(samples) > _MAX_SAMPLES:
        return _invalid("sample_limit_exceeded", sequence)

    normalized = []
    for item in samples:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            return _invalid("sample_must_be_timestamp_state_pair", sequence)
        timestamp, state = item
        if (
            not _is_int(timestamp)
            or timestamp < 0
            or timestamp > _MAX_EXACT_INTEGER
        ):
            return _invalid("invalid_sample_timestamp", sequence)
        if not _is_int(state) or not 0 <= state <= 3:
            return _invalid("invalid_quadrature_state", sequence)
        normalized.append((timestamp, state))

    timestamps = [item[0] for item in normalized]
    if any(right <= left for left, right in zip(timestamps, timestamps[1:])):
        return _invalid("sample_timestamps_not_strictly_increasing", sequence)

    state_index = {state: index for index, state in enumerate(sequence)}
    previous_state = normalized[0][1]
    last_edge_timestamp = normalized[0][0]
    continuity_epoch = 0
    relative_count = 0
    transitions = []
    invalid_indices = []
    legal_count = 0
    no_change_count = 0

    for sample_index, (timestamp, current_state) in enumerate(normalized[1:], start=1):
        previous = previous_state
        if current_state == previous:
            classification = "NO_CHANGE"
            count_delta = None
            elapsed = None
            no_change_count += 1
        else:
            changed_bits = (current_state ^ previous).bit_count()
            if changed_bits == 2:
                classification = "AMBIGUOUS_TWO_BIT_TRANSITION"
                count_delta = None
                elapsed = None
                continuity_epoch += 1
                relative_count = 0
                last_edge_timestamp = timestamp
                invalid_indices.append(sample_index)
            elif changed_bits == 1:
                previous_index = state_index[previous]
                current_index = state_index[current_state]
                if current_index == (previous_index + 1) % 4:
                    count_delta = 1
                elif current_index == (previous_index - 1) % 4:
                    count_delta = -1
                else:
                    return _invalid("unclassifiable_one_bit_transition", sequence)
                classification = "FORWARD" if count_delta > 0 else "REVERSE"
                elapsed = timestamp - last_edge_timestamp
                last_edge_timestamp = timestamp
                relative_count += count_delta
                legal_count += 1
            else:
                return _invalid("unclassifiable_state_transition", sequence)
        transitions.append(
            QuadratureTransition(
                sample_index,
                timestamp,
                previous,
                current_state,
                classification,
                count_delta,
                continuity_epoch,
                relative_count,
                elapsed,
            )
        )
        previous_state = current_state

    status = "CLEAN_SEQUENCE" if not invalid_indices else "DISCONTINUITY_DETECTED"
    reason = (
        "all_observed_transitions_are_legal_or_repeated"
        if not invalid_indices
        else "ambiguous_two_bit_transitions_split_continuity_epochs"
    )
    return QuadratureAudit(
        True,
        status,
        reason,
        sequence,
        tuple(transitions),
        tuple(invalid_indices),
        legal_count,
        no_change_count,
    )

"""Offline segmentation of decoded incremental-encoder edge events at direction reversals."""
from dataclasses import dataclass


_MAX_EXACT_INTEGER = 2**53
_MAX_EVENTS = 100_000


@dataclass(frozen=True)
class DirectionSegment:
    start_event_index: int
    end_event_index: int
    direction: int
    edge_timestamps_ns: tuple[int, ...]
    edge_counts: tuple[int, ...]


@dataclass(frozen=True)
class DirectionSegmentation:
    accepted: bool
    status: str
    reason: str
    segments: tuple[DirectionSegment, ...]
    reversal_pivot_indices: tuple[int, ...]


def _invalid(reason):
    return DirectionSegmentation(False, "INDETERMINATE", reason, (), ())


def _nonnegative_exact_integer(value):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and 0 <= value <= _MAX_EXACT_INTEGER
    )


def _make_segment(start, end, direction, timestamps, counts):
    return DirectionSegment(
        start,
        end,
        direction,
        tuple(timestamps[start : end + 1]),
        tuple(counts[start : end + 1]),
    )


def segment_encoder_direction_reversals(edge_timestamps_ns, edge_counts):
    """Split a decoded cumulative-count event stream into monotonic runs.

    A reversal pivot event is shared by the preceding and following segments.
    Every interval between adjacent events belongs to exactly one segment.
    Counts must already be direction-decoded, unwrapped, and nonnegative.
    """
    if not isinstance(edge_timestamps_ns, (tuple, list)):
        return _invalid("timestamps_must_be_tuple_or_list")
    if not isinstance(edge_counts, (tuple, list)):
        return _invalid("counts_must_be_tuple_or_list")
    if len(edge_timestamps_ns) != len(edge_counts):
        return _invalid("timestamp_count_length_mismatch")
    if len(edge_timestamps_ns) < 2:
        return _invalid("at_least_two_edge_events_required")
    if len(edge_timestamps_ns) > _MAX_EVENTS:
        return _invalid("event_limit_exceeded")

    if not all(_nonnegative_exact_integer(value) for value in edge_timestamps_ns):
        return _invalid("invalid_edge_timestamp")
    if not all(_nonnegative_exact_integer(value) for value in edge_counts):
        return _invalid("invalid_unwrapped_edge_count")

    if any(b <= a for a, b in zip(edge_timestamps_ns, edge_timestamps_ns[1:])):
        return _invalid("edge_timestamps_not_strictly_increasing")

    deltas = [right - left for left, right in zip(edge_counts, edge_counts[1:])]
    if any(delta == 0 for delta in deltas):
        return _invalid("zero_count_transition_in_edge_event_stream")

    directions = [1 if delta > 0 else -1 for delta in deltas]
    segments = []
    pivots = []
    segment_start = 0
    segment_direction = directions[0]

    # Index k is both the last event in the previous run and the first event
    # in the next run. This retains the turning point and loses no edge interval.
    for interval_index in range(1, len(directions)):
        direction = directions[interval_index]
        if direction != segment_direction:
            pivot_index = interval_index
            segments.append(
                _make_segment(
                    segment_start,
                    pivot_index,
                    segment_direction,
                    edge_timestamps_ns,
                    edge_counts,
                )
            )
            pivots.append(pivot_index)
            segment_start = pivot_index
            segment_direction = direction

    segments.append(
        _make_segment(
            segment_start,
            len(edge_timestamps_ns) - 1,
            segment_direction,
            edge_timestamps_ns,
            edge_counts,
        )
    )

    status = "SINGLE_DIRECTION" if len(segments) == 1 else "SEGMENTED_AT_REVERSALS"
    reason = "monotonic_direction_sequence" if len(segments) == 1 else "reversal_pivots_shared_between_adjacent_segments"
    return DirectionSegmentation(
        True,
        status,
        reason,
        tuple(segments),
        tuple(pivots),
    )

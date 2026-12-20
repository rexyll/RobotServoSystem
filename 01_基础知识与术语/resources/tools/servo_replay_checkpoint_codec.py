"""Versioned in-memory JSON codec for offline servo replay checkpoints.

The codec validates schema/model compatibility, canonical payload digests and
per-checkpoint state digests. SHA-256 is an integrity checksum only; this module
does not authenticate producers or persist files transactionally.
"""
from dataclasses import dataclass
import hashlib
import hmac
import json
import math
import re
from typing import Optional, Tuple

from servo_checkpointed_replay import (
    MODEL_ID,
    CheckpointBuildResult,
    ReplayCheckpoint,
    _state_digest,
)

SCHEMA_VERSION = 1
_DEFAULT_MAX_BYTES = 1_048_576
_DEFAULT_MAX_CHECKPOINTS = 4096
_HEX_DIGEST = re.compile(r"^[0-9a-f]{64}$")

_ENVELOPE_KEYS = {"schema_version", "payload", "payload_sha256"}
_PAYLOAD_KEYS = {
    "model_id", "checkpoint_interval_count", "processed_event_count",
    "initial_timestamp_ns", "initial_position_hex", "initial_velocity_hex",
    "alpha_hex", "beta_hex", "checkpoints",
}
_CHECKPOINT_KEYS = {
    "event_count", "timestamp_ns", "position_hex", "velocity_hex",
    "prefix_digest", "state_digest",
}


@dataclass(frozen=True)
class CheckpointBundle:
    schema_version: int
    model_id: str
    checkpoint_interval_count: int
    processed_event_count: int
    initial_timestamp_ns: int
    initial_position: float
    initial_velocity: float
    alpha: float
    beta: float
    checkpoints: Tuple[ReplayCheckpoint, ...]
    payload_sha256: str


@dataclass(frozen=True)
class CheckpointCodecResult:
    accepted: bool
    status: str
    reason: str
    encoded_bytes: bytes
    payload_sha256: str
    bundle: Optional[CheckpointBundle]


class _DuplicateJsonKey(ValueError):
    pass


def _valid_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _finite(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _canonical_json_bytes(value):
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    ).encode("ascii")


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateJsonKey("duplicate_json_object_key")
        result[key] = value
    return result


def _reject_json_constant(value):
    raise ValueError("non_json_numeric_constant")


def _float_to_hex(value):
    return float(value).hex()


def _float_from_hex(value):
    if not isinstance(value, str):
        raise ValueError("float_hex_must_be_string")
    parsed = float.fromhex(value)
    if not math.isfinite(parsed) or parsed.hex() != value:
        raise ValueError("noncanonical_or_nonfinite_float_hex")
    return parsed


def _valid_digest(value):
    return isinstance(value, str) and _HEX_DIGEST.fullmatch(value) is not None


def _expected_checkpoint_counts(total, interval):
    counts = [0]
    counts.extend(range(interval, total + 1, interval))
    if total > 0 and total % interval:
        counts.append(total)
    return counts


def _error(reason, status="INDETERMINATE", encoded=b"", digest=""):
    return CheckpointCodecResult(False, status, reason, encoded, digest, None)


def _checkpoint_payload(checkpoint):
    return {
        "event_count": checkpoint.event_count,
        "timestamp_ns": checkpoint.timestamp_ns,
        "position_hex": _float_to_hex(checkpoint.position),
        "velocity_hex": _float_to_hex(checkpoint.velocity),
        "prefix_digest": checkpoint.prefix_digest,
        "state_digest": checkpoint.state_digest,
    }


def _validate_build_result(
    build_result, initial_timestamp_ns, initial_position, initial_velocity,
    alpha, beta, checkpoint_interval_count, max_checkpoints,
):
    if not isinstance(build_result, CheckpointBuildResult) or not build_result.accepted:
        return "checkpoint_build_result_not_accepted"
    if not _valid_int(initial_timestamp_ns):
        return "invalid_initial_timestamp"
    for value, reason in (
        (initial_position, "invalid_initial_position"),
        (initial_velocity, "invalid_initial_velocity"),
        (alpha, "invalid_alpha_gain"),
        (beta, "invalid_beta_gain"),
    ):
        if not _finite(value):
            return reason
    if not 0.0 <= alpha <= 1.0:
        return "invalid_alpha_gain"
    if not 0.0 <= beta <= 1.0:
        return "invalid_beta_gain"
    if not _valid_int(checkpoint_interval_count) or checkpoint_interval_count == 0:
        return "invalid_checkpoint_interval_count"
    if build_result.checkpoint_interval_count != checkpoint_interval_count:
        return "checkpoint_interval_metadata_mismatch"
    if not _valid_int(build_result.processed_event_count):
        return "invalid_processed_event_count"
    if not isinstance(build_result.checkpoints, (tuple, list)) or not build_result.checkpoints:
        return "invalid_checkpoint_list"
    if len(build_result.checkpoints) > max_checkpoints:
        return "checkpoint_count_limit_exceeded"

    expected_counts = _expected_checkpoint_counts(
        build_result.processed_event_count, checkpoint_interval_count
    )
    actual_counts = []
    previous_timestamp = -1
    for checkpoint in build_result.checkpoints:
        if not isinstance(checkpoint, ReplayCheckpoint):
            return "invalid_checkpoint_type"
        if not _valid_int(checkpoint.event_count):
            return "invalid_checkpoint_event_count"
        if not _valid_int(checkpoint.timestamp_ns):
            return "invalid_checkpoint_timestamp"
        if not _finite(checkpoint.position) or not _finite(checkpoint.velocity):
            return "invalid_checkpoint_state"
        if not _valid_digest(checkpoint.prefix_digest) or not _valid_digest(checkpoint.state_digest):
            return "invalid_checkpoint_digest"
        if checkpoint.model_id != MODEL_ID:
            return "checkpoint_model_mismatch"
        if checkpoint.alpha != float(alpha) or checkpoint.beta != float(beta):
            return "checkpoint_gain_mismatch"
        if (
            checkpoint.initial_timestamp_ns != initial_timestamp_ns
            or checkpoint.initial_position != float(initial_position)
            or checkpoint.initial_velocity != float(initial_velocity)
        ):
            return "checkpoint_baseline_mismatch"
        if checkpoint.state_digest != _state_digest(checkpoint):
            return "checkpoint_state_digest_mismatch"
        if checkpoint.timestamp_ns <= previous_timestamp:
            return "checkpoint_timestamps_not_strictly_increasing"
        actual_counts.append(checkpoint.event_count)
        previous_timestamp = checkpoint.timestamp_ns

    if actual_counts != expected_counts:
        return "checkpoint_schedule_mismatch"
    if build_result.processed_event_count == 0:
        if build_result.checkpoints[0].timestamp_ns != initial_timestamp_ns:
            return "baseline_checkpoint_timestamp_mismatch"
    elif build_result.checkpoints[-1].event_count != build_result.processed_event_count:
        return "final_checkpoint_missing"
    return ""


def encode_checkpoint_bundle(
    build_result, initial_timestamp_ns, initial_position, initial_velocity,
    alpha, beta, checkpoint_interval_count,
    max_payload_bytes=_DEFAULT_MAX_BYTES,
    max_checkpoints=_DEFAULT_MAX_CHECKPOINTS,
):
    """Encode an accepted build result into a deterministic version-1 JSON blob."""
    if not _valid_int(max_payload_bytes) or max_payload_bytes == 0:
        return _error("invalid_max_payload_bytes")
    if not _valid_int(max_checkpoints) or max_checkpoints == 0:
        return _error("invalid_max_checkpoints")
    reason = _validate_build_result(
        build_result, initial_timestamp_ns, initial_position, initial_velocity,
        alpha, beta, checkpoint_interval_count, max_checkpoints,
    )
    if reason:
        return _error(reason)

    payload = {
        "model_id": MODEL_ID,
        "checkpoint_interval_count": checkpoint_interval_count,
        "processed_event_count": build_result.processed_event_count,
        "initial_timestamp_ns": initial_timestamp_ns,
        "initial_position_hex": _float_to_hex(initial_position),
        "initial_velocity_hex": _float_to_hex(initial_velocity),
        "alpha_hex": _float_to_hex(alpha),
        "beta_hex": _float_to_hex(beta),
        "checkpoints": [
            _checkpoint_payload(checkpoint) for checkpoint in build_result.checkpoints
        ],
    }
    try:
        digest = hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()
        encoded = _canonical_json_bytes({
            "schema_version": SCHEMA_VERSION,
            "payload": payload,
            "payload_sha256": digest,
        })
    except (TypeError, ValueError, OverflowError):
        return _error("payload_canonicalization_failed")
    if len(encoded) > max_payload_bytes:
        return _error("encoded_payload_limit_exceeded")
    bundle = CheckpointBundle(
        SCHEMA_VERSION, MODEL_ID, checkpoint_interval_count,
        build_result.processed_event_count, initial_timestamp_ns,
        float(initial_position), float(initial_velocity), float(alpha),
        float(beta), tuple(build_result.checkpoints), digest,
    )
    return CheckpointCodecResult(
        True, "CHECKPOINT_BUNDLE_ENCODED", "canonical_versioned_bundle_encoded",
        encoded, digest, bundle,
    )


def _exact_keys(value, expected):
    return isinstance(value, dict) and set(value.keys()) == expected


def decode_checkpoint_bundle(
    encoded_bytes, expected_model_id=MODEL_ID,
    max_payload_bytes=_DEFAULT_MAX_BYTES,
    max_checkpoints=_DEFAULT_MAX_CHECKPOINTS,
):
    """Strictly decode a versioned bundle without file I/O or schema migration."""
    if not isinstance(encoded_bytes, bytes):
        return _error("encoded_payload_must_be_bytes")
    if not _valid_int(max_payload_bytes) or max_payload_bytes == 0:
        return _error("invalid_max_payload_bytes")
    if not _valid_int(max_checkpoints) or max_checkpoints == 0:
        return _error("invalid_max_checkpoints")
    if len(encoded_bytes) > max_payload_bytes:
        return _error("encoded_payload_limit_exceeded")
    if not isinstance(expected_model_id, str) or not expected_model_id.strip():
        return _error("invalid_expected_model_id")

    try:
        text = encoded_bytes.decode("utf-8", errors="strict")
        envelope = json.loads(
            text, object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except _DuplicateJsonKey:
        return _error("duplicate_json_object_key")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _error("malformed_json")
    except ValueError:
        return _error("non_json_numeric_constant")

    try:
        canonical_envelope = _canonical_json_bytes(envelope)
    except (TypeError, ValueError, OverflowError):
        return _error("envelope_canonicalization_failed")
    if canonical_envelope != encoded_bytes:
        return _error("noncanonical_envelope_encoding")
    if not _exact_keys(envelope, _ENVELOPE_KEYS):
        return _error("invalid_envelope_fields")
    schema_version = envelope["schema_version"]
    if not _valid_int(schema_version):
        return _error("invalid_schema_version")
    if schema_version != SCHEMA_VERSION:
        return _error("unsupported_schema_version", "UNSUPPORTED_SCHEMA_VERSION")
    payload = envelope["payload"]
    if not _exact_keys(payload, _PAYLOAD_KEYS):
        return _error("invalid_payload_fields")
    supplied_digest = envelope["payload_sha256"]
    if not _valid_digest(supplied_digest):
        return _error("invalid_payload_digest")
    try:
        expected_digest = hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()
    except (TypeError, ValueError, OverflowError):
        return _error("payload_canonicalization_failed")
    if not hmac.compare_digest(supplied_digest, expected_digest):
        return _error("payload_checksum_mismatch", "CHECKSUM_MISMATCH")

    if not isinstance(payload["model_id"], str) or not payload["model_id"].strip():
        return _error("invalid_model_id")
    if payload["model_id"] != expected_model_id:
        return _error("checkpoint_model_version_mismatch", "MODEL_VERSION_MISMATCH")
    interval = payload["checkpoint_interval_count"]
    total = payload["processed_event_count"]
    initial_timestamp = payload["initial_timestamp_ns"]
    if not _valid_int(interval) or interval == 0:
        return _error("invalid_checkpoint_interval_count")
    if not _valid_int(total):
        return _error("invalid_processed_event_count")
    if not _valid_int(initial_timestamp):
        return _error("invalid_initial_timestamp")

    try:
        initial_position = _float_from_hex(payload["initial_position_hex"])
        initial_velocity = _float_from_hex(payload["initial_velocity_hex"])
        alpha = _float_from_hex(payload["alpha_hex"])
        beta = _float_from_hex(payload["beta_hex"])
    except (TypeError, ValueError, OverflowError):
        return _error("invalid_payload_float")
    if not 0.0 <= alpha <= 1.0:
        return _error("invalid_alpha_gain")
    if not 0.0 <= beta <= 1.0:
        return _error("invalid_beta_gain")

    encoded_checkpoints = payload["checkpoints"]
    if not isinstance(encoded_checkpoints, list) or not encoded_checkpoints:
        return _error("invalid_checkpoint_list")
    if len(encoded_checkpoints) > max_checkpoints:
        return _error("checkpoint_count_limit_exceeded")
    expected_counts = _expected_checkpoint_counts(total, interval)
    actual_counts, checkpoints = [], []
    previous_timestamp = -1
    for item in encoded_checkpoints:
        if not _exact_keys(item, _CHECKPOINT_KEYS):
            return _error("invalid_checkpoint_fields")
        count, timestamp = item["event_count"], item["timestamp_ns"]
        if not _valid_int(count):
            return _error("invalid_checkpoint_event_count")
        if not _valid_int(timestamp):
            return _error("invalid_checkpoint_timestamp")
        if timestamp <= previous_timestamp:
            return _error("checkpoint_timestamps_not_strictly_increasing")
        if not _valid_digest(item["prefix_digest"]) or not _valid_digest(item["state_digest"]):
            return _error("invalid_checkpoint_digest")
        try:
            position = _float_from_hex(item["position_hex"])
            velocity = _float_from_hex(item["velocity_hex"])
        except (TypeError, ValueError, OverflowError):
            return _error("invalid_checkpoint_float")
        checkpoint = ReplayCheckpoint(
            count, timestamp, position, velocity,
            item["prefix_digest"], item["state_digest"], payload["model_id"],
            alpha, beta, initial_timestamp, initial_position, initial_velocity,
        )
        if checkpoint.state_digest != _state_digest(checkpoint):
            return _error("checkpoint_state_digest_mismatch")
        checkpoints.append(checkpoint)
        actual_counts.append(count)
        previous_timestamp = timestamp

    if actual_counts != expected_counts:
        return _error("checkpoint_schedule_mismatch")
    if checkpoints[0].event_count != 0 or checkpoints[0].timestamp_ns != initial_timestamp:
        return _error("baseline_checkpoint_missing_or_mismatched")
    if checkpoints[-1].event_count != total:
        return _error("final_checkpoint_missing")

    bundle = CheckpointBundle(
        schema_version, payload["model_id"], interval, total,
        initial_timestamp, initial_position, initial_velocity, alpha, beta,
        tuple(checkpoints), supplied_digest,
    )
    return CheckpointCodecResult(
        True, "CHECKPOINT_BUNDLE_DECODED", "canonical_versioned_bundle_decoded",
        encoded_bytes, supplied_digest, bundle,
    )

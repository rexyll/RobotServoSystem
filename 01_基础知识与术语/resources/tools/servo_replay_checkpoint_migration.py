"""Explicit offline schema migration for replay checkpoint bundles.

Schema v1 has no physical unit or coordinate-frame metadata. Migration to v2
therefore requires caller-supplied semantics. Numeric checkpoint values are
preserved byte-for-byte as float.hex values; no unit conversion is inferred.
"""
from dataclasses import dataclass
import hashlib
import hmac
import json
from typing import Optional

from servo_replay_checkpoint_codec import (
    SCHEMA_VERSION as V1_SCHEMA_VERSION,
    decode_checkpoint_bundle,
    _canonical_json_bytes,
    _valid_digest,
    _float_to_hex,
)

V2_SCHEMA_VERSION = 2
MIGRATION_ID = "servo-replay-checkpoint-v1-to-v2-explicit-semantics"
_TIMESTAMP_UNIT = "ns"
_LABEL_MAX_LENGTH = 128

_BASE_PAYLOAD_KEYS = {
    "model_id", "checkpoint_interval_count", "processed_event_count",
    "initial_timestamp_ns", "initial_position_hex", "initial_velocity_hex",
    "alpha_hex", "beta_hex", "checkpoints",
}
_V2_PAYLOAD_KEYS = _BASE_PAYLOAD_KEYS | {"state_semantics", "migration"}
_SEMANTICS_KEYS = {
    "position_unit", "velocity_unit", "timestamp_unit", "coordinate_frame_id"
}
_MIGRATION_KEYS = {
    "migration_id", "source_schema_version", "target_schema_version",
    "source_payload_sha256",
}
_ENVELOPE_KEYS = {"schema_version", "payload", "payload_sha256"}


@dataclass(frozen=True)
class StateSemantics:
    position_unit: str
    velocity_unit: str
    timestamp_unit: str
    coordinate_frame_id: str


@dataclass(frozen=True)
class MigratedCheckpointBundle:
    schema_version: int
    source_schema_version: int
    model_id: str
    checkpoint_interval_count: int
    processed_event_count: int
    initial_timestamp_ns: int
    initial_position: float
    initial_velocity: float
    alpha: float
    beta: float
    checkpoints: tuple
    semantics: StateSemantics
    migration_id: str
    source_payload_sha256: str
    payload_sha256: str


@dataclass(frozen=True)
class MigrationResult:
    accepted: bool
    status: str
    reason: str
    encoded_bytes: bytes
    source_payload_sha256: str
    migrated_payload_sha256: str
    migration_id: str
    bundle: Optional[MigratedCheckpointBundle]


def _error(reason, status="INDETERMINATE"):
    return MigrationResult(False, status, reason, b"", "", "", MIGRATION_ID, None)


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_object_key")
        result[key] = value
    return result


def _reject_json_constant(value):
    raise ValueError("non_json_numeric_constant")


def _valid_label(value):
    return (
        isinstance(value, str)
        and bool(value)
        and value == value.strip()
        and len(value) <= _LABEL_MAX_LENGTH
        and not any(ord(char) < 32 or ord(char) == 127 for char in value)
    )


def _exact_keys(value, expected):
    return isinstance(value, dict) and set(value.keys()) == expected


def _valid_version(value, expected):
    return isinstance(value, int) and not isinstance(value, bool) and value == expected


def _base_payload_from_bundle(bundle):
    return {
        "model_id": bundle.model_id,
        "checkpoint_interval_count": bundle.checkpoint_interval_count,
        "processed_event_count": bundle.processed_event_count,
        "initial_timestamp_ns": bundle.initial_timestamp_ns,
        "initial_position_hex": _float_to_hex(bundle.initial_position),
        "initial_velocity_hex": _float_to_hex(bundle.initial_velocity),
        "alpha_hex": _float_to_hex(bundle.alpha),
        "beta_hex": _float_to_hex(bundle.beta),
        "checkpoints": [
            {
                "event_count": cp.event_count,
                "timestamp_ns": cp.timestamp_ns,
                "position_hex": _float_to_hex(cp.position),
                "velocity_hex": _float_to_hex(cp.velocity),
                "prefix_digest": cp.prefix_digest,
                "state_digest": cp.state_digest,
            }
            for cp in bundle.checkpoints
        ],
    }


def migrate_v1_checkpoint_bundle_to_v2(
    encoded_v1_bytes,
    position_unit,
    velocity_unit,
    coordinate_frame_id,
    max_payload_bytes=1_048_576,
    max_checkpoints=4096,
):
    """Migrate v1 to v2 only when semantic metadata is explicitly supplied."""
    for value, reason in (
        (position_unit, "invalid_position_unit"),
        (velocity_unit, "invalid_velocity_unit"),
        (coordinate_frame_id, "invalid_coordinate_frame_id"),
    ):
        if not _valid_label(value):
            return _error(reason)

    decoded = decode_checkpoint_bundle(
        encoded_v1_bytes,
        max_payload_bytes=max_payload_bytes,
        max_checkpoints=max_checkpoints,
    )
    if not decoded.accepted:
        return _error("source_v1_bundle_rejected:" + decoded.reason, decoded.status)

    bundle = decoded.bundle
    base_payload = _base_payload_from_bundle(bundle)
    source_digest = decoded.payload_sha256
    payload = dict(base_payload)
    payload["state_semantics"] = {
        "position_unit": position_unit,
        "velocity_unit": velocity_unit,
        "timestamp_unit": _TIMESTAMP_UNIT,
        "coordinate_frame_id": coordinate_frame_id,
    }
    payload["migration"] = {
        "migration_id": MIGRATION_ID,
        "source_schema_version": V1_SCHEMA_VERSION,
        "target_schema_version": V2_SCHEMA_VERSION,
        "source_payload_sha256": source_digest,
    }
    try:
        digest = hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()
        encoded = _canonical_json_bytes({
            "schema_version": V2_SCHEMA_VERSION,
            "payload": payload,
            "payload_sha256": digest,
        })
    except (TypeError, ValueError, OverflowError):
        return _error("v2_payload_canonicalization_failed")
    if len(encoded) > max_payload_bytes:
        return _error("migrated_payload_limit_exceeded")

    verified = decode_v2_checkpoint_bundle(
        encoded,
        expected_model_id=bundle.model_id,
        max_payload_bytes=max_payload_bytes,
        max_checkpoints=max_checkpoints,
    )
    if not verified.accepted:
        return _error("migrated_v2_verification_failed:" + verified.reason, verified.status)
    return MigrationResult(
        True, "MIGRATION_COMPLETED", "explicit_v1_to_v2_migration_completed",
        encoded, source_digest, digest, MIGRATION_ID, verified.bundle,
    )


def decode_v2_checkpoint_bundle(
    encoded_bytes,
    expected_model_id,
    max_payload_bytes=1_048_576,
    max_checkpoints=4096,
):
    """Strictly decode v2, validate its migration lineage, then reuse v1 checks."""
    if not isinstance(encoded_bytes, bytes):
        return _error("encoded_payload_must_be_bytes")
    if not isinstance(expected_model_id, str) or not expected_model_id.strip():
        return _error("invalid_expected_model_id")
    if not isinstance(max_payload_bytes, int) or isinstance(max_payload_bytes, bool) or max_payload_bytes <= 0:
        return _error("invalid_max_payload_bytes")
    if not isinstance(max_checkpoints, int) or isinstance(max_checkpoints, bool) or max_checkpoints <= 0:
        return _error("invalid_max_checkpoints")
    if len(encoded_bytes) > max_payload_bytes:
        return _error("encoded_payload_limit_exceeded")

    try:
        text = encoded_bytes.decode("utf-8", errors="strict")
        envelope = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except UnicodeDecodeError:
        return _error("malformed_json")
    except json.JSONDecodeError:
        return _error("malformed_json")
    except ValueError as exc:
        return _error(str(exc))

    try:
        canonical_envelope = _canonical_json_bytes(envelope)
    except (TypeError, ValueError, OverflowError):
        return _error("envelope_canonicalization_failed")
    if canonical_envelope != encoded_bytes:
        return _error("noncanonical_envelope_encoding")
    if not _exact_keys(envelope, _ENVELOPE_KEYS):
        return _error("invalid_envelope_fields")

    schema_version = envelope["schema_version"]
    if not isinstance(schema_version, int) or isinstance(schema_version, bool):
        return _error("invalid_schema_version")
    if schema_version != V2_SCHEMA_VERSION:
        return _error("unsupported_schema_version", "UNSUPPORTED_SCHEMA_VERSION")

    payload = envelope["payload"]
    if not _exact_keys(payload, _V2_PAYLOAD_KEYS):
        return _error("invalid_v2_payload_fields")
    supplied_digest = envelope["payload_sha256"]
    if not _valid_digest(supplied_digest):
        return _error("invalid_payload_digest")
    try:
        computed_digest = hashlib.sha256(_canonical_json_bytes(payload)).hexdigest()
    except (TypeError, ValueError, OverflowError):
        return _error("payload_canonicalization_failed")
    if not hmac.compare_digest(supplied_digest, computed_digest):
        return _error("payload_checksum_mismatch", "CHECKSUM_MISMATCH")

    semantics = payload["state_semantics"]
    if not _exact_keys(semantics, _SEMANTICS_KEYS):
        return _error("invalid_state_semantics_fields")
    for key in ("position_unit", "velocity_unit", "coordinate_frame_id"):
        if not _valid_label(semantics[key]):
            return _error("invalid_state_semantics:" + key)
    if semantics["timestamp_unit"] != _TIMESTAMP_UNIT:
        return _error("unsupported_timestamp_unit")

    migration = payload["migration"]
    if not _exact_keys(migration, _MIGRATION_KEYS):
        return _error("invalid_migration_metadata_fields")
    if migration["migration_id"] != MIGRATION_ID:
        return _error("unsupported_migration_id")
    if not _valid_version(migration["source_schema_version"], V1_SCHEMA_VERSION):
        return _error("invalid_migration_source_version")
    if not _valid_version(migration["target_schema_version"], V2_SCHEMA_VERSION):
        return _error("invalid_migration_target_version")
    if not _valid_digest(migration["source_payload_sha256"]):
        return _error("invalid_source_payload_digest")

    base_payload = {key: payload[key] for key in _BASE_PAYLOAD_KEYS}
    source_digest = hashlib.sha256(_canonical_json_bytes(base_payload)).hexdigest()
    if not hmac.compare_digest(source_digest, migration["source_payload_sha256"]):
        return _error("source_v1_payload_digest_mismatch", "CHECKSUM_MISMATCH")

    v1_encoded = _canonical_json_bytes({
        "schema_version": V1_SCHEMA_VERSION,
        "payload": base_payload,
        "payload_sha256": source_digest,
    })
    decoded_v1 = decode_checkpoint_bundle(
        v1_encoded,
        expected_model_id=expected_model_id,
        max_payload_bytes=max_payload_bytes,
        max_checkpoints=max_checkpoints,
    )
    if not decoded_v1.accepted:
        return _error("underlying_v1_bundle_invalid:" + decoded_v1.reason, decoded_v1.status)
    b = decoded_v1.bundle
    result_bundle = MigratedCheckpointBundle(
        V2_SCHEMA_VERSION, V1_SCHEMA_VERSION, b.model_id,
        b.checkpoint_interval_count, b.processed_event_count,
        b.initial_timestamp_ns, b.initial_position, b.initial_velocity,
        b.alpha, b.beta, b.checkpoints,
        StateSemantics(
            semantics["position_unit"], semantics["velocity_unit"],
            semantics["timestamp_unit"], semantics["coordinate_frame_id"],
        ),
        migration["migration_id"], source_digest, supplied_digest,
    )
    return MigrationResult(
        True, "V2_BUNDLE_DECODED", "strict_v2_bundle_decoded",
        encoded_bytes, source_digest, supplied_digest, MIGRATION_ID, result_bundle,
    )

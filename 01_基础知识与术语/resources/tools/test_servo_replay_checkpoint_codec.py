import dataclasses
import hashlib
import json
import math
import unittest

from servo_chronological_replay import MeasurementEvent, replay_delayed_measurements
from servo_checkpointed_replay import build_replay_checkpoints, replay_with_checkpoints
from servo_replay_checkpoint_codec import (
    SCHEMA_VERSION,
    decode_checkpoint_bundle,
    encode_checkpoint_bundle,
    _canonical_json_bytes,
)


class CheckpointCodecRoundTripTests(unittest.TestCase):
    def setUp(self):
        self.events = tuple(
            MeasurementEvent(
                i * 1_000_000_000, i * 1_000_000_000 + 100_000_000,
                "enc-A", i, 1.0 + i * 0.98 + (0.03 if i % 2 else -0.02),
            )
            for i in range(1, 10)
        )
        self.build = build_replay_checkpoints(0, 0.0, 1.0, self.events, 0.45, 0.2, 3)

    def encode(self, **overrides):
        args = dict(
            build_result=self.build, initial_timestamp_ns=0,
            initial_position=0.0, initial_velocity=1.0,
            alpha=0.45, beta=0.2, checkpoint_interval_count=3,
        )
        args.update(overrides)
        return encode_checkpoint_bundle(**args)

    def test_round_trip_preserves_checkpoint_values(self):
        encoded = self.encode()
        self.assertTrue(encoded.accepted, encoded.reason)
        decoded = decode_checkpoint_bundle(encoded.encoded_bytes)
        self.assertTrue(decoded.accepted, decoded.reason)
        self.assertEqual(decoded.bundle.checkpoints, self.build.checkpoints)
        self.assertEqual(decoded.bundle.processed_event_count, len(self.events))

    def test_encoded_bytes_are_deterministic(self):
        first, second = self.encode(), self.encode()
        self.assertEqual(first.encoded_bytes, second.encoded_bytes)
        self.assertEqual(first.payload_sha256, second.payload_sha256)

    def test_schema_version_is_explicit(self):
        envelope = json.loads(self.encode().encoded_bytes)
        self.assertEqual(envelope["schema_version"], SCHEMA_VERSION)

    def test_round_trip_bundle_remains_replay_compatible(self):
        decoded = decode_checkpoint_bundle(self.encode().encoded_bytes)
        new_event = MeasurementEvent(4_500_000_000, 10_000_000_000, "enc-A", 99, 4.6)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 11_000_000_000, self.events, new_event,
            decoded.bundle.checkpoints, 0.45, 0.2, 10_000_000_000, 100, 3,
        )
        full = replay_delayed_measurements(
            0, 0.0, 1.0, 11_000_000_000, self.events, new_event,
            0.45, 0.2, 10_000_000_000, 100,
        )
        self.assertTrue(result.accepted, result.reason)
        self.assertTrue(full.accepted, full.reason)
        self.assertAlmostEqual(result.final_position, full.final_position, places=12)
        self.assertAlmostEqual(result.final_velocity, full.final_velocity, places=12)

    def test_float_hex_round_trip_is_exact(self):
        decoded = decode_checkpoint_bundle(self.encode().encoded_bytes)
        self.assertEqual(decoded.bundle.initial_position.hex(), 0.0.hex())

    def test_encode_rejects_unaccepted_build_result(self):
        from servo_checkpointed_replay import CheckpointBuildResult
        failed = CheckpointBuildResult(False, "INDETERMINATE", "no", 3, 0, ())
        self.assertEqual(
            self.encode(build_result=failed).reason,
            "checkpoint_build_result_not_accepted",
        )


class CheckpointCodecSchemaAndIntegrityTests(unittest.TestCase):
    def setUp(self):
        events = tuple(
            MeasurementEvent(i * 1_000_000_000, i * 1_000_000_000 + 50,
                             "enc-A", i, float(i))
            for i in range(1, 8)
        )
        build = build_replay_checkpoints(0, 0.0, 1.0, events, 0.4, 0.2, 2)
        self.encoded = encode_checkpoint_bundle(build, 0, 0.0, 1.0, 0.4, 0.2, 2).encoded_bytes

    def envelope(self):
        return json.loads(self.encoded)

    def encode_envelope(self, envelope, recalc_digest=False):
        if recalc_digest:
            envelope["payload_sha256"] = hashlib.sha256(
                _canonical_json_bytes(envelope["payload"])
            ).hexdigest()
        return _canonical_json_bytes(envelope)

    def test_payload_change_without_checksum_update_is_rejected(self):
        envelope = self.envelope()
        envelope["payload"]["initial_position_hex"] = float(99.0).hex()
        result = decode_checkpoint_bundle(self.encode_envelope(envelope))
        self.assertEqual(result.status, "CHECKSUM_MISMATCH")

    def test_checkpoint_state_digest_is_checked_after_payload_checksum(self):
        envelope = self.envelope()
        envelope["payload"]["checkpoints"][1]["position_hex"] = float(999.0).hex()
        result = decode_checkpoint_bundle(self.encode_envelope(envelope, recalc_digest=True))
        self.assertEqual(result.reason, "checkpoint_state_digest_mismatch")

    def test_model_version_mismatch_is_rejected(self):
        result = decode_checkpoint_bundle(self.encoded, expected_model_id="different-model-v2")
        self.assertEqual(result.status, "MODEL_VERSION_MISMATCH")

    def test_future_schema_version_is_not_silently_migrated(self):
        envelope = self.envelope()
        envelope["schema_version"] = SCHEMA_VERSION + 1
        result = decode_checkpoint_bundle(self.encode_envelope(envelope))
        self.assertEqual(result.status, "UNSUPPORTED_SCHEMA_VERSION")

    def test_duplicate_json_object_keys_are_rejected(self):
        raw = (
            b'{"schema_version":1,"schema_version":1,"payload":{},"payload_sha256":"'
            + b"0" * 64 + b'"}'
        )
        self.assertEqual(decode_checkpoint_bundle(raw).reason, "duplicate_json_object_key")

    def test_unknown_envelope_field_is_rejected(self):
        envelope = self.envelope()
        envelope["extra"] = "ignored?"
        self.assertEqual(decode_checkpoint_bundle(self.encode_envelope(envelope)).reason,
                         "invalid_envelope_fields")

    def test_unknown_payload_field_is_rejected(self):
        envelope = self.envelope()
        envelope["payload"]["extra"] = "ignored?"
        result = decode_checkpoint_bundle(self.encode_envelope(envelope, recalc_digest=True))
        self.assertEqual(result.reason, "invalid_payload_fields")

    def test_missing_checkpoint_field_is_rejected(self):
        envelope = self.envelope()
        del envelope["payload"]["checkpoints"][0]["state_digest"]
        result = decode_checkpoint_bundle(self.encode_envelope(envelope, recalc_digest=True))
        self.assertEqual(result.reason, "invalid_checkpoint_fields")

    def test_non_json_nan_constant_is_rejected(self):
        raw = self.encoded.replace(
            b'"initial_position_hex":"0x0.0p+0"',
            b'"initial_position_hex":NaN',
        )
        result = decode_checkpoint_bundle(raw)
        self.assertEqual(result.reason, "non_json_numeric_constant")

    def test_noncanonical_envelope_encoding_is_rejected(self):
        raw = self.encoded.replace(b'{"payload":', b'{ "payload":', 1)
        result = decode_checkpoint_bundle(raw)
        self.assertEqual(result.reason, "noncanonical_envelope_encoding")

    def test_invalid_utf8_is_rejected(self):
        self.assertEqual(decode_checkpoint_bundle(bytes([255])).reason, "malformed_json")

    def test_trailing_garbage_is_rejected(self):
        self.assertEqual(decode_checkpoint_bundle(self.encoded + b" trailing").reason, "malformed_json")

    def test_oversized_payload_is_rejected(self):
        self.assertEqual(
            decode_checkpoint_bundle(self.encoded, max_payload_bytes=len(self.encoded) - 1).reason,
            "encoded_payload_limit_exceeded",
        )

    def test_checkpoint_count_limit_is_enforced(self):
        self.assertEqual(
            decode_checkpoint_bundle(self.encoded, max_checkpoints=1).reason,
            "checkpoint_count_limit_exceeded",
        )

    def test_invalid_schema_version_type_is_rejected(self):
        envelope = self.envelope()
        envelope["schema_version"] = True
        self.assertEqual(decode_checkpoint_bundle(self.encode_envelope(envelope)).reason,
                         "invalid_schema_version")

    def test_noncanonical_float_hex_is_rejected(self):
        envelope = self.envelope()
        envelope["payload"]["initial_position_hex"] = "0x0p+0"
        result = decode_checkpoint_bundle(self.encode_envelope(envelope, recalc_digest=True))
        self.assertEqual(result.reason, "invalid_payload_float")

    def test_checkpoint_prefix_digest_format_is_checked(self):
        envelope = self.envelope()
        envelope["payload"]["checkpoints"][0]["prefix_digest"] = "not-a-digest"
        result = decode_checkpoint_bundle(self.encode_envelope(envelope, recalc_digest=True))
        self.assertEqual(result.reason, "invalid_checkpoint_digest")


class CheckpointCodecEncodingValidationTests(unittest.TestCase):
    def setUp(self):
        events = tuple(
            MeasurementEvent(i * 100, i * 100 + 1, "enc-A", i, float(i))
            for i in range(1, 5)
        )
        self.build = build_replay_checkpoints(0, 0.0, 0.0, events, 0.5, 0.25, 2)

    def encode(self, **overrides):
        args = dict(
            build_result=self.build, initial_timestamp_ns=0,
            initial_position=0.0, initial_velocity=0.0,
            alpha=0.5, beta=0.25, checkpoint_interval_count=2,
        )
        args.update(overrides)
        return encode_checkpoint_bundle(**args)

    def test_invalid_encode_byte_limit(self):
        self.assertEqual(self.encode(max_payload_bytes=0).reason, "invalid_max_payload_bytes")

    def test_invalid_encode_checkpoint_limit(self):
        self.assertEqual(self.encode(max_checkpoints=0).reason, "invalid_max_checkpoints")

    def test_encode_rejects_gain_metadata_mismatch(self):
        self.assertEqual(self.encode(alpha=0.6).reason, "checkpoint_gain_mismatch")

    def test_encode_rejects_interval_metadata_mismatch(self):
        self.assertEqual(self.encode(checkpoint_interval_count=3).reason,
                         "checkpoint_interval_metadata_mismatch")

    def test_encode_rejects_checkpoint_state_digest_corruption(self):
        changed = dataclasses.replace(self.build.checkpoints[1], velocity=9.0)
        corrupt_build = dataclasses.replace(
            self.build,
            checkpoints=(self.build.checkpoints[0], changed) + self.build.checkpoints[2:],
        )
        self.assertEqual(
            self.encode(build_result=corrupt_build).reason,
            "checkpoint_state_digest_mismatch",
        )

    def test_encoded_size_limit_is_enforced(self):
        self.assertEqual(self.encode(max_payload_bytes=32).reason, "encoded_payload_limit_exceeded")


if __name__ == "__main__":
    unittest.main()

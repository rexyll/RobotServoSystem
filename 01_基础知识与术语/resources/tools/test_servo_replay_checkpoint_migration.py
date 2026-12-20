import hashlib
import json
import unittest

from servo_chronological_replay import MeasurementEvent, replay_delayed_measurements
from servo_checkpointed_replay import build_replay_checkpoints, replay_with_checkpoints
from servo_replay_checkpoint_codec import encode_checkpoint_bundle, decode_checkpoint_bundle, _canonical_json_bytes
from servo_replay_checkpoint_migration import (
    MIGRATION_ID,
    V2_SCHEMA_VERSION,
    decode_v2_checkpoint_bundle,
    migrate_v1_checkpoint_bundle_to_v2,
)


class V1ToV2MigrationTests(unittest.TestCase):
    def setUp(self):
        self.events = tuple(
            MeasurementEvent(i * 1_000_000_000, i * 1_000_000_000 + 100_000_000,
                             "enc-A", i, 1.0 + i * 0.98)
            for i in range(1, 10)
        )
        self.build = build_replay_checkpoints(0, 0.0, 1.0, self.events, 0.45, 0.2, 3)
        self.v1 = encode_checkpoint_bundle(
            self.build, 0, 0.0, 1.0, 0.45, 0.2, 3
        ).encoded_bytes

    def migrate(self, **overrides):
        args = dict(
            encoded_v1_bytes=self.v1,
            position_unit="rad",
            velocity_unit="rad/s",
            coordinate_frame_id="joint-1-output",
        )
        args.update(overrides)
        return migrate_v1_checkpoint_bundle_to_v2(**args)

    def test_explicit_v1_to_v2_migration_succeeds(self):
        result = self.migrate()
        self.assertTrue(result.accepted, result.reason)
        self.assertEqual(result.status, "MIGRATION_COMPLETED")

    def test_v2_schema_version_is_explicit(self):
        envelope = json.loads(self.migrate().encoded_bytes)
        self.assertEqual(envelope["schema_version"], V2_SCHEMA_VERSION)

    def test_units_and_coordinate_frame_are_explicit(self):
        semantics = self.migrate().bundle.semantics
        self.assertEqual(semantics.position_unit, "rad")
        self.assertEqual(semantics.velocity_unit, "rad/s")
        self.assertEqual(semantics.timestamp_unit, "ns")
        self.assertEqual(semantics.coordinate_frame_id, "joint-1-output")

    def test_numeric_checkpoint_state_is_preserved(self):
        migrated = self.migrate()
        source = decode_checkpoint_bundle(self.v1)
        for before, after in zip(source.bundle.checkpoints, migrated.bundle.checkpoints):
            self.assertEqual(before.position.hex(), after.position.hex())
            self.assertEqual(before.velocity.hex(), after.velocity.hex())
            self.assertEqual(before.timestamp_ns, after.timestamp_ns)

    def test_source_digest_is_recorded(self):
        source = decode_checkpoint_bundle(self.v1)
        migrated = self.migrate()
        self.assertEqual(migrated.source_payload_sha256, source.payload_sha256)
        self.assertEqual(migrated.bundle.source_payload_sha256, source.payload_sha256)

    def test_migration_id_is_stable(self):
        self.assertEqual(self.migrate().migration_id, MIGRATION_ID)

    def test_migrated_bundle_remains_incremental_replay_compatible(self):
        migrated = self.migrate()
        new_event = MeasurementEvent(4_500_000_000, 10_000_000_000, "enc-A", 99, 4.6)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 11_000_000_000, self.events, new_event,
            migrated.bundle.checkpoints, 0.45, 0.2, 10_000_000_000, 100, 3,
        )
        full = replay_delayed_measurements(
            0, 0.0, 1.0, 11_000_000_000, self.events, new_event,
            0.45, 0.2, 10_000_000_000, 100,
        )
        self.assertTrue(result.accepted, result.reason)
        self.assertTrue(full.accepted, full.reason)
        self.assertAlmostEqual(result.final_position, full.final_position, places=12)
        self.assertAlmostEqual(result.final_velocity, full.final_velocity, places=12)

    def test_v1_decoder_does_not_silently_accept_v2(self):
        migrated = self.migrate()
        result = decode_checkpoint_bundle(migrated.encoded_bytes)
        self.assertEqual(result.status, "UNSUPPORTED_SCHEMA_VERSION")

    def test_migration_does_not_accept_v2_as_v1(self):
        migrated = self.migrate()
        result = self.migrate(encoded_v1_bytes=migrated.encoded_bytes)
        self.assertFalse(result.accepted)

    def test_missing_position_unit_is_rejected(self):
        self.assertEqual(self.migrate(position_unit=None).reason, "invalid_position_unit")

    def test_blank_velocity_unit_is_rejected(self):
        self.assertEqual(self.migrate(velocity_unit=" ").reason, "invalid_velocity_unit")

    def test_missing_coordinate_frame_is_rejected(self):
        self.assertEqual(self.migrate(coordinate_frame_id="").reason, "invalid_coordinate_frame_id")

    def test_unit_label_with_control_character_is_rejected(self):
        self.assertEqual(self.migrate(position_unit="rad\n").reason, "invalid_position_unit")

    def test_unit_label_length_is_bounded(self):
        self.assertEqual(self.migrate(position_unit="x" * 129).reason, "invalid_position_unit")


class V2StrictDecoderTests(unittest.TestCase):
    def setUp(self):
        events = tuple(
            MeasurementEvent(i * 1000, i * 1000 + 10, "enc-A", i, float(i))
            for i in range(1, 6)
        )
        build = build_replay_checkpoints(0, 0.0, 0.0, events, 0.5, 0.25, 2)
        v1 = encode_checkpoint_bundle(build, 0, 0.0, 0.0, 0.5, 0.25, 2).encoded_bytes
        self.v2 = migrate_v1_checkpoint_bundle_to_v2(
            v1, "mm", "mm/s", "linear-axis-X"
        ).encoded_bytes

    def envelope(self):
        return json.loads(self.v2)

    def encode_envelope(self, envelope, recalc=True):
        if recalc:
            envelope["payload_sha256"] = hashlib.sha256(
                _canonical_json_bytes(envelope["payload"])
            ).hexdigest()
        return _canonical_json_bytes(envelope)

    def test_v2_round_trip_decode(self):
        result = decode_v2_checkpoint_bundle(self.v2, expected_model_id="scalar-alpha-beta-cv-v1")
        self.assertTrue(result.accepted, result.reason)
        self.assertEqual(result.bundle.semantics.position_unit, "mm")

    def test_v2_unknown_schema_version_rejected(self):
        envelope = self.envelope()
        envelope["schema_version"] = 3
        result = decode_v2_checkpoint_bundle(
            self.encode_envelope(envelope), expected_model_id="scalar-alpha-beta-cv-v1"
        )
        self.assertEqual(result.status, "UNSUPPORTED_SCHEMA_VERSION")

    def test_v2_duplicate_json_key_rejected(self):
        raw = (
            b'{"payload":{},"payload_sha256":"' + b"0" * 64
            + b'","schema_version":2,"schema_version":2}'
        )
        result = decode_v2_checkpoint_bundle(raw, expected_model_id="scalar-alpha-beta-cv-v1")
        self.assertEqual(result.reason, "duplicate_json_object_key")

    def test_v2_unknown_payload_field_rejected(self):
        envelope = self.envelope()
        envelope["payload"]["new_optional_field"] = "not silently accepted"
        result = decode_v2_checkpoint_bundle(
            self.encode_envelope(envelope), expected_model_id="scalar-alpha-beta-cv-v1"
        )
        self.assertEqual(result.reason, "invalid_v2_payload_fields")

    def test_v2_payload_checksum_rejected(self):
        envelope = self.envelope()
        envelope["payload"]["state_semantics"]["position_unit"] = "deg"
        result = decode_v2_checkpoint_bundle(
            self.encode_envelope(envelope, recalc=False),
            expected_model_id="scalar-alpha-beta-cv-v1",
        )
        self.assertEqual(result.status, "CHECKSUM_MISMATCH")

    def test_v2_source_v1_payload_digest_mismatch_rejected(self):
        envelope = self.envelope()
        envelope["payload"]["checkpoints"][1]["position_hex"] = float(999).hex()
        result = decode_v2_checkpoint_bundle(
            self.encode_envelope(envelope, recalc=True),
            expected_model_id="scalar-alpha-beta-cv-v1",
        )
        self.assertEqual(result.status, "CHECKSUM_MISMATCH")
        self.assertEqual(result.reason, "source_v1_payload_digest_mismatch")

    def test_v2_migration_id_mismatch_rejected(self):
        envelope = self.envelope()
        envelope["payload"]["migration"]["migration_id"] = "other-migration"
        result = decode_v2_checkpoint_bundle(
            self.encode_envelope(envelope), expected_model_id="scalar-alpha-beta-cv-v1"
        )
        self.assertEqual(result.reason, "unsupported_migration_id")

    def test_v2_timestamp_unit_is_fixed_to_nanoseconds(self):
        envelope = self.envelope()
        envelope["payload"]["state_semantics"]["timestamp_unit"] = "us"
        result = decode_v2_checkpoint_bundle(
            self.encode_envelope(envelope), expected_model_id="scalar-alpha-beta-cv-v1"
        )
        self.assertEqual(result.reason, "unsupported_timestamp_unit")

    def test_v2_model_id_mismatch_rejected(self):
        result = decode_v2_checkpoint_bundle(self.v2, expected_model_id="other-model")
        self.assertEqual(result.status, "MODEL_VERSION_MISMATCH")

    def test_v2_source_version_metadata_rejected(self):
        envelope = self.envelope()
        envelope["payload"]["migration"]["source_schema_version"] = True
        result = decode_v2_checkpoint_bundle(
            self.encode_envelope(envelope), expected_model_id="scalar-alpha-beta-cv-v1"
        )
        self.assertEqual(result.reason, "invalid_migration_source_version")

    def test_v2_noncanonical_envelope_rejected(self):
        raw = self.v2.replace(b'{"payload":', b'{ "payload":', 1)
        result = decode_v2_checkpoint_bundle(raw, expected_model_id="scalar-alpha-beta-cv-v1")
        self.assertEqual(result.reason, "noncanonical_envelope_encoding")

    def test_v2_payload_size_limit_rejected(self):
        result = decode_v2_checkpoint_bundle(
            self.v2, expected_model_id="scalar-alpha-beta-cv-v1",
            max_payload_bytes=len(self.v2) - 1,
        )
        self.assertEqual(result.reason, "encoded_payload_limit_exceeded")


if __name__ == "__main__":
    unittest.main()

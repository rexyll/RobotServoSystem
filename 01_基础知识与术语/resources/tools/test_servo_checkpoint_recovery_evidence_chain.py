import json
import os
import tempfile
import unittest
from pathlib import Path

import servo_motor_thermal_profile_bootstrap_precision as production
from test_servo_motor_thermal_profile_bootstrap_precision import _case


def capture_evidence(checkpoint_path):
    raw = checkpoint_path.read_bytes()
    payload = json.loads(raw.decode("utf-8"))
    info = checkpoint_path.stat()
    return {
        "evidence_version": 1,
        "checkpoint_path": str(checkpoint_path.resolve()),
        "checkpoint_sha256": __import__("hashlib").sha256(raw).hexdigest(),
        "device": info.st_dev,
        "inode": info.st_ino,
        "size_bytes": info.st_size,
        "format_version": payload["format_version"],
        "run_definition_sha256": payload["run_definition_sha256"],
        "source_fingerprint_sha256": payload["source_fingerprint_sha256"],
        "status": payload["status"],
        "resume_count": payload["resume_count"],
        "replicate_attempt_count": sum(
            len(state.get("attempt_records", []))
            for state in payload["replicate_cache"].values()
        ),
        "payload_integrity_sha256": payload["integrity_sha256"],
    }


def verify_evidence(checkpoint_path, evidence):
    raw = checkpoint_path.read_bytes()
    info = checkpoint_path.stat()
    payload = json.loads(raw.decode("utf-8"))
    observed = {
        "checkpoint_path": str(checkpoint_path.resolve()),
        "checkpoint_sha256": __import__("hashlib").sha256(raw).hexdigest(),
        "device": info.st_dev,
        "inode": info.st_ino,
        "size_bytes": info.st_size,
        "format_version": payload.get("format_version"),
        "run_definition_sha256": payload.get("run_definition_sha256"),
        "source_fingerprint_sha256": payload.get("source_fingerprint_sha256"),
        "status": payload.get("status"),
        "resume_count": payload.get("resume_count"),
        "replicate_attempt_count": sum(
            len(state.get("attempt_records", []))
            for state in payload.get("replicate_cache", {}).values()
        ),
        "payload_integrity_sha256": payload.get("integrity_sha256"),
    }
    return all(evidence.get(key) == value for key, value in observed.items())


class CheckpointRecoveryEvidenceChainTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX inode identity and flock")
    def test_evidence_is_bound_to_exact_checkpoint_snapshot_and_loader_result(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint_path = root / "checkpoint.json"
            case = _case()
            with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
                checkpoint, resumed = production._load_or_create_checkpoint(
                    checkpoint_path, case, parent_dir_fd=parent_fd
                )
                self.assertFalse(resumed)
                production._save_checkpoint_atomic(
                    checkpoint_path, checkpoint, parent_dir_fd=parent_fd
                )

            evidence = capture_evidence(checkpoint_path)
            evidence_path = root / "recovery-evidence.json"
            evidence_path.write_text(json.dumps(evidence, sort_keys=True), encoding="utf-8")
            self.assertTrue(verify_evidence(checkpoint_path, json.loads(
                evidence_path.read_text(encoding="utf-8")
            )))

            with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
                restored, resumed = production._load_or_create_checkpoint(
                    checkpoint_path, case, parent_dir_fd=parent_fd
                )
            self.assertTrue(resumed)
            self.assertEqual(restored["format_version"], evidence["format_version"])
            self.assertEqual(restored["run_definition_sha256"], evidence["run_definition_sha256"])
            self.assertEqual(restored["source_fingerprint_sha256"], evidence["source_fingerprint_sha256"])
            self.assertEqual(restored["resume_count"], evidence["resume_count"] + 1)
            self.assertEqual(restored["status"], "IN_PROGRESS")
            self.assertEqual(
                sum(len(x.get("attempt_records", [])) for x in restored["replicate_cache"].values()),
                evidence["replicate_attempt_count"],
            )

            # Byte-identical replacement preserves the content digest but changes
            # the filesystem object identity; old evidence must not certify it.
            old_file = checkpoint_path.open("rb")
            try:
                replacement = root / "replacement.tmp"
                replacement.write_bytes(checkpoint_path.read_bytes())
                os.replace(replacement, checkpoint_path)
                self.assertEqual(
                    __import__("hashlib").sha256(checkpoint_path.read_bytes()).hexdigest(),
                    evidence["checkpoint_sha256"],
                )
                self.assertNotEqual(checkpoint_path.stat().st_ino, evidence["inode"])
                self.assertFalse(verify_evidence(checkpoint_path, evidence))
            finally:
                old_file.close()

    @unittest.skipUnless(os.name == "posix", "requires POSIX flock")
    def test_tampering_and_run_definition_mismatch_are_distinct_rejection_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint_path = root / "checkpoint.json"
            case = _case()
            with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
                checkpoint, _ = production._load_or_create_checkpoint(
                    checkpoint_path, case, parent_dir_fd=parent_fd
                )
                production._save_checkpoint_atomic(
                    checkpoint_path, checkpoint, parent_dir_fd=parent_fd
                )
            evidence = capture_evidence(checkpoint_path)

            payload = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            payload["resume_count"] += 1
            checkpoint_path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertFalse(verify_evidence(checkpoint_path, evidence))
            with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
                with self.assertRaisesRegex(ValueError, "integrity check failed"):
                    production._load_or_create_checkpoint(
                        checkpoint_path, case, parent_dir_fd=parent_fd
                    )

            # Recreate a valid checkpoint, then change only the run definition.
            checkpoint_path.unlink()
            with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
                checkpoint, _ = production._load_or_create_checkpoint(
                    checkpoint_path, case, parent_dir_fd=parent_fd
                )
                production._save_checkpoint_atomic(
                    checkpoint_path, checkpoint, parent_dir_fd=parent_fd
                )
            incompatible_case = dict(case)
            # Alter the run definition without changing schedule constraints,
            # so the loader's run-definition fingerprint check is the first
            # applicable rejection path.
            incompatible_case["evidence_chain_test_marker"] = "different-run"
            with production._checkpoint_lock(checkpoint_path, incompatible_case) as parent_fd:
                with self.assertRaisesRegex(ValueError, "run definition"):
                    production._load_or_create_checkpoint(
                        checkpoint_path, incompatible_case, parent_dir_fd=parent_fd
                    )


if __name__ == "__main__":
    unittest.main()

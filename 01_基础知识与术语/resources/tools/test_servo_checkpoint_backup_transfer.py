import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import servo_motor_thermal_profile_bootstrap_precision as production
from test_servo_motor_thermal_profile_bootstrap_precision import _case
from test_servo_checkpoint_trusted_backup_rehearsal import _CHILD, _manifest, _verify_manifest


class CheckpointBackupTransferTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX flock and process exit semantics")
    def test_interrupted_duplicate_and_verified_receiver_transfer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            receiver = root / "receiver"
            source.mkdir()
            receiver.mkdir()
            case_path = source / "case.json"
            case = _case()
            case_path.write_text(json.dumps(case), encoding="utf-8")
            primary = source / "checkpoint.json"
            output = source / "source-result.json"
            tool_dir = str(Path(production.__file__).resolve().parent)
            env = dict(os.environ)
            env["PYTHONPATH"] = tool_dir + os.pathsep + env.get("PYTHONPATH", "")

            def child(checkpoint, result, crash_at=0, exit_code=0):
                return subprocess.run(
                    [sys.executable, "-c", _CHILD, str(case_path), str(checkpoint),
                     str(result), str(crash_at), str(exit_code)],
                    cwd=str(source), env=env, capture_output=True, text=True, timeout=180,
                )

            crashed = child(primary, output, 7, 86)
            self.assertEqual(crashed.returncode, 86, (crashed.stdout, crashed.stderr))
            self.assertFalse(output.exists())
            backup = source / "trusted-backup.json"
            shutil.copy2(primary, backup)
            manifest = _manifest(backup)
            chunk_size = 256
            transfer_part = receiver / "checkpoint.json.part"
            receiver_final = receiver / "checkpoint.json"

            # Simulate a broken connection after a prefix of the byte stream.
            raw = backup.read_bytes()
            with transfer_part.open("wb") as stream:
                stream.write(raw[:chunk_size * 2])
                stream.flush()
                os.fsync(stream.fileno())
            self.assertTrue(transfer_part.exists())
            self.assertFalse(receiver_final.exists())
            self.assertLess(transfer_part.stat().st_size, manifest["size_bytes"])

            # Retry from byte zero into a fresh staging file; partial data is never trusted.
            transfer_part.unlink()
            with transfer_part.open("wb") as stream:
                for offset in range(0, len(raw), chunk_size):
                    stream.write(raw[offset:offset + chunk_size])
                stream.flush()
                os.fsync(stream.fileno())
            received = transfer_part.read_bytes()
            self.assertEqual(hashlib.sha256(received).hexdigest(), manifest["sha256"])
            self.assertEqual(len(received), manifest["size_bytes"])
            self.assertTrue(_verify_manifest(backup, manifest, case))
            os.replace(transfer_part, receiver_final)
            self.assertTrue(_verify_manifest(receiver_final, manifest, case))

            # A duplicate delivery must be idempotent and must not overwrite a valid copy.
            existing = receiver_final.read_bytes()
            duplicate_part = receiver / "duplicate.part"
            duplicate_part.write_bytes(raw)
            self.assertEqual(hashlib.sha256(duplicate_part.read_bytes()).hexdigest(), manifest["sha256"])
            if receiver_final.exists():
                duplicate_part.unlink()
            self.assertEqual(receiver_final.read_bytes(), existing)
            self.assertFalse(duplicate_part.exists())

            # Corrupt payload is rejected before promotion; the verified final remains intact.
            corrupt_part = receiver / "corrupt.part"
            corrupted = bytearray(raw)
            corrupted[len(corrupted) // 2] ^= 0x01
            corrupt_part.write_bytes(corrupted)
            self.assertNotEqual(hashlib.sha256(corrupt_part.read_bytes()).hexdigest(), manifest["sha256"])
            corrupt_part.unlink()
            self.assertEqual(receiver_final.read_bytes(), existing)

            # Receiver independently checks run definition, source fingerprint and environment,
            # then invokes the production loader under the production lock.
            receiver_case = receiver / "case.json"
            receiver_case.write_text(json.dumps(case), encoding="utf-8")
            self.assertTrue(_verify_manifest(receiver_final, manifest, case))
            with production._checkpoint_lock(receiver_final, case) as parent_fd:
                restored, resumed = production._load_or_create_checkpoint(
                    receiver_final, case, parent_dir_fd=parent_fd
                )
                self.assertTrue(resumed)
                self.assertEqual(restored["run_definition_sha256"], manifest["run_definition_sha256"])
                self.assertEqual(restored["source_fingerprint_sha256"], manifest["source_fingerprint_sha256"])
                self.assertEqual(restored["environment"], manifest["environment"])
                self.assertEqual(restored["resume_count"], manifest["resume_count"] + 1)

            receiver_output = receiver / "receiver-result.json"
            receiver_run = subprocess.run(
                [sys.executable, "-c", _CHILD, str(receiver_case), str(receiver_final),
                 str(receiver_output), "0", "0"],
                cwd=str(receiver), env=env, capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(receiver_run.returncode, 0, (receiver_run.stdout, receiver_run.stderr))
            self.assertTrue(receiver_output.exists())
            receiver_checkpoint = json.loads(receiver_final.read_text(encoding="utf-8"))
            self.assertEqual(receiver_checkpoint["status"], "COMPLETED")
            self.assertEqual(len(receiver_checkpoint["replicate_cache"]["a".ljust(64, "a")]["attempt_records"]), 20)

            baseline_output = source / "baseline-result.json"
            baseline = subprocess.run(
                [sys.executable, "-c", _CHILD, str(case_path), "-", str(baseline_output), "0", "0"],
                cwd=str(source), env=env, capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(baseline.returncode, 0, (baseline.stdout, baseline.stderr))
            recovered = json.loads(receiver_output.read_text(encoding="utf-8"))
            expected = json.loads(baseline_output.read_text(encoding="utf-8"))
            self.assertEqual(recovered["attempt_records"], expected["attempt_records"])
            self.assertEqual(recovered["rng_state"], expected["rng_state"])
            self.assertEqual(recovered["observed"], expected["observed"])
            self.assertEqual(recovered["bootstrap_statistics_count"], expected["bootstrap_statistics_count"])
            self.assertEqual(backup.read_bytes(), raw)
            self.assertTrue(_verify_manifest(backup, manifest, case))


if __name__ == "__main__":
    unittest.main()

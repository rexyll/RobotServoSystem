import hashlib
import json
import os
import stat
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from prepare_servo_run_directory import create_run_directory


class ServoRunDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.root = Path(self.tempdir.name)
        self.source = self.root / "input.json"
        self.source_bytes = (
            b'{\n  "case_id": "SYN/thermal:case A",\n'
            b'  "bootstrap_replicate_schedule": [20, 22]\n}\n'
        )
        self.source.write_bytes(self.source_bytes)

    def test_creates_unique_layout_manifest_and_exact_input_snapshot(self):
        fixed_now = datetime(2026, 12, 13, 8, 30, 15, 123456, tzinfo=timezone.utc)
        result = create_run_directory(
            self.root / "runs",
            self.source,
            now=fixed_now,
            token_factory=lambda: "0123456789ab",
        )
        run_dir = Path(result["run_directory"])
        self.assertTrue(run_dir.is_dir())
        self.assertEqual(run_dir.name, result["run_directory_id"])
        self.assertEqual(Path(result["input_json"]).read_bytes(), self.source_bytes)
        self.assertEqual(
            result["input_json_sha256"],
            hashlib.sha256(self.source_bytes).hexdigest(),
        )

        expected_directories = (
            "input", "checkpoint", "output", "logs", "metadata"
        )
        for name in expected_directories:
            self.assertTrue((run_dir / name).is_dir(), name)
        self.assertEqual(
            Path(result["checkpoint"]),
            run_dir / "checkpoint" / "bootstrap-checkpoint.json",
        )
        self.assertEqual(
            Path(result["output_json"]),
            run_dir / "output" / "result.json",
        )
        self.assertFalse(Path(result["checkpoint"]).exists())
        self.assertFalse(Path(result["output_json"]).exists())

        manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
        self.assertEqual(manifest["format"], "servo-run-directory-manifest")
        self.assertEqual(manifest["version"], 1)
        self.assertEqual(manifest["run_directory_id"], result["run_directory_id"])
        self.assertEqual(manifest["case_id"], "SYN/thermal:case A")
        self.assertEqual(manifest["created_at_utc"], "2026-12-13T08:30:15.123456Z")
        self.assertEqual(manifest["input_json_sha256"], result["input_json_sha256"])
        self.assertEqual(manifest["layout"]["input_json"], "input/case.json")
        self.assertEqual(manifest["layout"]["checkpoint"], "checkpoint/bootstrap-checkpoint.json")
        self.assertEqual(manifest["layout"]["output_json"], "output/result.json")

    def test_retries_directory_name_collision_using_exclusive_mkdir(self):
        fixed_now = datetime(2026, 12, 13, tzinfo=timezone.utc)
        runs_root = self.root / "runs"
        runs_root.mkdir()
        collision = runs_root / "20261213T000000.000000Z_syn-thermal-case-a_aabbccddeeff"
        collision.mkdir()
        tokens = iter(("aabbccddeeff", "001122334455"))
        result = create_run_directory(
            runs_root,
            self.source,
            now=fixed_now,
            token_factory=lambda: next(tokens),
            max_attempts=2,
        )
        self.assertNotEqual(Path(result["run_directory"]), collision)
        self.assertTrue(Path(result["run_directory"]).is_dir())
        self.assertTrue(collision.is_dir())

    def test_same_case_and_timestamp_get_distinct_run_ids(self):
        fixed_now = datetime(2026, 12, 13, tzinfo=timezone.utc)
        tokens = iter(("111111111111", "222222222222"))
        first = create_run_directory(
            self.root / "runs", self.source, now=fixed_now,
            token_factory=lambda: next(tokens),
        )
        second = create_run_directory(
            self.root / "runs", self.source, now=fixed_now,
            token_factory=lambda: next(tokens),
        )
        self.assertNotEqual(first["run_directory_id"], second["run_directory_id"])
        self.assertNotEqual(first["checkpoint"], second["checkpoint"])
        self.assertNotEqual(first["output_json"], second["output_json"])

    def test_rejects_invalid_json_before_creating_runs_root(self):
        self.source.write_text("{invalid", encoding="utf-8")
        runs_root = self.root / "must-not-exist"
        with self.assertRaisesRegex(ValueError, "valid UTF-8 JSON"):
            create_run_directory(runs_root, self.source)
        self.assertFalse(runs_root.exists())

    def test_rejects_non_object_json_root(self):
        self.source.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "root must be an object"):
            create_run_directory(self.root / "runs", self.source)

    def test_rejects_naive_clock_and_invalid_token(self):
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            create_run_directory(
                self.root / "runs",
                self.source,
                now=datetime(2026, 12, 13),
            )
        with self.assertRaisesRegex(ValueError, "12 lowercase hex"):
            create_run_directory(
                self.root / "runs",
                self.source,
                token_factory=lambda: "not-a-token",
            )

    def test_cleans_partial_run_directory_when_manifest_write_fails(self):
        with patch(
            "prepare_servo_run_directory._write_private_file",
            side_effect=[None, OSError("injected manifest write failure")],
        ):
            with self.assertRaisesRegex(OSError, "manifest write failure"):
                create_run_directory(
                    self.root / "runs",
                    self.source,
                    token_factory=lambda: "abcdefabcdef",
                )
        run_root = self.root / "runs"
        self.assertTrue(run_root.is_dir())
        self.assertEqual(list(run_root.iterdir()), [])

    @unittest.skipUnless(os.name == "posix", "POSIX permission bits required")
    def test_run_directories_and_files_are_owner_only(self):
        result = create_run_directory(
            self.root / "runs",
            self.source,
            token_factory=lambda: "fedcba987654",
        )
        run_dir = Path(result["run_directory"])
        for directory in (
            run_dir,
            run_dir / "input",
            run_dir / "checkpoint",
            run_dir / "output",
            run_dir / "logs",
            run_dir / "metadata",
        ):
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
        for file_path in (Path(result["input_json"]), Path(result["manifest"])):
            self.assertEqual(stat.S_IMODE(file_path.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()

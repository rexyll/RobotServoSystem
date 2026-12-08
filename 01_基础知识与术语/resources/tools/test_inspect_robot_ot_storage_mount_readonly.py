from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from inspect_robot_ot_storage_mount_readonly import (
    collect_inventory,
    parse_mountinfo_text,
    redact_mount_options,
    redact_mount_source,
    select_mount_for_path,
    write_report,
)


class ReadOnlyStorageInventoryTests(unittest.TestCase):
    def mount_line(self, mount_point: str, *, mount_id: str = "40", fs_type: str = "ext4") -> str:
        escaped = (
            mount_point.replace("\\", r"\134")
            .replace(" ", r"\040")
            .replace("\t", r"\011")
            .replace("\n", r"\012")
        )
        return f"{mount_id} 30 8:1 / {escaped} rw,relatime shared:1 - {fs_type} /dev/test rw,errors=remount-ro\n"

    def test_mountinfo_parser_decodes_escaped_mountpoint(self) -> None:
        parsed = parse_mountinfo_text(self.mount_line("/mnt/robot servo", fs_type="xfs"))
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["mount_point"], "/mnt/robot servo")
        self.assertEqual(parsed[0]["filesystem_type"], "xfs")
        self.assertEqual(parsed[0]["optional_fields"], ["shared:1"])

    def test_longest_matching_mount_is_selected(self) -> None:
        text = self.mount_line("/", mount_id="1") + self.mount_line("/mnt", mount_id="2") + self.mount_line("/mnt/data", mount_id="3")
        mounts = parse_mountinfo_text(text)
        selected = select_mount_for_path(Path("/mnt/data/collector"), mounts)
        self.assertEqual(selected["mount_id"], "3")

    def test_mount_options_redact_secret_values(self) -> None:
        value = redact_mount_options("rw,username=svc,password=hunter2,token=abc,relatime")
        self.assertEqual(value, "rw,username=<redacted>,password=<redacted>,token=<redacted>,relatime")
        self.assertNotIn("hunter2", value)
        self.assertNotIn("abc", value)

    def test_mount_source_redacts_inline_userinfo(self) -> None:
        value = redact_mount_source("https://user:secret@example.invalid/bucket")
        self.assertEqual(value, "https://<redacted>@example.invalid/bucket")
        self.assertNotIn("secret", value)

    def test_invalid_mountinfo_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            parse_mountinfo_text("this is not mountinfo")

    def test_inventory_collects_read_only_host_metadata(self) -> None:
        with tempfile.TemporaryDirectory(prefix="robot-ot-ro-") as root:
            target = Path(root) / "collector"
            target.mkdir()
            mountinfo = Path(root) / "mountinfo"
            mountinfo.write_text(self.mount_line(str(target), fs_type="tmpfs"), encoding="utf-8")
            os_release = Path(root) / "os-release"
            os_release.write_text('NAME="Fixture Linux"\nVERSION_ID="1"\n', encoding="utf-8")
            report = collect_inventory(
                target,
                mountinfo_path=mountinfo,
                os_release_path=os_release,
                environment="TEST_FIXTURE",
                profile_id="TEST-01",
            )
        self.assertEqual(report["task_id"], "56.175")
        self.assertEqual(report["evidence_class"], "READ_ONLY_HOST_OBSERVATION")
        self.assertEqual(report["host"]["os_release"]["NAME"], "Fixture Linux")
        self.assertEqual(report["target"]["mount"]["filesystem_type"], "tmpfs")
        self.assertGreater(report["target"]["filesystem_capacity"]["total_bytes"], 0)
        self.assertIn("available_bytes_unprivileged", report["target"]["filesystem_capacity"])
        self.assertFalse(report["scope"]["target_directory_write_attempted"])
        self.assertFalse(report["process_context"]["collector_service_identity_verified"])
        self.assertEqual(report["not_discovered"]["fsync_durability_semantics"], "UNKNOWN_REQUIRES_VENDOR_AND_STACK_EVIDENCE")

    def test_missing_path_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError, "cannot be resolved"):
                collect_inventory(Path(root) / "does-not-exist")

    def test_file_path_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            file_path = Path(root) / "file"
            file_path.write_text("fixture", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not a directory"):
                collect_inventory(file_path)

    def test_output_inside_target_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            target = Path(root)
            with self.assertRaisesRegex(ValueError, "must not be inside"):
                write_report({"ok": True}, target / "inventory.json", target)

    def test_output_on_same_filesystem_device_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            target = parent / "collector"
            evidence = parent / "evidence"
            target.mkdir()
            evidence.mkdir()
            self.assertEqual(target.stat().st_dev, evidence.stat().st_dev)
            with self.assertRaisesRegex(ValueError, "different filesystem device"):
                write_report({"ok": True}, evidence / "run.json", target)

    def test_report_is_created_exclusively_on_separate_device(self) -> None:
        shared_memory = Path("/dev/shm")
        if not shared_memory.is_dir():
            self.skipTest("/dev/shm is unavailable on this runner")
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / "collector"
            target.mkdir()
            with tempfile.TemporaryDirectory(dir=shared_memory) as evidence_root:
                evidence = Path(evidence_root)
                if target.stat().st_dev == evidence.stat().st_dev:
                    self.skipTest("/dev/shm does not expose a different device on this runner")
                output = evidence / "run.json"
                write_report({"scope": {"target_directory_mutated": False}}, output, target)
                data = json.loads(output.read_text(encoding="utf-8"))
                self.assertFalse(data["scope"]["target_directory_mutated"])
                self.assertEqual(list(target.iterdir()), [])
                with self.assertRaises(FileExistsError):
                    write_report({"second": True}, output, target)


if __name__ == "__main__":
    unittest.main()

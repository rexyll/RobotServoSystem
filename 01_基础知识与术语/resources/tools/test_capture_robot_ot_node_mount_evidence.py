from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from capture_robot_ot_node_mount_evidence import (
    _container_id_value,
    collect_evidence,
    parse_mountinfo,
    select_mount,
    validate_absolute_path,
    write_report,
)


def mount_line(mount_id, parent_id, device, mount_point, fs_type="ext4", source="/dev/mock", options="rw,relatime"):
    return f"{mount_id} {parent_id} {device} / {mount_point} {options} shared:1 - {fs_type} {source} rw\n"


def proc_stat(pid, start_ticks=12345):
    after = ["S"] + ["0"] * 18 + [str(start_ticks)] + ["0"] * 5
    return f"{pid} (collector process) " + " ".join(after) + "\n"


class NodeMountEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "proc"
        self.root.mkdir()
        self.container_id = "a" * 64
        self.process_pid = 321
        self.node_target = "/var/lib/otelcol"
        self.container_target = "/var/lib/otel"
        self._proc_entry(1, host=True)
        self._proc_entry(self.process_pid, host=False)
        (self.root / "self" / "ns").mkdir(parents=True)
        for name, value in (("pid", "pid:[10]"), ("mnt", "mnt:[20]")):
            (self.root / "self" / "ns" / name).symlink_to(value)
        self.machine_id = Path(self.temp.name) / "machine-id"
        self.machine_id.write_text("machine-id-private\n")
        self.hostname = Path(self.temp.name) / "hostname"
        self.hostname.write_text("node-private-name\n")
        self.kwargs = dict(
            proc_root=self.root,
            process_pid=self.process_pid,
            node_name="worker-a",
            pod_uid="pod-uid-001",
            pod_namespace="monitoring",
            pod_name="otel-collector-0",
            container_name="collector",
            container_id=f"containerd://{self.container_id}",
            volume_name="data",
            container_mount_path=self.container_target,
            container_mount_propagation="None",
            container_mount_read_only=False,
            host_target_path=self.node_target,
            cri_process_evidence_ref="evidence://cri/PID-lookup-1",
            node_identity_evidence_ref="evidence://node/identity-1",
            proc1_identity_evidence_ref="evidence://node/proc1-1",
            mount_mapping_evidence_ref="evidence://node/mount-map-1",
            reviewed_by="operator-a",
            machine_id_path=self.machine_id,
            hostname_path=self.hostname,
        )

    def tearDown(self):
        self.temp.cleanup()

    def _proc_entry(self, pid, host):
        base = self.root / str(pid)
        for sub in ("ns", "root/var/lib/otelcol", "root/var/lib/otel"):
            (base / sub).mkdir(parents=True, exist_ok=True)
        (base / "stat").write_text(proc_stat(pid))
        (base / "status").write_text("Name:\\tcollector\nUid:\\t1000\\t1001\\t1001\\t1001\nGid:\\t2000\\t2001\\t2001\\t2001\n")
        (base / "cgroup").write_text(f"0::/kubepods.slice/cri-containerd-{self.container_id}.scope\n")
        (base / "ns" / "pid").symlink_to("pid:[10]" if host else "pid:[30]")
        (base / "ns" / "mnt").symlink_to("mnt:[20]" if host else "mnt:[40]")
        host_dev = os.stat(base / "root" / self.node_target.lstrip("/")).st_dev
        host_device = f"{os.major(host_dev)}:{os.minor(host_dev)}"
        content = mount_line(1, 0, host_device, "/") + mount_line(2 if host else 3, 1, host_device, "/var/lib")
        (base / "mountinfo").write_text(content)

    def test_collects_host_and_container_mount_views(self):
        report, devices = collect_evidence(**self.kwargs)
        self.assertEqual(report["task_id"], "56.178")
        self.assertEqual(report["node_host_view"]["target"]["selected_mount"]["mount_point"], "/var/lib")
        self.assertEqual(report["container_process_view"]["target"]["selected_mount"]["mount_point"], "/var/lib")
        self.assertEqual(len(devices), 1)
        self.assertFalse(report["production_release_authorized"])
        self.assertEqual(report["container_identity"]["container_mount_propagation"], "None")
        self.assertFalse(report["container_identity"]["container_mount_read_only"])

    def test_container_mount_path_is_not_assumed_equal_to_host_path(self):
        report, _ = collect_evidence(**self.kwargs)
        self.assertNotEqual(report["container_process_view"]["target"]["path_in_process_root"],
                            report["node_host_view"]["target"]["path_in_process_root"])
        self.assertFalse(report["mapping"]["container_mount_path_assumed_equal_to_host_path"])

    def test_namespace_ids_are_hashed_and_comparison_is_recorded(self):
        report, _ = collect_evidence(**self.kwargs)
        self.assertTrue(report["namespace_context"]["observer_pid_namespace_matches_proc1"])
        self.assertFalse(report["namespace_context"]["target_process_mount_namespace_matches_proc1"])
        self.assertEqual(len(report["namespace_context"]["target_process_mount_namespace_id_sha256"]), 64)
        self.assertNotIn("mnt:[40]", json.dumps(report))

    def test_cgroup_container_id_is_matched_but_not_exported(self):
        report, _ = collect_evidence(**self.kwargs)
        cgroup = report["container_identity"]["cgroup_container_id_observation"]
        self.assertEqual(cgroup["state"], "MATCHED")
        self.assertNotIn(self.container_id, json.dumps(report))

    def test_machine_id_and_hostname_are_hashed(self):
        report, _ = collect_evidence(**self.kwargs)
        encoded = json.dumps(report)
        self.assertNotIn("machine-id-private", encoded)
        self.assertNotIn("node-private-name", encoded)
        self.assertEqual(report["node_identity"]["machine_id_sha256"],
                         hashlib.sha256(b"machine-id-private").hexdigest())

    def test_mount_source_is_hashed_not_exported(self):
        report, _ = collect_evidence(**self.kwargs)
        encoded = json.dumps(report)
        self.assertNotIn("/dev/mock", encoded)
        self.assertTrue(report["node_host_view"]["target"]["selected_mount"]["source_sha256"])

    def test_sensitive_mount_options_are_redacted(self):
        records = parse_mountinfo(mount_line(1, 0, "8:1", "/", options="rw,password=secret,token=abc"))
        self.assertEqual(records[0]["mount_options"], "rw,password=<redacted>,token=<redacted>")

    def test_mountinfo_escape_is_decoded(self):
        records = parse_mountinfo(mount_line(1, 0, "8:1", "/mnt/a\\040b"))
        self.assertEqual(records[0]["mount_point"], "/mnt/a b")

    def test_malformed_mountinfo_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing separator"):
            parse_mountinfo("invalid mount record\n")

    def test_deepest_mount_is_selected(self):
        records = parse_mountinfo(mount_line(1, 0, "8:1", "/") + mount_line(2, 1, "8:2", "/var/lib"))
        self.assertEqual(select_mount("/var/lib/otel", records)["mount_id"], "2")

    def test_mount_lookup_does_not_match_prefix_sibling(self):
        records = parse_mountinfo(mount_line(1, 0, "8:1", "/var/lib"))
        with self.assertRaises(ValueError):
            select_mount("/var/library/file", records)

    def test_cgroup_id_mismatch_is_a_finding(self):
        report, _ = collect_evidence(**dict(self.kwargs, container_id="b" * 64))
        self.assertIn("CGROUP_CONTAINER_ID_MISMATCH", [x["code"] for x in report["findings"]])

    def test_missing_cgroup_id_is_unknown_not_failure(self):
        (self.root / str(self.process_pid) / "cgroup").write_text("0::/kubepods.slice/pod.scope\n")
        report, _ = collect_evidence(**self.kwargs)
        self.assertEqual(report["container_identity"]["cgroup_container_id_observation"]["state"], "NOT_OBSERVED")
        self.assertNotIn("CGROUP_CONTAINER_ID_MISMATCH", [x["code"] for x in report["findings"]])

    def test_container_runtime_prefix_is_normalized(self):
        self.assertEqual(_container_id_value("containerd://" + "C" * 64), "c" * 64)

    def test_invalid_container_id_is_rejected(self):
        with self.assertRaises(ValueError):
            _container_id_value("runtime://short")

    def test_pid_one_is_not_allowed_as_target_process(self):
        with self.assertRaisesRegex(ValueError, "greater than 1"):
            collect_evidence(**dict(self.kwargs, process_pid=1))

    def test_unknown_mount_propagation_value_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "container_mount_propagation"):
            collect_evidence(**dict(self.kwargs, container_mount_propagation="GUESS"))

    def test_missing_evidence_reference_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "cri_process_evidence_ref"):
            collect_evidence(**dict(self.kwargs, cri_process_evidence_ref=""))

    def test_relative_container_path_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "absolute path"):
            collect_evidence(**dict(self.kwargs, container_mount_path="var/lib/otel"))

    def test_parent_traversal_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "parent traversal"):
            validate_absolute_path("/var/lib/../etc", "target")

    def test_dot_segments_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "normalized"):
            validate_absolute_path("/var/./lib", "target")

    def test_missing_process_mountinfo_is_rejected(self):
        (self.root / str(self.process_pid) / "mountinfo").unlink()
        with self.assertRaisesRegex(ValueError, "mountinfo"):
            collect_evidence(**self.kwargs)

    def test_process_starttime_change_is_detected(self):
        original = Path.read_text
        target = str(self.root / str(self.process_pid) / "stat")
        calls = {target: 0}
        def changing_read(path, *args, **kwargs):
            if str(path) == target:
                calls[target] += 1
                return proc_stat(self.process_pid, 100 + calls[target])
            return original(path, *args, **kwargs)
        with mock.patch.object(Path, "read_text", changing_read):
            report, _ = collect_evidence(**self.kwargs)
        self.assertIn("PROCESS_PID_REUSED_DURING_COLLECTION", [x["code"] for x in report["findings"]])

    def test_host_pid1_starttime_change_is_detected(self):
        original = Path.read_text
        target = str(self.root / "1" / "stat")
        calls = {target: 0}
        def changing_read(path, *args, **kwargs):
            if str(path) == target:
                calls[target] += 1
                return proc_stat(1, 100 + calls[target])
            return original(path, *args, **kwargs)
        with mock.patch.object(Path, "read_text", changing_read):
            report, _ = collect_evidence(**self.kwargs)
        self.assertIn("PROC1_PID_REUSED_DURING_COLLECTION", [x["code"] for x in report["findings"]])

    def test_output_parent_same_device_as_target_is_rejected(self):
        report, devices = collect_evidence(**self.kwargs)
        with self.assertRaisesRegex(ValueError, "different filesystem device"):
            write_report(report, Path(self.temp.name) / "same-device.json", devices)

    def test_output_created_exclusively_with_private_mode_on_other_device(self):
        if not Path("/dev/shm").is_dir():
            self.skipTest("/dev/shm unavailable")
        report, devices = collect_evidence(**self.kwargs)
        with tempfile.TemporaryDirectory(dir="/dev/shm") as output_dir:
            path = Path(output_dir) / "evidence.json"
            write_report(report, path, devices)
            self.assertEqual(json.loads(path.read_text())["task_id"], "56.178")
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                write_report(report, path, devices)

    def test_target_file_instead_of_directory_is_flagged(self):
        target = self.root / str(self.process_pid) / "root" / "var" / "lib" / "otel"
        target.rmdir()
        target.write_text("x")
        report, _ = collect_evidence(**self.kwargs)
        self.assertIn("OBSERVED_TARGET_NOT_DIRECTORY", [x["code"] for x in report["findings"]])

    def test_output_device_separation_is_not_reported_as_failure_domain(self):
        report, _ = collect_evidence(**self.kwargs)
        self.assertTrue(any("not an independent storage failure domain" in x for x in report["limitations"]))

    def test_scope_proves_no_namespace_switch_or_runtime_calls(self):
        report, _ = collect_evidence(**self.kwargs)
        self.assertEqual(report["scope"]["network_calls"], 0)
        self.assertEqual(report["scope"]["cri_socket_calls"], 0)
        self.assertEqual(report["scope"]["namespace_switch_or_setns_calls"], 0)
        self.assertFalse(report["scope"]["kubectl_executed"])
        self.assertFalse(report["scope"]["crictl_executed"])

    def test_effective_uid_gid_are_observed(self):
        report, _ = collect_evidence(**self.kwargs)
        self.assertEqual(report["container_identity"]["effective_uid"], 1001)
        self.assertEqual(report["container_identity"]["effective_gid"], 2001)

    def test_read_only_source_mount_and_process_metadata_not_exposed(self):
        report, _ = collect_evidence(**self.kwargs)
        encoded = json.dumps(report)
        self.assertNotIn("machine-id-private", encoded)
        self.assertNotIn("containerd://", encoded)
        self.assertNotIn("Name:\\tcollector", encoded)
        self.assertNotIn("kubepods.slice", encoded)


if __name__ == "__main__":
    unittest.main()

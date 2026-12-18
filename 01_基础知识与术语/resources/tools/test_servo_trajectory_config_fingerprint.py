#!/usr/bin/env python3
"""Configuration fingerprint fencing for trajectory recovery; no hardware I/O."""
from __future__ import annotations
import copy
import hashlib
import json
import unittest

REQUIRED = {
    "robot_model_sha256", "kinematic_calibration_revision",
    "base_frame", "world_to_base", "tool_frame", "flange_to_tool",
    "payload", "joint_limits", "cartesian_limits",
    "collision_scene_sha256", "allowed_collision_matrix_sha256",
    "planner_id", "planner_version", "interpolation_profile",
    "units", "controller_interface_version",
}

def canonical_digest(manifest: dict) -> str:
    missing = REQUIRED - set(manifest)
    if missing:
        raise ValueError(f"configuration manifest missing fields: {sorted(missing)}")
    encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

class ConfigMismatch(ValueError):
    pass

class TrajectoryConfigBinding:
    def __init__(self, trajectory_id, trajectory_version, config_revision,
                 config_generation, manifest):
        self.trajectory_id = trajectory_id
        self.trajectory_version = trajectory_version
        self.config_revision = config_revision
        self.config_generation = config_generation
        self.config_digest = canonical_digest(manifest)

    def verify_resume(self, *, trajectory_id, trajectory_version,
                      config_revision, config_generation, current_manifest):
        current_digest = canonical_digest(current_manifest)
        checks = {
            "trajectory identity": trajectory_id == self.trajectory_id,
            "trajectory version": trajectory_version == self.trajectory_version,
            "configuration revision": config_revision == self.config_revision,
            "configuration generation": config_generation == self.config_generation,
            "configuration fingerprint": current_digest == self.config_digest,
        }
        failed = [name for name, ok in checks.items() if not ok]
        if failed:
            raise ConfigMismatch("resume fenced by mismatch: " + ", ".join(failed))
        return True

def default_manifest():
    return {
        "robot_model_sha256": "urdf-sha256:robot-A",
        "kinematic_calibration_revision": "cal-2026-12-01",
        "base_frame": "base_link",
        "world_to_base": {"translation_m": [0.0, 0.0, 0.0],
                          "quaternion_xyzw": [0.0, 0.0, 0.0, 1.0]},
        "tool_frame": "tool0",
        "flange_to_tool": {"translation_m": [0.0, 0.0, 0.15],
                           "quaternion_xyzw": [0.0, 0.0, 0.0, 1.0]},
        "payload": {"mass_kg": 2.0, "center_of_mass_m": [0.0, 0.0, 0.04],
                    "inertia_kg_m2": [0.01, 0.01, 0.01, 0.0, 0.0, 0.0]},
        "joint_limits": {"position": "joint-limits-v4",
                         "velocity": "velocity-v3", "torque": "torque-v2"},
        "cartesian_limits": {"velocity_m_s": 0.5, "acceleration_m_s2": 1.0},
        "collision_scene_sha256": "scene-sha256:cell-17",
        "allowed_collision_matrix_sha256": "acm-sha256:default-5",
        "planner_id": "RRTConnect",
        "planner_version": "moveit-planner-2.12.0",
        "interpolation_profile": "joint-spline-v3",
        "units": {"length": "m", "angle": "rad", "mass": "kg", "time": "s"},
        "controller_interface_version": "follow-joint-trajectory-v2",
    }

class ConfigFingerprintTests(unittest.TestCase):
    def setUp(self):
        self.manifest = default_manifest()
        self.binding = TrajectoryConfigBinding("traj-56", 9, "cfg-r12", 12,
                                               self.manifest)

    def verify(self, manifest=None, **overrides):
        args = dict(trajectory_id="traj-56", trajectory_version=9,
                    config_revision="cfg-r12", config_generation=12,
                    current_manifest=manifest or self.manifest)
        args.update(overrides)
        return self.binding.verify_resume(**args)

    def test_exact_configuration_match_allows_fenced_resume(self):
        self.assertTrue(self.verify())

    def test_manifest_key_order_does_not_change_fingerprint(self):
        reordered = dict(reversed(list(self.manifest.items())))
        self.assertTrue(self.verify(manifest=reordered))

    def test_base_frame_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["base_frame"] = "base_link_v2"
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_world_to_base_transform_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["world_to_base"]["translation_m"][0] = 0.01
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_tool_center_point_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["flange_to_tool"]["translation_m"][2] = 0.18
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_payload_mass_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["payload"]["mass_kg"] = 3.0
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_payload_center_of_mass_or_inertia_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["payload"]["center_of_mass_m"][0] = 0.02
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_kinematic_calibration_revision_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["kinematic_calibration_revision"] = "cal-2026-12-18"
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_robot_model_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["robot_model_sha256"] = "urdf-sha256:robot-B"
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_collision_scene_or_allowed_matrix_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["allowed_collision_matrix_sha256"] = "acm-sha256:modified"
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_motion_limits_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["joint_limits"]["velocity"] = "velocity-v4"
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_planner_or_interpolation_version_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["planner_version"] = "moveit-planner-2.13.0"
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_unit_convention_change_blocks_resume(self):
        changed = copy.deepcopy(self.manifest)
        changed["units"]["length"] = "mm"
        with self.assertRaises(ConfigMismatch):
            self.verify(manifest=changed)

    def test_trajectory_version_or_configuration_generation_change_blocks_resume(self):
        with self.assertRaises(ConfigMismatch):
            self.verify(trajectory_version=10)
        with self.assertRaises(ConfigMismatch):
            self.verify(config_generation=13)

    def test_missing_manifest_field_and_nonfinite_values_rejected(self):
        missing = copy.deepcopy(self.manifest)
        del missing["tool_frame"]
        with self.assertRaises(ValueError):
            canonical_digest(missing)
        invalid = copy.deepcopy(self.manifest)
        invalid["payload"]["mass_kg"] = float("nan")
        with self.assertRaises(ValueError):
            canonical_digest(invalid)

if __name__ == "__main__":
    unittest.main(verbosity=2)

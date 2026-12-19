#!/usr/bin/env python3
"""Shared DC bus energy balance and cross-axis impact model; no hardware I/O."""
from __future__ import annotations
from dataclasses import dataclass
import math
import unittest

FEED_SCHEMES = {"PER_DRIVE_AC_APPROVED", "CENTRAL_DC_SOURCE_APPROVED"}
FAULT_SCOPES = {"BUS", "BRANCH", "BRAKING_SINK", "REGEN_SUPPLY"}

@dataclass(frozen=True)
class DriveBranch:
    drive_id: str
    bus_id: str
    input_voltage_class: str
    compatibility_class: str
    approved_connection: bool
    dc_fuse_present: bool
    dc_disconnect_present: bool
    precharge_ready: bool
    branch_enabled: bool = True

@dataclass(frozen=True)
class BusTopology:
    bus_id: str
    input_voltage_class: str
    compatibility_class: str
    feed_scheme: str
    branches: tuple[DriveBranch, ...]

@dataclass(frozen=True)
class AxisPowerSample:
    axis_id: str
    bus_id: str
    sequence: int
    operation_epoch: str
    sample_window_id: str
    motoring_power_w: float
    regenerative_power_w: float
    duration_s: float
    valid: bool = True
    fresh: bool = True

@dataclass(frozen=True)
class SinkBudget:
    sink_id: str
    sink_kind: str
    max_power_w: float
    max_energy_j: float
    online: bool = True
    thermal_ok: bool = True

@dataclass(frozen=True)
class BusEnergyBudget:
    bus_id: str
    capacitance_f: float
    bus_voltage_start_v: float
    bus_voltage_limit_v: float
    capacitor_max_absorption_power_w: float
    auxiliary_sinks: tuple[SinkBudget, ...] = ()

@dataclass(frozen=True)
class EnergyAssessment:
    motoring_power_w: float
    regenerative_power_w: float
    net_regenerative_power_w: float
    residual_energy_j: float
    capacitor_energy_headroom_j: float
    auxiliary_energy_headroom_j: float
    available_sink_peak_power_w: float
    energy_margin_j: float
    peak_power_margin_w: float
    accepted: bool
    reason: str

def capacitor_energy_headroom(capacitance_f: float,
                              voltage_start_v: float,
                              voltage_limit_v: float) -> float:
    values = (capacitance_f, voltage_start_v, voltage_limit_v)
    if any(not math.isfinite(v) for v in values):
        raise ValueError("non_finite_capacitor_parameter")
    if capacitance_f <= 0 or voltage_start_v < 0 or voltage_limit_v < voltage_start_v:
        raise ValueError("invalid_capacitor_parameter")
    return 0.5 * capacitance_f * (voltage_limit_v ** 2 - voltage_start_v ** 2)

def validate_topology(topology: BusTopology) -> tuple[bool, str]:
    if not topology.bus_id or not topology.branches:
        return False, "missing_bus_or_branches"
    if topology.feed_scheme not in FEED_SCHEMES:
        return False, "unapproved_feed_scheme"
    drive_ids = [branch.drive_id for branch in topology.branches]
    if any(not item for item in drive_ids) or len(set(drive_ids)) != len(drive_ids):
        return False, "missing_or_duplicate_drive_id"
    for branch in topology.branches:
        if branch.bus_id != topology.bus_id:
            return False, "branch_bus_mismatch"
        if branch.input_voltage_class != topology.input_voltage_class:
            return False, "input_voltage_class_mismatch"
        if branch.compatibility_class != topology.compatibility_class:
            return False, "drive_combination_compatibility_mismatch"
        if not branch.approved_connection:
            return False, "drive_combination_not_approved"
        if not branch.dc_fuse_present:
            return False, "dc_branch_fuse_missing"
        if not branch.dc_disconnect_present:
            return False, "dc_branch_disconnect_missing"
        if not branch.precharge_ready:
            return False, "precharge_not_ready"
    return True, "topology_compatible"

def assess_bus_energy(samples: tuple[AxisPowerSample, ...],
                      budget: BusEnergyBudget) -> tuple[bool, str, EnergyAssessment | None]:
    if not samples:
        return False, "missing_axis_power_samples", None
    seen_axes: set[str] = set()
    epoch: str | None = None
    window_id: str | None = None
    duration: float | None = None
    for sample in samples:
        if not sample.axis_id or sample.axis_id in seen_axes:
            return False, "missing_or_duplicate_axis_id", None
        seen_axes.add(sample.axis_id)
        if not sample.bus_id:
            return False, "missing_sample_bus_id", None
        if sample.bus_id != budget.bus_id:
            return False, "sample_bus_mismatch", None
        if not sample.sample_window_id:
            return False, "missing_sample_window_id", None
        if isinstance(sample.sequence, bool) or not isinstance(sample.sequence, int) or sample.sequence < 0:
            return False, "invalid_sample_sequence", None
        if not sample.operation_epoch:
            return False, "missing_operation_epoch", None
        if not sample.valid or not sample.fresh:
            return False, "sample_invalid_or_stale", None
        vals = (sample.motoring_power_w, sample.regenerative_power_w, sample.duration_s)
        if any(not math.isfinite(v) for v in vals):
            return False, "non_finite_power_sample", None
        if sample.motoring_power_w < 0 or sample.regenerative_power_w < 0 or sample.duration_s <= 0:
            return False, "invalid_power_or_duration", None
        if epoch is None:
            epoch = sample.operation_epoch
            window_id = sample.sample_window_id
            duration = sample.duration_s
        elif sample.operation_epoch != epoch:
            return False, "operation_epoch_mismatch", None
        elif sample.sample_window_id != window_id:
            return False, "sample_window_id_mismatch", None
        elif not math.isclose(sample.duration_s, duration, rel_tol=1e-9, abs_tol=1e-9):
            return False, "sample_window_mismatch", None
    try:
        cap_headroom = capacitor_energy_headroom(
            budget.capacitance_f, budget.bus_voltage_start_v, budget.bus_voltage_limit_v)
    except ValueError as exc:
        return False, str(exc), None
    if not math.isfinite(budget.capacitor_max_absorption_power_w) or budget.capacitor_max_absorption_power_w < 0:
        return False, "invalid_capacitor_power_limit", None
    sink_ids: set[str] = set()
    aux_power = 0.0
    aux_energy = 0.0
    for sink in budget.auxiliary_sinks:
        if not sink.sink_id or sink.sink_id in sink_ids:
            return False, "missing_or_duplicate_energy_sink_id", None
        sink_ids.add(sink.sink_id)
        if not math.isfinite(sink.max_power_w) or not math.isfinite(sink.max_energy_j):
            return False, "non_finite_sink_budget", None
        if sink.max_power_w < 0 or sink.max_energy_j < 0:
            return False, "negative_sink_budget", None
        if sink.online and sink.thermal_ok:
            aux_power += sink.max_power_w
            aux_energy += sink.max_energy_j

    motoring = sum(sample.motoring_power_w for sample in samples)
    regenerative = sum(sample.regenerative_power_w for sample in samples)
    residual_power = max(0.0, regenerative - motoring)
    residual_energy = residual_power * float(duration)
    total_peak = budget.capacitor_max_absorption_power_w + aux_power
    total_energy = cap_headroom + aux_energy
    assessment = EnergyAssessment(
        motoring_power_w=motoring,
        regenerative_power_w=regenerative,
        net_regenerative_power_w=residual_power,
        residual_energy_j=residual_energy,
        capacitor_energy_headroom_j=cap_headroom,
        auxiliary_energy_headroom_j=aux_energy,
        available_sink_peak_power_w=total_peak,
        energy_margin_j=total_energy - residual_energy,
        peak_power_margin_w=total_peak - residual_power,
        accepted=(residual_power <= total_peak and residual_energy <= total_energy),
        reason="energy_within_declared_budget" if (
            residual_power <= total_peak and residual_energy <= total_energy
        ) else "shared_bus_regeneration_exceeds_declared_budget",
    )
    return True, "energy_assessed", assessment

def affected_drives(topology: BusTopology, fault_scope: str,
                    *, branch_drive_id: str | None = None,
                    branch_isolation_confirmed: bool = False) -> tuple[bool, str, tuple[str, ...]]:
    valid, reason = validate_topology(topology)
    if not valid:
        return False, reason, ()
    if fault_scope not in FAULT_SCOPES:
        return False, "unknown_fault_scope", ()
    all_drives = tuple(sorted(b.drive_id for b in topology.branches if b.branch_enabled))
    if fault_scope == "BUS":
        return True, "shared_bus_fault_affects_all_connected_branches", all_drives
    if fault_scope in {"BRAKING_SINK", "REGEN_SUPPLY"}:
        return True, "shared_energy_path_fault_affects_shared_bus", all_drives
    branch = next((b for b in topology.branches if b.drive_id == branch_drive_id), None)
    if branch is None:
        return False, "branch_drive_missing", ()
    if branch_isolation_confirmed and branch.dc_fuse_present and branch.dc_disconnect_present:
        return True, "branch_fault_isolated_to_confirmed_branch", (branch.drive_id,)
    return True, "branch_fault_isolation_unproven_shared_bus_exposure", all_drives

def make_topology(**overrides) -> BusTopology:
    branch_defaults = dict(
        bus_id="dc-bus-A", input_voltage_class="400VAC-class",
        compatibility_class="vendor-family-v1", approved_connection=True,
        dc_fuse_present=True, dc_disconnect_present=True,
        precharge_ready=True, branch_enabled=True)
    branches = tuple(DriveBranch(drive_id=f"drive-{i}", **branch_defaults)
                     for i in range(1, 4))
    values = dict(bus_id="dc-bus-A", input_voltage_class="400VAC-class",
        compatibility_class="vendor-family-v1",
        feed_scheme="PER_DRIVE_AC_APPROVED", branches=branches)
    values.update(overrides)
    return BusTopology(**values)

def make_sample(axis: str, **overrides) -> AxisPowerSample:
    values = dict(bus_id="dc-bus-A", sequence=20, operation_epoch="cycle-20", sample_window_id="window-20",
        motoring_power_w=0.0, regenerative_power_w=1000.0, duration_s=2.0,
        valid=True, fresh=True)
    values.update(overrides)
    return AxisPowerSample(axis_id=axis, **values)

def make_budget(**overrides) -> BusEnergyBudget:
    values = dict(bus_id="dc-bus-A", capacitance_f=0.01, bus_voltage_start_v=500.0,
        bus_voltage_limit_v=550.0, capacitor_max_absorption_power_w=3000.0,
        auxiliary_sinks=())
    values.update(overrides)
    return BusEnergyBudget(**values)

class CapacitorEnergyTests(unittest.TestCase):
    def test_capacitor_energy_formula(self):
        self.assertAlmostEqual(capacitor_energy_headroom(0.01, 500, 550), 262.5)
    def test_capacitance_must_be_positive(self):
        with self.assertRaisesRegex(ValueError, "invalid_capacitor_parameter"):
            capacitor_energy_headroom(0, 500, 550)
    def test_voltage_limit_cannot_be_below_start(self):
        with self.assertRaisesRegex(ValueError, "invalid_capacitor_parameter"):
            capacitor_energy_headroom(0.01, 550, 500)
    def test_non_finite_parameter_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "non_finite_capacitor_parameter"):
            capacitor_energy_headroom(float("nan"), 500, 550)

class TopologyValidationTests(unittest.TestCase):
    def test_approved_compatible_topology_is_accepted(self):
        self.assertEqual(validate_topology(make_topology()), (True, "topology_compatible"))
    def test_mixed_input_voltage_classes_are_rejected(self):
        t = make_topology()
        b = list(t.branches)
        b[1] = DriveBranch(**{**b[1].__dict__, "input_voltage_class": "230VAC-class"})
        self.assertEqual(validate_topology(make_topology(branches=tuple(b)))[1],
                         "input_voltage_class_mismatch")
    def test_incompatible_drive_family_is_rejected(self):
        t = make_topology()
        b = list(t.branches)
        b[0] = DriveBranch(**{**b[0].__dict__, "compatibility_class": "other-family"})
        self.assertEqual(validate_topology(make_topology(branches=tuple(b)))[1],
                         "drive_combination_compatibility_mismatch")
    def test_unapproved_drive_combination_is_rejected(self):
        t = make_topology()
        b = list(t.branches)
        b[0] = DriveBranch(**{**b[0].__dict__, "approved_connection": False})
        self.assertEqual(validate_topology(make_topology(branches=tuple(b)))[1],
                         "drive_combination_not_approved")
    def test_dc_fuse_missing_is_rejected(self):
        t = make_topology()
        b = list(t.branches)
        b[0] = DriveBranch(**{**b[0].__dict__, "dc_fuse_present": False})
        self.assertEqual(validate_topology(make_topology(branches=tuple(b)))[1],
                         "dc_branch_fuse_missing")
    def test_dc_disconnect_missing_is_rejected(self):
        t = make_topology()
        b = list(t.branches)
        b[0] = DriveBranch(**{**b[0].__dict__, "dc_disconnect_present": False})
        self.assertEqual(validate_topology(make_topology(branches=tuple(b)))[1],
                         "dc_branch_disconnect_missing")
    def test_precharge_not_ready_is_rejected(self):
        t = make_topology()
        b = list(t.branches)
        b[0] = DriveBranch(**{**b[0].__dict__, "precharge_ready": False})
        self.assertEqual(validate_topology(make_topology(branches=tuple(b)))[1],
                         "precharge_not_ready")
    def test_unknown_or_unapproved_feed_scheme_is_rejected(self):
        self.assertEqual(validate_topology(make_topology(feed_scheme="SOME_GENERIC_RECTIFIER"))[1],
                         "unapproved_feed_scheme")
    def test_duplicate_drive_id_is_rejected(self):
        t = make_topology()
        b = list(t.branches)
        b[1] = DriveBranch(**{**b[1].__dict__, "drive_id": b[0].drive_id})
        self.assertEqual(validate_topology(make_topology(branches=tuple(b)))[1],
                         "missing_or_duplicate_drive_id")

class EnergyAssessmentTests(unittest.TestCase):
    def test_regeneration_reused_by_motoring_axis(self):
        samples = (make_sample("axis-1", regenerative_power_w=5000),
                   make_sample("axis-2", motoring_power_w=4000, regenerative_power_w=0))
        ok, _, result = assess_bus_energy(samples, make_budget())
        self.assertTrue(ok)
        self.assertEqual(result.net_regenerative_power_w, 1000)
    def test_simultaneous_regeneration_is_aggregated(self):
        samples = (make_sample("axis-1", regenerative_power_w=2000),
                   make_sample("axis-2", regenerative_power_w=3000))
        ok, _, result = assess_bus_energy(samples, make_budget())
        self.assertTrue(ok)
        self.assertEqual(result.regenerative_power_w, 5000)
        self.assertFalse(result.accepted)
    def test_motoring_power_greater_than_regeneration_leaves_no_regen_surplus(self):
        samples = (make_sample("axis-1", regenerative_power_w=1000),
                   make_sample("axis-2", motoring_power_w=2500, regenerative_power_w=0))
        ok, _, result = assess_bus_energy(samples, make_budget())
        self.assertTrue(ok)
        self.assertEqual(result.net_regenerative_power_w, 0)
    def test_capacitance_headroom_contributes_to_energy_budget(self):
        ok, _, result = assess_bus_energy((make_sample("axis-1"),),
            make_budget(capacitance_f=0.2, bus_voltage_start_v=500,
                        bus_voltage_limit_v=550))
        self.assertTrue(ok)
        self.assertAlmostEqual(result.capacitor_energy_headroom_j, 5250)
    def test_resistor_sink_can_absorb_residual_energy(self):
        sink = SinkBudget("brake-resistor", "RESISTOR", 5000, 5000)
        ok, _, result = assess_bus_energy((make_sample("axis-1"),),
            make_budget(auxiliary_sinks=(sink,)))
        self.assertTrue(ok)
        self.assertTrue(result.accepted)
    def test_resistor_thermal_trip_removes_sink_capacity(self):
        sink = SinkBudget("brake-resistor", "RESISTOR", 5000, 5000, thermal_ok=False)
        ok, _, result = assess_bus_energy((make_sample("axis-1"),),
            make_budget(auxiliary_sinks=(sink,)))
        self.assertTrue(ok)
        self.assertFalse(result.accepted)
    def test_offline_regenerative_supply_removes_sink_capacity(self):
        sink = SinkBudget("regen-unit", "REGEN_UNIT", 5000, 5000, online=False)
        ok, _, result = assess_bus_energy((make_sample("axis-1"),),
            make_budget(auxiliary_sinks=(sink,)))
        self.assertTrue(ok)
        self.assertFalse(result.accepted)
    def test_sink_peak_power_limit_is_checked_separately(self):
        sink = SinkBudget("brake-resistor", "RESISTOR", 500, 10000)
        ok, _, result = assess_bus_energy((make_sample("axis-1"),),
            make_budget(capacitor_max_absorption_power_w=0,
                        auxiliary_sinks=(sink,)))
        self.assertTrue(ok)
        self.assertFalse(result.accepted)
        self.assertLess(result.peak_power_margin_w, 0)
    def test_sink_energy_capacity_is_checked_separately(self):
        sink = SinkBudget("brake-resistor", "RESISTOR", 5000, 100)
        ok, _, result = assess_bus_energy((make_sample("axis-1"),),
            make_budget(auxiliary_sinks=(sink,)))
        self.assertTrue(ok)
        self.assertFalse(result.accepted)
        self.assertLess(result.energy_margin_j, 0)
    def test_stale_or_invalid_axis_sample_is_rejected(self):
        self.assertEqual(assess_bus_energy((make_sample("axis-1", fresh=False),),
            make_budget())[1], "sample_invalid_or_stale")
    def test_different_operation_epochs_are_rejected(self):
        self.assertEqual(assess_bus_energy((
            make_sample("axis-1"), make_sample("axis-2", operation_epoch="cycle-21")),
            make_budget())[1], "operation_epoch_mismatch")
    def test_samples_from_different_buses_are_rejected(self):
        self.assertEqual(assess_bus_energy((
            make_sample("axis-1"), make_sample("axis-2", bus_id="dc-bus-B")),
            make_budget())[1], "sample_bus_mismatch")
    def test_different_sample_window_ids_are_rejected(self):
        self.assertEqual(assess_bus_energy((
            make_sample("axis-1"), make_sample("axis-2", sample_window_id="window-21")),
            make_budget())[1], "sample_window_id_mismatch")
    def test_different_sampling_windows_are_rejected(self):
        self.assertEqual(assess_bus_energy((
            make_sample("axis-1"), make_sample("axis-2", duration_s=3)),
            make_budget())[1], "sample_window_mismatch")
    def test_non_finite_power_is_rejected(self):
        self.assertEqual(assess_bus_energy((
            make_sample("axis-1", regenerative_power_w=float("inf")),),
            make_budget())[1], "non_finite_power_sample")
    def test_duplicate_axis_sample_is_rejected(self):
        self.assertEqual(assess_bus_energy((
            make_sample("axis-1"), make_sample("axis-1", sequence=21)),
            make_budget())[1], "missing_or_duplicate_axis_id")
    def test_sink_duplicate_id_is_rejected(self):
        sink = SinkBudget("shared-sink", "RESISTOR", 100, 100)
        self.assertEqual(assess_bus_energy((make_sample("axis-1"),),
            make_budget(auxiliary_sinks=(sink, sink)))[1],
            "missing_or_duplicate_energy_sink_id")

class SharedFaultImpactTests(unittest.TestCase):
    def test_shared_bus_fault_affects_all_connected_drives(self):
        ok, _, impacts = affected_drives(make_topology(), "BUS")
        self.assertTrue(ok)
        self.assertEqual(impacts, ("drive-1", "drive-2", "drive-3"))
    def test_braking_sink_fault_affects_all_drives(self):
        ok, _, impacts = affected_drives(make_topology(), "BRAKING_SINK")
        self.assertTrue(ok)
        self.assertEqual(len(impacts), 3)
    def test_branch_fault_with_proven_dc_isolation_is_local(self):
        ok, _, impacts = affected_drives(make_topology(), "BRANCH",
            branch_drive_id="drive-2", branch_isolation_confirmed=True)
        self.assertTrue(ok)
        self.assertEqual(impacts, ("drive-2",))
    def test_branch_fault_without_isolation_proof_exposes_shared_bus(self):
        ok, reason, impacts = affected_drives(make_topology(), "BRANCH",
            branch_drive_id="drive-2", branch_isolation_confirmed=False)
        self.assertTrue(ok)
        self.assertEqual(reason, "branch_fault_isolation_unproven_shared_bus_exposure")
        self.assertEqual(len(impacts), 3)
    def test_regen_supply_fault_affects_shared_bus(self):
        ok, _, impacts = affected_drives(make_topology(), "REGEN_SUPPLY")
        self.assertTrue(ok)
        self.assertEqual(len(impacts), 3)
    def test_missing_branch_id_is_rejected(self):
        self.assertEqual(affected_drives(make_topology(), "BRANCH",
            branch_drive_id="unknown")[1], "branch_drive_missing")

if __name__ == "__main__":
    unittest.main()

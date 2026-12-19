#!/usr/bin/env python3
"""Isolated multi-axis stop / power-loss / mechanical-hold state model; no hardware I/O."""
from __future__ import annotations

from dataclasses import dataclass
import math
import unittest

STOP_PHASES = {
    "STOPPED",
    "CONTROLLED_STOPPING",
    "MECHANICAL_BRAKE_STOPPING",
    "COASTING",
    "FAULT",
    "UNKNOWN",
}
BRAKE_COMMANDS = {"OPEN", "CLOSED", "UNKNOWN"}
BRAKE_FEEDBACK = {"OPEN", "CLOSED", "UNKNOWN"}

@dataclass(frozen=True)
class PowerState:
    mains_available: bool = True
    dc_link_available: bool = True
    dc_energy_reserve_valid: bool = False
    control_supply_available: bool = True
    brake_supply_available: bool = True
    controller_alive: bool = True
    network_available: bool = True
    braking_sink_available: bool = True

@dataclass(frozen=True)
class StopContext:
    stop_request_id: str
    operation_epoch: str
    sample_window_id: str
    required_axes: tuple[str, ...]
    power: PowerState = PowerState()
    speed_zero_tolerance: float = 1e-4

@dataclass(frozen=True)
class AxisStopObservation:
    axis_id: str
    stop_request_id: str
    operation_epoch: str
    sample_window_id: str
    sequence: int
    fresh: bool
    phase: str
    speed_abs: float
    gravity_load: bool = False
    brake_required: bool = False
    brake_present: bool = False
    brake_static_hold_rated: bool = False
    brake_spring_applied: bool = False
    brake_dynamic_stop_rated: bool = False
    brake_command: str = "UNKNOWN"
    brake_feedback: str = "UNKNOWN"
    brake_feedback_fresh: bool = False
    local_stop_fallback_configured: bool = False
    sto_active: bool = False
    ss1_complete: bool = False
    sbc_required: bool = False
    sbc_active: bool = False

@dataclass(frozen=True)
class StopAssessment:
    status: str
    hold_status: str
    reason: str
    required_axes: tuple[str, ...]

def _assessment(status: str, hold_status: str, reason: str,
                required_axes: tuple[str, ...]) -> StopAssessment:
    return StopAssessment(status, hold_status, reason, required_axes)

def _assess_hold(context: StopContext,
                 observations: dict[str, AxisStopObservation]) -> str:
    p = context.power
    required = [observations.get(axis_id) for axis_id in context.required_axes]
    if any(axis is None for axis in required):
        return "HOLD_UNKNOWN"
    needs_hold = [
        axis for axis in required
        if axis.gravity_load or axis.brake_required
    ]
    if not needs_hold:
        return "NOT_REQUIRED"
    unknown = False
    for axis in needs_hold:
        if (axis.phase != "STOPPED" or
                axis.speed_abs > context.speed_zero_tolerance):
            return "NOT_HELD"
        if not axis.brake_present or not axis.brake_static_hold_rated:
            return "NOT_HELD"
        if p.brake_supply_available:
            if axis.brake_command != "CLOSED":
                return "NOT_HELD"
        elif not axis.brake_spring_applied:
            return "NOT_HELD"
        if not axis.brake_feedback_fresh or axis.brake_feedback == "UNKNOWN":
            unknown = True
            continue
        if axis.brake_feedback != "CLOSED":
            return "NOT_HELD"
        if axis.sbc_required and axis.ss1_complete and not axis.sbc_active:
            unknown = True
    return "HOLD_UNKNOWN" if unknown else "HELD_CONFIRMED"

def assess_group_stop(context: StopContext,
                      observations: tuple[AxisStopObservation, ...]) -> StopAssessment:
    required = context.required_axes
    if (not context.stop_request_id or not context.operation_epoch or
            not context.sample_window_id or not required):
        return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                           "missing_stop_context_identity", required)
    if (any(not axis_id for axis_id in required) or
            len(set(required)) != len(required)):
        return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                           "missing_or_duplicate_required_axis", required)
    if (not math.isfinite(context.speed_zero_tolerance) or
            context.speed_zero_tolerance < 0):
        return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                           "invalid_speed_zero_tolerance", required)

    indexed: dict[str, AxisStopObservation] = {}
    for axis in observations:
        if not axis.axis_id or axis.axis_id in indexed:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "missing_or_duplicate_axis_observation", required)
        indexed[axis.axis_id] = axis

    missing = tuple(axis_id for axis_id in required if axis_id not in indexed)
    if missing:
        return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                           "missing_required_axis_observation", required)

    selected = {axis_id: indexed[axis_id] for axis_id in required}
    for axis_id, axis in selected.items():
        if axis.stop_request_id != context.stop_request_id:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "stop_request_id_mismatch", required)
        if axis.operation_epoch != context.operation_epoch:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "operation_epoch_mismatch", required)
        if axis.sample_window_id != context.sample_window_id:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "sample_window_id_mismatch", required)
        if (isinstance(axis.sequence, bool) or
                not isinstance(axis.sequence, int) or axis.sequence < 0):
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "invalid_axis_sequence", required)
        if not axis.fresh:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "stale_axis_observation", required)
        if axis.phase not in STOP_PHASES:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "unknown_stop_phase", required)
        if not math.isfinite(axis.speed_abs) or axis.speed_abs < 0:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "invalid_speed_feedback", required)
        if axis.brake_command not in BRAKE_COMMANDS:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "invalid_brake_command_state", required)
        if axis.brake_feedback not in BRAKE_FEEDBACK:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "invalid_brake_feedback_state", required)
        if axis.phase == "STOPPED" and axis.speed_abs > context.speed_zero_tolerance:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "stopped_phase_conflicts_with_nonzero_speed", required)
        if axis.ss1_complete and axis.speed_abs > context.speed_zero_tolerance:
            return _assessment("INDETERMINATE", "HOLD_UNKNOWN",
                               "ss1_complete_conflicts_with_nonzero_speed", required)

    hold_status = _assess_hold(context, selected)
    p = context.power

    # A fully observed standstill is distinct from the availability of future torque.
    if all(axis.phase == "STOPPED" and
           axis.speed_abs <= context.speed_zero_tolerance
           for axis in selected.values()):
        if any(axis.sbc_required and axis.ss1_complete and not axis.sbc_active
               for axis in selected.values()):
            return _assessment("STOPPED", "HOLD_UNKNOWN",
                               "standstill_observed_but_required_sbc_not_confirmed", required)
        return _assessment("STOPPED", hold_status,
                           "all_required_axes_confirmed_at_standstill", required)

    if any(axis.phase in {"FAULT", "UNKNOWN"} for axis in selected.values()):
        return _assessment("INDETERMINATE", hold_status,
                           "axis_fault_or_unknown_stop_state", required)

    if any(axis.phase == "COASTING" for axis in selected.values()):
        return _assessment("UNCONTROLLED_STOP", hold_status,
                           "one_or_more_axes_coasting_without_confirmed_controlled_stop", required)

    if any(axis.sto_active and not axis.ss1_complete and
           axis.speed_abs > context.speed_zero_tolerance
           for axis in selected.values()):
        return _assessment("UNCONTROLLED_STOP", hold_status,
                           "sto_removes_torque_before_controlled_deceleration_complete", required)

    dynamic_brake_axes = [
        axis for axis in selected.values()
        if axis.phase == "MECHANICAL_BRAKE_STOPPING"
    ]
    for axis in dynamic_brake_axes:
        if (not axis.brake_present or not axis.brake_dynamic_stop_rated or
                not axis.brake_feedback_fresh or
                axis.brake_feedback != "CLOSED"):
            return _assessment("UNCONTROLLED_STOP", hold_status,
                               "mechanical_brake_stop_not_supported_by_confirmed_dynamic_rating_and_feedback",
                               required)
        if p.brake_supply_available and axis.brake_command != "CLOSED":
            return _assessment("UNCONTROLLED_STOP", hold_status,
                               "mechanical_brake_close_command_not_confirmed", required)
        if not p.brake_supply_available and not axis.brake_spring_applied:
            return _assessment("UNCONTROLLED_STOP", hold_status,
                               "power_loss_without_fail_safe_brake_actuation", required)

    drive_energy_path = (
        p.dc_link_available and
        (p.mains_available or p.dc_energy_reserve_valid) and
        p.braking_sink_available
    )
    control_path = (
        p.control_supply_available and p.controller_alive and p.network_available
    )
    if (dynamic_brake_axes and
            all(axis.phase in {"STOPPED", "MECHANICAL_BRAKE_STOPPING"}
                for axis in selected.values()) and
            (not control_path or not drive_energy_path)):
        return _assessment("LOCAL_FALLBACK_ONLY", hold_status,
                           "independent_mechanical_brake_path_group_sync_not_proven",
                           required)
    if not control_path:
        local_paths = (
            p.dc_link_available and
            (p.mains_available or p.dc_energy_reserve_valid) and
            p.control_supply_available and
            p.braking_sink_available and
            all(axis.local_stop_fallback_configured for axis in selected.values())
        )
        if local_paths:
            return _assessment("LOCAL_FALLBACK_ONLY", hold_status,
                               "group_coordination_unavailable_local_axis_reactions_only",
                               required)
        return _assessment("UNCONTROLLED_STOP", hold_status,
                           "controller_network_or_control_supply_unavailable", required)

    if not drive_energy_path:
        return _assessment("UNCONTROLLED_STOP", hold_status,
                           "drive_energy_or_regenerative_absorption_path_unavailable", required)

    phases = {axis.phase for axis in selected.values()}
    if phases.issubset({"STOPPED", "CONTROLLED_STOPPING",
                        "MECHANICAL_BRAKE_STOPPING"}):
        reason = ("controlled_group_stop_in_progress" if not dynamic_brake_axes
                  else "mechanical_emergency_brake_path_active_group_sync_not_proven")
        return _assessment("STOPPING", hold_status, reason, required)

    return _assessment("INDETERMINATE", hold_status,
                       "inconsistent_multi_axis_stop_state", required)

def make_context(**overrides) -> StopContext:
    values = dict(
        stop_request_id="stop-20",
        operation_epoch="epoch-20",
        sample_window_id="window-20",
        required_axes=("axis-1", "axis-2"),
        power=PowerState(),
        speed_zero_tolerance=1e-4,
    )
    values.update(overrides)
    return StopContext(**values)

def make_axis(axis_id: str, **overrides) -> AxisStopObservation:
    values = dict(
        stop_request_id="stop-20",
        operation_epoch="epoch-20",
        sample_window_id="window-20",
        sequence=100,
        fresh=True,
        phase="CONTROLLED_STOPPING",
        speed_abs=0.25,
    )
    values.update(overrides)
    return AxisStopObservation(axis_id=axis_id, **values)

def normal_stopping_axes():
    return (make_axis("axis-1"), make_axis("axis-2"))

class ContextAndFreshnessTests(unittest.TestCase):
    def test_missing_required_axis_is_indeterminate(self):
        result = assess_group_stop(make_context(), (make_axis("axis-1"),))
        self.assertEqual(result.status, "INDETERMINATE")
        self.assertEqual(result.reason, "missing_required_axis_observation")

    def test_duplicate_axis_observation_is_rejected(self):
        result = assess_group_stop(make_context(),
            (make_axis("axis-1"), make_axis("axis-1")))
        self.assertEqual(result.reason, "missing_or_duplicate_axis_observation")

    def test_stale_axis_feedback_is_indeterminate(self):
        result = assess_group_stop(make_context(),
            (make_axis("axis-1", fresh=False), make_axis("axis-2")))
        self.assertEqual(result.reason, "stale_axis_observation")

    def test_controller_restart_invalidates_old_operation_epoch(self):
        result = assess_group_stop(make_context(operation_epoch="epoch-21"),
            normal_stopping_axes())
        self.assertEqual(result.reason, "operation_epoch_mismatch")

    def test_late_stop_ack_from_another_request_is_rejected(self):
        result = assess_group_stop(make_context(),
            (make_axis("axis-1", stop_request_id="stop-19"), make_axis("axis-2")))
        self.assertEqual(result.reason, "stop_request_id_mismatch")

    def test_mixed_sample_windows_are_rejected(self):
        result = assess_group_stop(make_context(),
            (make_axis("axis-1"), make_axis("axis-2", sample_window_id="window-old")))
        self.assertEqual(result.reason, "sample_window_id_mismatch")

    def test_stopped_flag_with_nonzero_speed_is_rejected(self):
        result = assess_group_stop(make_context(),
            (make_axis("axis-1", phase="STOPPED", speed_abs=0.2),
             make_axis("axis-2", phase="STOPPED", speed_abs=0.0)))
        self.assertEqual(result.reason,
                         "stopped_phase_conflicts_with_nonzero_speed")

    def test_non_finite_speed_is_rejected(self):
        result = assess_group_stop(make_context(),
            (make_axis("axis-1", speed_abs=float("nan")), make_axis("axis-2")))
        self.assertEqual(result.reason, "invalid_speed_feedback")

    def test_unknown_stop_phase_is_indeterminate(self):
        result = assess_group_stop(make_context(),
            (make_axis("axis-1", phase="MAYBE"), make_axis("axis-2")))
        self.assertEqual(result.reason, "unknown_stop_phase")

class PowerLossAndCoordinationTests(unittest.TestCase):
    def test_normal_power_allows_group_stop_progress(self):
        result = assess_group_stop(make_context(), normal_stopping_axes())
        self.assertEqual(result.status, "STOPPING")

    def test_mains_loss_with_valid_dc_reserve_and_sink_allows_stop(self):
        power = PowerState(mains_available=False, dc_link_available=True,
                           dc_energy_reserve_valid=True,
                           braking_sink_available=True)
        result = assess_group_stop(make_context(power=power), normal_stopping_axes())
        self.assertEqual(result.status, "STOPPING")

    def test_mains_loss_without_valid_dc_reserve_is_uncontrolled(self):
        power = PowerState(mains_available=False, dc_link_available=True,
                           dc_energy_reserve_valid=False)
        result = assess_group_stop(make_context(power=power), normal_stopping_axes())
        self.assertEqual(result.reason,
                         "drive_energy_or_regenerative_absorption_path_unavailable")

    def test_dc_link_loss_blocks_electrical_stop(self):
        power = PowerState(dc_link_available=False)
        result = assess_group_stop(make_context(power=power), normal_stopping_axes())
        self.assertEqual(result.status, "UNCONTROLLED_STOP")

    def test_shared_regenerative_sink_loss_blocks_group_stop(self):
        power = PowerState(braking_sink_available=False)
        result = assess_group_stop(make_context(power=power), normal_stopping_axes())
        self.assertEqual(result.reason,
                         "drive_energy_or_regenerative_absorption_path_unavailable")

    def test_network_loss_can_only_claim_local_fallback(self):
        power = PowerState(network_available=False)
        axes = (make_axis("axis-1", local_stop_fallback_configured=True),
                make_axis("axis-2", local_stop_fallback_configured=True))
        result = assess_group_stop(make_context(power=power), axes)
        self.assertEqual(result.status, "LOCAL_FALLBACK_ONLY")

    def test_local_fallback_is_not_assumed_for_every_axis(self):
        power = PowerState(network_available=False)
        axes = (make_axis("axis-1", local_stop_fallback_configured=True),
                make_axis("axis-2", local_stop_fallback_configured=False))
        result = assess_group_stop(make_context(power=power), axes)
        self.assertEqual(result.status, "UNCONTROLLED_STOP")

    def test_local_fallback_without_energy_sink_is_rejected(self):
        power = PowerState(network_available=False,
                           braking_sink_available=False)
        axes = (make_axis("axis-1", local_stop_fallback_configured=True),
                make_axis("axis-2", local_stop_fallback_configured=True))
        result = assess_group_stop(make_context(power=power), axes)
        self.assertEqual(result.status, "UNCONTROLLED_STOP")

    def test_control_supply_loss_does_not_claim_coordinated_stop(self):
        power = PowerState(control_supply_available=False)
        axes = (make_axis("axis-1", local_stop_fallback_configured=True),
                make_axis("axis-2", local_stop_fallback_configured=True))
        result = assess_group_stop(make_context(power=power), axes)
        self.assertEqual(result.status, "UNCONTROLLED_STOP")

    def test_controller_restart_does_not_reuse_old_stop_state(self):
        power = PowerState(controller_alive=False)
        result = assess_group_stop(make_context(power=power),
            normal_stopping_axes())
        self.assertEqual(result.status, "UNCONTROLLED_STOP")

class StopSemanticsTests(unittest.TestCase):
    def test_group_stopped_requires_all_required_axes_at_zero_speed(self):
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0),
                make_axis("axis-2", phase="CONTROLLED_STOPPING", speed_abs=0.01))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "STOPPING")

    def test_all_axes_at_standstill_confirms_stop(self):
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0),
                make_axis("axis-2", phase="STOPPED", speed_abs=0.0))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "STOPPED")

    def test_coasting_is_not_misreported_as_controlled_stop(self):
        axes = (make_axis("axis-1", phase="COASTING"),
                make_axis("axis-2", phase="CONTROLLED_STOPPING"))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "UNCONTROLLED_STOP")

    def test_sto_alone_does_not_mean_controlled_deceleration(self):
        axes = (make_axis("axis-1", phase="COASTING", sto_active=True),
                make_axis("axis-2", phase="COASTING", sto_active=True))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "UNCONTROLLED_STOP")

    def test_ss1_completed_and_sto_active_at_standstill_is_accepted_as_stopped(self):
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0,
                          ss1_complete=True, sto_active=True),
                make_axis("axis-2", phase="STOPPED", speed_abs=0.0,
                          ss1_complete=True, sto_active=True))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "STOPPED")

    def test_ss1_complete_with_nonzero_speed_is_rejected(self):
        axes = (make_axis("axis-1", ss1_complete=True, speed_abs=0.1),
                make_axis("axis-2"))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.reason,
                         "ss1_complete_conflicts_with_nonzero_speed")

    def test_dynamic_brake_stop_requires_product_rating_and_feedback(self):
        axes = (
            make_axis("axis-1", phase="MECHANICAL_BRAKE_STOPPING",
                      brake_present=True, brake_dynamic_stop_rated=True,
                      brake_command="CLOSED", brake_feedback="CLOSED",
                      brake_feedback_fresh=True),
            make_axis("axis-2", phase="MECHANICAL_BRAKE_STOPPING",
                      brake_present=True, brake_dynamic_stop_rated=True,
                      brake_command="CLOSED", brake_feedback="CLOSED",
                      brake_feedback_fresh=True),
        )
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "STOPPING")
        self.assertEqual(result.reason,
                         "mechanical_emergency_brake_path_active_group_sync_not_proven")

    def test_fail_safe_dynamic_brake_can_be_local_fallback_without_dc_link(self):
        power = PowerState(mains_available=False, dc_link_available=False,
                           dc_energy_reserve_valid=False,
                           brake_supply_available=False)
        axes = (
            make_axis("axis-1", phase="MECHANICAL_BRAKE_STOPPING",
                      brake_present=True, brake_dynamic_stop_rated=True,
                      brake_spring_applied=True, brake_feedback="CLOSED",
                      brake_feedback_fresh=True),
            make_axis("axis-2", phase="MECHANICAL_BRAKE_STOPPING",
                      brake_present=True, brake_dynamic_stop_rated=True,
                      brake_spring_applied=True, brake_feedback="CLOSED",
                      brake_feedback_fresh=True),
        )
        result = assess_group_stop(make_context(power=power), axes)
        self.assertEqual(result.status, "LOCAL_FALLBACK_ONLY")
        self.assertEqual(result.reason,
                         "independent_mechanical_brake_path_group_sync_not_proven")

    def test_static_holding_brake_is_not_assumed_to_be_dynamic_stop_brake(self):
        axes = (
            make_axis("axis-1", phase="MECHANICAL_BRAKE_STOPPING",
                      brake_present=True, brake_dynamic_stop_rated=False,
                      brake_feedback="CLOSED", brake_feedback_fresh=True),
            make_axis("axis-2"),
        )
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "UNCONTROLLED_STOP")

class MechanicalHoldTests(unittest.TestCase):
    def test_stopped_vertical_axis_without_confirmed_brake_is_not_held(self):
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0,
                          gravity_load=True), 
                make_axis("axis-2", phase="STOPPED", speed_abs=0.0))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "STOPPED")
        self.assertEqual(result.hold_status, "NOT_HELD")

    def test_brake_close_command_without_fresh_feedback_is_unknown(self):
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0,
                          gravity_load=True, brake_required=True,
                          brake_present=True, brake_static_hold_rated=True,
                          brake_command="CLOSED", brake_feedback="CLOSED",
                          brake_feedback_fresh=False),
                make_axis("axis-2", phase="STOPPED", speed_abs=0.0))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.hold_status, "HOLD_UNKNOWN")

    def test_open_brake_feedback_does_not_confirm_hold(self):
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0,
                          gravity_load=True, brake_required=True,
                          brake_present=True, brake_static_hold_rated=True,
                          brake_command="CLOSED", brake_feedback="OPEN",
                          brake_feedback_fresh=True),
                make_axis("axis-2", phase="STOPPED", speed_abs=0.0))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.hold_status, "NOT_HELD")

    def test_confirmed_static_brake_feedback_confirms_hold_state_only(self):
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0,
                          gravity_load=True, brake_required=True,
                          brake_present=True, brake_static_hold_rated=True,
                          brake_command="CLOSED", brake_feedback="CLOSED",
                          brake_feedback_fresh=True),
                make_axis("axis-2", phase="STOPPED", speed_abs=0.0))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "STOPPED")
        self.assertEqual(result.hold_status, "HELD_CONFIRMED")

    def test_power_loss_uses_fail_safe_spring_applied_brake_feedback(self):
        power = PowerState(brake_supply_available=False)
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0,
                          gravity_load=True, brake_required=True,
                          brake_present=True, brake_static_hold_rated=True,
                          brake_spring_applied=True, brake_feedback="CLOSED",
                          brake_feedback_fresh=True),
                make_axis("axis-2", phase="STOPPED", speed_abs=0.0))
        result = assess_group_stop(make_context(power=power), axes)
        self.assertEqual(result.hold_status, "HELD_CONFIRMED")

    def test_power_loss_without_spring_applied_brake_does_not_confirm_hold(self):
        power = PowerState(brake_supply_available=False)
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0,
                          gravity_load=True, brake_required=True,
                          brake_present=True, brake_static_hold_rated=True,
                          brake_spring_applied=False, brake_feedback="CLOSED",
                          brake_feedback_fresh=True),
                make_axis("axis-2", phase="STOPPED", speed_abs=0.0))
        result = assess_group_stop(make_context(power=power), axes)
        self.assertEqual(result.hold_status, "NOT_HELD")

    def test_sbc_not_confirmed_keeps_safe_hold_status_unknown(self):
        axes = (make_axis("axis-1", phase="STOPPED", speed_abs=0.0,
                          gravity_load=True, brake_required=True,
                          brake_present=True, brake_static_hold_rated=True,
                          brake_command="CLOSED", brake_feedback="CLOSED",
                          brake_feedback_fresh=True, sbc_required=True,
                          ss1_complete=True, sbc_active=False),
                make_axis("axis-2", phase="STOPPED", speed_abs=0.0))
        result = assess_group_stop(make_context(), axes)
        self.assertEqual(result.status, "STOPPED")
        self.assertEqual(result.hold_status, "HOLD_UNKNOWN")

if __name__ == "__main__":
    unittest.main()

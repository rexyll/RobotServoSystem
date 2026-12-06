"""Offline EtherCAT DC fault/recovery qualification reference; not a safety function."""
from dataclasses import dataclass, replace
from enum import Enum

class State(str, Enum):
    RUNNING="RUNNING"
    MOTION_INHIBITED="MOTION_INHIBITED"
    RECOVERY_WAIT="RECOVERY_WAIT"
    REQUALIFY="REQUALIFY"
    READY_TO_REARM="READY_TO_REARM"
    FAULT_LATCHED="FAULT_LATCHED"

@dataclass(frozen=True)
class Signals:
    hard_fault: bool=False
    soft_fault: bool=False
    safe_response_confirmed: bool=False
    link_stable: bool=False
    slaves_expected: bool=False
    topology_stable: bool=False
    pdo_fresh: bool=False
    wkc_ok: bool=False
    dc_monitor_valid: bool=False
    dc_within_limit: bool=False
    reference_clock_valid: bool=False
    host_deadline_ok: bool=False
    drives_ready: bool=False
    command_reinitialized: bool=False
    operator_authorized: bool=False
    safety_chain_ok: bool=False
    reference_clock_changed: bool=False
    clock_mapping_rebuilt: bool=False

@dataclass(frozen=True)
class Snapshot:
    state: State=State.RUNNING
    stable_count: int=0
    mapping_valid: bool=True
    reason: str="startup"

def qualification_ok(s, mapping_valid):
    return all((s.link_stable,s.slaves_expected,s.topology_stable,s.pdo_fresh,
        s.wkc_ok,s.dc_monitor_valid,s.dc_within_limit,s.reference_clock_valid,
        mapping_valid,s.host_deadline_ok,s.drives_ready,s.safety_chain_ok))

def advance(snapshot, signals, stable_cycles_required=5):
    if stable_cycles_required < 1:
        raise ValueError("stable_cycles_required must be >= 1")
    mapping_valid = snapshot.mapping_valid and not signals.reference_clock_changed
    if signals.clock_mapping_rebuilt and signals.reference_clock_valid and signals.topology_stable:
        mapping_valid = True
    if signals.hard_fault:
        return Snapshot(State.FAULT_LATCHED,0,mapping_valid,"hard_fault")
    if snapshot.state == State.FAULT_LATCHED:
        if signals.operator_authorized and signals.safe_response_confirmed and qualification_ok(signals,mapping_valid):
            return Snapshot(State.REQUALIFY,1,mapping_valid,"authorized_fault_reset")
        return Snapshot(State.FAULT_LATCHED,0,mapping_valid,"fault_latched")
    if signals.soft_fault or not qualification_ok(signals,mapping_valid):
        if snapshot.state == State.RUNNING:
            return Snapshot(State.MOTION_INHIBITED,0,mapping_valid,"qualification_lost")
        if snapshot.state in (State.REQUALIFY,State.READY_TO_REARM):
            return Snapshot(State.RECOVERY_WAIT,0,mapping_valid,"qualification_interrupted")
        if snapshot.state == State.MOTION_INHIBITED:
            return Snapshot(State.RECOVERY_WAIT,0,mapping_valid,"awaiting_recovery")
        if snapshot.state == State.RECOVERY_WAIT:
            return Snapshot(State.RECOVERY_WAIT,0,mapping_valid,"awaiting_recovery")
    if snapshot.state == State.MOTION_INHIBITED:
        if signals.safe_response_confirmed:
            return Snapshot(State.RECOVERY_WAIT,0,mapping_valid,"safe_response_confirmed")
        return Snapshot(State.MOTION_INHIBITED,0,mapping_valid,"safe_response_pending")
    if snapshot.state == State.RECOVERY_WAIT:
        return Snapshot(State.REQUALIFY,1,mapping_valid,"qualification_started")
    if snapshot.state == State.REQUALIFY:
        count=snapshot.stable_count+1
        if count >= stable_cycles_required:
            return Snapshot(State.READY_TO_REARM,count,mapping_valid,"stable_window_passed")
        return Snapshot(State.REQUALIFY,count,mapping_valid,"stable_window")
    if snapshot.state == State.READY_TO_REARM:
        if signals.operator_authorized and signals.drives_ready and signals.command_reinitialized and signals.safety_chain_ok:
            return Snapshot(State.RUNNING,0,mapping_valid,"explicit_rearm")
        return Snapshot(State.READY_TO_REARM,snapshot.stable_count,mapping_valid,"awaiting_explicit_rearm")
    return replace(snapshot,mapping_valid=mapping_valid,reason="running")

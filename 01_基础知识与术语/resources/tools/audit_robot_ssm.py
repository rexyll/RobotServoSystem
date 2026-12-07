#!/usr/bin/env python3
"""Audit dynamic SSM timing, speed envelopes and fail-safe state transitions.

This tool validates records and selected logic invariants only. It is not a
real-time safety controller, robot simulator, certified speed limiter, or
PL/SIL/PFH calculator.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Mapping

RESPONSE_COLUMNS = {
    "scenario_id", "configuration_id", "path_id", "phase_order",
    "concurrency_group", "component_id", "component_name", "delay_max_ms",
    "data_basis", "evidence_id", "clock_id", "measurement_or_calculation_ref",
}
SPEED_COLUMNS = {
    "profile_id", "scenario_id", "configuration_id", "pose_class",
    "payload_tool_class", "approach_direction", "external_axis_state",
    "available_distance_lower_mm", "speed_limit_upper_mm_s",
    "monitored_speed_point_set", "stop_function", "stopping_time_upper_ms",
    "stopping_distance_upper_mm", "validity_basis", "evidence_id",
    "review_status",
}
TRANSITION_COLUMNS = {
    "from_state", "event", "guard_condition", "to_state",
    "ordinary_motion_request", "safety_monitored_speed_state",
    "protective_field_state", "fail_safe_action",
    "automatic_restart_allowed", "risk_assessment_ref", "srs_ref",
    "evidence_id", "review_status",
}
INVALID = {"", "tbd", "unknown", "pending", "n/a", "none"}
NON_VALIDATED_BASES = {"", "tbd", "synthetic", "engineering-estimate", "assumed"}
SAFE_STOP_STATE = "PROTECTIVE_STOP_LATCHED"


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _unset(value: object) -> bool:
    s = _text(value).lower()
    return s in INVALID or s.startswith("tbd")


def _number(value: object, field: str, *, positive: bool = False) -> float:
    try:
        result = float(_text(value))
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be numeric and non-TBD") from None
    if not math.isfinite(result) or (result <= 0 if positive else result < 0):
        raise ValueError(f"{field} must be finite and {'> 0' if positive else '>= 0'}")
    return result


def audit_response_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    if not records:
        return {"ok": False, "row_count": 0, "paths": [], "errors": [{"code": "EMPTY_RESPONSE_BUDGET", "path_id": "", "message": "No timing rows"}], "warnings": []}
    missing = RESPONSE_COLUMNS - set(records[0].keys())
    if missing:
        return {"ok": False, "row_count": len(records), "paths": [], "errors": [{"code": "MISSING_COLUMNS", "path_id": "", "message": f"Missing columns: {sorted(missing)}"}], "warnings": []}

    groups: dict[tuple[str, str, str], dict[int, list[dict[str, object]]]] = defaultdict(lambda: defaultdict(list))
    seen: set[tuple[str, str, str, str]] = set()
    for row in records:
        scenario = _text(row.get("scenario_id"))
        config = _text(row.get("configuration_id"))
        path = _text(row.get("path_id"))
        component = _text(row.get("component_id"))
        key = (scenario, config, path, component)
        if key in seen:
            errors.append({"code": "DUPLICATE_COMPONENT", "path_id": path, "message": f"Duplicate component {component}"})
            continue
        seen.add(key)
        if any(_unset(row.get(k)) for k in ("scenario_id", "configuration_id", "path_id", "component_id", "concurrency_group", "evidence_id")):
            warnings.append({"code": "TIMING_TRACEABILITY_INCOMPLETE", "path_id": path, "message": f"Missing identity/evidence for component {component}"})
        try:
            order = int(_text(row.get("phase_order")))
            if order < 1:
                raise ValueError
            delay = _number(row.get("delay_max_ms"), "delay_max_ms")
        except ValueError as exc:
            errors.append({"code": "INVALID_TIMING_ROW", "path_id": path, "message": str(exc)})
            continue
        if _text(row.get("data_basis")).lower() in NON_VALIDATED_BASES:
            warnings.append({"code": "TIMING_NOT_VALIDATED", "path_id": path, "message": f"{component} basis is not measured/certified evidence"})
        groups[(scenario, config, path)][order].append({
            "component_id": component,
            "delay_max_ms": delay,
            "concurrency_group": _text(row.get("concurrency_group")),
        })

    path_results = []
    for (scenario, config, path), orders in sorted(groups.items()):
        total = 0.0
        phases = []
        for order, items in sorted(orders.items()):
            concurrent = {str(item["concurrency_group"]) for item in items}
            if len(concurrent) != 1 or "" in concurrent:
                errors.append({"code": "AMBIGUOUS_CONCURRENCY", "path_id": path, "message": f"phase_order={order} must share one non-empty concurrency_group"})
            phase_max = max(float(item["delay_max_ms"]) for item in items)
            total += phase_max
            phases.append({"phase_order": order, "concurrency_group": next(iter(concurrent)) if concurrent else "", "parallel_max_ms": phase_max, "components": len(items)})
        path_results.append({"scenario_id": scenario, "configuration_id": config, "path_id": path, "total_max_path_ms": total, "phases": phases})
    return {"ok": not errors, "row_count": len(records), "paths": path_results, "errors": errors, "warnings": warnings}


def audit_speed_envelope_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    if not records:
        return {"ok": False, "row_count": 0, "profiles": [], "errors": [{"code": "EMPTY_SPEED_ENVELOPE", "profile_id": "", "message": "No speed envelope rows"}], "warnings": []}
    missing = SPEED_COLUMNS - set(records[0].keys())
    if missing:
        return {"ok": False, "row_count": len(records), "profiles": [], "errors": [{"code": "MISSING_COLUMNS", "profile_id": "", "message": f"Missing columns: {sorted(missing)}"}], "warnings": []}

    groups: dict[tuple[str, str, str, str, str, str, str], list[dict[str, object]]] = defaultdict(list)
    seen = set()
    for row in records:
        profile = _text(row.get("profile_id"))
        scenario = _text(row.get("scenario_id"))
        config = _text(row.get("configuration_id"))
        key_condition = (
            _text(row.get("pose_class")), _text(row.get("payload_tool_class")),
            _text(row.get("approach_direction")), _text(row.get("external_axis_state")),
        )
        key = (profile, scenario, config, *key_condition)
        distance_value = _text(row.get("available_distance_lower_mm"))
        distance_key = key + (distance_value,)
        if distance_key in seen:
            errors.append({"code": "DUPLICATE_DISTANCE_BIN", "profile_id": profile, "message": f"Duplicate distance record for {key_condition}"})
            continue
        seen.add(distance_key)
        if any(_unset(row.get(k)) for k in ("profile_id", "scenario_id", "configuration_id", "evidence_id", "monitored_speed_point_set", "stop_function")):
            warnings.append({"code": "SPEED_PROFILE_TRACEABILITY_INCOMPLETE", "profile_id": profile, "message": "Missing profile, configuration, monitored points, stop function or evidence"})
        if _text(row.get("review_status")).lower() not in {"approved", "validated", "released"}:
            warnings.append({"code": "SPEED_PROFILE_NOT_APPROVED", "profile_id": profile, "message": "Speed envelope row is not approved/validated/released"})
        if _text(row.get("validity_basis")).lower() in NON_VALIDATED_BASES:
            warnings.append({"code": "SPEED_PROFILE_NOT_VALIDATED", "profile_id": profile, "message": "Envelope is not based on validated/certified data"})
        try:
            distance = _number(row.get("available_distance_lower_mm"), "available_distance_lower_mm")
            speed = _number(row.get("speed_limit_upper_mm_s"), "speed_limit_upper_mm_s")
            _number(row.get("stopping_time_upper_ms"), "stopping_time_upper_ms")
            _number(row.get("stopping_distance_upper_mm"), "stopping_distance_upper_mm")
        except ValueError as exc:
            errors.append({"code": "INVALID_SPEED_ENVELOPE_VALUE", "profile_id": profile, "message": str(exc)})
            continue
        groups[key].append({"distance_mm": distance, "speed_mm_s": speed})

    results = []
    for key, items in sorted(groups.items()):
        ordered = sorted(items, key=lambda item: float(item["distance_mm"]))
        for previous, current in zip(ordered, ordered[1:]):
            if float(current["distance_mm"]) > float(previous["distance_mm"]) and float(current["speed_mm_s"]) < float(previous["speed_mm_s"]):
                errors.append({"code": "NON_MONOTONIC_SPEED_ENVELOPE", "profile_id": key[0], "message": "Larger available separation must not have a lower allowed speed within the same validated condition"})
        results.append({
            "profile_id": key[0], "scenario_id": key[1], "configuration_id": key[2],
            "condition": list(key[3:]),
            "distance_speed_points": ordered,
            "note": "monotonicity check only; it does not compute a safe speed limit",
        })
    return {"ok": not errors, "row_count": len(records), "profiles": results, "errors": errors, "warnings": warnings}


def audit_transition_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    if not records:
        return {"ok": False, "row_count": 0, "errors": [{"code": "EMPTY_TRANSITION_POLICY", "message": "No transition policy rows"}], "warnings": []}
    missing = TRANSITION_COLUMNS - set(records[0].keys())
    if missing:
        return {"ok": False, "row_count": len(records), "errors": [{"code": "MISSING_COLUMNS", "message": f"Missing columns: {sorted(missing)}"}], "warnings": []}

    seen = set()
    required_fail_safe_events = {
        "sensor_track_or_comms_fault",
        "speed_timeout_or_invalid_data",
        "separation_violation_or_overspeed",
    }
    observed_fail_safe = set()
    for row in records:
        source = _text(row.get("from_state"))
        event = _text(row.get("event"))
        target = _text(row.get("to_state"))
        key = (source, event)
        if key in seen:
            errors.append({"code": "DUPLICATE_TRANSITION", "message": f"Duplicate transition {source}/{event}"})
            continue
        seen.add(key)
        if event in required_fail_safe_events:
            if target != SAFE_STOP_STATE or _text(row.get("fail_safe_action")).lower() not in {"protective_stop_and_latch", "protective_stop_if_speed_or_distance_limit_would_be_violated", "stop_and_latch"}:
                errors.append({"code": "FAIL_SAFE_TRANSITION_MISSING", "message": f"{event} must lead to {SAFE_STOP_STATE} with a stop/latch action"})
            else:
                observed_fail_safe.add(event)
        if source == "REDUCED_SPEED_PENDING" and target == "REDUCED_SPEED_MONITORED":
            guard = _text(row.get("guard_condition")).lower()
            monitor = _text(row.get("safety_monitored_speed_state")).lower()
            field = _text(row.get("protective_field_state")).lower()
            if "actual_speed" not in guard or "confirm" not in guard or "active" not in monitor:
                errors.append({"code": "UNCONFIRMED_SPEED_FIELD_SWITCH", "message": "Do not enter reduced monitored state before actual safe monitored speed is confirmed"})
            if "only_after_confirmed_speed" not in field and "retain_large_field" not in field:
                errors.append({"code": "PROTECTIVE_FIELD_SWITCH_UNSAFE", "message": "smaller protective field must not be selected before speed confirmation"})
        auto = _text(row.get("automatic_restart_allowed")).lower()
        if auto not in {"yes", "no"}:
            errors.append({"code": "INVALID_AUTO_RESTART_FLAG", "message": "automatic_restart_allowed must be yes/no"})
        if auto == "yes" and (_unset(row.get("risk_assessment_ref")) or _unset(row.get("srs_ref")) or _text(row.get("review_status")).lower() not in {"approved", "validated", "released"}):
            errors.append({"code": "AUTO_RESTART_WITHOUT_APPROVAL", "message": "automatic restart requires approved SRS/risk assessment and released policy"})
        if _text(row.get("review_status")).lower() not in {"approved", "validated", "released"} or _unset(row.get("evidence_id")):
            warnings.append({"code": "TRANSITION_POLICY_NOT_RELEASED", "message": f"{source}/{event} policy lacks release/evidence"})

    missing_events = sorted(required_fail_safe_events - observed_fail_safe)
    if missing_events:
        errors.append({"code": "MISSING_REQUIRED_FAIL_SAFE_EVENTS", "message": f"Missing fail-safe event rows: {missing_events}"})
    return {"ok": not errors, "row_count": len(records), "errors": errors, "warnings": warnings}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("response", "speed", "transition"))
    parser.add_argument("csv_file", type=Path)
    args = parser.parse_args()
    with args.csv_file.open("r", newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if args.mode == "response":
        report = audit_response_rows(rows)
    elif args.mode == "speed":
        report = audit_speed_envelope_rows(rows)
    else:
        report = audit_transition_rows(rows)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())

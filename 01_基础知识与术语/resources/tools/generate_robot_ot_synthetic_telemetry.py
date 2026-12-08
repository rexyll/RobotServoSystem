#!/usr/bin/env python3
"""Generate deterministic, explicitly synthetic robot OT telemetry as JSONL.

This tool is an offline fixture generator. It never opens sockets, accesses devices,
or emits actuator/control commands.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import uuid

ASSETS = (
    ("robot-controller-01", "robot_controller", "cell-a"),
    ("servo-drive-j1", "servo_drive", "cell-a"),
    ("plc-cell-a", "plc", "cell-a"),
    ("ethercat-master-a", "fieldbus_master", "cell-a"),
    ("switch-cell-a", "industrial_switch", "cell-a"),
)
NAMESPACE = uuid.UUID("9f2b4e18-bf6d-4d76-9ef7-b8f66a14dd01")
SCENARIOS = ("normal", "duplicate", "out_of_order", "clock_skew", "drop", "corrupt_schema")


def iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def build_records(count: int = 25, scenario: str = "normal", seed: int = 163, interval_ms: int = 1000):
    if count < 0 or interval_ms <= 0:
        raise ValueError("count must be >= 0 and interval_ms must be > 0")
    if scenario not in SCENARIOS:
        raise ValueError("unsupported scenario: " + scenario)
    rng = random.Random(seed)
    base = datetime(2026, 12, 8, 0, 0, 0, tzinfo=timezone.utc)
    records = []
    dropped = 0
    duplicated = 0
    for index in range(count):
        if scenario == "drop" and (index + 1) % 5 == 0:
            dropped += 1
            continue
        asset_id, asset_type, zone = ASSETS[index % len(ASSETS)]
        occurred = base + timedelta(milliseconds=index * interval_ms)
        offset_ms = 0
        time_status = "synchronized"
        if scenario == "clock_skew":
            offset_ms = 275
            occurred += timedelta(milliseconds=offset_ms)
            time_status = "degraded"
        observed = base + timedelta(milliseconds=index * interval_ms + 15)
        event_id = str(uuid.uuid5(NAMESPACE, f"robot-ot-poc:{seed}:{index}"))
        metric_name = {
            "servo_drive": "dc_bus_temperature",
            "robot_controller": "cpu_utilization",
            "plc": "scan_time",
            "fieldbus_master": "bus_cycle_jitter",
            "industrial_switch": "port_error_counter",
        }[asset_type]
        unit = {"dc_bus_temperature": "Cel", "cpu_utilization": "%", "scan_time": "ms",
                "bus_cycle_jitter": "us", "port_error_counter": "count"}[metric_name]
        value = round(rng.uniform(18.0, 42.0), 3) if unit != "count" else rng.randint(0, 3)
        record = {
            "schema_version": "1.0",
            "event_id": event_id,
            "event_name": "robot.ot.telemetry",
            "event_kind": "metric",
            "occurred_at": iso_utc(occurred),
            "observed_at": iso_utc(observed),
            "sequence_no": index,
            "asset": {"asset_id": asset_id, "asset_type": asset_type, "zone": zone},
            "source": {"system": "robot-ot-poc-simulator", "interface": "mock-jsonl", "adapter_version": "0.1.0"},
            "time_quality": {"clock_domain": "synthetic-lab-clock", "offset_ms": offset_ms,
                             "uncertainty_ms": 5 if not offset_ms else 280, "status": time_status},
            "quality_status": "accepted",
            "data_origin": "SYNTHETIC",
            "evidence_class": "synthetic",
            "read_only": True,
            "payload": {"metric_name": metric_name, "value": value, "unit": unit},
        }
        if scenario == "corrupt_schema" and index % 4 == 0:
            record["schema_version"] = "99.0"
        records.append(record)
        if scenario == "duplicate" and (index + 1) % 5 == 0:
            records.append(dict(record))
            duplicated += 1
    if scenario == "out_of_order":
        for index in range(0, len(records) - 1, 4):
            records[index], records[index + 1] = records[index + 1], records[index]
    return records, {"requested": count, "emitted": len(records), "dropped": dropped,
                      "duplicated": duplicated, "scenario": scenario, "seed": seed}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=25)
    parser.add_argument("--scenario", choices=SCENARIOS, default="normal")
    parser.add_argument("--seed", type=int, default=163)
    parser.add_argument("--interval-ms", type=int, default=1000)
    parser.add_argument("--output", type=Path, required=True, help="JSONL output path; use a temporary test directory")
    args = parser.parse_args()
    records, summary = build_records(args.count, args.scenario, args.seed, args.interval_ms)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    summary["output"] = str(args.output)
    summary["data_origin"] = "SYNTHETIC"
    summary["evidence_class"] = "synthetic"
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

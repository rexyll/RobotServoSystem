#!/usr/bin/env python3
"""In-process robot OT ingestion PoC: edge -> DMZ -> normalize -> sink.

This is a deterministic software simulation only. It opens no network connections,
does not use broker/database products, and cannot write to a robot, PLC, drive or bus.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path


REQUIRED = ("schema_version", "event_id", "event_name", "event_kind", "occurred_at",
            "observed_at", "sequence_no", "asset", "source", "time_quality",
            "quality_status", "data_origin", "evidence_class", "payload")
SECRET_KEYS = {"password", "token", "secret", "private_key", "client_secret"}
FORBIDDEN_CONTROL_KEYS = {"write_command", "motion_command", "control_command", "setpoint_command"}


def validate_event(event):
    errors = []
    if not isinstance(event, dict):
        return ["NOT_AN_OBJECT"]
    for key in REQUIRED:
        if key not in event:
            errors.append("MISSING_" + key.upper())
    if event.get("schema_version") != "1.0":
        errors.append("UNSUPPORTED_SCHEMA_VERSION")
    if not isinstance(event.get("event_id"), str) or not event.get("event_id"):
        errors.append("INVALID_EVENT_ID")
    for key in ("occurred_at", "observed_at"):
        value = event.get(key)
        try:
            if not isinstance(value, str):
                raise ValueError("not a string")
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            errors.append("INVALID_" + key.upper())
    if not isinstance(event.get("asset"), dict) or not event.get("asset", {}).get("asset_id"):
        errors.append("INVALID_ASSET_ID")
    if not isinstance(event.get("source"), dict):
        errors.append("INVALID_SOURCE")
    if not isinstance(event.get("payload"), dict):
        errors.append("INVALID_PAYLOAD")
    if event.get("data_origin") != "SYNTHETIC" or event.get("evidence_class") != "synthetic":
        errors.append("SYNTHETIC_PROVENANCE_REQUIRED")
    if event.get("read_only") is not True:
        errors.append("READ_ONLY_MARKER_REQUIRED")
    def walk(value):
        if isinstance(value, dict):
            for key, child in value.items():
                normalized = str(key).lower()
                if normalized in SECRET_KEYS:
                    errors.append("SECRET_FIELD_PROHIBITED")
                if normalized in FORBIDDEN_CONTROL_KEYS:
                    errors.append("CONTROL_COMMAND_FIELD_PROHIBITED")
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
    walk(event)
    return sorted(set(errors))


def run_pipeline(records, queue_capacity=1000, outage_start=-1, outage_count=0):
    if queue_capacity < 0 or outage_count < 0:
        raise ValueError("queue_capacity and outage_count must be >= 0")
    accepted = []
    seen = set()
    pending = []
    summary = {
        "received": len(records), "accepted": 0, "rejected": 0, "duplicates": 0,
        "dropped_queue_full": 0, "replayed_after_outage": 0, "out_of_order": 0,
        "fanout_deliveries": 0, "control_write_count": 0, "network_calls": 0,
        "data_origin": "SYNTHETIC", "evidence_class": "synthetic", "result": "passed",
    }
    last_sequence = None

    def process(event, replay=False):
        nonlocal last_sequence
        errors = validate_event(event)
        if errors:
            summary["rejected"] += 1
            return
        event_id = event["event_id"]
        if event_id in seen:
            summary["duplicates"] += 1
            return
        seen.add(event_id)
        sequence = event["sequence_no"]
        if isinstance(sequence, int) and last_sequence is not None and sequence < last_sequence:
            summary["out_of_order"] += 1
        if isinstance(sequence, int):
            last_sequence = sequence
        accepted.append(event)
        summary["accepted"] += 1
        summary["fanout_deliveries"] += 3
        if replay:
            summary["replayed_after_outage"] += 1

    for index, event in enumerate(records):
        in_outage = outage_count > 0 and outage_start <= index < outage_start + outage_count
        if in_outage:
            if len(pending) >= queue_capacity:
                summary["dropped_queue_full"] += 1
            else:
                pending.append(event)
        else:
            process(event)
    for event in pending:
        process(event, replay=True)
    if summary["rejected"] or summary["dropped_queue_full"]:
        summary["result"] = "partial"
    return accepted, summary


def load_jsonl(path):
    records = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON on line {line_number}: {exc}") from exc
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--queue-capacity", type=int, default=1000)
    parser.add_argument("--outage-start", type=int, default=-1)
    parser.add_argument("--outage-count", type=int, default=0)
    args = parser.parse_args()
    records = load_jsonl(args.input)
    accepted, summary = run_pipeline(records, args.queue_capacity, args.outage_start, args.outage_count)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        for event in accepted:
            handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

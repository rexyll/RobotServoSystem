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
            "quality_status", "data_origin", "evidence_class", "read_only", "payload")
EVENT_KINDS = {"metric", "status", "alarm", "heartbeat", "network"}
QUALITY_STATES = {"accepted", "partial", "rejected", "unknown"}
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
    if not isinstance(event.get("event_name"), str) or not event.get("event_name"):
        errors.append("INVALID_EVENT_NAME")
    if event.get("event_kind") not in EVENT_KINDS:
        errors.append("INVALID_EVENT_KIND")
    for key in ("occurred_at", "observed_at"):
        value = event.get(key)
        try:
            if not isinstance(value, str):
                raise ValueError("not a string")
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ValueError("timezone is required")
        except ValueError:
            errors.append("INVALID_" + key.upper())
    sequence = event.get("sequence_no")
    if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
        errors.append("INVALID_SEQUENCE_NO")
    asset = event.get("asset")
    if not isinstance(asset, dict) or any(not isinstance(asset.get(key), str) or not asset.get(key)
                                          for key in ("asset_id", "asset_type", "zone")):
        errors.append("INVALID_ASSET_METADATA")
    source = event.get("source")
    if not isinstance(source, dict) or any(not isinstance(source.get(key), str) or not source.get(key)
                                           for key in ("system", "interface", "adapter_version")):
        errors.append("INVALID_SOURCE_METADATA")
    time_quality = event.get("time_quality")
    if not isinstance(time_quality, dict):
        errors.append("INVALID_TIME_QUALITY")
    else:
        offset = time_quality.get("offset_ms")
        uncertainty = time_quality.get("uncertainty_ms")
        if not isinstance(time_quality.get("clock_domain"), str) or not time_quality.get("clock_domain"):
            errors.append("INVALID_CLOCK_DOMAIN")
        if isinstance(offset, bool) or not isinstance(offset, (int, float)):
            errors.append("INVALID_CLOCK_OFFSET")
        if isinstance(uncertainty, bool) or not isinstance(uncertainty, (int, float)) or uncertainty < 0:
            errors.append("INVALID_CLOCK_UNCERTAINTY")
        if time_quality.get("status") not in {"synchronized", "degraded", "unknown"}:
            errors.append("INVALID_CLOCK_STATUS")
    if event.get("quality_status") not in QUALITY_STATES:
        errors.append("INVALID_QUALITY_STATUS")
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
    observed_sequences = []
    partial_event_ids = []
    summary = {
        "received": len(records), "accepted": 0, "partial": 0, "rejected": 0, "duplicates": 0,
        "dropped_queue_full": 0, "replayed_after_outage": 0, "out_of_order": 0,
        "sequence_gaps": 0, "fanout_deliveries": 0, "control_write_count": 0, "network_calls": 0,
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
        observed_sequences.append(sequence)
        if last_sequence is not None and sequence < last_sequence:
            summary["out_of_order"] += 1
        if last_sequence is None or sequence > last_sequence:
            last_sequence = sequence
        quality = event["quality_status"]
        if quality == "partial":
            summary["partial"] += 1
            partial_event_ids.append(event_id)
            return
        if quality in {"rejected", "unknown"}:
            summary["rejected"] += 1
            return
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
    ordered_sequences = sorted(set(observed_sequences))
    summary["sequence_gaps"] = sum(max(0, current - previous - 1)
                                   for previous, current in zip(ordered_sequences, ordered_sequences[1:]))
    summary["partial_event_ids"] = partial_event_ids
    if summary["partial"] or summary["rejected"] or summary["dropped_queue_full"] or summary["sequence_gaps"]:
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

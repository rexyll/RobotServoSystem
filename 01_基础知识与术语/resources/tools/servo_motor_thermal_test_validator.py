#!/usr/bin/env python3
"""Validate synchronized motor thermal test manifest and slow-channel records."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
from collections import defaultdict
from pathlib import Path


EVIDENCE_TYPES = {"synthetic_calculation", "manufacturer_documentation", "measured", "estimated", "identified"}
SAMPLE_STATES = {"valid", "invalid", "estimated", "substituted"}


def _finite(value, name, *, minimum=None, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite JSON number")
    value = float(value)
    if positive and value <= 0:
        raise ValueError(f"{name} must be > 0")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def validate_thermal_test_dataset(case: dict) -> dict:
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")
    evidence = case.get("evidence_type")
    if evidence not in EVIDENCE_TYPES:
        raise ValueError("evidence_type must identify the evidence class")
    test_date_text = case.get("test_date")
    try:
        test_date = dt.date.fromisoformat(test_date_text)
    except (TypeError, ValueError):
        raise ValueError("test_date must be ISO date YYYY-MM-DD")

    run = case.get("run_configuration")
    required_run_fields = [
        "motor_identity", "drive_identity", "drive_firmware", "mounting_configuration",
        "cooling_configuration", "load_profile_id"
    ]
    if not isinstance(run, dict):
        raise ValueError("run_configuration must be an object")
    missing_run = [field for field in required_run_fields if not isinstance(run.get(field), str) or not run[field].strip()]
    if missing_run:
        raise ValueError(f"run_configuration missing required fields: {missing_run}")
    _finite(run.get("ambient_temperature_c"), "run_configuration.ambient_temperature_c")

    timebase = case.get("timebase")
    if not isinstance(timebase, dict):
        raise ValueError("timebase must be an object")
    clock_id = timebase.get("clock_id")
    method = timebase.get("synchronization_method")
    if not isinstance(clock_id, str) or not clock_id.strip():
        raise ValueError("timebase.clock_id must be non-empty")
    if not isinstance(method, str) or not method.strip():
        raise ValueError("timebase.synchronization_method must be non-empty")
    alignment_uncertainty = _finite(timebase.get("maximum_alignment_uncertainty_s"), "timebase.maximum_alignment_uncertainty_s", minimum=0.0)
    allowed_skew = _finite(case.get("maximum_allowed_channel_skew_s"), "maximum_allowed_channel_skew_s", minimum=0.0)
    if alignment_uncertainty > allowed_skew:
        raise ValueError("timebase alignment uncertainty exceeds maximum_allowed_channel_skew_s")

    channels = case.get("channels")
    if not isinstance(channels, list) or not channels:
        raise ValueError("channels must be a non-empty array")
    channel_map = {}
    for channel in channels:
        if not isinstance(channel, dict):
            raise ValueError("each channel definition must be an object")
        channel_id = channel.get("channel_id")
        if not isinstance(channel_id, str) or not channel_id.strip() or channel_id in channel_map:
            raise ValueError("channel_id values must be unique non-empty strings")
        for field in ("quantity", "unit", "instrument_or_sensor_id", "measurement_location"):
            if not isinstance(channel.get(field), str) or not channel[field].strip():
                raise ValueError(f"channel {channel_id} requires {field}")
        period = _finite(channel.get("expected_period_s"), f"{channel_id}.expected_period_s", positive=True)
        max_gap = _finite(channel.get("maximum_valid_sample_gap_s"), f"{channel_id}.maximum_valid_sample_gap_s", positive=True)
        if max_gap < period:
            raise ValueError(f"channel {channel_id} maximum_valid_sample_gap_s cannot be smaller than expected_period_s")
        if channel.get("clock_id") != clock_id:
            raise ValueError(f"channel {channel_id} does not use the declared common clock_id; normalize clock mapping before validation")
        calibration_status = channel.get("calibration_status")
        if calibration_status == "valid":
            if not isinstance(channel.get("calibration_certificate_ref"), str) or not channel["calibration_certificate_ref"].strip():
                raise ValueError(f"channel {channel_id} needs calibration_certificate_ref")
            try:
                due_date = dt.date.fromisoformat(channel.get("calibration_valid_until"))
            except (TypeError, ValueError):
                raise ValueError(f"channel {channel_id} calibration_valid_until must be ISO date")
            if due_date < test_date:
                raise ValueError(f"channel {channel_id} calibration expired before test_date")
        elif calibration_status != "not_required_synthetic" or evidence != "synthetic_calculation":
            raise ValueError(f"channel {channel_id} must have valid calibration or be explicitly synthetic")
        channel_map[channel_id] = channel

    records = case.get("samples")
    if not isinstance(records, list) or not records:
        raise ValueError("samples must be a non-empty array")
    per_channel = defaultdict(list)
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(f"samples[{index}] must be an object")
        channel_id = record.get("channel_id")
        if channel_id not in channel_map:
            raise ValueError(f"samples[{index}] references unknown channel_id")
        timestamp = _finite(record.get("time_s"), f"samples[{index}].time_s")
        value = _finite(record.get("value"), f"samples[{index}].value")
        state = record.get("sample_state")
        if state not in SAMPLE_STATES:
            raise ValueError(f"samples[{index}].sample_state is invalid")
        per_channel[channel_id].append((timestamp, value, state))

    counts = {}
    gaps = {}
    invalid_counts = {}
    for channel_id, channel in channel_map.items():
        points = sorted(per_channel.get(channel_id, []), key=lambda item: item[0])
        if len(points) < 2:
            raise ValueError(f"channel {channel_id} requires at least two samples")
        times = [p[0] for p in points]
        if any(b <= a for a, b in zip(times, times[1:])):
            raise ValueError(f"channel {channel_id} has duplicate timestamps")
        valid_times = [p[0] for p in points if p[2] == "valid"]
        if len(valid_times) < 2:
            raise ValueError(f"channel {channel_id} requires at least two valid samples")
        max_observed_gap = max(b - a for a, b in zip(valid_times, valid_times[1:]))
        if max_observed_gap > float(channel["maximum_valid_sample_gap_s"]):
            raise ValueError(f"channel {channel_id} valid sample gap {max_observed_gap} s exceeds declared maximum")
        counts[channel_id] = len(points)
        gaps[channel_id] = max_observed_gap
        invalid_counts[channel_id] = sum(1 for p in points if p[2] != "valid")

    raw_files = case.get("raw_data_files", [])
    if not isinstance(raw_files, list):
        raise ValueError("raw_data_files must be an array")
    seen_paths = set()
    for raw in raw_files:
        if not isinstance(raw, dict):
            raise ValueError("each raw_data_files entry must be an object")
        path = raw.get("path")
        digest = raw.get("sha256")
        if not isinstance(path, str) or not path.strip() or path in seen_paths:
            raise ValueError("raw data file paths must be unique non-empty strings")
        if not isinstance(digest, str) or len(digest) != 64 or any(ch not in "0123456789abcdefABCDEF" for ch in digest):
            raise ValueError(f"raw data file {path} requires a 64-character SHA-256")
        if raw.get("clock_id") != clock_id:
            raise ValueError(f"raw data file {path} does not use the declared common clock_id")
        seen_paths.add(path)

    warnings = []
    if any(invalid_counts.values()):
        warnings.append("Non-valid samples are present; retain them with state labels and exclude them from model fitting unless explicitly justified.")
    if not raw_files:
        warnings.append("No raw high-bandwidth waveform file references were supplied; the manifest covers only the listed trend channels.")
    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "evidence_type": evidence,
        "test_date": test_date.isoformat(),
        "clock_id": clock_id,
        "channel_count": len(channel_map),
        "sample_count": len(records),
        "valid_sample_count": sum(counts.values()) - sum(invalid_counts.values()),
        "samples_per_channel": counts,
        "maximum_valid_gap_s_by_channel": gaps,
        "non_valid_sample_count_by_channel": invalid_counts,
        "raw_data_file_count": len(raw_files),
        "warnings": warnings,
        "verdict": "DATA_INTEGRITY_CHECK_ONLY_NOT_THERMAL_TEST_ACCEPTANCE"
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = validate_thermal_test_dataset(case)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

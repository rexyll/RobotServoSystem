#!/usr/bin/env python3
"""Offline DC synchronization health classifier.

Consumes already measured CSV records. It does not read EtherCAT registers,
control clocks, or define functional-safety reactions. All thresholds are
explicit configuration values and must be derived from target-system evidence.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Limits:
    dc_soft_ns: float
    dc_hard_ns: float
    drift_soft_ppb: float
    drift_hard_ppb: float
    host_lateness_soft_ns: float
    host_lateness_hard_ns: float
    max_sample_age_ns: int
    max_pdo_freshness_cycles: int
    consecutive_soft_samples: int = 3
    drive_latch_hard_ns: float = 0.0
    axis_skew_hard_ns: float = 0.0

    def validate(self) -> None:
        values = [self.dc_soft_ns, self.dc_hard_ns, self.drift_soft_ppb,
                  self.drift_hard_ppb, self.host_lateness_soft_ns,
                  self.host_lateness_hard_ns]
        if any(not math.isfinite(v) or v < 0 for v in values):
            raise ValueError("thresholds must be finite and non-negative")
        if self.dc_soft_ns > self.dc_hard_ns:
            raise ValueError("DC soft threshold exceeds hard threshold")
        if self.drift_soft_ppb > self.drift_hard_ppb:
            raise ValueError("drift soft threshold exceeds hard threshold")
        if self.host_lateness_soft_ns > self.host_lateness_hard_ns:
            raise ValueError("host soft threshold exceeds hard threshold")
        if self.max_sample_age_ns <= 0 or self.max_pdo_freshness_cycles < 0:
            raise ValueError("invalid freshness limits")
        if self.consecutive_soft_samples <= 0:
            raise ValueError("consecutive_soft_samples must be positive")


def _number(row: dict[str, str], key: str) -> float | None:
    raw = row.get(key, "")
    if raw is None or raw.strip() == "":
        return None
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"invalid numeric field {key}: {raw}") from exc
    if not math.isfinite(value):
        raise ValueError(f"non-finite numeric field {key}")
    return value


def classify(row: dict[str, str], limits: Limits, soft_streak: int = 0) -> dict[str, Any]:
    limits.validate()
    reasons: list[str] = []
    required = ["sample_age_ns", "dc_offset_ns", "estimated_drift_ppb",
                "host_deadline_lateness_ns", "pdo_freshness_cycles"]
    if any(row.get(k, "").strip() == "" for k in required):
        return {"state": "UNKNOWN", "reasons": ["missing_required_measurement"],
                "soft_streak": 0}

    age = _number(row, "sample_age_ns")
    dc = abs(_number(row, "dc_offset_ns") or 0.0)
    drift = abs(_number(row, "estimated_drift_ppb") or 0.0)
    late = max(0.0, _number(row, "host_deadline_lateness_ns") or 0.0)
    fresh = _number(row, "pdo_freshness_cycles")
    drive_latch = _number(row, "drive_latch_phase_ns")
    axis_skew = _number(row, "axis_skew_ns")
    wkc_ok = row.get("wkc_ok", "true").strip().lower() in ("1", "true", "yes")
    dc_sync_ok = row.get("dc_sync_ok", "true").strip().lower() in ("1", "true", "yes")
    reference_ok = row.get("reference_clock_ok", "true").strip().lower() in ("1", "true", "yes")

    if age is None or age > limits.max_sample_age_ns:
        return {"state": "UNKNOWN", "reasons": ["stale_measurement"],
                "soft_streak": 0}
    if not reference_ok:
        return {"state": "UNKNOWN", "reasons": ["reference_clock_invalid"],
                "soft_streak": 0}
    if not wkc_ok:
        return {"state": "UNKNOWN", "reasons": ["communication_or_wkc_invalid"],
                "soft_streak": 0}
    if not dc_sync_ok:
        return {"state": "UNSYNCHRONIZED", "reasons": ["dc_sync_monitor_fault"],
                "soft_streak": 0}
    if fresh is None or fresh > limits.max_pdo_freshness_cycles:
        return {"state": "HOST_DEADLINE_FAULT", "reasons": ["pdo_stale"],
                "soft_streak": 0}
    if late >= limits.host_lateness_hard_ns and limits.host_lateness_hard_ns > 0:
        return {"state": "HOST_DEADLINE_FAULT", "reasons": ["host_deadline_hard_limit"],
                "soft_streak": 0}
    if (limits.drive_latch_hard_ns > 0 and drive_latch is not None
            and abs(drive_latch) >= limits.drive_latch_hard_ns):
        return {"state": "DRIVE_EXECUTION_FAULT", "reasons": ["drive_latch_hard_limit"],
                "soft_streak": 0}
    if (limits.axis_skew_hard_ns > 0 and axis_skew is not None
            and abs(axis_skew) >= limits.axis_skew_hard_ns):
        return {"state": "DRIVE_EXECUTION_FAULT", "reasons": ["axis_skew_hard_limit"],
                "soft_streak": 0}
    if dc >= limits.dc_hard_ns and limits.dc_hard_ns > 0:
        return {"state": "UNSYNCHRONIZED", "reasons": ["dc_offset_hard_limit"],
                "soft_streak": 0}
    if drift >= limits.drift_hard_ppb and limits.drift_hard_ppb > 0:
        return {"state": "DEGRADED", "reasons": ["drift_hard_limit"],
                "soft_streak": 0}

    soft = False
    if dc >= limits.dc_soft_ns and limits.dc_soft_ns > 0:
        reasons.append("dc_offset_soft_limit")
        soft = True
    if drift >= limits.drift_soft_ppb and limits.drift_soft_ppb > 0:
        reasons.append("drift_soft_limit")
        soft = True
    if late >= limits.host_lateness_soft_ns and limits.host_lateness_soft_ns > 0:
        reasons.append("host_deadline_soft_limit")
        soft = True
    streak = soft_streak + 1 if soft else 0
    if soft and streak >= limits.consecutive_soft_samples:
        return {"state": "DEGRADED", "reasons": reasons, "soft_streak": streak}
    return {"state": "HEALTHY", "reasons": reasons, "soft_streak": streak}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--limits", required=True, type=Path,
                   help="JSON with fields matching Limits")
    args = p.parse_args()
    limits = Limits(**json.loads(args.limits.read_text(encoding="utf-8")))
    limits.validate()
    streak = 0
    with args.csv.open(newline="", encoding="utf-8") as f:
        for index, row in enumerate(csv.DictReader(f), start=1):
            result = classify(row, limits, streak)
            streak = int(result["soft_streak"])
            print(json.dumps({"row": index, **result}, ensure_ascii=False))


if __name__ == "__main__":
    main()

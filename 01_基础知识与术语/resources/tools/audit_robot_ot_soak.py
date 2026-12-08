#!/usr/bin/env python3
"""Audit synthetic robot OT benchmark soak evidence and its CSV register."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

COLUMNS = [
    "soak_id", "run_timestamp_utc", "started_at_utc", "ended_at_utc",
    "duration_target_seconds", "duration_actual_seconds", "profile", "scenario",
    "seed", "cycles", "minimum_cycles", "code_revision", "workload_fingerprint",
    "environment_fingerprint", "report_path", "report_sha256", "analysis_path",
    "analysis_sha256", "analysis_status", "data_origin", "evidence_class",
    "measurement_scope", "decision", "reviewer", "status",
]


def _read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def audit_template(path):
    headers, rows = _read_csv(path)
    errors = ["MISSING_COLUMN:" + name for name in COLUMNS if name not in headers]
    for index, row in enumerate(rows, 2):
        status = (row.get("status") or "").strip().lower()
        if status not in {"active", "approved", "executed", "passed", "accepted"}:
            continue
        origin = (row.get("data_origin") or "").strip().lower()
        evidence = (row.get("evidence_class") or "").strip().lower()
        if origin != "synthetic" or evidence != "synthetic":
            errors.append("ROW_%d_SYNTHETIC_PROVENANCE_REQUIRED" % index)
        if (row.get("measurement_scope") or "").strip() != "local_process_microbenchmark_soak":
            errors.append("ROW_%d_SCOPE_INVALID" % index)
        for field in ("duration_target_seconds", "duration_actual_seconds", "cycles", "minimum_cycles"):
            try:
                value = float(row.get(field) or "")
                if value < 0:
                    raise ValueError
            except ValueError:
                errors.append("ROW_%d_INVALID_%s" % (index, field.upper()))
        for field in ("report_sha256", "analysis_sha256"):
            if not re.fullmatch(r"[0-9a-fA-F]{64}", (row.get(field) or "").strip()):
                errors.append("ROW_%d_%s_INVALID" % (index, field.upper()))
        if (row.get("decision") or "").strip().upper() in {"PASS", "STABLE", "ACCEPTED"}:
            if not (row.get("reviewer") or "").strip():
                errors.append("ROW_%d_REVIEWER_REQUIRED_FOR_ACCEPTANCE" % index)
            if (row.get("analysis_status") or "").strip() != "REVIEW_REQUIRED":
                errors.append("ROW_%d_ACCEPTANCE_REQUIRES_REVIEW_REQUIRED_ANALYSIS" % index)
    return {"kind": "template", "file": str(path), "rows": len(rows), "ok": not errors, "errors": errors}


def audit_report(path):
    errors = []
    try:
        report = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"kind": "report", "file": str(path), "rows": 0, "ok": False,
                "errors": ["REPORT_READ_ERROR:" + str(exc)]}
    if report.get("classification") != "SYNTHETIC" or report.get("evidence_class") != "synthetic":
        errors.append("REPORT_SYNTHETIC_PROVENANCE_REQUIRED")
    if report.get("data_origin") != "synthetic":
        errors.append("REPORT_DATA_ORIGIN_INVALID")
    if report.get("measurement_scope") != "local_process_microbenchmark_soak":
        errors.append("REPORT_SCOPE_INVALID")
    if report.get("production_performance_claim") is not False:
        errors.append("REPORT_MUST_NOT_CLAIM_PRODUCTION_PERFORMANCE")
    if report.get("network_calls") != 0 or report.get("control_write_count") != 0:
        errors.append("REPORT_MUST_PROVE_ZERO_NETWORK_AND_CONTROL_WRITES")
    for field in ("workload_fingerprint", "environment_fingerprint"):
        if not re.fullmatch(r"[0-9a-f]{64}", str(report.get(field) or "")):
            errors.append("REPORT_" + field.upper() + "_INVALID")
    cycles = report.get("cycles")
    if not isinstance(cycles, list) or not cycles:
        errors.append("REPORT_CYCLES_MISSING")
    else:
        for index, cycle in enumerate(cycles, 1):
            if not isinstance(cycle, dict) or not isinstance(cycle.get("resource_observations"), dict):
                errors.append("REPORT_CYCLE_%d_RESOURCE_OBSERVATIONS_MISSING" % index)
            elif not {"before", "after"}.issubset(cycle["resource_observations"]):
                errors.append("REPORT_CYCLE_%d_RESOURCE_SNAPSHOT_INCOMPLETE" % index)
    if not isinstance(report.get("limitations"), list) or not report["limitations"]:
        errors.append("REPORT_LIMITATIONS_MISSING")
    return {"kind": "report", "file": str(path), "rows": len(cycles) if isinstance(cycles, list) else 0,
            "sha256": _sha256(path), "ok": not errors, "errors": errors}


def audit_analysis(path):
    errors = []
    try:
        analysis = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"kind": "analysis", "file": str(path), "rows": 0, "ok": False,
                "errors": ["ANALYSIS_READ_ERROR:" + str(exc)]}
    if analysis.get("analysis_status") not in {"INSUFFICIENT_SAMPLE", "REVIEW_REQUIRED"}:
        errors.append("ANALYSIS_STATUS_INVALID")
    if analysis.get("decision") != "REVIEW_REQUIRED":
        errors.append("ANALYSIS_MUST_NOT_AUTO_ACCEPT")
    if analysis.get("scope") != "synthetic local-process benchmark soak only":
        errors.append("ANALYSIS_SCOPE_INVALID")
    if not isinstance(analysis.get("review_flags"), list):
        errors.append("ANALYSIS_REVIEW_FLAGS_MISSING")
    return {"kind": "analysis", "file": str(path), "rows": 1, "sha256": _sha256(path),
            "ok": not errors, "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    audits = [audit_template(args.template), audit_report(args.report), audit_analysis(args.analysis)]
    result = {"ok": all(item["ok"] for item in audits), "audits": audits,
              "scope": "synthetic local-process benchmark soak only",
              "production_performance_claim": False}
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

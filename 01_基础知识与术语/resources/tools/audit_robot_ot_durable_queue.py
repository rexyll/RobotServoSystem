#!/usr/bin/env python3
"""Audit synthetic SQLite/WAL durable queue recovery and failure-injection evidence."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path


REQUIRED_SCENARIOS = {
    "uncommitted_enqueue",
    "committed_enqueue_and_crash_after_claim",
    "crash_after_sink_effect_before_ack",
    "crash_after_ack_commit",
}
TEMPLATE_COLUMNS = [
    "run_id", "run_timestamp_utc", "database_path", "journal_mode", "synchronous",
    "fault_id", "injection_point", "process_exit_code", "recovery_action",
    "expected_delivery_semantics", "observed_queue_state", "delivery_attempts",
    "sink_receipt_count", "report_path", "report_sha256", "data_origin",
    "evidence_class", "measurement_scope", "reviewer", "decision", "status",
]


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def audit_template(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        rows = list(reader)
    errors = ["MISSING_COLUMN:" + column for column in TEMPLATE_COLUMNS if column not in headers]
    for line, row in enumerate(rows, 2):
        status = (row.get("status") or "").strip().lower()
        if status not in {"active", "approved", "executed", "accepted"}:
            continue
        if (row.get("data_origin") or "").strip().lower() != "synthetic":
            errors.append("ROW_%d_SYNTHETIC_DATA_REQUIRED" % line)
        if (row.get("evidence_class") or "").strip().lower() != "synthetic":
            errors.append("ROW_%d_SYNTHETIC_EVIDENCE_REQUIRED" % line)
        if (row.get("measurement_scope") or "").strip() != "local_sqlite_durable_queue_failure_injection":
            errors.append("ROW_%d_SCOPE_INVALID" % line)
        if not re.fullmatch(r"[0-9a-fA-F]{64}", (row.get("report_sha256") or "").strip()):
            errors.append("ROW_%d_REPORT_SHA256_INVALID" % line)
        if (row.get("decision") or "").strip().upper() in {"PASS", "ACCEPTED"} and not (row.get("reviewer") or "").strip():
            errors.append("ROW_%d_REVIEWER_REQUIRED" % line)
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
    if report.get("measurement_scope") != "local_sqlite_durable_queue_failure_injection":
        errors.append("REPORT_SCOPE_INVALID")
    if report.get("production_performance_claim") is not False:
        errors.append("REPORT_MUST_NOT_CLAIM_PRODUCTION_PERFORMANCE")
    if report.get("network_calls") != 0 or report.get("control_write_count") != 0:
        errors.append("REPORT_ZERO_NETWORK_AND_CONTROL_WRITES_REQUIRED")

    storage = report.get("storage", {})
    if storage.get("journal_mode") != "wal":
        errors.append("REPORT_WAL_MODE_REQUIRED")
    if storage.get("synchronous") != 2:
        errors.append("REPORT_SYNCHRONOUS_FULL_REQUIRED")

    scenarios = report.get("scenarios", {})
    missing = sorted(REQUIRED_SCENARIOS - set(scenarios))
    if missing:
        errors.append("REPORT_SCENARIOS_MISSING:" + ",".join(missing))
    for name in REQUIRED_SCENARIOS.intersection(scenarios):
        scenario = scenarios[name]
        integrity = scenario.get("integrity_check")
        if not isinstance(integrity, dict) or integrity.get("ok") is not True:
            errors.append("SCENARIO_INTEGRITY_CHECK_FAILED:" + name)

    assertions = report.get("assertions")
    if not isinstance(assertions, dict) or not assertions:
        errors.append("REPORT_ASSERTIONS_MISSING")
    elif not all(value is True for value in assertions.values()):
        errors.append("REPORT_EXPECTED_BEHAVIORS_NOT_ALL_OBSERVED")
    if report.get("all_expected_behaviors_observed") is not True:
        errors.append("REPORT_OVERALL_RESULT_NOT_OK")
    limitations = report.get("limitations")
    if not isinstance(limitations, list) or not any("not" in str(item).lower() for item in limitations):
        errors.append("REPORT_LIMITATIONS_MISSING")
    return {
        "kind": "report", "file": str(path), "rows": len(scenarios),
        "sha256": sha256_file(path), "ok": not errors, "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    audits = [audit_template(args.template), audit_report(args.report)]
    result = {
        "ok": all(item["ok"] for item in audits),
        "audits": audits,
        "scope": "synthetic local SQLite/WAL queue process-crash test only",
        "production_performance_claim": False,
        "power_loss_test": False,
        "end_to_end_exactly_once_claim": False,
    }
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

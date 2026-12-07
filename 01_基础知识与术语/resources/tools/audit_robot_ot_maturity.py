#!/usr/bin/env python3
"""Offline structural and governance audit for robot OT maturity templates."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

EXPECTED = {
    "dimensions": ["dimension_id", "dimension_name", "level_0_criteria", "level_1_criteria", "level_2_criteria", "level_3_criteria", "level_4_criteria", "criticality", "owner_role", "applicability", "approval_status"],
    "assessments": ["assessment_id", "dimension_id", "current_level", "target_level", "evidence_ids", "confidence", "unknown_reason", "critical_gap", "assessor", "independent_reviewer", "status"],
    "roadmap": ["roadmap_id", "risk_scenario", "known_exploited_status", "evidence_confidence", "safety_realtime_impact_review", "owner", "success_criteria", "verification_evidence", "rollback_plan", "status"],
    "milestones": ["milestone_id", "phase", "objective", "owner", "dependencies", "approval_authority", "exit_criteria", "evidence_ids", "status"],
    "competency": ["role_id", "role_name", "required_competencies", "practical_assessment", "assessment_method", "pass_criteria", "assessor", "evidence_id", "coverage_status"],
}
LEVELS = {"L0", "L1", "L2", "L3", "L4"}
PLACEHOLDERS = {"", "TBD", "unknown", "not_assessed", "not_run", "planned", "N/A", "not_approved"}

def read_csv(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"{path}: missing header")
        return reader.fieldnames, list(reader)

def audit(path: Path, kind: str):
    headers, rows = read_csv(path)
    missing = [h for h in EXPECTED[kind] if h not in headers]
    errors, warnings = [], []
    if missing:
        errors.append("MISSING_REQUIRED_COLUMNS:" + ",".join(missing))
    for index, row in enumerate(rows, start=2):
        values = {k: (v or "").strip() for k, v in row.items() if k}
        if kind == "assessments":
            current = values.get("current_level", "")
            target = values.get("target_level", "")
            if current not in LEVELS | PLACEHOLDERS:
                errors.append(f"ROW_{index}_INVALID_CURRENT_LEVEL")
            if target not in LEVELS | PLACEHOLDERS:
                errors.append(f"ROW_{index}_INVALID_TARGET_LEVEL")
            if current in LEVELS and values.get("confidence") in PLACEHOLDERS:
                errors.append(f"ROW_{index}_SCORED_WITHOUT_CONFIDENCE")
            if current in LEVELS and values.get("evidence_ids") in PLACEHOLDERS:
                errors.append(f"ROW_{index}_SCORED_WITHOUT_EVIDENCE")
            if current == "L0" and values.get("unknown_reason") not in PLACEHOLDERS:
                warnings.append(f"ROW_{index}_CHECK_L0_VS_UNKNOWN_DISTINCTION")
            if values.get("critical_gap") == "yes" and values.get("status") == "complete":
                errors.append(f"ROW_{index}_CRITICAL_GAP_CANNOT_BE_COMPLETE_WITHOUT_REVIEW")
        elif kind == "roadmap":
            if values.get("status") in {"approved", "in_progress", "complete"}:
                for field in ("owner", "success_criteria", "verification_evidence", "rollback_plan"):
                    if values.get(field) in PLACEHOLDERS:
                        errors.append(f"ROW_{index}_ACTIVE_ROADMAP_MISSING_{field.upper()}")
                if values.get("safety_realtime_impact_review") in PLACEHOLDERS:
                    errors.append(f"ROW_{index}_ACTIVE_ROADMAP_MISSING_SAFETY_REALTIME_REVIEW")
        elif kind == "milestones":
            if values.get("status") in {"approved", "in_progress", "complete"}:
                for field in ("owner", "approval_authority", "exit_criteria"):
                    if values.get(field) in PLACEHOLDERS:
                        errors.append(f"ROW_{index}_ACTIVE_MILESTONE_MISSING_{field.upper()}")
        elif kind == "competency":
            if values.get("coverage_status") == "competent" and values.get("practical_assessment") in PLACEHOLDERS:
                errors.append(f"ROW_{index}_COMPETENT_WITHOUT_PRACTICAL_ASSESSMENT")
            if values.get("coverage_status") == "competent" and values.get("evidence_id") in PLACEHOLDERS:
                errors.append(f"ROW_{index}_COMPETENT_WITHOUT_EVIDENCE")
        elif kind == "dimensions":
            for field in ("level_0_criteria", "level_1_criteria", "level_2_criteria", "level_3_criteria", "level_4_criteria"):
                if values.get(field) in PLACEHOLDERS:
                    warnings.append(f"ROW_{index}_INCOMPLETE_{field.upper()}")
    if not rows:
        warnings.append("EMPTY_TEMPLATE")
    return {"file": str(path), "kind": kind, "rows": len(rows), "columns": len(headers), "ok": not errors, "errors": errors, "warnings": warnings}

def main():
    parser = argparse.ArgumentParser()
    for name in EXPECTED:
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    results = [audit(getattr(args, name), name) for name in EXPECTED]
    print(json.dumps({"ok": all(r["ok"] for r in results), "results": results}, ensure_ascii=False, indent=2))
    raise SystemExit(0 if all(r["ok"] for r in results) else 1)

if __name__ == "__main__":
    main()

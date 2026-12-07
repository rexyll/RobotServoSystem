#!/usr/bin/env python3
"""Offline governance checks for robot OT security measurement records."""
import argparse, csv, json
from pathlib import Path

def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def audit_rows(rows, required, label):
    errors, warnings = [], []
    for n, row in enumerate(rows, 2):
        missing = [k for k in required if not (row.get(k) or "").strip()]
        if missing:
            errors.append(f"{label} row {n}: missing required fields: {', '.join(missing)}")
        values = [str(v).strip().lower() for v in row.values()]
        if any(v in {"tbd", "planned", "unknown", "not_assessed", "not_run"} for v in values):
            warnings.append(f"{label} row {n}: incomplete/planned record")
    return errors, warnings

def audit(args):
    specs = [
      ("measures", args.measures, ["metric_id","metric_name","decision_question","formula","unit","scope","owner","source_system","frequency","data_quality_rule","threshold_basis","action_trigger","definition_version","status"]),
      ("coverage", args.coverage, ["metric_id","period_start","period_end","scope_id","population_count","covered_count","coverage_percent","data_quality_status","evidence_ref","owner","status"]),
      ("controls", args.controls, ["control_id","implementation_status","test_status","test_scope","expected_result","observed_result","evidence_ref","owner","status"]),
      ("findings", args.findings, ["finding_id","severity","risk_basis","detected_at","remediation_owner","due_date","overdue_status","retest_result","status"]),
      ("servo", args.servo, ["record_id","asset_or_axis","configuration_id","measurement_window","baseline_ref","security_change_ref","servo_cycle_requirement","servo_cycle_observed","safety_impact_assessment","threshold_source","measurement_tool","evidence_ref","status"]),
    ]
    report={"ok":True,"errors":[],"warnings":[],"counts":{}}
    for label,path,required in specs:
        rows=read_csv(path)
        report["counts"][label]=len(rows)
        e,w=audit_rows(rows,required,label); report["errors"]+=e; report["warnings"]+=w
        for n,row in enumerate(rows,2):
            status=(row.get("status") or "").strip().lower()
            if label=="coverage":
                try:
                    pop=float(row["population_count"]); cov=float(row["covered_count"]); pct=float(row["coverage_percent"])
                    if pop < 0 or cov < 0 or cov > pop: report["errors"].append(f"coverage row {n}: invalid population/covered counts")
                    elif pop == 0 and pct not in (-1,): report["errors"].append(f"coverage row {n}: zero denominator must be N/A (use -1 sentinel)")
                    elif pop > 0 and abs(pct - 100*cov/pop) > 0.05: report["errors"].append(f"coverage row {n}: percentage inconsistent with counts")
                except (ValueError,KeyError): 
                    if status not in {"planned","draft"}: report["errors"].append(f"coverage row {n}: counts and percentage must be numeric")
            if label=="controls" and (row.get("test_status") or "").lower()=="passed" and not (row.get("evidence_ref") or "").strip():
                report["errors"].append(f"controls row {n}: passed control requires evidence")
            if label=="findings" and (row.get("retest_result") or "").lower()=="passed" and not (row.get("retest_evidence") or "").strip():
                report["errors"].append(f"findings row {n}: passed retest requires evidence")
            if label=="servo" and (row.get("status") or "").lower() in {"measured","accepted"}:
                if not (row.get("threshold_source") or "").strip() or not (row.get("independent_reviewer") or "").strip():
                    report["errors"].append(f"servo row {n}: measured/accepted record requires threshold source and independent reviewer")
    report["ok"]=not report["errors"]
    return report

def main():
    ap=argparse.ArgumentParser()
    for name in ("measures","coverage","controls","findings","servo"):
        ap.add_argument("--"+name,required=True)
    args=ap.parse_args(); result=audit(args); print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result["ok"] else 1)
if __name__=="__main__": main()

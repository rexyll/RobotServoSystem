#!/usr/bin/env python3
"""Offline governance audit for robot OT maturity metrics and reporting."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

REQUIRED = {
    "definitions": ["metric_id", "decision_question", "numerator_definition", "denominator_definition",
                    "calculation_rule", "unit", "scope_definition", "data_source", "owner",
                    "frequency", "target_value", "criticality", "hard_stop", "exclusion_rule", "status"],
    "observations": ["observation_id", "metric_id", "period_start", "period_end", "scope_id",
                     "numerator", "denominator", "observed_value", "unit", "status",
                     "unknown_reason", "data_source", "coverage_scope", "confidence", "reviewer"],
    "calibration": ["sample_id", "assessment_id", "dimension_id", "assessor_a_level",
                    "assessor_b_level", "evidence_ids", "independent_sample", "status"],
    "benchmark": ["benchmark_id", "model_version", "scope_type", "asset_class", "period_start",
                  "period_end", "assessment_method", "evidence_threshold", "exposure_band",
                  "production_criticality", "metric_id", "sample_size", "anonymization_status",
                  "consent", "status"],
    "dashboard": ["snapshot_id", "report_period", "scope_id", "dimension_id", "maturity_level",
                  "confidence", "evidence_coverage_numerator", "evidence_coverage_denominator",
                  "evidence_coverage_percent", "unknown_items", "critical_gap", "hard_stop",
                  "evidence_ids", "decision_required", "owner", "status"]
}
LEVELS = {"L0", "L1", "L2", "L3", "L4"}
UNKNOWN = {"unknown", "TBD", "not_assessed", "not_run", "planned", ""}
NA = {"N/A", "n/a", "not_applicable"}
RULES = {"ratio_percent", "count", "duration", "manual"}
def rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)
def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
def audit_definitions(path):
    headers, data = rows(path); errors=[]; warnings=[]; ids={}
    for col in REQUIRED["definitions"]:
        if col not in headers: errors.append("MISSING_COLUMN:"+col)
    for i, row in enumerate(data, 2):
        mid=(row.get("metric_id") or "").strip()
        if mid not in UNKNOWN and mid in ids: errors.append(f"ROW_{i}_DUPLICATE_METRIC_ID")
        elif mid not in UNKNOWN: ids[mid]=row
        rule=(row.get("calculation_rule") or "").strip()
        if rule not in RULES and rule not in UNKNOWN: errors.append(f"ROW_{i}_INVALID_CALCULATION_RULE")
        if row.get("hard_stop")=="yes" and any((row.get(k) or "").strip() in UNKNOWN for k in ("owner","criticality")):
            errors.append(f"ROW_{i}_HARD_STOP_MISSING_OWNER_OR_CRITICALITY")
        if row.get("status") in {"approved","active"} and any((row.get(k) or "").strip() in UNKNOWN for k in ("decision_question","numerator_definition","denominator_definition","scope_definition","data_source","owner","frequency","exclusion_rule")):
            errors.append(f"ROW_{i}_ACTIVE_METRIC_DEFINITION_INCOMPLETE")
    if not data: warnings.append("EMPTY_TEMPLATE")
    return {"ids":ids,"result":{"file":str(path),"kind":"definitions","rows":len(data),"ok":not errors,"errors":errors,"warnings":warnings}}
def audit_observations(path, defs):
    headers, data=rows(path); errors=[]; warnings=[]
    for col in REQUIRED["observations"]:
        if col not in headers: errors.append("MISSING_COLUMN:"+col)
    for i,row in enumerate(data,2):
        mid=(row.get("metric_id") or "").strip()
        d=defs.get(mid)
        if not d:
            if mid not in UNKNOWN: errors.append(f"ROW_{i}_UNKNOWN_METRIC_ID")
            continue
        status=(row.get("status") or "").strip()
        n=num(row.get("numerator")); den=num(row.get("denominator")); val=(row.get("observed_value") or "").strip()
        rule=(d.get("calculation_rule") or "").strip()
        if status=="unknown":
            if not (val.lower()=="unknown" or val in UNKNOWN) or (n==0 or den==0):
                errors.append(f"ROW_{i}_UNKNOWN_MUST_NOT_BE_ZERO")
            if (row.get("unknown_reason") or "").strip() in UNKNOWN: errors.append(f"ROW_{i}_UNKNOWN_REASON_REQUIRED")
        if status in {"verified","reported"} and den==0:
            errors.append(f"ROW_{i}_ZERO_DENOMINATOR_CANNOT_BE_ZERO_PERCENT")
        if status in {"verified","reported"} and den is not None and den>0 and (n is None or val in UNKNOWN|NA):
            errors.append(f"ROW_{i}_VERIFIED_OBSERVATION_MISSING_NUMERIC_DATA")
        if status in {"verified","reported"} and rule=="ratio_percent" and n is not None and den is not None and den>0 and num(val) is not None:
            expected=n/den*100
            if abs(num(val)-expected)>0.05: errors.append(f"ROW_{i}_RATIO_VALUE_MISMATCH")
            if n>den: errors.append(f"ROW_{i}_NUMERATOR_EXCEEDS_DENOMINATOR")
        if status in {"verified","reported"} and any((row.get(k) or "").strip() in UNKNOWN for k in ("period_start","period_end","scope_id","data_source","coverage_scope","reviewer")):
            errors.append(f"ROW_{i}_VERIFIED_OBSERVATION_MISSING_PROVENANCE")
    return {"file":str(path),"kind":"observations","rows":len(data),"ok":not errors,"errors":errors,"warnings":warnings}
def audit_calibration(path):
    headers,data=rows(path);errors=[];warnings=[];pairs=defaultdict(list);unknown_pairs=defaultdict(lambda:{"both_unknown_pairs":0,"one_unknown_pairs":0,"both_na_pairs":0,"one_na_pairs":0})
    for col in REQUIRED["calibration"]:
        if col not in headers: errors.append("MISSING_COLUMN:"+col)
    for i,row in enumerate(data,2):
        a=(row.get("assessor_a_level") or "").strip(); b=(row.get("assessor_b_level") or "").strip()
        assessment=row.get("assessment_id","")
        for label,value in (("A",a),("B",b)):
            if value not in LEVELS|UNKNOWN|NA: errors.append(f"ROW_{i}_INVALID_ASSESSOR_{label}_LEVEL")
        if a in LEVELS and b in LEVELS:
            pairs[assessment].append(a==b)
        elif a in UNKNOWN and b in UNKNOWN:
            unknown_pairs[assessment]["both_unknown_pairs"]+=1
        elif (a in UNKNOWN and b in LEVELS) or (b in UNKNOWN and a in LEVELS):
            unknown_pairs[assessment]["one_unknown_pairs"]+=1
        elif a in NA and b in NA:
            unknown_pairs[assessment]["both_na_pairs"]+=1
        elif (a in NA and b in LEVELS) or (b in NA and a in LEVELS):
            unknown_pairs[assessment]["one_na_pairs"]+=1
        if row.get("status")=="resolved" and any((row.get(k) or "").strip() in UNKNOWN for k in ("evidence_ids","resolution","adjudicator")):
            errors.append(f"ROW_{i}_RESOLVED_SAMPLE_MISSING_EVIDENCE_OR_ADJUDICATOR")
        if row.get("independent_sample")=="yes" and row.get("assessor_a")==row.get("assessor_b") and row.get("assessor_a") not in UNKNOWN:
            errors.append(f"ROW_{i}_ASSESSORS_NOT_INDEPENDENT_IDENTITIES")
    stats={}
    for assessment in set(pairs)|set(unknown_pairs):
        results=pairs.get(assessment,[])
        stats[assessment]={"assessable_samples":len(results),
                           "exact_agreement":sum(results),
                           "exact_agreement_percent":round(sum(results)/len(results)*100,2) if results else None,
                           **unknown_pairs.get(assessment,{"both_unknown_pairs":0,"one_unknown_pairs":0,"both_na_pairs":0,"one_na_pairs":0})}
    return {"file":str(path),"kind":"calibration","rows":len(data),"ok":not errors,"errors":errors,"warnings":warnings,"agreement":stats}
def audit_benchmark(path):
    headers,data=rows(path);errors=[];warnings=[]
    for col in REQUIRED["benchmark"]:
        if col not in headers: errors.append("MISSING_COLUMN:"+col)
    for i,row in enumerate(data,2):
        if row.get("status") in {"shared","published"}:
            if any((row.get(k) or "").strip() in UNKNOWN for k in ("model_version","scope_type","asset_class","period_start","period_end","assessment_method","evidence_threshold","exposure_band","production_criticality","metric_id","data_owner")):
                errors.append(f"ROW_{i}_SHARED_BENCHMARK_MISSING_COMPARABILITY_FIELDS")
            size=num(row.get("sample_size"))
            if size is None or size<5: errors.append(f"ROW_{i}_BENCHMARK_SAMPLE_BELOW_INTERNAL_DISCLOSURE_FLOOR")
            if row.get("anonymization_status")!="anonymized" or row.get("consent")!="yes":
                errors.append(f"ROW_{i}_BENCHMARK_REQUIRES_ANONYMIZATION_AND_CONSENT")
    return {"file":str(path),"kind":"benchmark","rows":len(data),"ok":not errors,"errors":errors,"warnings":warnings}
def audit_dashboard(path):
    headers,data=rows(path);errors=[];warnings=[]
    for col in REQUIRED["dashboard"]:
        if col not in headers: errors.append("MISSING_COLUMN:"+col)
    for i,row in enumerate(data,2):
        level=(row.get("maturity_level") or "").strip()
        if level not in LEVELS|UNKNOWN|NA: errors.append(f"ROW_{i}_INVALID_MATURITY_LEVEL")
        if level=="L0" and (row.get("evidence_ids") or "").strip() in UNKNOWN:
            errors.append(f"ROW_{i}_L0_REQUIRES_EVIDENCE_OF_ABSENCE_OR_JUSTIFICATION")
        if row.get("hard_stop")=="yes" and any((row.get(k) or "").strip() in UNKNOWN for k in ("decision_required","owner")):
            errors.append(f"ROW_{i}_HARD_STOP_MISSING_DECISION_OR_OWNER")
        n=num(row.get("evidence_coverage_numerator")); den=num(row.get("evidence_coverage_denominator")); pct=num(row.get("evidence_coverage_percent"))
        if row.get("status") in {"reported","approved"} and den==0 and (row.get("evidence_coverage_percent") or "").strip() not in NA:
            errors.append(f"ROW_{i}_ZERO_COVERAGE_DENOMINATOR_MUST_BE_NA")
        if row.get("status") in {"reported","approved"} and den is not None and den>0 and n is not None and pct is not None:
            if n>den or abs(pct-(n/den*100))>0.05: errors.append(f"ROW_{i}_DASHBOARD_COVERAGE_MISMATCH")
        if row.get("status") in {"reported","approved"} and any((row.get(k) or "").strip() in UNKNOWN for k in ("report_period","scope_id","dimension_id","confidence","decision_required","owner")):
            errors.append(f"ROW_{i}_REPORTED_DASHBOARD_MISSING_CONTEXT")
    return {"file":str(path),"kind":"dashboard","rows":len(data),"ok":not errors,"errors":errors,"warnings":warnings}
def main():
    p=argparse.ArgumentParser()
    for key in REQUIRED: p.add_argument("--"+key,required=True,type=Path)
    a=p.parse_args()
    d=audit_definitions(a.definitions)
    results=[d["result"],audit_observations(a.observations,d["ids"]),audit_calibration(a.calibration),audit_benchmark(a.benchmark),audit_dashboard(a.dashboard)]
    print(json.dumps({"ok":all(x["ok"] for x in results),"results":results},ensure_ascii=False,indent=2))
    raise SystemExit(0 if all(x["ok"] for x in results) else 1)
if __name__=="__main__": main()

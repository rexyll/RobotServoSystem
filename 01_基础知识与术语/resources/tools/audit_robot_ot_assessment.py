#!/usr/bin/env python3
"""Offline audit of practical robot OT maturity assessment records."""
import argparse,csv,json
from pathlib import Path
REQUIRED={
"evidence":["evidence_id","assessment_id","dimension_id","asset_scope","collector","collection_timestamp_timezone","sample_population","sample_method","coverage_limit","reviewer","status"],
"interviews":["record_id","assessment_id","stakeholder_role","interview_or_observation_date","scope","statement_or_observation","corroborating_evidence_id","unverified_assumption","follow_up_owner","status"],
"cases":["scenario_id","simulation_flag","asset_scope","dimension_id","current_level","target_level","confidence","evidence_ids","key_gap","required_action","acceptance_criteria","verification_evidence","safety_realtime_review","status"],
"findings":["finding_id","assessment_id","risk_statement","affected_assets","critical_gap","confidence","evidence_ids","required_action","owner","acceptance_criteria","verification_method","closure_status","residual_risk_approval"]}
LEVELS={"L0","L1","L2","L3","L4"}
PLACEHOLDERS={"","TBD","unknown","not_assessed","not_run","planned","N/A","illustrative_only"}
def audit(path,kind):
 with Path(path).open(encoding="utf-8-sig",newline="") as f:
  rd=csv.DictReader(f);headers=rd.fieldnames or [];rows=list(rd)
 errors=[];warnings=[]
 for col in REQUIRED[kind]:
  if col not in headers:errors.append("MISSING_COLUMN:"+col)
 if not rows:warnings.append("EMPTY_TEMPLATE")
 for n,row in enumerate(rows,2):
  v={k:(x or "").strip() for k,x in row.items() if k}
  if kind=="evidence" and v.get("status") in {"verified","accepted"}:
   for field in ("collector","collection_timestamp_timezone","sample_population","sample_method","reviewer","coverage_limit"):
    if v.get(field) in PLACEHOLDERS:errors.append(f"ROW_{n}_VERIFIED_EVIDENCE_MISSING_{field.upper()}")
  elif kind=="interviews" and v.get("status")=="verified":
   if v.get("unverified_assumption") not in PLACEHOLDERS:warnings.append(f"ROW_{n}_VERIFY_ASSUMPTION_WITH_INDEPENDENT_EVIDENCE")
   if v.get("corroborating_evidence_id") in PLACEHOLDERS:warnings.append(f"ROW_{n}_INTERVIEW_WITHOUT_CORROBORATING_EVIDENCE")
  elif kind=="cases":
   if v.get("current_level") not in LEVELS|PLACEHOLDERS:errors.append(f"ROW_{n}_INVALID_CURRENT_LEVEL")
   if v.get("target_level") not in LEVELS|PLACEHOLDERS:errors.append(f"ROW_{n}_INVALID_TARGET_LEVEL")
   if v.get("simulation_flag")=="yes" and v.get("status") in {"real_assessment","audited"}:errors.append(f"ROW_{n}_SIMULATION_MISREPRESENTED_AS_REAL")
   if v.get("status")=="approved" and any(v.get(x) in PLACEHOLDERS for x in ("evidence_ids","acceptance_criteria","verification_evidence","safety_realtime_review")):errors.append(f"ROW_{n}_APPROVED_CASE_MISSING_EVIDENCE_OR_ACCEPTANCE")
  elif kind=="findings":
   if v.get("closure_status")=="closed":
    for field in ("evidence_ids","verification_method","residual_risk_approval"):
     if v.get(field) in PLACEHOLDERS:errors.append(f"ROW_{n}_CLOSED_FINDING_MISSING_{field.upper()}")
 return {"file":str(path),"kind":kind,"rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}
def main():
 p=argparse.ArgumentParser()
 for k in REQUIRED:p.add_argument("--"+k,required=True,type=Path)
 a=p.parse_args();out=[audit(getattr(a,k),k) for k in REQUIRED]
 print(json.dumps({"ok":all(x["ok"] for x in out),"results":out},ensure_ascii=False,indent=2))
 raise SystemExit(0 if all(x["ok"] for x in out) else 1)
if __name__=="__main__":main()

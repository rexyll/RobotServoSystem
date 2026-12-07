#!/usr/bin/env python3
"""Offline governance checks for IEC 62443 control mappings and audit evidence."""
import argparse,csv,json
from pathlib import Path

def rows(path):
    with Path(path).open(newline="",encoding="utf-8-sig") as f:return list(csv.DictReader(f))
def check(data,required,label):
    errors=[];warnings=[]
    for n,r in enumerate(data,2):
        missing=[k for k in required if not (r.get(k) or "").strip()]
        if missing: errors.append(f"{label} row {n}: missing {', '.join(missing)}")
        if any((v or "").strip().lower() in {"tbd","planned","not_assessed","pending"} for v in r.values()):
            warnings.append(f"{label} row {n}: incomplete/planned record")
    return errors,warnings
def audit(a):
    specs=[
      ("mapping",a.mapping,["mapping_id","system_scope","risk_scenario","standard_id","edition","control_domain","applicability","implementation_status","effectiveness_status","owner_role","status"]),
      ("raci",a.raci,["activity_id","activity","accountable_role","responsible_role","system_scope","status"]),
      ("evidence",a.evidence,["evidence_id","control_mapping_id","evidence_type","system_scope","source_system","collector","collection_timestamp","timezone","integrity_method","evidence_status"]),
      ("deviations",a.deviations,["deviation_id","mapping_id","applicability_decision","scope_rationale","risk_analysis","status"]),
      ("findings",a.findings,["finding_id","mapping_id","severity","risk_basis","finding_description","remediation_owner","status"]),
    ]
    out={"ok":True,"errors":[],"warnings":[],"counts":{}}
    loaded={}
    for label,path,req in specs:
        data=rows(path);loaded[label]=data;out["counts"][label]=len(data)
        e,w=check(data,req,label);out["errors"]+=e;out["warnings"]+=w
    evidence_ids={r.get("evidence_id","") for r in loaded["evidence"]}
    mapping_ids={r.get("mapping_id","") for r in loaded["mapping"]}
    for n,r in enumerate(loaded["mapping"],2):
        refs=[x.strip() for x in (r.get("evidence_ids") or "").split(";") if x.strip() and x.strip().lower() not in {"tbd","planned"}]
        if r.get("applicability")=="applicable" and r.get("implementation_status")=="implemented" and not refs:
            out["errors"].append(f"mapping row {n}: implemented applicable control requires evidence_ids")
        if any(x not in evidence_ids for x in refs):out["errors"].append(f"mapping row {n}: unknown evidence id")
        if r.get("applicability")=="not_applicable" and not (r.get("gap_id") or "").strip():
            out["errors"].append(f"mapping row {n}: not_applicable requires deviation/gap reference")
    for n,r in enumerate(loaded["evidence"],2):
        if r.get("evidence_status")=="validated":
            needed=["integrity_method","integrity_result","validated_by","validation_date","storage_reference","version_or_configuration"]
            missing=[k for k in needed if not (r.get(k) or "").strip()]
            if missing:out["errors"].append(f"evidence row {n}: validated evidence missing {', '.join(missing)}")
            if (r.get("integrity_result") or "").lower() not in {"pass","verified","not_applicable_with_reason"}:
                out["errors"].append(f"evidence row {n}: validated evidence integrity result is not verified")
    for n,r in enumerate(loaded["deviations"],2):
        if r.get("applicability_decision") in {"not_applicable","partially_applicable"}:
            needed=["approval_role","approver","approval_reference","expiry_date","review_trigger"]
            missing=[k for k in needed if not (r.get(k) or "").strip()]
            if missing:out["errors"].append(f"deviation row {n}: approved deviation missing {', '.join(missing)}")
        if (r.get("mapping_id") or "").strip().lower() not in {"","tbd","planned"} and r.get("mapping_id") not in mapping_ids:out["errors"].append(f"deviation row {n}: unknown mapping_id")
    for n,r in enumerate(loaded["findings"],2):
        if r.get("status")=="closed":
            needed=["retest_evidence","independent_reviewer","closure_approval","closure_date"]
            missing=[k for k in needed if not (r.get(k) or "").strip()]
            if missing:out["errors"].append(f"finding row {n}: closed finding missing {', '.join(missing)}")
        if (r.get("mapping_id") or "").strip().lower() not in {"","tbd","planned"} and r.get("mapping_id") not in mapping_ids:out["errors"].append(f"finding row {n}: unknown mapping_id")
    out["ok"]=not out["errors"]
    return out
def main():
    p=argparse.ArgumentParser()
    for x in ("mapping","raci","evidence","deviations","findings"):p.add_argument("--"+x,required=True)
    a=p.parse_args();o=audit(a);print(json.dumps(o,ensure_ascii=False,indent=2));raise SystemExit(0 if o["ok"] else 1)
if __name__=="__main__":main()

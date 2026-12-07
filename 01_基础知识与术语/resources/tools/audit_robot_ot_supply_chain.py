#!/usr/bin/env python3
"""Offline governance audit for robot OT SBOM, firmware provenance and suppliers."""
import argparse,csv,json
from pathlib import Path
SCHEMAS={
 "sbom":("robot-ot-sbom-component-inventory-template.csv",["sbom_record_id","asset_id","software_version","sbom_file_reference","sbom_tool_name","sbom_generation_context","component_name","component_version","component_hash","license_expression","dependency_relationship"]),
 "provenance":("robot-ot-firmware-provenance-verification-template.csv",["provenance_id","asset_id","firmware_version","authorized_channel","package_sha256","expected_hash_source","signature_verification_result","certificate_chain_reference","verification_status"]),
 "suppliers":("robot-ot-supplier-cybersecurity-due-diligence-template.csv",["supplier_assessment_id","supplier_legal_name","secure_development_lifecycle_evidence","psirt_contact_reference","vulnerability_disclosure_policy_reference","sbom_provision_capability","eol_eos_policy","risk_owner","approval_status"]),
 "vulnerabilities":("robot-ot-supply-chain-vulnerability-impact-template.csv",["finding_id","asset_id","software_or_firmware_version","cve_id","affected_version_match","sbom_record_id","safety_related","risk_rating","finding_status"])
}
def read(path):
 with path.open(encoding="utf-8-sig",newline="") as f:
  r=csv.DictReader(f); return r.fieldnames or [],list(r)
def audit(paths):
 errors=[]; warnings=[]; summary={}
 for key,(name,required) in SCHEMAS.items():
  headers,rows=read(paths[key])
  missing=[x for x in required if x not in headers]
  if missing: errors.append({"area":key,"code":"MISSING_REQUIRED_HEADERS","fields":missing})
  if len(headers)!=len(set(headers)): errors.append({"area":key,"code":"DUPLICATE_HEADERS"})
  ids=[(r.get(required[0]) or "").strip() for r in rows]
  if len(ids)!=len(set(ids)): errors.append({"area":key,"code":"DUPLICATE_IDS"})
  if not rows: warnings.append({"area":key,"code":"NO_RECORDS"})
  for n,row in enumerate(rows,2):
   if any((v or "").strip().lower() in {"tbd","planned","not_run","not_assessed",""} for v in row.values()):
    warnings.append({"area":key,"row":n,"code":"INCOMPLETE_OR_PLANNED_RECORD"})
   if key=="sbom" and row.get("sbom_quality_status")=="complete":
    must=["sbom_file_reference","sbom_tool_name","sbom_generation_context","component_name","component_version","component_hash","license_expression","dependency_relationship"]
    if any(not row.get(x) for x in must): errors.append({"area":key,"row":n,"code":"COMPLETE_SBOM_MISSING_MINIMUM_EVIDENCE"})
   if key=="provenance" and row.get("verification_status")=="verified":
    if row.get("signature_present")=="yes" and (row.get("signature_verification_result")!="pass" or row.get("certificate_validity_result")!="pass" or row.get("revocation_check_result")!="pass"):
     errors.append({"area":key,"row":n,"code":"SIGNATURE_VERIFICATION_INCOMPLETE"})
    if not row.get("package_sha256") or not row.get("expected_hash_source") or not row.get("authorized_channel"):
     errors.append({"area":key,"row":n,"code":"PROVENANCE_CHAIN_INCOMPLETE"})
   if key=="suppliers" and row.get("approval_status")=="approved":
    gates=["secure_development_lifecycle_evidence","psirt_contact_reference","vulnerability_disclosure_policy_reference","sbom_provision_capability","eol_eos_policy","risk_owner"]
    if any(not row.get(x) for x in gates): errors.append({"area":key,"row":n,"code":"SUPPLIER_APPROVAL_MISSING_DUE_DILIGENCE"})
   if key=="vulnerabilities" and row.get("finding_status")=="closed":
    if row.get("affected_version_match") not in {"yes","no","not_affected_with_evidence"} or not row.get("validation_plan_id") or not row.get("reviewed_at_utc"):
     errors.append({"area":key,"row":n,"code":"CLOSED_FINDING_MISSING_APPLICABILITY_OR_VALIDATION"})
  summary[key]={"rows":len(rows),"columns":len(headers)}
 return {"ok":not errors,"summary":summary,"errors":errors,"warnings":warnings}
def main():
 p=argparse.ArgumentParser()
 for k in SCHEMAS: p.add_argument("--"+k,required=True,type=Path)
 a=p.parse_args()
 try:r=audit({k:getattr(a,k) for k in SCHEMAS})
 except (OSError,csv.Error) as e: print(json.dumps({"ok":False,"error":str(e)})); return 2
 print(json.dumps(r,ensure_ascii=False,indent=2)); return 0 if r["ok"] else 1
if __name__=="__main__": raise SystemExit(main())

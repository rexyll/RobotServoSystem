#!/usr/bin/env python3
"""Offline structural and governance audit for OT incident recovery templates."""
import argparse, csv, json
from pathlib import Path

FILES = {
 "incidents": ("ot-cyber-incident-register-template.csv", ["incident_id","incident_type","severity","safety_related_asset_affected","incident_status"]),
 "evidence": ("ot-incident-evidence-chain-of-custody-template.csv", ["evidence_id","incident_id","collected_by","collection_start_utc","original_sha256","original_storage_reference","evidence_status"]),
 "backups": ("ot-backup-catalog-and-restore-test-template.csv", ["backup_id","asset_id","content_sha256","backup_location_reference","restore_test_id","restore_integrity_result","functional_integrity_test_result","backup_status"]),
 "requalification": ("ot-recovery-safety-requalification-checklist-template.csv", ["recovery_id","incident_id","affected_srs_ids","program_hash_or_signature_verified","parameter_mapping_verified","functional_safety_approved_by","independent_reviewer","release_status","validation_status"]),
}
def load(path):
 with path.open(encoding="utf-8-sig",newline="") as f:
  reader=csv.DictReader(f); rows=list(reader); return reader.fieldnames or [], rows
def audit(paths):
 errors=[]; warnings=[]; summary={}
 for key,(default,required) in FILES.items():
  path=paths[key]; headers,rows=load(path)
  missing=[h for h in required if h not in headers]
  if missing: errors.append({"area":key,"code":"MISSING_REQUIRED_HEADERS","fields":missing})
  if len(headers)!=len(set(headers)): errors.append({"area":key,"code":"DUPLICATE_HEADERS"})
  ids=[r.get(required[0],"").strip() for r in rows]
  if len(ids)!=len(set(ids)): errors.append({"area":key,"code":"DUPLICATE_IDS"})
  if not rows: warnings.append({"area":key,"code":"NO_RECORDS"})
  for n,row in enumerate(rows,2):
   vals=[(v or "").strip() for v in row.values()]
   if any(v.lower() in {"tbd","planned","not_run","not_assessed",""} for v in vals):
    warnings.append({"area":key,"row":n,"code":"INCOMPLETE_OR_PLANNED_RECORD"})
   if key=="evidence" and row.get("evidence_status","")=="collected":
    if not row.get("original_sha256") or not row.get("collected_by") or not row.get("original_storage_reference"):
     errors.append({"area":key,"row":n,"code":"COLLECTED_EVIDENCE_MISSING_CUSTODY_FIELDS"})
   if key=="backups" and row.get("backup_status","")=="restored":
    if row.get("restore_integrity_result")!="pass" or row.get("functional_integrity_test_result")!="pass" or not row.get("restore_test_id"):
     errors.append({"area":key,"row":n,"code":"RESTORED_BACKUP_MISSING_FUNCTIONAL_RESTORE_TEST"})
   if key=="requalification" and row.get("release_status")=="released":
    gates=["hardware_identity_verified","firmware_verified","program_hash_or_signature_verified","parameter_mapping_verified","safety_communication_verified","network_policy_verified","identity_access_verified"]
    if any(row.get(g)!="yes" for g in gates) or not row.get("functional_safety_approved_by") or not row.get("independent_reviewer") or row.get("validation_status")!="pass":
     errors.append({"area":key,"row":n,"code":"RELEASE_GATE_INCOMPLETE"})
  summary[key]={"rows":len(rows),"columns":len(headers)}
 return {"ok":not errors,"summary":summary,"errors":errors,"warnings":warnings}
def main():
 p=argparse.ArgumentParser()
 for key in FILES: p.add_argument("--"+key,required=True,type=Path)
 a=p.parse_args()
 try: report=audit({k:getattr(a,k) for k in FILES})
 except (OSError,csv.Error) as e: print(json.dumps({"ok":False,"error":str(e)})); return 2
 print(json.dumps(report,ensure_ascii=False,indent=2)); return 0 if report["ok"] else 1
if __name__=="__main__": raise SystemExit(main())

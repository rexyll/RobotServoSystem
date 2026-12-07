import csv
import tempfile
import unittest
from pathlib import Path
from audit_robot_ot_architecture import SCHEMAS,audit

def write(path,headers,rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=headers); w.writeheader(); w.writerows(rows)

class ArchitectureAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.paths={k:Path(self.tmp.name)/(k+".csv") for k in SCHEMAS}
        self.headers={k:v for k,v in SCHEMAS.items()}
        self.rows={k:[] for k in SCHEMAS}
        self.rows["zones"]=[{"zone_id":"Z-ENT","status":"approved","default_policy":"deny_by_default","zone_name":"IT","functional_scope":"office","asset_ids":"a","trust_level":"low","criticality":"low","owner":"x","risk_assessment_reference":"ra","review_due_utc":"2030-01-01"},
                           {"zone_id":"Z-CELL","status":"approved","default_policy":"deny_by_default","zone_name":"cell","functional_scope":"control","asset_ids":"b","trust_level":"high","criticality":"critical","owner":"x","risk_assessment_reference":"ra","review_due_utc":"2030-01-01"}]
        for k in SCHEMAS: write(self.paths[k],self.headers[k],self.rows[k])
    def tearDown(self): self.tmp.cleanup()
    def codes(self):
        return {x["code"] for x in audit(self.paths)["errors"]}
    def test_template_schemas_valid(self):
        self.assertTrue(audit(self.paths)["ok"])
    def test_active_zone_requires_default_deny(self):
        r=dict(self.rows["zones"][0]); r["default_policy"]="allow_all"
        write(self.paths["zones"],self.headers["zones"],[r])
        self.assertIn("ACTIVE_ZONE_NOT_DEFAULT_DENY",self.codes())
    def test_safety_zone_requires_boundary_or_exception(self):
        r=dict(self.rows["zones"][1]); r.update(safety_related="yes",physical_boundary_reference="",logical_boundary_reference="")
        write(self.paths["zones"],self.headers["zones"],self.rows["zones"]+[r])
        self.assertIn("SAFETY_ZONE_MISSING_BOUNDARY_OR_EXCEPTION",self.codes())
    def test_conduit_unknown_zone_rejected(self):
        r={k:"ok" for k in self.headers["conduits"]}; r.update(conduit_rule_id="C1",status="approved",source_zone="Z-UNKNOWN",destination_zone="Z-CELL",rule_action="allow")
        write(self.paths["conduits"],self.headers["conduits"],[r])
        self.assertIn("CONDUIT_REFERENCES_UNKNOWN_ZONE",self.codes())
    def test_active_conduit_requires_purpose_and_approval(self):
        r={k:"ok" for k in self.headers["conduits"]}; r.update(conduit_rule_id="C1",status="approved",source_zone="Z-ENT",destination_zone="Z-DMZ",business_purpose="",rule_action="allow")
        write(self.paths["conduits"],self.headers["conduits"],[r])
        self.assertIn("ACTIVE_CONDUIT_MISSING_PURPOSE_OR_APPROVAL",self.codes())
    def test_direct_enterprise_to_control_rejected(self):
        r={k:"ok" for k in self.headers["conduits"]}; r.update(conduit_rule_id="C1",status="approved",source_zone="Z-ENT",destination_zone="Z-CELL",rule_action="allow")
        write(self.paths["conduits"],self.headers["conduits"],[r])
        self.assertIn("DIRECT_ENTERPRISE_TO_CONTROL_CONDUIT",self.codes())
    def test_privileged_conduit_requires_auth_and_safety_review(self):
        r={k:"ok" for k in self.headers["conduits"]}; r.update(conduit_rule_id="C1",status="approved",source_zone="Z-OPS",destination_zone="Z-CELL",access_type="engineering",functional_safety_impact_assessment="",test_evidence_reference="")
        write(self.paths["conduits"],self.headers["conduits"],[r])
        self.assertIn("PRIVILEGED_CONDUIT_MISSING_AUTH_OR_SAFETY_VALIDATION",self.codes())
    def test_uncontrolled_dual_homed_bridge_rejected(self):
        r={k:"ok" for k in self.headers["dmz"]}; r.update(dmz_service_id="D1",status="approved",dual_homed="yes",forwarding_mode="transparent_bridge")
        write(self.paths["dmz"],self.headers["dmz"],[r])
        self.assertIn("UNCONTROLLED_DUAL_HOMED_BRIDGE",self.codes())
    def test_dmz_service_must_live_in_dmz_zone(self):
        r={k:"ok" for k in self.headers["dmz"]}; r.update(dmz_service_id="D1",status="approved",service_zone="Z-CELL")
        write(self.paths["dmz"],self.headers["dmz"],[r])
        self.assertIn("DMZ_SERVICE_OUTSIDE_DMZ_ZONE",self.codes())
    def test_active_dmz_requires_logging(self):
        r={k:"ok" for k in self.headers["dmz"]}; r.update(dmz_service_id="D1",status="approved",logging_enabled="no")
        write(self.paths["dmz"],self.headers["dmz"],[r])
        self.assertIn("ACTIVE_DMZ_SERVICE_WITHOUT_LOGGING",self.codes())
    def test_zt_requires_subject_device_resource_workflow(self):
        r={k:"ok" for k in self.headers["zt"]}; r.update(policy_id="P1",status="approved",subject_identity="",device_identity="",resource_id="",workflow_or_ticket="")
        write(self.paths["zt"],self.headers["zt"],[r])
        self.assertIn("ACTIVE_ZT_POLICY_MISSING_SUBJECT_DEVICE_RESOURCE_WORKFLOW",self.codes())
    def test_legacy_device_requires_compensating_controls(self):
        r={k:"ok" for k in self.headers["zt"]}; r.update(policy_id="P1",status="approved",legacy_device="yes",compensating_gateway="",session_recording="",command_audit="")
        write(self.paths["zt"],self.headers["zt"],[r])
        self.assertIn("LEGACY_DEVICE_WITHOUT_COMPENSATING_CONTROLS",self.codes())
    def test_approved_network_change_requires_pass_and_evidence(self):
        r={k:"ok" for k in self.headers["changes"]}; r.update(change_id="N1",status="approved",functional_safety_impact_assessment="fail",real_time_impact_assessment="pass")
        write(self.paths["changes"],self.headers["changes"],[r])
        self.assertIn("APPROVED_NETWORK_CHANGE_WITHOUT_PASS_IMPACT_ASSESSMENT",self.codes())
    def test_placeholder_templates_are_warnings_not_false_pass_evidence(self):
        for k in SCHEMAS:
            row={x:"TBD" for x in self.headers[k]}; row[self.headers[k][0]]="TBD-001"
            write(self.paths[k],self.headers[k],[row])
        result=audit(self.paths)
        self.assertTrue(result["ok"]); self.assertTrue(result["warnings"])

if __name__=="__main__": unittest.main(verbosity=2)

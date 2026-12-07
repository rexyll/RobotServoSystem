import csv
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_maturity import audit, EXPECTED

class MaturityAuditTests(unittest.TestCase):
    def write(self, kind, row):
        tmp = tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", suffix=".csv", delete=False)
        self.addCleanup(lambda: Path(tmp.name).unlink(missing_ok=True))
        writer = csv.DictWriter(tmp, fieldnames=EXPECTED[kind])
        writer.writeheader()
        writer.writerow(row)
        tmp.close()
        return Path(tmp.name)

    def base(self, kind):
        return {key: "TBD" for key in EXPECTED[kind]}

    def test_assessment_rejects_scored_without_evidence(self):
        row = self.base("assessments")
        row.update(current_level="L2", target_level="L3", confidence="high", evidence_ids="TBD")
        self.assertIn("ROW_2_SCORED_WITHOUT_EVIDENCE", audit(self.write("assessments", row), "assessments")["errors"])

    def test_assessment_rejects_invalid_level(self):
        row = self.base("assessments")
        row.update(current_level="L5", target_level="L3")
        self.assertIn("ROW_2_INVALID_CURRENT_LEVEL", audit(self.write("assessments", row), "assessments")["errors"])

    def test_unknown_is_not_forced_to_zero(self):
        row = self.base("assessments")
        row.update(current_level="unknown", target_level="L2", confidence="unknown", status="not_assessed")
        self.assertTrue(audit(self.write("assessments", row), "assessments")["ok"])

    def test_critical_gap_is_not_closed(self):
        row = self.base("assessments")
        row.update(current_level="L2", target_level="L3", evidence_ids="E-1", confidence="high", critical_gap="yes", status="complete")
        self.assertIn("ROW_2_CRITICAL_GAP_CANNOT_BE_COMPLETE_WITHOUT_REVIEW", audit(self.write("assessments", row), "assessments")["errors"])

    def test_active_roadmap_requires_owner_and_rollback(self):
        row = self.base("roadmap")
        row.update(status="approved", owner="TBD", success_criteria="criterion", verification_evidence="E-1", rollback_plan="TBD", safety_realtime_impact_review="approved")
        result = audit(self.write("roadmap", row), "roadmap")
        self.assertIn("ROW_2_ACTIVE_ROADMAP_MISSING_OWNER", result["errors"])
        self.assertIn("ROW_2_ACTIVE_ROADMAP_MISSING_ROLLBACK_PLAN", result["errors"])

    def test_active_milestone_requires_approval(self):
        row = self.base("milestones")
        row.update(status="approved", owner="owner", approval_authority="TBD", exit_criteria="criteria")
        self.assertIn("ROW_2_ACTIVE_MILESTONE_MISSING_APPROVAL_AUTHORITY", audit(self.write("milestones", row), "milestones")["errors"])

    def test_competency_requires_practical_evidence(self):
        row = self.base("competency")
        row.update(coverage_status="competent", practical_assessment="TBD", evidence_id="E-1")
        self.assertIn("ROW_2_COMPETENT_WITHOUT_PRACTICAL_ASSESSMENT", audit(self.write("competency", row), "competency")["errors"])

    def test_competency_requires_evidence_id(self):
        row = self.base("competency")
        row.update(coverage_status="competent", practical_assessment="exercise passed", evidence_id="TBD")
        self.assertIn("ROW_2_COMPETENT_WITHOUT_EVIDENCE", audit(self.write("competency", row), "competency")["errors"])

    def test_dimension_placeholders_warn_not_fail(self):
        row = self.base("dimensions")
        result = audit(self.write("dimensions", row), "dimensions")
        self.assertTrue(result["ok"])
        self.assertGreater(len(result["warnings"]), 0)

if __name__ == "__main__":
    unittest.main()

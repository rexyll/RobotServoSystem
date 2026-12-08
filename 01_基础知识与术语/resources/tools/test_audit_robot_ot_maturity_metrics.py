import csv
import tempfile
import unittest
from pathlib import Path
from audit_robot_ot_maturity_metrics import (REQUIRED,audit_definitions,audit_observations,
    audit_calibration,audit_benchmark,audit_dashboard)
class MetricsAuditTests(unittest.TestCase):
    def make(self,kind,row):
        f=tempfile.NamedTemporaryFile("w",encoding="utf-8",newline="",suffix=".csv",delete=False)
        self.addCleanup(lambda:Path(f.name).unlink(missing_ok=True))
        w=csv.DictWriter(f,fieldnames=REQUIRED[kind]);w.writeheader();w.writerow(row);f.close()
        return Path(f.name)
    def base(self,kind): return {x:"TBD" for x in REQUIRED[kind]}
    def test_active_metric_requires_decision_context(self):
        r=self.base("definitions");r.update(metric_id="M1",status="active",calculation_rule="ratio_percent",hard_stop="no")
        self.assertIn("ROW_2_ACTIVE_METRIC_DEFINITION_INCOMPLETE",audit_definitions(self.make("definitions",r))["result"]["errors"])
    def test_duplicate_metric_id_rejected(self):
        row=self.base("definitions");row.update(metric_id="M-DUP")
        p=self.make("definitions",row)
        with p.open("a",encoding="utf-8",newline="") as f:
            csv.DictWriter(f,fieldnames=REQUIRED["definitions"]).writerow(row)
        self.assertIn("ROW_3_DUPLICATE_METRIC_ID",audit_definitions(p)["result"]["errors"])
    def test_unknown_cannot_be_zero(self):
        defs=self.base("definitions");defs.update(metric_id="M1",calculation_rule="ratio_percent")
        dr=audit_definitions(self.make("definitions",defs))["ids"]
        obs=self.base("observations");obs.update(metric_id="M1",status="unknown",observed_value="0",numerator="0",denominator="0",unknown_reason="no source")
        self.assertIn("ROW_2_UNKNOWN_MUST_NOT_BE_ZERO",audit_observations(self.make("observations",obs),dr)["errors"])
    def test_zero_denominator_is_not_zero_percent(self):
        defs=self.base("definitions");defs.update(metric_id="M1",calculation_rule="ratio_percent")
        dr=audit_definitions(self.make("definitions",defs))["ids"]
        obs=self.base("observations");obs.update(metric_id="M1",status="reported",numerator="0",denominator="0",observed_value="0")
        self.assertIn("ROW_2_ZERO_DENOMINATOR_CANNOT_BE_ZERO_PERCENT",audit_observations(self.make("observations",obs),dr)["errors"])
    def test_ratio_calculation_checked(self):
        defs=self.base("definitions");defs.update(metric_id="M1",calculation_rule="ratio_percent")
        dr=audit_definitions(self.make("definitions",defs))["ids"]
        obs=self.base("observations");obs.update(metric_id="M1",status="verified",period_start="2026-12-01",period_end="2026-12-07",scope_id="cell-A",numerator="8",denominator="10",observed_value="90",unit="percent",unknown_reason="none",data_source="export",coverage_scope="10 assets",confidence="medium",reviewer="reviewer")
        self.assertIn("ROW_2_RATIO_VALUE_MISMATCH",audit_observations(self.make("observations",obs),dr)["errors"])
    def test_missing_metric_reference_rejected(self):
        row=self.base("observations");row.update(metric_id="UNKNOWN-METRIC")
        self.assertIn("ROW_2_UNKNOWN_METRIC_ID",audit_observations(self.make("observations",row), {})["errors"])
    def test_resolved_rating_needs_independent_adjudication(self):
        r=self.base("calibration");r.update(status="resolved",assessor_a_level="L2",assessor_b_level="L3")
        self.assertIn("ROW_2_RESOLVED_SAMPLE_MISSING_EVIDENCE_OR_ADJUDICATOR",audit_calibration(self.make("calibration",r))["errors"])
    def test_exact_agreement_excludes_unknown(self):
        p=self.make("calibration",dict(self.base("calibration"),assessment_id="A1",assessor_a_level="L2",assessor_b_level="L2"))
        with p.open("a",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=REQUIRED["calibration"])
            w.writerow(dict(self.base("calibration"),assessment_id="A1",assessor_a_level="unknown",assessor_b_level="unknown"))
            w.writerow(dict(self.base("calibration"),assessment_id="A1",assessor_a_level="L1",assessor_b_level="unknown"))
        stat=audit_calibration(p)["agreement"]["A1"]
        self.assertEqual(stat["assessable_samples"],1);self.assertEqual(stat["exact_agreement_percent"],100.0)
        self.assertEqual(stat["both_unknown_pairs"],1);self.assertEqual(stat["one_unknown_pairs"],1)
    def test_shared_benchmark_requires_comparability_and_consent(self):
        r=self.base("benchmark");r.update(status="published",sample_size="4",anonymization_status="no",consent="no")
        errors=audit_benchmark(self.make("benchmark",r))["errors"]
        self.assertIn("ROW_2_BENCHMARK_SAMPLE_BELOW_INTERNAL_DISCLOSURE_FLOOR",errors)
        self.assertIn("ROW_2_BENCHMARK_REQUIRES_ANONYMIZATION_AND_CONSENT",errors)
    def test_dashboard_does_not_hide_hard_stop(self):
        r=self.base("dashboard");r.update(status="reported",hard_stop="yes",decision_required="TBD")
        self.assertIn("ROW_2_HARD_STOP_MISSING_DECISION_OR_OWNER",audit_dashboard(self.make("dashboard",r))["errors"])
    def test_dashboard_coverage_checked(self):
        r=self.base("dashboard");r.update(status="reported",maturity_level="L2",evidence_ids="E-1",report_period="2026-Q4",scope_id="cell-A",dimension_id="remote-access",confidence="medium",decision_required="review",owner="OT lead",evidence_coverage_numerator="8",evidence_coverage_denominator="10",evidence_coverage_percent="95")
        self.assertIn("ROW_2_DASHBOARD_COVERAGE_MISMATCH",audit_dashboard(self.make("dashboard",r))["errors"])
    def test_l0_requires_basis(self):
        r=self.base("dashboard");r.update(maturity_level="L0",evidence_ids="TBD")
        self.assertIn("ROW_2_L0_REQUIRES_EVIDENCE_OF_ABSENCE_OR_JUSTIFICATION",audit_dashboard(self.make("dashboard",r))["errors"])
if __name__=="__main__": unittest.main()

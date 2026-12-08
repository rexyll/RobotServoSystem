import csv
import json
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_benchmark import SCHEMAS, audit_report, audit_table


class BenchmarkAuditTests(unittest.TestCase):
    def make_csv(self, kind, rows):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", suffix=".csv", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        writer = csv.DictWriter(handle, fieldnames=SCHEMAS[kind])
        writer.writeheader()
        writer.writerows(rows)
        handle.close()
        return Path(handle.name)

    def base(self, kind):
        return {key: "TBD" for key in SCHEMAS[kind]}

    def test_header_only_templates_are_valid(self):
        for kind in SCHEMAS:
            with self.subTest(kind=kind):
                self.assertTrue(audit_table(self.make_csv(kind, []), kind)["ok"])

    def test_active_workload_requires_synthetic_provenance_and_valid_rate(self):
        row = self.base("workloads")
        row.update(status="active", scenario="normal", data_origin="production", evidence_class="field",
                   asset_count="2", target_average_eps="-1", target_peak_eps="10", payload_bytes="100",
                   duration_seconds="60", repetitions="3")
        errors = audit_table(self.make_csv("workloads", [row]), "workloads")["errors"]
        self.assertIn("ROW_2_WORKLOAD_MISSING_SYNTHETIC_PROVENANCE", errors)
        self.assertIn("ROW_2_INVALID_TARGET_AVERAGE_EPS", errors)

    def test_run_scope_must_not_masquerade_as_production(self):
        row = self.base("runs")
        row.update(status="executed", data_origin="SYNTHETIC", evidence_class="synthetic",
                   run_scope="production", generated_events="1", received_eps="1", accepted_eps="1", cpu_count="1")
        self.assertIn("ROW_2_RUN_SCOPE_NOT_DECLARED_AS_LOCAL_MICROBENCHMARK",
                      audit_table(self.make_csv("runs", [row]), "runs")["errors"])

    def test_active_performance_gate_needs_threshold_authority(self):
        row = self.base("gates")
        row.update(status="active", threshold_authority="TBD", failure_action="stop", owner="ops")
        self.assertIn("ROW_2_PERFORMANCE_GATE_WITHOUT_AUTHORITY_OR_ACTION",
                      audit_table(self.make_csv("gates", [row]), "gates")["errors"])

    def test_safety_scope_gate_requires_safety_review(self):
        row = self.base("gates")
        row.update(status="active", scope="robot-control-loop", threshold_authority="approved SRS",
                   failure_action="stop pilot", owner="safety", safety_review_reference="TBD")
        self.assertIn("ROW_2_OT_OR_SAFETY_GATE_WITHOUT_REVIEW",
                      audit_table(self.make_csv("gates", [row]), "gates")["errors"])

    def test_accepted_benchmark_evidence_requires_hash_and_limits(self):
        row = self.base("evidence")
        row.update(decision="accepted", integrity_sha256="bad", data_origin="SYNTHETIC", evidence_class="synthetic",
                   artifact_path="out.json", environment_reference="ENV-1", configuration_reference="CFG-1",
                   measurement_method="perf_counter", limitations="none", reviewer="reviewer")
        self.assertIn("ROW_2_ACCEPTED_BENCHMARK_EVIDENCE_MISSING_SHA256",
                      audit_table(self.make_csv("evidence", [row]), "evidence")["errors"])

    def test_noncomparable_runs_cannot_pass_regression_gate(self):
        row = self.base("regressions")
        row.update(status="active", decision="pass", same_workload="no", same_environment="yes",
                   baseline_run_id="RUN-1", candidate_run_id="RUN-2", metric_id="latency",
                   changed_variables="unknown", reviewer="reviewer")
        self.assertIn("ROW_2_NONCOMPARABLE_RUNS_CANNOT_PASS_REGRESSION_GATE",
                      audit_table(self.make_csv("regressions", [row]), "regressions")["errors"])

    def test_review_required_regression_requires_fingerprint_context(self):
        row = self.base("regressions")
        digest = "a" * 64
        row.update(status="active", decision="review_required", same_workload="yes", same_environment="yes",
                   baseline_run_id="RUN-1", candidate_run_id="RUN-2", metric_id="latency",
                   changed_variables="code revision", reviewer="reviewer",
                   baseline_report_sha256=digest, candidate_report_sha256="b" * 64,
                   workload_fingerprint="c" * 64, environment_fingerprint="d" * 64,
                   comparison_method="descriptive_relative_delta_no_significance_test")
        self.assertTrue(audit_table(self.make_csv("regressions", [row]), "regressions")["ok"])

    def test_pass_regression_requires_approved_threshold_authority(self):
        row = self.base("regressions")
        row.update(status="active", decision="pass", same_workload="yes", same_environment="yes",
                   baseline_run_id="RUN-1", candidate_run_id="RUN-2", metric_id="latency",
                   changed_variables="code revision", reviewer="reviewer",
                   baseline_report_sha256="a" * 64, candidate_report_sha256="b" * 64,
                   workload_fingerprint="c" * 64, environment_fingerprint="d" * 64,
                   comparison_method="descriptive_relative_delta_no_significance_test",
                   threshold_authority="TBD")
        self.assertIn("ROW_2_PASS_DECISION_WITHOUT_APPROVED_THRESHOLD_AUTHORITY",
                      audit_table(self.make_csv("regressions", [row]), "regressions")["errors"])

    def test_header_only_stability_template_is_valid(self):
        self.assertTrue(audit_table(self.make_csv("stability", []), "stability")["ok"])

    def test_stability_record_requires_fingerprints_and_review_context(self):
        row = self.base("stability")
        row.update(
            status="active", decision="review_required", analysis_status="REVIEW_REQUIRED",
            analysis_id="AN-1", session_group_id="SESSION-GROUP-1", report_path="report.json",
            report_sha256="a" * 64, workload_fingerprint="b" * 64,
            environment_fingerprint="c" * 64,
            scope="local_process_microbenchmark_stability_analysis",
            sample_count="20", minimum_samples="10", mean="1.0", median="1.0",
            potential_outlier_count="1", metric_id="wall_seconds", reviewer="reviewer",
        )
        self.assertTrue(audit_table(self.make_csv("stability", [row]), "stability")["ok"])

    def test_insufficient_samples_cannot_be_marked_review_sufficient(self):
        row = self.base("stability")
        row.update(
            status="active", decision="review_required", analysis_status="REVIEW_REQUIRED",
            analysis_id="AN-1", session_group_id="SESSION-GROUP-1", report_path="report.json",
            report_sha256="a" * 64, workload_fingerprint="b" * 64,
            environment_fingerprint="c" * 64,
            scope="local_process_microbenchmark_stability_analysis",
            sample_count="3", minimum_samples="10", mean="1.0", median="1.0",
            potential_outlier_count="0", metric_id="wall_seconds", reviewer="reviewer",
        )
        self.assertIn("ROW_2_LOW_SAMPLE_CANNOT_BE_REVIEWED_AS_SUFFICIENT",
                      audit_table(self.make_csv("stability", [row]), "stability")["errors"])

    def test_stability_pass_requires_approved_authority_and_reviewer(self):
        row = self.base("stability")
        row.update(
            status="active", decision="pass", analysis_status="REVIEW_REQUIRED",
            analysis_id="AN-1", session_group_id="SESSION-GROUP-1", report_path="report.json",
            report_sha256="a" * 64, workload_fingerprint="b" * 64,
            environment_fingerprint="c" * 64,
            scope="local_process_microbenchmark_stability_analysis",
            sample_count="20", minimum_samples="10", mean="1.0", median="1.0",
            potential_outlier_count="0", metric_id="wall_seconds", reviewer="TBD",
            threshold_authority="TBD",
        )
        self.assertIn("ROW_2_STABILITY_PASS_WITHOUT_APPROVED_THRESHOLD_AND_REVIEWER",
                      audit_table(self.make_csv("stability", [row]), "stability")["errors"])

    def test_synthetic_report_passes_with_explicit_limitations(self):
        report = {"classification": "SYNTHETIC", "evidence_class": "synthetic",
            "measurement_scope": "local_process_microbenchmark", "production_performance_claim": False,
            "network_calls": 0, "control_write_count": 0, "generated_event_count": 10,
            "pipeline": {"received_events_per_second_mean": 100.0, "accepted_events_per_second_mean": 90.0,
                         "python_tracemalloc_peak_bytes_max": 1024},
            "single_event_validation_latency_ns": {"p95": 1000, "sample_count": 10},
            "limitations": ["not a production capacity or real-time performance result"]}
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        with handle:
            json.dump(report, handle)
        self.assertTrue(audit_report(Path(handle.name))["ok"])

    def test_report_cannot_claim_production_or_hide_scope(self):
        report = {"classification": "FIELD", "evidence_class": "field", "measurement_scope": "production",
            "production_performance_claim": True, "network_calls": 1, "control_write_count": 1,
            "generated_event_count": 1, "pipeline": {}, "single_event_validation_latency_ns": {}, "limitations": []}
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        with handle:
            json.dump(report, handle)
        errors = audit_report(Path(handle.name))["errors"]
        self.assertIn("REPORT_SYNTHETIC_PROVENANCE_REQUIRED", errors)
        self.assertIn("REPORT_MUST_NOT_CLAIM_PRODUCTION_PERFORMANCE", errors)
        self.assertIn("REPORT_MUST_PROVE_NO_NETWORK_OR_CONTROL_WRITES", errors)


if __name__ == "__main__":
    unittest.main()

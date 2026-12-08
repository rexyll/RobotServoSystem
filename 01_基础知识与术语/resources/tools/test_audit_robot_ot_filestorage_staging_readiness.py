from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_filestorage_staging_readiness import (
    EXPECTED_CASES,
    FAILURE_DOMAIN_SCHEMA,
    PROFILE_SCHEMA,
    RESTORE_EVIDENCE_SCHEMA,
    SNAPSHOT_PLAN_SCHEMA,
    audit_bundle,
    audit_failure_domain_record,
    audit_snapshot_evidence,
)


class FileStorageStagingReadinessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile = self.root / "profile.csv"
        self.plan = self.root / "plan.csv"
        self.domain = self.root / "domain.csv"
        self.evidence = self.root / "evidence.csv"
        for path, schema in (
            (self.profile, PROFILE_SCHEMA),
            (self.domain, FAILURE_DOMAIN_SCHEMA),
            (self.evidence, RESTORE_EVIDENCE_SCHEMA),
        ):
            path.write_text(",".join(schema) + "\n", encoding="utf-8")
        with self.plan.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=SNAPSHOT_PLAN_SCHEMA)
            writer.writeheader()
            for case_id, scenario in EXPECTED_CASES.items():
                writer.writerow({
                    "case_id": case_id,
                    "scenario": scenario,
                    "objective": "TBD",
                    "preconditions": "TBD",
                    "procedure": "TBD",
                    "expected_result": "TBD",
                    "consistency_class": "UNKNOWN",
                    "application_quiesce_required": "TBD",
                    "group_snapshot_required": "TBD",
                    "risk_level": "TBD",
                    "authorization_required": "TBD",
                    "execution_state": "NOT_EXECUTED",
                    "evidence_ref": "TBD",
                    "reviewer": "TBD",
                    "approval_ref": "TBD",
                    "notes": "Planning row only; not a test result",
                })

    def test_template_bundle_passes_as_preparation_only(self) -> None:
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["decision"], "PREPARATION_ONLY")
        self.assertEqual(result["planned_scenario_count"], 12)
        self.assertEqual(result["preproduction_execution_count"], 0)
        self.assertFalse(result["production_release_authorized"])

    def test_missing_profile_schema_is_rejected(self) -> None:
        self.profile.write_text("wrong,header\n", encoding="utf-8")
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertFalse(result["templates"]["volume_profile"]["ok"])

    def test_missing_snapshot_case_is_rejected(self) -> None:
        rows = list(csv.DictReader(self.plan.open(encoding="utf-8")))
        with self.plan.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=SNAPSHOT_PLAN_SCHEMA)
            writer.writeheader()
            writer.writerows([row for row in rows if row["case_id"] != "SNAP-03"])
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertFalse(result["templates"]["snapshot_plan"]["ok"])
        self.assertIn("SNAP-03", result["templates"]["snapshot_plan"]["missing_scenarios"])

    def test_duplicate_snapshot_case_is_rejected(self) -> None:
        rows = list(csv.DictReader(self.plan.open(encoding="utf-8")))
        rows.append(dict(rows[0]))
        with self.plan.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=SNAPSHOT_PLAN_SCHEMA)
            writer.writeheader()
            writer.writerows(rows)
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertFalse(result["templates"]["snapshot_plan"]["ok"])

    def test_plan_cannot_claim_pass_without_evidence(self) -> None:
        rows = list(csv.DictReader(self.plan.open(encoding="utf-8")))
        rows[0]["execution_state"] = "PASS"
        with self.plan.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=SNAPSHOT_PLAN_SCHEMA)
            writer.writeheader()
            writer.writerows(rows)
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertFalse(result["templates"]["snapshot_plan"]["ok"])

    def passing_evidence(self) -> dict[str, str]:
        return {
            "execution_level": "ISOLATED_STAGING",
            "execution_result": "PASS",
            "evidence_ref": "evidence://restore-run-001",
            "reviewer": "storage-reviewer",
            "approval_reference": "CHG-123",
            "snapshot_ready_to_use": "true",
            "restore_volume_is_distinct": "true",
            "source_volume_id": "vol-source",
            "restore_volume_id": "vol-restore",
            "collector_reopened_bbolt": "true",
            "queue_drain_confirmed": "true",
            "snapshot_consistency_class": "CRASH_CONSISTENT",
            "consistency_semantics_ref": "vendor-doc://snapshot-consistency",
            "source_volume_count": "1",
            "expected_event_count": "100",
            "recovered_event_count": "100",
            "unrecoverable_event_count": "0",
            "sequence_gap_count": "0",
            "duplicate_delivery_count": "3",
            "duplicate_side_effect_count": "0",
            "rpo_target_seconds": "300",
            "actual_rpo_seconds": "120",
            "rto_target_seconds": "1800",
            "actual_rto_seconds": "900",
            "independent_failure_domain": "false",
        }

    def test_valid_crash_consistent_restore_record_passes(self) -> None:
        result = audit_snapshot_evidence(self.passing_evidence())
        self.assertTrue(result["ok"], result["errors"])

    def test_synthetic_result_cannot_pass_staging_gate(self) -> None:
        record = self.passing_evidence()
        record["execution_level"] = "SYNTHETIC"
        result = audit_snapshot_evidence(record)
        self.assertIn("synthetic_or_tabletop_evidence_cannot_pass_staging_acceptance", result["errors"])

    def test_application_consistency_requires_quiesce_evidence(self) -> None:
        record = self.passing_evidence()
        record["snapshot_consistency_class"] = "APPLICATION_CONSISTENT"
        result = audit_snapshot_evidence(record)
        self.assertIn("application_consistency_without_quiesce_method", result["errors"])
        self.assertIn("application_consistency_without_quiesce_evidence", result["errors"])

    def test_restore_target_must_be_distinct(self) -> None:
        record = self.passing_evidence()
        record["restore_volume_id"] = record["source_volume_id"]
        result = audit_snapshot_evidence(record)
        self.assertIn("restore_target_is_source_volume", result["errors"])

    def test_event_loss_or_duplicate_side_effect_rejected(self) -> None:
        record = self.passing_evidence()
        record["recovered_event_count"] = "99"
        record["duplicate_side_effect_count"] = "1"
        result = audit_snapshot_evidence(record)
        self.assertIn("event_reconciliation_mismatch", result["errors"])
        self.assertIn("nonzero_or_missing_duplicate_side_effect_count", result["errors"])

    def test_duplicate_delivery_can_be_recorded_separately(self) -> None:
        record = self.passing_evidence()
        record["duplicate_delivery_count"] = "7"
        result = audit_snapshot_evidence(record)
        self.assertTrue(result["ok"], result["errors"])

    def test_multivolume_restore_requires_group_or_quiesced_set_evidence(self) -> None:
        record = self.passing_evidence()
        record["source_volume_count"] = "2"
        result = audit_snapshot_evidence(record)
        self.assertIn("multi_volume_snapshot_set_not_consistent", result["errors"])
        record["application_quiesce_method"] = "collector-orderly-shutdown"
        record["quiesce_evidence_ref"] = "log://shutdown-proof"
        record["quiesce_window_covers_all_snapshots"] = "true"
        self.assertTrue(audit_snapshot_evidence(record)["ok"])

    def test_group_snapshot_requires_evidence_reference(self) -> None:
        record = self.passing_evidence()
        record["source_volume_count"] = "2"
        record["group_snapshot_used"] = "true"
        result = audit_snapshot_evidence(record)
        self.assertIn("multi_volume_snapshot_set_not_consistent", result["errors"])
        record["group_snapshot_evidence_ref"] = "provider://group-snapshot-proof"
        self.assertTrue(audit_snapshot_evidence(record)["ok"])

    def test_rpo_and_rto_must_meet_approved_targets(self) -> None:
        record = self.passing_evidence()
        record["actual_rto_seconds"] = "1900"
        result = audit_snapshot_evidence(record)
        self.assertIn("actual_rto_seconds_outside_approved_target", result["errors"])

    def test_independent_failure_domain_claim_requires_assessment(self) -> None:
        record = self.passing_evidence()
        record["independent_failure_domain"] = "true"
        result = audit_snapshot_evidence(record)
        self.assertIn("independent_failure_domain_claim_without_assessment", result["errors"])

    def test_failure_domain_claim_rejects_shared_identity_or_delete_plane(self) -> None:
        record = {
            "independent_failure_domain_claim": "true",
            "source_site": "site-a",
            "backup_site": "site-b",
            "source_storage_account": "account-a",
            "backup_storage_account": "account-b",
            "source_identity_domain": "iam-a",
            "backup_identity_domain": "iam-a",
            "source_delete_admin_domain": "admin-a",
            "backup_delete_admin_domain": "admin-b",
            "backup_immutable": "true",
            "evidence_ref": "audit://fd",
            "reviewer": "reviewer-a",
            "approval_ref": "SEC-10",
        }
        result = audit_failure_domain_record(record)
        self.assertIn("not_separated_identity_domain", result["errors"])

    def test_failure_domain_claim_passes_only_with_all_project_separations(self) -> None:
        record = {
            "independent_failure_domain_claim": "true",
            "source_site": "site-a",
            "backup_site": "site-b",
            "source_storage_account": "account-a",
            "backup_storage_account": "account-b",
            "source_identity_domain": "iam-a",
            "backup_identity_domain": "iam-b",
            "source_delete_admin_domain": "admin-a",
            "backup_delete_admin_domain": "admin-b",
            "backup_immutable": "true",
            "evidence_ref": "audit://fd",
            "reviewer": "reviewer-a",
            "approval_ref": "SEC-10",
        }
        self.assertTrue(audit_failure_domain_record(record)["ok"])


if __name__ == "__main__":
    unittest.main()

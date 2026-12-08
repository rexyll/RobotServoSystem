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
    audit_volume_profile_record,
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
        with self.plan.open("r", encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        with self.plan.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=SNAPSHOT_PLAN_SCHEMA)
            writer.writeheader()
            writer.writerows([row for row in rows if row["case_id"] != "SNAP-03"])
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertFalse(result["templates"]["snapshot_plan"]["ok"])
        self.assertIn("SNAP-03", result["templates"]["snapshot_plan"]["missing_scenarios"])

    def test_duplicate_snapshot_case_is_rejected(self) -> None:
        with self.plan.open("r", encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        rows.append(dict(rows[0]))
        with self.plan.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=SNAPSHOT_PLAN_SCHEMA)
            writer.writeheader()
            writer.writerows(rows)
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertFalse(result["templates"]["snapshot_plan"]["ok"])

    def test_plan_cannot_claim_pass_without_evidence(self) -> None:
        with self.plan.open("r", encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        rows[0]["execution_state"] = "PASS"
        with self.plan.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=SNAPSHOT_PLAN_SCHEMA)
            writer.writeheader()
            writer.writerows(rows)
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertFalse(result["templates"]["snapshot_plan"]["ok"])

    def passing_evidence(self) -> dict[str, str]:
        return {
            "observed_at_utc": "2026-12-08T00:00:00Z",
            "collector_version": "0.166.0",
            "csi_driver_version": "1.2.3",
            "filesystem": "ext4",
            "storage_class": "staging-sc",
            "snapshot_id": "snapshot-001",
            "restore_started_at_utc": "2026-12-08T00:01:00Z",
            "restore_completed_at_utc": "2026-12-08T00:02:00Z",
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

    def test_verified_volume_profile_requires_capacity_and_fsync_evidence(self) -> None:
        record = {
            "status": "VERIFIED",
            "os_distribution": "Ubuntu",
            "kernel_version": "6.x",
            "collector_version": "0.166.0",
            "csi_driver": "driver-x",
            "driver_version": "1.2.3",
            "storage_backend": "storage-x",
            "volume_mode": "Filesystem",
            "access_mode": "ReadWriteOnce",
            "volume_id": "vol-123",
            "filesystem": "ext4",
            "filesystem_version": "1.0",
            "mount_path": "/var/lib/otelcol",
            "fsync_semantics_reference": "vendor://flush-contract",
            "uid": "10001",
            "gid": "10001",
            "mode": "0700",
            "observed_at_utc": "2026-12-08T00:00:00Z",
            "source_evidence_ref": "inventory://profile",
            "reviewer": "reviewer",
            "approval_ref": "CHG-123",
            "capacity_bytes": "1000000",
            "free_bytes": "600000",
            "total_inodes": "10000",
            "free_inodes": "7000",
            "read_write_verified": "true",
        }
        self.assertTrue(audit_volume_profile_record(record)["ok"])
        record["fsync_semantics_reference"] = "TBD"
        result = audit_volume_profile_record(record)
        self.assertIn("missing_fsync_semantics_reference", result["errors"])

    def test_verified_volume_profile_rejects_free_space_above_capacity(self) -> None:
        record = {"status": "VERIFIED", "capacity_bytes": "100", "free_bytes": "101",
                  "total_inodes": "10", "free_inodes": "5"}
        result = audit_volume_profile_record(record)
        self.assertIn("invalid_capacity_or_free_bytes", result["errors"])

    def test_cli_bundle_audits_populated_restore_rows(self) -> None:
        record = self.passing_evidence()
        record.update({
            "case_id": "REST-03", "observed_at_utc": "2026-12-08T00:00:00Z",
            "collector_version": "0.166.0", "csi_driver_version": "1.2.3",
            "filesystem": "ext4", "storage_class": "staging-sc",
            "snapshot_id": "snapshot-001", "restore_started_at_utc": "2026-12-08T00:01:00Z",
            "restore_completed_at_utc": "2026-12-08T00:02:00Z",
        })
        fields = list(RESTORE_EVIDENCE_SCHEMA)
        with self.evidence.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerow({field: record.get(field, "") for field in fields})
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["decision"], "REVIEW_REQUIRED")
        self.assertEqual(result["preproduction_execution_count"], 1)
        self.assertFalse(result["production_release_authorized"])

    def test_cli_bundle_rejects_synthetic_pass_in_restore_csv(self) -> None:
        record = self.passing_evidence()
        record.update({
            "case_id": "REST-03", "execution_level": "SYNTHETIC",
            "observed_at_utc": "2026-12-08T00:00:00Z",
            "collector_version": "0.166.0", "csi_driver_version": "1.2.3",
            "filesystem": "ext4", "storage_class": "staging-sc",
            "snapshot_id": "snapshot-001", "restore_started_at_utc": "2026-12-08T00:01:00Z",
            "restore_completed_at_utc": "2026-12-08T00:02:00Z",
        })
        with self.evidence.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=RESTORE_EVIDENCE_SCHEMA)
            writer.writeheader()
            writer.writerow({field: record.get(field, "") for field in RESTORE_EVIDENCE_SCHEMA})
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertFalse(result["record_audits"]["restore_evidence"]["ok"])
        self.assertIn("synthetic_or_tabletop_evidence_cannot_pass_staging_acceptance",
                      result["record_audits"]["restore_evidence"]["errors"][0])

    def test_cli_bundle_rejects_claimed_failure_domain_with_shared_admin(self) -> None:
        record = {
            "assessment_id": "FD-1", "source_site": "site-a", "backup_site": "site-b",
            "source_storage_account": "acct-a", "backup_storage_account": "acct-b",
            "source_identity_domain": "iam-a", "backup_identity_domain": "iam-b",
            "source_delete_admin_domain": "admin-a", "backup_delete_admin_domain": "admin-a",
            "backup_immutable": "true", "independent_failure_domain_claim": "true",
            "evidence_ref": "audit://fd", "reviewer": "reviewer", "approval_ref": "SEC-1",
        }
        with self.domain.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FAILURE_DOMAIN_SCHEMA)
            writer.writeheader()
            writer.writerow({field: record.get(field, "") for field in FAILURE_DOMAIN_SCHEMA})
        result = audit_bundle(self.profile, self.plan, self.domain, self.evidence)
        self.assertFalse(result["record_audits"]["failure_domain"]["ok"])


if __name__ == "__main__":
    unittest.main()

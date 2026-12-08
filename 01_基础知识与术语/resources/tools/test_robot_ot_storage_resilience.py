import json, tempfile, unittest
from pathlib import Path
from robot_ot_storage_resilience import backup_probe, capacity_probe, checkpoint_probe, run_demo

class StorageResilienceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
    def test_sqlite_full_bounded_and_database_remains_consistent(self):
        r=capacity_probe(self.root/"c.sqlite")
        self.assertTrue(r["sqlite_full_observed"]); self.assertFalse(r["host_disk_fill_attempted"])
        self.assertLessEqual(r["final_page_count"],r["max_page_count_applied"])
        self.assertTrue(r["integrity_check"]["ok"]); self.assertEqual(r["row_count_after_full"],r["inserted_rows"])
    def test_capacity_parameters_have_hard_bounds(self):
        with self.assertRaises(ValueError): capacity_probe(self.root/"bad.sqlite",max_pages=1000000)
    def test_reader_pins_wal_checkpoint_then_truncate_after_release(self):
        r=checkpoint_probe(self.root/"w.sqlite")
        busy,log,done=r["passive_result_busy_log_checkpointed"]
        self.assertEqual(busy,0); self.assertGreater(log,done)
        self.assertTrue(r["truncate_completed_without_busy"]); self.assertTrue(r["wal_file_truncated_to_zero"])
        self.assertTrue(r["integrity_check"]["ok"])
    def test_verified_online_backup_corrupt_copy_and_restore(self):
        r=backup_probe(self.root/"s.sqlite",self.root/"b.sqlite",self.root/"bad.sqlite",self.root/"r.sqlite")
        self.assertTrue(r["backup_integrity_check"]["ok"]); self.assertTrue(r["corruption_detected"])
        self.assertTrue(r["backup_unchanged"]); self.assertTrue(r["restore_matches_backup"])
        self.assertEqual(r["backup_rows"],r["restore_rows"])
    def test_corruption_only_touches_disposable_copy(self):
        r=backup_probe(self.root/"s.sqlite",self.root/"b.sqlite",self.root/"bad.sqlite",self.root/"r.sqlite")
        self.assertTrue(r["corruption_injected_into_copy_only"])
        self.assertEqual(r["backup_sha256_before_restore"],r["backup_sha256_after_restore"])
    def test_demo_report_all_assertions_true(self):
        p=self.root/"out"/"report.json"; r=run_demo(p); loaded=json.loads(p.read_text())
        self.assertTrue(r["all_expected_behaviors_observed"]); self.assertTrue(loaded["all_expected_behaviors_observed"])
        self.assertEqual(loaded["network_calls"],0); self.assertEqual(loaded["control_write_count"],0)
    def test_backup_hash_is_sha256(self):
        r=backup_probe(self.root/"s.sqlite",self.root/"b.sqlite",self.root/"bad.sqlite",self.root/"r.sqlite")
        self.assertRegex(r["backup_sha256_before_restore"],r"^[0-9a-f]{64}$")

if __name__=="__main__": unittest.main()

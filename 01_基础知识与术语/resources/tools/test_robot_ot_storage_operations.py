import unittest
from robot_ot_storage_operations import (apply_retention,evaluate_pressure,ingest_decision,
  plan_capacity,recovery_drain,EVENT_CLASSES)

def observation(disk_free=500,queue=100,inodes_free=5000,write_error=0):
    return {"filesystem_total_bytes":1000,"filesystem_free_bytes":disk_free,
      "filesystem_total_inodes":10000,"filesystem_free_inodes":inodes_free,
      "queue_bytes":queue,"queue_capacity_bytes":1000,"storage_write_error_delta":write_error,
      "wal_bytes":0,"checkpoint_pending_frames":0,"backup_last_success_age_seconds":60,"oldest_pending_age_seconds":2}

class StorageOperationsTests(unittest.TestCase):
    def test_capacity_plan_sums_retention_outage_wal_backup_and_maintenance(self):
        cfg={"average_eps":100,"peak_eps":200,"average_event_bytes":500,"storage_amplification":2,
         "retention_days":2,"maximum_outage_seconds":3600,"backlog_margin":1.2,
         "wal_reserve_bytes":1000,"backup_staging_copies":1,"maintenance_temp_factor":1,
         "operating_reserve_bytes":1000,"target_volume_utilization":0.5}
        p=plan_capacity(cfg)
        self.assertEqual(p["outage_backlog_events"],864000)
        self.assertEqual(p["backup_staging_bytes"],p["estimated_live_database_bytes"])
        self.assertEqual(p["protected_storage_bytes"],p["estimated_live_database_bytes"]*3+2000)
        self.assertEqual(p["recommended_volume_capacity_bytes"],p["protected_storage_bytes"]*2)
    def test_invalid_or_nonfinite_capacity_inputs_rejected(self):
        cfg={"average_eps":100,"peak_eps":200,"average_event_bytes":500,"storage_amplification":2,
         "retention_days":2,"maximum_outage_seconds":3600,"backlog_margin":1.2,
         "wal_reserve_bytes":1000,"backup_staging_copies":1,"maintenance_temp_factor":1,
         "operating_reserve_bytes":1000,"target_volume_utilization":0.5}
        cfg["target_volume_utilization"]=0.99
        with self.assertRaises(ValueError):plan_capacity(cfg)
        cfg["target_volume_utilization"]=0.5;cfg["average_eps"]=float("nan")
        with self.assertRaises(ValueError):plan_capacity(cfg)
    def test_recovery_rate_must_exceed_ingress(self):
        self.assertEqual(recovery_drain(1000,10,20)["estimated_drain_seconds"],100)
        self.assertFalse(recovery_drain(1000,20,20)["drain_feasible"])
        self.assertIsNone(recovery_drain(1000,25,20)["estimated_drain_seconds"])
    def test_pressure_modes_and_inode_pressure(self):
        self.assertEqual(evaluate_pressure(observation())["mode"],"NORMAL")
        self.assertEqual(evaluate_pressure(observation(250,750))["mode"],"THROTTLE_BULK")
        self.assertEqual(evaluate_pressure(observation(100,900))["mode"],"PAUSE_OPTIONAL_EXPORT")
        self.assertEqual(evaluate_pressure(observation(30,980,write_error=1))["mode"],"REJECT_NONCRITICAL")
        self.assertEqual(evaluate_pressure(observation(500,100,100))["mode"],"PAUSE_OPTIONAL_EXPORT")
    def test_missing_observation_is_not_interpreted_as_zero(self):
        self.assertEqual(evaluate_pressure({"filesystem_total_bytes":10})["mode"],"OBSERVABILITY_DEGRADED")
    def test_pressure_admission_nonblocking_and_sampling(self):
        self.assertEqual(ingest_decision("telemetry","THROTTLE_BULK",100,event_ordinal=1)["action"],"SAMPLED_OUT")
        self.assertEqual(ingest_decision("telemetry","THROTTLE_BULK",100,event_ordinal=4)["action"],"ACCEPT")
        self.assertFalse(ingest_decision("diagnostic","PAUSE_OPTIONAL_EXPORT",100)["producer_blocking"])
        self.assertEqual(ingest_decision("telemetry","REJECT_NONCRITICAL",100)["action"],"REJECT_NONCRITICAL")
    def test_priority_events_use_reserve_or_escalate_explicitly(self):
        self.assertEqual(ingest_decision("fault","REJECT_NONCRITICAL",100,priority_reserve_remaining_bytes=100)["action"],"ACCEPT_PRIORITY_RESERVE")
        self.assertEqual(ingest_decision("audit","REJECT_NONCRITICAL",100,priority_reserve_remaining_bytes=0)["action"],"UNPERSISTED_PRIORITY_ESCALATION")
    def test_retention_only_removes_acked_non_held_records(self):
        records=[{"id":"expired-acked","class":"telemetry","created_at":0,"bytes":100,"state":"acked"},
          {"id":"expired-pending","class":"telemetry","created_at":0,"bytes":100,"state":"pending"},
          {"id":"hold","class":"audit","created_at":0,"bytes":100,"state":"acked","legal_hold":True},
          {"id":"old-leased","class":"diagnostic","created_at":0,"bytes":100,"state":"leased"}]
        result=apply_retention(records,100000,{"telemetry":0.5,"diagnostic":1,"audit":365},max_live_bytes=10)
        ids={x["id"] for x in result["kept_records"]}
        self.assertEqual(ids,{"expired-pending","hold","old-leased"})
        self.assertTrue(result["over_budget"])
        self.assertEqual(result["preserved_unacked_count"],2)
        self.assertEqual(result["preserved_legal_hold_count"],1)
    def test_capacity_eviction_order_is_oldest_bulk_then_diagnostic(self):
        records=[{"id":"audit","class":"audit","created_at":1,"bytes":100,"state":"acked"},
         {"id":"diag","class":"diagnostic","created_at":1,"bytes":100,"state":"acked"},
         {"id":"bulk","class":"telemetry","created_at":1,"bytes":100,"state":"acked"}]
        result=apply_retention(records,100,{},max_live_bytes=200)
        removed=[x["id"] for x in result["removed_records"]]
        self.assertEqual(removed,["bulk"])
    def test_event_class_and_ttl_schema(self):
        self.assertIn("fault",EVENT_CLASSES)
        with self.assertRaises(ValueError):apply_retention([{"id":"x","class":"bad","created_at":0,"bytes":1,"state":"acked"}],1,{})
    def test_archive_required_record_waits_for_verified_archive(self):
        rec={"id":"archive-first","class":"telemetry","created_at":0,"bytes":10,"state":"acked","archive_required":True,"archive_verified":False}
        first=apply_retention([rec],100000,{"telemetry":0.5})
        self.assertEqual(first["kept_records"][0]["id"],"archive-first")
        rec["archive_verified"]=True
        second=apply_retention([rec],100000,{"telemetry":0.5})
        self.assertEqual(second["removed_records"][0]["reason"],"retention_expired")
    def test_capacity_eviction_never_uses_fault_or_audit_by_default(self):
        records=[{"id":"fault","class":"fault","created_at":1,"bytes":100,"state":"acked"},
                 {"id":"audit","class":"audit","created_at":1,"bytes":100,"state":"acked"}]
        result=apply_retention(records,100,{},max_live_bytes=0)
        self.assertTrue(result["over_budget"])
        self.assertEqual({x["id"] for x in result["kept_records"]},{"fault","audit"})

if __name__=="__main__":unittest.main()

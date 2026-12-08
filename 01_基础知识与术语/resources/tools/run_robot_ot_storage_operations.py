#!/usr/bin/env python3
"""Generate a bounded synthetic capacity/retention/backpressure operations report."""
import argparse,json
from pathlib import Path
from robot_ot_storage_operations import main_report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    r=main_report(a.output)
    print(json.dumps({"output":str(a.output),"task_id":r["task_id"],"capacity_plan":r["capacity_plan"],
      "pressure_modes":{k:v["mode"] for k,v in r["pressure_scenarios"].items()},
      "ingest_decisions":r["ingest_decisions"],"retention":{k:r["retention"][k] for k in ("removed_records","live_bytes","over_budget","preserved_unacked_count","preserved_legal_hold_count")},
      "recovery_drain":r["recovery_drain"],"missing_metrics_mode":r["missing_metrics_case"]["mode"],
      "network_calls":r["network_calls"],"control_write_count":r["control_write_count"],
      "producer_blocking_count":r["producer_blocking_count"]},indent=2,sort_keys=True))
    return 0
if __name__=="__main__": raise SystemExit(main())

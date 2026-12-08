#!/usr/bin/env python3
"""Run bounded synthetic robot OT SQLite storage-resilience checks."""
import argparse, json
from pathlib import Path
from robot_ot_storage_resilience import run_demo

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    r=run_demo(a.output)
    print(json.dumps({"output":str(a.output),"all_expected_behaviors_observed":r["all_expected_behaviors_observed"],
        "assertions":r["assertions"],"capacity":r["capacity"],"checkpoint":r["checkpoint"],
        "backup_corruption_restore":r["backup_corruption_restore"],"host_disk_fill_attempted":r["host_disk_fill_attempted"],
        "network_calls":r["network_calls"],"control_write_count":r["control_write_count"]},indent=2,sort_keys=True))
    return 0 if r["all_expected_behaviors_observed"] else 2

if __name__=="__main__":
    raise SystemExit(main())

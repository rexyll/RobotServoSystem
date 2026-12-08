#!/usr/bin/env python3
"""Generate a bounded synthetic RPO/RTO and production-readiness gate report."""
import argparse,json
from pathlib import Path
from robot_ot_production_readiness import write_demo

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    r=write_demo(a.output)
    print(json.dumps({"output":str(a.output),"task_id":r["task_id"],"recovery_metrics":r["recovery_metrics"],
      "gate_decisions":{k:v["decision"] for k,v in r["gate_examples"].items()},
      "production_release_authorized":r["production_release_authorized"],
      "physical_disruption_injected":r["physical_disruption_injected"]},indent=2,sort_keys=True))
    return 0 if r["recovery_metrics"]["recovery_objectives_met"] and r["gate_examples"]["all_pass"]["decision"]=="GO" else 2
if __name__=="__main__":raise SystemExit(main())

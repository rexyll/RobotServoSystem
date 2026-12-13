"""Cross-platform synthetic servo numerical observation probe."""
from __future__ import annotations
import argparse, json, math, os, platform, sys, tempfile
from pathlib import Path
from servo_motor_thermal_model import calculate_thermal_case
from servo_motor_thermal_profile_bootstrap_validation import adaptive_bootstrap_profile_interval
import servo_motor_thermal_profile_bootstrap_precision as checkpoint
ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = ROOT / "01_基础知识与术语" / "resources" / "examples"
def numeric_leaves(value, prefix=""):
    out = {}
    if isinstance(value, dict):
        for key in sorted(value): out.update(numeric_leaves(value[key], f"{prefix}/{key}"))
    elif isinstance(value, list):
        for i, item in enumerate(value): out.update(numeric_leaves(item, f"{prefix}/{i}"))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
        if math.isfinite(number): out[prefix or "/"] = {"value": number, "hex": number.hex()}
    return out
def collect():
    thermal_case = json.loads((EXAMPLES / "servo-motor-thermal-synthetic-input-v1.json").read_text(encoding="utf-8"))
    thermal = calculate_thermal_case(thermal_case)
    source = json.loads((EXAMPLES / "servo-motor-thermal-profile-bootstrap-synthetic-input-v1.json").read_text(encoding="utf-8"))
    wrapped = {"operation":"adaptive_parametric_bootstrap_profile_interval","bootstrap_case":source,
        "initial_grid_points":3,"max_refinement_iterations":1,"max_total_profile_points":4,"parameter_tolerance":0.3}
    bootstrap = adaptive_bootstrap_profile_interval(wrapped, bootstrap_replicate_cache={})
    result = {
      "format":"servo-cross-platform-numerics-observation-v1",
      "environment":{"sys_platform":sys.platform,"os_name":os.name,"machine":platform.machine(),
        "python_implementation":platform.python_implementation(),"python_version":platform.python_version(),
        "byteorder":sys.byteorder,"float_mant_dig":sys.float_info.mant_dig,"float_rounds":sys.float_info.rounds,
        "libc":list(platform.libc_ver())},
      "thermal":{"selected_outputs":{k:thermal.get(k) for k in
        ("cycle_start_temperature_c","cycle_end_temperature_c","peak_winding_temperature_in_final_cycle_c","nominal_cycle_copper_energy_at_reference_temperature_j","nominal_cycle_other_loss_energy_j","nominal_cycle_copper_loss_average_w")}},
      "bootstrap":{"selected_outputs":{k:bootstrap.get(k) for k in
        ("bootstrap_replicates","random_seed","boundary_brackets","profile_evaluations")}},
      "checkpoint_restore":{"supported":False,"reason":"production checkpoint lock requires POSIX fcntl/O_DIRECTORY/O_NOFOLLOW"}}
    if os.name == "posix" and checkpoint.fcntl is not None:
        from test_servo_motor_thermal_profile_bootstrap_precision import _case
        with tempfile.TemporaryDirectory(prefix="servo-cross-platform-checkpoint-") as directory:
            path=Path(directory)/"checkpoint.json"; case=_case()
            with checkpoint._checkpoint_lock(path,case) as fd:
                initial,resumed=checkpoint._load_or_create_checkpoint(path,case,parent_dir_fd=fd)
                assert not resumed
                checkpoint._save_checkpoint_atomic(path,initial,parent_dir_fd=fd)
            with checkpoint._checkpoint_lock(path,case) as fd:
                restored,resumed=checkpoint._load_or_create_checkpoint(path,case,parent_dir_fd=fd)
                assert resumed
                result["checkpoint_restore"]={"supported":True,"status":restored["status"],
                  "resume_count":restored["resume_count"],"rng_state_sha256":checkpoint._canonical_sha256(restored.get("rng_state"))}
    result["numeric_observations"]={k:numeric_leaves(result[k]) for k in ("thermal","bootstrap")}
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--output",required=True); a=p.parse_args()
    path=Path(a.output); path.parent.mkdir(parents=True,exist_ok=True); result=collect()
    path.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"output":str(path),"platform":result["environment"],
      "thermal_numeric_fields":len(result["numeric_observations"]["thermal"]),
      "bootstrap_numeric_fields":len(result["numeric_observations"]["bootstrap"]),
      "checkpoint_restore":result["checkpoint_restore"]},ensure_ascii=False,sort_keys=True))
if __name__=="__main__": main()

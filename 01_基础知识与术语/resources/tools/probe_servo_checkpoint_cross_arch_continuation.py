"""Cross-architecture continuation of a real production checkpoint and incremental bootstrap state."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

import servo_motor_thermal_profile_bootstrap_precision as production
from test_servo_motor_thermal_profile_bootstrap_precision import _case


CHILD = r"""
import json, os, sys
import servo_motor_thermal_profile_bootstrap_precision as p
from servo_motor_thermal_profile_bootstrap import calibrate_profile_likelihood_thresholds_incremental
from test_servo_motor_thermal_profile_bootstrap_checkpoint import _case as bootstrap_case

case_path, checkpoint_path, output_path, crash_at = sys.argv[1:5]
crash_at = int(crash_at)
def controlled_assessment(case, cache, callback):
    state = cache.setdefault("a".ljust(64, "a"), {})
    def progress(updated):
        if callback is not None:
            callback(cache)
        if crash_at and len(updated["attempt_records"]) == crash_at:
            os._exit(86)
    result = calibrate_profile_likelihood_thresholds_incremental(
        bootstrap_case(20, 7319), state, progress
    )
    return {
        "overall_status": "CROSS_ARCH_CONTINUATION_COMPLETE",
        "attempt_records": state["attempt_records"],
        "rng_state": state["rng_state"],
        "observed": state["observed"],
        "bootstrap_statistics_count": len(
            result["null_value_calibrations"][0]["bootstrap_likelihood_ratio_statistics"]
        ),
    }
p.assess_bootstrap_profile_precision = controlled_assessment
args = ["servo-bootstrap", case_path]
if checkpoint_path != "-":
    args += ["--checkpoint", checkpoint_path, "--checkpoint-every-replicates", "5"]
args += ["--output", output_path]
sys.argv = args
p.main()
"""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_child(root: Path, checkpoint: Path | None, output: Path, crash_at: int) -> subprocess.CompletedProcess:
    case_path = root / "case.json"
    tool_dir = str(Path(production.__file__).resolve().parent)
    env = dict(os.environ)
    env["PYTHONPATH"] = tool_dir + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-c", CHILD, str(case_path),
         str(checkpoint) if checkpoint else "-", str(output), str(crash_at)],
        cwd=str(root), env=env, capture_output=True, text=True, timeout=240,
    )


def produce(checkpoint: Path, output: Path) -> dict:
    root = checkpoint.parent
    root.mkdir(parents=True, exist_ok=True)
    (root / "case.json").write_text(json.dumps(_case()), encoding="utf-8")
    child = run_child(root, checkpoint, output, 7)
    if child.returncode != 86:
        raise AssertionError((child.returncode, child.stdout, child.stderr))
    if output.exists():
        raise AssertionError("producer unexpectedly published a result")
    stored = json.loads(checkpoint.read_text(encoding="utf-8"))
    state = stored["replicate_cache"]["a".ljust(64, "a")]
    if stored["status"] != "IN_PROGRESS" or stored["resume_count"] != 0:
        raise AssertionError("producer checkpoint state is not the expected initial state")
    if len(state["attempt_records"]) != 5 or state["rng_state"] is None:
        raise AssertionError("producer did not persist exactly the five-attempt committed prefix")
    return {
        "producer_system": platform.system(), "producer_machine": platform.machine(),
        "producer_python": platform.python_version(), "checkpoint_sha256": sha256(checkpoint),
        "checkpoint_status": stored["status"], "committed_attempts": len(state["attempt_records"]),
        "resume_count": stored["resume_count"],
    }


def continue_and_compare(checkpoint: Path, output: Path) -> dict:
    root = checkpoint.parent
    (root / "case.json").write_text(json.dumps(_case()), encoding="utf-8")
    before = sha256(checkpoint)
    resumed = run_child(root, checkpoint, output, 0)
    if resumed.returncode != 0:
        raise AssertionError((resumed.returncode, resumed.stdout, resumed.stderr))
    recovered = json.loads(output.read_text(encoding="utf-8"))
    stored = json.loads(checkpoint.read_text(encoding="utf-8"))
    if stored["status"] != "COMPLETED" or stored["resume_count"] != 1:
        raise AssertionError("production checkpoint did not complete after one cross-platform resume")
    if len(recovered["attempt_records"]) != 20:
        raise AssertionError("recovered result does not contain 20 attempts")

    baseline_output = root / "uninterrupted-baseline.json"
    baseline = run_child(root, None, baseline_output, 0)
    if baseline.returncode != 0:
        raise AssertionError((baseline.returncode, baseline.stdout, baseline.stderr))
    reference = json.loads(baseline_output.read_text(encoding="utf-8"))
    exact = {
        "attempt_records": recovered["attempt_records"] == reference["attempt_records"],
        "rng_state": recovered["rng_state"] == reference["rng_state"],
        "observed": recovered["observed"] == reference["observed"],
        "bootstrap_statistics_count": recovered["bootstrap_statistics_count"] == reference["bootstrap_statistics_count"],
    }
    if not all(exact.values()):
        raise AssertionError({"exact_comparison": exact, "platform": platform.platform()})
    after = sha256(checkpoint)
    return {
        "consumer_system": platform.system(), "consumer_machine": platform.machine(),
        "consumer_python": platform.python_version(), "checkpoint_sha256_before": before,
        "checkpoint_sha256_after": after, "checkpoint_bytes_unchanged_during_resume": before == after,
        "resume_count": stored["resume_count"], "attempt_count": len(recovered["attempt_records"]),
        "exact_comparison": exact, "rng_state_sha256": hashlib.sha256(
            json.dumps(recovered["rng_state"], separators=(",", ":")).encode()
        ).hexdigest(),
        "observed_fit": recovered["observed"], "attempt_records": recovered["attempt_records"],
        "bootstrap_statistics_count": recovered["bootstrap_statistics_count"],
        "scope": "synthetic incremental bootstrap calculation; no physical servo validation",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("produce", "continue"), required=True)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    checkpoint, output = Path(args.checkpoint), Path(args.output)
    result = produce(checkpoint, output) if args.mode == "produce" else continue_and_compare(checkpoint, output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()

#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 INPUT_JSON RUNS_ROOT" >&2
  exit 2
fi

INPUT_SOURCE="$1"
RUNS_ROOT="$2"
REPO_ROOT="$(cd -- "$(dirname -- "\${BASH_SOURCE[0]}")/../../.." && pwd)"
TOOLS_DIR="$REPO_ROOT/01_基础知识与术语/resources/tools"

RUN_INFO="$(
  python "$TOOLS_DIR/prepare_servo_run_directory.py" \
    --runs-root "$RUNS_ROOT" \
    --input-json "$INPUT_SOURCE"
)"
RUN_DIR="$(
  printf '%s' "$RUN_INFO" |
    python -c 'import json,sys; print(json.load(sys.stdin)["run_directory"])'
)"

INPUT_JSON="$RUN_DIR/input/case.json"
CHECKPOINT="$RUN_DIR/checkpoint/bootstrap-checkpoint.json"
OUTPUT="$RUN_DIR/output/result.json"

echo "run_directory=$RUN_DIR" >&2

set +e
python "$TOOLS_DIR/servo_motor_thermal_profile_bootstrap_precision.py" \
  "$INPUT_JSON" \
  --checkpoint "$CHECKPOINT" \
  --checkpoint-every-replicates "\${CHECKPOINT_INTERVAL:-5}" \
  --output "$OUTPUT" \
  > "$RUN_DIR/logs/stdout.log" \
  2> "$RUN_DIR/logs/stderr.log"
CLI_STATUS=$?
set -e

if [[ $CLI_STATUS -ne 0 ]]; then
  echo "CLI failed with exit code $CLI_STATUS; inspect $RUN_DIR/logs/stderr.log." >&2
  echo "For recovery, reuse this exact RUN_DIR, input snapshot, checkpoint and output path." >&2
  exit "$CLI_STATUS"
fi

echo "result=$OUTPUT"
echo "manifest=$RUN_DIR/metadata/run.json"

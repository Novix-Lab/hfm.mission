#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${HARBOR_VERIFIER_LOG_DIR:-/logs/verifier}"
mkdir -p "$LOG_DIR"
rm -f "$LOG_DIR/reward.json" "$LOG_DIR/verifier_error.json"
SCORED=0

on_exit() {
  local rc=$?
  if [ "$SCORED" -eq 0 ] && [ ! -f "$LOG_DIR/verifier_error.json" ]; then
    printf '{"apparatus_fault": "verifier exited unexpectedly (rc=%d)"}\n' "$rc" > "$LOG_DIR/verifier_error.json"
    rm -f "$LOG_DIR/reward.json"
  fi
}
trap 'on_exit' EXIT

if [ ! -f "data/test_x.json" ]; then
  printf '{"apparatus_fault": "data/test_x.json missing from workspace"}\n' > "$LOG_DIR/verifier_error.json"
  exit 1
fi
GT_FILE="$SCRIPT_DIR/hidden/ground_truth.json"
if [ ! -f "$GT_FILE" ]; then
  printf '{"apparatus_fault": "hidden ground_truth.json missing (requires clean-verify sealed mount)"}\n' > "$LOG_DIR/verifier_error.json"
  exit 1
fi

python3 - "$LOG_DIR" "$GT_FILE" <<'PY'
import json, sys
from pathlib import Path

log_dir = Path(sys.argv[1])
y_true = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["y_true"]
pred_path = Path("predictions.json")
reward = 0.0
if pred_path.is_file():
    try:
        y_pred = json.loads(pred_path.read_text(encoding="utf-8")).get("y_pred")
        if isinstance(y_pred, list) and len(y_pred) == len(y_true):
            mae = sum(abs(float(a) - float(b)) for a, b in zip(y_pred, y_true)) / len(y_true)
            reward = max(0.0, 1.0 - mae / 10.0)
    except Exception:
        reward = 0.0

(log_dir / "reward.json").write_text(json.dumps({"reward": round(reward, 6)}), encoding="utf-8")
PY
SCORED=1
exit 0

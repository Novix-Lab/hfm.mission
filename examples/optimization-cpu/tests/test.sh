#!/usr/bin/env bash
set -euo pipefail
LOG_DIR="${HARBOR_VERIFIER_LOG_DIR:-/logs/verifier}"
mkdir -p "$LOG_DIR"
rm -f "$LOG_DIR/reward.json" "$LOG_DIR/verifier_error.json"
SCORED=0

on_exit() {
  local rc=$?
  if [ "$SCORED" -eq 0 ] && [ ! -f "$LOG_DIR/verifier_error.json" ]; then
    printf '{"apparatus_fault": "verifier aborted unexpectedly (rc=%d)"}\n' "$rc" > "$LOG_DIR/verifier_error.json"
    rm -f "$LOG_DIR/reward.json"
  fi
}
trap 'on_exit' EXIT

if [ ! -f "data/instance.json" ]; then
  printf '{"apparatus_fault": "required instance file data/instance.json missing"}\n' > "$LOG_DIR/verifier_error.json"
  exit 1
fi

python3 - "$LOG_DIR" <<'PY'
import json, math, sys
from pathlib import Path

log_dir = Path(sys.argv[1])
inst = json.loads(Path("data/instance.json").read_text(encoding="utf-8"))
weights = inst["weights"]
cap = inst["capacity"]
n = len(weights)
lower_bound = math.ceil(sum(weights) / cap)

sub_path = Path("submission.json")
reward = 0.0
if sub_path.is_file():
    try:
        sub = json.loads(sub_path.read_text(encoding="utf-8"))
        bins = sub.get("bins")
        if isinstance(bins, list) and bins:
            seen = []
            valid = True
            for b in bins:
                if not isinstance(b, list) or not b:
                    valid = False
                    break
                total = 0
                for idx in b:
                    if not isinstance(idx, int) or idx < 0 or idx >= n:
                        valid = False
                        break
                    seen.append(idx)
                    total += weights[idx]
                if not valid or total > cap:
                    valid = False
                    break
            if valid and len(seen) == n and len(set(seen)) == n:
                reward = min(1.0, lower_bound / len(bins))
    except Exception:
        reward = 0.0

(log_dir / "reward.json").write_text(json.dumps({"reward": round(reward, 6)}), encoding="utf-8")
PY
SCORED=1
exit 0

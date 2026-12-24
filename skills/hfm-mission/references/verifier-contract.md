# Verifier Dual-Exit Contract & Dockerfile Red Lines

## 1. Dual-Exit Contract (`tests/test.sh`)

HFM distinguishes **bad participant solutions (scored low, exit 0)** from **broken evaluation apparatus (apparatus fault, exit non-zero)**.

Canonical boilerplate for `tests/test.sh`:

```bash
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

# Preflight: fail fast if required apparatus/data is missing
if [ ! -f "data/dev.json" ]; then
  printf '{"apparatus_fault": "required dataset data/dev.json missing"}\n' > "$LOG_DIR/verifier_error.json"
  exit 1
fi

# Evaluate participant submission and write {"reward": <number>}
python3 - "$LOG_DIR" <<'PY'
import json, sys
from pathlib import Path
# ... compute finite float reward ...
(Path(sys.argv[1]) / "reward.json").write_text(json.dumps({"reward": 0.0}), encoding="utf-8")
PY

SCORED=1
exit 0
```

### Mandatory Checks
1. Always remove pre-existing `$LOG_DIR/reward.json` before scoring (defeats pre-planted reward files).
2. `HARBOR_VERIFIER_LOG_DIR` must be read via `${HARBOR_VERIFIER_LOG_DIR:-...}`.
3. Running `tests/test.sh` in an empty directory with `CUDA_VISIBLE_DEVICES=""` MUST exit non-zero and write `verifier_error.json` with a non-empty string `apparatus_fault`, and MUST NOT create `reward.json`.
4. `solution/solve.sh` MUST NEVER reference `logs/verifier` or `reward.json`.

## 2. Dockerfile Red Lines
- Final `FROM` image MUST use glibc >= 2.28 (`python:3.11-slim`, `ubuntu:22.04`, `debian:bookworm`, `nvidia/cuda:*`).
- NEVER use `alpine`, `distroless`, or `busybox` as the final stage (HFM runtime overlay requires glibc + `bash` + `useradd` + `git`).
- Do not rely on `USER` in the final stage; the HFM wrapper runs setup as root and drops to uid `10001`. Ensure `/app` is readable/writable by uid `10001` (`chmod -R a+rX /app && chmod 0777 /app`).

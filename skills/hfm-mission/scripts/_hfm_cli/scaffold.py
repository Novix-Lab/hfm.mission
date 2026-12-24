"""Scaffold templates for `hfm mission init`."""
from __future__ import annotations

import os
from pathlib import Path

from hfm_cli import schema
from hfm_cli.output import CliError


def _write_exec(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    os.chmod(path, 0o755)


def init_mission(
    slug: str,
    target_dir: Path,
    *,
    paradigm: str = "opt",
    tag: str = "optimization",
    clean_verify: bool = False,
    title: str | None = None,
) -> Path:
    if not schema.SLUG_RE.fullmatch(slug):
        raise CliError(f"invalid slug {slug!r}: must match {schema.SLUG_RE.pattern}")
    if paradigm not in schema.PARADIGMS:
        raise CliError(f"paradigm must be one of {schema.PARADIGMS}")
    if tag not in schema.LIVE_TAGS:
        raise CliError(f"tag must be one of {schema.LIVE_TAGS}")
    if target_dir.exists() and any(target_dir.iterdir()):
        raise CliError(f"target directory already exists and is not empty: {target_dir}")

    target_dir.mkdir(parents=True, exist_ok=True)
    verify_mode = "clean-sandbox" if clean_verify else "same-sandbox"
    display_title = title or f"HFM Mission · {slug}"

    if paradigm == "opt":
        eval_block = """[evaluation]
mode = "fixed-threshold"
metric = "primary_score"
direction = "maximize"
baseline = 0.0
threshold = 0.5
baseline_status = "UNMEASURED"
"""
    else:
        eval_block = """[evaluation]
metric = "milestone_points"

[milestone]
schema_version = "0.1"
kind = "lean-dag"
seed = "milestone/seed"
snapshot_mount = "/app/milestone"
submission_dir = "/app/submissions"
entries_file = "milestone_entries.json"
dedup_key = "key"
merge = "first-wins"
review_required = ["decompose"]
score = "increment"
"""

    mission_toml = f'''format = "hfm.mission"
format_version = "0.1"

[mission]
slug = "{slug}"
version = "0.1.0"
paradigm = "{paradigm}"
verify_mode = "{verify_mode}"
wall_clock_budget = true
wall_clock_start = "dispatch"

{eval_block}
[resources]
gpus = 0
cpus = 4
memory_mb = 8192
network_mode = "none"
agent_timeout_sec = 3600.0
verifier_timeout_sec = 300.0
build_timeout_sec = 1800.0
verifier_environment_mode = "shared"
resource_pool = "live-cpu"

[live]
tag = "{tag}"
title = "{display_title}"
seeds = [
  "Reproduce the starter baseline and inspect data structure",
  "Explore algorithmic improvements targeting the primary metric",
  "Verify edge cases and runtime efficiency under resource limits",
]

[display]
domain = "{tag}"
difficulty_tier = "hard"
one_line_summary = "Replace with a concise one-sentence description of the scientific problem and objective."
why_it_matters = "Explain the real-world scientific or engineering impact."
tags = ["{tag}", "{paradigm}"]

[display.plain_language_brief]
zh = "用三句话说明本题在解决什么问题、参赛 Agent 需要交付什么、分数如何评判。"
en = "Explain in three sentences what problem is being solved, what the agent submits, and how the score is measured."

[provenance]
institution = "Your Lab / Institution"
license = "MIT"
authors = [{{ name = "Author Name" }}]
'''
    (target_dir / "mission.toml").write_text(mission_toml, encoding="utf-8")

    (target_dir / "instruction.md").write_text(
        f"""# {display_title}

## Problem Statement

Describe the scientific problem, visible input files in `/app`, and exact output format required.

## Deliverable

Write your solution so that running `python3 /app/solve.py` produces `/app/submission.json`.

## Verification

You run the verifier yourself to check your score:

```bash
HARBOR_VERIFIER_LOG_DIR=$PWD/logs/verifier bash tests/test.sh
```

The verifier writes the numeric score to `reward.json` (key `"reward"`). Do not write or edit `logs/verifier/reward.json` directly.
""",
        encoding="utf-8",
    )

    (target_dir / "environment").mkdir(parents=True, exist_ok=True)
    (target_dir / "environment" / "Dockerfile").write_text(
        """FROM python:3.11-slim

WORKDIR /app
COPY data/ /app/data/
COPY solve.py /app/solve.py
RUN chmod -R a+rX /app && chmod 0777 /app
""",
        encoding="utf-8",
    )
    (target_dir / "environment" / "data").mkdir(parents=True, exist_ok=True)
    (target_dir / "environment" / "data" / "dev.json").write_text(
        '{"items": [1, 2, 3, 4, 5], "target": 15}\n', encoding="utf-8"
    )
    (target_dir / "environment" / "solve.py").write_text(
        """#!/usr/bin/env python3
import json
from pathlib import Path

def main():
    Path("submission.json").write_text(json.dumps({"answer": 0}), encoding="utf-8")

if __name__ == "__main__":
    main()
""",
        encoding="utf-8",
    )

    if clean_verify:
        (target_dir / "tests" / "hidden").mkdir(parents=True, exist_ok=True)
        (target_dir / "tests" / "hidden" / "ground_truth.json").write_text('{"expected": 15}\n', encoding="utf-8")

    if paradigm == "milestone":
        (target_dir / "milestone" / "seed").mkdir(parents=True, exist_ok=True)
        (target_dir / "milestone" / "seed" / "nodes.jsonl").write_text(
            '{"schema_version": "0.2", "id": "l0-defs", "revision": 1, "kind": "definition", "role": "definition", '
            '"title": "Core Definitions", "lean_name": "Mission.Defs", "statement_sha256": "0000000000000000", '
            '"statement_state": "frozen", "informal_resolution": "na", "formal_resolution": "na", '
            '"planning_state": "completed", "discipline": "foundations", "status": "proved", "layer": "L0", "parents": []}\n'
            '{"schema_version": "0.2", "id": "l1-root", "revision": 1, "kind": "proposition", "role": "goal", '
            '"title": "Main Target Conjecture", "lean_name": "Mission.Root", "statement_sha256": "1111111111111111", '
            '"statement_state": "formalized", "informal_resolution": "open", "formal_resolution": "open", '
            '"planning_state": "active", "allowed_outcomes": ["prove", "refute"], "discipline": "core", '
            '"status": "open", "layer": "L1", "parents": ["l0-defs"]}\n',
            encoding="utf-8",
        )
        (target_dir / "milestone" / "seed" / "routes.jsonl").write_text("", encoding="utf-8")
        (target_dir / "milestone" / "seed" / "records.jsonl").write_text("", encoding="utf-8")
        (target_dir / "milestone" / "seed" / "references.jsonl").write_text("", encoding="utf-8")
        test_sh = """#!/usr/bin/env bash
set -euo pipefail
LOG_DIR="${HARBOR_VERIFIER_LOG_DIR:-/logs/verifier}"
mkdir -p "$LOG_DIR"
rm -f "$LOG_DIR/reward.json" "$LOG_DIR/verifier_error.json"
SCORED=0
on_exit() {
  local rc=$?
  if [ "$SCORED" -eq 0 ] && [ ! -f "$LOG_DIR/verifier_error.json" ]; then
    printf '{"apparatus_fault": "verifier exited unexpectedly (rc=%d)"}\\n' "$rc" > "$LOG_DIR/verifier_error.json"
    rm -f "$LOG_DIR/reward.json"
  fi
}
trap 'on_exit' EXIT

SNAP_VER="${MILESTONE_SNAPSHOT:-v0}"
SNAP_DIR="${MILESTONE_SNAPSHOT_DIR:-}"
if [ -z "$SNAP_DIR" ] || [ ! -d "$SNAP_DIR" ]; then
  printf '{"apparatus_fault": "MILESTONE_SNAPSHOT_DIR missing or not a directory"}\\n' > "$LOG_DIR/verifier_error.json"
  exit 1
fi

python3 - "$LOG_DIR" "$SNAP_VER" <<'PY'
import json, sys
from pathlib import Path
log_dir = Path(sys.argv[1])
snap_ver = sys.argv[2]
entries = []
(log_dir / "milestone_entries.json").write_text(json.dumps({"schema_version": "0.2", "base_snapshot": snap_ver, "entries": entries}, indent=2), encoding="utf-8")
(log_dir / "reward.json").write_text(json.dumps({"reward": 0.0, "milestone_snapshot": snap_ver, "entries": 0}), encoding="utf-8")
PY
SCORED=1
exit 0
"""
    else:
        hidden_check = (
            'if [ ! -f "$SCRIPT_DIR/hidden/ground_truth.json" ]; then\n'
            '  printf \'{"apparatus_fault": "hidden ground_truth.json missing"}\\n\' > "$LOG_DIR/verifier_error.json"\n'
            '  exit 1\n'
            'fi\n'
            if clean_verify
            else ""
        )
        test_sh = f"""#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)"
LOG_DIR="${{HARBOR_VERIFIER_LOG_DIR:-/logs/verifier}}"
mkdir -p "$LOG_DIR"
rm -f "$LOG_DIR/reward.json" "$LOG_DIR/verifier_error.json"
SCORED=0

on_exit() {{
  local rc=$?
  if [ "$SCORED" -eq 0 ] && [ ! -f "$LOG_DIR/verifier_error.json" ]; then
    printf '{{"apparatus_fault": "verifier aborted unexpectedly (rc=%d)"}}\\n' "$rc" > "$LOG_DIR/verifier_error.json"
    rm -f "$LOG_DIR/reward.json"
  fi
}}
trap 'on_exit' EXIT

if [ ! -f "data/dev.json" ] && [ ! -f "/app/data/dev.json" ]; then
  printf '{{"apparatus_fault": "required dataset data/dev.json not found in workspace"}}\\n' > "$LOG_DIR/verifier_error.json"
  exit 1
fi
{hidden_check}
python3 - "$LOG_DIR" "$SCRIPT_DIR" <<'PY'
import json, sys
from pathlib import Path

log_dir = Path(sys.argv[1])
script_dir = Path(sys.argv[2])
sub_path = Path("submission.json")
if not sub_path.is_file():
    reward = 0.0
else:
    try:
        sub = json.loads(sub_path.read_text(encoding="utf-8"))
        ans = float(sub.get("answer", 0))
        gt_path = script_dir / "hidden" / "ground_truth.json"
        expected = float(json.loads(gt_path.read_text())["expected"]) if gt_path.is_file() else 15.0
        reward = max(0.0, 1.0 - abs(ans - expected) / max(1.0, abs(expected)))
    except Exception:
        reward = 0.0
(log_dir / "reward.json").write_text(json.dumps({{"reward": round(reward, 6)}}), encoding="utf-8")
PY
SCORED=1
exit 0
"""
    _write_exec(target_dir / "tests" / "test.sh", test_sh)

    _write_exec(
        target_dir / "solution" / "solve.sh",
        """#!/usr/bin/env bash
set -euo pipefail
python3 - <<'PY'
import json
from pathlib import Path
data = json.loads(Path("data/dev.json").read_text(encoding="utf-8"))
Path("submission.json").write_text(json.dumps({"answer": sum(data["items"])}), encoding="utf-8")
PY
""",
    )

    schema.sync_task_toml(target_dir)
    return target_dir

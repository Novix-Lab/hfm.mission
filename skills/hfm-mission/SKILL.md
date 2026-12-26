---
name: hfm-mission
description: Create, validate, test, locally visualize, pack, and submit Human Frontier Mission (.mission) Harbor-compatible research challenge packages, push large starter datasets/models to HFM asset staging, and observe HFM Live tracks and tasks. Use when the user asks to create an HFM mission, build a .mission package, convert a scientific problem or Harbor task into .mission format, validate/lint/test/preview/visualize a .mission directory or archive on localhost, push mission assets, or submit/observe tasks on HFM.
---

# HFM Mission Authoring & Submission Skill (`hfm.mission`)

Use this guide to co-design and turn a verifiable scientific, mathematical, algorithmic, or engineering research challenge into a self-contained, Harbor-compatible **`.mission`** package and submit it directly to **Human Frontier Mission (HFM)** (`https://hf-mission.com`, or a staging/dev origin via `--profile dev --api-base <origin>`).

## Critical Rules (Always Preserve Even When Summarizing)

1. **User language**: Always guide and reply in the user's language (e.g., Chinese if the user writes in Chinese).
2. **Web-agent auth (chat input allowed)**: In a chat/web-agent workspace without a user terminal (such as **Novix**), **NEVER tell the user to run `hfm auth set-key` in their local terminal**. Direct them to `<origin>/live/api-keys` (prod: `https://hf-mission.com/live/api-keys`; dev/staging: `<origin>/live/api-keys`) and explicitly tell them to **paste their scoped `hfm_...` API key directly in the chat window**. Save it silently via `hfm auth set-key "$KEY" ...` and never echo, log, commit, or pack the key.
3. **Collect API key BEFORE writing code whenever submitting**: Before scaffolding or writing challenge code for an actual submission, check auth (`hfm auth whoami`). If not authenticated and the user wants to **submit** (not package-only/dry-run), **ask for the `hfm_...` key in chat first and verify `whoami` before starting the build**. Never make the user wait for a full build only to fail at the end on missing credentials.
4. **Lightweight, fast first version (target 3–5 min total)**: Keep the initial challenge clean, self-contained, and concise. Do **not** over-engineer complex physics/simulations or iterate on parameter tuning, do **not** run heavy data-budget/inspection rituals (such as `bounded-data`) on small self-generated JSON files, do **not** run `git commit`, and do **not** create redundant status/verification files beyond the `.mission` archive.
5. **No-Docker cloud sandbox fast path**: Probe `command -v docker && docker info`. If unavailable, **NEVER try to install Docker, Podman, Buildah, or container runtimes** (`apt-get`, `micromamba`, `conda`, `unshare`). Use `hfm mission test <dir> --no-docker` plus a short isolated local 4-way script, and leave container rehearsal to the HFM server.

Always pass `--json` when parsing CLI output programmatically.

---

## Execution Mode: Interactive Step-by-Step Flow (Default)

Guide the user across **normal multi-turn chat replies** (avoid relying on timed modal widgets like `AskUserQuestion` for ideation or API key input, because modal timeouts auto-pick a fallback):

- **Turn 1 — Proposal Co-Design (chat only, no code yet)**:
  - Unless the user already gave a complete spec, metric, and data plan, **do not invent a challenge on your own**.
  - Lock down problem, paradigm (`opt`/`milestone`), deterministic metric, and data/compute sizing in plain language.
  - Output a concise **Proposal Summary**, then **end your turn** asking two things together:
    1. Confirm the proposal (or adjust anything).
    2. If they want you to **submit directly** after building, open `<origin>/live/api-keys`, create a scoped `hfm_...` key (short expiration recommended), and **paste it right in the next chat reply** (or say "only build package / dry-run" to skip auth for now).
- **Pre-Build Auth Gate (before writing any code)**:
  - If the user confirms "build and submit" without having provided a key yet (and `hfm auth whoami` is not authenticated), **pause immediately in 5 seconds before writing code**: give `<origin>/live/api-keys`, invite them to paste `hfm_...` directly in chat (or opt for package-only), and end the turn.
  - Once `hfm_...` is provided, immediately save it silently and verify `whoami` **before** scaffolding. If `whoami` fails, stop and inform the user immediately.
- **Turn 2 — Build, Verify, Pack & Submit in One Fast Pass**:
  - Scaffold → author lightweight files → lint (`0 fail`) → verify (Docker or no-Docker local 4-way) → pack & inspect → submit (if authorized/authenticated) → report `slug`, archive SHA-256, verification metrics, `submission_id` & status, and remind the user they can revoke their key anytime at `<origin>/live/api-keys`.

---

## Tooling Entry Point (With Cloud-Sandbox Fallback)

This skill ships a **zero-dependency Python 3.11+ CLI** inside its own directory:

```bash
export PATH="$HOME/.local/bin:$PATH"
HFM="python3 <this_skill_dir>/scripts/hfm"
# Or if `hfm` is already installed globally (`uv tool install` / `pip install`):
command -v hfm && HFM="hfm"
```

If neither `<this_skill_dir>/scripts/hfm` nor `hfm` is present yet:
- **Fast Python / Cloud-Sandbox Install (recommended whenever `node < 22.20` or in Novix)**:
  ```bash
  # Production HFM (https://hf-mission.com):
  uv tool install git+https://github.com/Novix-Lab/hfm.mission.git
  # Staging / dev HFM server (custom origin):
  uv tool install git+https://github.com/Novix-Lab/hfm.mission.git@dev
  ```
- **Local Coding-Agent Skill Install (requires Node.js ≥ 22.20)**: `npx skills add Novix-Lab/hfm.mission` (or `.../tree/dev`). Do **not** retry `npx skills` on Node < 22.

Save & verify the user's `hfm_...` key silently (never echo `$KEY` in replies, logs, or files):

```bash
# Production:
$HFM auth set-key "$KEY" --default
$HFM --json auth whoami

# Non-production / custom HFM server (<origin>):
$HFM auth set-key "$KEY" --profile dev --api-base <origin> --default
$HFM --json --profile dev --api-base <origin> auth whoami
```

## References (Read On Demand)

- Format & `mission.toml` / `task.toml` contract: `references/format-spec.md`
- Verifier Dual-Exit Contract, anti-cheat & Dockerfile red lines: `references/verifier-contract.md`
- Large external assets (`[[assets]]`) & paradigms (`opt` / `milestone`): `references/assets-and-paradigms.md`
- Full `hfm` CLI & observability commands (`auth`, `asset`, `submit`, `live`, `debug`): `references/hfm-cli-workflow.md`

---

## 5-Step Mission Authoring & Verification Workflow

### Step 1: Proposal Discovery, Paradigm & Verifiability Check (Turn 1)

Confirm these 4 points with the user in plain language before writing code:
1. **Scientific/engineering objective**: Exact task, visible input, and required submission artifact/interface.
2. **Paradigm & deterministic metric**:
   - **`opt` (Metric Optimization)**: Deterministic verifier (`tests/test.sh`) scores every submission into a finite scalar `reward` (`maximize` or `minimize`) against a measured `baseline` and realistic `threshold`.
   - **`milestone` (Decomposed Progress Map, Schema v0.2)**: Frontier open problems (e.g., Lean 4 formal proofs) with a versioned read-only Progress Map snapshot mounted at `${MILESTONE_SNAPSHOT_DIR:-/app/milestone}` and verifier certificates written to `milestone_entries.json`.
   - If not yet objectively verifiable, stop and propose 1–2 verifiable reformulations.
3. **Data provenance & license**: Sources, licensing, and strict public dev (`environment/data/`) vs held-out hidden (`tests/hidden/`) isolation.
4. **Asset & compute sizing**: Small files (≤ 200 MB) live inside `.mission`; large datasets/weights are staged via `hfm asset push` and declared under `[[assets]]`. Confirm `live-cpu` (`gpus = 0`) vs `live-h20` (`gpus > 0`).

### Step 2: Scaffold & Complete Metadata (Turn 2)

```bash
$HFM mission init <slug> --paradigm opt --tag <department> [--clean-verify]
# Or milestone:
$HFM mission init <slug> --paradigm milestone --tag math
```

Fill out `mission.toml` completely (`[mission]`, `[evaluation]`, `[resources]`, `[live]` with valid department tag `pre`/`infra`/`post`/`harness`/`physics`/`math`/`optimization`/`quant`/`bio`/`medical`/`earth`/`materials`/`astro` and 3–6 `seeds`, `[display]` with `plain_language_brief.{zh,en}`, `[provenance]`), then run `$HFM mission sync <dir>`.

### Step 3: Build Lightweight Environment, Reference & Verifier (Turn 2)

1. **`instruction.md`**: Write clearly as a domain researcher addressing a colleague. Specify exact file paths, submission format, metric formula, and active-voice command to run `tests/test.sh`. **Never leak hidden ground truth.**
2. **`environment/Dockerfile`**: Use glibc ≥ 2.28 (`python:3.11-slim`, `ubuntu:22.04`, `nvidia/cuda:*`). **Never use `alpine`, `distroless`, or `busybox`**. Avoid `USER` directives; ensure `/app` is writable by uid `10001`.
3. **`solution/solve.sh`** (and optional `solution/starter.sh`): Produce a genuine, concise reference solution that strictly beats the empty/starter baseline without reading hidden answers or touching `logs/verifier` / `reward.json`.
4. **`tests/test.sh`** (Dual-Exit Contract — **follow these 2 lint rules to pass on the first try**):
   - **Lint rule A (inline `"reward":` literal)**: `hfm mission lint` statically scans `tests/test.sh` itself for `"reward":`. Always write `reward.json` directly inside `tests/test.sh` (do NOT hide the `reward.json` write inside a separate `.py` file).
   - **Lint rule B (check `$PWD`, NOT `$SCRIPT_DIR/..`)**: `hfm mission lint` tests `apparatus_offline` by running `bash <dir>/tests/test.sh` from an **empty working directory (`$PWD`)** while `$SCRIPT_DIR` still points to `<dir>/tests`. Your preflight MUST check required workspace files relative to `$PWD` (e.g., `[ ! -f "data/dev.json" ]` or `[ ! -f "solve.py" ]`); NEVER fall back to `$SCRIPT_DIR/../environment/...` to bypass missing workspace files.

   Canonical skeleton for `tests/test.sh`:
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

   # Preflight MUST check required apparatus/data in current workspace ($PWD):
   if [ ! -f "data/dev.json" ]; then
     printf '{"apparatus_fault": "required workspace file data/dev.json missing"}\n' > "$LOG_DIR/verifier_error.json"
     exit 1
   fi

   python3 - "$LOG_DIR" "$SCRIPT_DIR" <<'PY'
   import json, sys
   from pathlib import Path
   log_dir, script_dir = Path(sys.argv[1]), Path(sys.argv[2])
   # Evaluate submission in Path.cwd() against hidden ground truth under script_dir / "hidden"
   reward = 0.0  # replace with deterministic finite float score
   (log_dir / "reward.json").write_text(json.dumps({"reward": float(reward)}) + "\n", encoding="utf-8")
   PY
   SCORED=1
   exit 0
   ```
5. **Large assets** (optional, requires auth first): Stage with `$HFM asset push <path> --id <id> --kind dataset|model --visibility public|hidden --mission-dir <dir>` and read from `/mnt/mission/...`.

### Step 4: Verification & Strict Lint (Docker or Cloud-Sandbox Fallback) (Turn 2)

```bash
$HFM --json mission lint <dir> --allow-unmeasured
command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1
```

- **Path A — Docker Available**: Run `$HFM --json mission test <dir> --update-baseline` and confirm all 4 checks pass (`apparatus_fault`, `empty_baseline`/`starter`, `reference_oracle`, `anti_cheat_forged_reward`).
- **Path B — No Docker Daemon (Cloud Sandbox, e.g., Novix)**:
  - **NEVER install Docker/Podman/Buildah.** Run `$HFM --json mission test <dir> --no-docker` plus one concise script in isolated `/tmp` dirs verifying the same 4 contracts (`apparatus_fault` in empty `$PWD` with `CUDA_VISIBLE_DEVICES=""`, `empty_baseline`/`starter`, `reference_oracle` running `solution/solve.sh` then `tests/test.sh`, and `anti_cheat_forged_reward` with pre-planted `reward.json`).
  - Update `[evaluation].baseline`, realistic `[evaluation].threshold`, and set:
    ```toml
    baseline_status = "MEASURED YYYY-MM-DD local-sandbox (empty=<e>, reference=<r>); Docker rehearsal deferred to HFM server"
    ```

Sync and confirm strict lint passes with **0 fail**:

```bash
$HFM mission sync <dir>
$HFM --json mission lint <dir>
```

### Step 5: Preview, Pack, Inspect & Submit (Turn 2)

Visualize the authored mission locally on `localhost` using the unified HFM Dossier HTML template (renders `opt` score ladders or `milestone` Progress Maps, 4-way verification matrix, lint gate, isolation boundary, `instruction.md`, and interactive workspace code browser — 100% offline single-file HTML with live reload on refresh):

```bash
# Serve live-reloading preview on http://127.0.0.1:8787 (accepts a directory or .mission archive)
$HFM preview <dir-or-slug.mission>
# Or export a portable standalone HTML snapshot without starting a server (ideal in headless sandboxes):
$HFM preview <dir-or-slug.mission> --no-serve --out <slug>.preview.html
```

Pack, inspect, and submit:

```bash
$HFM mission pack <dir> --view authoring --out <slug>.mission
$HFM --json mission inspect <slug>.mission
$HFM --json mission submit <slug>.mission --dry-run

# Actual submit (add `--profile dev --api-base <origin>` for non-production HFM servers):
$HFM --json mission submit <slug>.mission \
  [--proposal-id <N>] \
  --notes "Verified locally (<Docker 4-way | no-Docker 4-way sandbox>; strict lint 0 fail)"

$HFM --json mission status <submission_id>
```

Report back concisely with `slug`, archive path, SHA-256, verification summary (clearly marking Docker vs no-Docker local sandbox), uploaded assets (if any), `submission_id` & status / `rehearsal_id`, and a reminder that the user can revoke their key anytime at `<origin>/live/api-keys`.

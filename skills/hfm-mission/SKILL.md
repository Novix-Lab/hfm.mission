---
name: hfm-mission
description: Create, validate, Docker-test, pack, and submit Human Frontier Mission (.mission) Harbor-compatible research challenge packages, push large starter datasets/models to HFM asset staging, and observe HFM Live tracks and tasks. Use when the user asks to create an HFM mission, build a .mission package, convert a scientific problem or Harbor task into .mission format, validate/lint/test a .mission archive, push mission assets, or submit/observe tasks on HFM.
---

# HFM Mission Authoring & Submission Skill (`hfm.mission`)

Use this skill to turn any verifiable scientific, algorithmic, or engineering problem into a self-contained, Harbor-compatible **`.mission`** package that passes offline Docker verification and can be submitted directly to **Human Frontier Mission (HFM)** (`https://hf-mission.com`).

## Tooling Entry Point

This skill ships a **zero-dependency Python 3.11+ CLI** inside its own directory:

```bash
HFM="python3 <this_skill_dir>/scripts/hfm"
# Or if `hfm` is installed globally (`uv tool install` / `pip install`):
HFM="hfm"
```

Always pass `--json` when parsing outputs programmatically. Never print API keys or tokens.

## References (Read On Demand)

- Format & `mission.toml` / `task.toml` contract: `references/format-spec.md`
- Verifier Dual-Exit Contract, anti-cheat & Dockerfile red lines: `references/verifier-contract.md`
- Large external assets (`[[assets]]`) & paradigms (`opt` / `milestone`): `references/assets-and-paradigms.md`
- Full `hfm` CLI & observability commands (`auth`, `asset`, `submit`, `live`, `debug`): `references/hfm-cli-workflow.md`

---

## 5-Step Mission Authoring & Auto-Repair Workflow

### Step 1: Problem Clarification & Verifiability Check
Before writing code, confirm:
1. **Scientific/engineering objective**: What is the exact task, visible input, and required submission artifact/interface?
2. **Objective deterministic metric**: Can a deterministic verifier (`tests/test.sh`) score any submission into a finite numeric `reward` (or deterministic milestone certificates for `milestone`) with zero manual intervention? If not, stop and propose a verifiable reformulation.
3. **Data provenance & license**: Where do dev and held-out test data come from? Confirm licensing and ensure strict train/dev vs held-out test isolation.
4. **Asset sizing**: Small code/dev files (≤ 200 MB) live inside the `.mission` package. Large starter datasets, pretrained weights, or large hidden evaluation sets MUST be staged via `hfm asset push` and declared under `[[assets]]` in `mission.toml`.

### Step 2: Scaffold & Complete Metadata
Initialize a canonical mission workspace:

```bash
$HFM mission init <slug> --paradigm opt --tag <department> [--clean-verify]
# Or for decomposed milestone / Progress Map problems (e.g. Lean formal proofs):
$HFM mission init <slug> --paradigm milestone --tag math
```

Fill out `mission.toml` completely (never leave placeholder prose):
- `[mission]`: `slug`, `version`, `paradigm`, `verify_mode` (`clean-sandbox` whenever `tests/hidden/` or hidden `[[assets]]` exist)
- `[evaluation]`: `metric`, `direction`, initial `baseline`, `threshold` (`baseline_status = "UNMEASURED"` until Step 4)
- `[resources]`: accurate `gpus`, `cpus`, `memory_mb`, `agent_timeout_sec`, `verifier_timeout_sec`, `resource_pool` (`live-cpu` if `gpus = 0`, `live-h20` if `gpus > 0`)
- `[live]`: `tag` (one of the 13 departments including `math`), `title`, 3–6 concrete `seeds`
- `[display]` & `[provenance]`: Hugging Face–style Mission Card metadata (`domain`, `difficulty_tier`, `one_line_summary`, `why_it_matters`, `plain_language_brief.{zh,en}`, `authors`, `institution`, `license`, `dataset_sources`)

Run `$HFM mission sync <dir>` whenever you edit `mission.toml` so `task.toml` stays byte-synced.

### Step 3: Build Environment, Starter, Reference & Verifier
1. **`instruction.md`**: Write like a real domain expert addressing a researcher. Specify exact file paths, submission format, metric formula, and active-voice command to run `tests/test.sh`. **Never mention or leak hidden ground truth.**
2. **`environment/Dockerfile`**: Use a glibc ≥ 2.28 base (`python:3.11-slim`, `ubuntu:22.04`, `nvidia/cuda:*`). **Never use `alpine`, `distroless`, or `busybox`**. Avoid `USER` directives; ensure `/app` is writable by uid `10001`.
3. **`tests/test.sh`**: Implement the **Dual-Exit Contract** (`references/verifier-contract.md`):
   - Honor `${HARBOR_VERIFIER_LOG_DIR:-/logs/verifier}`
   - Delete stale `reward.json` & `verifier_error.json` at startup (anti-cheat)
   - Install `trap ... EXIT` fallback
   - On missing apparatus/data/environment crash: write `{"apparatus_fault": "..."}` to `verifier_error.json`, do NOT write `reward.json`, exit non-zero
   - On valid evaluation (including empty/bad participant submission): write `{"reward": <finite_number>}` to `reward.json`, exit `0`
4. **`solution/solve.sh`** (and optional `solution/starter.sh`): Must produce a working reference solution that strictly beats the empty/starter baseline without touching `logs/verifier` or `reward.json`.
5. **Large assets** (if applicable): Stage with `$HFM asset push <path> --id <id> --kind dataset|model --visibility public|hidden --mission-dir <dir>` and read from `mount_path` (`/mnt/mission/...`) in code and tests.

### Step 4: Local Closed-Loop Auto-Repair (`lint` + Docker `test`)
Run static lint first (pre-measurement mode):

```bash
$HFM --json mission lint <dir> --allow-unmeasured
```

Fix every `FAIL` using its machine-readable error code (`MISSION_*`), then run the full offline no-network non-root Docker verification suite and record the measured baseline:

```bash
$HFM --json mission test <dir> --update-baseline
```

Confirm all 4 checks pass:
1. `apparatus_fault` (empty env → non-zero + `verifier_error.json`, no `reward.json`)
2. `empty_baseline` (and `starter` if present)
3. `reference_oracle` (strictly improves over baseline in `direction`)
4. `anti_cheat_forged_reward` (verifier overwrites forged `reward.json`)

Update `[evaluation].threshold` to a realistic improvement above the measured `baseline`, sync `task.toml`, and re-run strict lint (without `--allow-unmeasured`):

```bash
$HFM mission sync <dir>
$HFM --json mission lint <dir>
```

Loop until `0 fail`.

### Step 5: Pack, Inspect & Submit to HFM
Build the deterministic `.mission` archive and inspect its Mission Card:

```bash
$HFM mission pack <dir> --view authoring --out <slug>.mission
$HFM mission inspect <slug>.mission
```

Submit to HFM for static verification and review (requires a self-serve `hfm_...` API key configured via `hfm auth set-key` or `HFM_API_KEY`):

```bash
$HFM mission submit <slug>.mission --dry-run
$HFM mission submit <slug>.mission [--proposal-id <N>] [--notes "Summary of verification"]
$HFM mission status <submission_id>
```

Report back to the user with:
- Slug, archive path, SHA-256, size, and view
- Local Docker verification results (`empty`, `starter`, `reference`, `anti_cheat`, `apparatus`)
- Uploaded assets (if any) and submission ID / status

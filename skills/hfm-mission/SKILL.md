---
name: hfm-mission
description: Create, validate, test, pack, and submit Human Frontier Mission (.mission) Harbor-compatible research challenge packages, push large starter datasets/models to HFM asset staging, and observe HFM Live tracks and tasks. Use when the user asks to create an HFM mission, build a .mission package, convert a scientific problem or Harbor task into .mission format, validate/lint/test a .mission archive, push mission assets, or submit/observe tasks on HFM.
---

# HFM Mission Authoring & Submission Skill (`hfm.mission`)

Use this guide to co-design and turn a verifiable scientific, mathematical, algorithmic, or engineering research challenge into a self-contained, Harbor-compatible **`.mission`** package and submit it directly to **Human Frontier Mission (HFM)** (`https://hf-mission.com`, or a staging/dev origin passed via `--profile dev --api-base <origin>`).

Always guide and reply to the user in the user's language (for example, Chinese if the user writes in Chinese). Always pass `--json` when parsing CLI output programmatically. Never print, log, or commit API keys or tokens.

---

## Execution Mode: Interactive Step-by-Step Guidance (Default)

When running inside a chat or web-agent workspace (such as **Novix**), guide the user step by step across **normal multi-turn chat replies** instead of running an unattended one-shot pipeline:

- **Turn 1 — Proposal Co-Design (chat only, do not write code yet)**: Unless the user already provided a complete problem specification, metric, and data plan (or explicitly asked to skip confirmation), **do not invent a challenge on your own**. Ask concise questions to lock down the proposal, present a plain-language **Proposal Summary**, and **end your turn** so the user can confirm or refine it in chat.
- **Turn 2 — Author, Verify, Pack & Preview**: After the user confirms the proposal, locate/install `hfm`, build and verify the `.mission` package (using Docker when available, or the **No-Docker Cloud Sandbox Fallback** below), pack and inspect it, and show a human-readable Mission Card + verification summary. If HFM auth is not yet configured, **end your turn cleanly** and guide the user to provide a scoped `hfm_...` key in the next chat reply. **Never spawn retry loops when auth is missing.**
- **Turn 3 — Authenticate & Submit**: Once the user provides the key (or confirms submission with existing auth), silently save the key, verify `whoami`, reuse the existing `.mission` archive to run `hfm mission submit`, and report the `submission_id` and status.

> **Important for chat-window UX**: Use normal turn-ending chat replies to wait for user confirmation or API keys. Do **not** rely on timed modal widgets (such as `AskUserQuestion`) for open-ended proposal ideation or API-key setup, as modal timeouts can auto-select a fallback option while the user is still typing or creating a key in the browser.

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
- **Fast Python / Cloud-Sandbox Install (recommended whenever `node < 22.20` or in headless sandboxes like Novix)**:
  ```bash
  # Production HFM (https://hf-mission.com):
  uv tool install git+https://github.com/Novix-Lab/hfm.mission.git
  # Staging / dev HFM server (custom origin):
  uv tool install git+https://github.com/Novix-Lab/hfm.mission.git@dev
  ```
- **Local Coding-Agent Skill Install (requires Node.js ≥ 22.20)**: `npx skills add Novix-Lab/hfm.mission` (or `.../tree/dev`). Do **not** retry `npx skills` on Node < 22.

## References (Read On Demand)

- Format & `mission.toml` / `task.toml` contract: `references/format-spec.md`
- Verifier Dual-Exit Contract, anti-cheat & Dockerfile red lines: `references/verifier-contract.md`
- Large external assets (`[[assets]]`) & paradigms (`opt` / `milestone`): `references/assets-and-paradigms.md`
- Full `hfm` CLI & observability commands (`auth`, `asset`, `submit`, `live`, `debug`): `references/hfm-cli-workflow.md`

---

## 5-Step Mission Authoring & Verification Workflow

### Step 1: Proposal Discovery, Paradigm & Verifiability Check (Turn 1)

Before scaffolding or writing code, confirm these 4 points with the user in plain language:
1. **Scientific/engineering objective**: What is the exact task, visible input, and required submission artifact/interface?
2. **Paradigm & deterministic metric**:
   - **`opt` (Metric Optimization)**: Deterministic verifier (`tests/test.sh`) scores every submission into a finite scalar `reward` (`maximize` or `minimize`) against a measured `baseline` and realistic `threshold`.
   - **`milestone` (Decomposed Progress Map, Schema v0.2)**: Frontier open problems (e.g., Lean 4 formal proofs) with a versioned read-only Progress Map snapshot mounted at `${MILESTONE_SNAPSHOT_DIR:-/app/milestone}` and verifier certificates written to `milestone_entries.json`.
   - If the idea is not yet objectively verifiable, stop and propose 1–2 verifiable reformulations.
3. **Data provenance & license**: Where do dev and held-out test data come from? Confirm licensing and ensure strict train/dev vs held-out test (`tests/hidden/`) isolation.
4. **Asset & compute sizing**: Small code/dev files (≤ 200 MB) live inside the `.mission` package. Large starter datasets, pretrained weights, or large hidden evaluation sets MUST be staged via `hfm asset push` and declared under `[[assets]]` in `mission.toml`. Confirm CPU (`live-cpu`, `gpus = 0`) vs GPU (`live-h20`, `gpus > 0`).

Output a short **Proposal Summary** (title, slug, department tag, paradigm, metric, data split, verification plan) and wait for the user's go-ahead before Step 2.

### Step 2: Scaffold & Complete Metadata (Turn 2)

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
- `[live]`: `tag` (one of the 13 departments: `pre`, `infra`, `post`, `harness`, `physics`, `math`, `optimization`, `quant`, `bio`, `medical`, `earth`, `materials`, `astro`), `title`, 3–6 concrete `seeds`
- `[display]` & `[provenance]`: Hugging Face–style Mission Card metadata (`domain`, `difficulty_tier`, `one_line_summary`, `why_it_matters`, `plain_language_brief.{zh,en}`, `authors`, `institution`, `license`, `dataset_sources`)

Run `$HFM mission sync <dir>` whenever you edit `mission.toml` so `task.toml` stays byte-synced.

### Step 3: Build Environment, Starter, Reference & Verifier (Turn 2)

1. **`instruction.md`**: Write like a real domain expert addressing a researcher. Specify exact file paths, submission format, metric formula, and active-voice command to run `tests/test.sh`. **Never mention or leak hidden ground truth.**
2. **`environment/Dockerfile`**: Use a glibc ≥ 2.28 base (`python:3.11-slim`, `ubuntu:22.04`, `nvidia/cuda:*`). **Never use `alpine`, `distroless`, or `busybox`**. Avoid `USER` directives; ensure `/app` is writable by uid `10001`.
3. **`tests/test.sh`**: Implement the **Dual-Exit Contract** (`references/verifier-contract.md`):
   - Honor `${HARBOR_VERIFIER_LOG_DIR:-/logs/verifier}`
   - Delete stale `reward.json` & `verifier_error.json` at startup (anti-cheat)
   - Install `trap ... EXIT` fallback
   - On missing apparatus/data/environment crash: write `{"apparatus_fault": "..."}` to `verifier_error.json`, do NOT write `reward.json`, exit non-zero
   - On valid evaluation (including empty/bad participant submission): write `{"reward": <finite_number>}` to `reward.json`, exit `0`
4. **`solution/solve.sh`** (and optional `solution/starter.sh`): Must produce a working reference solution that strictly beats the empty/starter baseline without touching `logs/verifier` or `reward.json`.
5. **Large assets** (if applicable, requires HFM auth first): Stage with `$HFM asset push <path> --id <id> --kind dataset|model --visibility public|hidden --mission-dir <dir>` and read from `mount_path` (`/mnt/mission/...`) in code and tests.

### Step 4: Verification & Strict Lint (Docker or Cloud-Sandbox Fallback) (Turn 2)

Run static lint first (pre-measurement mode):

```bash
$HFM --json mission lint <dir> --allow-unmeasured
```

Fix every `FAIL` using its machine-readable error code (`MISSION_*`), then check whether a runnable Docker daemon exists:

```bash
command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1
```

#### Path A — Docker Available (Local Dev Machine)

Run the full offline no-network non-root Docker verification suite and record the measured baseline:

```bash
$HFM --json mission test <dir> --update-baseline
```

Confirm all 4 checks pass:
1. `apparatus_fault` (empty env → non-zero + `verifier_error.json`, no `reward.json`)
2. `empty_baseline` (and `starter` if present)
3. `reference_oracle` (strictly improves over baseline in `direction`)
4. `anti_cheat_forged_reward` (verifier overwrites forged `reward.json`)

#### Path B — No Docker Daemon (Cloud / Headless Sandbox, e.g., Novix)

- **Hard rule**: Do **NOT** attempt to install Docker, Podman, Buildah, or container runtimes (`apt-get`, `micromamba`, `conda`, `unshare`) in an unprivileged sandbox. Do **not** invoke `hfm mission test` without `--no-docker` when `docker` is missing.
- Run `$HFM --json mission test <dir> --no-docker` (static + offline apparatus check), and execute a **local 4-way verification script** in isolated temporary directories validating the exact same 4 contracts (`apparatus_fault` in an empty dir with `CUDA_VISIBLE_DEVICES=""`, `empty_baseline` / `starter`, `reference_oracle` running `solution/solve.sh` then `tests/test.sh`, and `anti_cheat_forged_reward` with pre-planted `reward.json`).
- Update `[evaluation].baseline`, realistic `[evaluation].threshold`, and set:
  ```toml
  baseline_status = "MEASURED YYYY-MM-DD local-sandbox (empty=<e>, reference=<r>); Docker rehearsal deferred to HFM server"
  ```
- Explicitly disclose to the user and in `--notes` on submission that local Docker was unavailable and full container build/rehearsal will run server-side on HFM.

#### Final Sync & Strict Lint (Both Paths)

```bash
$HFM mission sync <dir>
$HFM --json mission lint <dir>
```

Loop until `0 fail`.

### Step 5: Pack, Preview, Authenticate & Submit (Turn 2 → Turn 3)

Build the deterministic `.mission` archive and inspect its Mission Card:

```bash
$HFM mission pack <dir> --view authoring --out <slug>.mission
$HFM --json mission inspect <slug>.mission
$HFM --json mission submit <slug>.mission --dry-run
```

Check whether authentication for the target HFM server is already configured:

```bash
# Default prod (https://hf-mission.com):
$HFM --json auth whoami

# Non-production / custom HFM server (<origin>, e.g., http://43.106.79.172):
$HFM --json --profile dev --api-base <origin> auth whoami
```

If `whoami` is not authenticated yet, **do not fail or loop**. Present the packed `.mission` summary to the user and end your turn with clear instructions:
- **In a chat-only / web-agent workspace (e.g., Novix, where the user has no terminal)**:
  1. Direct the user to open `<origin>/live/api-keys` (prod: `https://hf-mission.com/live/api-keys`; staging/dev: `<origin>/live/api-keys`), sign in, and create a personal scoped `hfm_...` API key (short expiration recommended).
  2. Explicitly tell the user they can **paste the `hfm_...` key directly in the next chat reply** to complete submission (and can revoke it anytime at `<origin>/live/api-keys` afterward).
  3. When the user replies with `hfm_...`, save it immediately without echoing it (`$HFM auth set-key "$KEY" [--profile dev --api-base <origin>] --default`).
  4. **Secret hygiene**: Never echo the key in replies, progress notes, JSON reports, or workspace files, and never pack credentials into `.mission`.
- **In a local coding agent (user has terminal access)**: Ask the user to run `hfm auth set-key hfm_your_key_here [--profile dev --api-base <origin>] --default` in their terminal and reply once ready.

#### Final Submission (Turn 3)

Reuse the verified `.mission` archive (do not recreate the challenge unless the user asks for edits):

```bash
# Add `--profile dev --api-base <origin>` for non-production HFM servers
$HFM --json mission submit <slug>.mission \
  [--proposal-id <N>] \
  --notes "Verified locally (<Docker 4-way | no-Docker 4-way sandbox>; strict lint 0 fail)"

$HFM --json mission status <submission_id>
```

Report back to the user with:
- Slug, archive path, SHA-256, size, and verification summary (clearly marking Docker vs no-Docker local sandbox)
- Uploaded assets (if any), `submission_id`, status / `rehearsal_id`, and a reminder that they can revoke or manage their key anytime at `<origin>/live/api-keys`.

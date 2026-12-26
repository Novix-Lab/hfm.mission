<p align="center">
  <a href="https://hf-mission.com">
    <img src="assets/hfm-banner.svg?v=2" alt="Human Frontier Mission — hfm.mission" width="100%" />
  </a>
</p>

<p align="center">
  <a href="spec/mission-spec-v0.1.md"><img src="https://img.shields.io/badge/spec-v0.1-9AC554?style=flat-square&labelColor=111314" alt="Spec v0.1" /></a>
  <a href="spec/mission-spec-v0.1.md"><img src="https://img.shields.io/badge/harbor-compatible-F2F3EB?style=flat-square&labelColor=111314" alt="Harbor-compatible" /></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-F2F3EB?style=flat-square&labelColor=111314" alt="Python 3.11+" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-F2F3EB?style=flat-square&labelColor=111314" alt="MIT License" /></a>
</p>

<p align="center">
  <a href="https://hf-mission.com"><strong>Platform</strong></a> ·
  <a href="spec/mission-spec-v0.1.md">Format Spec</a> ·
  <a href="skills/hfm-mission/SKILL.md">Agent Skill</a> ·
  <a href="spec/schemas/">JSON Schemas</a> ·
  <a href="examples/">Examples</a>
</p>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

---

## Overview

A **`.mission`** archive packages a verifiable scientific, mathematical, or engineering research challenge into a deterministic, Harbor-compatible container bundle (`mission.toml` + synced `task.toml`, environment, deterministic verifier, and optional reference solution).

- **Deterministic & Harbor-compatible** — Reproducible gzipped tar (`mtime=0`, lexicographic order, `mission.manifest.json` first with SHA-256 digests) that runs directly with upstream `harbor run`.
- **Offline 4-way Docker verification** — No-network, non-root checks validate apparatus faults (Dual-Exit Contract), empty/starter baseline, reference oracle improvement, and anti-cheat forged-reward resistance before submission.
- **Two research paradigms** — Scalar metric optimization (`opt`, including noise-aware problems) and decomposed Progress Map verifiers (`milestone`, Schema v0.2) for open frontier problems.
- **Unified local HTML visualizer (`hfm preview`)** — Instantly inspect any authored mission directory or `.mission` archive on `http://127.0.0.1:8787` (or export standalone offline HTML) with score ladders, interactive Progress Map swimlanes, 4-way verification gates, isolation boundaries, and a workspace code browser.
- **Native Agent Skill & CLI** — Works out of the box with Claude Code, Codex, Cursor, Antigravity, and other coding agents via `npx skills`, or standalone via `uv` / `pip`.

---

## Install

### Option 1: Agent Skill (Recommended for Coding Agents)

```bash
npx skills add Novix-Lab/hfm.mission
```

Installs two slash-command skills with a self-contained `hfm` CLI bundled inside — ready to use with no extra setup:
- [`/hfm-mission`](skills/hfm-mission/SKILL.md) — end-to-end authoring, verification, packing, and submission
- [`/hfm-preview`](skills/hfm-preview/SKILL.md) — one-shot local HTML visualizer on `localhost` (or standalone HTML export)

### Option 2: Standalone `hfm` CLI

```bash
uv tool install git+https://github.com/Novix-Lab/hfm.mission.git
# or from a local clone:
uv tool install .
```

Requires **Python 3.11+** and **Docker** (for offline `hfm mission test`).

---

## Quickstart

```bash
# 1. Configure your personal HFM API key (create one at https://hf-mission.com/live/api-keys)
hfm auth set-key hfm_your_key_here --default
hfm auth whoami

# 2. Scaffold a new mission (paradigm: opt | milestone)
hfm mission init my-problem --paradigm opt --tag optimization

# 3. (Optional) Stage large datasets or model weights (>200 MB) to HFM asset staging
hfm asset push ./data/dev --id dev-data --kind dataset --visibility public --mission-dir ./my-problem

# 4. Run offline no-network non-root Docker 4-way verification & measure baseline
hfm mission test ./my-problem --update-baseline

# 5. Visualize locally on localhost (HTML dossier), lint strictly, pack, and inspect
hfm preview ./my-problem
hfm mission lint ./my-problem
hfm mission pack ./my-problem --view authoring --out my-problem.mission
hfm mission inspect my-problem.mission

# 6. Submit to HFM and track review status
hfm mission submit my-problem.mission
hfm mission status <submission_id>
```

> Pass `--json` to any command for machine-readable output. Use `--profile <name>` (with `hfm auth profiles`) to manage multiple HFM endpoints.

---

## Package Structure

```text
<slug>.mission
└── <slug>/
    ├── mission.manifest.json    # First entry: format version, view, SHA-256 manifest, local test evidence
    ├── mission.toml             # Authoritative HFM manifest (paradigm, evaluation, resources, display, [[assets]])
    ├── task.toml                # Auto-synced upstream Harbor task config (`hfm mission sync`)
    ├── instruction.md           # Participant-facing problem statement (never leaks hidden test data)
    ├── environment/
    │   └── Dockerfile           # glibc >= 2.28 runtime (no alpine/distroless/busybox; avoid USER)
    ├── tests/
    │   ├── test.sh              # Deterministic verifier implementing the Dual-Exit Contract
    │   └── hidden/              # [authoring view only] Held-out ground truth (sealed server-side)
    ├── solution/
    │   ├── solve.sh             # [authoring view only] Reference oracle solution
    │   └── starter.sh           # [optional, authoring view only] Baseline starter script
    └── milestone/
        └── seed/                # [milestone paradigm only] Initial Progress Map JSONL snapshot
```

### Package Views

| View | Purpose | Organizer Material (`solution/`, `tests/hidden/`) |
| --- | --- | --- |
| `authoring` | Local testing & trusted submission to HFM | Included locally; stripped and sealed server-side before participant runs |
| `sealed` | Direct participant-safe execution | Excluded; carries encrypted `tests/hidden.enc` + `tests/heldout.json` when needed |
| `public` | Public Mission Card download & reproduction | Excluded completely (participant-visible files only) |

---

## Supported Paradigms

| Paradigm | Best For | Verifier Output |
| --- | --- | --- |
| `opt` | Algorithmic, ML, scientific & systems optimization with a numeric objective | `reward.json` (`{"reward": <finite number>}`) against measured `baseline` & `threshold` |
| `milestone` | Frontier open problems decomposed into verifiable subgoals (e.g. Lean 4 proofs) | `milestone_entries.json` against read-only `MILESTONE_SNAPSHOT_DIR` (Progress Map v0.2) |

See [spec/mission-spec-v0.1.md](spec/mission-spec-v0.1.md) for the complete container, Dual-Exit Verifier, Dockerfile, and `[[assets]]` specification.

---

## CLI Reference

| Command | Description |
| --- | --- |
| `hfm auth` | `set-key`, `login`, `whoami`, `create-key`, `list-keys`, `revoke-key`, `profiles` |
| `hfm mission` | `init`, `sync`, `lint`, `test`, `pack`, `inspect`, `preview`, `submit`, `status`, `list` |
| `hfm preview <target>` | Launch unified local HTML visualizer on `localhost` (or `--no-serve --out` standalone HTML) |
| `hfm asset` | `push`, `list`, `delete` large content-addressed datasets and model weights |
| `hfm live` | `list`, `overview`, `board`, `tasks`, `experiments`, `trees`, `milestone` |
| `hfm watch <task_id>` | Stream live phase and status updates until task completion |
| `hfm result <task_id>` | Fetch final task score, clean-verify status, and built image digest |
| `hfm debug` | `ls`, `read`, `traj`, `artifacts`, `build-logs`, `task` |

Full CLI workflow and examples: [`skills/hfm-mission/references/hfm-cli-workflow.md`](skills/hfm-mission/references/hfm-cli-workflow.md).

---

## Examples

Two runnable reference missions are included and tested:

| Example | Paradigm | Verify Mode | Description |
| --- | --- | --- | --- |
| [`examples/optimization-cpu`](examples/optimization-cpu/) | `opt` | `same-sandbox` | Weighted bin-packing optimization on CPU with starter & oracle solutions |
| [`examples/clean-verify-sealed`](examples/clean-verify-sealed/) | `opt` | `clean-sandbox` | Regression challenge with held-out `tests/hidden/` ground truth |

Run strict lint and offline Docker 4-way verification on either example:

```bash
hfm mission lint examples/optimization-cpu
hfm mission test examples/optimization-cpu
hfm preview examples/clean-verify-sealed
```

---

## Repository Layout

```text
.
├── assets/                # Brand mark & README banner SVGs
├── spec/                  # .mission v0.1 specification & JSON Schemas (mission, manifest, error codes)
├── src/hfm_cli/           # Unified `hfm` CLI (Python 3.11+)
├── skills/
│   ├── hfm-mission/       # `/hfm-mission` Agent Skill (SKILL.md, references/, bundled CLI)
│   └── hfm-preview/       # `/hfm-preview` Slash Command Skill (localhost HTML visualizer)
├── examples/              # Verified sample missions (opt + clean-sandbox)
├── scripts/               # Skill bundle sync & check tooling
└── tests/                 # End-to-end unit, schema, packer, Docker, and mock-API tests
```

## Development

```bash
# Re-sync bundled skill CLI after modifying src/hfm_cli/
python3 scripts/sync_skill_bundle.py

# Run full test suite (includes offline Docker verification when Docker is available)
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)

---

<p align="center">
  <a href="https://hf-mission.com">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/hfm-mark-dark.svg" />
      <source media="(prefers-color-scheme: light)" srcset="assets/hfm-mark-light.svg" />
      <img src="assets/hfm-mark-light.svg" alt="Human Frontier Mission" width="28" />
    </picture>
  </a>
</p>

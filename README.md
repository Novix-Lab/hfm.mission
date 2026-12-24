# HFM `.mission` — Format Spec, Unified `hfm` CLI & Agent Skill

**`.mission`** is a deterministic, Harbor-compatible task package format for **Human Frontier Mission (HFM)** (`https://hf-mission.com`).

This repository ships:
1. **`.mission` v0.1 Specification & JSON Schemas** (`spec/`)
2. **Unified `hfm` CLI** (`src/hfm_cli/`, pure Python 3.11+ standard library, zero dependencies)
3. **Agent Skill `hfm-mission`** (`skills/hfm-mission/`), installable across Claude Code, Codex, Cursor, Antigravity, and other coding agents via `npx skills`

---

## Install the Agent Skill

```bash
npx skills add Novix-Lab/hfm.mission
```

Once installed, your coding agent can invoke the bundled zero-dependency CLI (`skills/hfm-mission/scripts/hfm`) directly — no extra package installation required.

## Install the Standalone `hfm` CLI

```bash
uv tool install .
# or:
pip install .
```

## Quickstart (Author → Verify Offline → Pack → Submit)

```bash
# 1. Scaffold a new mission (paradigm: opt | milestone)
hfm mission init my-problem --paradigm opt --tag optimization

# 2. (Optional) Stage large datasets or pretrained models to HFM asset staging
hfm asset push ./data/dev --id dev-data --kind dataset --visibility public --mission-dir ./my-problem

# 3. Run offline no-network non-root Docker 4-way verification & measure baseline
hfm mission test ./my-problem --update-baseline

# 4. Run strict lint and build a deterministic .mission package
hfm mission lint ./my-problem
hfm mission pack ./my-problem --view authoring --out my-problem.mission
hfm mission inspect my-problem.mission

# 5. Submit to HFM with your self-serve HFM API key (hfm_...)
hfm auth set-key hfm_your_key_here --default
hfm mission submit my-problem.mission
hfm mission status <submission_id>
```

## Development & Tests

```bash
python3 scripts/sync_skill_bundle.py
python3 -m unittest discover -s tests -v
```

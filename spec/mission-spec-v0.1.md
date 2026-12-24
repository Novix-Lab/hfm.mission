# HFM `.mission` Format Specification (v0.1)

A `.mission` file is a **deterministic, Harbor-compatible task archive** designed for the **Human Frontier Mission (HFM)** platform. Every valid `.mission` archive can be:

1. Validated offline and tested inside a no-network, non-root Docker container via `hfm mission lint` and `hfm mission test`;
2. Extracted and run directly by upstream `harbor run` (100% backward compatible via synced `task.toml`);
3. Uploaded to the HFM platform (`https://hf-mission.com/api/hfm/v1/missions`) for static verification, automated evaluation, and Live Track launch with automatic image builds, content-addressed asset materialization, and Hugging Face–style Mission Card rendering.

---

## 1. Archive Container Contract

- **File extension**: `.mission`
- **Media type**: `application/vnd.hfm.mission+gzip` (magic bytes `1f 8b` — standard gzipped POSIX tar)
- **Determinism**:
  - `gzip` header `mtime = 0`, empty filename
  - `tar` members sorted lexicographically by POSIX path, `uid = 0`, `gid = 0`, `uname = ""`, `gname = ""`, `mtime = 0`
  - Identical source content produces byte-identical `.mission` archives and identical SHA-256 digests (enabling build cache and asset deduplication).
- **Single top-level directory**: Every entry MUST sit under `<slug>/`, matching `^[a-z0-9][a-z0-9-]{1,60}$`.
- **First entry rule**: `<slug>/mission.manifest.json` MUST be the first regular file entry in the archive (allowing O(1) streaming header inspection).
- **Safety rules**:
  - No absolute paths, no `..` segments, no NUL bytes, no Windows drive prefixes.
  - No symlinks, hard links, FIFOs, character devices, or block devices.
  - Excludes `.git/`, `__pycache__/`, `.DS_Store`, `._*`, `.venv/`, `.mission_test_report.json`.

---

## 2. Directory Layout & Package Views

```text
<slug>.mission  (gzipped tar)
└── <slug>/
    ├── mission.manifest.json    # Required (first file): format version, view, file SHA-256 manifest, local test evidence
    ├── mission.toml             # Required: HFM extended manifest (paradigm, live config, display card, provenance, [[assets]])
    ├── task.toml                # Required: Upstream Harbor task config (synced from mission.toml)
    ├── instruction.md           # Required: Participant-facing problem statement (must never leak hidden test data)
    ├── environment/
    │   ├── Dockerfile           # Required for custom runtimes (glibc >= 2.28; no alpine/distroless/busybox; avoid USER)
    │   └── ...                  # Public starter code, dev datasets, helper scripts
    ├── tests/
    │   ├── test.sh              # Required: Deterministic verifier implementing the Dual-Exit Contract
    │   ├── Dockerfile           # Optional: Separate clean-verify container image
    │   ├── hidden/              # [authoring view only] Plaintext held-out test ground truth
    │   ├── hidden.enc           # [sealed view only] Platform-encrypted hidden test bundle
    │   └── heldout.json         # [sealed view only] Frozen SHA-256 manifest for verifier & hidden files
    ├── solution/
    │   ├── solve.sh             # [authoring view only] Oracle / reference solution (must never write logs/verifier)
    │   └── starter.sh           # [optional, authoring view only] Baseline starter script for local verification
    └── milestone/
        └── seed/                # [milestone paradigm only] Initial Progress Map nodes.jsonl and/or records.jsonl
```

### Views (`view`)

| View | Purpose | Allowed Organizer Files |
| --- | --- | --- |
| `authoring` | Local testing & trusted submission to HFM | May contain `solution/`, `tests/hidden/`, `PROVENANCE.json`. When HFM runs an `authoring` submission in `clean-sandbox` mode, the platform strips `solution/` and `tests/hidden/` and seals hidden data server-side before creating any participant sandbox. |
| `sealed` | Direct platform execution (participant-safe) | MUST NOT contain `solution/`, `tests/hidden/`, `organizer/`, `PROVENANCE.json`, or `tests/subsets/*-assessment.json`. If hidden evaluation is used, carries `tests/hidden.enc` + `tests/heldout.json`. |
| `public` | Public Mission Card download / reproduction | Participant-visible files only (no `solution/`, no `tests/hidden*`, no `organizer/`). |

---

## 3. `mission.toml` Schema (Single Source of Truth)

`mission.toml` is the authoritative source of truth. `hfm mission sync` / `hfm mission pack` keeps `task.toml` synchronized so that `task.toml` and `mission.toml` never drift.

### Paradigms (`[mission].paradigm`)

1. **`opt`** (default — scalar optimization): Numeric primary score (`reward`) with `[evaluation]` fields:
   - `metric` (non-empty label), `direction` (`maximize` | `minimize`), `baseline` (number), `threshold` (number, improving on baseline) — or `mode = "noise-aware"` with `noise_margin` and `noise_evidence` — and `baseline_status` (`MEASURED ...`; `UNMEASURED` allowed only in pre-test `--allow-unmeasured` mode).
2. **`milestone`** (Progress Map / decomposed milestone verifier): Cumulative milestone progress map (e.g. formal theorem proofs, factoring certificates) with `[milestone]` table (`schema_version`, `kind`, `seed`, `snapshot_mount`, `submission_dir`, `entries_file`, `dedup_key`, `merge`, `review_required`, `score`) and Schema v0.2 seed files `milestone/seed/{nodes,routes,records,references}.jsonl`. Rendered as **Progress Map / 进度地图** on HFM Live.
   - **Unified Verifier Environment Contract**: Both local `hfm mission test` and HFM Platform inject:
     - `MILESTONE_SNAPSHOT` — snapshot version tag (e.g. `v0`, `v12`)
     - `MILESTONE_SNAPSHOT_DIR` — read-only mounted directory containing the snapshot files (`nodes.jsonl`, `routes.jsonl`, `records.jsonl`, `references.jsonl`, and Lean library)
     - `MILESTONE_SUBMISSION_DIR` — participant submissions directory
     - `MILESTONE_ENTRIES_FILE` — verifier output filename (default `milestone_entries.json`)

### External Large Assets (`[[assets]]`)

Large starter datasets, pretrained model weights, and large (>200 MB) hidden evaluation sets MUST NOT be stuffed inside the `.mission` tarball. Instead, declare them under `[[assets]]`:

```toml
[[assets]]
id = "era5-dev-2020"
kind = "dataset"                                   # dataset | model
visibility = "public"                              # public | hidden
mount_path = "/mnt/mission/datasets/era5-dev-2020" # MUST start with /mnt/mission/
sha256 = "<64-hex>"
size_bytes = 12884901888
extract = true
source = "oss://<hfm-staging-bucket>/cas/sha256/<sha256>/era5-dev-2020.tar.gz"
# local_path = "./.local_assets/era5-dev-2020"     # stripped in sealed/public views
```

- Allowed `source` schemes: `oss://`, `hf://`, `https://`.
- Local `hfm mission test` mounts `local_path` read-only at `mount_path` (`docker run -v <local_path>:<mount_path>:ro`).
- On HFM Platform, an asynchronous sync job materializes `source` into content-addressed read-only storage (isolated from participant sandboxes when `visibility = "hidden"`) and bind-mounts it read-only at the **exact same `mount_path`**.

---

## 4. Verifier Dual-Exit Contract (`tests/test.sh`)

Every `opt` and `milestone` verifier MUST implement two mutually exclusive exits:

1. **Scored exit**: Writes valid JSON `{"reward": <finite number>, ...}` to `${HARBOR_VERIFIER_LOG_DIR:-/logs/verifier}/reward.json` (and optionally `reward.txt`), removes any stale `verifier_error.json`, and exits `0`.
2. **Apparatus fault exit**: On missing input/data/tools/environment crash (anything that is NOT a participant submission mistake), writes `{"apparatus_fault": "<clear reason>"}` to `${HARBOR_VERIFIER_LOG_DIR:-/logs/verifier}/verifier_error.json`, ensures `reward.json` does **NOT** exist, and exits non-zero.
3. **Safety trap**: Installs `trap '...' EXIT` so unexpected crashes never silently exit 0 or leave a partial `reward.json`.
4. **Offline apparatus check**: Running `tests/test.sh` in a completely empty working directory with `CUDA_VISIBLE_DEVICES=""` MUST fail fast (within 60s), exit non-zero, and emit `verifier_error.json` with `apparatus_fault` (never score `0.0`).
5. **Anti-cheat**: `tests/test.sh` must always overwrite any pre-existing `reward.json` before evaluating, must not execute untrusted participant code with access to hidden ground truth in the same UID, and must cleanly score malformed/empty submissions as `0.0` (or worst score) rather than crashing if the workspace apparatus is intact.

---

## 5. Dockerfile Runtime Compatibility Rules

- Final `FROM` stage MUST use a glibc >= 2.28 Linux base (e.g., `ubuntu:22.04`, `debian:bookworm`, `python:3.11-slim`, `nvidia/cuda:*`).
- `alpine`, `distroless`, and `busybox` final bases are **FORBIDDEN** (`MISSION_DOCKER_MUSL_BASE`) because the HFM runtime overlay requires glibc, `bash`, `useradd`, and `git`.
- Avoid `USER` directives in the final stage (warned as `MISSION_DOCKER_USER_DIRECTIVE`): HFM layers the runtime wrapper as root and executes the agent as uid `10001`. Ensure `/app` is writable by uid `10001` (or `chmod 0777` / `chown`).

---

## 6. Live Detail Display Metadata (`[display]` & `[provenance]`)

Aligned with the HFM Live Detail Hugging Face–style Mission Card specification:
- `[live]`: `tag` (one of `pre`, `infra`, `post`, `harness`, `physics`, `math`, `optimization`, `quant`, `bio`, `medical`, `earth`, `materials`, `astro`), `title`, `seeds` (3–6 initial research directions), `constraints`.
- `[display]`: `domain`, `difficulty_tier`, `one_line_summary`, `why_it_matters`, `plain_language_brief` (`zh`, `en`), `tags`, `baselines` (`[{name, score, note}]`).
- `[provenance]`: `authors`, `institution`, `license`, `dataset_sources`, `citation_bibtex`.

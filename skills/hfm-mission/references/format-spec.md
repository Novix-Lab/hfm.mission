# `.mission` Format Reference (v0.1)

## Container & Layout
- Deterministic gzipped POSIX tar (`mtime=0`, sorted paths, uid/gid=0), extension `.mission`.
- Single root directory `<slug>/` (`^[a-z0-9][a-z0-9-]{1,60}$`).
- First file member MUST be `<slug>/mission.manifest.json`.
- Forbidden entries: absolute paths, `..`, NUL bytes, symlinks, hard links, device/FIFO nodes.

## Required Files (`authoring` view)
- `mission.toml` — HFM extended manifest (source of truth)
- `task.toml` — Harbor config (auto-synced by `hfm mission sync`)
- `instruction.md` — Participant-facing instructions
- `environment/Dockerfile` — Runtime environment (glibc >= 2.28)
- `tests/test.sh` — Deterministic verifier
- `solution/solve.sh` — Oracle/reference solution

## Package Views
- `authoring`: Full source for local testing and submission to HFM. Platform strips `solution/` and `tests/hidden/` server-side before creating any participant sandbox.
- `sealed`: Participant-safe runtime package. MUST NOT contain `solution/`, `tests/hidden/`, `organizer/`, `PROVENANCE.json`, or `tests/subsets/*-assessment.json`.
- `public`: Participant-visible files only (for public Mission Card reproduction).

## Supported Live Tags (`[live].tag`)
`pre`, `infra`, `post`, `harness`, `physics`, `math`, `optimization`, `quant`, `bio`, `medical`, `earth`, `materials`, `astro`.

## Canonical Error Codes
- `MISSION_ARCHIVE_UNSAFE_ENTRY` / `MISSION_ARCHIVE_MULTI_ROOT`
- `MISSION_MANIFEST_MISSING` / `MISSION_MANIFEST_ORDER` / `MISSION_MANIFEST_HASH_MISMATCH`
- `MISSION_TOML_MISSING` / `MISSION_TOML_INVALID` / `MISSION_TASK_TOML_MISSING` / `MISSION_TASK_TOML_DRIFT`
- `MISSION_REQUIRED_FILES` / `MISSION_VIEW_LEAKAGE`
- `MISSION_EVAL_UNMEASURED` / `MISSION_EVAL_THRESHOLD`
- `MISSION_VERIFIER_SYNTAX` / `MISSION_VERIFIER_CONTRACT` / `MISSION_VERIFIER_APPARATUS`
- `MISSION_SOLUTION_INVALID`
- `MISSION_DOCKER_MUSL_BASE` / `MISSION_DOCKER_USER_DIRECTIVE`
- `MISSION_ASSET_INVALID` / `MISSION_MILESTONE_INVALID` / `MISSION_INSTRUCTION_STYLE`

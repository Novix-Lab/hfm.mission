"""Static + offline apparatus linter for .mission directories and archives.

Shared validation rules aligned with the HFM platform verifier.
Every CheckResult carries a canonical error code from spec/schemas/error-codes.json so Coding
Agents can self-heal deterministically.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import tarfile
import tempfile
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from hfm_cli import FORMAT_NAME, FORMAT_VERSION
from hfm_cli import schema

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"
APPARATUS_TIMEOUT_S = 60

DOCKERFILE_FROM_RE = re.compile(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", re.I | re.M)
DOCKERFILE_USER_RE = re.compile(r"^\s*USER\s+\S+", re.I | re.M)
MUSL_BASE_RE = re.compile(r"alpine|distroless|busybox", re.I)

LOG_DIR_RE = re.compile(r"\$\{HARBOR_VERIFIER_LOG_DIR:-[^}]+\}")
REWARD_KEY_RE = re.compile(r"""\\?["']reward\\?["']\s*:""")
TRAP_INSTALL_RE = re.compile(r"\btrap\s+(?!-\s)\S.*\bEXIT\b")
EXIT_ZERO_RE = re.compile(r"\bexit\s+0\b")
EXIT_NONZERO_RE = re.compile(r"\bexit\s+[1-9]\d*\b")
PASSIVE_RE = re.compile(r"\b(is|are|will be|gets?)\s+(then\s+|automatically\s+)?(executed|run|invoked)\b", re.I)
HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")

SEALED_FORBIDDEN = ("solution", "organizer", "tests/hidden", "PROVENANCE.json")
PUBLIC_FORBIDDEN = ("solution", "organizer", "tests/hidden", "tests/hidden.enc", "PROVENANCE.json")
FORBIDDEN_GLOBS = ("tests/subsets/*-assessment.json",)


@dataclass(frozen=True)
class CheckResult:
    id: str
    code: str
    status: str
    message: str


def _strip_trailing_comment(line: str) -> str:
    in_single = in_double = False
    prev = " "
    for i, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double and prev.isspace():
            return line[:i].rstrip()
        prev = ch
    return line


def strip_comments(text: str) -> list[str]:
    out: list[str] = []
    for raw in text.splitlines():
        line = _strip_trailing_comment(raw.rstrip())
        if line.strip():
            out.append(line)
    return out


def shell_code_lines(text: str) -> list[str]:
    out: list[str] = []
    terminator: str | None = None
    for raw in text.splitlines():
        if terminator is not None:
            if raw.strip() == terminator:
                terminator = None
            continue
        line = _strip_trailing_comment(raw.rstrip())
        if not line.strip():
            continue
        out.append(line)
        m = HEREDOC_RE.search(line)
        if m:
            terminator = m.group(2)
    return out


def _bash_syntax(path: Path) -> str | None:
    proc = subprocess.run(["bash", "-n", str(path)], capture_output=True, text=True, check=False)
    return None if proc.returncode == 0 else (proc.stderr.strip() or f"bash -n exit {proc.returncode}")


def check_dockerfile(task_dir: Path) -> list[CheckResult]:
    path = task_dir / "environment" / "Dockerfile"
    if not path.is_file():
        return [
            CheckResult("dockerfile.present", "MISSION_REQUIRED_FILES", WARN,
                        "environment/Dockerfile absent (platform default runtime image will be used)"),
        ]
    text = path.read_text(encoding="utf-8", errors="replace")
    froms = DOCKERFILE_FROM_RE.findall(text)
    last = froms[-1] if froms else ""
    results: list[CheckResult] = []
    if not last:
        results.append(CheckResult("dockerfile.from", "MISSION_DOCKER_MUSL_BASE", FAIL,
                                   "environment/Dockerfile has no FROM line"))
    elif MUSL_BASE_RE.search(last):
        results.append(CheckResult("dockerfile.base_musl", "MISSION_DOCKER_MUSL_BASE", FAIL,
                                   f"final stage FROM {last} uses musl/minimal base; HFM runtime overlay requires glibc >= 2.28 + bash/useradd/git"))
    else:
        results.append(CheckResult("dockerfile.base_musl", "OK", PASS, f"final stage FROM {last}"))

    user = DOCKERFILE_USER_RE.search(text)
    if user:
        results.append(CheckResult("dockerfile.user", "MISSION_DOCKER_USER_DIRECTIVE", WARN,
                                   f"`{user.group(0).strip()}` is overridden at runtime (agent runs as uid 10001); make /app writable for uid 10001 instead"))
    else:
        results.append(CheckResult("dockerfile.user", "OK", PASS, "no USER directive"))
    return results


def run_apparatus_offline(task_dir: Path, timeout: int = APPARATUS_TIMEOUT_S) -> CheckResult:
    cid = "verifier.apparatus_offline"
    with tempfile.TemporaryDirectory(prefix="hfm-lint-") as tmp:
        root = Path(tmp)
        cwd = root / "work"
        cwd.mkdir()
        shared = root / "empty-shared"
        shared.mkdir()
        log_dir = cwd / "logs" / "verifier"
        env = {
            **os.environ,
            "HARBOR_VERIFIER_LOG_DIR": str(log_dir),
            "NOVIX_SHARED_ROOT": str(shared),
            "HOME": str(root),
            "CUDA_VISIBLE_DEVICES": "",
        }
        try:
            proc = subprocess.run(
                ["bash", str(task_dir / "tests" / "test.sh")],
                cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False,
            )
        except subprocess.TimeoutExpired:
            return CheckResult(cid, "MISSION_VERIFIER_APPARATUS", FAIL,
                               f"tests/test.sh hung > {timeout}s in an empty environment — preflight probes must fail fast")
        reward = log_dir / "reward.json"
        error = log_dir / "verifier_error.json"
        if proc.returncode == 0 or reward.exists():
            return CheckResult(cid, "MISSION_VERIFIER_APPARATUS", FAIL,
                               f"scored in empty environment (rc={proc.returncode}, reward.json={reward.exists()}) — broken apparatus would look like 0.0")
        if not error.exists():
            tail = (proc.stderr.strip().splitlines() or [""])[-1][:160]
            return CheckResult(cid, "MISSION_VERIFIER_APPARATUS", FAIL,
                               f"exited rc={proc.returncode} without writing verifier_error.json ({tail})")
        try:
            payload = json.loads(error.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            return CheckResult(cid, "MISSION_VERIFIER_APPARATUS", FAIL, f"verifier_error.json is not valid JSON: {exc}")
        fault = payload.get("apparatus_fault") if isinstance(payload, dict) else None
        if not isinstance(fault, str) or not fault.strip():
            return CheckResult(cid, "MISSION_VERIFIER_APPARATUS", FAIL,
                               "verifier_error.json missing non-empty string key `apparatus_fault`")
        return CheckResult(cid, "OK", PASS, f"rc={proc.returncode}, apparatus_fault={fault[:80]!r}")


def check_verifier(task_dir: Path, *, paradigm: str, milestone: dict | None = None,
                   run_offline_probe: bool = True) -> list[CheckResult]:
    path = task_dir / "tests" / "test.sh"
    if not path.is_file():
        return [CheckResult("verifier.present", "MISSION_REQUIRED_FILES", FAIL, "tests/test.sh missing")]
    err = _bash_syntax(path)
    results = [CheckResult("verifier.bash_syntax", "MISSION_VERIFIER_SYNTAX" if err else "OK",
                           FAIL if err else PASS, err or "bash -n ok")]

    text = path.read_text(encoding="utf-8", errors="replace")
    code_text = "\n".join(shell_code_lines(text))
    with_heredocs = "\n".join(strip_comments(text))

    ok_dir = bool(LOG_DIR_RE.search(code_text))
    results.append(CheckResult("verifier.log_dir", "OK" if ok_dir else "MISSION_VERIFIER_CONTRACT",
                               PASS if ok_dir else FAIL,
                               "honors ${HARBOR_VERIFIER_LOG_DIR:-...}" if ok_dir
                               else "missing `${HARBOR_VERIFIER_LOG_DIR:-/logs/verifier}` in shell code"))

    ok_rew = bool(REWARD_KEY_RE.search(with_heredocs))
    results.append(CheckResult("verifier.reward_key", "OK" if ok_rew else "MISSION_VERIFIER_CONTRACT",
                               PASS if ok_rew else FAIL,
                               'writes "reward" JSON key' if ok_rew
                               else 'missing `"reward":` key in reward.json writer'))

    missing = []
    if "verifier_error.json" not in code_text:
        missing.append("verifier_error.json")
    if "reward.json" not in code_text:
        missing.append("reward.json")
    if not TRAP_INSTALL_RE.search(code_text):
        missing.append("trap '<handler>' EXIT")
    if not EXIT_ZERO_RE.search(code_text):
        missing.append("exit 0")
    if not EXIT_NONZERO_RE.search(code_text):
        missing.append("exit <non-zero>")
    results.append(CheckResult("verifier.two_exit_contract",
                               "MISSION_VERIFIER_CONTRACT" if missing else "OK",
                               FAIL if missing else PASS,
                               ("missing Dual-Exit markers: " + ", ".join(missing)) if missing
                               else "Dual-Exit markers (trap EXIT, reward.json, verifier_error.json, exit 0/non-zero) present"))

    if paradigm == "milestone" and isinstance(milestone, dict):
        entries_file = str(milestone.get("entries_file") or "milestone_entries.json")
        ms_missing = [tok for tok in ("MILESTONE_SNAPSHOT", entries_file) if tok not in with_heredocs]
        results.append(CheckResult("verifier.milestone_contract",
                                   "MISSION_MILESTONE_INVALID" if ms_missing else "OK",
                                   FAIL if ms_missing else PASS,
                                   ("missing milestone tokens in tests/test.sh: " + ", ".join(ms_missing)) if ms_missing
                                   else f"references MILESTONE_SNAPSHOT and {entries_file}"))

    if run_offline_probe:
        results.append(run_apparatus_offline(task_dir))
    return results


def check_solution(task_dir: Path, *, view: str, paradigm: str) -> list[CheckResult]:
    path = task_dir / "solution" / "solve.sh"
    if view in ("sealed", "public"):
        return []
    if not path.is_file():
        return [CheckResult("solution.present", "MISSION_REQUIRED_FILES", FAIL, "solution/solve.sh missing in authoring view")]
    err = _bash_syntax(path)
    results = [CheckResult("solution.bash_syntax", "MISSION_SOLUTION_INVALID" if err else "OK",
                           FAIL if err else PASS, err or "bash -n ok")]
    code = "\n".join(strip_comments(path.read_text(encoding="utf-8", errors="replace")))
    hits = [tok for tok in ("logs/verifier", "reward.json") if tok in code]
    results.append(CheckResult("solution.no_verifier_writes",
                               "MISSION_SOLUTION_INVALID" if hits else "OK",
                               FAIL if hits else PASS,
                               ("solve.sh touches " + ", ".join(hits) + " — only tests/test.sh may write reward.json") if hits
                               else "solve.sh does not touch logs/verifier or reward.json"))
    return results


def check_instruction(task_dir: Path) -> list[CheckResult]:
    path = task_dir / "instruction.md"
    if not path.is_file() or path.stat().st_size == 0:
        return [CheckResult("instruction.present", "MISSION_REQUIRED_FILES", FAIL, "instruction.md missing or empty")]
    text = path.read_text(encoding="utf-8", errors="replace")
    results = [
        CheckResult("instruction.verifier", "OK" if "tests/test.sh" in text else "MISSION_INSTRUCTION_STYLE",
                    PASS if "tests/test.sh" in text else WARN,
                    "mentions tests/test.sh" if "tests/test.sh" in text else "does not mention tests/test.sh"),
        CheckResult("instruction.reward", "OK" if "reward" in text.lower() else "MISSION_INSTRUCTION_STYLE",
                    PASS if "reward" in text.lower() else WARN,
                    "mentions reward" if "reward" in text.lower() else "does not mention reward / reward.json"),
    ]
    sentences = re.split(r"(?<=[.!?])\s+|\n", text)
    passive = [s.strip() for s in sentences
               if ("verifier" in s.lower() or "test.sh" in s.lower()) and PASSIVE_RE.search(s)]
    results.append(CheckResult("instruction.active_voice",
                               "MISSION_INSTRUCTION_STYLE" if passive else "OK",
                               WARN if passive else PASS,
                               ("passive voice around verifier: " + passive[0][:100]) if passive else "active voice ok"))
    return results


def check_view_leakage(task_dir: Path, view: str) -> list[CheckResult]:
    if view == "authoring":
        return [CheckResult("view.leakage", "OK", PASS, "authoring view (organizer files allowed locally; stripped server-side before participant runs)")]
    forbidden = PUBLIC_FORBIDDEN if view == "public" else SEALED_FORBIDDEN
    present = [rel for rel in forbidden if (task_dir / rel).exists()]
    for pat in FORBIDDEN_GLOBS:
        present.extend(str(p.relative_to(task_dir)) for p in sorted(task_dir.glob(pat)))
    if present:
        return [CheckResult("view.leakage", "MISSION_VIEW_LEAKAGE", FAIL,
                            f"{view} view contains forbidden organizer material: {', '.join(present)}")]
    return [CheckResult("view.leakage", "OK", PASS, f"{view} view clean (no organizer/solution/plaintext hidden files)")]


def lint_directory(
    task_dir: Path,
    *,
    view: str = "authoring",
    allow_unmeasured: bool = False,
    run_offline_probe: bool = True,
) -> list[CheckResult]:
    results: list[CheckResult] = []

    mission_toml = task_dir / "mission.toml"
    if not mission_toml.is_file():
        return [CheckResult("mission_toml.present", "MISSION_TOML_MISSING", FAIL, "mission.toml missing")]
    try:
        mdata = tomllib.loads(mission_toml.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        return [CheckResult("mission_toml.parses", "MISSION_TOML_MISSING", FAIL, f"mission.toml parse error: {exc}")]
    results.append(CheckResult("mission_toml.parses", "OK", PASS, "mission.toml parses"))

    schema_issues = schema.validate_mission_schema(mdata, allow_unmeasured=allow_unmeasured)
    if not schema_issues:
        results.append(CheckResult("mission_toml.schema", "OK", PASS, "mission.toml schema valid"))
    else:
        for i, (code, sev, msg) in enumerate(schema_issues):
            results.append(CheckResult(f"mission_toml.schema.{i+1}", code, sev, msg))

    m = mdata.get("mission") or {}
    slug = str(m.get("slug") or "")
    paradigm = str(m.get("paradigm") or "opt")
    if slug and task_dir.name != slug:
        results.append(CheckResult("files.slug_dir", "MISSION_TOML_INVALID", WARN,
                                   f"directory name {task_dir.name!r} differs from [mission].slug {slug!r} (archive root will use {slug!r})"))

    # task.toml parse + sync check
    task_toml = task_dir / "task.toml"
    if not task_toml.is_file():
        results.append(CheckResult("task_toml.present", "MISSION_TASK_TOML_MISSING", FAIL,
                                   "task.toml missing — run `hfm mission sync`"))
    else:
        try:
            tdata = tomllib.loads(task_toml.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
            results.append(CheckResult("task_toml.parses", "MISSION_TASK_TOML_MISSING", FAIL, f"task.toml parse error: {exc}"))
        else:
            mism = schema.check_task_toml_sync(mdata, tdata)
            if mism:
                results.append(CheckResult("task_toml.sync", "MISSION_TASK_TOML_DRIFT", FAIL,
                                           "task.toml drifted from mission.toml (" + "; ".join(mism) + ") — run `hfm mission sync`"))
            else:
                results.append(CheckResult("task_toml.sync", "OK", PASS, "task.toml synced with mission.toml"))

    # Required files & exec bits
    req = ["mission.toml", "task.toml", "instruction.md", "tests/test.sh"]
    missing_req = [r for r in req if not (task_dir / r).is_file() or (task_dir / r).stat().st_size == 0]
    results.append(CheckResult("files.required", "MISSION_REQUIRED_FILES" if missing_req else "OK",
                               FAIL if missing_req else PASS,
                               ("missing or empty: " + ", ".join(missing_req)) if missing_req else "required files present"))

    not_exec = [r for r in ("tests/test.sh", "solution/solve.sh")
                if (task_dir / r).is_file() and not (task_dir / r).stat().st_mode & stat.S_IXUSR]
    if not_exec:
        results.append(CheckResult("files.exec_bit", "OK", WARN, f"not executable (+x recommended): {', '.join(not_exec)}"))

    if paradigm == "milestone":
        ms = mdata.get("milestone") or {}
        seed_rel = str(ms.get("seed") or "milestone/seed")
        seed_dir = task_dir / seed_rel
        seed_ok = seed_dir.is_dir() and ((seed_dir / "nodes.jsonl").is_file() or (seed_dir / "records.jsonl").is_file())
        results.append(CheckResult("milestone.seed", "OK" if seed_ok else "MISSION_MILESTONE_INVALID",
                                   PASS if seed_ok else FAIL,
                                   f"{seed_rel} seed data present" if seed_ok else f"{seed_rel} missing nodes.jsonl/records.jsonl"))

    results.extend(check_view_leakage(task_dir, view))
    results.extend(check_dockerfile(task_dir))
    results.extend(check_instruction(task_dir))
    results.extend(check_verifier(task_dir, paradigm=paradigm, milestone=mdata.get("milestone"),
                                  run_offline_probe=run_offline_probe and view != "public"))
    results.extend(check_solution(task_dir, view=view, paradigm=paradigm))

    # Sealed view check: if sealed and submission_mode=rsi-methods, require hidden.enc + heldout.json
    if view == "sealed" and m.get("submission_mode") == "rsi-methods":
        henc = task_dir / "tests" / "hidden.enc"
        hjson = task_dir / "tests" / "heldout.json"
        probs = []
        if not henc.is_file() or henc.stat().st_size < 32:
            probs.append("tests/hidden.enc missing or empty")
        if not hjson.is_file():
            probs.append("tests/heldout.json missing")
        results.append(CheckResult("sealed.rsi_pack", "MISSION_REQUIRED_FILES" if probs else "OK",
                                   FAIL if probs else PASS,
                                   "; ".join(probs) if probs else "sealed hidden.enc + heldout.json present"))

    return results


def lint_archive(
    archive_path: Path,
    *,
    allow_unmeasured: bool = False,
    run_offline_probe: bool = True,
) -> tuple[list[CheckResult], dict[str, Any] | None]:
    """Inspect a .mission archive: archive safety, manifest order & hashes, then directory lint."""
    results: list[CheckResult] = []
    manifest: dict[str, Any] | None = None

    with tempfile.TemporaryDirectory(prefix="hfm-archive-lint-") as tmp:
        dest = Path(tmp)
        root_dir: str | None = None
        first_file: str | None = None
        extracted_hashes: dict[str, tuple[str, int]] = {}

        try:
            with tarfile.open(archive_path, "r:gz") as tar:
                for member in tar.getmembers():
                    name = member.name
                    if not name or "\x00" in name or name.startswith("/") or re.match(r"^[A-Za-z]:", name):
                        results.append(CheckResult("archive.safe_paths", "MISSION_ARCHIVE_UNSAFE_ENTRY", FAIL,
                                                   f"unsafe archive member path: {name!r}"))
                        return results, None
                    parts = [p for p in name.rstrip("/").split("/") if p]
                    if ".." in parts:
                        results.append(CheckResult("archive.safe_paths", "MISSION_ARCHIVE_UNSAFE_ENTRY", FAIL,
                                                   f"path traversal entry: {name!r}"))
                        return results, None
                    if member.issym() or member.islnk() or member.ischr() or member.isblk() or member.isfifo():
                        results.append(CheckResult("archive.safe_types", "MISSION_ARCHIVE_UNSAFE_ENTRY", FAIL,
                                                   f"forbidden link/device entry: {name!r}"))
                        return results, None
                    if not parts:
                        continue
                    if root_dir is None:
                        root_dir = parts[0]
                    elif parts[0] != root_dir:
                        results.append(CheckResult("archive.single_root", "MISSION_ARCHIVE_MULTI_ROOT", FAIL,
                                                   f"multiple top-level entries: {root_dir!r} and {parts[0]!r}"))
                        return results, None
                    rel = "/".join(parts[1:])
                    if member.isdir():
                        (dest / root_dir / rel).mkdir(parents=True, exist_ok=True)
                        continue
                    if not rel:
                        results.append(CheckResult("archive.single_root", "MISSION_ARCHIVE_MULTI_ROOT", FAIL,
                                                   f"top-level file outside slug directory: {name!r}"))
                        return results, None
                    if first_file is None:
                        first_file = rel
                    fh = tar.extractfile(member)
                    data = fh.read() if fh is not None else b""
                    out_path = dest / root_dir / rel
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(data)
                    os.chmod(out_path, member.mode & 0o777)
                    if rel == "mission.manifest.json":
                        try:
                            manifest = json.loads(data.decode("utf-8"))
                        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                            results.append(CheckResult("manifest.parses", "MISSION_MANIFEST_MISSING", FAIL,
                                                       f"mission.manifest.json parse error: {exc}"))
                    else:
                        extracted_hashes[rel] = (hashlib.sha256(data).hexdigest(), len(data))
        except (tarfile.TarError, OSError) as exc:
            results.append(CheckResult("archive.readable", "MISSION_ARCHIVE_UNSAFE_ENTRY", FAIL,
                                       f"cannot read .mission gzipped tar archive: {exc}"))
            return results, None

        if not root_dir:
            results.append(CheckResult("archive.nonempty", "MISSION_ARCHIVE_UNSAFE_ENTRY", FAIL, "archive is empty"))
            return results, None

        results.append(CheckResult("archive.safety", "OK", PASS, f"single root {root_dir!r}, safe entries"))

        if first_file == "mission.manifest.json":
            results.append(CheckResult("manifest.first_entry", "OK", PASS, "mission.manifest.json is first file entry"))
        else:
            results.append(CheckResult("manifest.first_entry", "MISSION_MANIFEST_ORDER", WARN,
                                       f"first file entry is {first_file!r}, expected 'mission.manifest.json'"))

        view = "authoring"
        if manifest is None:
            results.append(CheckResult("manifest.present", "MISSION_MANIFEST_MISSING", FAIL, "mission.manifest.json missing"))
        else:
            if manifest.get("format") != FORMAT_NAME or str(manifest.get("format_version")) != FORMAT_VERSION:
                results.append(CheckResult("manifest.version", "MISSION_MANIFEST_MISSING", FAIL,
                                           f"unexpected manifest format/version: {manifest.get('format')}/{manifest.get('format_version')}"))
            else:
                results.append(CheckResult("manifest.version", "OK", PASS,
                                           f"format={FORMAT_NAME} v{FORMAT_VERSION}, view={manifest.get('view')}"))
            view = str(manifest.get("view") or "authoring")
            declared = manifest.get("files") or {}
            mismatches: list[str] = []
            for rel, (digest, size) in extracted_hashes.items():
                meta = declared.get(rel)
                if not isinstance(meta, dict):
                    mismatches.append(f"undeclared file {rel}")
                elif meta.get("sha256") != digest or meta.get("size") != size:
                    mismatches.append(f"hash/size mismatch for {rel}")
            for rel in declared:
                if rel not in extracted_hashes:
                    mismatches.append(f"missing declared file {rel}")
            if mismatches:
                results.append(CheckResult("manifest.hashes", "MISSION_MANIFEST_HASH_MISMATCH", FAIL,
                                           "; ".join(mismatches[:5])))
            else:
                results.append(CheckResult("manifest.hashes", "OK", PASS,
                                           f"all {len(extracted_hashes)} file SHA-256 digests verified"))

        task_dir = dest / root_dir
        results.extend(lint_directory(task_dir, view=view, allow_unmeasured=allow_unmeasured,
                                      run_offline_probe=run_offline_probe))
    return results, manifest


def has_failures(results: list[CheckResult]) -> bool:
    return any(r.status == FAIL for r in results)


def render_results(results: list[CheckResult], target: str) -> str:
    lines = [f"{r.status:4} [{r.code}] {r.id} - {r.message}" for r in results]
    tally = {s: sum(1 for r in results if r.status == s) for s in (PASS, WARN, FAIL)}
    verdict = "READY" if tally[FAIL] == 0 else "FAILED"
    lines.append(f"\nhfm mission lint: {target} — {tally[PASS]} pass, {tally[WARN]} warn, {tally[FAIL]} fail => {verdict}")
    return "\n".join(lines)


def results_to_dict(results: list[CheckResult], target: str, manifest: dict | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "target": target,
        "ok": not has_failures(results),
        "summary": {s.lower(): sum(1 for r in results if r.status == s) for s in (PASS, WARN, FAIL)},
        "results": [asdict(r) for r in results],
    }
    if manifest is not None:
        out["manifest"] = manifest
    return out

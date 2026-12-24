"""Deterministic .mission archive packer, view filter, and inspector."""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import stat
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from hfm_cli import FORMAT_NAME, FORMAT_VERSION, __version__
from hfm_cli import linter, schema
from hfm_cli.output import EXIT_FAILED, CliError

IGNORED_DIRS = {".git", "__pycache__", ".venv", ".mypy_cache", ".pytest_cache", "node_modules"}
IGNORED_FILES = {".DS_Store", ".mission_test_report.json", "mission.manifest.json"}
TEST_REPORT_FILENAME = ".mission_test_report.json"


def _is_ignored(rel_parts: tuple[str, ...]) -> bool:
    if any(p in IGNORED_DIRS for p in rel_parts):
        return True
    name = rel_parts[-1]
    if name in IGNORED_FILES or name.startswith("._"):
        return True
    return False


def _included_in_view(rel: str, view: str) -> bool:
    if view == "authoring":
        return True
    if rel == "PROVENANCE.json":
        return False
    if rel.startswith(("solution/", "organizer/", "tests/hidden/")):
        return False
    if rel.startswith("tests/subsets/") and rel.endswith("-assessment.json"):
        return False
    if view == "public" and rel == "tests/hidden.enc":
        return False
    return True


def _strip_local_paths_from_toml(text: str) -> str:
    """Remove local_path lines from mission.toml when producing sealed/public views."""
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("local_path =")]
    return "\n".join(lines) + "\n"


def digest_tests(files_map: dict[str, bytes]) -> str:
    """Deterministic SHA-256 digest over all files under tests/."""
    h = hashlib.sha256()
    for rel in sorted(files_map):
        if not rel.startswith("tests/"):
            continue
        sub = rel.removeprefix("tests/")
        h.update(sub.encode("utf-8"))
        h.update(b"\x00")
        h.update(hashlib.sha256(files_map[rel]).hexdigest().encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def pack_mission(
    mission_dir: Path,
    *,
    out_path: Path | None = None,
    view: str = "authoring",
    run_lint: bool = True,
    allow_unmeasured: bool = False,
    sync_first: bool = True,
    created_at: str | None = None,
) -> dict[str, Any]:
    if view not in schema.VIEWS:
        raise CliError(f"view must be one of {schema.VIEWS}, got {view!r}")
    mission_dir = mission_dir.resolve()
    if not mission_dir.is_dir():
        raise CliError(f"mission directory not found: {mission_dir}")
    if sync_first and (mission_dir / "mission.toml").is_file():
        schema.sync_task_toml(mission_dir)

    if run_lint:
        res = linter.lint_directory(mission_dir, view="authoring" if view == "authoring" else "authoring",
                                    allow_unmeasured=allow_unmeasured)
        if linter.has_failures(res):
            raise CliError(linter.render_results(res, str(mission_dir)), EXIT_FAILED)

    mdata = schema.load_toml(mission_dir / "mission.toml")
    m = mdata.get("mission") or {}
    slug = str(m.get("slug") or mission_dir.name)
    paradigm = str(m.get("paradigm") or "opt")

    if out_path is None:
        suffix = "" if view == "authoring" else f".{view}"
        out_path = mission_dir.parent / f"{slug}{suffix}.mission"
    out_path = out_path.resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Collect files deterministically
    files_bytes: dict[str, bytes] = {}
    files_modes: dict[str, int] = {}
    for p in sorted(mission_dir.rglob("*")):
        if p.is_symlink():
            raise CliError(f"symlinks are forbidden in .mission archives: {p.relative_to(mission_dir)}", EXIT_FAILED)
        if not p.is_file():
            continue
        rel_path = p.relative_to(mission_dir)
        if _is_ignored(rel_path.parts):
            continue
        rel = rel_path.as_posix()
        if not _included_in_view(rel, view):
            continue
        raw = p.read_bytes()
        if rel == "mission.toml" and view != "authoring":
            raw = _strip_local_paths_from_toml(raw.decode("utf-8")).encode("utf-8")
        files_bytes[rel] = raw
        mode = p.stat().st_mode & 0o777
        # Normalize to 0755 if user-executable, else 0644 (reproducible across machines)
        files_modes[rel] = 0o755 if (mode & stat.S_IXUSR) else 0o644

    # Optional test evidence from local `hfm mission test`
    evidence = None
    report_path = mission_dir / TEST_REPORT_FILENAME
    if report_path.is_file():
        try:
            evidence = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            evidence = None

    # Clean assets list for manifest (never leak local_path)
    manifest_assets = []
    for asset in mdata.get("assets") or []:
        if isinstance(asset, dict):
            if view == "public" and asset.get("visibility") == "hidden":
                continue
            manifest_assets.append({k: v for k, v in asset.items() if k != "local_path"})

    file_manifest = {
        rel: {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        for rel, data in sorted(files_bytes.items())
    }
    manifest = {
        "format": FORMAT_NAME,
        "format_version": FORMAT_VERSION,
        "slug": slug,
        "view": view,
        "paradigm": paradigm,
        "created_at": created_at or "1970-01-01T00:00:00Z",
        "tool_version": __version__,
        "tests_digest": digest_tests(files_bytes),
        "files": file_manifest,
        "assets": manifest_assets,
        "evidence": evidence,
    }
    manifest_bytes = (json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")

    # Write deterministic gzipped tar: root dir, mission.manifest.json FIRST, then sorted files
    with out_path.open("wb") as raw_fh, gzip.GzipFile(filename="", mode="wb", fileobj=raw_fh, mtime=0) as gz, \
            tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar:
        def _add_dir(arcname: str) -> None:
            ti = tarfile.TarInfo(name=arcname)
            ti.type = tarfile.DIRTYPE
            ti.mode = 0o755
            ti.mtime = 0
            ti.uid = 0
            ti.gid = 0
            ti.uname = ""
            ti.gname = ""
            tar.addfile(ti)

        def _add_file(arcname: str, data: bytes, mode: int) -> None:
            ti = tarfile.TarInfo(name=arcname)
            ti.type = tarfile.REGTYPE
            ti.size = len(data)
            ti.mode = mode
            ti.mtime = 0
            ti.uid = 0
            ti.gid = 0
            ti.uname = ""
            ti.gname = ""
            tar.addfile(ti, io.BytesIO(data))

        _add_dir(slug)
        _add_file(f"{slug}/mission.manifest.json", manifest_bytes, 0o644)

        seen_dirs = {slug}
        for rel in sorted(files_bytes):
            parent = Path(rel).parent
            if str(parent) != ".":
                acc = slug
                for part in parent.parts:
                    acc = f"{acc}/{part}"
                    if acc not in seen_dirs:
                        _add_dir(acc)
                        seen_dirs.add(acc)
            _add_file(f"{slug}/{rel}", files_bytes[rel], files_modes[rel])

    archive_bytes = out_path.read_bytes()
    archive_sha = hashlib.sha256(archive_bytes).hexdigest()

    # Post-pack verification for sealed/public views
    if run_lint and view != "authoring":
        post_res, _ = linter.lint_archive(out_path, allow_unmeasured=allow_unmeasured, run_offline_probe=False)
        if linter.has_failures(post_res):
            raise CliError("post-pack archive lint failed:\n" + linter.render_results(post_res, str(out_path)), EXIT_FAILED)

    return {
        "path": str(out_path),
        "slug": slug,
        "view": view,
        "sha256": archive_sha,
        "size_bytes": len(archive_bytes),
        "file_count": len(files_bytes) + 1,
        "tests_digest": manifest["tests_digest"],
        "assets_count": len(manifest_assets),
        "has_evidence": evidence is not None,
    }


def inspect_mission(archive_path: Path, *, verify_hashes: bool = True) -> dict[str, Any]:
    archive_path = archive_path.resolve()
    if not archive_path.is_file():
        raise CliError(f"archive not found: {archive_path}")
    results, manifest = linter.lint_archive(archive_path, allow_unmeasured=True, run_offline_probe=False)
    mdata: dict[str, Any] = {}
    with tarfile.open(archive_path, "r:gz") as tar:
        for member in tar.getmembers():
            if member.isfile() and member.name.endswith("/mission.toml"):
                fh = tar.extractfile(member)
                if fh:
                    import tomllib
                    mdata = tomllib.loads(fh.read().decode("utf-8"))
                break
    archive_sha = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    return {
        "path": str(archive_path),
        "archive_sha256": archive_sha,
        "size_bytes": archive_path.stat().st_size,
        "manifest": manifest,
        "mission": mdata.get("mission") or {},
        "live": mdata.get("live") or {},
        "evaluation": mdata.get("evaluation") or {},
        "milestone": mdata.get("milestone") or {},
        "resources": mdata.get("resources") or {},
        "display": mdata.get("display") or {},
        "provenance": mdata.get("provenance") or {},
        "assets": (manifest or {}).get("assets") or [],
        "lint_ok": not linter.has_failures(results),
        "lint_summary": {s.lower(): sum(1 for r in results if r.status == s) for s in (linter.PASS, linter.WARN, linter.FAIL)},
    }


def format_inspect_card(info: dict[str, Any]) -> str:
    m = info.get("mission") or {}
    live = info.get("live") or {}
    ev = info.get("evaluation") or {}
    res = info.get("resources") or {}
    disp = info.get("display") or {}
    prov = info.get("provenance") or {}
    man = info.get("manifest") or {}
    lines = [
        f"=== HFM Mission Card: {live.get('title') or m.get('slug')} ===",
        f"Slug:       {m.get('slug')}  (v{m.get('version', '?')}, view={man.get('view', '?')}, paradigm={m.get('paradigm', '?')})",
        f"Tag/Domain: {live.get('tag', '-')} / {disp.get('domain', '-')}  |  Difficulty: {disp.get('difficulty_tier', '-')}",
        f"Archive:    {info['size_bytes']} bytes, sha256={info['archive_sha256'][:16]}...",
    ]
    if disp.get("one_line_summary"):
        lines.append(f"Summary:    {disp['one_line_summary']}")
    if m.get("paradigm") == "opt":
        lines.append(
            f"Evaluation: {ev.get('metric')} ({ev.get('direction')}) | baseline={ev.get('baseline')} "
            f"threshold={ev.get('threshold')} [{ev.get('baseline_status', 'UNMEASURED')}]"
        )
    elif m.get("paradigm") == "milestone":
        ms = info.get("milestone") or {}
        lines.append(
            f"Milestone:  kind={ms.get('kind', '-')} seed={ms.get('seed', 'milestone/seed')} "
            f"merge={ms.get('merge', 'first-wins')} score={ms.get('score', 'increment')}"
        )
    lines.append(
        f"Resources:  gpus={res.get('gpus', 0)} cpus={res.get('cpus', '?')} mem={res.get('memory_mb', '?')}MB "
        f"verify_mode={m.get('verify_mode', 'same-sandbox')}"
    )
    if prov.get("license"):
        lines.append(f"License:    {prov['license']}")
    assets = info.get("assets") or []
    if assets:
        lines.append(f"Assets ({len(assets)}):")
        for a in assets:
            lines.append(f"  - [{a.get('kind')}/{a.get('visibility')}] {a.get('id')} -> {a.get('mount_path')} ({a.get('size_bytes')} B)")
    evid = man.get("evidence")
    if isinstance(evid, dict):
        lines.append(
            f"Evidence:   passed={evid.get('passed')} empty={evid.get('empty_reward')} "
            f"starter={evid.get('starter_reward')} reference={evid.get('reference_reward')} ({evid.get('timestamp')})"
        )
    ls = info["lint_summary"]
    lines.append(f"Integrity:  {'OK' if info['lint_ok'] else 'FAILED'} ({ls['pass']} pass, {ls['warn']} warn, {ls['fail']} fail)")
    return "\n".join(lines)

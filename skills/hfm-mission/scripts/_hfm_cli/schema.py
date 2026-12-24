"""Authoritative mission.toml <-> task.toml parser, schema validator, and sync engine."""
from __future__ import annotations

import json
import math
import re
import tomllib
from pathlib import Path
from typing import Any

from hfm_cli import FORMAT_NAME, FORMAT_VERSION

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,60}$")
ASSET_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,62}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MILESTONE_KIND_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

PARADIGMS = ("opt", "milestone")
VERIFY_MODES = ("same-sandbox", "clean-sandbox")
SUBMISSION_MODES = ("standard", "rsi-methods")
VIEWS = ("authoring", "sealed", "public")
DIRECTIONS = ("maximize", "minimize")
DIFFICULTIES = ("frontier", "hard", "medium", "benchmark")
ASSET_KINDS = ("dataset", "model")
ASSET_VISIBILITIES = ("public", "hidden")
ASSET_SCHEMES = ("oss://", "hf://", "https://")
LIVE_TAGS = (
    "pre", "infra", "post", "harness", "physics", "math", "optimization",
    "quant", "bio", "medical", "earth", "materials", "astro",
)
RESOURCE_POOLS = ("live-cpu", "live-h20")
VERIFIER_CONTRACTS = ("code-observer-expanded-budget-v1",)
MILESTONE_MERGE_STRATEGIES = ("first-wins", "best-record")
MILESTONE_SCORE_MODES = ("increment",)

MILESTONE_DEFAULTS: dict[str, Any] = {
    "schema_version": "0.1",
    "seed": "milestone/seed",
    "snapshot_mount": "/app/milestone",
    "submission_dir": "/app/submissions",
    "entries_file": "milestone_entries.json",
    "dedup_key": "key",
    "merge": "first-wins",
    "review_required": [],
    "score": "increment",
}


def is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def safe_rel_path(path: Any) -> bool:
    return (
        isinstance(path, str)
        and path == path.strip()
        and bool(path)
        and "\\" not in path
        and not path.startswith("/")
        and all(part not in ("", ".", "..") for part in path.split("/"))
        and all(ord(c) >= 32 and ord(c) != 127 for c in path)
    )


def safe_mount_path(path: Any) -> bool:
    if not isinstance(path, str) or not path.startswith("/mnt/mission/"):
        return False
    rest = path.removeprefix("/mnt/mission/")
    return safe_rel_path(rest)


def load_toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _toml_val(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(_toml_val(x) for x in v) + "]"
    if isinstance(v, dict):
        items = ", ".join(f"{k} = {_toml_val(val)}" for k, val in v.items() if val is not None)
        return "{ " + items + " }"
    raise TypeError(f"unsupported TOML value: {type(v).__name__}")


def render_task_toml(mission_data: dict[str, Any]) -> str:
    """Derive canonical Harbor-compatible task.toml from mission.toml."""
    m = mission_data.get("mission") or {}
    ev = mission_data.get("evaluation") or {}
    res = mission_data.get("resources") or {}
    live = mission_data.get("live") or {}
    disp = mission_data.get("display") or {}
    prov = mission_data.get("provenance") or {}
    milestone = mission_data.get("milestone")

    slug = str(m.get("slug", ""))
    version = str(m.get("version", "0.1.0"))
    paradigm = str(m.get("paradigm", "opt"))
    description = str(disp.get("one_line_summary") or live.get("title") or f"HFM mission {slug}")
    authors = prov.get("authors") or [{"name": "HFM Contributor"}]
    keywords = list(dict.fromkeys([*(disp.get("tags") or []), *([live["tag"]] if live.get("tag") else [])]))

    lines: list[str] = [
        "# Generated & kept in sync from mission.toml by `hfm mission sync`.",
        "# Compatible with upstream Harbor (`harbor run`) and HFM Platform.",
        'schema_version = "1.4"',
    ]
    if m.get("submission_mode") == "rsi-methods":
        lines.append('artifacts = ["/app/methods"]')

    lines += [
        "",
        "[task]",
        f"name = {_toml_val(f'novix/{slug}')}",
        f"version = {_toml_val(version)}",
        f"description = {_toml_val(description)}",
        f"authors = {_toml_val([{'name': a.get('name', 'Contributor')} for a in authors if isinstance(a, dict)])}",
    ]
    if keywords:
        lines.append(f"keywords = {_toml_val(keywords)}")

    lines += ["", "[metadata]"]
    if paradigm == "milestone":
        if ev.get("metric"):
            lines.append(f"metric = {_toml_val(ev['metric'])}")
    else:
        for key in ("metric", "direction", "baseline", "threshold", "baseline_status", "verifier_contract"):
            if key in ev and ev[key] is not None:
                lines.append(f"{key} = {_toml_val(ev[key])}")
        if ev.get("mode") == "noise-aware":
            lines.append('evaluation_mode = "noise-aware"')
            if ev.get("noise_margin") is not None:
                lines.append(f"noise_margin = {_toml_val(ev['noise_margin'])}")
            if ev.get("noise_evidence") is not None:
                lines.append(f"noise_evidence = {_toml_val(ev['noise_evidence'])}")

    if m.get("wall_clock_budget") is True:
        lines.append("wall_clock_budget = true")
        if m.get("wall_clock_start"):
            lines.append(f"wall_clock_start = {_toml_val(m['wall_clock_start'])}")
        if m.get("wrapup_lead_sec") is not None:
            lines.append(f"wrapup_lead_sec = {_toml_val(m['wrapup_lead_sec'])}")

    if paradigm == "milestone" and isinstance(milestone, dict):
        merged_ms = {**MILESTONE_DEFAULTS, **milestone}
        lines += ["", "[milestone]"]
        for k in (
            "schema_version", "kind", "seed", "snapshot_mount", "submission_dir",
            "entries_file", "dedup_key", "merge", "review_required", "score",
        ):
            lines.append(f"{k} = {_toml_val(merged_ms[k])}")

    lines += [
        "",
        "[agent]",
        f"timeout_sec = {_toml_val(float(res.get('agent_timeout_sec', 3600.0)))}",
        "",
        "[environment]",
        f"build_timeout_sec = {_toml_val(float(res.get('build_timeout_sec', 1800.0)))}",
        f"network_mode = {_toml_val(res.get('network_mode', 'none'))}",
        f"gpus = {_toml_val(int(res.get('gpus', 0)))}",
        f"cpus = {_toml_val(res.get('cpus', 4))}",
        f"memory_mb = {_toml_val(int(res.get('memory_mb', 8192)))}",
    ]
    if res.get("storage_mb") is not None:
        lines.append(f"storage_mb = {_toml_val(int(res['storage_mb']))}")

    lines += [
        "",
        "[verifier]",
        f"environment_mode = {_toml_val(res.get('verifier_environment_mode', 'shared'))}",
        f"timeout_sec = {_toml_val(float(res.get('verifier_timeout_sec', 600.0)))}",
    ]
    if res.get("verifier_cpus") is not None or res.get("verifier_memory_mb") is not None:
        lines += ["", "[verifier.environment]"]
        if res.get("verifier_cpus") is not None:
            lines.append(f"cpus = {_toml_val(res['verifier_cpus'])}")
        if res.get("verifier_memory_mb") is not None:
            lines.append(f"memory_mb = {_toml_val(int(res['verifier_memory_mb']))}")

    return "\n".join(lines) + "\n"


def sync_task_toml(mission_dir: Path) -> Path:
    mission_path = mission_dir / "mission.toml"
    data = load_toml(mission_path)
    out = mission_dir / "task.toml"
    out.write_text(render_task_toml(data), encoding="utf-8")
    return out


def validate_mission_schema(data: dict[str, Any], *, allow_unmeasured: bool = False) -> list[tuple[str, str, str]]:
    """Return list of (code, severity[FAIL|WARN], message)."""
    issues: list[tuple[str, str, str]] = []

    if data.get("format") != FORMAT_NAME:
        issues.append(("MISSION_TOML_INVALID", "FAIL", f"format must be {FORMAT_NAME!r}, got {data.get('format')!r}"))
    if str(data.get("format_version") or "") != FORMAT_VERSION:
        issues.append(("MISSION_TOML_INVALID", "FAIL", f"format_version must be {FORMAT_VERSION!r}, got {data.get('format_version')!r}"))

    m = data.get("mission")
    if not isinstance(m, dict):
        issues.append(("MISSION_TOML_INVALID", "FAIL", "missing [mission] table"))
        return issues

    slug = m.get("slug")
    if not isinstance(slug, str) or not SLUG_RE.fullmatch(slug):
        issues.append(("MISSION_TOML_INVALID", "FAIL", f"[mission].slug {slug!r} must match {SLUG_RE.pattern}"))
    paradigm = m.get("paradigm")
    if paradigm not in PARADIGMS:
        issues.append(("MISSION_TOML_INVALID", "FAIL", f"[mission].paradigm must be one of {PARADIGMS}, got {paradigm!r}"))
    vmode = m.get("verify_mode", "same-sandbox")
    if vmode not in VERIFY_MODES:
        issues.append(("MISSION_TOML_INVALID", "FAIL", f"[mission].verify_mode must be one of {VERIFY_MODES}, got {vmode!r}"))
    smode = m.get("submission_mode", "standard")
    if smode not in SUBMISSION_MODES:
        issues.append(("MISSION_TOML_INVALID", "FAIL", f"[mission].submission_mode must be one of {SUBMISSION_MODES}"))
    if smode == "rsi-methods" and vmode != "clean-sandbox":
        issues.append(("MISSION_TOML_INVALID", "FAIL", "submission_mode='rsi-methods' requires verify_mode='clean-sandbox'"))

    # [live]
    live = data.get("live")
    if not isinstance(live, dict):
        issues.append(("MISSION_TOML_INVALID", "FAIL", "missing [live] table"))
    else:
        tag = live.get("tag")
        if tag not in LIVE_TAGS:
            issues.append(("MISSION_TOML_INVALID", "FAIL", f"[live].tag must be one of {LIVE_TAGS}, got {tag!r}"))
        title = live.get("title")
        if not isinstance(title, str) or not title.strip():
            issues.append(("MISSION_TOML_INVALID", "FAIL", "[live].title is required"))
        seeds = live.get("seeds")
        if not isinstance(seeds, list) or not seeds:
            issues.append(("MISSION_TOML_INVALID", "WARN", "[live].seeds missing (recommended 3-6 research directions)"))

    # [resources]
    res = data.get("resources")
    if not isinstance(res, dict):
        issues.append(("MISSION_TOML_INVALID", "FAIL", "missing [resources] table"))
    else:
        gpus = res.get("gpus")
        if not is_int(gpus) or gpus < 0:
            issues.append(("MISSION_TOML_INVALID", "FAIL", f"[resources].gpus must be non-negative int, got {gpus!r}"))
        elif gpus > 8:
            issues.append(("MISSION_TOML_INVALID", "WARN", f"[resources].gpus={gpus} exceeds one 8xGPU node"))
        cpus = res.get("cpus")
        if not is_number(cpus) or float(cpus) <= 0:
            issues.append(("MISSION_TOML_INVALID", "FAIL", f"[resources].cpus must be positive number, got {cpus!r}"))
        mem = res.get("memory_mb")
        if not is_int(mem) or mem < 256:
            issues.append(("MISSION_TOML_INVALID", "FAIL", f"[resources].memory_mb must be integer >= 256, got {mem!r}"))
        pool = res.get("resource_pool")
        if pool is not None:
            if pool not in RESOURCE_POOLS:
                issues.append(("MISSION_TOML_INVALID", "FAIL", f"[resources].resource_pool must be one of {RESOURCE_POOLS}"))
            elif pool == "live-cpu" and is_int(gpus) and gpus > 0:
                issues.append(("MISSION_TOML_INVALID", "FAIL", "resource_pool='live-cpu' requires gpus = 0"))
        if m.get("wall_clock_budget") is True:
            at = res.get("agent_timeout_sec")
            vt = res.get("verifier_timeout_sec", 0)
            if not is_number(at) or float(at) <= 0:
                issues.append(("MISSION_TOML_INVALID", "FAIL", "wall_clock_budget=true requires positive [resources].agent_timeout_sec"))
            elif not is_number(vt) or float(vt) < 0 or float(vt) >= float(at):
                issues.append(("MISSION_TOML_INVALID", "FAIL", "wall_clock_budget=true requires agent_timeout_sec > verifier_timeout_sec >= 0"))

    # [evaluation] / [milestone]
    ev = data.get("evaluation") or {}
    if paradigm == "opt":
        if not isinstance(ev, dict):
            issues.append(("MISSION_TOML_INVALID", "FAIL", "opt paradigm requires [evaluation] table"))
        else:
            metric = ev.get("metric")
            if not isinstance(metric, str) or not metric.strip():
                issues.append(("MISSION_TOML_INVALID", "FAIL", "[evaluation].metric is required"))
            direction = ev.get("direction")
            if direction not in DIRECTIONS:
                issues.append(("MISSION_TOML_INVALID", "FAIL", f"[evaluation].direction must be maximize|minimize, got {direction!r}"))
            eval_mode = ev.get("mode", "fixed-threshold")
            b = ev.get("baseline")
            if not is_number(b):
                issues.append(("MISSION_TOML_INVALID", "FAIL", f"[evaluation].baseline must be a finite number, got {b!r}"))
            status = str(ev.get("baseline_status") or "")
            soft = "WARN" if allow_unmeasured else "FAIL"
            if not status or status.strip().upper().startswith("UNMEASURED"):
                issues.append(("MISSION_EVAL_UNMEASURED", soft,
                               "[evaluation].baseline_status is UNMEASURED — run `hfm mission test --update-baseline` first"))
            if eval_mode == "noise-aware":
                nm = ev.get("noise_margin")
                ne = ev.get("noise_evidence")
                if nm is not None and (not is_number(nm) or float(nm) < 0 or not isinstance(ne, str) or not ne.strip()):
                    issues.append(("MISSION_TOML_INVALID", "FAIL", "noise_margin requires non-negative number and non-empty noise_evidence"))
            else:
                t = ev.get("threshold")
                if not is_number(t):
                    issues.append(("MISSION_TOML_INVALID", "FAIL", f"[evaluation].threshold must be a finite number, got {t!r}"))
                elif is_number(b) and direction in DIRECTIONS:
                    ok = float(t) > float(b) if direction == "maximize" else float(t) < float(b)
                    if not ok:
                        issues.append(("MISSION_EVAL_THRESHOLD", soft,
                                       f"threshold {t} does not improve on baseline {b} for direction={direction}"))
            vc = ev.get("verifier_contract")
            if vc is not None and vc not in VERIFIER_CONTRACTS:
                issues.append(("MISSION_TOML_INVALID", "FAIL", f"[evaluation].verifier_contract must be one of {VERIFIER_CONTRACTS}"))
    elif paradigm == "milestone":
        ms = data.get("milestone")
        if not isinstance(ms, dict):
            issues.append(("MISSION_MILESTONE_INVALID", "FAIL", "milestone paradigm requires [milestone] table"))
        else:
            kind = ms.get("kind")
            if not isinstance(kind, str) or not MILESTONE_KIND_RE.fullmatch(kind):
                issues.append(("MISSION_MILESTONE_INVALID", "FAIL", f"[milestone].kind must match {MILESTONE_KIND_RE.pattern}"))
            merged = {**MILESTONE_DEFAULTS, **ms}
            if not safe_rel_path(merged["seed"]):
                issues.append(("MISSION_MILESTONE_INVALID", "FAIL", f"[milestone].seed must be safe relative path: {merged['seed']!r}"))
            for k in ("snapshot_mount", "submission_dir"):
                val = merged[k]
                if not isinstance(val, str) or not val.startswith("/") or ".." in val.split("/"):
                    issues.append(("MISSION_MILESTONE_INVALID", "FAIL", f"[milestone].{k} must be safe absolute path"))
            if merged["merge"] not in MILESTONE_MERGE_STRATEGIES:
                issues.append(("MISSION_MILESTONE_INVALID", "FAIL", f"[milestone].merge must be one of {MILESTONE_MERGE_STRATEGIES}"))
            if merged["score"] not in MILESTONE_SCORE_MODES:
                issues.append(("MISSION_MILESTONE_INVALID", "FAIL", f"[milestone].score must be one of {MILESTONE_SCORE_MODES}"))

    # [display] & [provenance] recommendations
    disp = data.get("display") or {}
    if not isinstance(disp, dict) or not str(disp.get("one_line_summary") or "").strip():
        issues.append(("MISSION_TOML_INVALID", "WARN", "[display].one_line_summary missing (used on HFM Live Mission Card)"))
    prov = data.get("provenance") or {}
    if not isinstance(prov, dict) or not str(prov.get("license") or "").strip():
        issues.append(("MISSION_TOML_INVALID", "WARN", "[provenance].license missing (e.g. CC-BY-4.0 / MIT / Apache-2.0)"))

    # [[assets]]
    assets = data.get("assets") or []
    if not isinstance(assets, list):
        issues.append(("MISSION_ASSET_INVALID", "FAIL", "assets must be an array of tables ([[assets]])"))
    else:
        seen_ids: set[str] = set()
        seen_mounts: set[str] = set()
        for idx, asset in enumerate(assets):
            if not isinstance(asset, dict):
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"assets[{idx}] must be a table"))
                continue
            aid = asset.get("id")
            if not isinstance(aid, str) or not ASSET_ID_RE.fullmatch(aid):
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"assets[{idx}].id {aid!r} must match {ASSET_ID_RE.pattern}"))
            elif aid in seen_ids:
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"duplicate asset id {aid!r}"))
            else:
                seen_ids.add(aid)
            if asset.get("kind") not in ASSET_KINDS:
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"assets[{idx}].kind must be dataset|model"))
            vis = asset.get("visibility")
            if vis not in ASSET_VISIBILITIES:
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"assets[{idx}].visibility must be public|hidden"))
            elif vis == "hidden" and vmode != "clean-sandbox":
                issues.append(("MISSION_ASSET_INVALID", "FAIL",
                               f"asset {aid!r} has visibility='hidden' which requires [mission].verify_mode = 'clean-sandbox'"))
            mp = asset.get("mount_path")
            if not safe_mount_path(mp):
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"assets[{idx}].mount_path {mp!r} must start with '/mnt/mission/' and contain no '..'"))
            elif mp in seen_mounts:
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"duplicate asset mount_path {mp!r}"))
            else:
                seen_mounts.add(mp)
            sha = asset.get("sha256")
            if not isinstance(sha, str) or not SHA256_RE.fullmatch(sha):
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"assets[{idx}].sha256 must be 64 lowercase hex chars"))
            sz = asset.get("size_bytes")
            if not is_int(sz) or sz < 1:
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"assets[{idx}].size_bytes must be positive integer"))
            src = asset.get("source")
            if not isinstance(src, str) or not src.startswith(ASSET_SCHEMES):
                issues.append(("MISSION_ASSET_INVALID", "FAIL", f"assets[{idx}].source must start with one of {ASSET_SCHEMES}"))

    return issues


def check_task_toml_sync(mission_data: dict[str, Any], task_data: dict[str, Any]) -> list[str]:
    """Verify task.toml agrees with mission.toml on all shared runtime & judgement fields."""
    mismatches: list[str] = []
    m = mission_data.get("mission") or {}
    ev = mission_data.get("evaluation") or {}
    res = mission_data.get("resources") or {}
    paradigm = m.get("paradigm", "opt")

    want_name = f"novix/{m.get('slug', '')}"
    got_name = (task_data.get("task") or {}).get("name")
    if got_name != want_name:
        mismatches.append(f"task.name={got_name!r} != {want_name!r}")

    t_env = task_data.get("environment") or {}
    for k in ("gpus", "cpus", "memory_mb"):
        if k in res and t_env.get(k) != res.get(k):
            mismatches.append(f"[environment].{k}={t_env.get(k)!r} != [resources].{k}={res.get(k)!r}")

    t_meta = task_data.get("metadata") or {}
    if paradigm == "opt":
        for k in ("metric", "direction", "baseline", "threshold", "baseline_status"):
            if k in ev and ev[k] is not None and t_meta.get(k) != ev[k]:
                mismatches.append(f"task.toml [metadata].{k}={t_meta.get(k)!r} != mission.toml {ev[k]!r}")
    elif paradigm == "milestone":
        if "milestone" not in task_data:
            mismatches.append("task.toml missing [milestone] table")
        elif (task_data.get("milestone") or {}).get("kind") != (mission_data.get("milestone") or {}).get("kind"):
            mismatches.append("task.toml [milestone].kind disagrees with mission.toml")

    return mismatches

"""Unified local HTML visualizer & localhost preview server for HFM .mission packages."""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import re
import socket
import stat
import tarfile
import tomllib
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from hfm_cli import FORMAT_NAME, FORMAT_VERSION, __version__, linter, packer, schema
from hfm_cli.output import CliError
from hfm_cli.preview_template import render_preview_html

PREVIEW_SCHEMA_VERSION = "0.1"
MAX_PREVIEW_FILE_BYTES = 200_000
MAX_TOTAL_CONTENT_BYTES = 2_000_000

EXT_LANG_MAP = {
    ".py": "python",
    ".sh": "bash",
    ".bash": "bash",
    ".toml": "toml",
    ".json": "json",
    ".jsonl": "json",
    ".md": "markdown",
    ".markdown": "markdown",
    ".lean": "lean",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".txt": "text",
    ".csv": "text",
    ".tsv": "text",
    ".sql": "sql",
    ".js": "javascript",
    ".ts": "typescript",
    ".html": "html",
    ".css": "css",
    ".c": "c",
    ".cpp": "cpp",
    ".h": "c",
    ".rs": "rust",
    ".go": "go",
}

DOCKERFILE_FROM_RE = re.compile(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", re.I | re.M)


def _detect_language(rel_path: str) -> str:
    name = Path(rel_path).name
    if name == "Dockerfile" or name.startswith("Dockerfile."):
        return "dockerfile"
    if name == "Makefile":
        return "bash"
    return EXT_LANG_MAP.get(Path(rel_path).suffix.lower(), "text")


def _classify_scope(rel_path: str, milestone_seed: str | None) -> str:
    if rel_path == "tests/hidden.enc" or rel_path.startswith("tests/hidden/"):
        return "hidden"
    if rel_path in ("PROVENANCE.json",) or rel_path.startswith(("solution/", "organizer/")):
        return "authoring"
    if rel_path.startswith("tests/subsets/") and rel_path.endswith("-assessment.json"):
        return "authoring"
    if rel_path in ("mission.toml", "task.toml", "mission.manifest.json"):
        return "config"
    if rel_path.startswith("tests/"):
        return "verifier"
    if milestone_seed and (rel_path == milestone_seed or rel_path.startswith(milestone_seed.rstrip("/") + "/")):
        return "milestone"
    if rel_path.startswith("milestone/"):
        return "milestone"
    return "agent"


def _is_binary_bytes(raw: bytes) -> bool:
    if b"\x00" in raw[:8192]:
        return True
    try:
        raw[:8192].decode("utf-8")
        return False
    except UnicodeDecodeError:
        return True


def _parse_jsonl_or_json(raw: bytes) -> list[dict[str, Any]]:
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            return [x for x in parsed if isinstance(x, dict)] if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    out: list[dict[str, Any]] = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
            if isinstance(obj, dict):
                out.append(obj)
        except json.JSONDecodeError:
            continue
    return out


def _extract_progress_map(
    files_bytes: dict[str, bytes],
    milestone_cfg: dict[str, Any],
) -> dict[str, Any]:
    seed_dir = str(milestone_cfg.get("seed") or schema.MILESTONE_DEFAULTS["seed"]).strip().rstrip("/")
    candidates = [seed_dir] if seed_dir else []
    if "milestone/seed" not in candidates:
        candidates.append("milestone/seed")

    chosen_dir = None
    for cand in candidates:
        prefix = cand + "/"
        if any(k.startswith(prefix) and k.endswith((".jsonl", ".json")) for k in files_bytes):
            chosen_dir = cand
            break

    if not chosen_dir:
        return {
            "present": False,
            "seed_dir": seed_dir or "milestone/seed",
            "nodes": [],
            "routes": [],
            "records": [],
            "references": [],
            "stats": {},
        }

    def _load(stem: str) -> list[dict[str, Any]]:
        for ext in (".jsonl", ".json"):
            key = f"{chosen_dir}/{stem}{ext}"
            if key in files_bytes:
                return _parse_jsonl_or_json(files_bytes[key])
        return []

    nodes = _load("nodes")
    routes = _load("routes")
    records = _load("records")
    references = _load("references")

    formal_proved = 0
    informal_proved = 0
    definitions = 0
    open_cnt = 0
    decomposed = 0
    refuted = 0
    barriers = 0
    disciplines: dict[str, int] = {}
    layers: dict[str, int] = {}

    for n in nodes:
        role = str(n.get("role") or n.get("kind") or "").lower()
        st = str(n.get("status") or "").lower()
        f_res = str(n.get("formal_resolution") or "").lower()
        i_res = str(n.get("informal_resolution") or "").lower()
        disc = str(n.get("discipline") or "general")
        layer = str(n.get("layer") or "L0")
        disciplines[disc] = disciplines.get(disc, 0) + 1
        layers[layer] = layers.get(layer, 0) + 1

        if role == "definition":
            definitions += 1
        elif role == "barrier" or st == "barrier":
            barriers += 1
        elif st == "refuted" or f_res == "refuted" or i_res == "refuted":
            refuted += 1
        elif f_res == "proved" or (st == "proved" and i_res != "proved"):
            formal_proved += 1
        elif i_res == "proved" or st == "informal_proved":
            informal_proved += 1
        elif st == "decomposed":
            decomposed += 1
        else:
            open_cnt += 1

    certified_routes = sum(1 for r in routes if str(r.get("bridge_state") or "") == "certified")
    informal_routes = sum(1 for r in routes if str(r.get("bridge_state") or "") == "informal_proved")
    conjectured_routes = sum(1 for r in routes if str(r.get("bridge_state") or "") == "conjectured")
    obstructed_routes = sum(
        1 for r in routes if str(r.get("bridge_state") or "") == "obstructed" or bool(r.get("obstructed_by"))
    )

    return {
        "present": bool(nodes or routes or references),
        "seed_dir": chosen_dir,
        "nodes": nodes,
        "routes": routes,
        "records": records,
        "references": references,
        "stats": {
            "total_nodes": len(nodes),
            "definitions": definitions,
            "formal_proved": formal_proved,
            "informal_proved": informal_proved,
            "open": open_cnt,
            "decomposed": decomposed,
            "refuted": refuted,
            "barriers": barriers,
            "total_routes": len(routes),
            "certified_routes": certified_routes,
            "informal_routes": informal_routes,
            "conjectured_routes": conjectured_routes,
            "obstructed_routes": obstructed_routes,
            "total_records": len(records),
            "total_references": len(references),
            "disciplines": disciplines,
            "layers": layers,
        },
    }


def _build_files_payload(
    files_bytes: dict[str, bytes],
    files_exec: dict[str, bool],
    milestone_seed: str | None,
) -> list[dict[str, Any]]:
    total_embedded = 0
    out: list[dict[str, Any]] = []
    # Prioritize key authoring files so budget never truncates core specs
    priority_order = ("mission.toml", "task.toml", "instruction.md", "environment/Dockerfile", "tests/test.sh", "solution/solve.sh", "solution/starter.sh")
    keys = sorted(
        files_bytes.keys(),
        key=lambda k: (0, priority_order.index(k)) if k in priority_order else (1, k),
    )
    ordered_by_path: dict[str, dict[str, Any]] = {}
    for rel in keys:
        raw = files_bytes[rel]
        size = len(raw)
        sha = hashlib.sha256(raw).hexdigest()
        is_bin = _is_binary_bytes(raw)
        lang = "binary" if is_bin else _detect_language(rel)
        scope = _classify_scope(rel, milestone_seed)
        truncated = False
        content: str | None = None
        if not is_bin:
            if size <= MAX_PREVIEW_FILE_BYTES and total_embedded + size <= MAX_TOTAL_CONTENT_BYTES:
                content = raw.decode("utf-8", errors="replace")
                total_embedded += size
            elif total_embedded < MAX_TOTAL_CONTENT_BYTES:
                allowance = min(MAX_PREVIEW_FILE_BYTES, MAX_TOTAL_CONTENT_BYTES - total_embedded)
                if allowance >= 4096:
                    content = raw[:allowance].decode("utf-8", errors="replace")
                    total_embedded += allowance
                truncated = True
            else:
                truncated = True
        ordered_by_path[rel] = {
            "path": rel,
            "size": size,
            "sha256": sha,
            "executable": bool(files_exec.get(rel, False)),
            "scope": scope,
            "language": lang,
            "binary": is_bin,
            "truncated": truncated,
            "content": content,
        }
    for rel in sorted(ordered_by_path):
        out.append(ordered_by_path[rel])
    return out


def _compute_readiness(
    *,
    target_display: str,
    source_kind: str,
    slug: str,
    paradigm: str,
    lint_checks: list[dict[str, Any]],
    evidence: dict[str, Any] | None,
) -> dict[str, Any]:
    fails = [c for c in lint_checks if c["status"] == linter.FAIL]
    warns = [c for c in lint_checks if c["status"] == linter.WARN]
    only_unmeasured_fail = bool(fails) and all(c["code"] in ("MISSION_EVAL_UNMEASURED", "MISSION_EVAL_THRESHOLD") for c in fails)

    cmds: list[dict[str, str]] = []
    if source_kind == "directory":
        if only_unmeasured_fail or (paradigm == "opt" and not evidence):
            cmds.append({
                "label": "Run 4-way Docker test & measure baseline",
                "cmd": f"hfm mission test {target_display} --update-baseline",
            })
        if fails and not only_unmeasured_fail:
            cmds.append({
                "label": "Re-run strict static lint",
                "cmd": f"hfm --json mission lint {target_display}",
            })
        cmds.append({
            "label": "Pack deterministic .mission archive",
            "cmd": f"hfm mission pack {target_display} --view authoring --out {slug}.mission",
        })
        cmds.append({
            "label": "Dry-run HFM submission",
            "cmd": f"hfm mission submit {slug}.mission --dry-run",
        })
    else:
        cmds.append({
            "label": "Inspect manifest & integrity",
            "cmd": f"hfm mission inspect {target_display}",
        })
        cmds.append({
            "label": "Dry-run HFM submission",
            "cmd": f"hfm mission submit {target_display} --dry-run",
        })
        cmds.append({
            "label": "Submit to HFM",
            "cmd": f"hfm mission submit {target_display}",
        })

    if fails and not only_unmeasured_fail:
        status = "fail"
        headline = f"{len(fails)} lint failure(s) must be fixed before submission"
    elif only_unmeasured_fail:
        status = "warn"
        headline = "Baseline unmeasured — run offline Docker verification to lock metrics"
    elif evidence and evidence.get("passed") is False:
        status = "fail"
        headline = "Local Docker test report recorded failures"
    elif paradigm == "opt" and not evidence:
        status = "warn"
        headline = "Static lint passed — run Docker verification before final submission"
    elif warns:
        status = "ready"
        headline = f"Ready to pack & submit ({len(warns)} advisory warning{'s' if len(warns) != 1 else ''})"
    else:
        status = "ready"
        headline = "All static checks and verification gates passed — ready to submit"

    return {
        "status": status,
        "headline": headline,
        "next_commands": cmds,
    }


def extract_mission_payload(
    target: Path,
    *,
    run_offline_probe: bool = False,
    live_reload: bool = False,
) -> dict[str, Any]:
    """Extract a unified, self-contained JSON model from a mission directory or .mission archive."""
    target = target.resolve()
    if not target.exists():
        raise CliError(f"mission directory or .mission archive not found: {target}")

    files_bytes: dict[str, bytes] = {}
    files_exec: dict[str, bool] = {}
    manifest: dict[str, Any] | None = None
    evidence: dict[str, Any] | None = None
    archive_sha256: str | None = None
    source_size_bytes = 0
    view = "authoring"

    if target.is_dir():
        source_kind = "directory"
        for p in sorted(target.rglob("*")):
            if p.is_symlink() or not p.is_file():
                continue
            rel_path = p.relative_to(target)
            if packer._is_ignored(rel_path.parts):
                continue
            rel = rel_path.as_posix()
            raw = p.read_bytes()
            files_bytes[rel] = raw
            files_exec[rel] = bool((p.stat().st_mode & stat.S_IXUSR))
            source_size_bytes += len(raw)

        report_path = target / packer.TEST_REPORT_FILENAME
        if report_path.is_file():
            try:
                evidence = json.loads(report_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                evidence = None

        lint_results = linter.lint_directory(
            target,
            view="authoring",
            allow_unmeasured=False,
            run_offline_probe=run_offline_probe,
        )
        tests_digest = packer.digest_tests(files_bytes)
    else:
        source_kind = "archive"
        archive_bytes = target.read_bytes()
        source_size_bytes = len(archive_bytes)
        archive_sha256 = hashlib.sha256(archive_bytes).hexdigest()

        try:
            with tarfile.open(target, "r:gz") as tar:
                members = tar.getmembers()
                # Strip common leading directory prefix (<slug>/)
                file_members = [m for m in members if m.isfile()]
                prefixes = {m.name.split("/", 1)[0] for m in file_members if "/" in m.name}
                strip_prefix = (next(iter(prefixes)) + "/") if len(prefixes) == 1 else ""
                for m in file_members:
                    fh = tar.extractfile(m)
                    if fh is None:
                        continue
                    raw = fh.read()
                    rel = m.name[len(strip_prefix):] if strip_prefix and m.name.startswith(strip_prefix) else m.name
                    if rel == "mission.manifest.json":
                        try:
                            manifest = json.loads(raw.decode("utf-8"))
                        except json.JSONDecodeError:
                            manifest = None
                    files_bytes[rel] = raw
                    files_exec[rel] = bool(m.mode & 0o100)
        except (tarfile.TarError, OSError) as exc:
            raise CliError(f"failed to read .mission archive {target}: {exc}") from exc

        lint_results, lint_manifest = linter.lint_archive(
            target,
            allow_unmeasured=False,
            run_offline_probe=run_offline_probe,
        )
        if manifest is None and isinstance(lint_manifest, dict):
            manifest = lint_manifest
        view = str((manifest or {}).get("view") or "authoring")
        evidence = (manifest or {}).get("evidence") if isinstance((manifest or {}).get("evidence"), dict) else None
        tests_digest = str((manifest or {}).get("tests_digest") or packer.digest_tests(files_bytes))

    mdata: dict[str, Any] = {}
    if "mission.toml" in files_bytes:
        try:
            mdata = tomllib.loads(files_bytes["mission.toml"].decode("utf-8"))
        except Exception:
            mdata = {}

    mission_tbl = dict(mdata.get("mission") or {})
    live_tbl = dict(mdata.get("live") or {})
    eval_tbl = dict(mdata.get("evaluation") or {})
    ms_raw = dict(mdata.get("milestone") or {})
    ms_tbl = {**schema.MILESTONE_DEFAULTS, **ms_raw} if (mission_tbl.get("paradigm") == "milestone" or ms_raw) else {}
    res_tbl = dict(mdata.get("resources") or {})
    disp_tbl = dict(mdata.get("display") or {})
    prov_tbl = dict(mdata.get("provenance") or {})

    slug = str(mission_tbl.get("slug") or (manifest or {}).get("slug") or target.stem)
    paradigm = str(mission_tbl.get("paradigm") or (manifest or {}).get("paradigm") or "opt")

    raw_assets = mdata.get("assets") if isinstance(mdata.get("assets"), list) else (manifest or {}).get("assets") or []
    clean_assets: list[dict[str, Any]] = []
    for a in raw_assets:
        if not isinstance(a, dict):
            continue
        item = {k: v for k, v in a.items() if k != "local_path"}
        if "local_path" in a:
            item["has_local_path"] = True
        clean_assets.append(item)

    instruction_md = ""
    if "instruction.md" in files_bytes:
        instruction_md = files_bytes["instruction.md"].decode("utf-8", errors="replace")

    dockerfile_info: dict[str, Any] | None = None
    if "environment/Dockerfile" in files_bytes:
        df_text = files_bytes["environment/Dockerfile"].decode("utf-8", errors="replace")
        froms = DOCKERFILE_FROM_RE.findall(df_text)
        dockerfile_info = {
            "path": "environment/Dockerfile",
            "base_image": froms[-1] if froms else None,
            "stages": froms,
            "content": df_text,
        }

    progress_map = _extract_progress_map(files_bytes, ms_tbl) if paradigm == "milestone" else {
        "present": False,
        "seed_dir": None,
        "nodes": [],
        "routes": [],
        "records": [],
        "references": [],
        "stats": {},
    }

    milestone_seed = ms_tbl.get("seed") if ms_tbl else None
    files_payload = _build_files_payload(files_bytes, files_exec, milestone_seed)

    # Visibility boundary counts
    scope_counts: dict[str, int] = {}
    for f in files_payload:
        sc = f["scope"]
        scope_counts[sc] = scope_counts.get(sc, 0) + 1

    lint_checks = [
        {"id": r.id, "code": r.code, "status": r.status, "message": r.message}
        for r in lint_results
    ]
    lint_summary = {
        "pass": sum(1 for r in lint_results if r.status == linter.PASS),
        "warn": sum(1 for r in lint_results if r.status == linter.WARN),
        "fail": sum(1 for r in lint_results if r.status == linter.FAIL),
    }

    target_display = target.name
    readiness = _compute_readiness(
        target_display=target_display,
        source_kind=source_kind,
        slug=slug,
        paradigm=paradigm,
        lint_checks=lint_checks,
        evidence=evidence,
    )

    return {
        "preview_schema_version": PREVIEW_SCHEMA_VERSION,
        "tool_version": __version__,
        "format": FORMAT_NAME,
        "format_version": FORMAT_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "live_reload": live_reload,
        "source": {
            "kind": source_kind,
            "path": str(target),
            "name": target.name,
            "view": view,
            "size_bytes": source_size_bytes,
            "archive_sha256": archive_sha256,
            "tests_digest": tests_digest,
            "file_count": len(files_payload),
            "scope_counts": scope_counts,
        },
        "mission": {
            "slug": slug,
            "version": str(mission_tbl.get("version") or "0.1.0"),
            "paradigm": paradigm,
            "verify_mode": str(mission_tbl.get("verify_mode") or "same-sandbox"),
            "submission_mode": str(mission_tbl.get("submission_mode") or "standard"),
            "wall_clock_budget": bool(mission_tbl.get("wall_clock_budget", False)),
            "wall_clock_start": mission_tbl.get("wall_clock_start"),
            "wrapup_lead_sec": mission_tbl.get("wrapup_lead_sec"),
        },
        "live": {
            "tag": str(live_tbl.get("tag") or ""),
            "title": str(live_tbl.get("title") or slug),
            "seeds": [str(s) for s in (live_tbl.get("seeds") or [])],
        },
        "evaluation": eval_tbl,
        "milestone": ms_tbl,
        "resources": res_tbl,
        "display": disp_tbl,
        "provenance": prov_tbl,
        "assets": clean_assets,
        "instruction_md": instruction_md,
        "dockerfile": dockerfile_info,
        "lint": {
            "ok": lint_summary["fail"] == 0,
            "summary": lint_summary,
            "checks": lint_checks,
        },
        "evidence": evidence,
        "progress_map": progress_map,
        "files": files_payload,
        "readiness": readiness,
    }


def build_preview_html(
    target: Path,
    *,
    run_offline_probe: bool = False,
    live_reload: bool = False,
) -> tuple[str, dict[str, Any]]:
    payload = extract_mission_payload(
        target,
        run_offline_probe=run_offline_probe,
        live_reload=live_reload,
    )
    html = render_preview_html(payload)
    return html, payload


def _bind_server(
    host: str,
    port: int,
    handler_cls: type[http.server.BaseHTTPRequestHandler],
    *,
    strict_port: bool = False,
) -> http.server.ThreadingHTTPServer:
    class _ReusableServer(http.server.ThreadingHTTPServer):
        allow_reuse_address = True
        daemon_threads = True

    if port == 0 or strict_port:
        return _ReusableServer((host, port), handler_cls)

    last_err: OSError | None = None
    for candidate in range(port, port + 25):
        try:
            return _ReusableServer((host, candidate), handler_cls)
        except OSError as exc:
            last_err = exc
            continue
    try:
        return _ReusableServer((host, 0), handler_cls)
    except OSError as exc:
        raise CliError(f"failed to bind preview server on {host}:{port}: {last_err or exc}") from exc


def make_preview_server(
    target: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8787,
    strict_port: bool = False,
    run_offline_probe: bool = False,
) -> tuple[http.server.ThreadingHTTPServer, str]:
    target = target.resolve()
    # Validate eagerly before binding so errors report immediately
    extract_mission_payload(target, run_offline_probe=run_offline_probe, live_reload=True)

    class PreviewHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_bytes(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                try:
                    html, _ = build_preview_html(
                        target,
                        run_offline_probe=run_offline_probe,
                        live_reload=True,
                    )
                    self._send_bytes(200, html.encode("utf-8"), "text/html; charset=utf-8")
                except Exception as exc:
                    err = json.dumps({"error": str(exc)}).encode("utf-8")
                    self._send_bytes(500, err, "application/json; charset=utf-8")
                return
            if path == "/api/mission.json":
                try:
                    payload = extract_mission_payload(
                        target,
                        run_offline_probe=run_offline_probe,
                        live_reload=True,
                    )
                    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                    self._send_bytes(200, body, "application/json; charset=utf-8")
                except Exception as exc:
                    err = json.dumps({"error": str(exc)}).encode("utf-8")
                    self._send_bytes(500, err, "application/json; charset=utf-8")
                return
            if path == "/healthz":
                self._send_bytes(200, b'{"ok":true}', "application/json; charset=utf-8")
                return
            self._send_bytes(404, b"Not Found", "text/plain; charset=utf-8")

    server = _bind_server(host, port, PreviewHandler, strict_port=strict_port)
    bound_host, bound_port = server.server_address[:2]
    display_host = "127.0.0.1" if bound_host in ("0.0.0.0", "", "::") else str(bound_host)
    url = f"http://{display_host}:{bound_port}/"
    return server, url


def serve_preview(
    target: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8787,
    strict_port: bool = False,
    out_path: Path | None = None,
    no_serve: bool = False,
    open_browser: bool = False,
    run_offline_probe: bool = False,
) -> dict[str, Any]:
    target = target.resolve()
    html, payload = build_preview_html(
        target,
        run_offline_probe=run_offline_probe,
        live_reload=not no_serve,
    )
    written_path: str | None = None
    if out_path is not None:
        out_resolved = out_path.resolve()
        out_resolved.parent.mkdir(parents=True, exist_ok=True)
        # Standalone saved HTML always has live_reload=False so it's 100% static/portable
        static_html, _ = build_preview_html(
            target,
            run_offline_probe=run_offline_probe,
            live_reload=False,
        )
        out_resolved.write_text(static_html, encoding="utf-8")
        written_path = str(out_resolved)

    if no_serve:
        return {
            "slug": payload["mission"]["slug"],
            "paradigm": payload["mission"]["paradigm"],
            "source_kind": payload["source"]["kind"],
            "out": written_path,
            "html_bytes": len(html.encode("utf-8")),
            "readiness": payload["readiness"]["status"],
            "served": False,
        }

    server, url = make_preview_server(
        target,
        host=host,
        port=port,
        strict_port=strict_port,
        run_offline_probe=run_offline_probe,
    )
    print(f"HFM Mission Preview ({payload['mission']['slug']} · {payload['mission']['paradigm']})", flush=True)
    print(f"  Local URL: {url}", flush=True)
    if written_path:
        print(f"  Exported:  {written_path}", flush=True)
    print(f"  Source:    {target} (reloads live on refresh)", flush=True)
    print("  Press Ctrl+C to stop.", flush=True)

    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

    return {
        "slug": payload["mission"]["slug"],
        "paradigm": payload["mission"]["paradigm"],
        "url": url,
        "out": written_path,
        "served": True,
    }

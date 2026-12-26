"""`hfm mission ...` commands: init, sync, lint, test, pack, inspect, preview, submit, status, list."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from hfm_cli import config, http_client, linter, packer, preview, runner, scaffold, schema
from hfm_cli.output import EXIT_FAILED, die, dump, emit_json_or_text, note


def _auth_ctx(args: argparse.Namespace) -> tuple[str, dict[str, str]]:
    profile_name = getattr(args, "profile", None)
    api_base_ov = getattr(args, "api_base", None)
    key_ov = getattr(args, "api_key", None)
    tok, kind = config.resolve_token(profile_name, key_ov)
    if not tok:
        die("HFM API key or token required. Run `hfm auth set-key <hfm_...>` or set HFM_API_KEY.")
    base = config.hfm_api_base(profile_name, api_base_ov)
    hdrs = http_client.auth_headers(tok, kind, config.fingerprint(profile_name))
    return base, hdrs


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.dir) if args.dir else Path.cwd() / args.slug
    out = scaffold.init_mission(
        args.slug,
        target,
        paradigm=args.paradigm,
        tag=args.tag,
        clean_verify=args.clean_verify,
        title=args.title,
    )
    emit_json_or_text(
        {"slug": args.slug, "path": str(out), "paradigm": args.paradigm, "tag": args.tag},
        f"initialized HFM mission at {out}\nNext: edit instruction.md / environment/ / tests/test.sh, then run:\n  hfm mission test {out} --update-baseline",
    )
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    d = Path(args.mission_dir).resolve()
    out = schema.sync_task_toml(d)
    emit_json_or_text({"mission_dir": str(d), "task_toml": str(out)}, f"synced {out} from {d / 'mission.toml'}")
    return 0


def cmd_lint(args: argparse.Namespace) -> int:
    target = Path(args.target).resolve()
    manifest = None
    if target.is_dir():
        results = linter.lint_directory(
            target,
            view=args.view,
            allow_unmeasured=args.allow_unmeasured,
            run_offline_probe=not args.no_probe,
        )
    elif target.is_file():
        results, manifest = linter.lint_archive(
            target,
            allow_unmeasured=args.allow_unmeasured,
            run_offline_probe=not args.no_probe,
        )
    else:
        die(f"target not found: {target}")

    payload = linter.results_to_dict(results, str(target), manifest=manifest)
    emit_json_or_text(payload, linter.render_results(results, str(target)))
    return 0 if payload["ok"] else EXIT_FAILED


def cmd_test(args: argparse.Namespace) -> int:
    report = runner.run_mission_test(
        Path(args.mission_dir),
        use_docker=not args.no_docker,
        update_baseline=args.update_baseline,
        image_tag=args.image_tag,
        timeout=args.timeout,
    )
    if args.json:
        dump(report)
    else:
        print(f"=== hfm mission test: {report['slug']} ({'PASSED' if report['passed'] else 'FAILED'}) ===")
        for name, detail in report.get("checks", {}).items():
            st = "PASS" if detail.get("ok") else ("SKIP" if detail.get("skipped") else "FAIL")
            print(f"  {st:4} {name}: {json.dumps(detail, ensure_ascii=False)}")
        if report.get("baseline_updated"):
            bu = report["baseline_updated"]
            print(f"  Updated mission.toml & task.toml baseline={bu['baseline']} ({bu['baseline_status']})")
    return 0 if report.get("passed") else EXIT_FAILED


def cmd_pack(args: argparse.Namespace) -> int:
    info = packer.pack_mission(
        Path(args.mission_dir),
        out_path=Path(args.out) if args.out else None,
        view=args.view,
        run_lint=not args.no_lint,
        allow_unmeasured=args.allow_unmeasured,
    )
    emit_json_or_text(
        info,
        f"packed {info['path']} ({info['size_bytes']} bytes, {info['file_count']} files, "
        f"view={info['view']}, sha256={info['sha256']})",
    )
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    info = packer.inspect_mission(Path(args.archive))
    emit_json_or_text(info, packer.format_inspect_card(info))
    return 0 if info["lint_ok"] else EXIT_FAILED


def cmd_preview(args: argparse.Namespace) -> int:
    target = Path(args.target).resolve()
    out_path = Path(args.out) if args.out else None
    if args.no_serve and out_path is None:
        slug_hint = target.stem if target.is_file() else target.name
        out_path = Path.cwd() / f"{slug_hint}.preview.html"
    info = preview.serve_preview(
        target,
        host=args.host,
        port=args.port,
        strict_port=args.strict_port,
        out_path=out_path,
        no_serve=args.no_serve,
        open_browser=args.open,
        run_offline_probe=args.probe,
    )
    if args.no_serve:
        emit_json_or_text(
            info,
            f"rendered HFM mission preview ({info['slug']} · {info['paradigm']}, readiness={info['readiness']})\n"
            f"  HTML: {info['out']} ({info['html_bytes']} bytes)",
        )
    return 0


def cmd_submit(args: argparse.Namespace) -> int:
    target = Path(args.target).resolve()
    archive_path = target
    tmp_archive: Path | None = None
    if target.is_dir():
        note(f"packing directory {target} before submit ...")
        packed = packer.pack_mission(target, view=args.view, run_lint=not args.no_lint,
                                     allow_unmeasured=args.allow_unmeasured)
        archive_path = Path(packed["path"])
    elif not target.is_file():
        die(f"mission archive or directory not found: {target}")

    if not args.no_lint:
        res, _ = linter.lint_archive(archive_path, allow_unmeasured=args.allow_unmeasured, run_offline_probe=False)
        if linter.has_failures(res):
            die("local lint failed before submit:\n" + linter.render_results(res, str(archive_path)), EXIT_FAILED)

    if args.dry_run:
        info = packer.inspect_mission(archive_path)
        emit_json_or_text(
            {"dry_run": True, "archive": str(archive_path), "proposal_id": args.proposal_id, "inspect": info},
            f"[dry-run] would submit {archive_path} ({info['size_bytes']} bytes, sha256={info['archive_sha256'][:16]}...)",
        )
        return 0

    base, hdrs = _auth_ctx(args)
    form = http_client.Multipart().file(
        "mission", archive_path, "application/vnd.hfm.mission+gzip", filename=archive_path.name
    )
    if args.proposal_id is not None:
        form.field("proposalId", str(args.proposal_id))
    if args.notes:
        form.field("notes", args.notes)

    result = http_client.post_multipart(f"{base}/missions", form, headers=hdrs, timeout=600.0)
    emit_json_or_text(
        result,
        f"submitted mission #{result.get('id')} (slug={result.get('slug')}, status={result.get('status')}, "
        f"sha256={str(result.get('archiveSha256', ''))[:16]}...)\nCheck status: hfm mission status {result.get('id')}",
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    base, hdrs = _auth_ctx(args)
    data = http_client.request_json("GET", f"{base}/missions/{args.submission_id}", headers=hdrs)
    text = (
        f"Mission Submission #{data.get('id')}\n"
        f"  slug:         {data.get('slug')}\n"
        f"  status:       {data.get('status')}\n"
        f"  view:         {data.get('packageView')}\n"
        f"  paradigm:     {data.get('paradigm')}\n"
        f"  proposal_id:  {data.get('proposalId') or '-'}\n"
        f"  rehearsal_id: {data.get('rehearsalTaskId') or '-'}\n"
        f"  live_track:   {data.get('liveTrackSlug') or '-'}\n"
        f"  review_note:  {data.get('reviewNotes') or '-'}"
    )
    emit_json_or_text(data, text)
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    base, hdrs = _auth_ctx(args)
    data = http_client.request_json("GET", f"{base}/missions", headers=hdrs, params={"limit": args.limit})
    items = data if isinstance(data, list) else (data.get("items") or [])
    if not items:
        emit_json_or_text(data, "(no mission submissions yet)")
        return 0
    lines = [f"{'ID':<6} {'SLUG':<32} {'STATUS':<16} {'PARADIGM':<13} {'LIVE':<24}"]
    for it in items:
        lines.append(
            f"{str(it.get('id', '')):<6} {str(it.get('slug', '')):<32} {str(it.get('status', '')):<16} "
            f"{str(it.get('paradigm', '')):<13} {str(it.get('liveTrackSlug') or '-'):<24}"
        )
    emit_json_or_text(data, "\n".join(lines))
    return 0


def add_preview_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("target", help="mission directory or .mission archive")
    p.add_argument("--host", default="127.0.0.1", help="bind address for local preview server (default: 127.0.0.1)")
    p.add_argument("--port", type=int, default=8787, help="TCP port for local preview server (default: 8787; auto-increments if busy)")
    p.add_argument("--strict-port", action="store_true", help="fail if --port is already in use instead of picking a free port")
    p.add_argument("-o", "--out", help="also write a standalone single-file HTML snapshot to this path")
    p.add_argument("--no-serve", action="store_true", help="write standalone HTML (default ./<slug>.preview.html) and exit without serving")
    p.add_argument("--open", action="store_true", help="open the localhost preview URL in the default browser")
    p.add_argument("--probe", action="store_true", help="also run offline empty-environment apparatus probe during lint")


def add_parser(sub, common: argparse.ArgumentParser) -> None:
    mp = sub.add_parser("mission", help="author, validate, test, pack, inspect, and submit .mission packages")
    ms = mp.add_subparsers(dest="mission_action", required=True, metavar="ACTION")

    p = ms.add_parser("init", parents=[common], help="create a new .mission task scaffold")
    p.add_argument("slug", help="lowercase kebab-case slug (e.g. protein-folding-energy)")
    p.add_argument("--paradigm", choices=schema.PARADIGMS, default="opt")
    p.add_argument("--tag", choices=schema.LIVE_TAGS, default="optimization")
    p.add_argument("--clean-verify", action="store_true", help="scaffold with tests/hidden/ and clean-sandbox mode")
    p.add_argument("--title")
    p.add_argument("--dir", help="target directory (default: ./<slug>)")
    p.set_defaults(func=cmd_init)

    p = ms.add_parser("sync", parents=[common], help="re-generate Harbor task.toml from mission.toml")
    p.add_argument("mission_dir")
    p.set_defaults(func=cmd_sync)

    p = ms.add_parser("lint", parents=[common], help="static + offline apparatus validation of a mission dir or .mission file")
    p.add_argument("target", help="mission directory or .mission archive")
    p.add_argument("--view", choices=schema.VIEWS, default="authoring")
    p.add_argument("--allow-unmeasured", action="store_true", help="downgrade UNMEASURED baseline to WARN")
    p.add_argument("--no-probe", action="store_true", help="skip offline empty-environment verifier execution")
    p.set_defaults(func=cmd_lint)

    p = ms.add_parser("test", parents=[common], help="offline Docker no-network non-root 4-way verification")
    p.add_argument("mission_dir")
    p.add_argument("--no-docker", action="store_true", help="skip container execution (static + offline apparatus only)")
    p.add_argument("--update-baseline", action="store_true", help="write measured baseline & MEASURED status back to mission.toml and task.toml")
    p.add_argument("--image-tag", help="custom local Docker tag")
    p.add_argument("--timeout", type=int, default=300, help="per-check timeout in seconds")
    p.set_defaults(func=cmd_test)

    p = ms.add_parser("pack", parents=[common], help="build a deterministic .mission archive")
    p.add_argument("mission_dir")
    p.add_argument("--view", choices=schema.VIEWS, default="authoring")
    p.add_argument("-o", "--out", help="output .mission path")
    p.add_argument("--no-lint", action="store_true")
    p.add_argument("--allow-unmeasured", action="store_true")
    p.set_defaults(func=cmd_pack)

    p = ms.add_parser("inspect", parents=[common], help="verify and display Mission Card summary for a .mission file")
    p.add_argument("archive")
    p.set_defaults(func=cmd_inspect)

    p = ms.add_parser("preview", parents=[common], help="visualize a mission dir or .mission archive on localhost (or export single-file HTML)")
    add_preview_args(p)
    p.set_defaults(func=cmd_preview)

    p = ms.add_parser("submit", parents=[common], help="submit a .mission package to HFM for static check & review")
    p.add_argument("target", help=".mission archive or mission directory (auto-packed)")
    p.add_argument("--view", choices=schema.VIEWS, default="authoring")
    p.add_argument("--proposal-id", type=int, help="optional HFM Proposal ID to link")
    p.add_argument("--notes", help="optional submission notes for reviewers")
    p.add_argument("--no-lint", action="store_true")
    p.add_argument("--allow-unmeasured", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_submit)

    p = ms.add_parser("status", parents=[common], help="inspect status of a submitted mission")
    p.add_argument("submission_id")
    p.set_defaults(func=cmd_status)

    p = ms.add_parser("list", parents=[common], help="list your submitted missions")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_list)

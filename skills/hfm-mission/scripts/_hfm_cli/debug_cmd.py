"""`hfm debug ...`: workspace, trajectory, artifact, and build-log observability."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from hfm_cli import config, http_client
from hfm_cli.output import die, emit_json_or_text


def _ctx(args: argparse.Namespace) -> tuple[str, dict[str, str]]:
    profile = getattr(args, "profile", None)
    tok, kind = config.resolve_token(profile, getattr(args, "api_key", None))
    if not tok:
        die("HFM API key or token required")
    base = config.hfm_api_base(profile, getattr(args, "api_base", None))
    return base, http_client.auth_headers(tok, kind, config.fingerprint(profile))


def cmd_debug(args: argparse.Namespace) -> int:
    base, hdrs = _ctx(args)
    act = args.debug_action

    if act == "ls":
        data = http_client.request_json(
            "GET", f"{base}/debug/ls", headers=hdrs,
            params={"target": args.target, "path": args.path or "", "depth": args.depth},
        )
        entries = data.get("entries") if isinstance(data, dict) else []
        lines = [f"workspace={data.get('workspace', args.target)} ({len(entries)} entries)"]
        for e in entries:
            kind = "d" if e.get("type") == "dir" else "-"
            lines.append(f"  {kind} {str(e.get('size', 0)):>10}  {e.get('path') or e.get('name')}")
        emit_json_or_text(data, "\n".join(lines))
        return 0

    if act == "read":
        data = http_client.request_json(
            "GET", f"{base}/debug/read", headers=hdrs,
            params={"target": args.target, "path": args.path, "tail": args.tail},
        )
        emit_json_or_text(data, str(data.get("content", "")))
        return 0

    if act == "traj":
        data = http_client.request_json(
            "GET", f"{base}/debug/traj", headers=hdrs,
            params={"target": args.target, "tail": args.tail},
        )
        emit_json_or_text(data, json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    if act == "artifacts":
        data = http_client.request_json(
            "GET", f"{base}/debug/artifacts", headers=hdrs,
            params={"target": args.target},
        )
        emit_json_or_text(data, json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    if act == "build-logs":
        params = {"buildId": args.build, "tail": args.tail} if args.build else {"taskId": args.target, "tail": args.tail}
        data = http_client.request_json("GET", f"{base}/debug/build-logs", headers=hdrs, params=params)
        logs = data.get("logs") if isinstance(data, dict) else []
        text = "\n".join(logs) if isinstance(logs, list) else str(logs)
        emit_json_or_text(data, text)
        return 0

    if act == "task":
        data = http_client.request_json("GET", f"{base}/debug/task/{args.task_id}", headers=hdrs)
        emit_json_or_text(data, json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    die(f"unknown debug action: {act}")
    return 2


def add_parser(sub, common: argparse.ArgumentParser) -> None:
    dp = sub.add_parser("debug", help="inspect remote task workspaces, logs, trajectories, and artifacts")
    ds = dp.add_subparsers(dest="debug_action", required=True, metavar="ACTION")

    p = ds.add_parser("ls", parents=[common], help="list files in a task/session/live workspace")
    p.add_argument("target", help="task:<id>, live:<slug>, or session_<id>")
    p.add_argument("path", nargs="?", default="")
    p.add_argument("-L", "--depth", type=int, default=2)
    p.set_defaults(func=cmd_debug)

    p = ds.add_parser("read", parents=[common], help="read a file from a workspace")
    p.add_argument("target")
    p.add_argument("path")
    p.add_argument("--tail", type=int, default=200)
    p.set_defaults(func=cmd_debug)

    p = ds.add_parser("traj", parents=[common], help="show agent trajectory / recent logs")
    p.add_argument("target")
    p.add_argument("--tail", type=int, default=100)
    p.set_defaults(func=cmd_debug)

    p = ds.add_parser("artifacts", parents=[common], help="read verifier reward.json & verifier_error.json")
    p.add_argument("target")
    p.set_defaults(func=cmd_debug)

    p = ds.add_parser("build-logs", parents=[common], help="fetch Harbor image build logs")
    p.add_argument("target", nargs="?", help="task id")
    p.add_argument("--build", help="build id")
    p.add_argument("--tail", type=int, default=200)
    p.set_defaults(func=cmd_debug)

    p = ds.add_parser("task", parents=[common], help="full diagnostic snapshot of a task")
    p.add_argument("task_id")
    p.set_defaults(func=cmd_debug)

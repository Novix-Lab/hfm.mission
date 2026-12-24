"""`hfm live ...`, `hfm watch`, `hfm result`: Live track & task observability."""
from __future__ import annotations

import argparse
import json
import time
from typing import Any

from hfm_cli import config, http_client
from hfm_cli.output import EXIT_FAILED, JSON_MODE, die, dump, emit_json_or_text


def _ctx(args: argparse.Namespace) -> tuple[str, str, dict[str, str]]:
    profile_name = getattr(args, "profile", None)
    api_ov = getattr(args, "api_base", None)
    key_ov = getattr(args, "api_key", None)
    tok, kind = config.resolve_token(profile_name, key_ov)
    hfm_base = config.hfm_api_base(profile_name, api_ov)
    plat_base = config.platform_api_base(profile_name, api_ov)
    hdrs = http_client.auth_headers(tok, kind, config.fingerprint(profile_name))
    return hfm_base, plat_base, hdrs


def cmd_live(args: argparse.Namespace) -> int:
    _, plat_base, hdrs = _ctx(args)
    # Public /discovery/live/* endpoints are anonymous-readable; never send hfm_... keys
    # outside /api/hfm/v1/** (enforced by bidirectional auth isolation).
    pub_hdrs = {
        k: v for k, v in hdrs.items()
        if k.lower() not in ("authorization", "x-hfm-api-key", "token")
    }
    if hdrs.get("token") and not str(hdrs["token"]).startswith("hfm_"):
        pub_hdrs["token"] = hdrs["token"]
    action = args.live_action
    if action == "list":
        data = http_client.request_json("GET", f"{plat_base}/discovery/live/list", headers=pub_hdrs)
        if JSON_MODE:
            dump(data)
            return 0
        items = data if isinstance(data, list) else (data.get("items") or data.get("lives") or [])
        if not items:
            print("(no public lives)")
            return 0
        print(f"{'ID':<6} {'SLUG':<32} {'STATUS':<10} {'TAG':<14} {'TITLE'}")
        for it in items:
            tid = it.get("trackId") or it.get("id") or ""
            print(f"{str(tid):<6} {str(it.get('slug','')):<32} {str(it.get('runtimeStatus') or it.get('status','')):<10} "
                  f"{str(it.get('tag','')):<14} {str(it.get('title',''))[:50]}")
        return 0

    slug = args.slug
    params: dict[str, Any] = {"source": slug}
    if action == "tasks" and getattr(args, "task_id", None):
        url = f"{plat_base}/discovery/live/task"
        params["taskId"] = args.task_id
    else:
        url = f"{plat_base}/discovery/live/{action}"
    data = http_client.request_json("GET", url, headers=pub_hdrs, params=params)
    emit_json_or_text(data, json.dumps(data, indent=2, ensure_ascii=False))
    return 0


def _get_task(hfm_base: str, hdrs: dict[str, str], task_id: str) -> dict[str, Any]:
    return http_client.request_json("GET", f"{hfm_base}/tasks/{task_id}", headers=hdrs)


def _format_task_summary(task: dict[str, Any]) -> str:
    hr = task.get("harborResult") or {}
    lines = [
        f"Task #{task.get('id')}  status={task.get('status')}  phase={task.get('harborPhase') or '-'}  slug={task.get('harborSlug') or '-'}",
    ]
    if hr:
        for k in ("reward", "visibleReward", "cleanReward", "cleanVerifyStatus", "verifierError", "failureReason"):
            if hr.get(k) is not None:
                lines.append(f"  {k}: {hr[k]}")
    if task.get("errorCode") or task.get("errorInfo"):
        lines.append(f"  error: code={task.get('errorCode')} info={task.get('errorInfo')}")
    if task.get("harborImageRepository") and task.get("harborImageDigest"):
        lines.append(f"  image: {task['harborImageRepository']}@{task['harborImageDigest']}")
    return "\n".join(lines)


def cmd_result(args: argparse.Namespace) -> int:
    hfm_base, _, hdrs = _ctx(args)
    if "Authorization" not in hdrs:
        die("HFM API key or token required")
    task = _get_task(hfm_base, hdrs, args.task_id)
    emit_json_or_text(task, _format_task_summary(task))
    return EXIT_FAILED if task.get("status") == "error" else 0


def cmd_watch(args: argparse.Namespace) -> int:
    hfm_base, _, hdrs = _ctx(args)
    if "Authorization" not in hdrs:
        die("HFM API key or token required")
    deadline = time.monotonic() + args.timeout
    last = None
    while True:
        task = _get_task(hfm_base, hdrs, args.task_id)
        status, phase = task.get("status"), task.get("harborPhase")
        steps = task.get("steps") if isinstance(task.get("steps"), list) else []
        cur = (status, phase, len(steps))
        if cur != last:
            if JSON_MODE:
                print(json.dumps({"event": "status", "task": args.task_id, "status": status, "phase": phase, "steps": len(steps)},
                                 ensure_ascii=False), flush=True)
            else:
                print(f"WATCH task={args.task_id} status={status} phase={phase or '-'} steps={len(steps)}", flush=True)
            last = cur
        if status == "error":
            emit_json_or_text(task, _format_task_summary(task))
            return EXIT_FAILED
        if status == "finish" and phase not in ("building", "running", "verifying"):
            emit_json_or_text(task, _format_task_summary(task))
            return 0
        if time.monotonic() >= deadline:
            die(f"task {args.task_id} still {status}/{phase} after {args.timeout}s", EXIT_FAILED)
        time.sleep(args.interval)


def add_parser(sub, common: argparse.ArgumentParser) -> None:
    lp = sub.add_parser("live", help="observe HFM Live tracks (list, overview, board, tasks, experiments, trees, milestone)")
    ls = lp.add_subparsers(dest="live_action", required=True, metavar="ACTION")

    p = ls.add_parser("list", parents=[common], help="list public Live tracks")
    p.set_defaults(func=cmd_live)

    for act, hlp in (
        ("overview", "overview of a Live track"),
        ("board", "leaderboard & best proposals"),
        ("tasks", "tasks of a Live track"),
        ("experiments", "experiments & scores"),
        ("trees", "idea tree"),
        ("milestone", "Progress Map snapshot & verified milestone updates"),
    ):
        p = ls.add_parser(act, parents=[common], help=hlp)
        p.add_argument("slug")
        if act == "tasks":
            p.add_argument("--task-id")
        p.set_defaults(func=cmd_live)

    p = sub.add_parser("watch", parents=[common], help="follow a task until completion")
    p.add_argument("task_id")
    p.add_argument("--interval", type=float, default=15.0)
    p.add_argument("--timeout", type=float, default=7200.0)
    p.set_defaults(func=cmd_watch)

    p = sub.add_parser("result", parents=[common], help="fetch final status & reward of a task")
    p.add_argument("task_id")
    p.set_defaults(func=cmd_result)

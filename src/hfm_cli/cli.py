"""Unified `hfm` CLI entrypoint.

    hfm auth    set-key | login | keys | profiles | whoami   manage HFM API keys & named profiles
    hfm mission init | sync | lint | test | pack | inspect | preview | submit | status | list
    hfm preview <dir-or-.mission>                   visualize a mission locally on localhost (HTML)
    hfm asset   push | list | delete                stage large datasets/models to HFM asset staging
    hfm live    list | overview | board | tasks | experiments | trees
    hfm watch   <task_id>                           follow a task to completion
    hfm result  <task_id>                           inspect final task score & image
    hfm debug   ls | read | traj | artifacts | build-logs | task
"""
from __future__ import annotations

import argparse
import getpass
import sys

from hfm_cli import FORMAT_VERSION, __version__, asset_cmd, config, debug_cmd, http_client, live_cmd, mission_cmd, output
from hfm_cli.output import EXIT_FAILED, CliError, die, emit_json_or_text, note, prog


def cmd_version(args: argparse.Namespace) -> int:
    profile_name = config.active_profile_name(args.profile)
    try:
        api_base = config.hfm_api_base(args.profile, args.api_base)
    except config.ConfigError:
        api_base = "(unconfigured)"
    info = {
        "version": __version__,
        "format_version": FORMAT_VERSION,
        "profile": profile_name,
        "hfm_api_base": api_base,
        "config": str(config.config_path()),
    }
    emit_json_or_text(info, "\n".join(f"{k}: {v}" for k, v in info.items()))
    return 0


def cmd_auth(args: argparse.Namespace) -> int:
    act = args.auth_action
    profile_name = config.active_profile_name(args.profile)

    if act == "profiles":
        data = config.list_profiles()
        lines = [f"{'':2} {'PROFILE':<16} {'AUTH':<10} {'HOST'}"]
        for item in data["profiles"]:
            mark = "*" if item["active"] else " "
            suffix = " (default)" if item["default"] else ""
            lines.append(f"{mark:2} {item['profile']:<16} {item['auth']:<10} {item['host'] or '(unconfigured)'}{suffix}")
        emit_json_or_text(data, "\n".join(lines))
        return 0

    if act == "set-key":
        key = args.key.strip()
        if not key:
            die("API key cannot be empty")
        values = {"api_key": key}
        if args.api_base:
            values["host"] = config.host_base(args.profile, args.api_base)
        path = config.save_profile(profile_name, values, set_default=args.default)
        saved_host = None
        try:
            saved_host = config.host_base(profile_name, args.api_base)
        except config.ConfigError:
            note(f"note: profile {profile_name!r} has no host yet; pass --api-base <url> to bind an endpoint")
        emit_json_or_text(
            {"profile": profile_name, "host": saved_host, "config": str(path), "key_prefix": key[:12] + "..."},
            f"saved HFM key ({key[:12]}...) for profile={profile_name}"
            + (f" ({saved_host})" if saved_host else "")
            + f" in {path}",
        )
        return 0

    if act == "login":
        email = args.email or (input("email: ").strip() if sys.stdin.isatty() else "")
        password = args.password or (getpass.getpass("password: ") if sys.stdin.isatty() else "")
        if not email or not password:
            die("login requires --email and --password")
        plat_base = config.platform_api_base(args.profile, args.api_base)
        fp = config.fingerprint(args.profile)
        hdrs = http_client.auth_headers("", "", fp)
        token = http_client.request_json(
            "POST", f"{plat_base}/user/login", headers=hdrs,
            payload={"email": email, "password": password, "userChannel": "email"},
        )
        if not isinstance(token, str) or not token:
            die("login succeeded but returned empty token", EXIT_FAILED)
        # Optionally mint an HFM API key immediately if requested
        saved = {"token": token, "fingerprint": fp}
        if args.api_base:
            saved["host"] = config.host_base(args.profile, args.api_base)
        path = config.save_profile(profile_name, saved, set_default=args.default)
        emit_json_or_text(
            {"profile": profile_name, "email": email, "config": str(path)},
            f"logged in as {email} on profile={profile_name}; saved to {path}",
        )
        return 0

    if act == "whoami":
        tok, kind = config.resolve_token(args.profile, args.api_key)
        if not tok:
            die("not authenticated. Run `hfm auth set-key <hfm_...>` or `hfm auth login`.")
        base = config.hfm_api_base(args.profile, args.api_base)
        hdrs = http_client.auth_headers(tok, kind, config.fingerprint(args.profile))
        data = http_client.request_json("GET", f"{base}/auth/whoami", headers=hdrs)
        emit_json_or_text(
            data,
            f"user_id={data.get('userId')} email={data.get('email') or '-'} "
            f"auth_kind={data.get('authKind')} "
            f"scopes={','.join(data.get('scopes') or [])}",
        )
        return 0

    if act == "create-key":
        tok, kind = config.resolve_token(args.profile, args.api_key)
        if not tok:
            die("login token required to mint an HFM API key (`hfm auth login` first)")
        base = config.hfm_api_base(args.profile, args.api_base)
        hdrs = http_client.auth_headers(tok, kind, config.fingerprint(args.profile))
        data = http_client.request_json(
            "POST", f"{base}/tokens", headers=hdrs,
            payload={"name": args.name, "expiresDays": args.expires_days},
        )
        if args.save and data.get("apiKey"):
            config.save_profile(profile_name, {"api_key": data["apiKey"]}, set_default=False)
        emit_json_or_text(
            data,
            f"created HFM API key (shown once): {data.get('apiKey')}\n"
            f"id={data.get('id')} prefix={data.get('tokenPrefix')} scopes={','.join(data.get('scopes') or [])} "
            f"expires_at={data.get('expiresAt')}",
        )
        return 0

    if act == "list-keys":
        tok, kind = config.resolve_token(args.profile, args.api_key)
        if not tok:
            die("not authenticated")
        base = config.hfm_api_base(args.profile, args.api_base)
        hdrs = http_client.auth_headers(tok, kind, config.fingerprint(args.profile))
        data = http_client.request_json("GET", f"{base}/tokens", headers=hdrs)
        items = data if isinstance(data, list) else (data.get("items") or [])
        lines = [f"{'ID':<6} {'PREFIX':<18} {'NAME':<20} {'STATUS':<10} {'EXPIRES'}"]
        for it in items:
            lines.append(
                f"{str(it.get('id','')):<6} {str(it.get('tokenPrefix','')):<18} {str(it.get('name','')):<20} "
                f"{str(it.get('status','')):<10} {str(it.get('expiresAt') or '-')}"
            )
        emit_json_or_text(data, "\n".join(lines) if items else "(no HFM API keys)")
        return 0

    if act == "revoke-key":
        tok, kind = config.resolve_token(args.profile, args.api_key)
        if not tok:
            die("not authenticated")
        base = config.hfm_api_base(args.profile, args.api_base)
        hdrs = http_client.auth_headers(tok, kind, config.fingerprint(args.profile))
        data = http_client.request_json("DELETE", f"{base}/tokens/{args.token_id}", headers=hdrs)
        emit_json_or_text(data, f"revoked HFM API key #{args.token_id}")
        return 0

    die(f"unknown auth action: {act}")
    return 2


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="machine-readable JSON output")
    common.add_argument("--profile", dest="profile", default=argparse.SUPPRESS,
                        help="named profile from ~/.config/hfm/config.toml (default: prod)")
    common.add_argument("--env", dest="profile", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    common.add_argument("--api-base", default=argparse.SUPPRESS, help="override HFM host / API base URL")
    common.add_argument("--api-key", default=argparse.SUPPRESS, help="override HFM_API_KEY")

    parser = argparse.ArgumentParser(
        prog=prog(),
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--json", action="store_true", default=False, help=argparse.SUPPRESS)
    parser.add_argument("--profile", dest="profile", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--env", dest="profile", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--api-base", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--api-key", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--version", action="version", version=f"hfm {__version__} (.mission v{FORMAT_VERSION})")

    sub = parser.add_subparsers(dest="group", required=True, metavar="GROUP")

    p = sub.add_parser("version", parents=[common], help="print version, format version, and active endpoints")
    p.set_defaults(func=cmd_version)

    ap = sub.add_parser("auth", help="authenticate, mint/revoke HFM API keys, and manage profiles")
    asub = ap.add_subparsers(dest="auth_action", required=True, metavar="ACTION")

    q = asub.add_parser("set-key", parents=[common], help="save an HFM API key (hfm_...) to ~/.config/hfm/config.toml")
    q.add_argument("key")
    q.add_argument("--default", action="store_true", help="set this profile as default")
    q.set_defaults(func=cmd_auth)

    q = asub.add_parser("login", parents=[common], help="log in with email/password to HFM")
    q.add_argument("--email")
    q.add_argument("--password")
    q.add_argument("--default", action="store_true", help="set this profile as default")
    q.set_defaults(func=cmd_auth)

    q = asub.add_parser("profiles", parents=[common], help="list configured profiles in ~/.config/hfm/config.toml")
    q.set_defaults(func=cmd_auth)

    q = asub.add_parser("whoami", parents=[common], help="verify current HFM identity and scopes")
    q.set_defaults(func=cmd_auth)

    q = asub.add_parser("create-key", parents=[common], help="self-serve mint a new HFM API key (hfm_...)")
    q.add_argument("--name", default="cli-default")
    q.add_argument("--expires-days", type=int, default=180)
    q.add_argument("--save", action="store_true", help="also save minted key to ~/.config/hfm/config.toml")
    q.set_defaults(func=cmd_auth)

    q = asub.add_parser("list-keys", parents=[common], help="list your HFM API keys")
    q.set_defaults(func=cmd_auth)

    q = asub.add_parser("revoke-key", parents=[common], help="revoke an HFM API key by id")
    q.add_argument("token_id")
    q.set_defaults(func=cmd_auth)

    mission_cmd.add_parser(sub, common)

    pp = sub.add_parser("preview", parents=[common], help="visualize a mission dir or .mission archive locally on localhost (HTML)")
    mission_cmd.add_preview_args(pp)
    pp.set_defaults(func=mission_cmd.cmd_preview)

    asset_cmd.add_parser(sub, common)
    live_cmd.add_parser(sub, common)
    debug_cmd.add_parser(sub, common)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    output.JSON_MODE = bool(getattr(args, "json", False))
    try:
        return int(args.func(args) or 0)
    except CliError as exc:
        note(f"{prog()}: {exc}")
        return exc.code
    except (ValueError, OSError, config.ConfigError) as exc:
        note(f"{prog()}: {exc}")
        return EXIT_FAILED
    except KeyboardInterrupt:
        return 130

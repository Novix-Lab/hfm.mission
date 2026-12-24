"""Configuration & authentication resolution for `hfm` CLI.

Precedence:
  1. Explicit CLI flags (--profile, --api-base, --api-key)
  2. Environment variables (HFM_API_KEY, HFM_API_BASE, HFM_PROFILE, NOVIX_TOKEN)
  3. Saved named profiles in ~/.config/hfm/config.toml (mode 0600)
"""
from __future__ import annotations

import json
import os
import re
import socket
import tomllib
from pathlib import Path
from typing import Mapping

DEFAULT_PROFILE = "prod"
DEFAULT_HOST = "https://hf-mission.com"
PROFILE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


class ConfigError(RuntimeError):
    pass


def config_path(env: Mapping[str, str] | None = None) -> Path:
    e = os.environ if env is None else env
    if e.get("HFM_CONFIG"):
        return Path(e["HFM_CONFIG"]).expanduser()
    xdg = e.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(xdg) / "hfm" / "config.toml"


def load_raw(env: Mapping[str, str] | None = None) -> dict:
    path = config_path(env)
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from None


def _dump_toml(data: dict) -> str:
    lines: list[str] = []
    for k, v in data.items():
        if isinstance(v, dict):
            continue
        if v is not None:
            lines.append(f"{k} = {json.dumps(v, ensure_ascii=False)}")
    for k, v in data.items():
        if not isinstance(v, dict):
            continue
        lines.append("")
        lines.append(f"[{k}]")
        for sk, sv in v.items():
            if sv is not None:
                lines.append(f"{sk} = {json.dumps(sv, ensure_ascii=False)}")
    return "\n".join(lines).strip() + "\n"


def validate_profile_name(profile: str) -> str:
    name = (profile or "").strip()
    if not PROFILE_NAME_RE.fullmatch(name):
        raise ConfigError(f"invalid profile name {profile!r}: use letters, digits, '-' or '_'")
    return name


def save_profile(profile: str, values: Mapping[str, str | None], *, set_default: bool = False,
                 env: Mapping[str, str] | None = None) -> Path:
    profile = validate_profile_name(profile)
    path = config_path(env)
    data = load_raw(env)
    if set_default or ("default_profile" not in data and "default_env" not in data):
        data["default_profile"] = profile
        data.pop("default_env", None)
    sec = data.setdefault(profile, {})
    if not isinstance(sec, dict):
        sec = {}
        data[profile] = sec
    for k, v in values.items():
        if v is not None and v != "":
            sec[k] = v
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(_dump_toml(data))
    os.chmod(path, 0o600)
    return path


def active_profile_name(override: str | None = None, env: Mapping[str, str] | None = None) -> str:
    e = os.environ if env is None else env
    if override:
        return validate_profile_name(override)
    for key in ("HFM_PROFILE", "HFM_ENV"):
        if e.get(key) and e[key].strip():
            return validate_profile_name(e[key].strip())
    saved = load_raw(e)
    chosen = saved.get("default_profile") or saved.get("default_env") or DEFAULT_PROFILE
    return str(chosen)


def list_profiles(env: Mapping[str, str] | None = None) -> dict:
    e = os.environ if env is None else env
    saved = load_raw(e)
    active = active_profile_name(None, e)
    default = str(saved.get("default_profile") or saved.get("default_env") or DEFAULT_PROFILE)
    profiles: list[dict] = []
    names = sorted({k for k, v in saved.items() if isinstance(v, dict)} | {DEFAULT_PROFILE})
    for name in names:
        sec = saved.get(name) if isinstance(saved.get(name), dict) else {}
        host = str(sec.get("host")).rstrip("/") if sec.get("host") else (DEFAULT_HOST if name == DEFAULT_PROFILE else None)
        auth = "api_key" if sec.get("api_key") else ("token" if sec.get("token") else "none")
        profiles.append({
            "profile": name,
            "host": host,
            "auth": auth,
            "default": name == default,
            "active": name == active,
        })
    return {"active": active, "default": default, "config": str(config_path(e)), "profiles": profiles}


def host_base(profile_override: str | None = None, api_base_override: str | None = None,
              env: Mapping[str, str] | None = None) -> str:
    e = os.environ if env is None else env
    if api_base_override:
        return api_base_override.rstrip("/").removesuffix("/api/hfm/v1").removesuffix("/api")
    if e.get("HFM_API_BASE"):
        return e["HFM_API_BASE"].rstrip("/").removesuffix("/api/hfm/v1").removesuffix("/api")
    name = active_profile_name(profile_override, e)
    saved = load_raw(e)
    prof = saved.get(name) if isinstance(saved.get(name), dict) else {}
    if prof.get("host"):
        return str(prof["host"]).rstrip("/")
    if name == DEFAULT_PROFILE:
        return DEFAULT_HOST
    raise ConfigError(
        f"profile {name!r} has no configured host; pass --api-base <url> or run "
        f"`hfm auth set-key <key> --profile {name} --api-base <url>`"
    )


def hfm_api_base(profile_override: str | None = None, api_base_override: str | None = None,
                 env: Mapping[str, str] | None = None) -> str:
    return host_base(profile_override, api_base_override, env) + "/api/hfm/v1"


def platform_api_base(profile_override: str | None = None, api_base_override: str | None = None,
                      env: Mapping[str, str] | None = None) -> str:
    return host_base(profile_override, api_base_override, env) + "/api"


def resolve_token(profile_override: str | None = None, key_override: str | None = None,
                  env: Mapping[str, str] | None = None) -> tuple[str, str]:
    """Return (token, token_kind) where token_kind is 'hfm_key' | 'platform_token' | ''."""
    e = os.environ if env is None else env
    for candidate in (
        key_override,
        e.get("HFM_API_KEY"),
        e.get("HFM_TOKEN"),
    ):
        if candidate and candidate.strip():
            tok = candidate.strip()
            return tok, ("hfm_key" if tok.startswith("hfm_") else "platform_token")
    name = active_profile_name(profile_override, e)
    saved = load_raw(e)
    prof = saved.get(name) if isinstance(saved.get(name), dict) else {}
    if prof.get("api_key"):
        tok = str(prof["api_key"]).strip()
        return tok, ("hfm_key" if tok.startswith("hfm_") else "platform_token")
    if prof.get("token"):
        tok = str(prof["token"]).strip()
        return tok, ("hfm_key" if tok.startswith("hfm_") else "platform_token")
    if e.get("NOVIX_TOKEN"):
        tok = e["NOVIX_TOKEN"].strip()
        return tok, ("hfm_key" if tok.startswith("hfm_") else "platform_token")
    return "", ""


def fingerprint(profile_override: str | None = None, env: Mapping[str, str] | None = None) -> str:
    e = os.environ if env is None else env
    if e.get("HFM_FINGERPRINT"):
        return e["HFM_FINGERPRINT"]
    saved = load_raw(e)
    name = active_profile_name(profile_override, e)
    prof = saved.get(name) if isinstance(saved.get(name), dict) else {}
    if prof.get("fingerprint"):
        return str(prof["fingerprint"])
    return f"hfm-cli-{socket.gethostname()}"

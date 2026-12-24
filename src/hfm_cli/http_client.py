"""Stdlib HTTP/HTTPS client, streaming multipart uploader, and presigned asset uploader."""
from __future__ import annotations

import json
import platform
import shutil
import socket
import ssl
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from hfm_cli import __version__
from hfm_cli.output import EXIT_FAILED, EXIT_UNREACHABLE, CliError, redact

USER_AGENT = f"hfm-cli/{__version__} ({platform.system().lower() or 'unknown'}; py{sys.version_info[0]}.{sys.version_info[1]})"


class ApiError(CliError):
    def __init__(self, message: str, status: int = 0, body: Any = None):
        super().__init__(message, EXIT_FAILED)
        self.status = status
        self.body = body


class UnreachableError(CliError):
    def __init__(self, message: str):
        super().__init__(message, EXIT_UNREACHABLE)


class Multipart:
    """Streaming multipart/form-data backed by a temporary file (handles large .mission archives)."""

    def __init__(self) -> None:
        self.boundary = "----hfmcli" + uuid.uuid4().hex
        self._fh = tempfile.TemporaryFile()

    def _head(self, name: str, filename: str | None, content_type: str | None) -> None:
        disp = f'form-data; name="{name}"' + (f'; filename="{filename}"' if filename else "")
        lines = [f"--{self.boundary}", f"Content-Disposition: {disp}"]
        if content_type:
            lines.append(f"Content-Type: {content_type}")
        self._fh.write(("\r\n".join(lines) + "\r\n\r\n").encode("utf-8"))

    def field(self, name: str, value: str | bytes, content_type: str | None = None) -> "Multipart":
        self._head(name, None, content_type)
        self._fh.write(value.encode("utf-8") if isinstance(value, str) else value)
        self._fh.write(b"\r\n")
        return self

    def file(self, name: str, path: str | Path, content_type: str = "application/octet-stream",
             filename: str | None = None) -> "Multipart":
        p = Path(path)
        self._head(name, filename or p.name, content_type)
        with p.open("rb") as src:
            shutil.copyfileobj(src, self._fh, 1024 * 1024)
        self._fh.write(b"\r\n")
        return self

    def finish(self) -> tuple[Any, dict[str, str]]:
        self._fh.write(f"--{self.boundary}--\r\n".encode("utf-8"))
        length = self._fh.tell()
        self._fh.seek(0)
        return self._fh, {
            "Content-Type": f"multipart/form-data; boundary={self.boundary}",
            "Content-Length": str(length),
        }

    def close(self) -> None:
        self._fh.close()


def _ssl_context(url: str):
    if url.startswith("https://"):
        return ssl.create_default_context()
    return None


def auth_headers(token: str, token_kind: str, fingerprint: str, *, extra: Mapping[str, str] | None = None) -> dict[str, str]:
    hdrs: dict[str, str] = {
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
        "fingerprint": fingerprint,
    }
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
        if token_kind != "hfm_key":
            hdrs["token"] = token
            hdrs["authtoken"] = token
    if extra:
        hdrs.update(extra)
    return hdrs


def request_raw(method: str, url: str, *, headers: Mapping[str, str] | None = None,
                data: Any = None, params: Mapping[str, Any] | None = None,
                timeout: float = 120.0) -> tuple[int, bytes, Mapping[str, str]]:
    if params:
        clean = {k: str(v) for k, v in params.items() if v is not None}
        if clean:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}{urlencode(clean)}"
    hdrs = {"User-Agent": USER_AGENT, **(headers or {})}
    req = Request(url, data=data, headers=hdrs, method=method)
    ctx = _ssl_context(url)
    try:
        with urlopen(req, context=ctx, timeout=timeout) as resp:
            return int(resp.status), resp.read(), dict(resp.headers.items())
    except HTTPError as exc:
        body = exc.read()
        return int(exc.code), body, dict(exc.headers.items()) if exc.headers else {}
    except (URLError, TimeoutError, ConnectionError, socket.timeout) as exc:
        reason = getattr(exc, "reason", exc)
        raise UnreachableError(f"{method} {redact(url)} -> {reason}") from None


def request_json(method: str, url: str, *, headers: Mapping[str, str] | None = None,
                 payload: Any = None, params: Mapping[str, Any] | None = None,
                 timeout: float = 120.0) -> Any:
    hdrs = dict(headers or {})
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json; charset=utf-8")
    status, raw, _ = request_raw(method, url, headers=hdrs, data=data, params=params, timeout=timeout)
    return unwrap_response(method, url, status, raw)


def post_multipart(url: str, form: Multipart, *, headers: Mapping[str, str] | None = None,
                   params: Mapping[str, Any] | None = None, timeout: float = 600.0) -> Any:
    try:
        body, form_hdrs = form.finish()
        hdrs = dict(headers or {})
        hdrs.pop("Content-Type", None)
        hdrs.pop("content-type", None)
        hdrs.update(form_hdrs)
        status, raw, _ = request_raw("POST", url, headers=hdrs, data=body, params=params, timeout=timeout)
        return unwrap_response("POST", url, status, raw)
    finally:
        form.close()


def put_file_presigned(url: str, path: Path, *, headers: Mapping[str, str] | None = None,
                       timeout: float = 1800.0) -> Mapping[str, str]:
    size = path.stat().st_size
    hdrs = {"Content-Length": str(size), **(headers or {})}
    with path.open("rb") as fh:
        status, raw, resp_hdrs = request_raw("PUT", url, headers=hdrs, data=fh, timeout=timeout)
    if not 200 <= status < 300:
        raise ApiError(f"asset upload failed (HTTP {status}): {raw.decode('utf-8', errors='replace')[:400]}", status=status)
    return resp_hdrs


def unwrap_response(method: str, url: str, status: int, raw: bytes) -> Any:
    text = raw.decode("utf-8", errors="replace")
    parsed: Any = None
    if text.strip():
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
    if status >= 400:
        msg = text[:400]
        if isinstance(parsed, dict):
            msg = str(parsed.get("message") or parsed.get("detail") or parsed.get("error") or msg)
        raise ApiError(f"{method} {redact(url)} -> HTTP {status}: {msg}", status=status, body=parsed)
    if isinstance(parsed, dict) and "code" in parsed and str(parsed.get("code")) not in ("0", "None", ""):
        msg = str(parsed.get("message") or parsed.get("error") or text[:400])
        raise ApiError(f"{method} {redact(url)} -> code={parsed.get('code')}: {msg}", status=status, body=parsed)
    if isinstance(parsed, dict) and "result" in parsed and "code" in parsed:
        return parsed["result"]
    return parsed if parsed is not None else text

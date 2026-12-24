"""Structured output, exit codes, and secret redaction for hfm CLI."""
from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_SIZE_LIMIT = 3
EXIT_UNREACHABLE = 4

JSON_MODE = False

_BEARER_RE = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+")
_HFM_KEY_RE = re.compile(r"\bhfm_[A-Za-z0-9_-]{8,}\b")
_URL_CRED_RE = re.compile(r"(://)[^:@/\s]+:[^@/\s]+@")


class CliError(RuntimeError):
    def __init__(self, message: str, code: int = EXIT_USAGE):
        super().__init__(message)
        self.code = code


def prog() -> str:
    base = os.path.basename(sys.argv[0] or "hfm")
    return base if base else "hfm"


def redact(text: str) -> str:
    text = _BEARER_RE.sub(r"\1***", text or "")
    text = _HFM_KEY_RE.sub("hfm_***", text)
    text = _URL_CRED_RE.sub(r"\1***:***@", text)
    return text


def note(msg: str) -> None:
    print(redact(msg), file=sys.stderr)


def die(msg: str, code: int = EXIT_USAGE) -> None:
    raise CliError(msg, code)


def dump(data: Any, *, out=None) -> None:
    stream = out or sys.stdout
    print(json.dumps(data, indent=2, ensure_ascii=False), file=stream)


def emit_json_or_text(data: Any, text: str) -> None:
    if JSON_MODE:
        dump(data)
    else:
        print(text)

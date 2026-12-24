#!/usr/bin/env python3
"""Sync src/hfm_cli -> skills/hfm-mission/scripts/_hfm_cli so `npx skills add Novix-Lab/hfm.mission`
ships a 100% self-contained, zero-dependency `hfm` CLI inside the installed skill directory."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "hfm_cli"
DST = ROOT / "skills" / "hfm-mission" / "scripts" / "_hfm_cli"
LAUNCHER = ROOT / "skills" / "hfm-mission" / "scripts" / "hfm"

LAUNCHER_CODE = """#!/usr/bin/env python3
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_SCRIPT_DIR))
import _hfm_cli  # noqa: E402
sys.modules["hfm_cli"] = _hfm_cli
for _mod_path in sorted((_SCRIPT_DIR / "_hfm_cli").glob("*.py")):
    if _mod_path.name == "__init__.py":
        continue
    # Submodule imports resolve via hfm_cli.__path__
from hfm_cli.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
"""


def tree_hashes(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not root.is_dir():
        return out
    for p in sorted(root.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def sync() -> None:
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True, exist_ok=True)
    for p in sorted(SRC.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        rel = p.relative_to(SRC)
        target = DST / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
    LAUNCHER.write_text(LAUNCHER_CODE, encoding="utf-8")
    os.chmod(LAUNCHER, 0o755)
    print(f"synced {len(tree_hashes(DST))} modules -> {DST}")


def check() -> int:
    src_h = tree_hashes(SRC)
    dst_h = tree_hashes(DST)
    if src_h != dst_h:
        print("ERROR: skills/hfm-mission/scripts/_hfm_cli is out of sync with src/hfm_cli; run scripts/sync_skill_bundle.py", file=sys.stderr)
        return 1
    if not LAUNCHER.is_file() or LAUNCHER.read_text(encoding="utf-8") != LAUNCHER_CODE:
        print("ERROR: skills/hfm-mission/scripts/hfm launcher is out of sync", file=sys.stderr)
        return 1
    print(f"OK: {len(dst_h)} bundled modules match src/hfm_cli")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        return check()
    sync()
    return 0


if __name__ == "__main__":
    sys.exit(main())

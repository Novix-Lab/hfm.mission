#!/usr/bin/env python3
"""Starter solver: puts each item into its own bin (valid but low utilization)."""
import json
from pathlib import Path

def main() -> None:
    inst = json.loads(Path("data/instance.json").read_text(encoding="utf-8"))
    bins = [[i] for i in range(len(inst["weights"]))]
    Path("submission.json").write_text(json.dumps({"bins": bins}), encoding="utf-8")

if __name__ == "__main__":
    main()

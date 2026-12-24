#!/usr/bin/env python3
"""Starter predictor: predicts constant mean of training y."""
import json
from pathlib import Path

def main() -> None:
    dev = json.loads(Path("data/dev.json").read_text(encoding="utf-8"))["train"]
    xs = json.loads(Path("data/test_x.json").read_text(encoding="utf-8"))["x"]
    mean_y = sum(p["y"] for p in dev) / len(dev)
    Path("predictions.json").write_text(json.dumps({"y_pred": [mean_y for _ in xs]}), encoding="utf-8")

if __name__ == "__main__":
    main()

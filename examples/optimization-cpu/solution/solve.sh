#!/usr/bin/env bash
set -euo pipefail
python3 - <<'PY'
import json
from pathlib import Path

inst = json.loads(Path("data/instance.json").read_text(encoding="utf-8"))
weights = inst["weights"]
cap = inst["capacity"]
order = sorted(range(len(weights)), key=lambda i: weights[i], reverse=True)
bins = []
loads = []
for idx in order:
    w = weights[idx]
    placed = False
    for b_idx, load in enumerate(loads):
        if load + w <= cap:
            bins[b_idx].append(idx)
            loads[b_idx] += w
            placed = True
            break
    if not placed:
        bins.append([idx])
        loads.append(w)
Path("submission.json").write_text(json.dumps({"bins": bins}), encoding="utf-8")
PY

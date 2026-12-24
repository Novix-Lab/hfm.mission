#!/usr/bin/env bash
set -euo pipefail
python3 - <<'PY'
import json
from pathlib import Path

# Fit exact quadratic y = a*x^2 + b*x + c from dev.json via normal equations (stdlib only)
dev = json.loads(Path("data/dev.json").read_text(encoding="utf-8"))["train"]
xs_eval = json.loads(Path("data/test_x.json").read_text(encoding="utf-8"))["x"]

# 3x3 normal equations
def solve3(A, b):
    M = [row[:] + [bv] for row, bv in zip(A, b)]
    for i in range(3):
        piv = max(range(i, 3), key=lambda r: abs(M[r][i]))
        M[i], M[piv] = M[piv], M[i]
        div = M[i][i]
        M[i] = [v / div for v in M[i]]
        for r in range(3):
            if r != i:
                f = M[r][i]
                M[r] = [M[r][c] - f * M[i][c] for c in range(4)]
    return [M[i][3] for i in range(3)]

A = [[0.0]*3 for _ in range(3)]
b = [0.0]*3
for pt in dev:
    x, y = float(pt["x"]), float(pt["y"])
    phi = [x*x, x, 1.0]
    for i in range(3):
        b[i] += phi[i] * y
        for j in range(3):
            A[i][j] += phi[i] * phi[j]

c2, c1, c0 = solve3(A, b)
preds = [c2*x*x + c1*x + c0 for x in xs_eval]
Path("predictions.json").write_text(json.dumps({"y_pred": preds}), encoding="utf-8")
PY

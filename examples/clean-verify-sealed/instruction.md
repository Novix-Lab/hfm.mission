# Held-out Regression Calibration

## Problem

`/app/data/dev.json` contains `(x, y)` training pairs and `/app/data/test_x.json` contains evaluation inputs `x`.
Implement `/app/predict.py` so that running `python3 /app/predict.py` outputs `/app/predictions.json` as `{"y_pred": [...]}` aligned with `test_x.json`.

## Metric

`reward = max(0.0, 1.0 - MAE / 10.0)` evaluated against the held-out ground truth in a clean verification sandbox.

## Verification

Run `HARBOR_VERIFIER_LOG_DIR=$PWD/logs/verifier bash tests/test.sh` to check your submission locally (if hidden labels are present in authoring mode). Final platform scoring runs in a clean sandbox with sealed hidden labels. Never write `reward.json` manually.

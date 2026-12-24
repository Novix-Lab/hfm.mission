# Weighted Bin Packing Efficiency

## Problem

`/app/data/instance.json` contains a list of weighted items (`weights`) and a bin `capacity`.
Assign every item index `0..N-1` to a bin such that the sum of item weights in every bin is `<= capacity`.

Write your solution to `/app/submission.json` as:

```json
{"bins": [[0, 3], [1, 2], ...]}
```

## Metric

If the assignment is valid (every item appears exactly once and no bin exceeds `capacity`), the primary score `reward` is:

$$\text{reward} = \frac{\lceil \sum w_i / C \rceil}{\text{num\_bins}}$$

Invalid or missing submissions score `0.0`.

## Verification

Run the verifier yourself from `/app`:

```bash
HARBOR_VERIFIER_LOG_DIR=$PWD/logs/verifier bash tests/test.sh
```

The verifier writes `logs/verifier/reward.json` containing `"reward"`. Do not write `reward.json` manually.

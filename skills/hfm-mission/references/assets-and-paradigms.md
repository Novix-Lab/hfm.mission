# Large External Assets (`[[assets]]`) & Paradigms

## 1. Large Datasets & Pretrained Models (`[[assets]]`)

Do not bundle multi-hundred-MB or multi-GB datasets/weights inside `.mission` archives. Instead:

```bash
hfm asset push ./my_dataset_dir --id my-dataset-v1 --kind dataset --visibility public --mission-dir ./my-mission
```

This hashes the asset (SHA-256), deduplicates against HFM asset staging, uploads via presigned URL (quota: 100 GB/user, 14-day TTL for unlinked assets), and appends an entry to `mission.toml`:

```toml
[[assets]]
id = "my-dataset-v1"
kind = "dataset"                                   # dataset | model
visibility = "public"                              # public | hidden
mount_path = "/mnt/mission/datasets/my-dataset-v1" # MUST start with /mnt/mission/
sha256 = "<64-hex>"
size_bytes = 123456789
extract = true
source = "oss://<hfm-staging-bucket>/cas/sha256/<sha256>/my-dataset-v1.tar.gz"
local_path = "/abs/path/to/my_dataset_dir"         # used by `hfm mission test`; stripped in sealed/public views
```

- Public HuggingFace / HTTPS sources can also be declared directly with `source = "hf://org/repo@<commit>"` or `source = "https://..."` + locked `sha256`.
- `visibility = "hidden"` requires `[mission].verify_mode = "clean-sandbox"`. On HFM, hidden assets materialize into isolated read-only storage mounted ONLY inside the clean-verify container, never inside the participant sandbox.
- Local Docker testing (`hfm mission test`) mounts `local_path` read-only at `mount_path`, matching HFM's production mount path identically.

## 2. Paradigms (`[mission].paradigm`)

- **`opt`** (default — scalar optimization): Numeric `reward` with `metric`, `direction` (`maximize`|`minimize`), measured `baseline`, and improving `threshold` (or `mode = "noise-aware"` with `noise_margin` + `noise_evidence`).
- **`milestone`** (decomposed milestone verifier / Progress Map): Cumulative Progress Map (e.g., formal proofs / factoring certificates) with `[milestone]` config and `milestone/seed/{nodes,records}.jsonl`, honoring `MILESTONE_SNAPSHOT` and `entries_file` (`milestone_entries.json`) in `tests/test.sh`. Displayed on HFM Live as **Progress Map / 进度地图**.

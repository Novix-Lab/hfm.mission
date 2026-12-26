# Unified `hfm` CLI Workflow & Observability

`hfm` is the unified CLI for HFM (`https://hf-mission.com`). Use `--profile <name>` (or `HFM_PROFILE` / `HFM_API_BASE`) to switch between named profiles saved in `~/.config/hfm/config.toml`.

## Authentication & Profiles
```bash
# Registered HFM users: save your self-serve hfm_... API key for prod (default)
hfm auth set-key hfm_xxxxxxxx --default

# Optional: configure a custom named profile pointing at another HFM endpoint
hfm auth set-key hfm_xxxxxxxx --profile staging --api-base https://staging.example.com
hfm auth profiles
hfm --profile staging auth whoami

# Or log in with email/password and mint a scoped hfm_... API key
hfm auth login --email you@example.com --default
hfm auth create-key --name my-coding-agent --save
hfm auth whoami
```

## Authoring, Previewing, Testing & Submitting
```bash
hfm mission init my-slug --paradigm opt --tag materials
# Or for a Milestone / Progress Map mission:
hfm mission init my-math-slug --paradigm milestone --tag math
hfm mission sync ./my-slug
hfm mission lint ./my-slug --allow-unmeasured
hfm mission test ./my-slug --update-baseline
hfm mission lint ./my-slug

# Visualize locally on http://127.0.0.1:8787 (supports dir or .mission archive, live reload on refresh)
hfm preview ./my-slug
hfm mission preview ./my-slug --port 8787 --open
hfm preview ./my-slug --no-serve --out my-slug.preview.html

hfm mission pack ./my-slug --view authoring --out my-slug.mission
hfm mission inspect my-slug.mission
hfm preview my-slug.mission
hfm mission submit my-slug.mission [--proposal-id 123] [--notes "Offline verified"]
hfm mission list
hfm mission status <submission_id>
```

## Large Assets (HFM Asset Staging)
```bash
hfm asset push ./data/train --id train-v1 --kind dataset --visibility public --mission-dir ./my-slug
hfm asset list
hfm asset delete <asset_id>
```

## Live & Task Observability
```bash
hfm live list
hfm live overview <slug>
hfm live board <slug>
hfm live tasks <slug>
hfm live experiments <slug>
hfm live trees <slug>
hfm live milestone <slug>
hfm watch <task_id>
hfm result <task_id>
hfm debug ls task:<task_id> -L 2
hfm debug read task:<task_id> logs/verifier/reward.json
hfm debug traj task:<task_id>
hfm debug artifacts task:<task_id>
hfm debug build-logs <task_id>
```

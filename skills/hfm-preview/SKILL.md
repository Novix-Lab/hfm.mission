---
name: hfm-preview
description: Launch the unified local HTML visualizer on localhost (or export a standalone offline HTML snapshot) for an HFM .mission directory or archive. Use when the user invokes /hfm-preview or asks to preview, visualize, or inspect an HFM mission in a browser.
---

# HFM Local Mission Visualizer (`/hfm-preview`)

Quickly render any HFM `.mission` directory or `.mission` archive into the unified offline HFM Research Dossier HTML template (`opt` score ladder or `milestone` Progress Map swimlanes, 4-way verification gate, static lint, isolation boundary, rendered `instruction.md`, and interactive workspace code viewer).

## 1. Locate the `hfm` CLI

```bash
export PATH="$HOME/.local/bin:$PATH"
if command -v hfm >/dev/null 2>&1; then
  HFM="hfm"
elif [ -f "<this_skill_dir>/../hfm-mission/scripts/hfm" ]; then
  HFM="python3 <this_skill_dir>/../hfm-mission/scripts/hfm"
else
  uv tool install git+https://github.com/Novix-Lab/hfm.mission.git && HFM="hfm"
fi
```

## 2. Resolve the Target Mission

- If the user passed a path (directory or `.mission` file), use it directly.
- If no path was provided, search the current workspace:
  1. `./mission.toml` → target is `.`
  2. Immediate subdirectories containing `mission.toml` (`./*/mission.toml`) or `./*.mission` archives.
  3. If exactly one candidate is found, use it automatically; if multiple exist, prefer the one just authored in this conversation or ask the user which one to preview.

## 3. Launch Preview (Non-Blocking) or Export HTML

### A. Local Machine (Default — Live-Reloading `localhost` Server)
**Never run `hfm preview` blocking in the foreground** (it runs an HTTP server until stopped). Start it detached in the background, read the bound port from its log, and verify `/healthz`:

```bash
LOG="/tmp/hfm-preview-$(date +%s).log"
nohup $HFM preview "$TARGET" --port 8787 >"$LOG" 2>&1 </dev/null &
PID=$!
sleep 0.6
URL="$(grep -m1 -oE 'http://[^ ]+' "$LOG")"
curl -sf "${URL}healthz" >/dev/null
echo "PID=$PID URL=$URL LOG=$LOG"
```

- Pass `--open` only if the user asked to auto-open a local browser window.
- Pass `--host 0.0.0.0` only if the user is previewing from another machine over SSH/LAN.
- If the user edits `mission.toml`, `instruction.md`, or `tests/test.sh` later, they can simply click **Reload** in the top bar (or refresh the page) without restarting the server.

### B. Headless / Cloud Sandbox (No Localhost Browser Access) or Export Requested
If running inside a web-agent/cloud sandbox (such as Novix) or if the user asks for a portable `.html` file:

```bash
$HFM --json preview "$TARGET" --no-serve --out "<slug>.preview.html"
```

## 4. Reply Concisely

Reply in the user's language with:
- Clickable URL (`http://127.0.0.1:<port>/`) + background PID & stop hint (`kill <PID>`), OR the exported `.preview.html` path;
- Mission `slug`, `paradigm` (`opt` / `milestone`), and readiness summary (`ready` / `warn` / `fail`);
- Reminder that the page works 100% offline with EN/中文 and Dark/Light switches.

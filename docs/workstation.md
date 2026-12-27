# Workstation (`aidaryl`)

Headless Ubuntu 24.04 machine on the home network + Tailscale (`100.115.147.103`) where coding agents run — one of the agent hosts, alongside the laptop `daryl-ubuntu-laptop` (see [`laptop.md`](laptop.md)) and `silenus` (see [`opencode-setup.md`](opencode-setup.md) → "Second server host"). Projects live in `~/ai-workspace/`. It is a *client* of the inference server (`local-ai`); nothing GPU-related runs here.

## How each agent is used

| Agent | Access from the laptop | What lives on `aidaryl` |
|-------|------------------------|-------------------------|
| Claude Code | Claude desktop app → remote SSH | App-managed bundle in `~/.claude/remote/` (installed/updated by the app); config + memory in `~/.claude/`, `~/.claude.json`. No standalone `claude` CLI (removed 2026-12-06). |
| Codex | ChatGPT/Codex app → remote SSH | **Needs** the npm-global `@openai/codex` (nvm, `~/.nvm/versions/node/v24.18.0/bin/codex`): the app runs `codex app-server` from it. Do not uninstall. Config in `~/.codex/`. |
| opencode | Web UI via Tailscale Serve (`https://aidaryl.goblin-stairs.ts.net:8443`); CLI clients: `opencode --server <url>` | `~/.opencode/bin/opencode` (2.x — 2.6.6) + the 2.x background service (`opencode service`, unit `opencode-pairing.service`). See [`opencode-setup.md`](opencode-setup.md). |

## Services (user systemd, linger enabled)

- opencode 2.x background service — `opencode serve --service` on `127.0.0.1:49374` (loopback only), password in `~/.config/opencode/service.json`. User unit: `opencode-pairing.service` (enabled, linger). Manage: `opencode service status|restart`. The old 1.x `opencode-server` unit (`:4096`) is **disabled** — its unit file is kept in [`../opencode-server/opencode-server.service`](../opencode-server/opencode-server.service).
- Tailscale Serve: `https://aidaryl.goblin-stairs.ts.net:8443` → `http://127.0.0.1:49374` (opencode web UI over HTTPS; tailnet-only).
- Syncthing listens on `*:8384` (GUI) and `*:22000` (sync) — all interfaces, LAN-reachable.

## Maintenance

- **OS updates:** `sudo apt update && sudo apt full-upgrade`; reboot when `/var/run/reboot-required` exists. Agents here have no passwordless sudo — the user runs these. A reboot ends remote Claude/Codex sessions; all user services come back on their own.
- **opencode:** `opencode upgrade` (stays on 2.x), then `opencode service restart`. Config edits hot-reload (`opencode reload`) — a restart is only needed for upgrades or `opencode service set env` changes. All agent machines are now on 2.x (see `opencode-setup.md` → Versions).
- **Codex:** `npm i -g @openai/codex@latest` (with nvm's node); restarts the app's `app-server` on next connect.
- **Disk hogs (safe to clear):** `npm cache clean --force` (`~/.npm`), old Claude remote bundles are managed by the app. `~/.cache/ms-playwright` (~1.5 GB) holds headless Chromium builds used by browser-automation tools/tests; two versions are present (1148, 1243) — the older one can be removed if nothing pins it (`npx playwright uninstall` from a project, or delete the old `*-1148` dirs).
- **Health check:**
  ```bash
  systemctl --user --failed; opencode service status
  df -h /; apt list --upgradable 2>/dev/null | wc -l; ls /var/run/reboot-required 2>/dev/null
  ```

## Renaming or moving a project folder

opencode keys a project by its git root commit but stores the folder path. After renaming a folder under `~/ai-workspace`, the web UI shows **"Failed to list files — Unexpected server error"** (log: `FileSystem.realPath … ENOENT`). Repoint the stored path (stop the server first; back up `~/.local/share/opencode/opencode.db*`). Note: the 1.x helper `opencode db` no longer exists in 2.x, and there is no `sqlite3` CLI on this machine — edit the SQLite DB with python3:

```bash
opencode service stop
python3 - <<'EOF'
import sqlite3
db = sqlite3.connect('/home/aidaryl/.local/share/opencode/opencode.db')
db.execute("update project set worktree='<NEW>' where worktree='<OLD>'")
db.execute("update session set directory='<NEW>' where directory='<OLD>'")
db.commit()
EOF
opencode service start
```
Check for any other stale paths (`select distinct directory from session union select worktree from project` on the same DB) and confirm each exists.

## Backups / rollback points

- `~/.opencode.bak-1.18.34`, `~/.config/opencode.bak-1.18.34` — pre-upgrade opencode (2026-12-06)
- `~/.config/opencode/opencode.json.bak-2026-12-06` — before adding thinking-effort variants
- `~/.local/share/opencode/opencode.db*.bak-2026-12-06` — before repointing `opencode-assistant-template` → `assistant-template`
- `~/.bashrc.bak-2026-12-06` — before removing the `autoclaude`/`autocodex` aliases

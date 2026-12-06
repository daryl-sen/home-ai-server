# Workstation (`aidaryl`)

Headless Ubuntu 24.04 machine on the home network + Tailscale (`100.115.147.103`) where coding agents run. Projects live in `~/ai-workspace/`. It is a *client* of the inference server (`local-ai`); nothing GPU-related runs here.

## How each agent is used

| Agent | Access from the laptop | What lives on `aidaryl` |
|-------|------------------------|-------------------------|
| Claude Code | Claude desktop app → remote SSH | App-managed bundle in `~/.claude/remote/` (installed/updated by the app); config + memory in `~/.claude/`, `~/.claude.json`. No standalone `claude` CLI (removed 2026-12-06). |
| Codex | ChatGPT/Codex app → remote SSH | **Needs** the npm-global `@openai/codex` (nvm, `~/.nvm/versions/node/v24.18.0/bin/codex`): the app runs `codex app-server` from it. Do not uninstall. Config in `~/.codex/`. |
| opencode | `opencode attach` from the laptop | `~/.opencode/bin/opencode` (1.x line) + `opencode-server` user service. See [`opencode-setup.md`](opencode-setup.md). |

## Services (user systemd, linger enabled)

- `opencode-server` — `opencode serve` on the Tailscale IP :4096, password in `~/.config/opencode-server/env`. Unit: [`../opencode-server/opencode-server.service`](../opencode-server/opencode-server.service).
- Tailscale Serve: `https://aidaryl.goblin-stairs.ts.net` → `http://100.115.147.103:4096` (opencode web UI over HTTPS; tailnet-only).
- Syncthing listens on `*:8384` (GUI) and `*:22000` (sync) — all interfaces, LAN-reachable.

## Maintenance

- **OS updates:** `sudo apt update && sudo apt full-upgrade`; reboot when `/var/run/reboot-required` exists. Agents here have no passwordless sudo — the user runs these. A reboot ends remote Claude/Codex sessions; all user services come back on their own.
- **opencode:** `opencode upgrade` (stays on 1.x), then `systemctl --user restart opencode-server` and upgrade the laptop to the same version. OpenCode 2 needs a config migration first — see `opencode-setup.md` → Versions.
- **Codex:** `npm i -g @openai/codex@latest` (with nvm's node); restarts the app's `app-server` on next connect.
- **Disk hogs (safe to clear):** `npm cache clean --force` (`~/.npm`), old Claude remote bundles are managed by the app. `~/.cache/ms-playwright` (~1.5 GB) holds headless Chromium builds used by browser-automation tools/tests; two versions are present (1148, 1243) — the older one can be removed if nothing pins it (`npx playwright uninstall` from a project, or delete the old `*-1148` dirs).
- **Health check:**
  ```bash
  systemctl --user --failed; systemctl --user status opencode-server
  df -h /; apt list --upgradable 2>/dev/null | wc -l; ls /var/run/reboot-required 2>/dev/null
  ```

## Renaming or moving a project folder

opencode keys a project by its git root commit but stores the folder path. After renaming a folder under `~/ai-workspace`, the web UI shows **"Failed to list files — Unexpected server error"** (log: `FileSystem.realPath … ENOENT`). Repoint the stored path (stop the server first; back up `~/.local/share/opencode/opencode.db*`; run each statement separately — `opencode db` only executes the first one):

```bash
systemctl --user stop opencode-server
opencode db "update project set worktree='<NEW>' where worktree='<OLD>';"
opencode db "update session set directory='<NEW>' where directory='<OLD>';"
systemctl --user start opencode-server
```
Check for any other stale paths: `opencode db "select distinct directory from session union select worktree from project;"` and confirm each exists.

## Backups / rollback points

- `~/.opencode.bak-1.18.34`, `~/.config/opencode.bak-1.18.34` — pre-upgrade opencode (2026-12-06)
- `~/.config/opencode/opencode.json.bak-2026-12-06` — before adding thinking-effort variants
- `~/.local/share/opencode/opencode.db*.bak-2026-12-06` — before repointing `opencode-assistant-template` → `assistant-template`
- `~/.bashrc.bak-2026-12-06` — before removing the `autoclaude`/`autocodex` aliases

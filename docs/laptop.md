# Laptop (`daryl-ubuntu-laptop`)

Ubuntu 26.04.1 desktop on the home network + Tailscale (`100.84.201.111`; LAN `192.168.8.101`). Second machine where coding agents run — the other is the workstation `aidaryl` ([`workstation.md`](workstation.md)). It replaced the former macOS laptop, which the older docs described (the macOS `oc` helper / Keychain setup is retired). It is a *client* of the inference server (`local-ai`); nothing GPU-related runs here.

## What runs here

- **opencode:** apt package `opencode` — "OpenCode native desktop client" (`opencode-rune`) 2.6.6, i.e. the **OpenCode 2.x line**, at `/usr/bin/opencode`; used via the desktop app / TUI. Config: `~/.config/opencode/opencode.json` in the **2.x format** (`providers` / `package` / `settings`) — same provider and three models as the workstation ([`opencode-setup.md`](opencode-setup.md) → Versions).
- **API key:** `~/.config/llama-server/api-key` (mode 600), a copy of the server's key. The server is reachable over Tailscale: `curl http://100.89.219.6:8080/health` → `ok`.
- **This repo:** `~/Desktop/ai-workspace/home-ai-server`.
- Also present: Syncthing; `~/.claude` / `~/.codex` state dirs (no `claude` / `codex` CLI on PATH).

## Differences from the workstation (`aidaryl`)

- **opencode version:** 2.x here — and `aidaryl` has since migrated to 2.x too (2.6.6), so versions now match. The config formats differ: this machine uses the native 2.x format, while `aidaryl` and `silenus` run the V1-format file that 2.x accepts as-is (see [`opencode-setup.md`](opencode-setup.md) → Versions).
- **No SSH access to the server yet:** there is no `~/.ssh/config` (so the quick commands' `local-ai` alias doesn't exist here), and this machine's `~/.ssh/id_ed25519` key is **not authorized** on the server (`Permission denied (publickey)`). One-time fix (needs console access to the server or another authorized client): append this laptop's `~/.ssh/id_ed25519.pub` to `~/.ssh/authorized_keys` on the server, then create `~/.ssh/config` here:

  ```
  Host local-ai
    HostName 100.89.219.6
    User daryl
    IdentityFile ~/.ssh/id_ed25519
  ```

- No opencode background service here (that's `aidaryl`'s — the 2.x `opencode service`, formerly the `opencode-server` unit).

## Maintenance

- **opencode:** updated via the desktop app / `apt`. Config changes take effect when the app restarts.
- **OS updates:** `sudo apt update && sudo apt full-upgrade`; reboot when `/var/run/reboot-required` exists. Agents here have no passwordless sudo — the user runs these.

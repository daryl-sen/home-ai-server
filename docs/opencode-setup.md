# Open Code setup for the local llama.cpp server

Config file: `~/.config/opencode/opencode.json` — one per client machine (workstation `aidaryl`, laptop, and `silenus` — see "Second server host" below).

The server runs in llama.cpp **router mode**, so the model keys must be the exact model IDs (filenames without `.gguf`). All three models are listed, so you can switch between them with opencode's `/model` command — the router auto-loads the selected model on the next request (with `--models-max 1` that purges the other model first; expect a ~40–60s wait on the first request after switching).

Since 2026-12-20 the server requires an API key. opencode reads it from `~/.config/llama-server/api-key` (a copy of the server's key file, mode 600) via `{file:...}`, so the key never appears in the config. After changing it, restart the client (workstation and `silenus`: `opencode service restart`; laptop: quit and reopen the desktop app). On the workstation and `silenus` plain config edits also hot-reload (`opencode reload`) — no restart needed.

`Qwen4-35B-A3B-UD-Q4_K_XL` (added 2026-12-20, boot default) uses context 131072 (its preset pin), image input and variants `off` / `low` / `high` / `xhigh`.

Workstation config (keep in sync with the live file on `aidaryl`; `silenus` runs a **filtered** copy — only the Qwen4 model, see "Second server host" below). The laptop uses the native 2.x config format (`providers` / `package` / `settings`, `mcp.servers`) — its config mirrors this one (same three models and variants); see Versions below:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "llama-cpp": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "llama.cpp (local)",
      "options": {
        "baseURL": "http://100.89.219.6:8080/v1",
        "apiKey": "{file:~/.config/llama-server/api-key}"
      },
      "models": {
        "Qwen3.8-27B-Q4_K_M": {
          "name": "Qwen 3.8 27B (dense, accurate)",
          "tool_call": true,
          "limit": {
            "context": 130000,
            "output": 8192
          },
          "modalities": {
            "input": [
              "text",
              "image"
            ],
            "output": [
              "text"
            ]
          },
          "reasoning": true,
          "variants": {
            "off": {
              "reasoningEffort": "none"
            },
            "low": {
              "reasoningEffort": "low"
            },
            "medium": {
              "reasoningEffort": "medium"
            },
            "xhigh": {
              "reasoningEffort": "xhigh"
            }
          }
        },
        "Qwen_Qwen3.6-35B-A3B-Q4_K_M": {
          "name": "Qwen 3.6 35B-A3B (MoE, fast)",
          "tool_call": true,
          "limit": {
            "context": 130000,
            "output": 8192
          },
          "modalities": {
            "input": [
              "text",
              "image"
            ],
            "output": [
              "text"
            ]
          },
          "reasoning": true,
          "variants": {
            "off": {
              "reasoningEffort": "none"
            }
          }
        },
        "Qwen4-35B-A3B-UD-Q4_K_XL": {
          "name": "Qwen 4 35B-A3B (MoE, MTP, newest)",
          "tool_call": true,
          "limit": {
            "context": 131072,
            "output": 8192
          },
          "modalities": {
            "input": [
              "text",
              "image"
            ],
            "output": [
              "text"
            ]
          },
          "reasoning": true,
          "variants": {
            "off": {
              "reasoningEffort": "none"
            },
            "low": {
              "reasoningEffort": "low"
            },
            "high": {
              "reasoningEffort": "high"
            },
            "xhigh": {
              "reasoningEffort": "xhigh"
            }
          }
        }
      }
    }
  }
}
```

## Notes

- `/model` takes effect for the current session immediately (the next request uses the selected model; the router loads it if needed).
- The pre-migration model key was `my-model` (ignored in single-model mode). A temporary preset alias (`my-model`, `llama-cpp/my-model` → 27b) kept stale clients working until it was removed on 2026-12-20; a client still sending `my-model` now gets a 400.
- Keep `limit.context` at or below the server's pinned `ctx-size` (see `model-switching/models.preset.ini`).
- The `searxng` MCP entry (local `mcp-searxng` → `home-server.goblin-stairs.ts.net:30053`) was removed from every client config on 2026-12-27; the sample above matches the live files again.

## Thinking effort (variants)

Each model defines `variants` that send `reasoning_effort` to llama.cpp. Pick one with the **"Cycle thinking effort"** button by the prompt box (web UI) or **Ctrl+T** (TUI); `opencode run --variant <name>` on the CLI. "Default" = no variant.

| Model | Variants | What they do |
|-------|----------|--------------|
| 27b | `off`, `low`, `medium`, `xhigh` (default = `xhigh`) | The 27b chat template supports `reasoning_effort` (`/props` → `reasoning_effort_levels: [low, medium, xhigh]`). It is a **system-prompt hint**, not a token budget: `xhigh` = "think carefully, validate assumptions…", `low` = "keep thinking brief", `medium` = no instruction. |
| 35b | `off` (default = thinking on) | The 35b template has no effort levels (`reasoning_effort_levels: []`), only `enable_thinking`. |
| Qwen4 | `off`, `low`, `high`, `xhigh` (default = `high`) | The Qwen4 template supports `reasoning_effort` (`/props` → `[low, high, xhigh]`; it also accepts `off`). Not `medium` — the template raises an error on it. |

`off` sends `reasoning_effort: "none"`, which llama.cpp turns into thinking disabled — works on all three (verified: 35b output 51 → 4 tokens; Qwen4 `none` → no reasoning text). Check a model's levels: `curl -s "http://100.89.219.6:8080/props?model=<id>" | jq .chat_template_caps.reasoning_effort_levels`. Don't add levels a template doesn't list — the 27b template raises an error on unknown values.

## Remote access: opencode server on the workstation (`aidaryl`)

opencode also runs as a headless background server on the workstation, so sessions, files and tools stay on `aidaryl` and can be reached from any tailnet device — web UI in a browser, or a 2.x CLI pointed at the server. (Origin: the former macOS laptop's Terminal.app lacked OSC 52 support, which broke clipboard/mouse when running the TUI over SSH. That laptop was replaced by the Ubuntu laptop; the macOS `oc` helper / Keychain setup is retired.)

- **Service:** the OpenCode 2.x background server (`opencode serve --service`), supervised by the user unit `opencode-pairing.service` (`Restart=on-failure`, `WantedBy=default.target`, linger enabled → starts on boot). Manage it with `opencode service start|stop|restart|status|get|set` — not `systemctl` directly. The old 1.x `opencode-server` unit (`:4096`) is **disabled**; its unit file is kept in [`../opencode-server/`](../opencode-server/) for reference and the 1.19.6 binary remains at `~/.opencode/bin/opencode-1.19.6` (rollback point).
- **Bound to loopback only** (`127.0.0.1:49374`) — this endpoint executes shell commands, so it is reachable only via Tailscale Serve below. Never bind `0.0.0.0`.
- **Password:** generated in `~/.config/opencode/service.json` (mode 600, not in git). Basic auth, username `opencode`.
- **CLI access:** 1.x's `opencode attach` no longer exists in 2.x — point a client at the server with `opencode --server <url>`; all machines are now on 2.x, so versions match (see Versions). Sessions are per project; tools, files and sessions stay on the workstation.
- **Browser (web UI):** **`https://aidaryl.goblin-stairs.ts.net:8443`** — log in as `opencode` with the server password, pick the project in the UI. Any Tailscale device, including the phone/iPad; works regardless of the client's opencode version. No separate `opencode web` process needed.
  - Must be **HTTPS**: the web app uses `crypto.subtle` (image attachments are hashed with SHA-256), which browsers only expose on HTTPS or `localhost`. Over plain HTTP image uploads silently do nothing.
  - HTTPS comes from Tailscale Serve (tailnet-only, real Let's Encrypt cert, persists across reboots), set up once with sudo:
    ```bash
    sudo tailscale serve --bg --https=8443 http://127.0.0.1:49374
    ```
    Check with `tailscale serve status`; remove with `sudo tailscale serve --https=8443 off`. Never use `tailscale funnel` here (that exposes it to the internet).
- **Manage:** `opencode service status|restart`; unit logs `journalctl --user -u opencode-pairing`.

### Versions

- All three machines now run the **OpenCode 2.x line**: workstation `aidaryl` **2.6.6** (migrated from 1.x between 2026-12-20 and 2026-12-27), laptop **2.6.6** (apt desktop client `opencode-rune`), `silenus` **2.6.7** (official installer). `opencode upgrade` stays on 2.x.
- The 2.x line accepts the **V1 config format used here** (`provider` / `npm` / `options`, `mcp`) as-is — migrating this file was never required. The laptop's desktop-app config uses the native 2.x format (`providers` / `package` / `settings`, `mcp.servers`) and mirrors the same provider and three models.
- 2.x CLI changes that matter here: `serve`/`attach` are replaced by `opencode service` and `--server`; config edits hot-reload (`opencode reload`); `opencode db` no longer exists (see the note in `workstation.md` → renaming a project folder).
- Rollback points from the 1.x era: `~/.opencode.bak-1.18.34`, `~/.config/opencode.bak-1.18.34`, and the 1.19.6 binary at `~/.opencode/bin/opencode-1.19.6`. After any upgrade, `opencode service restart`.

## Second server host: `silenus` (tailnet-only OpenCode server)

Since 2026-12-27 a second headless OpenCode server runs on `silenus` (Debian 12 aarch64, Tailscale `100.104.4.58`; SSH alias `silenus` in `aidaryl`'s `~/.ssh/config`), so tablets/iPads get a tailnet-only OpenCode endpoint without routing through the workstation. Like `aidaryl` it is a pure client of the llama.cpp server — nothing GPU-related runs on it.

- **Install:** official installer — `curl -fsSL https://opencode.ai/v2/install | bash` → `~/.opencode/bin/opencode` (2.6.7 at setup; the installer adds `~/.opencode/bin` to `.bashrc`, non-interactive shells need `PATH=$HOME/.opencode/bin:$PATH`).
- **Config + key:** copied from `aidaryl` — `~/.config/opencode/opencode.json` (the V1-format sample above; the 2.x line accepts it as-is) and `~/.config/llama-server/api-key` (mode 600, piped through SSH, never displayed). Re-sync after changing the config on `aidaryl`: `ssh silenus 'cat > ~/.config/opencode/opencode.json' < ~/.config/opencode/opencode.json` (verify with `md5sum` on both ends). ⚠️ Re-syncing overwrites the single-model filter below — re-apply it afterwards (drop the `Qwen3.8-27B-Q4_K_M` and `Qwen_Qwen3.6-35B-A3B-Q4_K_M` entries from `provider.llama-cpp.models`, then `opencode service restart`).
- **Service:** v2 managed service, bound to the Tailscale IP only:
  ```bash
  opencode service set hostname 100.104.4.58
  opencode service set remote false
  opencode service start
  ```
  It listens on `100.104.4.58:49374` and nothing else — not `0.0.0.0`, not the LAN IP. The password is generated in `~/.config/opencode/service.json` (mode 600; login user `opencode`); that file also persists `hostname` and `env` (incl. `OPENCODE_DISABLE_FREE_MODELS`), read by `opencode serve --service`. Never enable `remote` or `tailscale funnel` here — tailnet only.
- **Autostart on boot:** `opencode service start` alone does **not** survive a reboot — a 2026-12-27 reboot test exposed this (Serve URL returned 502, tablet could not connect). The service therefore runs under a user unit `~/.config/systemd/user/opencode-pairing.service` (same pattern as `aidaryl`: `ExecStart=%h/.opencode/bin/opencode serve --service`, `Restart=on-failure`, `WantedBy=default.target`, enabled) **plus `loginctl enable-linger daryl`** (`Linger=yes` — required for user units to start without a login session). The Tailscale Serve config itself does persist reboots (it lives in tailscaled's state); only the opencode process needed the unit. After unit edits: `systemctl --user daemon-reload && systemctl --user restart opencode-pairing`.
- **HTTPS (web UI + image uploads):** `sudo tailscale serve --bg --https=8443 http://100.104.4.58:49374` → **`https://silenus.goblin-stairs.ts.net:8443` (tailnet only)**, mirroring the workstation's `:8443`. Same `crypto.subtle` rationale as above: over plain HTTP image attachments silently fail. Check with `tailscale serve status`; remove with `sudo tailscale serve --https=8443 off`.
- **Locked to llama.cpp:** `opencode service set env OPENCODE_DISABLE_FREE_MODELS 1` (persisted in the service config; applies on `opencode service start`) hides the built-in `opencode/*` free models. This env var is the documented way — the config-level `enabled_providers` / `disabled_providers` fields are deprecated.
- **Single model since 2026-12-27:** silenus's `opencode.json` lists only `Qwen4-35B-A3B-UD-Q4_K_XL` under `provider.llama-cpp.models` (the other two entries removed), so `opencode models` shows exactly one model and a session can't accidentally request a different one — with `--models-max 1` on the shared llama.cpp router, a wrong-model request triggers a purge + 40–60s reload. The full three-model config is backed up on silenus at `~/.config/opencode/opencode.json.bak-all3`; to restore the full catalog, copy it back and `opencode service restart`.
- **Connecting a device (e.g. iPad):** `opencode pair` prints a single-use link + QR code (expires after ~5 min; each run mints a new token). Prefer the HTTPS form — `https://silenus.goblin-stairs.ts.net:8443/auth/connect/<token>` — over the printed `http://100.104.4.58:49374/...` link, for the image-upload reason above.

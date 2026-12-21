# Open Code setup for the local llama.cpp server

Config file: `~/.config/opencode/opencode.json`

The server runs in llama.cpp **router mode**, so the model keys must be the exact model IDs (filenames without `.gguf`). All three models are listed, so you can switch between them with opencode's `/model` command — the router auto-loads the selected model on the next request (with `--models-max 1` that purges the other model first; expect a ~40–60s wait on the first request after switching).

Since 2026-12-20 the server requires an API key. opencode reads it from `~/.config/llama-server/api-key` (a copy of the server's key file, mode 600) via `{file:...}`, so the key never appears in the config. After changing it, `systemctl --user restart opencode-server`.

`Qwen4-35B-A3B-UD-Q4_K_XL` (added 2026-12-20, boot default) uses context 131072 (its preset pin), image input and variants `off` / `low` / `high` / `xhigh`.

Content (as of 2026-12-21; keep in sync with the live file):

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
  },
  "mcp": {
    "searxng": {
      "type": "local",
      "command": [
        "npx",
        "-y",
        "mcp-searxng"
      ],
      "environment": {
        "SEARXNG_URL": "http://home-server.goblin-stairs.ts.net:30053"
      }
    }
  }
}
```

## Notes

- `/model` takes effect for the current session immediately (the next request uses the selected model; the router loads it if needed).
- The pre-migration model key was `my-model` (ignored in single-model mode). A temporary preset alias (`my-model`, `llama-cpp/my-model` → 27b) kept stale clients working until it was removed on 2026-12-20; a client still sending `my-model` now gets a 400.
- Keep `limit.context` at or below the server's pinned `ctx-size` (see `model-switching/models.preset.ini`).

## Thinking effort (variants)

Each model defines `variants` that send `reasoning_effort` to llama.cpp. Pick one with the **"Cycle thinking effort"** button by the prompt box (web UI) or **Ctrl+T** (TUI); `opencode run --variant <name>` on the CLI. "Default" = no variant.

| Model | Variants | What they do |
|-------|----------|--------------|
| 27b | `off`, `low`, `medium`, `xhigh` (default = `xhigh`) | The 27b chat template supports `reasoning_effort` (`/props` → `reasoning_effort_levels: [low, medium, xhigh]`). It is a **system-prompt hint**, not a token budget: `xhigh` = "think carefully, validate assumptions…", `low` = "keep thinking brief", `medium` = no instruction. |
| 35b | `off` (default = thinking on) | The 35b template has no effort levels (`reasoning_effort_levels: []`), only `enable_thinking`. |
| Qwen4 | `off`, `low`, `high`, `xhigh` (default = `high`) | The Qwen4 template supports `reasoning_effort` (`/props` → `[low, high, xhigh]`; it also accepts `off`). Not `medium` — the template raises an error on it. |

`off` sends `reasoning_effort: "none"`, which llama.cpp turns into thinking disabled — works on all three (verified: 35b output 51 → 4 tokens; Qwen4 `none` → no reasoning text). Check a model's levels: `curl -s "http://100.89.219.6:8080/props?model=<id>" | jq .chat_template_caps.reasoning_effort_levels`. Don't add levels a template doesn't list — the 27b template raises an error on unknown values.

## Remote access: opencode server on the workstation (`aidaryl`)

Running the opencode TUI inside an SSH session breaks clipboard, mouse and scrolling on terminals without OSC 52 (macOS Terminal.app). Instead, opencode runs as a headless server on the workstation and the TUI runs on the laptop:

- **Service:** user systemd unit `opencode-server` (copy in `opencode-server/opencode-server.service`), linger enabled. Runs `opencode serve --hostname 100.115.147.103 --port 4096` from `~/ai-workspace`.
- **Bound to the Tailscale IP only** — this endpoint executes shell commands. Never bind `0.0.0.0`.
- **Password:** `~/.config/opencode-server/env` (`OPENCODE_SERVER_PASSWORD=...`, mode 600, not in git). Basic auth, username `opencode`.
- **Attach from the laptop** (laptop opencode must be the same version as the server). `--dir` is a path **on the workstation**; without it the session opens in the server's working directory `~/ai-workspace` (not a project). Sessions are per project, so `-c` (continue last session) / `-s <id>` apply within the chosen project. Tools, files and sessions stay on the workstation; the TUI (clipboard, mouse, scrolling) is local.

  Laptop helper (macOS zsh, `~/.zshrc`) — `oc <project>` with tab completion of the workstation's projects; the password lives in the macOS Keychain, added once with `security add-generic-password -s opencode-aidaryl -a opencode -w '<password>'`:
  ```zsh
  oc() {
    OPENCODE_SERVER_PASSWORD=$(security find-generic-password -s opencode-aidaryl -w) \
      opencode attach http://aidaryl:4096 --dir "/home/aidaryl/ai-workspace${1:+/$1}" "${@:2}"
  }
  _oc() { compadd -- $(ssh aidaryl 'ls ~/ai-workspace' 2>/dev/null) }
  compdef _oc oc
  ```
  Usage: `oc home-ai-server`, `oc neigh -c` (continue last session).
- **Browser (web UI):** **`https://aidaryl.goblin-stairs.ts.net`** — log in as `opencode` with the server password, pick the project in the UI. Any Tailscale device, including the phone. No separate `opencode web` process needed.
  - Must be **HTTPS**: the web app uses `crypto.subtle` (image attachments are hashed with SHA-256), which browsers only expose on HTTPS or `localhost`. Over plain `http://aidaryl:4096` image uploads silently do nothing.
  - HTTPS comes from Tailscale Serve (tailnet-only, real Let's Encrypt cert, persists across reboots), set up once with sudo:
    ```bash
    sudo tailscale serve --bg http://100.115.147.103:4096
    ```
    Check with `tailscale serve status`; remove with `sudo tailscale serve --https=443 off`. Never use `tailscale funnel` here (that exposes it to the internet).
- **Manage:** `systemctl --user status|restart opencode-server`, logs `journalctl --user -u opencode-server`.

### Versions

- Pinned to the **OpenCode 1.x** line (1.19.6 as of 2026-12-06). `opencode upgrade` stays on 1.x. OpenCode 2 (`opencode upgrade --major`) changes the config format: `provider` → `providers` (`npm` → `package`, `baseURL` under `settings`), MCP servers move under `mcp.servers`, `tui.json` → `cli.json`, and `serve`/`attach` are replaced by `opencode service` / `--server`. Migrate this file and the service unit before upgrading; backup of the 1.18 install: `~/.opencode.bak-1.18.34`, `~/.config/opencode.bak-1.18.34`.
- After upgrading, `systemctl --user restart opencode-server` and upgrade the laptop to the same version.

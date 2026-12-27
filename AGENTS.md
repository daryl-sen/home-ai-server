# AGENTS.md — context for AI agents working on this repo

## What this repo is

Context + setup for AI agents that manage a home AI server: `llama.cpp` (router mode) in a Linux VM with 2× RTX 4060 Ti, serving three Qwen models via an OpenAI-compatible API. The goal: an agent handed this repo should be able to perform maintenance, answer questions about the setup, make improvements, and — if needed — rebuild the server from scratch. `docs/history.md` is the build/change log (debugging + from-scratch reference).

## The server

- **SSH alias:** `local-ai` (→ `100.89.219.6`, user `daryl`, key `~/.ssh/id_ed25519`) — defined in each client's `~/.ssh/config`: set up on `aidaryl`, **not yet on the laptop** (whose key is also not yet authorized on the server — see `docs/laptop.md`)
- **OS:** Ubuntu 24.04 VM (TrueNAS) with 2× RTX 4060 Ti 16GB (32GB VRAM total) passed through
- **llama.cpp:** `~/llama.cpp` (detached HEAD, currently v1.2.0 / b13368, since 2026-12-20), binaries in `~/llama.cpp/build/bin/`
- **Models:** `~/models/` — single-file models lie flat (model ID = filename without `.gguf`); split models live in a subfolder (model ID = folder name)
  - 27b: `Qwen3.8-27B-Q4_K_M` (dense, more accurate)
  - 35b: `Qwen_Qwen3.6-35B-A3B-Q4_K_M` (MoE, faster)
  - Qwen4: `Qwen4-35B-A3B-UD-Q4_K_XL` (MoE, newest, **boot default** since 2026-12-20; Unsloth quant in `~/models/Qwen4-35B-A3B-UD-Q4_K_XL/`, 2 parts + mmproj; built-in MTP speculative decoding → ~90–105 tok/s; added 2026-12-20)
  - All train at 256K+ context natively; the server runs them pinned lower (see preset) to leave vision headroom
- **Service:** user-level systemd `llama-server` (no sudo) — `~/.config/systemd/user/llama-server.service` — llama.cpp **router mode** (since 2026-11-06): one service knows all three models, one resident at a time (`--models-max 1`); a switch purges the old model then loads the new (~40–60s, no service restart)
- **API:** `http://100.89.219.6:8080/v1/` (OpenAI-compatible; the `model` field is required). **API key required** (since 2026-12-20): `Authorization: Bearer <key>`, key in `~/.config/llama-server/api-key` on the server and on each client machine (workstation `aidaryl`, laptop, `silenus`) (mode 600, never commit it); only `/health` and the web-UI files are public. **Web UI:** `http://100.89.219.6:8080` — asks for the key once per browser; switch models from there (model list → load).
- **Per-model config:** `model-switching/models.preset.ini` (single source of truth; `[*]` = shared flags) — hot reload: `curl -H "Authorization: Bearer $K" "http://100.89.219.6:8080/models?reload=1"`
- **Clients / agent hosts:** coding agents run on the headless workstation `aidaryl` (`docs/workstation.md`) and the laptop `daryl-ubuntu-laptop` (`docs/laptop.md`), plus `silenus` (Debian 12 aarch64, Tailscale `100.104.4.58`) — a tailnet-only OpenCode server for iPad/tablet access, locked to llama.cpp models via `OPENCODE_DISABLE_FREE_MODELS=1` and narrowed to **Qwen4-35B-A3B only** since 2026-12-27 to avoid costly model-switch reloads (`docs/opencode-setup.md` → "Second server host"). All are clients of the inference server. Each keeps an opencode config (`~/.config/opencode/opencode.json`) pointing at the API; the workstation and laptop list all three models so `/model` switches between them (first request after a switch waits for the ~40–60s load) — `silenus` deliberately lists just the one. All three run the **OpenCode 2.x line** (workstation 2.6.6, laptop 2.6.6, silenus 2.6.7); the V1-format config above is accepted as-is by 2.x (see `docs/opencode-setup.md` → Versions). The workstation also runs opencode as a headless background server (`opencode service`, loopback `:49374` behind Tailscale Serve `:8443`, password-protected) for remote/web access.

## Quick commands

The `ssh local-ai` commands below need the alias in the client's `~/.ssh/config` — they work from `aidaryl` as-is. **Not yet from the laptop** (no `~/.ssh/config` there and its key isn't authorized on the server); from the laptop use the HTTP API directly, or finish the one-time setup in `docs/laptop.md`.

```bash
K=$(head -1 ~/.config/llama-server/api-key)   # same file on server + client machines
ssh local-ai 'systemctl --user status llama-server'
ssh local-ai 'journalctl --user -u llama-server -f'
ssh local-ai 'curl -s -H "Authorization: Bearer $(head -1 ~/.config/llama-server/api-key)" http://100.89.219.6:8080/models | jq -r ".data[] | .id + \"  [\" + .status.value + \"]\""'
# load / unload a model:
ssh local-ai 'curl -s -X POST http://100.89.219.6:8080/models/load -H "Authorization: Bearer $(head -1 ~/.config/llama-server/api-key)" -H "Content-Type: application/json" -d "{\"model\":\"Qwen_Qwen3.6-35B-A3B-Q4_K_M\"}"'
# chat test (from any client machine — no SSH needed):
curl -s http://100.89.219.6:8080/v1/chat/completions -H "Authorization: Bearer $K" -d '{"model":"Qwen3.8-27B-Q4_K_M","messages":[{"role":"user","content":"ping"}],"max_tokens":100}'
```

Qwen3 models are thinking models — small `max_tokens` is consumed by reasoning, leaving `content` empty; use ≥100–200 for tests.

## Gotchas

- Requests **must** send the exact model ID (missing/unknown → 400). No aliases (the temporary `my-model` → 27b alias was removed 2026-12-20).
- A client that keeps sending the other model's name re-triggers a load of it on its next request (purges the currently loaded model).
- Qwen4 VRAM is tight (≈1.0–1.5 GiB free per GPU at peak): its preset needs q8_0 KV + `tensor-split = 52,48` for the MTP draft context to fit — with f16 KV the load fails (`failed to create MTP context`, OOM on GPU 1). Its 11.5 GB n-gram table (part 2) is read from disk on demand, not loaded into VRAM/RAM. Its preset also pins `parallel = 1` (2026-12-27): one KV slot so each request gets the full 131K context; concurrent requests queue — added after responses were taking forever.
- New models: download only from official orgs (or vetted exceptions), into a staging folder, then check sha256 vs the HF API + `model-switching/gguf_vet.py` (template dump, trailing bytes) before touching the preset — procedure in `docs/history.md` (2026-12-20 Qwen4 entry).
- `ctx-size` is pinned in the preset deliberately (VRAM budget: vision spikes on GPU 0). `--fit` caps at the 256K trained size and only shrinks — don't "fix" the pins without re-reading the VRAM table in `docs/history.md`.
- llama.cpp binaries carry an absolute `RUNPATH=/home/daryl/llama.cpp/build/bin` — rollbacks are full-directory restores only; see "Upgrade Log" in `docs/history.md`.
- The router listens on `0.0.0.0`, protected by the API key — still LAN/Tailscale only; never expose it. llama.cpp ≥ v1.2.0 **refuses to start** with `--webui-mcp-proxy` on a non-loopback address without a key, so don't drop `--api-key-file` from the unit. A missing/wrong key → 401; new clients need the key file copied over.
- `pgrep -f`/`pkill -f` patterns match their own SSH command line if it contains the pattern (e.g. a `pkill -f "port 8099"` killed its own session) — kill by PID instead.

## Rebuilding from scratch

`docs/history.md` holds the full build log: hardware, TrueNAS + GPU passthrough, BIOS settings, VRAM budgeting, NVIDIA/CUDA install, llama.cpp build. Service install: `model-switching/install.sh`. Client config: `docs/opencode-setup.md`.

## Rollback points

- llama.cpp v0.9.0 binaries: `~/llama-server-bin-backup-pre-v120` (restore into `~/llama.cpp/build/bin`; works with the current unit — v0.9.0 also reads `--api-key-file`)
- llama.cpp v0.8-era binaries: `~/llama-server-bin-backup-pre-v090`
- Pre-API-key unit: `~/.llama-server.service.pre-apikey.bak` (only works with v0.9.0 binaries); workstation opencode config: `~/.config/opencode/opencode.json.pre-apikey.bak`
- Pre-router service unit: `~/.llama-server.service.pre-router.bak` (+ legacy configs restorable from git history)
- Details: `docs/history.md` → "Upgrade Log"

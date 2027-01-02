# Build History — llama.cpp on TrueNAS ElectricEel

> **This file is a build log and troubleshooting reference — not the source of truth.** It captures the author's original homelab setup: hardware, BIOS, TrueNAS VM config, NVIDIA/CUDA install steps, VRAM budgeting math, and the original `/etc/llama-server.conf` based setup. Use it to trace back issues and understand the build decisions.
>
> **For current setup and operation, see:**
> - [`README.md`](../README.md) — repo overview and quick start
> - [`model-switching/README.md`](../model-switching/README.md) — model switching and service management

Self-hosted LLM inference server running llama.cpp inside a Ubuntu VM on TrueNAS SCALE, with dual NVIDIA GPU passthrough.

---

## Upgrade Log

### 2026-12-27 — Second agent host: `silenus` (tailnet-only OpenCode server)

A second headless OpenCode server now runs on `silenus` (Debian 12 aarch64, Tailscale `100.104.4.58`), giving iPad/tablet access over the tailnet without routing through the workstation. Setup: OpenCode 2.6.7 from the official installer; `opencode.json` + `~/.config/llama-server/api-key` copied verbatim from `aidaryl`; v2 managed service bound to the Tailscale IP only (`remote false`); tailnet-only HTTPS via `tailscale serve --bg --https=8443` → `https://silenus.goblin-stairs.ts.net:8443`. `OPENCODE_DISABLE_FREE_MODELS=1` (service env) restricts the catalog to the three llama.cpp models — the built-in `opencode/*` free models are gone. The `searxng` MCP entry was removed from all client configs the same day. Full details, connect and re-sync commands: `docs/opencode-setup.md` → "Second server host".

Two side notes: (1) `nodejs/npm` had been installed on `silenus` for the (now removed) searxng MCP — purged the same day (node/npm verified gone). (2) Verified during this setup: `aidaryl` itself now runs OpenCode **2.6.6** via the 2.x background service (user unit `opencode-pairing.service`, `127.0.0.1:49374`, behind Tailscale Serve `:8443`) and the old `opencode-server` user unit (`:4096`) is disabled — these docs were synced to that state on 2026-12-27 (workstation no longer described as 1.x / `:4096` / `opencode attach` anywhere).

Also on 2026-12-27: cloned the private repo `aidaryl/OpenBrain` (file-based AI assistant, used as an opencode project) to `~/ai-workspace/OpenBrain` on `silenus`. Auth is a **read-only deploy key** (`silenus-pull-only`; keypair at `~/.ssh/id_ed25519_openbrain` on silenus, pubkey added via `gh api` from aidaryl) — pushes from silenus are denied by design. GitHub's SSH host key was fingerprint-verified against the published value before being added to silenus's `known_hosts`.

A reboot of `silenus` the same day exposed that `opencode service start` does **not** survive reboots (Serve URL → 502, tablet couldn't connect): no user unit, linger off. Fixed by installing the user unit `~/.config/systemd/user/opencode-pairing.service` (same pattern as `aidaryl`: `opencode serve --service`, `Restart=on-failure`, enabled) plus `loginctl enable-linger daryl`. Verified after: service listening on `100.104.4.58:49374`, catalog still locked to the three llama.cpp models (env persists in `service.json`), Serve URL returns 200 with auth. The Tailscale Serve config itself did survive the reboot — only the opencode process needed the unit.

Later the same day: silenus's model catalog was narrowed to **`Qwen4-35B-A3B-UD-Q4_K_XL` only** (the other two entries removed from `provider.llama-cpp.models` in its `opencode.json`; full config backed up as `opencode.json.bak-all3`). Reason: with `--models-max 1` on the shared router, a session landing on a non-resident model triggers a purge + 40–60s reload, and that happened often enough to be annoying. Verified: `opencode models` lists one model; a test `opencode run` answered immediately (Qwen4 is the router's boot default). Note this makes silenus's config deliberately diverge from `aidaryl`'s — re-syncing the config overwrites the filter (see `opencode-setup.md` → "Second server host").

### 2026-12-27 — Qwen4 preset: `parallel = 1`

`model-switching/models.preset.ini` → `[Qwen4-35B-A3B-UD-Q4_K_XL]` now sets `parallel = 1`: requests are **queued** so each one can use the full 131072 context instead of sharing the KV cache across parallel slots. Added by an agent after responses were taking forever under the default parallelism. Preset edits hot-reload (`curl ".../models?reload=1"`) — no service restart needed.

### 2026-12-20 — Laptop switch: agents now also run on the Ubuntu laptop

The former macOS laptop was replaced by an Ubuntu desktop (`daryl-ubuntu-laptop`, Ubuntu 26.04.1, Tailscale `100.84.201.111`), where coding agents now run alongside the workstation `aidaryl`. The laptop's opencode is the **2.x line** (apt package `opencode` — "OpenCode native desktop client" 2.6.6) with a 2.x-format config pointing at the same three models; the workstation stays on 1.x until migrated. The macOS `oc` helper / Keychain setup is retired (see `docs/opencode-setup.md` → Remote access).

- API key file present on the laptop (`~/.config/llama-server/api-key`, mode 600); the server is reachable over Tailscale (`/health` ok).
- **Gaps on the laptop:** no `~/.ssh/config` (no `local-ai` alias), and its `~/.ssh/id_ed25519` key is **not yet authorized** on the server (`Permission denied (publickey)`). One-time fix: append the laptop's pubkey to `~/.ssh/authorized_keys` on the server, then add the alias (snippet in `docs/laptop.md`).
- `opencode attach` requires matching versions, so the laptop (2.x) can't attach to the workstation's 1.x `opencode-server` until `aidaryl` migrates to OpenCode 2; the web UI works regardless.
- Docs updated: `AGENTS.md`, `readme.md`, `common-commands.md`, `docs/workstation.md`, `docs/opencode-setup.md`, new `docs/laptop.md`.

### 2026-12-20 — Added Qwen4-35B-A3B (Unsloth UD-Q4_K_XL)

The ggml-org Q4_K_M predates the Dec 7 MTP update (see the entry below), so the user approved an exception for Unsloth's quant. Unsloth is a well-known quantizer, but not the Qwen org or ggml-org.

**Source:** `unsloth/Qwen4-35B-A3B-GGUF`, pinned at revision `3260a77d6f04ad2a5b227b1915b6a1d148140fad`. Lookalike repos exist (`SC117/…-abliterated-UD-GGUF`, `…-Uncensored-GGUF`, …), so always check the exact repo ID.

| File (now in `~/models/Qwen4-35B-A3B-UD-Q4_K_XL/`) | Bytes | HF date | sha256 (= HF LFS oid) |
|---|---|---|---|
| `Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf` | 24,719,106,144 | 2026-12-07 | `df7f699db92f4950ec820c89925eb40d912ea6a4c3f0388610b37ffe8a9421e6` |
| `Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf` | 11,520,258,240 | 2026-12-04 | `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4` |
| `mmproj-Qwen4-35B-A3B-BF16.gguf` (upstream `mmproj-BF16.gguf`) | 902,822,144 | 2026-12-04 | `db3ccef727493272bd338ca87a3e186caaf5fe442118de1c561f7e07ac15a70e` |

- Part 1 holds the weights and the updated MTP layer (block 40, 6 `nextn` tensors). Part 2 is a single tensor, `per_layer_token_embd` (the PLE n-gram table, IQ4_NL), byte-identical across all Unsloth quants and untouched by the MTP update. The mmproj contains no MTP. Architecture `qwen4exp` is supported by v1.2.0.

**Vetting** (downloads into an empty staging folder; checks run with `python3 -I`):

- sha256 of every file matched the LFS sha256 from `api/models/<repo>/tree/<rev>/…`. The split metadata says 2 parts / 912 tensors, and 911 + 1 were present.
- `model-switching/gguf_vet.py` (uses the llama.cpp checkout's `gguf-py`). The server has no numpy/pip/venv, so the official numpy 2.5.5 wheel from PyPI was sha256-checked and unzipped into `~/model-vetting/lib`. Results:
  - **Trailing bytes:** 0 in all 3 files.
  - **Metadata:** the only URL is `general.repo_url` (Unsloth's HF page).
  - **Chat template** (11,373 chars, read in full): only message/tool-call formatting; no shell commands, URLs or run-this instructions. The only injected text is "Reasoning effort is set to X." plus the standard tool-format description.
  - **Template vs official:** the official Qwen repo ships no Jinja template (`chat_template: null`, it uses a Python encoder). Diffed instead against ggml-org's official GGUF (its metadata-only 10.9 MB first part): it differs only in where the `{% generation %}` training-mask markers sit, and renders the same text.

**Config** (`[Qwen4-35B-A3B-UD-Q4_K_XL]` in the preset): `ctx-size 131072`, **q8_0 KV**, `spec-type draft-mtp`, `spec-draft-n-max 2`, **`tensor-split 52,48`**, explicit `mmproj`. Measured (VRAM used, GiB of 16):

| Config | GPU 0 idle / peak | GPU 1 idle / peak | Result |
|---|---|---|---|
| f16 KV, no MTP | 14.6 / 14.7 | 14.3 / 14.3 | OK, 62 tok/s (image reply) |
| f16 KV + MTP | — | — | **load fails**: MTP draft context needs 0.5–1 GB more compute buffer → OOM on GPU 1 |
| q8_0 KV + MTP, even split | 13.9 / 14.0 | 15.5 / **15.5** | OK but GPU 1 only ~0.47 GiB free |
| **q8_0 KV + MTP, 52/48 (current)** | 14.4 / 14.5 | 14.9 / 15.0 | peaks with a 1600² image + a 67.7K-token prompt: ~1.5 / ~1.0 GiB free |

- **Speed with MTP:** ~100 tok/s code (draft acceptance ~80%), 89–93 tok/s image replies, ~106 tok/s short answers. Prompt processing 2,800 tok/s at 67.7K tokens (needle-in-haystack answered correctly). Load ~55 s.
- **Vision spike** is small (~+120 MiB above idle): compute buffers are reserved at load. Max image tokens default to 2116 (`--image-max-tokens` up to 4096 would cost more VRAM).
- **RAM (VM: 32 GiB):** child RSS ~1.5 GB, system "used" peaked at 5.9 GB. The n-gram table is mmap-read on demand (`--lazy-mode auto`, tensors > 4 GiB), so it only takes reclaimable page cache. **32 GiB is enough; no host change needed.** Don't add `n-cpu-moe` without revisiting this: CPU experts would need real RAM.
- **Reasoning:** the template supports `low` / `high` / `xhigh`; `none` works too (llama.cpp turns it into thinking off). opencode entry added with variants off/low/high/xhigh; tool calls verified (`opencode run` globbed and read a file).
- **Made the boot default** (same day): `load-on-startup = true` moved from the 27b section to Qwen4. Verified with a service restart (Qwen4 loaded in 16 s from page cache). `~/upgrade-v120.sh` now waits for Qwen4 instead of the 27b.
- **Removed the `my-model` / `llama-cpp/my-model` alias** (same day). In 14 days of server logs it appeared only in startup lines, never in a client request, and no opencode config used it. After `?reload=1`, `my-model` returns 400.
- **Router discovery:** split parts lying flat in `~/models` would each be listed as a model, so a split model goes in a subfolder (ID = folder name; the router loads the `-00001-of-` shard and auto-detects the mmproj).

### 2026-12-20 — llama.cpp v0.9.0 → v1.2.0 (b13368, commit `7b923e60a`) + API key

**How:** same safe-upgrade pattern as v0.9.0 (below): `cp -a ~/llama.cpp/build/bin ~/llama-server-bin-backup-pre-v120` (459M) → `git fetch --tags && git checkout v1.2.0` (tag `b13368` is the same commit) → `cmake -S . -B build && cmake --build build --config Release -j8` (~15 min) → detached swap `~/upgrade-v120.sh` (copy of `upgrade-v090.sh`, plus it now also waits for the boot-default 27b to reach `loaded`, since in router mode `/health` is ok before any model loads).

**First swap failed → auto-rollback worked.** v1.2.0 adds a hard startup check: server tools / MCP servers / `--webui-mcp-proxy` on a non-loopback address **without an API key** → `exit 1` (`set --api-key, bind to 127.0.0.1, or pass --allow-unauthenticated-tools`). systemd crash-looped; after 8 min the script restored the v0.9.0 binaries. (The restore overwrote the v1.2.0 binaries in `build/bin`; `cmake --build` relinked them in ~1 min from the kept objects.)

**Fix — API key (chosen over `--allow-unauthenticated-tools` and dropping the MCP proxy):**

- Key: `openssl rand -hex 32` in `~/.config/llama-server/api-key` (mode 600) on the server **and** the workstation — same path, never in the repo. `model-switching/install.sh` generates one if missing.
- Unit: `--api-key-file %h/.config/llama-server/api-key` (old unit: `~/.llama-server.service.pre-apikey.bak`).
- opencode: `"apiKey": "{file:~/.config/llama-server/api-key}"` in the provider options, then `systemctl --user restart opencode-server` (old config: `~/.config/opencode/opencode.json.pre-apikey.bak`).
- Public without key: only `/health`, `/v1/health` and the web-UI files. `/models`, `/v1/*`, load/unload, `?reload=1` all need `Authorization: Bearer <key>` (or `X-Api-Key`). The web UI prompts for the key once per browser.
- Preflight before the second swap: a test router on :8099 bound to 0.0.0.0 with the key file and a no-load preset → health 200, `/v1/models` 401 without key / 200 with it.

**Result:** second swap 10 s downtime. Verified: 27b, `my-model` alias and 35b all answer chat (35b switch 63 s), image input on 35b, 401 without key, web UI served, `opencode run` through the key file. VRAM with 35b loaded unchanged (GPU0 13.7 GiB / GPU1 12.0 GiB).

**Gotcha — `pgrep -f` / `pkill -f` self-match:** a pattern that appears in your own `ssh '...'` command line matches that shell. `pkill -f "port 8099"` killed the session running it, and a leftover `while pgrep -f "cmake --build"` loop (which also contained `llama.cpp/build/bin/llama-server`) delayed the swap script's `stop_svc` by 60 s until its `pkill -9` killed it. Kill by PID (`$!`).

**Qwen4-35B-A3B — deferred** (later the same day the Unsloth UD-Q4_K_XL was added instead — see the entry above). The only official GGUF is `ggml-org/Qwen4-35B-A3B-GGUF` (the Qwen org publishes safetensors/FP8 only). Its Q4_K_M is 3 split parts, 32.90 GB (30.6 GiB) in total, last changed 2026-12-04. Only the separate MTP sidecars (`mtp-*.gguf`) were updated on 2026-12-07; the main model was converted with `--no-mtp`. Required: GGUFs dated 2026-12-07 or later, so nothing was downloaded. Notes for later: the model card says the ~20B-param PLE n-gram table (IQ4_NL) is lazy-loaded from disk (`--lazy-mode auto`), so resident weights should be well below the file size. It needs `qwen4_moe` support (llama.cpp PR #33626). The mmproj is `mmproj-Qwen4-35B-A3B-Q8_0.gguf` (614 MB).

**Rollback:** `systemctl --user stop llama-server; rm -rf ~/llama.cpp/build/bin; cp -a ~/llama-server-bin-backup-pre-v120 ~/llama.cpp/build/bin; systemctl --user start llama-server` — the current unit (with `--api-key-file`) works with v0.9.0 too.

### 2026-12-06 — Workstation (`aidaryl`) cleanup + opencode server

- opencode 1.18.34 → 1.19.6 (latest 1.x). The built-in `opencode upgrade` failed because 2.x needs `opencode upgrade --major`; OpenCode 2 changes the config format (see `docs/opencode-setup.md` → Versions), so it was deferred.
- New `opencode-server` user service (Tailscale IP :4096, password-protected): the laptop runs the TUI via `opencode attach`, fixing clipboard/mouse problems of running the TUI over SSH in macOS Terminal.app (no OSC 52 support).
- Removed the standalone `claude` CLI (`~/.local/bin/claude`, `~/.local/share/claude`, 922 MB) and the `autoclaude`/`autocodex` aliases — Claude and Codex are now used through their desktop apps' remote-SSH mode. Kept the npm `@openai/codex` install: the Codex app runs `codex app-server` from it.
- Cleared npm cache (1.2 GB → 51 MB); user applied 143 apt updates and rebooted (kernel 6.8.0-142 → 6.8.0-155). All services verified after reboot.
- Web UI served over HTTPS via Tailscale Serve (`https://aidaryl.goblin-stairs.ts.net`): over plain HTTP the web app lacks `crypto.subtle`, so image attachments silently failed. Verified an image round-trip to the 27b model.
- Thinking-effort variants in `~/.config/opencode/opencode.json` (27b: off/low/medium/xhigh, 35b: off) → effort picker in opencode. Removed the empty `opencode.jsonc` stub.
- Web UI "Failed to list files": `~/ai-workspace/opencode-assistant-template` had been renamed to `assistant-template`; repointed the project + 6 sessions in opencode's DB (procedure in `docs/workstation.md`).
- Workstation reference: `docs/workstation.md`.

### 2026-12-04 — GPU-readiness wait + update-aware reboot timer (`local-ai`)

- `model-switching/wait-for-cuda.sh` (`ExecStartPre` of `llama-server`): after a reboot the user service could start before NVIDIA initialized and load the model on CPU; the service now waits (up to 120 s) until CUDA reports both GPUs.
- `maintenance/`: system timer `home-ai-reboot-check` (daily 08:00 UTC) reboots the VM when `/run/reboot-required` exists or the loaded NVIDIA kernel module differs from the installed one (unattended upgrades replacing NVIDIA userspace otherwise break CUDA → CPU fallback). Installed and verified running 2026-12-06.

### 2026-11-05 — llama.cpp b10819 (2026-09-05) → v0.9.0 (b12110, commit `cd959bae9`)

Upgraded the llama.cpp build on the AI server (`local-ai`). The old build was ~2 months / 1,307 commits behind, spanning two releases (v0.8.0, v0.9.0).

**Why:** CUDA MoE fusions (speeds up the 35b A3B model), `flash_attn_ext_rows` + multi-seq KV improvements for the 128k server, Qwen-VL image-resize fixes, a batch of server/KV-cache bug fixes, new `/v1/realtime` and `/tts` endpoints.

**How** (safe-upgrade pattern — note: the AI session driving the upgrade was itself served by this server, so the old server had to keep running until the final swap):

1. Back up the current build **before** touching sources: `cp -a ~/llama.cpp/build/bin ~/llama-server-bin-backup-pre-v090` (224M).
2. `git checkout v0.9.0` in `~/llama.cpp` (repo is now in detached HEAD at the tag — check out the new tag/branch before the next upgrade).
3. `cmake -S . -B build && cmake --build build -j8` (~8 min). The old server keeps running the whole time — a running process is unaffected by its binary/lib files being replaced on disk.
4. Verify the new binary in place: `~/llama.cpp/build/bin/llama-server --version`.
5. Atomic swap via a **detached** script (`~/upgrade-v090.sh` on the server, kept as a template): `systemctl --user stop llama-server` → start → poll `:8080/health` for up to 8 min → **auto-rollback** (restore backup dir + restart) if unhealthy. Detaching matters: the script survives the API downtime that would otherwise kill the driving session. Actual downtime was ~15s (model was in the page cache).

**Result:** v0.9.0 (b12110) running, identical cmdline (27b + mmproj, 128k ctx, `--webui-mcp-proxy` verified unchanged), `switch-model` unaffected.

**Artifacts on the server** (`daryl@local-ai`):

| Path | What | Keep? |
|------|------|-------|
| `~/llama-server-bin-backup-pre-v090` (224M) | Full pre-upgrade `build/bin` — rollback point | Until v0.9.0 proves stable, then delete |
| `~/upgrade-v090.sh` | The swap script (template for the next upgrade) | Yes |
| `~/.upgrade-v090.log` / `~/.upgrade-v090.status` | Swap log / final status | Optional |
| `~/llama-server-backup-20260905` (9.3M, single ELF) | Orphan from the Sept 5 upgrade. Predates the launcher+shared-libs split, so it **cannot** be used for rollback — a decoy | ~~Candidate for deletion~~ **deleted 2026-11-05** |

**Rollback (if ever needed):**

```bash
systemctl --user stop llama-server
rm -rf ~/llama.cpp/build/bin
cp -a ~/llama-server-bin-backup-pre-v090 ~/llama.cpp/build/bin
systemctl --user start llama-server
```

**Gotcha — absolute RUNPATH:** all llama.cpp binaries carry `RUNPATH=/home/daryl/llama.cpp/build/bin` (not `$ORIGIN`). Consequences:

- Running a backed-up binary *from its backup dir* loads the **current** libs out of `build/bin` — the version string looks chimeric (e.g. `0.9.0-dev (build 10819, commit 6a1a922d2)` for the old build). Verify a backup with `LD_LIBRARY_PATH=<backup-dir> <backup-dir>/llama-server --version` instead (returns the true `0.4.0-dev, build 10819`).
- Rollback only works as a **full-directory restore** into `build/bin` (as above) — never partial copies, or binaries and libs will mix versions.

### 2026-11-06 — Migrated model switching to llama.cpp router mode

Replaced the custom restart-based model switcher (`active.conf` symlink + `configs/*.conf` + `systemctl --user restart`) with llama.cpp's built-in model management (router mode), which v0.9.0 ships.

**Why:** one service now knows both models; switching is `POST /models/load` — no service restart, API stays up, and a model child crashing no longer kills the service.

**What changed:**

- Service unit (`~/.config/systemd/user/llama-server.service`) now runs router mode: `--models-dir ~/models --models-preset ~/home-ai-server/model-switching/models.preset.ini --models-max 1 --host 0.0.0.0 --port 8080 --webui-mcp-proxy`. The router never touches the GPU; each model runs in its own child process.
- `--models-max 1` = one model resident at a time (32GB VRAM can't hold both); a switch purges the loaded model *before* loading the new one (~40-60s), and a model serving a request is never unloaded mid-stream.
- Per-model config moved from `configs/{27b,35b}.conf` (KEY=VALUE + EnvironmentFile) to `model-switching/models.preset.ini` (INI: shared flags in `[*]`, per-model sections named after the flat `.gguf` filename). Unknown keys are a hard error. 27b carries `load-on-startup = true`. Preset edits apply without restart via `GET /models?reload=1`.
- **Model IDs are now the filenames** (`Qwen3.8-27B-Q4_K_M`, `Qwen_Qwen3.6-35B-A3B-Q4_K_M`) and are **required** in every request (missing/unknown → 400). Previously the single-model server ignored the field entirely.
- Switcher scripts were initially migrated to API calls (`POST /models/load` + poll `GET /models` until `status.value == "loaded"`), then **removed the same day in favor of the llama.cpp web UI** (`http://<server>:8080`) for model switching. Both models are listed in the workstation's `~/.config/opencode/opencode.json` so opencode's `/model` command switches between them (the router auto-loads the selected model on the next request).
- Temporary preset aliases `my-model` / `llama-cpp/my-model` → 27b keep the pre-migration opencode session (which sends `my-model`) working; remove the `alias` line + `?reload=1` once unused.
- Deleted stale models from `~/models/`: `google_gemma-4-31B-it-Q4_K_M`, `Qwen3.6-27B-Q4_K_M`, `Qwen_Qwen3.5-27B-Q4_K_M` + orphaned `mmproj-27B-BF16.gguf` (~54GB freed; `~/models/` now holds exactly the 2 active models + their 2 mmprojs).
- Known deltas: pinned `ctx-size` disables `--fit` auto-sizing (intended); mmproj is not in the router's memory measurements (irrelevant with `--models-max 1`); flat `mmproj*.gguf` files are not auto-attached (hence explicit `mmproj =` per model).

**How:** preflight (router on :8099 with a no-load preset — validated INI, discovery, aliases, zero VRAM use) → detached swap script (`~/migrate-router.sh`, auto-rollback to the backed-up unit) → verified: health, both models chat via canonical names + alias, missing-model 400, full 35b↔27b switch round-trip, opencode session survived throughout.

**Rollback (pre-router single-model mode):** the old unit is at `~/.llama-server.service.pre-router.bak`. The legacy `configs/` were removed from the repo after the migration (still present on the server; restorable from git history, e.g. `git checkout 8d3b499 -- model-switching/configs`) — restore them plus an `active.conf` symlink pointing at one, then:

```bash
cp ~/.llama-server.service.pre-router.bak ~/.config/systemd/user/llama-server.service
systemctl --user daemon-reload
systemctl --user restart llama-server
```

---

## System Overview

```
TrueNAS SCALE (ElectricEel-24.10.2.2)
├── Host GPU: AMD Radeon (Ryzen 7600X iGPU) — reserved for TrueNAS
├── Isolated GPUs: 2× NVIDIA RTX 4060 Ti 16GB — passed to VM
└── VM: "AIserver" (Ubuntu Server 24.04 LTS)
    ├── llama-server (systemd service, starts on boot)
    ├── Models (router, one resident): Qwen4 35B-A3B UD-Q4_K_XL (boot default), Qwen 3.8 27B, Qwen 3.6 35B-A3B — all with vision mmproj
    └── OpenAI-compatible API on port 8080
```

### Boot Chain

TrueNAS boots → VM "AIserver" auto-starts → systemd starts `llama-server` → API available at `http://<VM-IP>:8080/v1/`

---

## Hardware

| Component | Details |
|-----------|---------|
| CPU | AMD Ryzen 5 7600X (6 cores / 12 threads) |
| RAM | 64 GB DDR5 |
| GPU 0 | NVIDIA RTX 4060 Ti 16GB (`0000:01:00.0`) — isolated for VM |
| GPU 1 | NVIDIA RTX 4060 Ti 16GB (`0000:11:00.0`) — isolated for VM |
| iGPU | AMD Radeon (Raphael, `0000:12:00.0`) — used by TrueNAS host |
| Total VRAM | 32,760 MiB (~32 GB) across both GPUs |

### VRAM Budget (Qwen 3.6 35B-A3B Q4_K_M + mmproj)

> Original single-model budget. For the current Qwen4 setup (q8_0 KV, MTP, `tensor-split 52,48`) see the "Added Qwen4-35B-A3B" entry in the Upgrade Log above.

The model file is ~19.9 GiB. Model weights use ~20,117 MiB across both GPUs plus ~273 MiB on CPU. The vision projector (mmproj-BF16) adds ~861 MiB to GPU 0, plus a ~248 MiB vision compute buffer.

This is a hybrid architecture (Gated Delta Net + MoE) — only 10 of 40 layers use traditional KV-cache attention. KV cache scales at roughly **19.5 MiB per 1K tokens**.

| Context Size | KV Cache | GPU 0 Free | GPU 1 Free | Notes |
|-------------|----------|-----------|-----------|-------|
| 60K | ~1,175 MiB | ~2,990 MiB | ~4,508 MiB | Comfortable headroom |
| 130K (current) | ~2,540 MiB | ~2,162 MiB | ~4,000 MiB | Stable, room for vision |
| 150K | ~2,930 MiB | ~1,770 MiB | ~3,610 MiB | Tight on GPU 0 with images |
| 190K (theoretical max) | ~3,710 MiB | ~990 MiB | ~2,830 MiB | Risky, likely OOM with images |

**Note:** GPU 0 is the bottleneck because it hosts the vision encoder and its compute buffer. Image processing causes temporary VRAM spikes on GPU 0.

---

## TrueNAS Configuration

### BIOS Settings (Required)

These must be set in the motherboard BIOS before TrueNAS can do GPU passthrough:

- **Integrated Graphics / IGFX Multi-Monitor**: Enabled / Force
- **Initial Display Output / Primary Display**: iGPU / Integrated Graphics
- **IOMMU / AMD-Vi**: Enabled
- **SVM Mode**: Enabled
- **Above 4G Decoding**: Enabled
- **Re-Size BAR Support**: Enabled

### GPU Isolation

Location: **System → Advanced Settings → Isolated GPU Device(s) → Configure**

Both RTX 4060 Ti cards are isolated. The AMD Raphael iGPU is NOT isolated (kept for TrueNAS host). A reboot is required after changing GPU isolation.

**Warning:** Isolated GPUs are unavailable to TrueNAS Apps (e.g., Ollama containers). If you need GPUs for Apps, you must un-isolate them and remove them from the VM.

### VM Configuration ("AIserver")

Location: **Virtualization → Virtual Machines → AIserver**

| Setting | Value |
|---------|-------|
| Guest OS | Linux |
| Start on Boot | Yes |
| Boot Loader | UEFI |
| Virtual CPUs | 1 |
| Cores | 4 |
| Threads | 2 |
| CPU Mode | Host Passthrough |
| Memory | 32 GiB |
| Disk | 200 GiB VirtIO zvol at `unprotectedStorage/virtualMachines` |
| NIC | VirtIO on `enp6s0` |
| GPUs | Both RTX 4060 Ti (isolated) |
| Hide from MSR | Yes |
| Ensure Display Device | Yes |
| Display | SPICE (for console access during setup) |

---

## VM Internal Configuration

### OS

Ubuntu Server 24.04 LTS. SSH enabled. User: `<user>`.

### NVIDIA Driver

Installed via Ubuntu repository:

```bash
sudo apt install -y ubuntu-drivers-common
sudo ubuntu-drivers devices          # lists available drivers
sudo apt install -y nvidia-driver-580-open   # installed version
```

Verify: `nvidia-smi` should show both GPUs with 16,380 MiB each.

### CUDA Toolkit

```bash
sudo apt install -y nvidia-cuda-toolkit
```

Verify: `nvcc --version`

### llama.cpp

Built from source with CUDA support:

```bash
cd ~/llama.cpp
git clone https://github.com/ggml-org/llama.cpp.git  # if fresh install
cmake -B build -DGGML_CUDA=ON
cmake --build build --config Release -j$(nproc)
```

Binaries are in `~/llama.cpp/build/bin/`:
- `llama-server` — HTTP server with OpenAI-compatible API
- `llama-cli` — interactive CLI
- `llama-bench` — benchmarking tool

To update llama.cpp:

```bash
cd ~/llama.cpp
git pull
cmake --build build --config Release -j$(nproc)
sudo systemctl restart llama-server
```

### Models

Stored in `~/models/`. Currently downloaded:

| File | Type | Size |
|------|------|------|
| `Qwen_Qwen3.6-35B-A3B-Q4_K_M.gguf` | 35B MoE main model (Q4_K_M) | ~19.9 GiB |
| `mmproj-BF16.gguf` | 35B vision projector (BF16) | ~861 MiB |
| `Qwen3.8-27B-Q4_K_M.gguf` | 27B dense main model (Q4_K_M) | ~16.5 GB |
| `mmproj-Qwen3.8-27B-bf16.gguf` | 27B vision projector (BF16) | ~? MiB |
| `Qwen3.6-27B-Q4_K_M.gguf` | 27B dense model (Q4_K_M) | ~? GB |
| `Qwen_Qwen3.5-27B-Q4_K_M.gguf` | Older 27B model (Q4_K_M) | ~16.5 GB |
| `Qwen_Qwen3.5-27B-Q6_K.gguf` | Older 27B model (Q6_K) | ~22 GB |
| `google_gemma-4-31B-it-Q4_K_M.gguf` | Gemma 4 31B model (Q4_K_M) | ~? GB |
| `mmproj-27B-BF16.gguf` | 27B vision projector (BF16) | ~? MiB |

Sources:
- Qwen 3.6 35B: [bartowski/Qwen_Qwen3.6-35B-A3B-GGUF](https://huggingface.co/bartowski/Qwen_Qwen3.6-35B-A3B-GGUF)
- 35B Vision projector: [unsloth/Qwen3.6-35B-A3B-GGUF](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF) (file: `mmproj-BF16.gguf`)
- Qwen 3.8 27B: [bartowski/Qwen3.8-27B-GGUF](https://huggingface.co/bartowski/Qwen3.8-27B-GGUF)
- Qwen 3.6 27B: [bartowski/Qwen_Qwen3.6-27B-GGUF](https://huggingface.co/bartowski/Qwen_Qwen3.6-27B-GGUF)
- Qwen 3.5 27B: [bartowski/Qwen_Qwen3.5-27B-GGUF](https://huggingface.co/bartowski/Qwen_Qwen3.5-27B-GGUF)
- Gemma 4 31B: [google/gemma-4-31B-it](https://huggingface.co/google/gemma-4-31B-it)

To download a new model:

```bash
cd ~/models
wget https://huggingface.co/<repo>/resolve/main/<filename>.gguf
```

---

## llama-server Service

### Configuration File

**`/etc/llama-server.conf`**

```ini
MODEL_NAME=Qwen_Qwen3.6-35B-A3B-Q4_K_M.gguf
MMPROJ_NAME=mmproj-BF16.gguf
GPU_LAYERS=99
HOST=0.0.0.0
PORT=8080
CTX_SIZE=130000
```

| Variable | Description |
|----------|-------------|
| `MODEL_NAME` | Filename of the GGUF model file in `~/models/` |
| `MMPROJ_NAME` | Filename of the vision projector GGUF in `~/models/` |
| `GPU_LAYERS` | Number of layers to offload to GPU. `99` = all layers |
| `HOST` | Listen address. `0.0.0.0` = accessible from network |
| `PORT` | HTTP port for the API |
| `CTX_SIZE` | Context window in tokens. See VRAM budget table above |

### Service File

**`/etc/systemd/system/llama-server.service`**

```ini
[Unit]
Description=llama.cpp Server
After=network.target

[Service]
Type=simple
User=<user>
EnvironmentFile=/etc/llama-server.conf
ExecStart=/home/<user>/llama.cpp/build/bin/llama-server \
    -m %h/models/${MODEL_NAME} \
    --mmproj %h/models/${MMPROJ_NAME} \
    -ngl ${GPU_LAYERS} \
    --host ${HOST} \
    --port ${PORT} \
    -c ${CTX_SIZE} \
    --flash-attn on
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Common Commands

See [`common-commands.md`](../common-commands.md) for systemd management commands.

### Switching Models

The old workflow described above has been replaced by the model-switching tool. See [`model-switching/README.md`](../model-switching/README.md) for the current method.

---

## API Usage

The server exposes an OpenAI-compatible API at `http://<VM-IP>:8080/v1/`.

### Chat Completions

```bash
curl http://<VM-IP>:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [{"role": "user", "content": "Hello!"}],
    "max_tokens": 200
  }'
```

### Vision (Image Input)

```bash
# Using base64-encoded image
curl http://<VM-IP>:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [{
      "role": "user",
      "content": [
        {"type": "text", "text": "What is in this image?"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,<BASE64_DATA>"}}
      ]
    }],
    "max_tokens": 500
  }'
```

### From Python (using openai library)

```python
from openai import OpenAI

client = OpenAI(base_url="http://<VM-IP>:8080/v1", api_key="<contents of ~/.config/llama-server/api-key>")

response = client.chat.completions.create(
    model="qwen3.6-35b-a3b",  # model name is ignored, uses whatever is loaded
    messages=[{"role": "user", "content": "Hello!"}],
    max_tokens=200,
)
print(response.choices[0].message.content)
```

### Web UI

llama.cpp includes a built-in web UI at `http://<VM-IP>:8080/` for interactive chat. It supports image uploads via the attachment menu.

### Health Check

```bash
curl http://<VM-IP>:8080/health
```

---

## Troubleshooting

### Server won't start

```bash
sudo journalctl -u llama-server --no-pager -n 50
```

Common causes:
- **CUDA OOM**: Reduce `CTX_SIZE` in `/etc/llama-server.conf`
- **Model not found**: Check `MODEL_NAME` and `MMPROJ_NAME` match files in `~/models/`
- **Argument errors**: Check llama-server docs for flag changes after updates (e.g., `--flash-attn` now requires `on`/`off`/`auto`)

### nvidia-smi shows no GPUs

- Check that GPUs are still isolated in TrueNAS Advanced Settings
- Check that the VM has GPUs assigned (VM → Edit → GPU section)
- Reboot the VM
- Reinstall drivers: `sudo apt install --reinstall nvidia-driver-580-open`

### VM won't start in TrueNAS

- Check that GPU isolation is still configured after TrueNAS updates
- TrueNAS updates can reset GPU isolation — re-isolate and reboot
- Check VM logs in TrueNAS UI for specific errors

### Slow inference / only one GPU used

- Verify both GPUs are loaded: `nvidia-smi` should show memory usage on both
- llama.cpp auto-splits layers proportionally by free VRAM
- Use `-ts 1,1` flag for forced even split (add to service file ExecStart)

### Vision not working / segfault on image

- Ensure `mmproj-BF16.gguf` is present and the path in the config is correct
- Check logs for "loaded multimodal model" confirmation at startup
- Update llama.cpp to the latest build — vision support for Qwen3.6 is very new
- Reduce `CTX_SIZE` if OOM occurs during image processing (images consume extra VRAM temporarily)

### Disk full

```bash
df -h /
```

To expand: increase the zvol size in TrueNAS Datasets, then inside VM:

```bash
sudo growpart /dev/vda 3
sudo pvresize /dev/vda3
sudo lvextend -l +100%FREE /dev/ubuntu-vg/ubuntu-lv
sudo resize2fs /dev/ubuntu-vg/ubuntu-lv
```

### VM networking issues

- If VM has no internet: try enabling "Trust Guest Filters" on the VM NIC device in TrueNAS
- To access TrueNAS storage from VM: set up a network bridge (see TrueNAS docs for "Accessing NAS from VM")

---

## Expansion Ideas

### Add more models

Drop any GGUF file into `~/models/` and update `/etc/llama-server.conf`.

### Run multiple models simultaneously

Not recommended with current VRAM. Options:
- Run a small model (≤4B) on CPU only (`-ngl 0`) on a separate port
- Add a second service file pointing to a different port and config

### Audio support

llama.cpp has experimental audio model support, but audio models (Ultravox, Voxtral, Qwen3-ASR) are separate models with their own text backbone — they can't be added to Qwen3.6 as a plugin. To add audio, run a second llama-server instance on CPU with a small audio model like Qwen3-ASR 1.7B on a separate port.

### Upgrade to larger models

With 32 GB total VRAM, max practical model sizes:
- Q4_K_M: up to ~70B parameters (would need ~38 GB, partial CPU offload)
- Q8_0: up to ~27B parameters
- For 70B+ models fully on GPU, you'd need additional/larger GPUs

### Performance optimization

- Install `libnccl-dev` and rebuild llama.cpp for better multi-GPU communication
- Use `-sm row` split mode for potentially better multi-GPU utilization
- Use `--cache-type-k q8_0 --cache-type-v q8_0` to compress KV cache and fit more context
- Pin CPU cores to VM for more consistent performance

### Reverse proxy with HTTPS

Install nginx on the VM or on another machine:

```nginx
server {
    listen 443 ssl;
    server_name ai.yourdomain.com;
    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    location / {
        proxy_pass http://localhost:8080;
    }
}
```

---

## Key File Locations

This file is a build log and reference — **not the source of truth**. For current configuration, see:

| File | Purpose |
|------|---------|
| `AGENTS.md` | Orientation for AI agents (start here) |
| `model-switching/models.preset.ini` | Per-model server configuration (router-mode presets) |
| `model-switching/llama-server.service` | Systemd user service definition |
| `model-switching/README.md` | Managing the service, switching models, changing config |
| `~/llama.cpp/` | llama.cpp source and build |
| `~/llama.cpp/build/bin/` | Compiled binaries |
| `~/models/` | GGUF model files and vision projectors |
| `README.md` (root) | Overview of the repo |
| `docs/workstation.md` | The workstation (`aidaryl`), an agent host: tools, services, maintenance |
| `docs/laptop.md` | The laptop (`daryl-ubuntu-laptop`), the second agent host |
| `maintenance/` | Update-aware reboot timer for the inference VM |

## Relevant Documentation

- [TrueNAS 24.10 VM Documentation](https://www.truenas.com/docs/scale/24.10/scaletutorials/virtualization/)
- [TrueNAS GPU Isolation](https://www.truenas.com/docs/scale/24.10/scaletutorials/systemsettings/advanced/managegpuscale/)
- [llama.cpp Build Docs](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md)
- [llama.cpp Server Docs](https://github.com/ggml-org/llama.cpp/blob/master/examples/server/README.md)
- [llama.cpp Multimodal Docs](https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md)
- [Qwen 3.6 35B-A3B (HuggingFace)](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [Qwen 3.6 35B-A3B GGUFs (bartowski)](https://huggingface.co/bartowski/Qwen_Qwen3.6-35B-A3B-GGUF)
- [Qwen 3.6 35B-A3B GGUFs (unsloth)](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF)

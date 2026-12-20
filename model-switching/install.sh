#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 0. API key (required since llama.cpp v1.2.0: --webui-mcp-proxy on a non-loopback
#    address refuses to start without one). Kept out of the repo; copy the same
#    file to every client machine (opencode reads it via {file:...}).
KEYFILE="$HOME/.config/llama-server/api-key"
if [[ ! -s "$KEYFILE" ]]; then
    (umask 077; mkdir -p "$(dirname "$KEYFILE")"; openssl rand -hex 32 > "$KEYFILE")
    echo "Generated API key in $KEYFILE - copy it to clients."
fi

# 1. Install the user systemd unit (router mode — the load-on-startup model in the preset auto-loads)
mkdir -p "$HOME/.config/systemd/user"
cp "$ROOT/llama-server.service" "$HOME/.config/systemd/user/llama-server.service"

# 2. Enable lingering so the service runs at boot without login (needs sudo, one-time)
if ! loginctl show-user "$USER" 2>/dev/null | grep -q 'Linger=yes'; then
    echo "Enabling lingering for $USER (one-time sudo)..."
    sudo loginctl enable-linger "$USER"
fi

# 3. Reload + enable + start
systemctl --user daemon-reload
systemctl --user enable llama-server
systemctl --user restart llama-server

echo
echo "Installed. llama-server running in router mode (boot-default model auto-loads at startup)."
echo "Switch models from the web UI: http://<server-ip>:8080 (or POST /models/load)"

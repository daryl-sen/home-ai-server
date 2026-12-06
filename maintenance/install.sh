#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

sudo install -d -m 0755 /usr/local/libexec
sudo install -m 0755 "$root/reboot-if-needed.sh" /usr/local/libexec/home-ai-reboot-if-needed
sudo install -m 0644 "$root/home-ai-reboot-check.service" /etc/systemd/system/home-ai-reboot-check.service
sudo install -m 0644 "$root/home-ai-reboot-check.timer" /etc/systemd/system/home-ai-reboot-check.timer
sudo systemctl daemon-reload
sudo systemctl enable --now home-ai-reboot-check.timer
sudo systemctl list-timers home-ai-reboot-check.timer --no-pager

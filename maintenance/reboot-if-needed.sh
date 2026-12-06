#!/usr/bin/env bash
set -euo pipefail

# A new NVIDIA userspace package cannot talk to the old module still in memory.
# Also honor Ubuntu's reboot-required marker for kernel and other updates.
if [[ -e /run/reboot-required ]]; then
    echo 'Reboot required by installed updates'
    exec /usr/bin/systemctl reboot
fi

if [[ -r /proc/driver/nvidia/version ]]; then
    loaded_version=$(awk '/NVRM version:/ { for (i = 1; i <= NF; i++) if ($i ~ /^[0-9]+\.[0-9]+\.[0-9]+$/) { print $i; exit } }' /proc/driver/nvidia/version)
    installed_version=$(modinfo -F version nvidia)
    if [[ -n "$loaded_version" && -n "$installed_version" && "$loaded_version" != "$installed_version" ]]; then
        echo "NVIDIA module mismatch: loaded $loaded_version, installed $installed_version; rebooting"
        exec /usr/bin/systemctl reboot
    fi
fi

echo 'No reboot needed'

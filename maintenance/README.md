# Reboot check for GPU driver updates

Ubuntu unattended upgrades can replace NVIDIA user-space libraries while the
old kernel module remains loaded. CUDA then fails and llama.cpp falls back to
CPU inference. This systemd timer checks daily at **08:00 UTC**, after the
VM's usual unattended-upgrades run. It reboots only when Ubuntu has created
`/run/reboot-required` or the loaded NVIDIA module differs from the installed
module. The timer does not catch up after a missed run (`Persistent=false`).

Install on the VM (requires administrator authentication once):

```bash
bash ~/home-ai-server/maintenance/install.sh
```

The first installation enables future checks; it does not reboot immediately.
To fix an existing mismatch, reboot once with `sudo systemctl reboot`. After
the VM returns, verify `nvidia-smi` shows both cards and inspect
`journalctl --user -u llama-server -n 100 --no-pager` after loading a model.

Check the schedule with `systemctl list-timers home-ai-reboot-check.timer`.
Disable it with `sudo systemctl disable --now home-ai-reboot-check.timer`.

#!/usr/bin/env bash
set -euo pipefail

# The user service can start before the system NVIDIA devices are ready.
# Check CUDA itself, not just /dev/nvidia* or nvidia-smi, before loading models.
for ((attempt = 1; attempt <= 60; attempt++)); do
    if /usr/bin/python3 -c 'import ctypes, sys
cuda = ctypes.CDLL("libcuda.so.1")
count = ctypes.c_int()
sys.exit(0 if cuda.cuInit(0) == 0 and cuda.cuDeviceGetCount(ctypes.byref(count)) == 0 and count.value >= 2 else 1)' 2>/dev/null; then
        echo 'CUDA ready: both GPUs detected'
        exit 0
    fi
    sleep 2
done

echo 'CUDA did not detect both GPUs within 120 seconds' >&2
exit 1

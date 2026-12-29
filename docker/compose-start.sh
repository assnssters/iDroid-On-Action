#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
if [[ $(uname -m) != aarch64 ]]; then
  echo '[idroid] This image needs a native ARM64 Linux Docker host.' >&2
  exit 1
fi
export XDG_RUNTIME_DIR=/run/idroid
export LP_NUM_THREADS="${LP_NUM_THREADS:-3}"
install -d -m 700 "$XDG_RUNTIME_DIR"
cd /opt/idroid/gpu
./gpu-host --no-pool --no-frame-hint "$XDG_RUNTIME_DIR/device" &
gpu_pid=$!
trap 'kill "$gpu_pid" 2>/dev/null || true' EXIT
for _ in {1..100}; do
  if [[ -S "$XDG_RUNTIME_DIR/device" ]]; then
    echo '[idroid] vGPU ready; starting iOS with Sileo and tweak loading.'
    # One guest boot. tini forwards shutdown to both the guest and graphics host.
    exec /opt/idroid/docker/entrypoint.sh "$@"
  fi
  if ! kill -0 "$gpu_pid" 2>/dev/null; then
    echo '[idroid] The Vulkan service exited before becoming ready.' >&2
    exit 1
  fi
  sleep .1
done
echo '[idroid] The Vulkan service did not create its socket within 10 seconds.' >&2
exit 1

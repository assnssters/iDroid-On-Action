#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
if [[ $(uname -m) != aarch64 ]]; then
  echo '[graphics] This service needs a native ARM64 Linux Docker host.' >&2
  exit 1
fi
export XDG_RUNTIME_DIR=/run/idroid LP_NUM_THREADS=3
install -d -m 700 "$XDG_RUNTIME_DIR"
# Clear the previous readiness line before starting a new host, never a guest.
: > "$XDG_RUNTIME_DIR/gpu.log"
cd /opt/idroid/gpu
exec ./gpu-host --no-pool --no-frame-hint "$XDG_RUNTIME_DIR/device" \
  > >(tee "$XDG_RUNTIME_DIR/gpu.log") 2>&1

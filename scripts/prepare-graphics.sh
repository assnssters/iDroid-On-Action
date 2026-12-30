#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
bundle=${1:?Expected a Metal driver directory from the release APK}
base="$RUNNER_TEMP/graphics"
install -d -m 700 "$base/socket"
# Some hosted runner images already include Mesa's CPU Vulkan driver.
if ! compgen -G '/usr/share/vulkan/icd.d/lvp_icd*.json' >/dev/null || ! dpkg -s libvulkan1 >/dev/null 2>&1; then
  (sudo apt-get -qq update && sudo apt-get -qq install -y --no-install-recommends libvulkan1 mesa-vulkan-drivers) &
  mesa_pid=$!
fi
bash "$GITHUB_WORKSPACE/scripts/stage-graphics.sh" "$bundle"
cd "$base"
if [[ -n "${mesa_pid:-}" ]]; then wait "$mesa_pid"; fi
export XDG_RUNTIME_DIR="$base/socket" LP_NUM_THREADS=3
./gpu-host --no-pool --no-frame-hint "$base/socket/device" </dev/null > "$base/gpu.log" 2>&1 &
pid=$!
echo "GPU_PID=$pid" >> "$GITHUB_ENV"
for _ in {1..100}; do
  if grep -q 'gpu-host: listening on' gpu.log; then
    head -10 gpu.log
    exit 0
  fi
  kill -0 "$pid" 2>/dev/null || break
  sleep .1
done
tail -20 gpu.log
echo '::error::The Linux Vulkan service did not start.'
exit 1

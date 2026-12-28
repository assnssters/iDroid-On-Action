#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
base="$RUNNER_TEMP/graphics"
install -d -m 700 "$base/socket"
echo 'c382be4588da017c0e3c1b487b266cfc8b47beb7b8e75f8aa99b9d3ae51e2439  vendor/linux-arm64.tar.gz' | sha256sum --quiet -c -
tar -xzf vendor/linux-arm64.tar.gz -C "$base" gpu-host libreims_vgpu.so reims-vgpu-compile
# Some hosted runner images already include Mesa's CPU Vulkan driver.
if ! compgen -G '/usr/share/vulkan/icd.d/lvp_icd*.json' >/dev/null || ! dpkg -s libvulkan1 >/dev/null 2>&1; then
  (sudo apt-get -qq update && sudo apt-get -qq install -y --no-install-recommends libvulkan1 mesa-vulkan-drivers) &
  mesa_pid=$!
fi
cd "$base"
bash "$GITHUB_WORKSPACE/scripts/download.sh" idroid.apk https://github.com/tiann/iDroid/releases/download/v0.13.0/iDroid-v0.13.0.apk
echo '15ce45c1636adc0d69777b6eaf7499c42d876cc20ae7d689790e86d81407ef68  idroid.apk' | sha256sum --quiet -c -
if [[ "$SYSTEM" == macOS ]]; then
  driver=mac
else
  # fwprep tv-graphics prepares the tvOS and HomeView variants at install time.
  driver=watch
fi
unzip -q idroid.apk "assets/gpu-$driver/reims-graphics.bundle/*"
mv "assets/gpu-$driver/reims-graphics.bundle" .
find reims-graphics.bundle -name reims-graphics -type f -exec chmod 755 {} +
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

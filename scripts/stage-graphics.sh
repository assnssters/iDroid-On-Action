#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Stage the matching host and guest driver without starting the GPU service.
set -euo pipefail
bundle=${1:?Expected a Metal driver directory from the release APK}
base="$RUNNER_TEMP/graphics"
cd "$(dirname "$0")/.."
mkdir -p "$base"
echo 'b38c97a356b60c62a6235a3e6723950407b176500d49de754b1293d68c1bcd5d  vendor/linux-arm64.tar.gz' | sha256sum --quiet -c -
tar -xzf vendor/linux-arm64.tar.gz -C "$base" gpu-host libreims_vgpu.so reims-vgpu-compile licenses
bash scripts/prepare-apk.sh
cd "$base"
# fwprep tv-graphics adapts the Watch bundle for tvOS and HomeView during install.
unzip -q "$RUNNER_TEMP/idroid.apk" "assets/$bundle/reims-graphics.bundle/*"
mv "assets/$bundle/reims-graphics.bundle" .
cd reims-graphics.bundle
if [[ "$bundle" == gpu-mac ]]; then
  test -f Contents/Resources/wire-version-3
  chmod 755 Contents/MacOS/reims-graphics
else
  test -f wire-version-3
  chmod 755 reims-graphics
fi

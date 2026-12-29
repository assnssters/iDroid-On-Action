#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Build-time only. No Vulkan device initialization, tests or guest boot.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
out=/output
cd "$work"
bash "$repo/scripts/download.sh" \
  mesa-25.0.7.tar.xz https://archive.mesa3d.org/mesa-25.0.7.tar.xz
# Published by https://docs.mesa3d.org/relnotes/25.0.7.html.
sha256sum --quiet -c - <<'SUMS'
592272df3cf01e85e7db300c449df5061092574d099da275d19e97ef0510f8a6  mesa-25.0.7.tar.xz
SUMS
tar -xf mesa-25.0.7.tar.xz
patch --batch --fuzz=0 -d mesa-25.0.7 -p1 < "$repo/docker/mesa-aarch64-cpu-features.patch"
# Headless Lavapipe only. Query the kernel's CPU features at runtime; never build
# with -march=native or hard-code SVE from the build machine's CPU model.
meson setup build mesa-25.0.7 \
  --prefix=/opt/idroid/mesa --libdir=lib --buildtype=release --wrap-mode=nofallback \
  -Dplatforms=[] -Dgallium-drivers=[] -Dvulkan-drivers=swrast \
  -Dopengl=false -Dgles1=disabled -Dgles2=disabled \
  -Dglx=disabled -Degl=disabled -Dgbm=disabled \
  -Dllvm=enabled -Dshared-llvm=enabled \
  -Dzlib=enabled -Dzstd=enabled -Dexpat=enabled \
  -Dbuild-tests=false
ninja -C build -j 3
DESTDIR="$out" meson install -C build --no-rebuild
# Ship the original corresponding source (with its license notices), the applied
# patch and the build recipe alongside the locally built driver.
docs="$out/usr/share/doc/idroid/mesa"
install -d "$docs"
cp mesa-25.0.7.tar.xz "$repo/docker/mesa-aarch64-cpu-features.patch" \
  "$repo/docker/build-compose-lavapipe.sh" "$docs/"

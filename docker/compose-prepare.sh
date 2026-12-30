#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Build-time preparation only: no Docker socket, firmware extraction or guest boot.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
out=/output
guest="$out/opt/idroid/guest"
gpu="$out/opt/idroid/gpu"
install -d "$out/usr/local/bin" "$out/opt/idroid/docker" "$gpu" "$guest"

cd "$repo"
export RUNNER_TEMP="$work" SILEO=true IDROID_REF=6fdff86df8cc21aed0cf1d1e76e1f0157b6cba8a
# Use the workflow's exact kernel, assistant, package tree and graphics pair.
bash scripts/prepare-ios.sh --compose-build
bash scripts/stage-graphics.sh gpu
mv "$work/ios/ikernel" "$out/usr/local/bin/ikernel"
mv "$work/ios/Install.app" "$work/graphics/reims-graphics.bundle" "$guest/"
mv "$work/ios/guest-share.py" "$work/ios/ipa-preflight.py" "$out/opt/idroid/docker/"
mv "$work/sileo/root" "$out/opt/idroid/sileo"
mv "$work/graphics/"{gpu-host,libreims_vgpu.so,reims-vgpu-compile,licenses} "$gpu/"
echo '3c5b2124872b87c778aa2911151bff8a4623f4646a2878622f07e84298637992  vendor/idroid-dns-arm64e.tar.gz' | sha256sum --quiet -c -
tar -xOzf vendor/idroid-dns-arm64e.tar.gz idroid-dns-arm64e/idroid-dns > "$guest/idroid-dns"
install -d "$out/usr/share/doc/idroid/vendor"
cp vendor/*.tar.gz vendor/README.md "$out/usr/share/doc/idroid/vendor/"

cd "$work"
src="https://raw.githubusercontent.com/assnssters/iDroid/$IDROID_REF/docker"
bash "$repo/scripts/download.sh" \
  entrypoint.sh "$src/entrypoint.sh" \
  fetch-firmware.py "$src/fetch-firmware.py" \
  web-panel.py "$src/web-panel.py" \
  h11.deb https://deb.debian.org/debian/pool/main/p/python-h11/python3-h11_0.14.0-1.1~deb12u1_all.deb \
  wsproto.deb https://deb.debian.org/debian/pool/main/p/python-wsproto/python3-wsproto_1.2.0-1_all.deb
sha256sum --quiet -c - <<'SUMS'
70032aedd0ddc64a5bd65abfbf7907100aa8ba9fecb96743d146f6214879fcfc  entrypoint.sh
53a9217f182d5213d7a0e7162b5ea940cc36e17c4ccbe6aaa19a819eba37590c  fetch-firmware.py
a6c236c401a5a841d482b80350f2cd046978ea903cb0979aac2fb7174cf4373d  web-panel.py
012dd72786502a88b44c66a9c6e4ad3b4fdc26ec045193f565aac60295a3ca95  h11.deb
406fa84febe56fef24d05722c965f39ebccca47bb9df7c55206e67f59b474a3f  wsproto.deb
SUMS
cp entrypoint.sh fetch-firmware.py web-panel.py "$out/opt/idroid/docker/"
chmod 755 "$out/opt/idroid/docker/entrypoint.sh" "$guest/idroid-dns"
dpkg-deb -x h11.deb viewer-libs
dpkg-deb -x wsproto.deb viewer-libs
cp -a viewer-libs/usr/lib/python3/dist-packages "$out/opt/idroid/viewer-libs"
cp -a viewer-libs/usr/share/doc/. "$out/usr/share/doc/"

#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Build-time preparation only: no Docker socket, firmware extraction or guest boot.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
out=/output
guest="$out/opt/idroid/guest"
packages="$out/opt/idroid/sileo"
gpu="$out/opt/idroid/gpu"
install -d "$out/usr/local/bin" "$out/opt/idroid/docker" "$gpu" \
  "$guest" "$packages/usr/libexec" "$work/downloads" "$work/classes"

cd "$repo"
RUNNER_TEMP="$work" SILEO=true bash scripts/prepare-kernel.sh
mv "$work/ios/ikernel" "$out/usr/local/bin/ikernel"
sha256sum --quiet -c - <<'SUMS'
3c5b2124872b87c778aa2911151bff8a4623f4646a2878622f07e84298637992  vendor/idroid-dns-arm64e.tar.gz
c382be4588da017c0e3c1b487b266cfc8b47beb7b8e75f8aa99b9d3ae51e2439  vendor/linux-arm64.tar.gz
SUMS
tar -xOzf vendor/idroid-dns-arm64e.tar.gz idroid-dns-arm64e/idroid-dns > "$guest/idroid-dns"
tar -xzf vendor/linux-arm64.tar.gz -C "$gpu" gpu-host libreims_vgpu.so reims-vgpu-compile licenses
# Keep corresponding sources, licenses and rebuild instructions with the image.
install -d "$out/usr/share/doc/idroid/vendor"
cp vendor/*.tar.gz "$out/usr/share/doc/idroid/vendor/"

cd "$work"
src=https://raw.githubusercontent.com/assnssters/iDroid/7d616fcc266e2d9521ac2bb167d9cb19045a0952
java_src=https://raw.githubusercontent.com/tiann/iDroid/df9f5722b460d08635acc0d4458911d15738fd2f/app/src/dev/idroid/panel
bash "$repo/scripts/download.sh" \
  assistant.apk https://github.com/tiann/iDroid/releases/download/v0.12.0/iDroid-v0.12.0.apk \
  graphics.apk https://github.com/tiann/iDroid/releases/download/v0.13.0/iDroid-v0.13.0.apk \
  entrypoint.sh "$src/docker/entrypoint.sh" \
  fetch-firmware.py "$src/docker/fetch-firmware.py" \
  web-panel.py "$src/docker/web-panel.py" \
  guest-share.py "$src/docker/guest-share.py" \
  ipa-preflight.py "$src/scripts/ipa-preflight.py" \
  h11.deb https://deb.debian.org/debian/pool/main/p/python-h11/python3-h11_0.14.0-1.1~deb12u1_all.deb \
  wsproto.deb https://deb.debian.org/debian/pool/main/p/python-wsproto/python3-wsproto_1.2.0-1_all.deb \
  SileoBootstrap.java "$java_src/SileoBootstrap.java" \
  RealPath.java "$java_src/RealPath.java" \
  downloads/bootstrap-iphoneos-arm64.tar.zst https://apt.procurs.us/bootstraps/1900/bootstrap-iphoneos-arm64.tar.zst \
  downloads/org.coolstar.sileo_2.5.1_iphoneos-arm64.deb https://github.com/Sileo/Sileo/releases/download/2.5.1/org.coolstar.sileo_2.5.1_iphoneos-arm64.deb
sha256sum --quiet -c - <<'SUMS'
3990d036f47aebf5391faa9812a79b5ca5a536f70c7f93c8b4c9f528ff3fada8  assistant.apk
15ce45c1636adc0d69777b6eaf7499c42d876cc20ae7d689790e86d81407ef68  graphics.apk
b25761b54b25bb0915982da81c8c9d002bd55a7f2bb9e1cc72c0ee8cfc1d645c  entrypoint.sh
53a9217f182d5213d7a0e7162b5ea940cc36e17c4ccbe6aaa19a819eba37590c  fetch-firmware.py
a6c236c401a5a841d482b80350f2cd046978ea903cb0979aac2fb7174cf4373d  web-panel.py
246407a7c5c33a4369fd4e0d1eb41816fb69e5c90999ec780652182c18f08a63  guest-share.py
a1d7db000c59edfadff82e4732a2a3523281579b1b58ec359736a2ed058b8b36  ipa-preflight.py
012dd72786502a88b44c66a9c6e4ad3b4fdc26ec045193f565aac60295a3ca95  h11.deb
406fa84febe56fef24d05722c965f39ebccca47bb9df7c55206e67f59b474a3f  wsproto.deb
c4caf6b250983045a4860e47d695c3aa0a246f0fac46344925393db7cbb88950  SileoBootstrap.java
0bd5eb71d8cb836b06cd175526388ec4bf7861f2f44c04e4863f6641645d9f8e  RealPath.java
SUMS
cp entrypoint.sh fetch-firmware.py web-panel.py guest-share.py ipa-preflight.py "$out/opt/idroid/docker/"
chmod 755 "$out/opt/idroid/docker/entrypoint.sh" "$guest/idroid-dns"
# Match the workflow's pure-Python viewer dependencies, not distro replacements.
dpkg-deb -x h11.deb viewer-libs
dpkg-deb -x wsproto.deb viewer-libs
cp -a viewer-libs/usr/lib/python3/dist-packages "$out/opt/idroid/viewer-libs"
cp -a viewer-libs/usr/share/doc/. "$out/usr/share/doc/"
unzip -q graphics.apk 'assets/gpu/reims-graphics.bundle/*'
cp -a assets/gpu/reims-graphics.bundle "$guest/"
find "$guest/reims-graphics.bundle" -name reims-graphics -type f -exec chmod 755 {} +
unzip -q assistant.apk 'assets/share/Payload/Install.app/*' assets/daemons/idroid-installd assets/daemons/idroid-pkgclient
cp -a assets/share/Payload/Install.app "$guest/"
cp assets/daemons/idroid-installd assets/daemons/idroid-pkgclient "$packages/usr/libexec/"
chmod 755 "$packages/usr/libexec/"* "$guest/Install.app/Install" \
  "$guest/Install.app/PlugIns/Share.appex/Share" "$guest/Install.app/PlugIns/Folder.appex/Folder"
# fwprep verifies Procursus and Sileo before unpacking either input.
fwprep sileo tar "$work/downloads" > jb.tar
javac -d "$work/classes" RealPath.java SileoBootstrap.java "$repo/scripts/StageSileo.java"
java -cp "$work/classes" dev.idroid.panel.StageSileo "$work/jb.tar" "$packages"

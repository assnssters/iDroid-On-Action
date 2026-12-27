#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Only run on a fresh runner when Sileo is selected. The Linux image includes
# fwprep but not the Xcode-built guest helpers. Extract just those from the APK.
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
stage="$RUNNER_TEMP/sileo"
mkdir -p "$stage/root/usr/libexec" "$stage/downloads"
cd "$stage"
src=https://raw.githubusercontent.com/tiann/iDroid/df9f5722b460d08635acc0d4458911d15738fd2f/app/src/dev/idroid/panel
curl -fsSL --retry 3 --parallel --fail-early \
  -o entrypoint.sh https://raw.githubusercontent.com/assnssters/iDroid/921bb16937a3f769f784fa3f731cc57bce65e129/docker/entrypoint.sh \
  -o idroid.apk https://github.com/tiann/iDroid/releases/download/v0.12.0/iDroid-v0.12.0.apk \
  -o SileoBootstrap.java "$src/SileoBootstrap.java" -o RealPath.java "$src/RealPath.java" \
  -o downloads/bootstrap-iphoneos-arm64.tar.zst https://apt.procurs.us/bootstraps/1900/bootstrap-iphoneos-arm64.tar.zst \
  -o downloads/org.coolstar.sileo_2.5.1_iphoneos-arm64.deb https://github.com/Sileo/Sileo/releases/download/2.5.1/org.coolstar.sileo_2.5.1_iphoneos-arm64.deb
sha256sum --quiet -c - <<'SUMS'
4137c98a0e9038441c6c6078ce7294595c078212f9db82527def33231da00238  entrypoint.sh
3990d036f47aebf5391faa9812a79b5ca5a536f70c7f93c8b4c9f528ff3fada8  idroid.apk
c4caf6b250983045a4860e47d695c3aa0a246f0fac46344925393db7cbb88950  SileoBootstrap.java
0bd5eb71d8cb836b06cd175526388ec4bf7861f2f44c04e4863f6641645d9f8e  RealPath.java
SUMS
chmod 755 entrypoint.sh
for helper in idroid-installd idroid-pkgclient; do
  unzip -p idroid.apk "assets/daemons/$helper" > "root/usr/libexec/$helper"
  chmod 755 "root/usr/libexec/$helper"
done
# This command checks the size and SHA-256 of both Procursus and Sileo before
# writing anything. No firmware or guest boot is involved in this step.
docker run --rm --platform linux/arm64 --network none --entrypoint fwprep \
  -v "$stage/downloads:/downloads:ro" "$IMAGE" sileo tar /downloads > jb.tar
javac -d . RealPath.java SileoBootstrap.java "$scripts/StageSileo.java"
java -cp . dev.idroid.panel.StageSileo jb.tar "$stage/root"
echo 'Sileo 2.5.1 and Procursus are ready for the guest.'

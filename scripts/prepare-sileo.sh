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
bash "$scripts/download.sh" \
  SileoBootstrap.java "$src/SileoBootstrap.java" RealPath.java "$src/RealPath.java" \
  downloads/bootstrap-iphoneos-arm64.tar.zst https://apt.procurs.us/bootstraps/1900/bootstrap-iphoneos-arm64.tar.zst \
  downloads/org.coolstar.sileo_2.5.1_iphoneos-arm64.deb https://github.com/Sileo/Sileo/releases/download/2.5.1/org.coolstar.sileo_2.5.1_iphoneos-arm64.deb
sha256sum --quiet -c - <<'SUMS'
c4caf6b250983045a4860e47d695c3aa0a246f0fac46344925393db7cbb88950  SileoBootstrap.java
0bd5eb71d8cb836b06cd175526388ec4bf7861f2f44c04e4863f6641645d9f8e  RealPath.java
SUMS
cp "$RUNNER_TEMP/ios/idroid-installd" root/usr/libexec/
unzip -p "$RUNNER_TEMP/ios/idroid.apk" assets/daemons/idroid-pkgclient > root/usr/libexec/idroid-pkgclient
chmod 755 root/usr/libexec/idroid-pkgclient
# This command checks the size and SHA-256 of both Procursus and Sileo before
# writing anything. No firmware or guest boot is involved in this step.
docker run --rm --platform linux/arm64 --network none --entrypoint fwprep \
  -v "$stage/downloads:/downloads:ro" "$IMAGE" sileo tar /downloads > jb.tar
javac -d . RealPath.java SileoBootstrap.java "$scripts/StageSileo.java"
java -cp . dev.idroid.panel.StageSileo jb.tar "$stage/root"
echo 'Sileo 2.5.1 and Procursus are ready for the guest.'

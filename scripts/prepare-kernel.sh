#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Match the pinned iOS image with query-only LaunchServices compatibility.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
case "${SILEO:-false}" in
  false) binary=ikernel-standard ;;
  true) binary=ikernel-sileo ;;
  *) echo 'Invalid SILEO value.' >&2; exit 1 ;;
esac
echo '542fc546ea19ed27bb7fd08908e1b88453e084ede06f72c3957ea4a9b4404ad2  vendor/idroid-share-kernels.tar.gz' | sha256sum --quiet -c -
mkdir -p "$RUNNER_TEMP/ios"
tar -xOzf vendor/idroid-share-kernels.tar.gz "$binary" > "$RUNNER_TEMP/ios/ikernel"
chmod 755 "$RUNNER_TEMP/ios/ikernel"

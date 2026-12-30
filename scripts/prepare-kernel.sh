#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Both iOS modes use the v0.14.1 kernel with Share lookup compatibility.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
case "${SILEO:-false}" in
  false|true) ;;
  *) echo 'Invalid SILEO value.' >&2; exit 1 ;;
esac
echo 'c4e7d50d94954ee28e2990b5c32447c26853afc146bcb1ec17d80f4fcf400e35  vendor/idroid-share-kernels.tar.gz' | sha256sum --quiet -c -
mkdir -p "$RUNNER_TEMP/ios"
tar -xOzf vendor/idroid-share-kernels.tar.gz ikernel > "$RUNNER_TEMP/ios/ikernel"
chmod 755 "$RUNNER_TEMP/ios/ikernel"

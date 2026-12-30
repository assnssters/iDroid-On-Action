#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The iOS assistant and the Metal driver are prepared concurrently in Actions.
# Publish one verified release APK so both consumers see the same bytes.
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
cd "$RUNNER_TEMP"
exec 9>idroid.apk.lock
flock 9
version=v0.14.1
digest=9ba070c3219b84fbe05c4b816082b4c075cf97fd69239fcdcf19f40a0f522732
if [[ -f idroid.apk ]] && echo "$digest  idroid.apk" | sha256sum --quiet -c -; then exit 0; fi
bash "$scripts/download.sh" idroid.apk.part "https://github.com/tiann/iDroid/releases/download/$version/iDroid-$version.apk"
echo "$digest  idroid.apk.part" | sha256sum --quiet -c -
mv idroid.apk.part idroid.apk

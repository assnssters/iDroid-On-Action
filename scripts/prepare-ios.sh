#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The current release supplies Install.app. Only the standalone installer and
# Sileo client still come from v0.12.0, before the unified Irisin daemon.
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
bash "$scripts/prepare-kernel.sh"
bash "$scripts/prepare-apk.sh"
cd "$RUNNER_TEMP/ios"
src="https://raw.githubusercontent.com/assnssters/iDroid/$IDROID_REF"
bash "$scripts/download.sh" \
  helpers.apk https://github.com/tiann/iDroid/releases/download/v0.12.0/iDroid-v0.12.0.apk \
  guest-share.py "$src/docker/guest-share.py" ipa-preflight.py "$src/scripts/ipa-preflight.py"
sha256sum --quiet -c - <<'SUMS'
3990d036f47aebf5391faa9812a79b5ca5a536f70c7f93c8b4c9f528ff3fada8  helpers.apk
246407a7c5c33a4369fd4e0d1eb41816fb69e5c90999ec780652182c18f08a63  guest-share.py
a1d7db000c59edfadff82e4732a2a3523281579b1b58ec359736a2ed058b8b36  ipa-preflight.py
SUMS
unzip -q "$RUNNER_TEMP/idroid.apk" 'assets/share/Payload/Install.app/*'
mv assets/share/Payload/Install.app .
unzip -p helpers.apk assets/daemons/idroid-installd > idroid-installd
chmod 755 idroid-installd Install.app/Install Install.app/PlugIns/{Share.appex/Share,Folder.appex/Folder}
if [[ "$SILEO" == true ]]; then
  bash "$scripts/prepare-sileo.sh" "$@"
fi

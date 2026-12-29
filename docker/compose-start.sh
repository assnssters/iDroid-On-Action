#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
if [[ $(uname -m) != aarch64 ]]; then
  echo '[idroid] This image needs a native ARM64 Linux Docker host.' >&2
  exit 1
fi
echo '[idroid] vGPU disabled; starting iOS on CPU with Sileo and tweak loading.'
# One guest boot. No graphics service; tini forwards shutdown to the guest.
exec /opt/idroid/docker/entrypoint.sh "$@"

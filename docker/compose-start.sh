#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
if [[ $(uname -m) != aarch64 ]]; then
  echo '[idroid] This image needs a native ARM64 Linux Docker host.' >&2
  exit 1
fi
# Use the original Actions image. The workflow bind-mounts these exact verified
# files; Compose copies them from its read-only preparation volume before boot.
prepared=/opt/idroid-prepared
install -m 755 "$prepared/usr/local/bin/ikernel" /usr/local/bin/ikernel
cp -a "$prepared/opt/idroid/." /opt/idroid/
cp -a "$prepared/usr/share/doc/." /usr/share/doc/
echo '[idroid] Actions Sileo runtime; vGPU disabled; starting the CPU guest once.'
# Same entrypoint and tini process model as Actions. No extra guest or network check.
exec /opt/idroid/docker/entrypoint.sh "$@"

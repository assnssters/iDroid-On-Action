#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Download (output, URL) pairs concurrently. Give each file its own retry timer:
# curl --parallel can stall when the only transfer left is waiting to retry.
set -euo pipefail
(( $# > 0 && $# % 2 == 0 )) || exit 2
pids=()
while (( $# )); do
  curl -fsSL --retry 6 --retry-max-time 90 --connect-timeout 15 --max-time 120 \
    -w '%{onerror}Failed to download %{filename_effective} (HTTP %{response_code})\n' \
    -o "$1" "$2" &
  pids+=("$!")
  shift 2
done
result=0
for pid in "${pids[@]}"; do
  wait "$pid" || result=1
done
exit "$result"

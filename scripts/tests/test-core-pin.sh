#!/usr/bin/env bash
# Exercise the same check used by the build, on a disposable local clone.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git clone -q --no-hardlinks "$root/verification/sim_build/serv" "$tmp/serv"
"$root/scripts/fetch-core-dep.sh" serv "$tmp/serv"
echo '// changed' >> "$tmp/serv/rtl/serv_top.v"
if "$root/scripts/fetch-core-dep.sh" serv "$tmp/serv" >"$tmp/log" 2>&1; then
    echo "modified SERV passed the pin check" >&2
    exit 1
fi
grep -F 'rtl/serv_top.v: FAILED' "$tmp/log"

#!/usr/bin/env bash
# Exercise the same check used by the build, on a disposable local clone.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
for source in rtl/serv_top.v servile/servile_rf_mem_if.v; do
    checkout="$tmp/${source##*/}"
    git clone -q --no-hardlinks "$root/verification/sim_build/serv" "$checkout"
    "$root/scripts/fetch-core-dep.sh" serv "$checkout"
    echo '// changed' >> "$checkout/$source"
    if "$root/scripts/fetch-core-dep.sh" serv "$checkout" >"$tmp/log" 2>&1; then
        echo "modified $source passed the pin check" >&2
        exit 1
    fi
    grep -F "$source: FAILED" "$tmp/log"
done

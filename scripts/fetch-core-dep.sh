#!/usr/bin/env bash
# Fetch into an ignored build directory once. Verify existing checkouts in
# place so a local change fails visibly and is never overwritten by a retry.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
case "${1:-}" in
    serv) repo=olofk/serv; pin=f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8 ;;
    arch) repo=riscv/riscv-arch-test; pin=9bceaf5c02fa1131625bc6228b834e9e884c5801 ;;
    *) echo "usage: $0 {serv|arch} [checkout]" >&2; exit 2 ;;
esac
dest=${2:-"$root/verification/sim_build/$1"}
if [[ ! -e "$dest" ]]; then
    mkdir -p "$(dirname "$dest")"
    tmp=$(mktemp -d "${dest}.XXXXXX")
    trap 'rm -rf -- "$tmp"' EXIT
    git init -q "$tmp"
    if [[ $1 == arch ]]; then
        git -C "$tmp" sparse-checkout set riscv-test-suite/env riscv-test-suite/rv32i_m/{I,Zifencei}
    fi
    git -C "$tmp" fetch -q --depth=1 "https://github.com/$repo" "$pin"
    git -C "$tmp" checkout -q --detach "$pin"
    # Another build can have installed the same pin during the fetch.
    mv -T "$tmp" "$dest" || test -d "$dest/.git"
fi
cd "$dest"
if [[ ! -d .git || $(git rev-parse HEAD) != "$pin" ]]; then
    echo "$dest: expected $repo at $pin" >&2
    exit 1
fi
if [[ $1 == serv ]]; then
    sha256sum --check --quiet "$root/rtl/serv.sha256"
fi
changes=$(git status --porcelain --untracked-files=all)
if [[ -n "$changes" ]]; then
    printf '%s is dirty:\n%s\n' "$dest" "$changes" >&2
    exit 1
fi
printf '%s verified at %s\n' "$repo" "$pin"

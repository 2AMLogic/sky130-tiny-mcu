#!/usr/bin/env bash
# Rebuild the 112-byte firmware images from the .S sources.
#   build.sh           rewrite *.hex
#   build.sh --check   fail if a committed *.hex differs from its source
# Images are padded with 0xA5 so that every byte, 111 included, is defined.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
prefix=riscv64-unknown-elf-
status=0
for name in gpio uart guard; do
    ${prefix}as -march=rv32i -mabi=ilp32 -o "$tmp/$name.o" "$here/$name.S"
    ${prefix}ld -m elf32lriscv --no-relax -T "$here/../../../spec/examples/uart-timer.ld" \
        -o "$tmp/$name.elf" "$tmp/$name.o"
    ${prefix}objcopy -O binary --gap-fill=0xa5 --pad-to=0x70 "$tmp/$name.elf" "$tmp/$name.bin"
    [[ $(wc -c < "$tmp/$name.bin") -eq 112 ]] || { echo "$name: image is not 112 bytes" >&2; exit 1; }
    od -An -v -tx1 -w1 "$tmp/$name.bin" | tr -d ' ' > "$tmp/$name.hex"
    if [[ ${1:-} == --check ]]; then
        cmp "$tmp/$name.hex" "$here/$name.hex" || { echo "$name.hex is stale" >&2; status=1; }
    else
        cp "$tmp/$name.hex" "$here/$name.hex"
    fi
done
exit $status

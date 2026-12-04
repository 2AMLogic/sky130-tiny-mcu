#!/usr/bin/env bash
# Compare the replay outputs in the current directory with an archived record.
set -euo pipefail

rec="$(realpath "$1")"
cmp isa.tsv "$rec/isa.tsv"
cmp divergences.tsv "$rec/divergences.tsv"
cmp signatures.tsv.gz "$rec/signatures.tsv.gz"
echo "REPRODUCED: isa.tsv, divergences.tsv, signatures.tsv.gz match $rec"

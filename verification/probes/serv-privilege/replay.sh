#!/usr/bin/env bash
# Cold-start replay for the standalone SERV privilege-harness investigation (#59).
# Run from an empty scratch directory holding a copy of this directory's files:
#
#   cp /path/to/sky130-tiny-mcu/verification/probes/serv-privilege/* .
#   bash replay.sh [/path/to/sky130-tiny-mcu/verification/records/serv-privilege/<record>]
set -euo pipefail

export TMPDIR="$PWD/tmp"
mkdir -p "$TMPDIR"

serv_sha="f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8"
arch_sha="9bceaf5c02fa1131625bc6228b834e9e884c5801"
sail_tar_sha256="ae5f008434b28660ce28dc4ec44b3711d597004e72dcdd6c0bff2ff15739d703"

for name in serv arch; do
  case "$name" in
    serv) repo="olofk/serv"; rev="$serv_sha" ;;
    arch) repo="riscv/riscv-arch-test"; rev="$arch_sha" ;;
  esac
  if [[ ! -d "$name/.git" ]]; then
    git init -q "$name"
    git -C "$name" fetch -q --depth 1 "https://github.com/$repo" "$rev"
    test "$(git -C "$name" rev-parse FETCH_HEAD)" = "$rev"
    paths=()
    if [[ "$name" == "arch" ]]; then
      paths=(riscv-test-suite/env riscv-test-suite/rv32i_m/{I,Zifencei,privilege})
    fi
    git -C "$name" archive "$rev" "${paths[@]}" | tar -x -C "$name"
  fi
done

printf '%s  %s\n' "$sail_tar_sha256" "serv/verif/bin/sail-riscv.tar.gz" | sha256sum -c -
tar -xzf serv/verif/bin/sail-riscv.tar.gz sail-riscv/riscv_sim_RV32

# Connect an 8-bit private RF and enforce 2 MiB testbench memory bounds on the
# standalone Servant simulation wrapper (with_c=0, with_mdu=0).
# shellcheck disable=SC2016
sed -e 's/rf_width = width \* 2/rf_width = 8/' \
    -e '/\.width    (width),/a\       .rf_width (rf_width),' \
    -e '/^   servant_mux servant_mux/i\   always @(posedge wb_clk) if (!wb_rst && wb_mem_stb && wb_mem_adr >= memsize) $fatal(1, "Out-of-bounds test memory access");' \
    serv/servant/servant.v > servant_isa.v

for csr in 0 1; do
  verilator -Wno-fatal --cc --exe --build -j "${JOBS:-2}" --trace \
    --top-module servant_sim --Mdir "v-isa-$csr" \
    -Iserv/rtl -Iserv/servant -Iserv/servile \
    -Gwith_csr="$csr" -Gmemsize=2097152 \
    serv/bench/servant_sim.v servant_isa.v "$PWD/serv/bench/servant_tb.cpp" \
    > "build-$csr.log" 2>&1
done

# Diagnostic header copy: identical to pinned arch/riscv-test-suite/env except
# omitting the single `csrw CSR_MIP, x1` line in RVTEST_INIT_GPRS for both DUT
# and SAIL. Diagnostic only -- does not qualify compliance.
rm -rf diag-env
mkdir -p diag-env
cp arch/riscv-test-suite/env/*.h diag-env/
sed -i '/csrw  CSR_MIP, *x1/d' diag-env/arch_test.h

python3 -I run_privilege_probe.py
python3 -I export_privilege_probe.py

if [[ -n "${1:-}" ]]; then
  rec="$(realpath "$1")"
  cmp isa.tsv "$rec/isa.tsv"
  cmp divergences.tsv "$rec/divergences.tsv"
  cmp <(zcat signatures.tsv.gz) <(zcat "$rec/signatures.tsv.gz")
  echo "REPRODUCED: isa.tsv, divergences.tsv, signatures.tsv.gz match $rec"
fi

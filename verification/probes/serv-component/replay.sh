#!/usr/bin/env bash
# Run from an empty scratch directory holding a copy of this directory's files.
# Pass the path to the project checkout that contains spec/examples/uart-train.S.
# Optional 2nd argument: archived record directory to compare against.
set -eu -o pipefail
project=$(realpath "${1:?project checkout}")
export TMPDIR="$PWD/tmp"
mkdir -p "$TMPDIR"
serv_sha=f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8
arch_sha=9bceaf5c02fa1131625bc6228b834e9e884c5801
for name in serv arch; do
  case "$name" in
    serv) repo=olofk/serv; rev=$serv_sha ;;
    arch) repo=riscv/riscv-arch-test; rev=$arch_sha ;;
  esac
  git init -q "$name"
  git -C "$name" fetch -q --depth 1 "https://github.com/$repo" "$rev"
  test "$(git -C "$name" rev-parse FETCH_HEAD)" = "$rev"
  paths=()
  if [[ "$name" = arch ]]; then
    paths=(riscv-test-suite/env riscv-test-suite/rv32i_m/{I,Zifencei,privilege})
  fi
  git -C "$name" archive "$rev" "${paths[@]}" | tar -x -C "$name"
done
echo 'ae5f008434b28660ce28dc4ec44b3711d597004e72dcdd6c0bff2ff15739d703  serv/verif/bin/sail-riscv.tar.gz' | sha256sum -c -
tar -xzf serv/verif/bin/sail-riscv.tar.gz sail-riscv/riscv_sim_RV32

# Only the Servant simulation platform needs adapting to connect the eight-bit RF.
sed -e 's/rf_width = width \* 2/rf_width = 8/' \
    -e '/\.width    (width),/a\       .rf_width (rf_width),' \
    -e '/^   servant_mux servant_mux/i\   always @(posedge wb_clk) if (!wb_rst && wb_mem_stb && wb_mem_adr >= memsize) $fatal(1, "Out-of-bounds test memory access");' \
    serv/servant/servant.v > servant_isa.v
for csr in 0 1; do
  # Keep ABC temporary paths short even when the checkout path is long.
  TMPDIR=tmp timeout 60 yosys -Q -l "core-$csr.log" -q -p "
    read_verilog -defer serv/rtl/*.v serv/servile/*.v;
    hierarchy -check -top servile -chparam width 1 -chparam rf_width 8 -chparam with_csr $csr -chparam with_c 0 -chparam with_mdu 0;
    synth -flatten -top servile; check -assert;
    tee -o core-$csr.json stat -json; write_verilog -noattr netlist-$csr.v"
  verilator -Wno-fatal --cc --exe --build -j "${JOBS:-2}" --trace --top-module servant_sim --Mdir "v-isa-$csr" \
    -Iserv/rtl -Iserv/servant -Iserv/servile -Gwith_csr="$csr" -Gmemsize=2097152 \
    serv/bench/servant_sim.v servant_isa.v "$PWD/serv/bench/servant_tb.cpp" > "build-$csr.log" 2>&1
  iverilog -g2012 -s adapter_check -Padapter_check.CSR="$csr" -o "adapter-$csr" adapter_check.sv serv/servile/servile_rf_mem_if.v
  vvp "adapter-$csr"
  verilator --binary --timing -Wno-fatal --top-module training_probe -Iserv/rtl -Iserv/servile \
    -GCSR="$csr" --Mdir "train-$csr" -j "${JOBS:-2}" training_probe.sv > "train-build-$csr.log" 2>&1
done
python3 run-isa.py > all.tsv
# Isolate the mip alias as a diagnostic on copies of both models' test environment.
mkdir diag-env
cp arch/riscv-test-suite/env/*.h diag-env/
sed -i '/csrw  CSR_MIP, *x1/d' diag-env/arch_test.h
sed -e "s@tests/'env'@root/'diag-env'@" -e "s@root/'cases'@root/'diag-cases'@" \
    -e "s@list(pool.map(evaluate,paths))@list(pool.map(evaluate,[p for p in paths if p.parent.parent.name=='privilege']))@" run-isa.py > diag.py
python3 diag.py > diag.tsv

for program in train fixed poll; do
  as_flags=()
  case "$program" in
    train) src="$project/spec/examples/uart-train.S"; isa=rv32i_zicsr ;;
    fixed) src="$project/spec/examples/uart-train.S"; isa=rv32i_zicsr; as_flags=(--defsym FIXED_DIVISOR=1600) ;;
    poll) src=poll.S; isa=rv32i ;;
  esac
  riscv64-unknown-elf-as -march="$isa" -mabi=ilp32 "${as_flags[@]}" -o "$program.o" "$src"
  riscv64-unknown-elf-ld -m elf32lriscv --no-relax -T "$project/spec/examples/uart-timer.ld" \
    -Map="$program.map" -o "$program.elf" "$program.o"
  riscv64-unknown-elf-objcopy -O binary --gap-fill=0 --pad-to=0x70 "$program.elf" "$program.bin"
  od -An -v -tx1 "$program.bin" > "$program.hex"
done
train-0/Vtraining_probe +hex=poll.hex +ticks=1600 +edge=1000 +phase=0 +drift=0
python3 sweep.py > service.tsv
python3 sweep.py --paired > paired-service.tsv
python3 -I export.py
# Optional second argument: a record directory whose archived outputs this run must reproduce.
if [[ -n "${2:-}" ]]; then
  rec=$(realpath "$2")
  cmp isa.tsv "$rec/isa.tsv"
  cmp <(zcat signatures.tsv.gz) <(zcat "$rec/signatures.tsv.gz")
  cmp service.tsv "$rec/uart-service.tsv"
  echo "REPRODUCED: isa.tsv, signatures.tsv.gz, uart-service.tsv match $rec"
fi

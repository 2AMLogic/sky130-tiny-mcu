#!/usr/bin/env bash
# Run trap-probe.S on the CSR-off Servant model (v-isa-0) built by replay.sh.
# Run from the replay scratch directory with trap-probe.S copied in.
# Prints: case, program-counter evidence, signature bytes (hex), outcome.
set -eu -o pipefail
mkdir -p tp
printf 'case\tsignature_hex\ttest_complete\n'
for c in ecall ebreak lw_off1 lw_off2 lh_off1 lh_off3 sw_off1 sh_off1 sh_off3 jal_off2 jalr_off2 beq_off2; do
  riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -mno-relax -static -nostdlib -nostartfiles \
    -Wl,--no-warn-rwx-segments -Wl,-e,_start -T serv/verif/plugin-serv/env/link.ld -DCASE_$c=1 trap-probe.S -o tp/$c.elf
  riscv64-unknown-elf-objcopy -O binary tp/$c.elf tp/$c.bin
  python3 -I -c "
import struct;b=open('tp/$c.bin','rb').read();b+=b'\0'*(-len(b)%4)
open('tp/$c.hex','w').write(''.join('%08x\n'%w for w,in struct.iter_unpack('<I',b)))"
  rm -f trace.bin tp/$c.sig
  # Timeout is in simulator time units; the halting cases finish far sooner.
  timeout 60 v-isa-0/Vservant_sim +timeout=400000 +firmware=tp/$c.hex +signature=tp/$c.sig +trace_pc=1 > tp/$c.log 2>&1 || true
  mv trace.bin tp/$c.trace
  printf '%s\t%s\t%s\n' "$c" "$(xxd -p tp/$c.sig | tr -d '\n')" "$(grep -c 'Test complete' tp/$c.log || true)"
done

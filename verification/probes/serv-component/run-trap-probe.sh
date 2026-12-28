#!/usr/bin/env bash
# Run trap-probe.S on the CSR-off Servant model (v-isa-0) built by replay.sh.
# Run from the replay scratch directory with trap-probe.S copied in.
# Prints: case, signature bytes (hex), test_complete count.
#
# Every step is checked. The simulator exits 0 both when the program halts
# and when it hits +timeout, so the outcome is read from its log: a halting
# case must log "Test complete" and no timeout; the three jump cases without
# the _ctl suffix are expected to reach the simulation timeout without "Test complete". Any other
# outcome, a failed build, a failed simulator run or a failed signature
# conversion stops the script with a non-zero status.
set -eu -o pipefail
mkdir -p tp
printf 'case\tsignature_hex\ttest_complete\n'
for c in ecall ebreak lw_off1 lw_off2 lh_off1 lh_off1_neg lh_off3 sw_off1 sh_off1 sh_off3 jal_off2 jalr_off2 beq_off2 jal_off2_ctl jalr_off2_ctl beq_off2_ctl; do
  case "$c" in
    jal_off2|jalr_off2|beq_off2) expect=timeout ;;
    *) expect=halt ;;
  esac
  riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -mno-relax -static -nostdlib -nostartfiles \
    -Wl,--no-warn-rwx-segments -Wl,-e,_start -T serv/verif/plugin-serv/env/link.ld -DCASE_$c=1 trap-probe.S -o tp/$c.elf
  riscv64-unknown-elf-objcopy -O binary tp/$c.elf tp/$c.bin
  python3 -I -c "
import struct;b=open('tp/$c.bin','rb').read();b+=b'\0'*(-len(b)%4)
open('tp/$c.hex','w').write(''.join('%08x\n'%w for w,in struct.iter_unpack('<I',b)))"
  rm -f trace.bin tp/$c.sig
  # Timeout is in simulator time units; the halting cases finish far sooner.
  # The outer 60 s limit (exit 124) is a failure, not the intended timeout.
  timeout 60 v-isa-0/Vservant_sim +timeout=400000 +firmware=tp/$c.hex +signature=tp/$c.sig +trace_pc=1 > tp/$c.log 2>&1 \
    || { echo "run-trap-probe: simulator failed for $c (see tp/$c.log)" >&2; exit 1; }
  done_n=$(grep -c 'Test complete' tp/$c.log || true)
  timed_out=$(grep -c '^Timeout: Exiting at time' tp/$c.log || true)
  if [ "$expect" = halt ] && { [ "$done_n" -ne 1 ] || [ "$timed_out" -ne 0 ]; }; then
    echo "run-trap-probe: $c should halt but did not (see tp/$c.log)" >&2; exit 1
  fi
  if [ "$expect" = timeout ] && { [ "$done_n" -ne 0 ] || [ "$timed_out" -ne 1 ]; }; then
    echo "run-trap-probe: $c should reach the simulation timeout but did not (see tp/$c.log)" >&2; exit 1
  fi
  mv trace.bin tp/$c.trace
  sig=$(python3 -I -c "import sys;print(open(sys.argv[1],'rb').read().hex())" tp/$c.sig)
  [ -n "$sig" ] || { echo "run-trap-probe: empty signature for $c" >&2; exit 1; }
  printf '%s\t%s\t%s\n' "$c" "$sig" "$done_n"
done

# SERV privilege-harness CSR alias and divergence record (issue #59)

Standalone investigation on the pinned SERV core (`olofk/serv` @
`f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8`, `width=1`, `rf_width=8`,
`with_c=0`, `with_mdu=0`, `with_csr` in `{0, 1}`), pinned `riscv-arch-test`
3.10.0 (`9bceaf5c02fa1131625bc6228b834e9e884c5801`, `old-framework-3.x`), and
pinned `sail-riscv/riscv_sim_RV32` (`verif/bin/sail-riscv.tar.gz`, SHA-256
`ae5f008434b28660ce28dc4ec44b3711d597004e72dcdd6c0bff2ff15739d703`, run with
`-C`).

Exact cold-start inputs live in
[`verification/probes/serv-privilege/`](../../../probes/serv-privilege/README.md).
Complete per-test bounds and outcomes are in [`isa.tsv`](isa.tsv), structured
mismatch diagnostics in [`divergences.tsv`](divergences.tsv), and complete
SAIL and SERV signature word sequences (including empty timeout outputs) in
[`signatures.tsv.gz`](signatures.tsv.gz).

No compliance target or suite exclusion is changed by this record; any
compliance-target proposal goes through Decision 0007.

## 1. Environment finding for SERV's implemented CSR subset

**Statement: No unmodified `riscv-arch-test` (`9bceaf5c…`) + unmodified SERV
(`f200eb2e…`) plugin/header configuration exists in which all 16 selected RV32
M-mode `privilege` programs produce non-empty SERV signatures.**

1. **SERV's implemented CSR subset and partial address decode.** With
   `WITH_CSR=1`, SERV implements seven M-mode CSRs (`mstatus` `0x300`, `mie`
   `0x304`, `mtvec` `0x305`, `mscratch` `0x340`, `mepc` `0x341`, `mcause`
   `0x342`, `mtval` `0x343`), decodes CSR addresses using only instruction bits
   `[26, 22:20]` (`serv_decode.v:168–202`), and raises no illegal-instruction
   exception on unimplemented CSR addresses (`serv_state.v:224`).
2. **Per-test `RVTEST_CASE` macro selection on unmodified headers
   (`stock-rvtest-case`, 1/16 match, 15/16 timeout).** Of the 16 selected
   `rv32i_m/privilege` programs, `misalign1-jalr-01.S:30` declares only
   `def TEST_CASE_1=True` (without `def rvtest_mtrap_routine=True`), because
   `jalr` clears target bit 0 in hardware and takes no trap. When compiled with
   each file's own `RVTEST_CASE` macros (`stock-rvtest-case`),
   `misalign1-jalr-01` completes on unmodified `arch_test.h`, unmodified
   `plugin-serv` / `plugin-sail_cSim` headers, and unmodified SERV `WITH_CSR=1`
   with a 4-word (`16 B`) signature matching SAIL (`6f5ca309 00000047 6f5ca309
   00000000`). In `stock`, passing `-Drvtest_mtrap_routine=True` to all 16
   files forces trap-prologue and `RVTEST_GOTO_MMODE` (`ecall`) code into
   `misalign1-jalr-01`, causing it to time out as well.
3. **Why the remaining 15 trap-taking programs cannot complete on unmodified
   `arch_test.h`.** The other 15 programs (`ebreak`, `ecall`, the six
   `misalign-b*` branch tests, `misalign-jal-01`, `misalign2-jalr-01`, and the
   five `misalign-{lh,lhu,lw,sh,sw}-01` load/store tests) intentionally raise
   synchronous M-mode traps and require `rvtest_mtrap_routine=True`. In
   `arch_test.h`:
   - `RVTEST_CODE_BEGIN` (`arch_test.h:1942–1945`) expands
     `RVTEST_TRAP_PROLOG M` — storing `&Mtramptbl_sv` into `mscratch` (`0x340`)
     — and immediately expands `RVTEST_INIT_GPRS`, with no `RVMODEL_*` hook
     between them (`// RVMODEL_BOOT` on line 1944 is commented out upstream)
     and `#include "encoding.h"` evaluated after `model_test.h`
     (`arch_test.h:101`, `encoding.h:3317`).
   - `RVTEST_INIT_GPRS` (`arch_test.h:519–526`) unconditionally executes
     `csrw CSR_MIP, x1` (`0x34409073`, `x1 = 0`) whenever
     `rvtest_mtrap_routine` is defined, with no `#ifdef` or YAML guard.
   - Both `mip` (`0x344`, `{op26, op22:20} = 4'b1_100`) and `mscratch`
     (`0x340`, `{op26, op22:20} = 4'b1_000`) have `op26=1, op21=0, op20=0`, so
     `serv_decode.v:190,202` sets `csr_valid = 1` and `co_csr_addr = 2'b00`
     (`mscratch`, RF slot 32). The `mip` write overwrites `mscratch` with `0`.
   - On the first trap, `trap_Mhandler` (`arch_test.h:1155–1157`) swaps `sp` with
     `mscratch` (`0`), loads `tentry_addr` relative to address `0` instead of
     `Mtramptbl_sv`, and loops until `+timeout=1000000000` without emitting any
     signature word (`0` words in `SERV-CSR1`).

## 2. Summary across all four recorded environments

| Environment | `arch_test.h` | Compiler / header macros (DUT & SAIL) | `I` + `Zifencei` (39) | `privilege` (`CSR=1`, 16) |
|---|---|---|---|---|
| `stock` | Unmodified (`9bceaf5c…`) | `-DXLEN=32 -DTEST_CASE_1=True`, plus `-Drvtest_mtrap_routine=True` on all 16 `privilege` files | 39/39 `match` (`CSR=0` & `CSR=1`) | 0 `match`, 16 `timeout` (0 SERV words) |
| `stock-rvtest-case` | Unmodified (`9bceaf5c…`) | `-DXLEN=32` + per-file `RVTEST_CASE` `def` clauses (`rvtest_mtrap_routine=True` on 15 trap-taking files; omitted on `misalign1-jalr-01`) | (covered by `stock`) | 1 `match` (`misalign1-jalr-01`), 15 `timeout` (0 SERV words) |
| `diag-no-mip` *(diagnostic only)* | Scratch copy omitting `csrw CSR_MIP, x1` (`arch_test.h:524`) | `-DXLEN=32 -DTEST_CASE_1=True -Drvtest_mtrap_routine=True` (`MTVEC_ALIGN=6` default) | (covered by `stock`) | 16/16 non-empty: 13 `match`, 3 `mismatch` |
| `diag-no-mip-mtvec-align8` *(diagnostic only)* | Scratch copy omitting `csrw CSR_MIP, x1` (`arch_test.h:524`) | `-DXLEN=32 -DTEST_CASE_1=True -Drvtest_mtrap_routine=True -DRVMODEL_MTVEC_ALIGN=8` | (covered by `stock`) | 16/16 non-empty: 15 `match`, 1 `mismatch` (`misalign-jal-01`) |

## 3. Architectural causes of the three `diag-no-mip` divergences

| Case (`diag-no-mip`) | First diff word (byte) | SERV word | SAIL word | SERV `Mtrampoline` (`mtvec[7]`) | SERV / SAIL traps | Architectural cause(s) |
|---|---:|---|---|---|---|---|
| `misalign-jal-01` | word `3` (byte `12`) | `000008db` | `000008d3` | `0x000005c0` (`1`) | `3` / `4` | **(1) `misa` -> `mtvec` read alias (`mtvec[7]=1`)** sets 24 B trap stride (`0x8db` vs `0x8d3`) and 2-word `deadbeef` gaps; **(2) no illegal-instruction trap in SERV** on `TEST_JAL_OP`'s `0x0000` padding word `0x45130000` at `3:` (SERV `0x4d4`, SAIL `0x800004d4` with `mcause=2`) |
| `misalign2-jalr-01` | word `3` (byte `12`) | `000008db` | `000008d3` | `0x00000380` (`1`) | `1` / `1` | **`misa` -> `mtvec` read alias (`mtvec[7]=1`)** sets 24 B trap stride (`0x8db` vs `0x8d3`); `mcause=0`, `rel_mepc=0x60`, `rel_mtval=0x76` match; **matches SAIL (`72/72` words) under `RVMODEL_MTVEC_ALIGN=8`** |
| `misalign-lw-01` | word `5` (byte `20`) | `000008db` | `000008d3` | `0x00000380` (`1`) | `3` / `3` | **`misa` -> `mtvec` read alias (`mtvec[7]=1`)** sets 24 B trap stride (`0x8db` vs `0x8d3`) and leaves two `deadbeef` canary words after traps #1 and #2; all three `(mcause=4, rel_mepc, rel_mtval)` tuples match; **matches SAIL (`72/72` words) under `RVMODEL_MTVEC_ALIGN=8`** |

### Mechanism A — `csrr T1, CSR_MISA` (`0x301`) aliases to `mtvec` (`0x305`) (all three cases at first differing word)

- In `Mxcpt_sig_sv` (`arch_test.h:1228–1233`), the M-mode exception handler
  executes `csrr T1, CSR_MISA; slli T1, T1, 24; bgez T1, Mtrap_sig_sv; li T2,
  6*REGWIDTH` to check `misa.H` (bit 7) and select a 6-word (`24 B = 0x18`)
  hypervisor trap-signature stride instead of the standard 4-word (`16 B =
  0x10`) stride. `sv_Mvect` (`arch_test.h:1277–1281`) packs `T2` into bits
  `[5:2]` of word 0 of each trap record: `(vec_off << 4) | T2 | 3`, producing
  `0x000008db` when `T2 = 0x18` versus `0x000008d3` when `T2 = 0x10`. Because
  `__H_EXT__` is not defined (`arch_test.h:1527–1532`), only 4 words are stored per
  trap even when `trapsig_ptr` advances by 6 words, leaving two `deadbeef`
  canary words between consecutive trap entries.
- On SERV (`serv_decode.v:190,202`), `CSR_MISA` (`0x301`,
  `{op26, op22:20} = 4'b0_001`) decodes to `csr_valid = 1` and
  `co_csr_addr = 2'b01`, reading **`mtvec` (`0x305`, `Mtrampoline`)**.
- With default `MTVEC_ALIGN = 6` (`64 B` alignment, `arch_test.h:146`), the 12
  matching trap-taking cases place `Mtrampoline` at `0x300`, `0x340`, or
  `0xb00` (`mtvec[7] = 0`), whereas `misalign-jal-01` (`0x5c0`),
  `misalign2-jalr-01` (`0x380`), and `misalign-lw-01` (`0x380`) place
  `Mtrampoline` at an address with **`mtvec[7] = 1`**.
- Passing the documented model alignment macro `-DRVMODEL_MTVEC_ALIGN=8`
  (`256 B` alignment, `arch_test.h:145–149`) to both DUT and SAIL
  (`diag-no-mip-mtvec-align8`) moves the SERV `Mtrampoline` to `0x400` in
  `misalign2-jalr-01` and `misalign-lw-01` (`mtvec[7] = 0`), resolving both to
  exact 72-word matches with SAIL (15/16 match).

### Mechanism B — Unimplemented illegal-instruction exception in `misalign-jal-01`

- Under `diag-no-mip-mtvec-align8` (SERV `Mtrampoline = 0x600`, `mtvec[7] = 0`),
  `misalign-jal-01` matches SAIL through word `11` (both emit `000008d3` trap
  headers for traps #1 and #2) and first differs at **word `12` (byte offset
  `48`)**: `SERV = 00000000` vs `SAIL = 00000002`.
- In `TEST_JAL_OP(x2, x10, 0x100, 3f, x1, 0, 2)` (`test_macros.h:842–875`),
  steps 1–4 use SERV addresses. The corresponding SAIL PCs are higher by
  `0x80000000`. Both models record exception PCs relative to their own
  `rvtest_code_begin` (SERV `0x240`, SAIL `0x80000240`).

  1. Label `3:` (`0x4d4`) emits `.fill 2, 1, 0x00` (`0x4d4..0x4d5`) so the
     target `3f + 2` (`0x4d6`, `xori a0, a0, 3`) is 2-byte aligned; `LA(x2, 4f)`
     inside the block then realigns PC to a 32-byte boundary (`0x4e0`) via
     `.option rvc; .align 5`, so the macro's closing `.fill 2, 1, 0x00`
     (`0x504..0x505`) misaligns label `4:` (`0x506`).
  2. Trap #1 fires as intended on `jal a0, 0x4d6` (`0x2cc`, `rel_mepc = 0x8c`,
     `rel_mtval = 0x296`, `mcause = 0`) and returns to `0x2d4`.
  3. Trap #2 fires on `j 4f` (`0x2dc` -> `0x506`, `rel_mepc = 0x9c`,
     `rel_mtval = 0x2c6`, `mcause = 0`) and returns to `0x2e4`, falling through
     the `nop` sled into `0x4d4` (`rel_mepc = 0x294`).
  4. At `0x4d4`, `.short 0x0000` (`0x4d4..0x4d5`) and the low halfword `0x4513`
     of `xori a0, a0, 3` (`0x4d6..0x4d7`) form the 32-bit word `0x45130000`,
     whose low bits `[1:0] == 2'b00` encode an architecturally illegal
     instruction.
  5. **SAIL** traps at `0x800004d4` with **`mcause = 2` (illegal instruction)**,
     recording trap #3 `[000008d3, 00000002, 00000294, 00000000]` and advancing
     `mepc` to `0x800004dc`, then records trap #4 on `jr sp`
     (`0x80000500` -> `0x80000506`,
     `[000008d3, 00000000, 000002c0, 000002c6]`).
  6. **SERV** drops `instr[1:0]` at `serv_decode.v:14` (`input wire [31:2]
     i_wb_rdt`) and has no illegal-instruction term in `serv_state.v:224`
     (`o_ctrl_trap = WITH_CSR & (i_e_op | i_new_irq | misalign_trap_sync)`). It
     executes `0x45130000` (`opcode[6:2] = 5'b00000`, `rd = x0`) and
     `0x00010035` at `0x4d8` (`opcode[6:2] = 5'b01101`, `rd = x0`) without
     trapping, then records trap #3 on `jr sp` (`0x500` -> `0x506`,
     `[000008d3, 00000000, 000002c0, 000002c6]`).

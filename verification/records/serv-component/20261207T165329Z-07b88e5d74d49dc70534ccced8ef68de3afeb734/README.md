# SERV trap behavior on the CSR-off build, measured two ways

This record **supersedes the stock-program part** of record
`20261207T160051Z-bb9b5f6b31a57f1f770cbc4657b3db74f26b5812`, which stays in
the archive unedited. It corrects two defects the review found in that
record's method, and adds the direct measurement the first record lacked.
Build under test: pinned Servile RTL, `WITH_CSR=0`, width 1, 8-bit RF port,
C and MDU off (`v-isa-0` from `replay.sh`).

## Why the earlier 0/16 does not show what it was cited for

1. **The stock programs, with the forced flag, leave before the instruction
   under test.** Replaying the 16 programs with the forced flag and a
   program-counter trace showed all 16 enter `abortMtest` during trap setup,
   never reach `rvtest_code_begin..end`, and still log `Test complete`. With
   each program's own declared flags (Result 1) 15 of 16 still enter
   `abortMtest` during setup; the exception, `misalign1-jalr-01`, has no
   `abortMtest` symbol, executes its JALR at `0x1c0`, fetches the aligned
   target at `0x1d4` and matches SAIL. The signature mismatches therefore
   reflect the abort path, not what the core does at ECALL, EBREAK or a
   misaligned access, except for that one program. The 0/16 count is retained
   as the result of running the stock programs on this build with the forced
   flag, and is not evidence about trap behavior. (The per-program
   program-counter check was reproduced independently in review of this
   record: PR #6 comment 7491133407.)
2. **The flags were forced.** The earlier run added
   `-Drvtest_mtrap_routine=True` to every program. The pinned
   `misalign1-jalr-01.S` declares only `TEST_CASE_1=True`.

## Result 1: stock programs, each with its own declared flags

[privilege-csr-off-per-file.tsv](privilege-csr-off-per-file.tsv) builds each
program with the macros from its own `RVTEST_CASE` (`ISA=RV32IZicsr_Zifencei`,
`hw_data_misaligned_support=False`). **1 of 16 matches SAIL**
(`misalign1-jalr-01`, signature `6f5ca309 00000047 6f5ca309 00000000`); 15
mismatch. With the forced flag
([privilege-csr-off-forced.tsv](privilege-csr-off-forced.tsv), the same 16
results as the earlier record's `privilege-csr-off.tsv` in a different row
order; the sorted files are identical) the result is 0 of 16, so the
forced flag is what turns that one match into a mismatch. Both columns are
about the stock harness, not about trap behavior.

## Result 2: CSR-free probe that reaches the instruction

`trap-probe.S` (probe revision in `provenance.json`) uses no CSR instruction
and no handler. It prints `a`, executes one instruction under test, prints
`b`, then dumps the last loaded register and the two scratch words
(`[0x100]=0x04030201`, `[0x104]=0x08070605` before the case) through the
simulator signature port. [trap-probe.tsv](trap-probe.tsv) holds the bytes.

| Case | Observed on `WITH_CSR=0` | Reading |
|---|---|---|
| `ecall`, `ebreak` | `ab`, then normal halt | no trap; execution continues at the next instruction |
| `lw` at +1 / +2 | `ab`, loaded `0x00040302` / `0x00000403`, halt | no trap; bytes shifted in from the aligned word, zero-filled, no merge from the next word |
| `lh` at +1 / +3 | `ab`, loaded `0x0302` / `0x0004`, halt | no trap; same zero-fill |
| `sw` at +1, `sh` at +1 / +3 | `ab`, halt; memory changed | no trap; only the bytes inside the addressed word are written: `sw` at +1 writes `d4 c3 b2` to bytes 1-3 (`[0x100]` becomes `0xb2c3d401`, `[0x104]` unchanged); `sh` at +1 / +3 writes only the low byte `d4` to that one byte |
| `jal`, `jalr`, `beq` to an address = 2 mod 4 | only `a`, no halt before the simulator timeout | no trap; the PC takes the misaligned value and the core does not reach the halt (below) |

For the three jumps, [jump-pc-trace.tsv](jump-pc-trace.tsv) decodes
`trace.bin` (4-byte little-endian words) after the jump. **`trace.bin` is
shared-bus traffic, not a fetch-only trace:** the pinned bench records the
shared memory address on every memory acknowledgement, instruction or data.
The entry `0` in each sequence is a data access to address zero, not a fetch
at address zero and not a trap-vector fetch; it was identified by repeating
the runs with the trace enable qualified by `dut.cpu.wb_ibus_stb` (PR #6
comment 7491133407), where instruction fetches go `0x82` to `0x86` for JAL
and BEQ and `0x8a` to `0x8e` for JALR with no fetch at `0x0`. That qualified
trace is not archived here. The remaining entries, `0x72 0x76 0x7a …` (and
`0x7a 0x7e …` for `jalr`), show the PC keeping the odd halfword and advancing
by 4 with no transfer to a trap vector, while the instruction memory returns
the aligned word, so the program decodes a half-word-shifted stream and never
reaches the halt write. That is
"no instruction-address-misaligned trap", with undefined subsequent execution.

What this establishes: on the pinned `WITH_CSR=0` build, ECALL, EBREAK, the
tested misaligned loads and stores, and misaligned jump targets take no trap.
What it does not establish: the intended behavior of that build on unsupported
instructions, or any claim about the `WITH_CSR=1` build (deferred; 1/16 stock
matches there, record `serv-privilege/20261204T101531Z-be3e788d`).

## Reproduce

In an empty scratch directory with the probe files copied in, run the fetch,
SAIL extraction, Servant adaptation and `v-isa-0` build steps of
`replay.sh`; copy in `serv-component/trap-probe.S`, `run-trap-probe.sh` and
`serv-privilege/run_privilege_probe.py`, `run_csr_off.py`; then
`bash run-trap-probe.sh > trap-probe.tsv` (the runner checks every step: it exits non-zero on a failed build, simulator run or signature conversion, requires `Test complete` for the nine halting cases and the simulation timeout for the three jumps; the archived `trap-probe.tsv` was regenerated unchanged with it) and
`FORCED=1 python3 -I run_csr_off.py`.

## Addendum (Doctor, PR #6): interpretation qualified after Judge re-runs

The raw rows above are unchanged. Two readings are qualified; the Judge's
re-runs are reported in PR #6 comment 7493024265 and are not archived here.

- **`lh` / "same zero-fill".** The archived input `0x04030201` cannot
  distinguish zero from sign extension. With the first scratch word
  `0x04ff0201`, `CASE_lh_off1` returned result bytes `02 ff ff ff`
  (`a0 = 0xffffff02`): both halfword bytes lie inside the addressed word and a
  signed `LH` extends bit 15. The measured word-boundary truncation (bytes past
  the word are not fetched from the next word) is separate from signed
  extension.
- **Jumps.** "Does not reach the halt" describes the three checked-in
  programs. A control with `a1` set to an aligned continuation and the jump
  taken to `base + 2` (`jr a1` stored at word-aligned `base`) reached the halt
  for JAL, JALR and taken BEQ (emitted `6174`, `Test complete`). Execution
  after a misaligned jump is undefined and depends on the words fetched; it is
  not shown to hang unconditionally.

## Addendum (Doctor, PR #6): reproducing revision and later cases

The archived `trap-probe.tsv` is reproduced by `trap-probe.S` and
`run-trap-probe.sh` at `54eca05353262e2bf662a286dad3e5567369e387`, re-run on
2026-12-25 with a byte-identical result. `probe_revision` in
`provenance.json` (`07b88e5d`) names the commit that introduced the probe; its
runner was superseded at `54eca05`. The signed-`LH` input and the jump controls
described above are now archived in record
[`20261225T143650Z-76d318cf5f1d3a18659b5e585a18e6e856475c7a`](../20261225T143650Z-76d318cf5f1d3a18659b5e585a18e6e856475c7a/README.md).

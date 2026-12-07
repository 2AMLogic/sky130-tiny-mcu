# SERV trap behavior on the CSR-off build, measured two ways

This record **supersedes the stock-program part** of record
`20261207T160051Z-bb9b5f6b31a57f1f770cbc4657b3db74f26b5812`, which stays in
the archive unedited. It corrects two defects the review found in that
record's method, and adds the direct measurement the first record lacked.
Build under test: pinned Servile RTL, `WITH_CSR=0`, width 1, 8-bit RF port,
C and MDU off (`v-isa-0` from `replay.sh`).

## Why the earlier 0/16 does not show what it was cited for

1. **The stock programs leave before the instruction under test.** Replaying
   the 16 programs with a program-counter trace showed every one enters
   `abortMtest` during trap setup, never reaches `rvtest_code_begin..end`, and
   still logs `Test complete`. The signature mismatch therefore reflects the
   abort path, not what the core does at ECALL, EBREAK or a misaligned access.
   The 0/16 count is retained as the result of running the stock programs on
   this build, and is not evidence about trap behavior.
2. **The flags were forced.** The earlier run added
   `-Drvtest_mtrap_routine=True` to every program. The pinned
   `misalign1-jalr-01.S` declares only `TEST_CASE_1=True`.

## Result 1: stock programs, each with its own declared flags

[privilege-csr-off-per-file.tsv](privilege-csr-off-per-file.tsv) builds each
program with the macros from its own `RVTEST_CASE` (`ISA=RV32IZicsr_Zifencei`,
`hw_data_misaligned_support=False`). **1 of 16 matches SAIL**
(`misalign1-jalr-01`, signature `6f5ca309 00000047 6f5ca309 00000000`); 15
mismatch. With the forced flag
([privilege-csr-off-forced.tsv](privilege-csr-off-forced.tsv), byte-identical
to the earlier record's `privilege-csr-off.tsv`) the result is 0 of 16, so the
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

For the three jumps, [jump-pc-trace.tsv](jump-pc-trace.tsv) decodes the
fetch-address stream (`trace.bin`, 4-byte little-endian words) after the jump:
`0x72 0x76 0x7a …` (and `0x7a 0x7e …` for `jalr`). The PC keeps the odd
halfword and advances by 4 with no transfer to a trap vector, while the
instruction memory returns the aligned word, so the program decodes a
half-word-shifted stream and never reaches the halt write. That is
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
`bash run-trap-probe.sh > trap-probe.tsv` and
`FORCED=1 python3 -I run_csr_off.py`.

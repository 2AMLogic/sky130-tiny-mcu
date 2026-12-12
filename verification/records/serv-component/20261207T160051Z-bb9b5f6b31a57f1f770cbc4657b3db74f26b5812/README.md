# SERV privilege programs on the CSR-off build

The 16 selected stock `rv32i_m/privilege` programs (`ecall`, `ebreak` and 14
misaligned-access cases) ran on the pinned Servile RTL with `WITH_CSR=0`
(width 1, 8-bit RF port, C and MDU off) in the stock test environment and were
compared with SAIL signatures. This is the build that row 2 of the target
table ratifies.

**Result: 0 of 16 match SAIL.** All 16 ran to completion (none timed out)
and each wrote a signature of the same length as SAIL's (8 words for `ecall`
and `ebreak`, 72 for the 14 misaligned cases) whose contents differ, because
the build takes no trap where SAIL does. See
[privilege-csr-off.tsv](privilege-csr-off.tsv) (test, SAIL signature bytes,
SAIL signature sha256, outcome with the SERV word count).

What this establishes: the exclusion row 2 discloses (the `WITH_CSR=0` build
takes no trap on ECALL, EBREAK or misaligned accesses) is now measured on the
pinned RTL, not only read from `serv_state.v:224`. What it does not establish:
it is not a pass of the privilege suite and does not change the deferred
CSR/trap subset (`WITH_CSR=1`, 1/16 stock matches, record
`serv-privilege/20261204T101531Z-be3e788d`).

## Probe revision (supplement to record `20261204T042239Z-23af53e1`)

That record's `provenance.json` names project commit `23af53e1`, which has no
`verification/probes/`. Its replay inputs were added in commit
`cdda0d4048297d4be901eac34e3c4c2ec422de66` (the probe README records the same).
The record is append-only and is not edited; this supplement ties it to the
probe revision that produced it. This record's own `probe_revision` is the
commit in its name, where `run-isa.py` gained the `CSRS` and `SUITES`
selectors. With both unset it behaves as at `cdda0d4`.

## Reproduce

In an empty scratch directory with the probe files copied in, run the fetch,
SAIL extraction, Servant adaptation and `v-isa-0` build steps of `replay.sh`,
then `CSRS=0 SUITES=privilege python3 run-isa.py`.

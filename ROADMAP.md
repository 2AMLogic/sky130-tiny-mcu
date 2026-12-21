# Roadmap

sky130-tiny-mcu asks how small an open RISC-V microcontroller can be made on
the sky130 open PDK, and publishes the measured answer with the method: a
bit-serial RISC-V core, a small RAM, a few GPIO pins, a timer and a serial
port, on a die small enough for an 8-pin package
([`README.md`](README.md)). The deliverable every proposal is aligned to is a
post-layout area measured from a DRC-clean, LVS-matched layout of a core that
passes the RISC-V architectural tests for its implemented base, with every
claim traced to a recorded result; "smallest" is not written until that area
and the comparison it rests on exist ([`CLAUDE.md`](CLAUDE.md)). The repo is
also a canary for the open flow: friction with klayout-tools is filed against
the tool, generically.

Status as of 2026-12-21, `main` @ `ce7c8d8`. This file orders the work. It is
not evidence: the evidence of record is the append-only tree under
[`verification/records/`](verification/records/README.md), the ratified spec
is whatever has merged under [`spec/`](spec/README.md), and the fixed-location
status fields are in [`README.md` §Status](README.md#status). `WORK_PLAN.md`
is a generated snapshot of the tracker, not direction.

## Where it stands

The README's status fields read `Design stage: spec` and
`Area (measured, post-layout): not yet measured`. On `main`:

- **No ratified spec.** `spec/` holds only its placeholder README, and the
  README target table is still labelled DRAFT. Ratification is a merged PR
  after independent engineering and market reviews
  ([`CLAUDE.md`](CLAUDE.md)); that PR (#6, for #1) is open and has not merged.
- **No design.** [`rtl/`](rtl/README.md) is empty, there is no design layout
  under [`layout/`](layout/README.md), and
  [`measurements/`](measurements/README.md) is empty until tape-out.
- **Verification harness: done** (#2). `make -C verification smoke` runs a
  cocotb + Icarus test on a counter DUT and writes a record; CI runs it on
  every PR with a fail-not-skip guard
  ([`verification/README.md`](verification/README.md)). Four `smoke/` records
  are committed.
- **Implementation-flow harness: done** (#21). `make -C verification
  flow-smoke` drives the smoke DUT through `klt` synthesize, place-and-route,
  STA, DRC, LVS and ERC, gated on the three power-delivery reads in
  [`flow/README.md`](flow/README.md). Four `flow-smoke/` records are
  committed, the latest ending `gates: PASS`. This is toolchain evidence on a
  smoke DUT and claims nothing about the design. It runs locally, not in
  hosted CI.
- **Toolchain pinned and checked.** [`scripts/setup-env.sh`](scripts/setup-env.sh)
  is the one pin source (klayout-tools 0.9.2, klayout 0.30.12, cocotb 2.0.1,
  Icarus 13.0, sky130A at a pinned open_pdks revision), restated in
  [`layout/toolchain.json`](layout/toolchain.json) and verified by
  `--check-flow` (#26, #40, #43, #45, #47).
- **One core-candidate investigation is recorded** (#59):
  [`verification/records/serv-privilege/`](verification/records/serv-privilege/)
  runs the pinned `riscv-arch-test` 3.10.0 against a pinned SERV. In the
  stock environment the 39 `I` + `Zifencei` programs match SAIL with CSRs off
  and on, and none of the 16 `privilege` programs do; the record explains the
  cause and changes no compliance target. The core choice itself is not
  ratified on `main`.

## Now

- **#1 — Draft and ratify the target spec** (`loom:important`). The one
  milestone in flight, and the gate for everything below: #1 puts the spec
  "before any design work lands". PR #6 carries the draft (a 13-row target
  table and seven decision records) and is held; see
  [Blocked and waiting](#blocked-and-waiting). Nothing else is dispatchable
  today.

## Next

- **#70 — reconcile the README and the spec index with the ratified status**
  (`loom:important`). The deferred remainder of #1: wording only, no target
  value changes. Parked on PR #6 merging, then re-curated against the merged
  text.
- **Ratify the rows PR #6 leaves deferred.** PR #6's description proposes
  ratifying row 1 (core) and the tested base of row 2 (instruction set), and
  defers rows 3–13 and the CSR/trap subset "pending the measurements named in
  their rows" (#70). No issue tracks those rows yet; they are filed once the
  spec they belong to is on `main`.

## Later

In the order of the README's stage ladder
(`spec | schematic-sim | layout-DRC-LVS-clean | extracted-verified | silicon`).
None of these has an issue yet, and none starts before the spec it grades
against is ratified.

- **Design RTL.** Take the processor core from an existing open bit-serial
  RISC-V implementation by pinned reference, recorded in a decision record,
  rather than writing one ([`CLAUDE.md`](CLAUDE.md)); add the RAM, GPIO, one
  timer and one UART the spec ratifies, each paid for in area.
- **Compliance.** Pass the RISC-V architectural tests for the implemented
  base (README target table, Compliance row), using the cocotb harness and
  test-program build pattern from
  [sky130-riscv-soc](https://github.com/2AMLogic/sky130-riscv-soc).
- **Run the flow on the design.** Fill the markers in
  [`flow/request-par.json`](flow/request-par.json) and take design RTL through
  the same gated flow the smoke DUT proves, to a DRC-clean, LVS-matched
  layout.
- **Measure the area** from that layout, commit the measurement, and only
  then update `Area (measured, post-layout)` and the design-stage token.
- **T1 (sim-validated) evidence tier** (#3), graded by `klt signoff` against
  the klayout-tools
  [design-evidence-tiers](https://github.com/2AMLogic/klayout-tools/blob/main/docs/design-evidence-tiers.md)
  checklist.

## Blocked and waiting

- **PR #6 (spec, for #1) — waiting on the operator.** It is parked after five
  consecutive reviewed heads each drew a blocking verdict. The operator's
  ruling of 2026-12-19 on PR #6 keeps it parked for an attended spec review.
  Two things are open on it: the engineering review's request that two
  row-2 clauses be reproducible from committed probes, and the market
  review's escalation over the base build taking no trap on ECALL, EBREAK or
  misaligned accesses, which asks for an operator ruling on scope.
- **#70 — blocked by PR #6** (above).
- **#3 (T1 tracker) — blocked by #1**, and it stays `loom:blocked` until the
  tier award itself is requested on it.
- **#38** is an auto-maintained hold digest, not a work item.

## Not planned

Only what the repository already rules out:

- On-chip flash (the open sky130 PDK has none), an ADC, and any second
  peripheral of a kind already present ([`README.md`](README.md)).
- A newly written processor core, and any peripheral, register or debug
  feature added for convenience ([`CLAUDE.md`](CLAUDE.md)).
- Any "smallest" claim without a measured area and its comparison set.
- Relaxing the ratified spec to make a result pass, or superseding a record
  by deleting it.
- PDK-heavy legs (synthesis, P&R, DRC, LVS, ERC) in hosted CI
  ([`verification/README.md`](verification/README.md)).
- A structured record field for the banner-normalised netlist hash (#34,
  closed not planned).

## Open direction questions

1. PR #6 is parked for an attended spec review with no date on it. May any
   design or verification work proceed on `main` before it merges (for
   example fetching the core by pinned reference, or the compliance run
   harness), or does everything wait on the ratified spec as #1 says?
2. The market review on PR #6 escalated the base build's behaviour (no trap
   on ECALL, EBREAK or misaligned accesses). Is that trap-free base an
   acceptable ratified instruction-set row, or must the CSR/trap subset meet
   the stock 16/16 criterion first?
3. The DRAFT table on `main` (RV32E, 6 GPIO, a 0.05 mm² stretch) and PR #6's
   proposal differ. Until PR #6 merges, which of the two should new proposals
   be aligned to?
4. The stage ladder ends at `silicon` and `measurements/` is "empty until
   tape-out", but no issue or document commits this block to a tape-out. Is
   silicon in scope, or does the project end at the measured post-layout
   area?

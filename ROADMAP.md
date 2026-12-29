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

Status as of 2026-12-29. This file orders the work. It is
not evidence: the evidence of record is the append-only tree under
[`verification/records/`](verification/records/README.md), the ratified spec
is whatever has merged under [`spec/`](spec/README.md), and the fixed-location
status fields are in [`README.md` §Status](README.md#status). `WORK_PLAN.md`
is a generated snapshot of the tracker, not direction.

## Where it stands

The README records `Design stage: spec` and
`Area (measured, post-layout): not yet measured`.

- **Ratified scope.** PR #6 ratified row 1 (SERV) and the tested RV32I/Zifencei
  subset of row 2 with CSRs disabled. The CSR/trap configuration and rows 3–13
  await the evidence named in the [target spec](spec/target-spec.md).
- **Core integration (#88).** The [RTL wrapper](rtl/README.md) fixes the
  ratified parameters. CI runs a program on it. Local runs compare its 39
  base signatures with SAIL and map the core to sky130 HD cells. The
  [core records](verification/records/core/) cover simulation and synthesis.
  The integrated MCU, routed layout and post-layout area remain open.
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
- **CSR/trap investigation (#59).** With CSRs enabled, one of the 16
  stock privilege programs matched SAIL. The remaining 15 timed out.
  [Privilege record](verification/records/serv-privilege/20261204T101531Z-be3e788d374ebea745675f03b4d02bff8d35b777/)

## Next blocks

The deferred spec rows name the measurements each block needs for ratification.
These work items can proceed independently of the core wrapper.

- [#89](https://github.com/2AMLogic/sky130-tiny-mcu/issues/89) — build the
  256-byte latch memory shared by firmware and the register file.
- [#90](https://github.com/2AMLogic/sky130-tiny-mcu/issues/90) — build and test
  the timer, UART and GPIO registers.
- [#91](https://github.com/2AMLogic/sky130-tiny-mcu/issues/91) — implement reset
  sequencing and the SPI and UART boot loaders.
- [#92](https://github.com/2AMLogic/sky130-tiny-mcu/issues/92) — design the
  ring oscillator and simulate startup and frequency.

## Integration and layout

- Integrate the blocks, run the architectural tests for the implemented base
  and verify both boot paths, memory protection and peripheral handoff.
- Take the MCU through the [gated implementation flow](flow/README.md). Record
  DRC, LVS and the full-MCU area on the same layout before updating the
  README’s measured-area field.
- The T1 (sim-validated) [tracker #3](https://github.com/2AMLogic/sky130-tiny-mcu/issues/3)
  stays blocked until the tier award is requested. `klt signoff` grades the
  [design evidence checklist](https://github.com/2AMLogic/klayout-tools/blob/main/docs/design-evidence-tiers.md).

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

## Open direction question

The stage ladder ends at `silicon`, and [measurements/](measurements/README.md)
is reserved for tape-out. Does the project end at measured post-layout area,
or will it also commit to silicon?

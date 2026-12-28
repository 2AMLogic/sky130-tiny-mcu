# sky130-tiny-mcu

A Tiny RISC-V microcontroller on the [sky130](https://github.com/google/skywater-pdk) open PDK,
designed by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the open-source
flow — cocotb + Icarus for verification, Yosys and OpenROAD for implementation.

The goal is the smallest useful open microcontroller: a bit-serial RISC-V core, a small RAM, a few GPIO pins, a timer and a serial port, on a die small enough for an 8-pin package.

**Where the idea came from.** Tiny, nearly free microcontrollers are the parts engineers get most excited about. This repo asks how small an open one can be made, and publishes the measured answer with the method. The prompt was a post on r/nicechips, a forum where engineers share parts they admire: [the "world's smallest MCU"](https://www.reddit.com/r/nicechips/comments/1ja0po2/ti_mspm0c1104_worlds_smallest_mcu_is_16mm_x/); [a sub-10-cent Cortex-M0+](https://www.reddit.com/r/nicechips/comments/10uam3r/sub_01_cortexm0_py32_series_from_puya/); [the 3-cent microcontroller](https://www.reddit.com/r/nicechips/comments/9nkipp/eevblog_1132_the_3_cent_microcontroller/). This repo is an original design of the same kind of part, not a copy of the one in the post.

## Status

```
Area (measured, post-layout): not yet measured
Design stage: spec
```

<!-- The two fields above are correct as they stand for a repo where nothing is
     built yet, so there is nothing to fill in here — only to keep current. They
     are a fixed-location summary a chip-level integrator reads without parsing
     the prose below, so the keys, their spelling, and their order do not change.

     Area (measured, post-layout): the as-built area of a DRC-clean,
     LVS-matched layout, as a number with units (e.g. 1.059 mm²), taken from
     this repo's own committed measurement. Never a target, a plan, or an
     estimate — the proposed bound is the AREA row of the target-specification
     table below. Until a layout exists, the literal "not yet measured".

     Design stage: exactly one token, from this ladder, in order —
     spec | schematic-sim | layout-DRC-LVS-clean | extracted-verified | silicon
     — describing what this repo has produced and recorded evidence for, never
     what it is aiming at. One token; not a range, not a hedge, not prose. -->

The project is in the specification phase. Pinned SERV has component-level
synthesis and simulation results. Full-MCU routed area and padless footprint
await a DRC-clean, LVS-matched layout.

Not being built here: on-chip flash (the open sky130 PDK has none; the program is copied from an external SPI flash at boot, decision record [0003](spec/decisions/0003-program-storage.md)), an ADC, and any second peripheral of a kind already present. "Smallest" is not claimed until an area is measured from a clean layout. No RTL, layout or silicon exists yet.

## Built agent-native

Every specification, decision record, testbench, and line of documentation in
this repo is produced by AI agents working from a ratified spec and an
append-only evidence trail — not human-authored work that agents merely
assisted with. Verification is the product: every claim traces to a recorded
result. Where the agents hit friction with the open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction gets
filed as a public issue against the tool itself, so the fix benefits everyone
using sky130, not just this repo.

## Target specification (row 1 and row 2 ISA subset ratified)

The GPIO contact loop uses 36 B. The fixed-divisor UART example uses
108 B with a timer interrupt. The software-trained UART example uses all
112 B with the timer active. Each has zero static data and zero stack.
Board-level throughput and contact latency await MCU tests. A bit-serial core
costs order 10² cycles per instruction, and **no throughput claim is made**.
The table records the evidence for each target.

The ratified targets are row 1 (Core) and the tested RV32I instruction subset
with Zifencei in row 2 (`WITH_CSR=0`). This build
takes no trap on ECALL, EBREAK or misaligned accesses, unlike the RISC-V standard: a CSR-free probe that
reaches each instruction observed no trap on it, and RTL inspection gives the cause.
It silently truncates misaligned loads and stores to in-word bytes (a misaligned `SH` writes only one), and a
misaligned jump target takes no trap, with later execution depending on the words fetched. SERV also lacks an
illegal-instruction exception. Firmware that relies on ECALL to invoke a service
or EBREAK to raise a breakpoint trap needs to be ported. The CSR/trap subset
of row 2 is deferred, and rows 3–13 await MCU measurements.
[Ratification scope and evidence](spec/target-spec.md#ratification-scope)

[Workload sizes](spec/decisions/0007-compliance.md) · [Pin assignments and memory map](spec/target-spec.md)

| # | Parameter | Target | Fallback | Stretch | Verification | Evidence status | Record |
|---|---|---|---|---|---|---|---|
| 1 | Core | SERV main @ `f200eb2e` (13 commits after tag 1.4.0 `7d9cde4e`; the tag is not the pin), bit-serial (`W=1`), by pinned reference `f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8`, unmodified | none — a different core supersedes record 0001 | QERV `W=4` datapath | Committed Verilator/Icarus SAIL-signature probe ([`verification/probes/serv-component/`](verification/probes/serv-component/) replay inputs; records in `verification/records/serv-component/`); synthesis in this repo's flow | Pinned Servile synthesized with CSR off and on. Full MCU synthesis pending. | [0001](spec/decisions/0001-core.md) |
| 2 | Instruction set | Tested RV32I/Zifencei subset, ratified with `WITH_CSR=0`, `COMPRESSED=0`, `MDU=0`. ECALL and EBREAK traps are outside this subset: unlike the RISC-V standard, the build takes no trap on either. So are misaligned-access and misaligned-jump traps: unlike the RISC-V standard, the build truncates misaligned accesses to the addressed aligned word. A misaligned load returns only the bytes inside the addressed aligned word, with the bytes past the word boundary filled in rather than fetched from the next word (zeros in the measured cases), and a signed `LH` at offset 1 still sign-extends from bit 15 of its halfword (with `0x04ff0201` stored it loads `0xffffff02`). A misaligned `SW` writes only the bytes inside the aligned word. A misaligned `SH` (offset 1 or 3) writes only its low byte, at the addressed byte, so at offset 1 the other byte inside the word is not written. A misaligned JAL/JALR/taken-branch target takes no trap and later execution depends on the words fetched: the three checked-in cases did not reach their halt before the simulator timeout, while JAL, JALR and BEQ controls, in which the word fetched for the misaligned target jumps on to an aligned address, did. These can corrupt data or derail execution silently; software must keep accesses and jump targets aligned. SERV's CSR/trap subset (`WITH_CSR=1`) is deferred. | none | C (`COMPRESSED=1`); M (external MDU) — each with an area measurement | ISA base: the same committed probe, per configuration. CSR/trap subset (deferred): row 10 and cocotb CSR tests on the enabled build | All 39 I/Zifencei signatures match SAIL in each core configuration. The CSR-disabled trap exclusions are measured with a CSR-free probe that reaches each instruction: on the `WITH_CSR=0` build ECALL, EBREAK, the tested misaligned loads and stores, and misaligned jump targets take no trap ([record 20261207T165329Z-07b88e5d](verification/records/serv-component/20261207T165329Z-07b88e5d74d49dc70534ccced8ef68de3afeb734/README.md); signed `LH` extension and the jump controls: [record 20261225T143650Z-76d318cf](verification/records/serv-component/20261225T143650Z-76d318cf5f1d3a18659b5e585a18e6e856475c7a/README.md)). The stock privilege programs are not a trap measurement on this build: with each program's own flags 15 of 16 exit in trap setup before the instruction under test and 1 of 16 (`misalign1-jalr-01`, which executes its JALR) matches SAIL; with the forced flag all 16 exit in setup (the same record). The RTL agrees: [`serv_state.v:224`](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/rtl/serv_state.v#L224) gates off trap entry with `WITH_CSR=0` for ECALL, EBREAK and misaligned accesses, and [`serv_mem_if.v:57`](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/rtl/serv_mem_if.v#L57) forces `o_misalign` low, so the access proceeds on the aligned word. SERV has no illegal-instruction exception. **CSR/trap ratification requires** all 16 stock privilege signatures to match SAIL in a qualifying environment, or a superseding core decision. With CSRs enabled, 1/16 stock cases matched and 15 timed out (row 10). | [0001](spec/decisions/0001-core.md), [0007](spec/decisions/0007-compliance.md) |
| 3 | Core and I/O supply | 1.8 V nominal shared rail. SPI boot targets 1.65–1.95 V with factory and GPIO erase/write at 1.80 V ±1% at the flash pins. The internal STA corner set spans 1.60–1.95 V | — | — | Verify shared rails by LVS, run post-route STA at all ten HD corners (0006), and qualify both programming/read voltage pairs, loaded SPI levels in both directions, active CS# edges and pin-6 release (0003, 0005) | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Flash limits from datasheet. Board and routed MCU unqualified. | [0001](spec/decisions/0001-core.md), [0003](spec/decisions/0003-program-storage.md), [0005](spec/decisions/0005-pins.md), [0006](spec/decisions/0006-size-claim.md) |
| 4 | Clock | internal ring oscillator, ≥16 MHz at `tt_025C_1v80` only. Across PVT, require startup and logic timing at the local ring rate (0005) | external clock on gpio0 after boot | 32 MHz nominal | extracted ring startup, period and pulse width at the PVT points in 0006, seeded Monte Carlo for spread only, post-route STA at each corner’s shortest supported period with uncertainty | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Nominal design target. Extracted range and slow-corner floor pending. | [0005](spec/decisions/0005-pins.md) |
| 5 | RAM | 256 B single-port latch array, 112 B shared by code, data and stack in both builds. Private RF uses 144 B with CSRs or 128 B with 16 B reserved without CSRs | none qualified. A 256 B flop mapping is an unverified candidate pending a full-MCU route | — (512 B withdrawn, 0002) | RF/bus arbitration, private and reserved byte boundaries in both builds, alias tests, corner STA on latch data and gate pulses, and timed unselected-byte retention tests (0002). Grade area under rows 12–13 | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Adapter RF maps and interrupted reads passed in both builds. MCU address protection, latch timing and retention pending. | [0002](spec/decisions/0002-memory.md) |
| 6 | Program storage | W25Q16JW programmed at 1.80 V ±1% at the flash pins. For boot at 1.65–1.95 V, poll BUSY with `05h` before `03h` copies 112 B to address 0 | strap RX low, idle high, train with 0x55, load 112 UART bytes | — (mask ROM costed in 0003) | boot known images at the two voltage pairings in 0003. Test MCU-only reset during a non-image sector erase, partial-dip inhibit and qualified power-cycle boot. Check both loaders, 112 writes, first fetch at 0 and firmware result | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Flash protocol specified. MCU boot untested. | [0003](spec/decisions/0003-program-storage.md) |
| 7 | GPIO | 3 GPIO with flash attached and deselected, or 2 with a two-wire console (TI MSPM0C1104 DDF has 3 with reset and console reserved, including open-drain pin 5). All 4 muxed bits are available with flash isolated | external clock consumes GPIO0 in each mode, leaving 1 GPIO with flash attached and UART TX selected | — | flash DO and MCU OE contention check through boot, GPIO handoff and flash reprogramming | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Pin count from mux assignment. Handoff untested. | [0005](spec/decisions/0005-pins.md) |
| 8 | Peripherals | one 32-bit compare timer and one polled 8N1 TX/RX UART with RX-level auto-baud | — | — | register and IRQ tests, qualify ≥10,000 baud at nominal 16 MHz after software training, test the 9,600-baud host setting separately, measure service gaps and drift with the timer IRQ active | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Runtime training and timer ISR exercised on SERV with modeled frame completions. Integrated RX baud unqualified. | [0004](spec/decisions/0004-peripherals.md) |
| 9 | Interrupts | one timer-IRQ line into the core (`i_timer_irq`) + conditional machine-trap support (row 10); UART/GPIO polled | none (`WITH_CSR=0`) | — | timer IRQ and applicable privilege tests with CSRs, polling without CSRs | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Timer ISR and CSR-disabled COUNT polling exercised with modeled MMIO. MCU integration pending. Ratifying the CSR/trap subset requires all 16 stock privilege signatures to match SAIL in a qualifying environment, or a superseding core decision. See row 10 for the stock results. | [0001](spec/decisions/0001-core.md), [0004](spec/decisions/0004-peripherals.md) |
| 10 | Compliance | riscv-arch-test 3.10.0 @ `9bceaf5c02fa1131625bc6228b834e9e884c5801`, riscof/SAIL on simulation memory for I, Zifencei and applicable privilege tests, plus CSR tests | I + Zifencei for the CSR-disabled variant | ACT framework by a new record | archive ISA signatures and exclusions. Boot both loaders in each configuration, checking high GPRs in both and a writable CSR in the enabled build | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. 39 core signatures match SAIL in each build. With CSRs enabled, the [privilege test run](verification/records/serv-privilege/20261204T101531Z-be3e788d374ebea745675f03b4d02bff8d35b777/isa.tsv) used each stock test's own macros. In `stock-rvtest-case`, only `misalign1-jalr-01` matched SAIL (1/16). The other 15 timed out. On this pin, trap setup overwrites `mscratch` through the `mip` alias (0001). The modified `diag-no-mip-mtvec-align8` environment matched 15/16 and qualifies no stock cases. The pinned suite and core have no qualifying stock environment (0007). **CSR/trap ratification requires** all 16 stock privilege signatures to match SAIL in a qualifying environment, or a superseding core decision. Loader tests pending. | [0007](spec/decisions/0007-compliance.md) |
| 11 | Pin count & mux | 8 MCU pins including VDD, GND and reset_n. Autonomous boot also requires the W25Q16JW, board reset source and pull-ups. UART TX shares flash COPI, RX selects boot mode | — | — | test unknown state, MCU-only reset, partial dip, qualifying rail cycle and reset in external-clock mode. Check pin 3 enables, edge-256 strap sample and loader/core release order | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Pin allocation proposed. Board and reset tests pending. | [0005](spec/decisions/0005-pins.md) |
| 12 | AREA | ≤0.10 mm² each for routed non-filler cell area and padless GDS footprint of the full MCU including 256 B RAM (routing pending) | no area relaxation for the unverified row-5 flop candidate | — (0.05 mm² withdrawn, 0006) | grade route-stage non-filler cell area and final GDS top-cell bbox, require clean DRC and matching LVS on the same layout | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. P&R budget. Full-MCU area unmeasured. | [0006](spec/decisions/0006-size-claim.md) |
| 13 | Area-Eff | GDS drawn utilization ≥0.70, bbox tightness = 1.0, each dead margin ≤2.72 µm, largest empty region ≤10% of bbox (margin and empty-region bounds await MCU calibration) | same grade required for the unverified row-5 flop candidate | — | pass the four drawn checks on the row-12 GDS and the economy review. Within its original bbox require non-spacer LEF occupancy ≥0.70 and a largest spacer-free empty region ≤10% | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Layout acceptance targets. Margin and empty-region limits await MCU calibration. | [0006](spec/decisions/0006-size-claim.md) |

## Repo layout

```
flow/          synthesis + place-and-route (Yosys, OpenROAD)
layout/        GDS + DRC/LVS reports (klayout-tools driven)
measurements/  silicon characterization (empty until tape-out)
rtl/           Verilog sources
spec/          ratified spec + decision records
verification/  cocotb testbenches
WORK_LOG.md    merged PRs / closed issues (Guide-maintained)
WORK_PLAN.md   backlog snapshot from label state (Guide-maintained)
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).

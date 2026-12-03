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
     estimate — the ratified bound is the AREA row of the target-specification
     table below. Until a layout exists, the literal "not yet measured".

     Design stage: exactly one token, from this ladder, in order —
     spec | schematic-sim | layout-DRC-LVS-clean | extracted-verified | silicon
     — describing what this repo has produced and recorded evidence for, never
     what it is aiming at. One token; not a range, not a hedge, not prose. -->

**Just opened, specification phase.** Nothing is designed yet, nothing has been
taped out, and nothing has been measured.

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

## Target specification (proposed)

The pin assignments, memory map and decision records accompany the
[target specification](spec/target-spec.md).

| # | Parameter | Target | Fallback | Stretch | Verification | Record |
|---|---|---|---|---|---|---|
| 1 | Core | SERV 1.4.0, bit-serial (`W=1`), by pinned reference `f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8`, unmodified | none — a different core supersedes record 0001 | QERV `W=4` datapath | cocotb compliance run (row 10) on the RTL; synthesis in this repo's flow | [0001](spec/decisions/0001-core.md) |
| 2 | Instruction set | RV32IZifencei + SERV's CSR subset (`WITH_CSR=1`, `COMPRESSED=0`, `MDU=0`) | `WITH_CSR=0`: RV32IZifencei, no traps — compliance reduces to `I`+`Zifencei` | C (`COMPRESSED=1`); M (external MDU) — each with an area measurement | run row 10 for each configuration and cocotb CSR tests on the enabled build | [0001](spec/decisions/0001-core.md), [0007](spec/decisions/0007-compliance.md) |
| 3 | Core and I/O supply | 1.8 V nominal shared rail. SPI boot targets 1.65–1.95 V with enclosing I/O and board loads meeting 0003. The internal STA corner set spans 1.60–1.95 V | — | — | Verify shared rails by LVS, run post-route STA at all ten HD corners (0006), and qualify loaded SPI levels in both directions, timing and pin-6 release (0003, 0005) | [0001](spec/decisions/0001-core.md), [0003](spec/decisions/0003-program-storage.md), [0005](spec/decisions/0005-pins.md), [0006](spec/decisions/0006-size-claim.md) |
| 4 | Clock | internal ring oscillator, ≥16 MHz at `tt_025C_1v80` (extracted timing pending) | external clock on gpio0 after boot | 32 MHz nominal | extracted ring startup, period and pulse width at the PVT points in 0006, seeded Monte Carlo for spread only, post-route STA at each corner’s shortest supported period with uncertainty | [0005](spec/decisions/0005-pins.md) |
| 5 | RAM | 256 B single-port latch array, 112 B firmware in both ISA builds. Private RF uses 144 B with CSRs or 128 B with 16 B reserved without CSRs | none qualified. A 256 B flop mapping is an unverified candidate pending a full-MCU route | — (512 B withdrawn, 0002) | RF/bus arbitration, private and reserved byte boundaries in both builds, alias tests, corner STA on latch data and gate pulses, and timed unselected-byte retention tests (0002). Grade area under rows 12–13 | [0002](spec/decisions/0002-memory.md) |
| 6 | Program storage | external 1.8 V W25Q16JW, poll BUSY with `05h` before `03h` copies 112 B to address 0 | strap RX low, idle high, train with 0x55, load 112 UART bytes | — (mask ROM costed in 0003) | test powered MCU-only reset during a non-image sector erase, partial-dip inhibit and qualified power-cycle boot. Check both loaders, 112 writes, first fetch at 0 and firmware result | [0003](spec/decisions/0003-program-storage.md) |
| 7 | GPIO | 3 independent GPIO with flash attached and CS# high, or 2 with UART TX. All 4 muxed bits are available with flash isolated | external clock consumes GPIO0 in each mode, leaving 1 GPIO with flash attached and UART TX selected | — | flash DO and MCU OE contention check through boot, GPIO handoff and flash reprogramming | [0005](spec/decisions/0005-pins.md) |
| 8 | Peripherals | one 32-bit compare timer and one polled 8N1 TX/RX UART with RX-level auto-baud | — | — | register and IRQ tests, qualify sustained RX rate, longest polling interval and drift with the timer IRQ active | [0004](spec/decisions/0004-peripherals.md) |
| 9 | Interrupts | one timer-IRQ line into the core (`i_timer_irq`) + machine traps; UART/GPIO polled | none (`WITH_CSR=0`) | — | timer IRQ and applicable privilege tests with CSRs, polling without CSRs | [0001](spec/decisions/0001-core.md), [0004](spec/decisions/0004-peripherals.md) |
| 10 | Compliance | riscv-arch-test 3.10.0 @ `9bceaf5c02fa1131625bc6228b834e9e884c5801`, riscof/SAIL on simulation memory for I, Zifencei and applicable privilege tests, plus CSR tests | I + Zifencei for the CSR-disabled variant | ACT framework by a new record | archive ISA signatures and exclusions. Boot both loaders in each configuration, checking high GPRs in both and a writable CSR in the enabled build | [0007](spec/decisions/0007-compliance.md) |
| 11 | Pin count & mux | 8 MCU pins including VDD, GND and reset_n. Autonomous boot also requires the W25Q16JW and a board reset source. UART TX shares flash COPI, RX selects boot mode | — | — | test unknown state, MCU-only reset, partial dip, qualifying rail cycle and reset in external-clock mode. Check pin 3 enables, edge-256 strap sample and loader/core release order | [0005](spec/decisions/0005-pins.md) |
| 12 | AREA | ≤0.10 mm² each for routed non-filler cell area and padless GDS footprint of the full MCU including 256 B RAM (routing pending) | no area relaxation for the unverified row-5 flop candidate | — (0.05 mm² withdrawn, 0006) | grade route-stage non-filler cell area and final GDS top-cell bbox, require clean DRC and matching LVS on the same layout | [0006](spec/decisions/0006-size-claim.md) |
| 13 | Area-Eff | GDS drawn utilization ≥0.70, bbox tightness = 1.0, each dead margin ≤2.72 µm, largest empty region ≤10% of bbox (margin and empty-region bounds await MCU calibration) | same grade required for the unverified row-5 flop candidate | — | pass the four drawn checks on the row-12 GDS and the economy review. Within its original bbox require non-spacer LEF occupancy ≥0.70 and a largest spacer-free empty region ≤10% | [0006](spec/decisions/0006-size-claim.md) |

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

# Target specification — sky130-tiny-mcu

- **Status**: RATIFIED for row 1 (Core) and the tested RV32I/Zifencei subset of
  row 2 (`WITH_CSR=0`, 39 programs).
  Unlike the RISC-V standard, this build takes no trap on ECALL or EBREAK, and
  it truncates misaligned accesses. Misaligned accesses and jump targets corrupt
  data or derail execution rather than trap. The CSR/trap subset of row 2 and rows 3–13
  are deferred. Records 0002–0007 stay `proposed`. [Operator ruling on `d7e9be7`, 2026-12-06](https://github.com/2AMLogic/sky130-tiny-mcu/pull/6#issuecomment-7451843665)
- **Decision records**: [0001 core](decisions/0001-core.md) ·
  [0002 memory](decisions/0002-memory.md) ·
  [0003 program storage](decisions/0003-program-storage.md) ·
  [0004 peripherals](decisions/0004-peripherals.md) ·
  [0005 pins](decisions/0005-pins.md) ·
  [0006 size claim](decisions/0006-size-claim.md) ·
  [0007 compliance](decisions/0007-compliance.md).
- Upstream facts carry a source and an access date; a statement marked
  *unverified* was not read from a source at ratification.
- **No-relaxation rule**: agents do not relax a row to make a result pass.
  A missed target is recorded, and the row changes through a new decision
  record — with evidence, never silently.
- **Evidence rule**: recorded results are append-only; a result is
  superseded by a later record that says why, never by deletion.

## Ratification scope

Operator ruling, 2026-12-05 (PR #6): ratify only the evidenced rows now.

| Rows | Scope | Reason |
|---|---|---|
| 1 Core and 2 tested RV32I/Zifencei subset | Ratified on merge of this PR | Pinned Servile synthesis and 39 I/Zifencei SAIL signature matches per configuration. The ECALL, EBREAK and misaligned-access trap exclusions for `WITH_CSR=0` (row 2) are measured: a CSR-free probe that reaches each instruction observed no trap on that build ([record 20261207T165329Z-07b88e5d](../verification/records/serv-component/20261207T165329Z-07b88e5d74d49dc70534ccced8ef68de3afeb734/README.md)), and RTL inspection gives the cause. |
| 2 CSR/trap subset | Deferred | With CSRs enabled in `stock-rvtest-case`, only `misalign1-jalr-01` matched SAIL (1/16). The other 15 timed out. Ratification requires 16/16 stock matches. The market review of rows 2, 9 and 10 awaits an operator ruling. [privilege test results](../verification/records/serv-privilege/20261204T101531Z-be3e788d374ebea745675f03b4d02bff8d35b777/isa.tsv) |
| 3–13 | Deferred | Need MCU RTL, STA at all ten corners, extracted ring, routed full-MCU area and loader/boot tests that do not exist yet |

Deferral changes no target value, fallback, stretch or verification
method. The deferred values stay in the table as proposals; a later PR
ratifies them, with a new head and fresh EE and market keys, once the
named measurements are recorded. Until then they are not frozen and
carry no ratified claim.

## Parameter table

One row per draft parameter, each with target, fallback, stretch (where
meaningful), a verification method, and its decision record. Edit this
table first. The catalog reads the Markdown table in the root README,
so mirror it there in the same change. Compare the header and every
cell after resolving relative links from each file. The heading records
the operator’s decision on the specification as a whole. Each row’s evidence status records what supports it today.
**Throughput:** this table makes no throughput claim. A bit-serial `W=1` core costs order 10² cycles per instruction (0001 Consequences), against about 4 for PicoRV32; no instructions/s figure exists until MCU measurements do.

Ratifying the specification preserves the conditional CSR/trap status in rows 2, 9 and 10. The flow and cocotb
smoke records exercise a counter. MCU results require the design and
checks named in the corresponding row.

| # | Parameter | Target | Fallback | Stretch | Verification | Evidence status | Record |
|---|---|---|---|---|---|---|---|
| 1 | Core | SERV main @ `f200eb2e` (13 commits after tag 1.4.0 `7d9cde4e`; the tag is not the pin), bit-serial (`W=1`), by pinned reference `f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8`, unmodified | none — a different core supersedes record 0001 | QERV `W=4` datapath | Committed Verilator/Icarus SAIL-signature probe ([`verification/probes/serv-component/`](../verification/probes/serv-component/) replay inputs; records in `verification/records/serv-component/`); synthesis in this repo's flow | Pinned Servile synthesized with CSR off and on. Full MCU synthesis pending. | [0001](decisions/0001-core.md) |
| 2 | Instruction set | Tested RV32I/Zifencei subset, ratified with `WITH_CSR=0`, `COMPRESSED=0`, `MDU=0`. ECALL and EBREAK traps are outside this subset: unlike the RISC-V standard, the build takes no trap on either. So are misaligned-access and misaligned-jump traps: unlike the RISC-V standard, the build truncates misaligned accesses to the addressed aligned word. A misaligned load returns only the bytes inside the addressed aligned word, with the bytes past the word boundary filled in rather than fetched from the next word (zeros in the measured cases), and a signed `LH` at offset 1 still sign-extends from bit 15 of its halfword (with `0x04ff0201` stored it loads `0xffffff02`). A misaligned `SW` writes only the bytes inside the aligned word. A misaligned `SH` (offset 1 or 3) writes only its low byte, at the addressed byte, so at offset 1 the other byte inside the word is not written. A misaligned JAL/JALR/taken-branch target takes no trap and later execution depends on the words fetched: the three checked-in cases did not reach their halt before the simulator timeout, while JAL, JALR and BEQ controls, in which the word fetched for the misaligned target jumps on to an aligned address, did. These can corrupt data or derail execution silently; software must keep accesses and jump targets aligned. SERV's CSR/trap subset (`WITH_CSR=1`) is deferred. | none | C (`COMPRESSED=1`); M (external MDU) — each with an area measurement | ISA base: the same committed probe, per configuration. CSR/trap subset (deferred): row 10 and cocotb CSR tests on the enabled build | All 39 I/Zifencei signatures match SAIL in each core configuration. The CSR-disabled trap exclusions are measured with a CSR-free probe that reaches each instruction: on the `WITH_CSR=0` build ECALL, EBREAK, the tested misaligned loads and stores, and misaligned jump targets take no trap ([record 20261207T165329Z-07b88e5d](../verification/records/serv-component/20261207T165329Z-07b88e5d74d49dc70534ccced8ef68de3afeb734/README.md); signed `LH` extension and the jump controls: [record 20261225T143650Z-76d318cf](../verification/records/serv-component/20261225T143650Z-76d318cf5f1d3a18659b5e585a18e6e856475c7a/README.md)). The stock privilege programs are not a trap measurement on this build: with each program's own flags 15 of 16 exit in trap setup before the instruction under test and 1 of 16 (`misalign1-jalr-01`, which executes its JALR) matches SAIL; with the forced flag all 16 exit in setup (the same record). The RTL agrees: [`serv_state.v:224`](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/rtl/serv_state.v#L224) gates off trap entry with `WITH_CSR=0` for ECALL, EBREAK and misaligned accesses, and [`serv_mem_if.v:57`](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/rtl/serv_mem_if.v#L57) forces `o_misalign` low, so the access proceeds on the aligned word. SERV has no illegal-instruction exception. **CSR/trap ratification requires** all 16 stock privilege signatures to match SAIL in a qualifying environment, or a superseding core decision. With CSRs enabled, 1/16 stock cases matched and 15 timed out (row 10). | [0001](decisions/0001-core.md), [0007](decisions/0007-compliance.md) |
| 3 | Core and I/O supply | 1.8 V nominal shared rail. SPI boot targets 1.65–1.95 V with factory and GPIO erase/write at 1.80 V ±1% at the flash pins. The internal STA corner set spans 1.60–1.95 V | — | — | Verify shared rails by LVS, run post-route STA at all ten HD corners (0006), and qualify both programming/read voltage pairs, loaded SPI levels in both directions, active CS# edges and pin-6 release (0003, 0005) | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Flash limits from datasheet. Board and routed MCU unqualified. | [0001](decisions/0001-core.md), [0003](decisions/0003-program-storage.md), [0005](decisions/0005-pins.md), [0006](decisions/0006-size-claim.md) |
| 4 | Clock | internal ring oscillator, ≥16 MHz at `tt_025C_1v80` only. Across PVT, require startup and logic timing at the local ring rate (0005) | external clock on gpio0 after boot | 32 MHz nominal | extracted ring startup, period and pulse width at the PVT points in 0006, seeded Monte Carlo for spread only, post-route STA at each corner’s shortest supported period with uncertainty | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Nominal design target. Extracted range and slow-corner floor pending. | [0005](decisions/0005-pins.md) |
| 5 | RAM | 256 B single-port latch array, 112 B shared by code, data and stack in both builds. Private RF uses 144 B with CSRs or 128 B with 16 B reserved without CSRs | none qualified. A 256 B flop mapping is an unverified candidate pending a full-MCU route | — (512 B withdrawn, 0002) | RF/bus arbitration, private and reserved byte boundaries in both builds, alias tests, corner STA on latch data and gate pulses, and timed unselected-byte retention tests (0002). Grade area under rows 12–13 | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Adapter RF maps and interrupted reads passed in both builds. MCU address protection, latch timing and retention pending. | [0002](decisions/0002-memory.md) |
| 6 | Program storage | W25Q16JW programmed at 1.80 V ±1% at the flash pins. For boot at 1.65–1.95 V, poll BUSY with `05h` before `03h` copies 112 B to address 0 | strap RX low, idle high, train with 0x55, load 112 UART bytes | — (mask ROM costed in 0003) | boot known images at the two voltage pairings in 0003. Test MCU-only reset during a non-image sector erase, partial-dip inhibit and qualified power-cycle boot. Check both loaders, 112 writes, first fetch at 0 and firmware result | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Flash protocol specified. MCU boot untested. | [0003](decisions/0003-program-storage.md) |
| 7 | GPIO | 3 GPIO with flash attached and deselected, or 2 with a two-wire console (TI MSPM0C1104 DDF has 3 with reset and console reserved, including open-drain pin 5). All 4 muxed bits are available with flash isolated | external clock consumes GPIO0 in each mode, leaving 1 GPIO with flash attached and UART TX selected | — | flash DO and MCU OE contention check through boot, GPIO handoff and flash reprogramming | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Pin count from mux assignment. Handoff untested. | [0005](decisions/0005-pins.md) |
| 8 | Peripherals | one 32-bit compare timer and one polled 8N1 TX/RX UART with RX-level auto-baud | — | — | register and IRQ tests, qualify ≥10,000 baud at nominal 16 MHz after software training, test the 9,600-baud host setting separately, measure service gaps and drift with the timer IRQ active | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Runtime training and timer ISR exercised on SERV with modeled frame completions. Integrated RX baud unqualified. | [0004](decisions/0004-peripherals.md) |
| 9 | Interrupts | one timer-IRQ line into the core (`i_timer_irq`) + conditional machine-trap support (row 10); UART/GPIO polled | none (`WITH_CSR=0`) | — | timer IRQ and applicable privilege tests with CSRs, polling without CSRs | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Timer ISR and CSR-disabled COUNT polling exercised with modeled MMIO. MCU integration pending. Ratifying the CSR/trap subset requires all 16 stock privilege signatures to match SAIL in a qualifying environment, or a superseding core decision. See row 10 for the stock results. | [0001](decisions/0001-core.md), [0004](decisions/0004-peripherals.md) |
| 10 | Compliance | riscv-arch-test 3.10.0 @ `9bceaf5c02fa1131625bc6228b834e9e884c5801`, riscof/SAIL on simulation memory for I, Zifencei and applicable privilege tests, plus CSR tests | I + Zifencei for the CSR-disabled variant | ACT framework by a new record | archive ISA signatures and exclusions. Boot both loaders in each configuration, checking high GPRs in both and a writable CSR in the enabled build | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. 39 core signatures match SAIL in each build. With CSRs enabled, the [privilege test run](../verification/records/serv-privilege/20261204T101531Z-be3e788d374ebea745675f03b4d02bff8d35b777/isa.tsv) used each stock test's own macros. In `stock-rvtest-case`, only `misalign1-jalr-01` matched SAIL (1/16). The other 15 timed out. On this pin, trap setup overwrites `mscratch` through the `mip` alias (0001). The modified `diag-no-mip-mtvec-align8` environment matched 15/16 and qualifies no stock cases. The pinned suite and core have no qualifying stock environment (0007). **CSR/trap ratification requires** all 16 stock privilege signatures to match SAIL in a qualifying environment, or a superseding core decision. Loader tests pending. | [0007](decisions/0007-compliance.md) |
| 11 | Pin count & mux | 8 MCU pins including VDD, GND and reset_n. Autonomous boot also requires the W25Q16JW, board reset source and pull-ups. UART TX shares flash COPI, RX selects boot mode | — | — | test unknown state, MCU-only reset, partial dip, qualifying rail cycle and reset in external-clock mode. Check pin 3 enables, edge-256 strap sample and loader/core release order | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Pin allocation proposed. Board and reset tests pending. | [0005](decisions/0005-pins.md) |
| 12 | AREA | ≤0.10 mm² each for routed non-filler cell area and padless GDS footprint of the full MCU including 256 B RAM (routing pending) | no area relaxation for the unverified row-5 flop candidate | — (0.05 mm² withdrawn, 0006) | grade route-stage non-filler cell area and final GDS top-cell bbox, require clean DRC and matching LVS on the same layout | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. P&R budget. Full-MCU area unmeasured. | [0006](decisions/0006-size-claim.md) |
| 13 | Area-Eff | GDS drawn utilization ≥0.70, bbox tightness = 1.0, each dead margin ≤2.72 µm, largest empty region ≤10% of bbox (margin and empty-region bounds await MCU calibration) | same grade required for the unverified row-5 flop candidate | — | pass the four drawn checks on the row-12 GDS and the economy review. Within its original bbox require non-spacer LEF occupancy ≥0.70 and a largest spacer-free empty region ≤10% | **Deferred from ratification** (operator ruling 2026-12-05): not ratified until the MCU implementation and routed measurements exist. Layout acceptance targets. Margin and empty-region limits await MCU calibration. | [0006](decisions/0006-size-claim.md) |

### Statistical evidence

The proposed rows make deterministic commitments. Rows 1–2 fix the core
and ISA configuration. Row 3 binds supply and I/O checks to specified
operating points. Row 4 grades the nominal TT ring period and uses Monte
Carlo to characterize spread. Rows 5–11 specify capacities, digital
functions, interfaces and tests. Row 8 qualifies UART service at the
tested clock, drift and interrupt conditions. Rows 12–13 grade geometry
on a single signed-off layout. None sets a population accuracy or yield
limit. This is the row-by-row basis for assessing tier 1 item 6 at
ratification. [Evidence-tier convention](https://github.com/2AMLogic/klayout-tools/blob/d901bc79596215e90d4f9a702bcc35cc4f38d5da/docs/design-evidence-tiers.md)

## Pin mux

Board reset initializes the MCU before the ring-clocked counter starts.
The loader samples RX after the 256-cycle hold. It keeps the core in reset
until the image is committed. Pin functions and electrical handoff are
specified in records 0003 and 0005.

| Pin | Signal | During boot | After release |
|---|---|---|---|
| 1 | `VDD` | nominal 1.8 V | supply |
| 2 | `GND` | common ground | ground |
| 3 | `flash_sclk` / `gpio0` | SPI clock | GPIO or external clock |
| 4 | `flash_cs_n` / `gpio1` | active-low select | keep high for ordinary GPIO on the attached bus |
| 5 | `flash_copi` / `gpio2` / `uart_tx` | SPI data to flash | GPIO or UART TX |
| 6 | `flash_cipo` / `gpio3` | SPI data from flash | GPIO after flash output disable, input during flash access |
| 7 | `uart_rx` | low strap selects UART loader | console RX |
| 8 | `reset_n` | board/system reset | reset input |

With the reference flash attached, CS# held high and UART TX selected,
the application has GPIO0 (pin 3) and GPIO3 (pin 6) after flash DO
releases. Selecting an external clock consumes pin 3 as well.

```mermaid
flowchart LR
    reset[Board reset source] -->|8| mcu[MCU]
    host[Console] -->|7 RX and boot strap| mcu
    mcu -->|5 TX| host
    mcu -->|"3 SCLK, 4 CS#, 5 DI"| flash[W25Q16JW]
    flash -->|6 DO| mcu
    mcu <-->|3 and 6 after boot| app[Application GPIO]
```

## Memory map

| Region | Base | Size | Contents |
|---|---|---|---|
| Firmware | `0x0000_0000` | 112 B | Entry at 0, image and working storage through `0x6F` inclusive |
| CSR slots or reserved | `0x0000_0070` | 16 B | RF-only with `WITH_CSR=1`. Inaccessible to RF, CPU bus and loaders with `WITH_CSR=0`. |
| GPR slots | `0x0000_0080` | 128 B | Private RF through `0xFF` in both configurations. |
| Peripherals | `0x4000_0000` | 4 KB window | UART `0x4000_0000`, timer `0x4000_0100`, GPIO `0x4000_0200` (0004) |

Unmapped addresses read `0` and ignore writes (no error return on the
bit-serial bus).

## What is deliberately not here

No on-chip flash, ADC, or any second peripheral of a kind already present
(README); no mask ROM (rejected, record 0003); no watchdog, PWM, DMA,
debug module, or interrupt controller beyond the single timer line
(record 0004). The AREA row is a target. A comparative size claim for
this MCU requires the measured area and comparison set in record 0006.
The README Status block records `not yet measured`.

# 0002 — Memory: 256 B single-port standard-cell RAM, register file included

- **Status**: proposed — **deferred from ratification** (operator ruling
  2026-12-05, PR #6). It stays `proposed` until the MCU implementation and
  routed measurements it depends on exist; a later PR then re-reviews it
  with fresh engineering and market keys. No target value changed.
- **Supersedes**: the README draft row "RAM: 256 bytes / Stretch: 1 KB" in
  its implementation-agnostic form; the 1 KB stretch is dropped.
- **Superseded by**: none.
- **Spec rows**: `spec/target-spec.md` row 5 (RAM), § Memory map.

## Context

The draft fixes 256 bytes with a 1 KB stretch but no implementation. SERV's
Servile wrapper exposes register-file (RF) and memory ports. This design
combines them in one array using the adapter below, following the upstream
Subservient single-memory design. The candidate implementations on sky130 are a
standard-cell flop array, a latch array, or an SRAM macro. Numbers below are
measured from the installed sky130A PDK on this host
(`open_pdks` commit `c6d73a35f524070e85faff4a6a9eef49553ebc2b`, volare root,
files under `libs.ref/`, read **2026-11-19**); upstream source:
https://github.com/google/skywater-pdk via open_pdks.

| Fact | Value | Source |
|---|---|---|
| D flip-flop `sky130_fd_sc_hd__dfxtp_1` area | 20.0192 µm² | `libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib`, `cell ("sky130_fd_sc_hd__dfxtp_1")` |
| D latch `sky130_fd_sc_hd__dlxtp_1` area | 15.0144 µm² | same file, `cell ("sky130_fd_sc_hd__dlxtp_1")` |
| NAND2 `sky130_fd_sc_hd__nand2_1` area | 3.7536 µm² | same file (basis for the GE→µm² re-reads in 0006) |
| SRAM macro `sram_1rw1r_32_256_8_sky130` (1 kB) | LEF SIZE 376.48 × 446.235 µm = **167,999 µm² ≈ 0.168 mm² — smallest shipped**; the only macro with corner `.lib` coverage (7 files: FF/SS/TT at 1p7/1p8/1p9 V, 0/25/100 °C; the other three ship one TT file each) | `libs.ref/sky130_sram_macros/lef/sram_1rw1r_32_256_8_sky130.lef`, `lib/` listing |
| SRAM macro `sky130_sram_1kbyte_1rw1r_32x256_8` (1 kB) | LEF SIZE 479.78 × 397.5 µm = 190,712 µm² ≈ 0.191 mm² | `libs.ref/sky130_sram_macros/lef/sky130_sram_1kbyte_1rw1r_32x256_8.lef` |
| SRAM macro `sky130_sram_1kbyte_1rw1r_8x1024_8` (1 kB) | LEF SIZE 455.3 × 446.46 µm ≈ 0.203 mm² | `libs.ref/sky130_sram_macros/lef/sky130_sram_1kbyte_1rw1r_8x1024_8.lef` |
| SRAM macro `sky130_sram_2kbyte_1rw1r_32x512_8` (2 kB) | LEF SIZE 683.1 × 416.54 µm ≈ 0.285 mm² | `libs.ref/sky130_sram_macros/lef/sky130_sram_2kbyte_1rw1r_32x512_8.lef` |
| SRAM macro inventory complete | the four rows above are the complete LEF listing of `libs.ref/sky130_sram_macros/lef/` — no fifth macro, none unlisted | directory listing, 2026-11-19 |
| No ROM macro | `libs.ref/` contains `sky130_fd_io`, `sky130_fd_pr`, `sky130_fd_sc_hd`, `sky130_fd_sc_hvl`, `sky130_ml_xx_hd`, `sky130_sram_macros`; none is a ROM (also feeds record 0003) | directory listing, 2026-11-19 |

The storage-only costs below exclude read and write logic.

| Configuration | Bits | Raw cell area, flops (dfxtp_1) | Raw cell area, latches (dlxtp_1) |
|---|---|---|---|
| RF within target array (32 GPR + 4 CSR slots, 32 bits each) | 1,152 | 0.0231 mm² | 0.0173 mm² |
| 128 B (too small for RF plus firmware) | 1,024 | 0.021 mm² | 0.015 mm² |
| **256 B (target)** | 2,048 | 0.041 mm² | **0.031 mm²** |
| 512 B | 4,096 | 0.082 mm² | 0.062 mm² |
| 1 KB (draft stretch) | 8,192 | **0.164 mm²** | 0.123 mm² |

**Read and write paths for 256 × 8.** The read port selects one byte.
Each of its eight 256:1 bit selectors takes 64 + 16 + 4 + 1 four-input
muxes, for 680 `mux4_1` cells in total. On a byte write, the other 255 bytes must retain their values.
With plain D flops, 2,048 feedback muxes add 23,062 µm² just for this
write selection. An enable flop integrates that choice. A latch holds
its value when its byte enable is inactive. A fourth mapping clocks
eight plain flops through one integrated clock gate per byte.

| Term | Example mapping | Area (µm²) |
|---|---|---:|
| Read select | 680 × `mux4_1` (26.2752) | 17,867 |
| Byte write enables | 8 address inverters (3.7536), 32 × `and4_1` (8.7584) to predecode both nibbles, 256 × `and3_1` (6.2560) to combine high, low and write strobe | 1,912 |
| Plain flops with write select | 2,048 × (`dfxtp_1` at 20.0192 + `mux2_1` at 11.2608) | 64,061 |
| Enable flops | 2,048 × `edfxtp_1` (30.0288) | 61,499 |
| Byte-gated flops | 2,048 × `dfxtp_1` (20.0192) + 256 × `dlclkp_1` (17.5168) | 45,484 |
| Latches | 2,048 × `dlxtp_1` (15.0144), one shared enable per byte | 30,749 |

Cell areas come from the TT Liberty file at the open_pdks pin above,
rechecked 2026-12-03. The decode counts describe one implementation.
Synthesis may factor the logic differently. The latch estimate assumes a
stable address and data during the write phase. Clock-phase generation,
enable buffering and verification of glitch-free latch writes are extra.

| 256 B mapping | RAM with read/write logic (µm²) | RAM + configured SERV (µm²) | Occupancy required by subtotal alone in 100,000 µm² | Cell headroom at 70% occupancy (µm²) |
|---|---:|---:|---:|---:|
| Plain flops + hold muxes | 83,840 | 93,058 | 93.06% | −23,058 |
| Enable flops | 81,278 | 90,496 | 90.50% | −20,496 |
| Byte-gated flops | 65,263 | 74,481 | 74.48% | −4,481 |
| Latches | 50,528 | 59,746 | 59.75% | 10,254 |

The [mapped memory record](../../verification/records/memory/20261229T014122Z-6a45e0c9f9ced5267bd1f0e54209bebb1e5a9e68/README.md)
measures **49,598.82 µm²** for the latch RAM, including its read-hold and
write-phase registers, alongside the **50,528 µm²** estimate above. Including
the adapter, loader mux and address protection brings the mapped total to
**51,579.47 µm²** with 32 registers or **51,574.46 µm²** with 36. Routed
area and ten-corner latch timing remain open.

The core column is the **mapped** pinned Servile top (`width 1`,
`rf_width 8`, C and MDU off), not the 2.1 kGE figure from another process:
Yosys 0.67+post (`b8e7da6f`) with `synth -flatten -noabc`, `dfflibmap` and
`abc` against the TT Liberty (SHA-256 `8e78e144…7135`) gives
**8,087.76 µm²** with `WITH_CSR=0` (740 cells) and **9,217.59 µm²** with
`WITH_CSR=1` (881 cells). Count convention: 740 and 881 are Yosys `stat` cell totals, which include 13 and 14 `$scopeinfo` entries; the mapped library instances are 727 and 867. The table uses the CSR-on figure because the
timer interrupt and trap handling of record 0001 require it. The script
is in decision 0006 item 2. Both cell areas exclude the RF, which lives
in the RAM, and any routing, buffering or timing repair.

The last column budgets non-spacer cells at 0.70 × 100,000 = 70,000 µm²
in the largest allowed padless bbox. Row 13 permits higher occupancy.
At 70%, the latch array plus configured core and the illustrative
3,810 µm² ring (0005) use 63,556 µm² and leave **6,444 µm²**
(70,000 − 50,528.46 − 3,809.90 − 9,217.59). The byte-gated flop
subtotal plus the same ring already exceeds 70,000 µm² by about
8,291 µm² before any peripheral.

The blocks not yet costed are estimated below by hand from Liberty cell
areas (`dfxtp_1` 20.02, `edfxtp_1` 30.03, `ha_1` 12.51, `xor2_1` 8.76
µm²) at the register widths of record 0004, with no synthesis. They are
placeholders, uncertain by perhaps ±50%, to be replaced by mapped results.

| Block | Basis | Estimate (µm²) |
|---|---|---:|
| Timer | 32 counter flops and increment, 32 enable flops for COMPARE, 32-bit signed compare | 2,700 |
| UART | 16-bit DIVISOR and bit counter, RX and TX shift/state, synchronizer, data and status | 3,000 |
| GPIO and pin mux | 4 output/direction/pull bits, input synchronizers, PINMUX | 600 |
| Boot loader logic | SPI sequencing and handoff state | 1,000 |
| Bus decode, read register, RF adapter | peripheral select, 8-bit hold register, byte-lane control | 600 |
| Reset and clock/enable buffers | | 500 |
| **Total** | | **8,400** |

With the latch array, 59,746 + 3,810 + 8,400 = 71,956 µm², so the design
needs about **72% non-spacer occupancy** of the 100,000 µm² footprint
(67.8–76.2% across the ±50% range). The 70% headroom of 6,444 µm² does
not cover the estimate by about 1,950 µm². Whether a complete design
routes and closes timing at that density is an implementation check;
this record does not claim that it does. The ring and the 8,400 µm²
total are not measurements.

For the dropped 512 B latch proposal, eight
512:1 read selectors take 1,360 four-input muxes and eight two-input
muxes. Storage, read select and minimal SERV already total 0.1052 mm²
before write decode or peripherals.

The AREA row budget is ≤ 0.10 mm² (draft row, kept). A 1 KB flop array alone
is 0.164 mm² of raw cells — more than the whole budget — so the draft's
1 KB stretch is arithmetically unreachable and is dropped rather than
carried as a dead row.

## Decision

1. **One 256 × 8 single-port latch array.** Configure upstream `servile`
   with `width=1`, `rf_width=8` and `reset_pc=0`. Select `with_csr=0`
   for the ratified ISA configuration (row 2, fallback `none`). Select
   `with_csr=1` only to evaluate the proposed, deferred CSR/trap
   configuration; it is not ratified.
   It exposes the RF port of `serv_rf_ram_if` and the arbitrated instruction/data
   bus. Connect both to `servile_rf_mem_if` with `depth=256` and set
   `rf_regs` to the Servile register count (36 with CSRs, 32 without).
   On an enabled read, register the addressed byte. On writes and idle
   cycles, hold the last read byte. The adapter can stall partway through
   a word fetch for an RF write and still needs the previously read byte.
   This read hold is deliberate. The upstream `serv_rf_ram.v` drives X
   on a disabled read, and the `serving.v` SRAM instance omits its read
   enable connection (pinned sources below).
   With CSRs enabled, test consecutive CSR instructions that stall a fetch.
   In both configurations, stall a bus access with a GPR write, assert mutually
   exclusive read/write enables, and check for one array in synthesis. The
   boot mux owns the write port while the core is held in reset.
2. **Physical address allocation.** Servile sets `regs = 32 + 4 × with_csr`.
   Each register occupies four bytes, including the slot for x0. The adapter
   zero-extends the RF byte index to eight bits and complements it. With CSRs,
   indices 0–143 map from `0xFF` down to `0x70`. Without CSRs, indices
   0–127 map from `0xFF` down to `0x80`. CPU bus addresses are little-endian.

   | Physical bytes | `WITH_CSR=1` | `WITH_CSR=0` |
   |---|---|---|
   | `0x00–0x6F` | 112 B firmware | Same 112 B firmware window |
   | `0x70–0x7F` | Four private CSR slots | Reserved. No RF index reaches these bytes. |
   | `0x80–0xFF` | 32 private GPR slots | Same 32 slots |

   Code, constants, data, BSS and stack must fit together in that window.
   The initial stack top may be 0x70 (exclusive) in both builds. The
   loaders write only the firmware window. The wrapper decodes the full
   CPU address before passing it to the adapter. CPU accesses outside that
   window and the implemented peripherals in `0x4000_0000–0x4000_0FFF`
   acknowledge with zero on reads and discard writes. In both builds, test
   the last firmware byte, accesses at `0x70`, `0x7F`, `0x80` and `0xFF`,
   and high-address aliases. Check that protected accesses cannot enable a
   RAM write or alter RF state. Reset starts the PC at zero. Firmware
   initializes the registers it uses and, with CSRs enabled, its trap state.
   The loader need not clear the RF. Reads of x0 return zero.
3. **Mapping choice.** Target latches. Of the four subtotals, only the
   latch mapping leaves room for other cells at 70% occupancy. Flops
   remain an unverified candidate. Qualifying a fallback requires the
   same 256 B, port timing and software map, plus full-MCU timing closure
   and a signed-off route passing rows 12 and 13. A 128 B array leaves
   no firmware space even in the 32-slot configuration.

   **Latch timing.** At each of the ten Liberty views in 0006, read the
   routed netlist, parasitics and write-phase clock constraints into STA.
   Propagate the write pulse to the physical `dlxtp_1/GATE` pins. Archive
   setup and hold path reports for each latch D pin
   (`report_checks -to $d_pin -path_delay max` and
   `report_checks -to $d_pin -path_delay min`). For each gate net use
   `report_check_types -net $gate_net -min_pulse_width -verbose -max_count $n`,
   setting the report limit high enough to list every modeled check.
   Record endpoint coverage and worst slack for each check. Require coverage
   of every storage latch and nonnegative slack on the Liberty `setup_falling`
   and `hold_falling` checks at gate closure and the modeled
   `min_pulse_width` check on GATE. Missing or unconstrained checks fail.

   **Unselected-byte retention.** Run the post-route gate-level memory
   test with corner delays back-annotated. Fill the array with `0x55`,
   then write `0xAA` so a stray write changes the victim byte. Issue
   back-to-back writes with different data while changing
   multiple address bits (including `0x7F` to `0x80` and back on the
   physical array port). Vary legal address/data arrival near the write
   phase boundaries. Trace the physical byte enables on every transition
   and the latch D/Q values. Only the addressed byte may open during
   its write window, and every gate must stay closed between windows.
   Check the selected byte against the write data and all 255 other bytes
   against their saved contents after each write. An unintended enable
   pulse fails even if Q happens to retain its value. Archive the waveform,
   assertions and readback results with the timing reports for each corner.
4. **Capacity stretch: withdrawn.** The draft's 512 B latch build is
   dropped. Its raw cells plus read tree and the core already total
   ≈ 0.105 mm² (Context), above the 0.10 mm² target before any
   routing, so it fails the arithmetic this record used to drop the 1 KB
   stretch. A larger array needs a new record with a measurement.

The sizing and translation follow the pinned RTL, checked in both configurations on 2026-12-03.
[Servile parameters](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/servile/servile.v),
[RF size](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/rtl/serv_rf_ram.v),
[byte-address arbitration](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/servile/servile_rf_mem_if.v),
[Serving integration example](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/serving/serving.v).

In Icarus, the pinned adapter mapped all 128 legal RF byte indices in
the disabled build and all 144 in the enabled build to distinct expected
bytes. An RF write interrupted each of the four byte beats of a read at
each of the 28 firmware word addresses. All 112 stalled reads per build
returned the original word using synchronous memory that held its last
read value. Full CPU address rejection belongs to the MCU wrapper.
Latch timing and retention across ten views require its routed array.
[Adapter stimulus and results, 2026-12-04](../../verification/records/serv-component/20261204T042239Z-23af53e155146c321beddec1f67a8f03984123a7/README.md)

## Alternatives considered

- **SRAM macro** (1 KB `sky130_sram_1rw1r` or larger). Rejected with the
  measured LEF sizes: the smallest shipped macro
  (`sram_1rw1r_32_256_8_sky130`) is 0.168 mm² — 1.68× the entire AREA
  budget — and it is 4× the target capacity. The sibling repo's
  macro-based SoC can afford this because its budget is 3.8 mm²; this
  block's is 0.10 mm².
- **Split RF (own array) + 256 B main RAM.** Rejected: adds ≈ 0.0231 mm² of
  storage flops to gain 144 B of firmware capacity. The shared adapter
  allows one physical array to serve both ports.
- **512 B stretch.** Dropped with the read-tree arithmetic above.
- **1 KB stretch.** Dropped with the arithmetic above (0.164 mm² raw flops
  > 0.10 mm² budget).

## Consequences

- Program + data budget is **112 B** — this, not the RAM row alone, is the
  binding software constraint, and it feeds record 0003 (boot) and 0007
  (production-map execution check).
- Register accesses take memory cycles (bit-serial RF through the shared
  array). Measure service latency on the workloads in 0004 and 0007.
- The array is generated RTL and verified by the cocotb memory testbench;
  its measured area lands in the flow reports that record 0006 consumes.

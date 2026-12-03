# 0002 — Memory: 256 B single-port standard-cell RAM, register file included

- **Status**: proposed — flips to `RATIFIED` in this PR after the two
  independent reviews (engineering and market) required by the repo
  instructions.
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
its value when its byte enable is inactive. The three mappings below are alternatives.

| Term | Example mapping | Area (µm²) |
|---|---|---:|
| Read select | 680 × `mux4_1` (26.2752) | 17,867 |
| Byte write enables | 8 address inverters (3.7536), 32 × `and4_1` (8.7584) to predecode both nibbles, 256 × `and3_1` (6.2560) to combine high, low and write strobe | 1,912 |
| Plain flops with write select | 2,048 × (`dfxtp_1` at 20.0192 + `mux2_1` at 11.2608) | 64,061 |
| Enable flops | 2,048 × `edfxtp_1` (30.0288) | 61,499 |
| Latches | 2,048 × `dlxtp_1` (15.0144), one shared enable per byte | 30,749 |

Cell areas come from the TT Liberty file at the open_pdks pin above,
rechecked 2026-12-03. The decode counts describe one implementation.
Synthesis may factor the logic differently. The latch estimate assumes a
stable address and data during the write phase. Clock-phase generation,
enable buffering and verification of glitch-free latch writes are extra.

| 256 B mapping | Storage, read select and write path | Plus indicative 7,883 µm² SERV core (0006) | Remaining from 100,000 µm² |
|---|---:|---:|---:|
| Plain flops + hold muxes | 83,840 µm² | 91,723 µm² | 8,277 µm² |
| Enable flops | 81,278 µm² | 89,161 µm² | 10,839 µm² |
| Latches | 50,528 µm² | 58,411 µm² | 41,589 µm² |

The remainder must cover the difference between minimal SERV and the
configured core, the RF/bus adapter, read register, boot logic, timer,
UART, GPIO, reset, oscillator and inserted cells. Whitespace and routed
geometry also consume footprint. Only a signed-off layout can establish
whether the full MCU fits. For the dropped 512 B latch proposal, eight
512:1 read selectors take 1,360 four-input muxes and eight two-input
muxes. Storage, read select and minimal SERV already total 0.1052 mm²
before write decode or peripherals.

The AREA row budget is ≤ 0.10 mm² (draft row, kept). A 1 KB flop array alone
is 0.164 mm² of raw cells — more than the whole budget — so the draft's
1 KB stretch is arithmetically unreachable and is dropped rather than
carried as a dead row.

## Decision

1. **One 256 × 8 single-port latch array.** Configure upstream `servile`
   with `width=1`, `rf_width=8` and `reset_pc=0`. Select `with_csr=1`
   for the target and `with_csr=0` for the ISA fallback.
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
3. **Mapping choice.** The latch subtotal leaves about 41,589 µm² for the
   omitted logic and placement, versus 8,277–10,839 µm² with flops. Use
   latches as the target on that evidence. Verify glitch-free byte enables
   and address/data setup and hold through latch closure at each corner.
   A flop implementation is a fallback only if the same capacity, port
   timing, software map and both measured area limits hold. A 128 B array
   leaves no firmware space even in the 32-slot configuration.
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

## Alternatives considered

- **SRAM macro** (1 KB `sky130_sram_1rw1r` or larger). Rejected with the
  measured LEF sizes: the smallest shipped macro
  (`sram_1rw1r_32_256_8_sky130`) is 0.168 mm² — 1.68× the entire AREA
  budget — and it is 4× the target capacity. The sibling repo's
  macro-based SoC can afford this because its budget is 3.8 mm²; this
  block's is 0.10 mm².
- **Split RF (own array) + 256 B main RAM.** Rejected: adds ≈ 0.0231 mm² of
  storage flops to gain 144 B of firmware capacity. The shared adapter
  allows one physical array to serve both ports within the area budget.
- **512 B stretch.** Dropped with the read-tree arithmetic above.
- **1 KB stretch.** Dropped with the arithmetic above (0.164 mm² raw flops
  > 0.10 mm² budget).

## Consequences

- Program + data budget is **112 B** — this, not the RAM row alone, is the
  binding software constraint, and it feeds record 0003 (boot) and 0007
  (production-map execution check).
- Register accesses take memory cycles (bit-serial RF through the shared
  array), deepening SERV's already-large cycle counts; accepted, since the
  block's performance contract is "control tasks at ≥ 16 MHz", not MIPS.
- The array is generated RTL and verified by the cocotb memory testbench;
  its measured area lands in the flow reports that record 0006 consumes.

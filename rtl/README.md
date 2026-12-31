# RTL

Verilog sources for the SERV core wrapper, shared firmware and register
memory, reset and boot loaders, and peripherals.

## MCU top

`tiny_mcu` connects the ring oscillator, `boot_top`, `tiny_mcu_core`,
`mcu_memory` (`RF_REGS=32`) and `tiny_periph` on one clock. `core_rst` from
the boot block holds the core and peripherals in reset and gives the loader
the RAM. Pins 3 to 6 are `pad_in`, `pad_out` and `pad_oe`; pad cells are not
instantiated. The peripherals resolve PINMUX, so the boot pin mux's two
function selects are tied off.

`make -C verification mcu` boots firmware through both load paths in RTL
simulation, with a deterministic clock standing in for `ring_oscillator`.
It shows the load, handoff, memory protection and GPIO / UART TX behavior
([details](../verification/README.md#integrated-mcu),
[records](../verification/records/mcu/)). It makes no timing, electrical or
area claim. Still open: the package-pin clock switching of decision 0005
(PINMUX bit 1 only forces GPIO0 to input), architectural signoff of the
integrated MCU and physical implementation.

## SERV core

`tiny_mcu_core` wraps unmodified upstream `servile`, which instantiates
`serv_top`. The wrapper fixes a one-bit datapath, disables CSRs, C and MDU,
ties the timer interrupt low and uses the upstream reset PC of zero. The
instruction/data memory bus, extension bus and 8-bit RF port are exposed.
Each 7-bit RF address selects one of the 128 GPR bytes. The simulation bench
provides private RF storage with upstream `serv_rf_ram`. The memory wrapper
below connects the same ports to the shared latch array.
[Core decision](../spec/decisions/0001-core.md)

Run `make -C verification core-pin` to fetch and check
`olofk/serv@f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8` in the ignored
`verification/sim_build/serv/` directory. Each build verifies the checkout's
commit and clean status. [serv.sha256](serv.sha256) lists the Verilog files
from the upstream SERV and Servile core filesets and the upstream licence.
A changed checkout fails in place and reports the affected paths.
[Verification commands](../verification/README.md#serv-wrapper)

### Upstream notices

The checkout preserves the ISC licence in `LICENSE` (Copyright 2019, Olof
Kindgren) and all source headers. Servile and its adapter carry Apache-2.0
SPDX notices. See the individual files at the pinned revision.
[Upstream licence](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/LICENSE)

## Shared firmware and register memory

`mcu_memory` connects Servile's memory Wishbone port and 8-bit RF port to
one 256 × 8 latch array. Set `RF_REGS=32` for the ratified core or `36` for
the CSR evaluation. Both memory targets use `core-pin` to verify the upstream
`servile/servile_rf_mem_if.v` adapter.

The CPU and loader share the 112-byte firmware window at `0x00–0x6F`.
The wrapper checks the full CPU byte address before passing word address
bits to the adapter. Addresses outside the window on this port acknowledge
with zero and discard writes. Servile has a separate extension bus for
peripherals. RF byte index zero maps to physical byte `0xFF`, and subsequent
indices count down. The adapter masks x0 reads.

While `i_rst` holds the core in reset, the loader supplies `i_boot_addr`,
`i_boot_data` and `i_boot_we` before each rising edge. Reset release returns
the port to Servile. Firmware initializes the registers it uses.

`latch_ram` captures a write request on the rising edge. Its address decoder
settles during the high phase. Each row qualifies its select locally with
the low clock phase, and its eight latches share that gate. A falling-edge
register drives write data through the low phase and the following gate
closure. The next rising edge can read the written byte. An enabled read
updates the output register. Idle cycles and writes hold its value.

See [decision 0002](../spec/decisions/0002-memory.md) and the
[memory verification commands](../verification/README.md#shared-memory).

## `boot/`: reset sequence and boot loaders

Implements the proposed (not ratified) decisions 0003 and 0005. `clk` is the
ROSC; `boot_top` is the block to integrate.

| File | Holds |
| --- | --- |
| `reset_sync.v` | asynchronous assert, two-flop release |
| `boot_loader.v` | strap sample on edge 256, SPI `05h`/`03h` copy (SCLK = clk/2), UART training and load (8 to 4095 clocks per bit), handoff |
| `boot_pin_mux.v` | pins 3 to 6 between the loader and GPIO / UART TX |
| `boot_top.v` | the three above; RAM write port and `core_rst` |

Integration contract:

* `loader_owns_ram` / `core_rst` are high until handoff. Gate RF writes and
  instruction fetches with them.
* `mem_addr`/`mem_wdata` are stable while `mem_we` is high; the write is on the
  rising edge ending that cycle.
* The GPIO OUT, OE and PINMUX registers live outside this block. Clear them
  while `core_rst` is high, so enables and function selects start clear.
* `PINMUX` bit 1 only forces GPIO0 to input here; the external clock mux is
  not part of this block.

Bench: `make -C verification boot`.

## Peripherals

| File | Holds |
| --- | --- |
| `tiny_periph.v` | the peripheral bus port: address decode, acknowledge, read mux |
| `periph_timer.v` | COUNT, COMPARE and the timer IRQ |
| `periph_uart.v` | polled 8N1 UART |
| `periph_gpio.v` | four GPIOs and the pin mux |

The register map is
[decision 0004](../spec/decisions/0004-peripherals.md) (still `proposed`).
Behaviour that record leaves open:

- Addresses are decoded on `adr[31:2]`; `adr[1:0]` is ignored.
- `sel` gates writes per byte lane. A DATA read consumes on any `sel`.
- A DATA write while TX is busy is dropped.
- DIVISOR 1..15 is unsupported (16 is the smallest value tested). A DATA write
  with DIVISOR zero sends a frame with 65536-clock bits.
- `rst` asserts asynchronously and must deassert synchronously. It clears
  COUNT, DIVISOR, OUT, OE, PINMUX, RX-ready and in-flight frames. COMPARE has
  no reset, so `o_timer_irq` is meaningful once software has written it.
- `gpio` bit *n* is package pin *n*+3; `i_uart_rx` is pin 7.

Tests: `make -C verification periph`.

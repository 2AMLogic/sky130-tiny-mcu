# rtl

Verilog sources.

## SERV core

`tiny_mcu_core` wraps unmodified upstream `servile`, which instantiates
`serv_top`. The wrapper fixes a one-bit datapath, disables CSRs, C and MDU,
ties the timer interrupt low and uses the upstream reset PC of zero. The
instruction/data memory bus, extension bus and 8-bit RF port are exposed.
Each 7-bit RF address selects one of the 128 GPR bytes. The simulation bench
provides private RF storage with upstream `serv_rf_ram`. Connecting these
ports to a shared 256 B memory through `servile_rf_mem_if` belongs to #89.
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

# rtl

Verilog sources.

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

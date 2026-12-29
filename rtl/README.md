# rtl

Verilog sources: the SERV core wrapper and the peripheral blocks. The two are
not yet connected.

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

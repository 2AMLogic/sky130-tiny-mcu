# rtl

Verilog sources.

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

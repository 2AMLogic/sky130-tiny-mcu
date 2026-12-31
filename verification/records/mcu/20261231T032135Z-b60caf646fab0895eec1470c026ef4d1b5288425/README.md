# Integrated MCU: boot to firmware, RTL simulation

Zero-delay RTL of `rtl/tiny_mcu.v` with the pinned SERV sources and a
deterministic 16 MHz clock in place of the ring oscillator. No timing,
electrical, ring-oscillator, architectural-test, area or ratification claim.

Replay at commit `b60caf646fab0895eec1470c026ef4d1b5288425`: `python3 -I verification/tools/record_mcu.py`, or `make -C verification mcu` and
`make -C verification mcu-negative` for the simulation alone.

## Results

| Firmware | SPI flash boot | UART boot |
|---|---|---|
| `gpio.S` (GPIO0 to GPIO3, both levels) | PASS | PASS |
| `uart.S` (0xA7 decoded on pin 5) | PASS | PASS |
| `guard.S` (rejected accesses, report 0x3C) | PASS | PASS |

Each run also checks the 112 committed RAM writes and latch contents, loader
ownership, the handoff pin state and the first fetch at address zero
(`results.xml`, `sim.log.txt`).

Negative control: byte 111 of the delivered image inverted, expected image
unchanged. All six runs report `RAM image mismatch at byte 111` and `make mcu`
exits nonzero (`negative.log.txt`, `negative-results.xml`).

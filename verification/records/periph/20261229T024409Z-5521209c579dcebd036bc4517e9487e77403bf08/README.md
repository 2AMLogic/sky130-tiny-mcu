# periph: standalone tests and mapped areas

Run at the commit in `provenance.json` with the command there.

- Tests: 13 of 13 passed (`results.xml`, `sim.log.txt`). RTL simulation of
  `rtl/tiny_periph.v` only; no gate-level or timing simulation.
- Area: `klt synthesize` on `flow/periph/synth.json`, TT 1.80 V 25 C, module
  hierarchy kept (`synthesize.json`, `yosys-stats.json`, `area.json`). Mapped
  cell area: no routing, clock tree, buffering or timing repair, and no
  optimization across block boundaries.

| Block | Mapped (µm²) | of which sequential | 0002 estimate (µm²) | Difference |
|---|---:|---:|---:|---:|
| Timer | 2,866.50 | 1,786.71 | 2,700 | +166.50 (+6 %) |
| UART | 3,582.19 | 1,866.79 | 3,000 | +582.19 (+19 %) |
| GPIO and pin mux | 588.06 | 410.39 | 600 | -11.94 (-2 %) |
| Shared: decode, acknowledge, read mux | 778.25 | | see below | |
| **Total** | **7,815.00** | **4,088.92** | | |

Each block's share of the read mux is counted in "shared", not in the block.

0002 has one 600 µm² line for "bus decode, read register, RF adapter". The
shared logic here is 778.25 µm² with no RF adapter in it, so that line is
exceeded before the adapter is built. Against 0002's 6,300 µm² for timer,
UART and GPIO the three blocks map to 7,036.75 µm²; with the shared logic the
total is 1,515 µm² higher. 0002's other entries are still estimates, so this
record does not restate its occupancy figure.

Not covered: MCU integration, firmware polling, baud qualification, clock
switching, pads.

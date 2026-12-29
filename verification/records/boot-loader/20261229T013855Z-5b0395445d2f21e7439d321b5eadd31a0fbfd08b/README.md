# Reset sequence and boot loaders: simulation and mapped area

RTL simulation (behavioral clock, flash and UART host; assumptions in
`verification/tests/boot/test_boot.py`) and synthesis only. No routed,
timing, electrical or ratification claim.

## Replay

At commit `5b0395445d2f21e7439d321b5eadd31a0fbfd08b`, with the pinned cocotb venv active:

```
make -C verification boot                      # the bench alone
python3 -I verification/tools/mutate_boot.py   # the bench fails on broken RTL
klt synthesize --format json --pdk sky130A flow/boot/synth-boot_top.json
klt synthesize --format json --pdk sky130A flow/boot/synth-boot_loader.json
klt synthesize --format json --pdk sky130A flow/boot/synth-boot_pin_mux.json
klt synthesize --format json --pdk sky130A flow/boot/synth-reset_sync.json
python3 -I verification/tools/record_boot.py   # all of the above, recorded
```

`klt` is the pinned release resolved by `scripts/setup-env.sh --klt-bin`;
PDK sky130A, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; Yosys 0.67+post (git sha1 b8e7da6f40ae8f552c116bf6c359b07c6533e159, Release, GNU /usr/bin/c++ 13.3.0); klt 0.9.2.

## Results

* Bench: see `results.xml` and `sim.log.txt` (every test passed).
* Mutants: 8/8 mutants caught (`mutants.txt`).

## Mapped SKY130 HD area (`sky130_fd_sc_hd`, `tt_025C_1v80`)

| Block | Cells | Area (um2) | of which sequential (um2) |
|---|---:|---:|---:|
| `boot_top` | 386 | 3621.0 | 1769.2 |
| `boot_loader` | 371 | 3522.1 | 1719.1 |
| `boot_pin_mux` | 15 | 85.1 | 0.0 |
| `reset_sync` | 3 | 53.8 | 50.0 |

`boot_top` is synthesized as one flattened unit, so it is not exactly the sum
of the three blocks below it. Cell counts are the `instance_count` of the
`klt synthesize` envelopes; no routing, clock tree or timing repair.

## Against the 1000 um2 estimate

Decision 0002 lists "Boot loader logic: SPI sequencing and handoff state" at
1000 um2. `boot_top` measures 3621.0 um2, and the scopes differ:

* `boot_loader` also holds the **UART loader** (12-bit bit timer and 12-bit
  measured period, training and framing checks) and the **256-edge strap
  counter**, neither of which that row names. The counters and the byte,
  bit and shift registers are shared, so there is no separate SPI-only or
  UART-only figure.
* `reset_sync` belongs to the table's "Reset and clock/enable buffers" row.
* `boot_pin_mux` belongs to its "GPIO and pin mux" row. It holds no GPIO
  registers; those are a separate block.

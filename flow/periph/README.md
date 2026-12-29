# periph

`synth.json` maps `rtl/tiny_periph.v` and its three blocks to
`sky130_fd_sc_hd` with `klt synthesize`, keeping the module hierarchy so each
block has its own area. The 62.5 ns period is the 16 MHz nominal clock
(spec row 4); it is a mapping target, not a timing result. Run it through
`python3 -I verification/tools/run_periph.py`, which also runs the tests and
records both.

# Standalone boot-clock characterization

The [physical ring](../../rtl/ring_oscillator.v) has a default of 739 HD
inverters, the example count in [decision 0005](../../spec/decisions/0005-pins.md).
Its single output is the output of an HD `buf_1` on one feedback node.
Each stage and the feedback nets carry preservation attributes. The Yosys
JSON checker follows the actual net IDs from the tap around the loop. It
requires exactly the requested number of inverters, one loop and one buffer
driving the output. The transistor deck numbers this cycle starting at the
tap, so the connection is independent of Yosys instance names.
For a different odd count, set the Verilog parameter
`STAGES` at elaboration.

## Records and candidate decision

**Candidate: 739 `inv_1` stages with the `buf_1` tap, pre-layout.** All 20
full-size corner/load runs settled. At nominal TT with the estimated wire
load the longest period is 41.754 ns, inside the proposed 62.5 ns. Five
slow-corner runs exceed 62.5 ns, where the proposed target states no limit.
[Full grid record](../records/ring-oscillator/20261229T135105Z-8800ff16724f/README.md)

The first record covers the loaded nominal ring and its even-stage control.
[Measurements and replay provenance](../records/ring-oscillator/20261229T025748Z-cd7071ae6f85/README.md)

## Replay

From the repository root, select the pinned sky130A installation described
in [setup-env.sh](../../scripts/setup-env.sh). Preparation checks the PDK
revision, synthesizes the default RTL with the HD black boxes, checks the
netlist and writes one portable ngspice deck and one batch request per case.
Use a fresh scratch directory for each run.

```sh
export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}"
work=flow/build/ring-study
python3 verification/ring/prepare.py "$work"
```

On a fleet-enabled submitter, use a klt that accepts a deck-list request
with a stated `batch.job_timeout_s`, with its configured batch submit profile
and provision script. The top-level `request.json` runs all 23 transients
concurrently in one fleet job, bounded at 3,480 s. The measured samples and
executing PDK stamp come back with the job.

```sh
klt sim "$work/request.json" --backend batch --wait-for-capacity 600 \
  -o "$work/output" --format json > "$work/grid.json"
python3 verification/ring/measure.py "$work"
```

A case that fails in the fleet job can be run again on its own. The reducer
takes each `rerun-*.json` report in place of a grid case that did not pass.
Give each rerun its own output directory, named like its report. The reducer
ignores retries for passing grid units. For other units, a retry that ends
without a unit result is listed against its case and fails the reduction.

```sh
case=tt_025C_1v80-nand2_1-511-wire
klt sim "$work/$case/request.json" --backend local -o "$work/rerun-$case" \
  --format json > "$work/rerun-$case.json"
```

klt does not record a git-ignored or external output directory in its report,
so the reducer looks in these named places and checks each file against the
unit's output digests. When the client reports unknown digests, keep the
worker's `unit.json` with the attempt's files so the reducer can match the
execution metadata and verify the digests recorded there. The reducer also
reads a `grid.json` written by `klt sim --batch-set` (one report per case).

For a debug run at the loaded nominal operating point, use the odd ring and
its matched even control in a fresh scratch directory prepared as above.

```sh
klt sim "$work/tt_025C_1v80-inv_1-739-wire/request.json" --backend local \
  -o "$work/output" --format json > "$work/nominal.json"
klt sim "$work/tt_025C_1v80-inv_1-740-wire/request.json" --backend local \
  -o "$work/output" --format json > "$work/control.json"
python3 verification/ring/measure.py "$work" --debug-pair
```

This example synthesizes and checks a 511-stage instance.

```sh
hd="$PDK_ROOT/sky130A/libs.ref/sky130_fd_sc_hd"
yosys -Q -q -p "read_verilog -lib \"$hd/verilog/sky130_fd_sc_hd__blackbox.v\";
  read_verilog -sv rtl/ring_oscillator.v; chparam -set STAGES 511 ring_oscillator;
  synth -top ring_oscillator; write_json \"$work/511.json\""
python3 -I verification/ring/check_netlist.py "$work/511.json" 511
```

## Circuits and conditions

All transistor circuits use the pinned `sky130_fd_sc_hd.spice` subcircuits.
Ground and NMOS body pins connect to ground, PMOS bodies to the ramped VDD.
Each stage drives the next MOS gate. The tapped stage also drives the buffer
input. The buffer has a constant 4.604 fF output load, equivalent to two
nominal 2.302 fF inverter inputs from 0005. These loads apply in both wire
cases.

The estimated wire contributes 0.424 fF to ground per stage, including the
tap node. This assumes 5 µm of minimum-width met1 per connection. The nominal
HD tech LEF (`techlef/sky130_fd_sc_hd__nom.tlef`, layer `met1`) gives a
0.14 µm width, 25.7784e−6 pF/µm² area capacitance and 40.567e−6 pF/µm edge
capacitance. Counting the two long edges gives
`5 × (0.14 × 25.7784e−6 + 2 × 40.567e−6) × 1000 ≈ 0.424 fF`.
The zero-wire case omits that capacitor. The approximation covers a short
local connection and omits wire resistance, coupling and route extraction.

For each of the following views, the 739-stage ring runs once at each
wire load. The named sections of `libs.tech/ngspice/sky130.lib.spice` set
both process variation and mismatch switches to zero.

| HD timing view | SPICE section | VDD (V) | Temperature (°C) |
| --- | --- | ---: | ---: |
| tt_025C_1v80 | tt | 1.80 | 25 |
| tt_100C_1v80 | tt | 1.80 | 100 |
| ss_n40C_1v60 | ss | 1.60 | −40 |
| ss_n40C_1v76 | ss | 1.76 | −40 |
| ss_100C_1v60 | ss | 1.60 | 100 |
| ff_n40C_1v65 | ff | 1.65 | −40 |
| ff_n40C_1v76 | ff | 1.76 | −40 |
| ff_n40C_1v95 | ff | 1.95 | −40 |
| ff_100C_1v65 | ff | 1.65 | 100 |
| ff_100C_1v95 | ff | 1.95 | 100 |

Three additional nominal loaded runs use the same ramp and measurement
windows. A 511-inverter ring isolates the stage-count change. A 511-stage
`nand2_1` ring uses A as the signal input with B tied to VDD, putting two
NMOS devices in its discharge path. The 740-inverter even control must stay
within 10% of one rail with zero crossings in the observation window.

Cell areas come from the installed nominal TT Liberty file. The 739-stage
inverter trial uses 2,773.9104 µm² in the ring and 3.7536 µm² in the buffer,
or **2,777.6640 µm²** total. Both 511-stage trials use 1,921.8432 µm²
including the buffer. Decision 0005's unloaded 1,015-inverter baseline is
3,809.90 µm² for the inverters alone. All figures here are sums of library
cell areas.

## Startup and measurement

VDD starts at 0 V and ramps linearly to its corner voltage at 2 ns. A
testbench switch holds the tapped feedback node low through the ramp so a
single phase can propagate around the chain. Its control falls from 1 V to
0 V over 63.99–64 ns. The 0.5 V switch threshold releases the node at
63.995 ns (5 Ω on, 1 PΩ off). The DUT then runs freely. Reported startup is
conditional on this stimulus.

The startup time is measured from the beginning of the ramp to the first
rising VDD/2 crossing at or after 64 ns that begins a complete 90%-high,
10%-low cycle. The deadline for that crossing is 120 ns. The steady-state
observation window is 120–360 ns. At the buffered tap, the reducer linearly
interpolates successive crossings at half the final supply. It records
the shortest and longest complete rise-to-rise periods, high pulses and
low pulses contained in the window. A settled clock has at least two
complete periods, reaches 90%/10% in every complete pulse and has at most
2% spread (max/min ≤ 1.02) in each of those three durations. The partial
high or low pulse at each window boundary may be short, but no longer than
1.02 times the shortest complete pulse of the same level, so a clock that
stops or restarts inside the window does not settle. The transient
uses a maximum time step of 10 ps. Each simulation has a 3,400 s wall timeout.

`edges.csv` gives the crossing directions, times and preceding lobe extrema.
`results.json` gives the per-case measurements, stage and tap areas, PDK
revision, deck identity, simulator version and status. A missing or failed
unit, partial trace, startup timeout or unsettled waveform is reported
explicitly. Only nominal TT has the proposed 62.5 ns limit. Candidate
selection requires the full loaded and zero-wire corner evidence. The
subsequent routed and statistical measurements belong to decisions 0005
and [0006](../../spec/decisions/0006-size-claim.md).

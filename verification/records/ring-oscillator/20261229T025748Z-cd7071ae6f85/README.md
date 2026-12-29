# Loaded nominal ring and even-stage control

The 739-stage inverter ring reached a longest settled period of **41.7540 ns**
(23.95 MHz) at TT, 25 °C, 1.80 V. This meets the proposed 62.5 ns limit at
this pre-layout load point. The matched 740-stage control stayed low with
zero crossings in all 24,003 samples of its observation window.

| Buffered output | 739 inverters + buffer | 740 inverters + buffer |
| --- | ---: | ---: |
| First qualifying rise, measured from rail-ramp start | 64.1067 ns | No oscillation |
| VDD/2 crossings in 120–360 ns | 12 | 0 |
| Complete rising periods | 5 | 0 |
| Shortest / longest period | 41.7521 / 41.7540 ns | — |
| Shortest / longest high pulse | 20.8548 / 20.8555 ns | — |
| Shortest / longest low pulse | 20.8972 / 20.8986 ns | — |
| Summed cell area, including 3.7536 µm² tap buffer | 2,777.6640 µm² | 2,781.4176 µm² |

Both decks use the `tt` device section with variation disabled, 0.424 fF
estimated wire per stage, the intrinsic cell and buffer loads, and 4.604 fF
at the buffer output. The rail ramps over 0–2 ns. A single testbench clamp
releases the tap node at 63.995 ns. The first qualifying rise follows about
0.112 ns later. The control's buffered output remained below 2.58 nV
throughout the observation window. Decision 0005's 3,809.90 µm² baseline
counts 1,015 inverters alone.

These two simulations cover one voltage, temperature, process section and
wire estimate. Selection remains open pending the other 19 full-size
corner/load runs and the two 511-stage timing comparisons. The normalized
pulse, period and startup definitions and the complete grid replay are in the
[bench procedure](../../../ring/README.md).

[Provenance](provenance.json) identifies the deck-generating commit, the
reduction commit, the executing PDK, tool versions and replay commands. At
the reduction commit, preparation reproduces the same deck bytes. The
[measured edges](edges.csv) include the startup interval and the extremum
preceding each crossing. The [per-case results](results.json) carry the deck
hashes and window extrema. The [even-stage waveform](even-tap.dat.gz) is
the compressed native trace in seconds and volts, including the rail ramp.

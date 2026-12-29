# Full ring grid and candidate decision

**Candidate: 739 `inv_1` stages with a `buf_1` tap.** It started and settled
in all 20 full-size runs. Its longest settled period at nominal TT with the
estimated wire load is **41.754 ns**, inside the proposed
62.5 ns limit. This is a pre-layout selection under the conditions in the
[bench procedure](../../../ring/README.md). It does not ratify target row 4.

All runs have process variation and mismatch disabled. This record
supplements the [first record](../20261229T025748Z-cd7071ae6f85/README.md)
and repeats its two cases with the tightened reducer. Each of the 23 cases
has a result here.

## Full-size 739-stage ring

Times are in ns. Each pair is shortest / longest. Startup is measured from
the start of the rail ramp and depends on the clamp released at 63.995 ns.

| View | Wire fF/stage | Startup | Period | High pulse | Low pulse |
| --- | ---: | ---: | ---: | ---: | ---: |
| tt_025C_1v80 | 0 | 64.103 | 36.970 / 36.970 | 18.460 / 18.460 | 18.510 / 18.510 |
| tt_025C_1v80 | 0.424 | 64.107 | 41.752 / 41.754 | 20.855 / 20.855 | 20.897 / 20.899 |
| tt_100C_1v80 | 0 | 64.101 | 36.970 / 36.970 | 18.466 / 18.466 | 18.504 / 18.504 |
| tt_100C_1v80 | 0.424 | 64.104 | 41.740 / 41.740 | 20.854 / 20.854 | 20.886 / 20.886 |
| ss_n40C_1v60 | 0 | 64.256 | 79.923 / 79.923 * | 39.889 / 39.889 | 40.034 / 40.034 |
| ss_n40C_1v60 | 0.424 | 64.266 | 91.423 / 91.424 * | 45.636 / 45.637 | 45.787 / 45.787 |
| ss_n40C_1v76 | 0 | 64.182 | 59.160 / 59.160 | 29.533 / 29.533 | 29.627 / 29.627 |
| ss_n40C_1v76 | 0.424 | 64.189 | 67.575 / 67.575 * | 33.738 / 33.738 | 33.837 / 33.838 |
| ss_100C_1v60 | 0 | 64.196 | 71.514 / 71.514 * | 35.725 / 35.725 | 35.789 / 35.789 |
| ss_100C_1v60 | 0.424 | 64.203 | 81.138 / 81.138 * | 40.536 / 40.536 | 40.601 / 40.601 |
| ff_n40C_1v65 | 0 | 64.095 | 31.680 / 31.680 | 15.813 / 15.813 | 15.867 / 15.867 |
| ff_n40C_1v65 | 0.424 | 64.099 | 36.680 / 36.680 | 18.314 / 18.314 | 18.366 / 18.366 |
| ff_n40C_1v76 | 0 | 64.083 | 28.253 / 28.257 | 14.106 / 14.108 | 14.147 / 14.149 |
| ff_n40C_1v76 | 0.424 | 64.085 | 31.950 / 31.951 | 15.954 / 15.955 | 15.996 / 15.997 |
| ff_n40C_1v95 | 0 | 64.067 | 23.744 / 23.747 | 11.856 / 11.858 | 11.888 / 11.889 |
| ff_n40C_1v95 | 0.424 | 64.070 | 27.106 / 27.107 | 13.536 / 13.538 | 13.569 / 13.570 |
| ff_100C_1v65 | 0 | 64.082 | 30.083 / 30.085 | 15.027 / 15.029 | 15.056 / 15.057 |
| ff_100C_1v65 | 0.424 | 64.085 | 34.215 / 34.216 | 17.093 / 17.094 | 17.122 / 17.122 |
| ff_100C_1v95 | 0 | 64.064 | 24.425 / 24.426 | 12.203 / 12.204 | 12.222 / 12.223 |
| ff_100C_1v95 | 0.424 | 64.066 | 27.572 / 27.573 | 13.777 / 13.777 | 13.795 / 13.796 |

\* Longer than 62.5 ns. The proposed target states that limit at nominal TT
only, so these five runs are recorded as observations. The slowest,
91.424 ns at ss, −40 °C, 1.60 V, is 10.94 MHz. A limit of 62.5 ns
across these views would not be met by this candidate. The shortest period in
the grid is 23.744 ns at ff, −40 °C, 1.95 V with no wire load.

## Comparison at nominal TT with wire load

| Ring | Longest period (ns) | Frequency (MHz) | Ring area (µm²) | Tap area (µm²) | Total (µm²) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 739 `inv_1` (candidate) | 41.754 | 23.95 | 2,773.9104 | 3.7536 | 2,777.6640 |
| 511 `inv_1` | 28.879 | 34.63 | 1,918.0896 | 3.7536 | 1,921.8432 |
| 511 `nand2_1` | 37.037 | 27.00 | 1,918.0896 | 3.7536 | 1,921.8432 |

At 511 stages the `nand2_1` ring's period is 1.282 times the `inv_1`
ring's. The two cells have the same HD area. Period per total cell area for
the 511-stage `nand2_1` ring is 1.282 times that of the 739-stage
candidate. The `nand2_1` ring was screened at one operating point only, with
no corner runs, so it is not selected. Areas are sums of library cell areas,
beside decision 0005's 3,809.90 µm² for 1,015 unloaded inverters alone.

## Even-stage control

The 740-stage ring had 0 crossings in 120–360 ns, with the buffered
output between 2.57e-09 V and 2.57e-09 V.

## Execution

One Spot fleet job ran the 23 decks. 22 passed. The 511-stage `nand2_1` deck
ended with ngspice exit code −9 after 54.19 s; the report gives no cause. That
unchanged deck was run again on its own locally and passed. A second rerun on the
fleet (job `klt-sim-15f514be4f11`) also passed and returned a byte-identical
waveform. The failed attempt and the local rerun are
listed in [provenance](provenance.json), with job and tool identities, deck
commit, replay commands and waveform hashes. [Results](results.json) carry the
deck hashes. [Edges](edges.csv) hold the measured crossings, and
[the control waveform](even-tap.dat.gz) is the compressed native trace.

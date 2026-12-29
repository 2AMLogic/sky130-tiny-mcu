# Pinned SERV wrapper on sky130

The [production wrapper](../../../../rtl/tiny_mcu_core.v) at `4e42d90` ran
all 38 RV32I programs and Fencei from riscv-arch-test 3.10.0. **All 39
signatures matched SAIL, word for word (12,632 words).** Verilator ran the
wrapper with its external 8-bit RF port connected to a private RF and 2 MiB
of simulation memory. Each ELF used its model’s upstream header and linker
script. Both models reached their halt, and the emitted sizes matched the
linked signature bounds. This run covers the ratified CSR-off base subset.
The privilege programs and the deferred CSR/trap configuration are outside
its scope.

[isa.tsv](isa.tsv) gives the count and SHA-256 per program. Each digest covers
one eight-digit hex word per line with a trailing LF.
[signatures.tsv.gz](signatures.tsv.gz) contains the matched words in order.
They also reproduce the stock SAIL words in the
[earlier component record](../../serv-component/20261204T042239Z-23af53e155146c321beddec1f67a8f03984123a7/).

The CI-sized Icarus run used 256 B of private program/data memory plus the
separate RF. The program’s store of 42 to `0x40000000` passed at 2,885 ns.
The pin test verified a clean copy, appended a comment to `rtl/serv_top.v`,
and required verification of that copy to fail and name the file.
[Check output](checks.txt)

## Synthesis

| Quantity | Result |
| --- | ---: |
| Mapped standard cells | 768 |
| Sum of Liberty cell areas | 9,253.8752 µm² |
| Unexpected latches / combinational loops / multiply driven nets | 0 / 0 / 0 |

The [klt report](synthesize.json) covers the wrapper, Servile and the SERV
logic reachable with the ratified parameters. It uses the
`sky130_fd_sc_hd__tt_025C_1v80` Liberty corner with a 62.5 ns ABC delay
target. All counted cells have library areas. RAM, RF storage, peripherals,
pads, placement and routing are excluded. Full-MCU post-layout area remains
unmeasured. The [provenance](provenance.json) records the running tools,
open_pdks revision, both upstream commits and the SAIL binary digest.

## Reproduce

From the project root at the recorded commit, with the
[wrapper verification environment](../../../README.md#serv-wrapper) active:

```sh
make -C verification core-smoke
scripts/tests/test-core-pin.sh
make -C verification core-isa
make -sC verification core-synth > verification/sim_build/synthesize.json
```

Compare `verification/sim_build/core-isa/{isa.tsv,signatures.tsv.gz}` with
the files here. The synthesis report gives the cell breakdown, library
and netlist hash. klt assigns a fresh run directory on each invocation.

# SERV component probes

Inputs for `verification/records/serv-component/`. Cold start, from an empty
scratch directory (needs network, yosys, verilator, iverilog and the riscv64
toolchain; `JOBS` caps parallelism, default 2):

```sh
cp /path/to/sky130-tiny-mcu/verification/probes/serv-component/* .
bash replay.sh /path/to/sky130-tiny-mcu \
  /path/to/sky130-tiny-mcu/verification/records/serv-component/<record>
```

`replay.sh` fetches the pinned SERV and riscv-arch-test revisions, runs every
probe, turns the raw results into `isa.tsv` and `signatures.tsv.gz` with
`export.py`, and with the second argument compares them and `service.tsv`
against the archived files, printing `REPRODUCED` on success. Commit
`cdda0d4048297d4be901eac34e3c4c2ec422de66` added the replay inputs for
the original archive.

The replay also writes `paired-service.tsv`. Each trained/fixed pair
shares the 1,600-clock host bit period, payload bytes, start phase and
drift. The firmware comes from two builds of the same `uart-train.S`.
The original `service.tsv` uses the learned divisor to pace completions,
as specified by its archived record.

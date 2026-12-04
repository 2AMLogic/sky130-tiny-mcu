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
against the archived files, printing `REPRODUCED` on success.

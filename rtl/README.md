# SERV core

`tiny_mcu_core` wraps unmodified upstream `servile`, which instantiates
`serv_top`. The wrapper fixes a one-bit datapath, disables CSRs, C and MDU,
ties the timer interrupt low and uses the upstream reset PC of zero. The
instruction/data memory bus, extension bus and 8-bit RF port are exposed.
Each 7-bit RF address selects one of the 128 GPR bytes. The simulation bench
provides private RF storage with upstream `serv_rf_ram`. Connecting these
ports to a shared 256 B memory through `servile_rf_mem_if` belongs to #89.
[Core decision](../spec/decisions/0001-core.md)

Run `make -C verification core-pin` to fetch and check
`olofk/serv@f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8` in the ignored
`verification/sim_build/serv/` directory. Each build verifies the checkout's
commit and clean status. [serv.sha256](serv.sha256) lists the Verilog files
from the upstream SERV and Servile core filesets and the upstream licence.
A changed checkout fails in place and reports the affected paths.
[Verification commands](../verification/README.md#serv-wrapper)

## Upstream notices

The checkout preserves the ISC licence in `LICENSE` (Copyright 2019, Olof
Kindgren) and all source headers. Servile and its adapter carry Apache-2.0
SPDX notices. See the individual files at the pinned revision.
[Upstream licence](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/LICENSE)

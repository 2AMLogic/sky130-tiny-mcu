# RTL

## Shared firmware and register memory

`mcu_memory` connects Servile's memory Wishbone port and 8-bit RF port to
one 256 × 8 latch array. Set `RF_REGS=32` for the ratified core or `36` for
the CSR evaluation. The wrapper uses upstream `servile/servile_rf_mem_if.v`
at SERV commit `f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8`. The memory test
runner fetches and checks that revision.

The CPU and loader share the 112-byte firmware window at `0x00–0x6F`.
The wrapper checks the full CPU byte address before passing word address
bits to the adapter. Addresses outside the window on this port acknowledge
with zero and discard writes. Servile has a separate extension bus for
peripherals. RF byte index zero maps to physical byte `0xFF`, and subsequent
indices count down. The adapter masks x0 reads.

While `i_rst` holds the core in reset, the loader supplies `i_boot_addr`,
`i_boot_data` and `i_boot_we` before each rising edge. Reset release returns
the port to Servile. Firmware initializes the registers it uses.

`latch_ram` captures a write request on the rising edge. Its address decoder
settles during the high phase. Each row qualifies its select locally with
the low clock phase, and its eight latches share that gate. A falling-edge
register drives write data through the low phase and the following gate
closure. The next rising edge can read the written byte. An enabled read
updates the output register. Idle cycles and writes hold its value.

See [decision 0002](../spec/decisions/0002-memory.md) and the
[memory verification commands](../verification/README.md#shared-memory).

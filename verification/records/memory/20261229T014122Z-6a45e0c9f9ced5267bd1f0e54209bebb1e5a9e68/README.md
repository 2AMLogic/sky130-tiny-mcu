# Shared latch memory on sky130A

Both configurations passed the RTL and mapped functional tests. The table
uses the TT Liberty cell areas at `tt_025C_1v80`. The memory subtotal is the
hierarchical area of `latch_ram` in the emitted design. The wrapper total
also includes the Servile adapter, full-address protection and loader mux.

| Mapping | RAM including read/write logic (µm²) | Complete memory wrapper (µm²) |
| --- | ---: | ---: |
| Decision 0002 hand estimate | 50,528 | — |
| 32 registers, CSRs off | 49,598.82 | 51,579.47 |
| 36 registers, CSRs on | 49,598.82 | 51,574.46 |

The estimate budgets storage, read selection and byte decoding. The mapped
RAM subtotal also covers write-phase staging, the local row gates and the
registered read output. Both netlists contain one RAM with 2,048
`sky130_fd_sc_hd__dlxtp_1` storage cells. Their 62 flip-flops hold 25 bits
of write control and data, eight read-hold bits, 28 adapter bits and the
unmapped acknowledge bit.

The retention run issued 256 writes of `0xAA`. After each, it read all
256 physical bytes and restored the target to `0x55` before the next write.
It also exercised consecutive writes across `0x7F/0x80` and changed the
external request during an accepted write. The injected decoder fault let
byte `0x00` open on a write to `0x01`. The RTL retention test exited
nonzero at that victim.

For each configuration, the wrapper tests stalled each of the four beats of
all 28 firmware word reads with an RF write. They checked the bus boundaries,
high aliases, all 16 byte-lane masks, every legal RF byte index and the
loader during reset. A separate CSR-enabled Servile run executed consecutive
`mscratch` accesses and observed five stalled fetch cycles and the expected
signature stores of 85 and 90.

The mapped simulations use the PDK functional Verilog cell models at zero
delay. These are synthesis areas. The routed area and ten-corner latch
timing and retention measurements in decision 0002 are still pending.

Replay with `make -C verification memory-mapped`. The runner writes the
individual simulator logs, XML files, synthesis statistics and mapped
Verilog under `verification/sim_build/memory/`. The [check results](checks.txt),
[synthesis report for 32 registers](synth-csr0.json),
[synthesis report for 36 registers](synth-csr1.json) and
[tool versions and input commit](provenance.json) belong to this run.

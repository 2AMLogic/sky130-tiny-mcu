# spec

The ratified targets for sky130-tiny-mcu are row 1 (Core) and the tested
RV32I instruction subset with Zifencei in row 2 (`WITH_CSR=0`). Unlike the
RISC-V standard, this build takes no trap on ECALL or EBREAK, and it truncates
misaligned accesses. Misaligned accesses and jump targets corrupt data or derail
execution rather than trap. The CSR/trap subset of row 2 and
rows 3–13 are deferred, and decision records 0002–0007 remain `proposed`.
[Ratification scope and evidence](target-spec.md#ratification-scope)

- **[target-spec.md](target-spec.md)** — the parameter table (target /
  fallback / stretch / verification per row), pin mux, memory map, and the
  no-relaxation and evidence rules.
- **[decisions/](decisions/)** — one decision record per parameter group:

  | Record | Group |
  |---|---|
  | [0001](decisions/0001-core.md) | Core (SERV by pinned reference, ISA config, interrupts, supply) |
  | [0002](decisions/0002-memory.md) | Memory (256 B single-port standard-cell RAM) |
  | [0003](decisions/0003-program-storage.md) | Program storage (SPI-flash copy-boot; mask ROM rejected) |
  | [0004](decisions/0004-peripherals.md) | Peripherals (one timer, one UART, the absent-list, register map) |
  | [0005](decisions/0005-pins.md) | Pins (8-pin assignment, internal clock, GPIO mux) |
  | [0006](decisions/0006-size-claim.md) | Size claim (what is measured, comparison set, command path) |
  | [0007](decisions/0007-compliance.md) | Compliance (riscv-arch-test 3.10.0 pinned, riscof + SAIL) |

The operator ratified this scope after independent engineering and market
review. Later changes to a ratified row require a superseding decision
record. [2026-12-06 operator ruling](https://github.com/2AMLogic/sky130-tiny-mcu/pull/6#issuecomment-7451843665)

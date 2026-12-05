# spec

Proposed specification and decision records for the sky130-tiny-mcu block.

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

After Judge approval and fresh independent engineering and market reviews
of the revised head, the operator decides ratification. Under the
operator ruling of 2026-12-05 only row 1 (Core) and the ISA base of row 2
are in scope for ratification now (see
[Ratification scope](target-spec.md#ratification-scope)); rows 3–13 and
records 0002–0007 are deferred and stay `proposed`. On approval, update
the status lines in [target-spec.md](target-spec.md) and record 0001 to
`RATIFIED` in the same PR before merge, and scope the opening description
in this index and the root README’s `Target specification (proposed)`
heading to the ratified rows. Later changes to a ratified row require a
superseding decision record.

# verification

The cocotb + Icarus harness this repo's claims are checked with, and the
append-only evidence trail they are recorded in. Verification is the product:
no claim without a testbench committed here with a cold-start command a third
party can run.

| Path | Holds |
| --- | --- |
| `Makefile`, `cocotb.mk` | the single runner entry point (cocotb + Icarus Verilog); `smoke` for the harness, `boot` for the boot block, `periph` for peripheral RTL, `mcu` for the integrated MCU, `memory` for shared memory, `flow-smoke` for the implementation flow — see also the SERV wrapper targets below |
| `tests/smoke/` | the harness smoke test (`make smoke`): a trivial counter DUT and its cocotb module, self-contained, **not** design RTL |
| `tests/boot/` | the reset and boot-loader bench (`make boot`) for `../rtl/boot/`: behavioral clock, SPI flash and UART host, RAM write-port monitor |
| `tools/record_boot.py`, `tools/mutate_boot.py`, `tools/check_results.py` | record the boot bench with the boot synthesis; show the bench fails on broken RTL; turn a cocotb results file into an exit status |
| `tests/periph/` | the standalone timer, UART and GPIO tests (`make periph`) on `../rtl/tiny_periph.v` |
| `tools/run_periph.py` | runs `make periph` and the block area synthesis (`../flow/periph/`) and writes a `records/periph/` record; needs the flow pins |
| `tests/mcu/` | the integrated boot-to-firmware bench (`make mcu`) on `../rtl/tiny_mcu.v`: CSR-free firmware sources and images, a deterministic clock in place of the ring oscillator |
| `tools/record_mcu.py` | runs `make mcu` and `make mcu-negative` and writes a `records/mcu/` record |
| `tools/lint_records.py` | linter for `records/` (stdlib only) |
| `tools/run_flow_smoke.py` | the implementation-flow runner (`make flow-smoke`): drives the six `klt` verbs request-by-request, gates on their JSON envelopes, writes the append-only `records/flow-smoke/` record |
| `tools/tests/` | good and bad record fixtures for the linter, the linter's fixture test, and the flow-smoke gate tests (`test_run_flow_smoke.py`, no PDK or EDA tools needed) |
| `records/` | append-only evidence; layout in [`records/README.md`](records/README.md) |

## Cold start

Needs `iverilog` and `cocotb` at the versions pinned in
[`../scripts/setup-env.sh`](../scripts/setup-env.sh), the one pin source;
`--check` verifies the environment against them and fails, never skips, on a
mismatch.

```
python3 -m venv .venv && .venv/bin/pip install \
    "cocotb==$(sed -n 's/^PIN_COCOTB="\([^"]*\)".*/\1/p' scripts/setup-env.sh)"
. .venv/bin/activate
scripts/setup-env.sh --check
make -C verification smoke    # fails if cocotb or iverilog is missing
```

`make smoke` runs the cocotb test on the counter DUT and writes
`records/smoke/<UTC-timestamp>-<sha>/` with `provenance.json`, the simulator
log and `results.xml`. A re-run adds a new record; it never edits an existing
one.

Adding a testbench: put it in `tests/<name>/` and add a target to the
`Makefile` that starts with the `$(CHECK_COCOTB)` / `$(CHECK_IVERILOG)` guards
and sets `TESTDIR`, `TOPLEVEL`, `MODULE`, `VERILOG_SOURCES` and `SIM_BUILD`
for [`cocotb.mk`](cocotb.mk), as `smoke` does.

## SERV wrapper

From the repository root, with the simulation environment above active:

```sh
make -C verification core-smoke
scripts/tests/test-core-pin.sh
```

`core-smoke` fetches and checks the [pinned sources](../rtl/README.md) before
Icarus compiles `tiny_mcu_core`. The seven-word program computes 42 in x31,
stores it to RAM, loads it into x2, and writes it on the extension bus. The
cocotb test checks the write address, byte enables and value within 1,000
clocks. The second command checks that changes to either `serv_top.v` or the
Servile memory adapter fail verification and name the changed file. Both run
in hosted CI.

For the full wrapper signature run on Linux x86-64, install Verilator with
`--binary --timing` support, a C++ compiler and the
`riscv64-unknown-elf-{gcc,nm,objcopy}` tools. Run:

```sh
make -C verification core-isa
```

The runner fetches riscv-arch-test 3.10.0 at the revision in decision 0007.
It compiles the same 38 I programs and Fencei for both the wrapper and the
RV32 SAIL binary in the SERV pin, with each model’s own header and linker
script. The wrapper uses the same bench as CI with 2 MiB of test memory.
Each program must halt, emit its ELF-declared word count and match SAIL word
for word. A successful run writes the per-program table and compressed
signatures under `verification/sim_build/core-isa/`. The [record](records/core/)
lists the tools used. The CSR/trap subset remains deferred.

For cell mapping, install the pinned klt, klayout, Yosys and sky130A PDK as
described below. Run `make -sC verification core-synth` to verify the source
and synthesis pins and emit the klt JSON report. The
[synthesis request](../flow/core/synth.json) maps only the wrapper hierarchy
at the HD TT corner. The testbench, memories and peripheral logic are outside
the measured boundary. Each run writes a fresh netlist under `flow/core/.klt/`.

## Shared memory

With the simulation environment active, run `make -C verification memory`.
Both memory targets run `core-pin` to fetch and verify SERV before using its
unmodified Servile adapter. Icarus exercises every physical byte, all Wishbone
lane masks, protected addresses, the loader and RF arbitration in both
register configurations. The same retention test must report the victim byte on a
deliberately broken decoder. A CSR-on Servile program checks that consecutive
CSR instructions can interrupt a fetch and still return both expected values.

With the pinned sky130A PDK, Yosys and klt installed as described below, run
`make -C verification memory-mapped`. It repeats the RTL checks, synthesizes
both register configurations from [the memory request](../flow/memory/synth.json)
and counts the storage cells in each emitted netlist. Icarus exercises the
mapped wrapper and its actual array module using the PDK functional cell
models at zero delay. The synthesis reports, test results and tool versions
are recorded under [records/memory/](records/memory/) for committed inputs.
Runs with local input changes keep their results in `sim_build/memory/`.
Routed pulse width, setup and hold across the ten corners remain for physical
verification.

## Integrated MCU

With the simulation environment active, run `make -C verification mcu`. It
fetches and checks the pinned SERV sources and boots three firmware images
through the package pins, each over SPI flash and over UART:

| Image | Checked at the pins |
| --- | --- |
| `gpio.S` | GPIO3 follows both levels of GPIO0 |
| `uart.S` | the byte 0xA7 decoded on pin 5 |
| `guard.S` | the report byte 0x3C: reads of `0x70`, `0x80`, `0x100` and two unimplemented peripheral addresses returned zero and x31 survived their writes |

Every run checks the 112 RAM writes and latch contents against the image, RAM
ownership during the load, the cleared GPIO registers and output enables at
handoff, and the first fetch at address zero. At the SPI ownership transition
the bench checks that pin 4 actively deasserted CS# and the modeled 14 ns
CIPO release interval has elapsed. Each case has a 5 ms simulation deadline.
`make -C verification mcu-negative` inverts byte 111 of the delivered image
and requires all six cases to report that mismatch. The recorder runs both
targets in a private build directory and archives their XML and logs. The
`.hex` images are committed; `tests/mcu/build.sh` rebuilds them with
`riscv64-unknown-elf` binutils and `--check` compares them.
[Records](records/mcu/)

## Cold start, implementation flow (`make flow-smoke`)

The flow target additionally needs the flow pins — the sky130A PDK at the
pinned open_pdks revision, `klt` at the pinned klayout-tools release **with
the klayout engine at the pinned version** (klayout-tools declares only a
floor on the engine, so an install that does not state the exact pin resolves
the newest `klayout` release instead; install both into the same venv:

```
.venv/bin/pip install \
    "klayout-tools==$(sed -n 's/^PIN_KLT="\([^"]*\)".*/\1/p' scripts/setup-env.sh)" \
    "klayout==$(sed -n 's/^PIN_KLAYOUT="\([^"]*\)".*/\1/p' scripts/setup-env.sh)"
```

or let `setup-env.sh` resolve it through `uvx`, which states both pins),
Yosys and OpenROAD. Two more check modes cover them:

| Command | What it verifies |
| --- | --- |
| `scripts/setup-env.sh --check` | the simulation pins only (cocotb, iverilog) — exactly what hosted CI runs on runners with no PDK/klt/Yosys/OpenROAD |
| `scripts/setup-env.sh --check-flow` | the simulation pins **plus** the PDK revision, klt version, the klayout engine the resolved klt loads (and that it is the engine klt itself was tested against — `klt version --format json`), the same engine pin restated in `layout/toolchain.json`, that the engine pin meets the declared floor, every `klt_required_commands` entry in `klt --help`, Yosys and OpenROAD; fails, never skips, on any mismatch or absence |
| `scripts/setup-env.sh --fetch-pdk` | fetches sky130A at the pinned open_pdks revision into `${PDK_ROOT:-~/.ciel}` via ciel (through `uvx`), then runs `--check-flow` |

```
. .venv/bin/activate
scripts/setup-env.sh --fetch-pdk     # cold host: PDK first
make -C verification flow-smoke      # runs --check-flow, then the flow
```

`make flow-smoke` runs synthesize, place-and-route, STA, DRC, LVS and ERC on
the smoke DUT through the request documents in [`../flow/smoke/`](../flow/smoke/)
and writes `records/flow-smoke/<UTC-timestamp>-<sha>/` with the six JSON
envelopes, the run log and a `provenance.json` whose `pdk_revision` and
`tool_versions` are probed from the installed PDK and the tools that ran.
The target fails unless every gate passes
([`../flow/README.md`](../flow/README.md) — the three power-delivery gates
included) but records the envelopes either way: a failing envelope is
evidence. This run is toolchain evidence on a smoke DUT, not design RTL; it
is not cited in any block manifest.

## What is generic, what is specific to this block

Copied by pattern from the sibling
[`2AMLogic/sky130-riscv-soc`](https://github.com/2AMLogic/sky130-riscv-soc) at
`7ab764ccf95170d91f0286152f23fd2427375e2c` (2026-11-18), then cut down; the
patterns, not the files, were taken, so no SoC/peripheral/core material was
vendored:

- the runner shape: a `Makefile` of guarded targets delegating to
  `cocotb.mk` (Icarus via cocotb's `Makefile.sim`, `SIM_BUILD` per target,
  results file under it), with `CHECK_COCOTB` as a fail-not-skip guard
- `scripts/setup-env.sh` as the single pin source, read by CI with the same
  `sed` extraction of `PIN_*`
- `tools/lint_records.py` and its good/bad fixture test, minus the sibling's
  legacy `YYYY-MM-DD` record exemption (this repo has no records predating
  the `<timestamp>-<sha>` + `provenance.json` layout)
- the `records/` layout and its `README.md` explanation
- the CI shape: same triggers (`pull_request`, `merge_group`, `push: main`),
  no path filters, per-entry merge-queue concurrency, iverilog built from
  source at the pin + venv cocotb at the pin, and the environment verified
  against both pins before anything runs

Specific to this block:

- the smoke DUT and test themselves (`tests/smoke/`), written here; they
  claim nothing about the design
- a `flow-smoke` target and `tools/run_flow_smoke.py` (issue #21), written
  here, driving `klt` request documents under `../flow/smoke/` — the
  sibling's flow requests (at `b201244`) are the pattern, but the requests,
  the gates and the runner are this repo's own
- the SERV wrapper program and RV32I/Zifencei signature runner under
  `tests/core/`
- the shared firmware and RF latch-array bench (`memory`) and its local
  sky130 gate-level simulation (`memory-mapped`)
- `pdk_revision` in smoke provenance is the explicit note
  `"n/a, no PDK used (RTL simulation only)"`; the flow-smoke provenance
  probes the real open_pdks revision from the installed PDK (the flow pins
  live in `setup-env.sh` too, verified by `--check-flow`)
- the CI job (`smoke`) adds a fail-not-skip negative step: the harness must
  fail when cocotb is missing

The standalone [boot-clock bench](ring/README.md) checks the synthesized
feedback loop and characterizes the buffered output with ngspice.

## What CI runs

`.github/workflows/ci.yml`, one `smoke` job on pull requests, merge-group
queue entries and pushes to `main`:

| Step | What it covers |
| --- | --- |
| iverilog built from source at the pin | Icarus at `PIN_IVERILOG` from `../scripts/setup-env.sh` (tag `v<major>_<minor>`); the runner image's apt package is older than the pin |
| venv + `pip install cocotb==PIN_COCOTB` | cocotb at the version pinned in `../scripts/setup-env.sh`, read from it |
| `scripts/setup-env.sh --check` | the whole environment verified against both pins before anything runs; fails, never skips, on a mismatch |
| without cocotb, `make smoke` must fail | the fail-not-skip guard, exercised against the runner's bare `python3` |
| `make -C verification smoke` | the smoke test, on a clean checkout, writing a record |
| `make -C verification boot` | the reset and boot-loader bench (simulation only, no record) |
| `make -C verification periph` | the peripheral RTL tests (no record; area synthesis stays local) |
| `make -C verification mcu`, `mcu-negative` | the integrated boot-to-firmware bench and its corrupted-byte control (no record) |
| `tests/mcu/build.sh --check` | the committed MCU firmware images match their sources |
| `make -C verification core-smoke`, `scripts/tests/test-core-pin.sh` | the checked SERV wrapper executes its program, and a changed source fails verification |
| `make -C verification memory` | RTL retention, negative control, memory/RF transactions and the CSR fetch test |
| `python3 -I verification/tools/lint_records.py` | the records tree (including the record the run just wrote) |
| `python3 -I -m unittest discover -s verification/tools/tests -v` | every `test*.py` module under `tools/tests/`, discovered rather than listed, so a new module runs without a workflow edit -- today the linter against its good/bad fixtures, the flow-smoke gate grading against its passing/negative envelope fixtures, and the SERV privilege-probe tests (no PDK or EDA tools needed) |
| `scripts/tests/test-setup-env.sh` | the three check modes of `setup-env.sh`, on a hermetic stub toolchain |

PDK-heavy legs (synthesis, P&R, DRC, LVS, ERC) stay out of hosted CI — the
runner has no PDK, klt, Yosys or OpenROAD, and bare `setup-env.sh --check`
must keep passing without them. The flow runs locally via
`make -C verification flow-smoke` and records under `records/flow-smoke/`;
CI's records-lint step covers that tree too, so a committed flow-smoke
record must pass the linter there.

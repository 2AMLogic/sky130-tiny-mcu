# 0007 — Compliance: riscv-arch-test 3.10.0 (pinned) via riscof, SAIL reference

- **Status**: proposed — **deferred from ratification** (operator ruling
  2026-12-05, PR #6). Its 39-signature `I`/`Zifencei` result is the evidence
  for the ratified row-2 ISA base; the record as a whole stays deferred. It stays `proposed` until the MCU implementation and
  routed measurements it depends on exist; a later PR then re-reviews it
  with fresh engineering and market keys. No target value changed.
- **Supersedes**: the README draft row "Compliance: passes the RISC-V
  architectural tests for the implemented base" in its version-free form.
- **Superseded by**: none.
- **Spec rows**: `spec/target-spec.md` row 10 (Compliance).

## Context

The draft says "the RISC-V architectural tests" without naming a suite or a
version, which cannot be verified. The pinned SERV tree defines the working
integration pattern (all read **2026-11-19**):

| Fact | Value | Source |
|---|---|---|
| Suite repo | https://github.com/riscv/riscv-arch-test (formerly `riscv-non-isa/riscv-arch-test`; the sibling SoC cites the old org path) | GitHub, 2026-11-19; sibling README @ `e1135913…` |
| Classic framework home | branch `old-framework-3.x`, riscof layout (`riscv-test-suite/`) | repo branch listing, 2026-11-19 |
| Suite version | **3.10.0** (CHANGELOG `[3.10.0] - 2024-11-04` is the top entry) | `CHANGELOG.md` @ `old-framework-3.x` |
| Pinned commit | **`9bceaf5c02fa1131625bc6228b834e9e884c5801`** (branch tip, 2026-02-19) | GitHub commits API, 2026-11-19 |
| `rv32i_m` suites present | `A`, `B`, `C`, `D`, `F`, `I`, `K`, `M`, `Zifencei`, `Zicond`, `Zimop`, `privilege`, `pmp`, … — **no `Zicsr` directory** | contents listing @ pin, 2026-11-19 |
| `rv32i_m/I` coverage at pin | 37 base-instruction tests + `fence` (no CSR-named tests) | `rv32i_m/I/src` listing @ pin, 2026-11-19 |
| `rv32i_m/Zifencei` | `Fencei.S` | listing @ pin, 2026-11-19 |
| `rv32i_m/privilege` | `ecall`/`ebreak`, envcfg illegal-access tests, misaligned-access traps (31 files) | listing @ pin, 2026-11-19 |
| Runner | riscof; SERV's CI runs `rv32i_m/I`, `M`, `C`, `Zifencei`, `privilege` against a SAIL-RISCV golden model (`ReferencePlugin=sail_cSim`) | olofk/serv `.github/workflows/ci.yml` + `verif/config.ini` @ pinned commit (record 0001) |
| Default-branch caveat | the repo's default branch is now `act4` (the successor "ACT" framework, different layout); the classic riscof layout lives on `old-framework-3.x` | branch listing + `act4` root listing, 2026-11-19 |
| Test-program build to copy | cocotb + Icarus harness and firmware/test-program build | 2AMLogic/sky130-riscv-soc @ **`e1135913b57ebf0cd57a7882772545fedb7291d0`** (`verification/`, `firmware/`), read 2026-11-19 |

One coverage gap must be stated rather than papered over: at the pinned
commit the classic suite has **no Zicsr (CSR-instruction) test directory** —
CSR coverage is not in `rv32i_m/I`, `Zifencei`, or `privilege`. The suite
also leans on S-mode/H-mode envcfg tests inside `privilege` that an
M-mode-only core does not implement.

## Decision

1. **Suite: riscv-arch-test, classic riscof framework**, pinned to
   **`9bceaf5c02fa1131625bc6228b834e9e884c5801`** (branch
   `old-framework-3.x`, suite version **3.10.0**). The pin is recorded in
   the verification flow when the ISA-run harness is added; the suite is
   fetched by script, not hand-copied. Issue #2's merged harness
   (PR #5) is only the cocotb/Icarus smoke counter and carries no riscof,
   SAIL or suite pin.
2. **Suites run: `rv32i_m/I`, `rv32i_m/Zifencei`, `rv32i_m/privilege`** —
   exactly the pinned SERV CI set minus `M` and `C`, which this design does
   not implement (record 0001). The DUT plugin targets `rv32i_m` with
   `WITH_CSR=1`, `COMPRESSED=0`, `MDU=0`.
3. **Runner: riscof with SAIL-RISCV as the golden model**, mirroring SERV's
   `verif/config.ini` pattern (`ReferencePlugin=sail_cSim`). The reference
   model is the prebuilt SAIL-RISCV binary that the pinned SERV CI
   extracts (`.github/workflows/ci.yml`, "Setup SAIL-RISCV Model"):
   olofk/serv commit `f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8`, path
   `verif/bin/sail-riscv.tar.gz`, SHA-256
   `ae5f008434b28660ce28dc4ec44b3711d597004e72dcdd6c0bff2ff15739d703`
   (downloaded and hashed 2026-12-03). The fetch script must check that
   digest. Using a different model is a versioned change (Consequences).
4. **Directed CSR coverage.** The pinned suite has no Zicsr directory.
   The RTL implementation issue must provide cocotb tests for `WITH_CSR=1`,
   using the address decode in `serv_decode.v`, the local CSR logic in
   `serv_csr.v` and the register-file mapping in `serv_rf_if.v` at the
   [SERV pin in decision 0001](0001-core.md).

   - Check the implemented fields of `mstatus`, `mie` and `mcause`,
     including the effect of the timer-enable bit in `mie` on interrupt delivery.
   - Write distinct word-aligned values to `mscratch`, `mtvec`, `mepc`
     and `mtval`. After all four writes, read each CSR and require its
     own value to verify that the four register-file slots are independent.
   - In a separate alias diagnostic, seed `mscratch`, write a different
     value to `mip`, then read `mscratch`. Record its original and observed
     values. Independent registers preserve the original value. On this
     pin the read returns the value written to `mip`. Report this result
     separately from conformance. All 16 stock privilege signatures must
     still match SAIL.

5. **Privilege-suite subsetting, declared up front**: envcfg tests that
   require S-mode/H-mode are outside an M-mode-only core; the recorded run
   reports them as not-applicable with the reason, rather than silently
   skipping. With `COMPRESSED=0`, also record
   `misalign1-cjalr-01.S` and `misalign1-cjr-01.S` as inapplicable
   because they require compressed jump instructions. Exclude the 13
   `*envcfg*` programs at this pin for their feature predicates (including
   unsupported environment configuration extensions or privilege modes). The applicable
   `ecall`/`ebreak`/misaligned-trap tests must pass
   in the proposed `WITH_CSR=1` build. The ratified `WITH_CSR=0` build
   has a compliance target of `I` + `Zifencei`.
   *Disclosure, no change to the criterion:* the later
   [serv-privilege record](../../verification/records/serv-privilege/20261204T101531Z-be3e788d374ebea745675f03b4d02bff8d35b777/README.md)
   (20261204T101531Z, section 1) finds that no unmodified suite + unmodified
   core configuration produces all 16 stock signatures (stock-rvtest-case 1/16
   match; `diag-no-mip-mtvec-align8`, diagnostic only, 15/16). All 16 stock signatures must match
   SAIL in a qualifying environment. Changing it requires a superseding
   decision record that documents any diagnosed exclusion. [Privilege harness investigation](https://github.com/2AMLogic/sky130-tiny-mcu/issues/59)
6. **ISA harness memory.** Run each applicable ELF on the pinned SERV
   configuration in a simulation harness with private RF and testbench
   instruction/data RAM. Map the ELF at its linked addresses, including
   trap code, BSS and the entire writable signature. Size the testbench
   backing store from the ELF load segments and linker symbols, assert all
   accesses are in range, and reject overlaps or truncation. Keep the same
   ISA/CSR settings in the core. Provide plugin startup code at its reset
   vector that reaches the linked test entry. The RV32
   `signature_x1_0` in ADD alone reserves 512 words (2,048 B). Compare
   the bytes between the plugin's signature symbols against SAIL and report
   the ELF/map, addresses, size and result per test. This grades the core
   ISA on a simulation platform. [Pinned ADD source, read 2026-11-25](https://github.com/riscv/riscv-arch-test/blob/9bceaf5c02fa1131625bc6228b834e9e884c5801/riscv-test-suite/rv32i_m/I/src/add-01.S#L3012).
7. **MCU integration check.** Separately use the cocotb/Icarus and firmware
   build pattern from sky130-riscv-soc at
   `e1135913b57ebf0cd57a7882772545fedb7291d0` (read 2026-11-19).
   For each of `WITH_CSR=1` and `WITH_CSR=0`, link a freestanding RV32 image
   with entry 0 and the same 112 B region. Assert that text, rodata, data,
   BSS and reserved worst-case stack fit in the linker script, then zero-pad the binary to 112 B. Boot
   the same binary by SPI and UART into the real 256 B array, with no
   preload or testbench memory extension.
   For each run, check the last write at `0x6F`, the first fetch at zero,
   a high-GPR round trip and a known GPIO result from the program. The
   CSR-enabled image must also round-trip an implemented writable CSR.
   The CSR-disabled image uses base instructions and no trap handler.
   In its memory bench check that `0x70–0x7F` is unreachable from the RF
   and rejects CPU writes (0002). Archive each build's link map, image hash
   and both traces separately from its ISA signatures.
8. **Evidence rule.** Archive the command path, RTL/suite/model/tool pins,
   ISA configuration and per-test pass/fail or justified exclusions in
   `verification/records/`. Publish a product boot/execution pass only when
   both loads execute on the MCU map for the configuration being reported.

### Results on the pinned core, 2026-12-04

On a simulation platform with an 8-bit private RF port and 2 MiB of test
memory, all 38 I programs and `Fencei.S` produced complete signatures
matching the pinned SAIL model with CSRs enabled and disabled. Each
enabled test used its own linked signature range. These runs exercised
the suite directly using SERV's plugin environments. RISCOF qualification
and the four product-loader runs in Decision 7 remain open.

The original `stock` run enabled the trap prologue for all 16 applicable
privilege programs. With CSRs enabled, SAIL completed all 16 and SERV timed
out before emitting a signature in each. In
`ecall.S`, the trap prologue installs its save-area pointer in `mscratch`.
The suite's register initializer then writes zero to `mip` (0x344).
SERV's partial CSR decode aliases that write to `mscratch` (0x340).
The handler repeatedly dispatches through the wrong address. Omitting
only that initialization in a diagnostic copy for both models yielded
13 matching signatures and three differing signatures. All 16 original
tests remain required. The record includes both sets of signatures and
the outstanding cases. These counts are superseded by the later [serv-privilege record](../../verification/records/serv-privilege/20261204T101531Z-be3e788d374ebea745675f03b4d02bff8d35b777/README.md) (stock-rvtest-case 1/16; diag-no-mip-mtvec-align8 15/16). [Component measurements](../../verification/records/serv-component/20261204T042239Z-23af53e155146c321beddec1f67a8f03984123a7/README.md) · [Privilege harness investigation](https://github.com/2AMLogic/sky130-tiny-mcu/issues/59)

### A control loop that fits the firmware window

A contact input on GPIO0 can control an output on GPIO3 after the board
releases the flash lines (0005). This RV32I polling loop uses the internal
clock, reset-default PINMUX and the deselected flash. GPIO1 remains an
input after the loader actively deselects the flash. The board pull-up
holds CS# high during the loop. The example has no
calls, interrupts, writable data or stack accesses.

```asm
.globl _start
_start:
    lui  x30, 0x40000
    addi x30, x30, 0x200    # GPIO base
    addi x31, zero, 8
    sw   x31, 4(x30)       # enable output on GPIO3
poll:
    lw   x31, 8(x30)       # synchronized inputs
    andi x31, x31, 1       # GPIO0
    slli x31, x31, 3
    sw   x31, 0(x30)       # mirror input on GPIO3
    jal  zero, poll
```

Assemble with `riscv64-unknown-elf-as -march=rv32i -mabi=ilp32 -o contact.o contact.S`
and link with `riscv64-unknown-elf-ld -m elf32lriscv -Ttext=0 -e _start -Map=contact.map -o contact.elf contact.o`.
The linked text occupies 36 B at zero, worst-case stack use is 0 B, and
76 B remain. To measure worst-case contact latency, sweep the GPIO0 input
edge across the polling loop and clock phase after flash handoff. Trace
the time from that edge to the corresponding GPIO3 transition across the
claimed operating range. That result awaits MCU integration.

### UART polling with the timer interrupt enabled

The [UART/timer example](../examples/uart-timer.S) sets a fixed RX divisor,
installs a direct-mode timer handler and enables machine timer interrupts
on the `WITH_CSR=1` build. The poll loop consumes each ready byte and
updates a count and sum. The handler reads COUNT, writes COUNT + 8192 to
COMPARE (modulo 2³²) and executes `mret`. The default divisor is the
assemble-time symbol `DIVISOR` = 1,600 clocks per bit, the ideal value for
10,000 baud at 16 MHz. This count-and-sum application demonstrates a
workload that fits the firmware window. To build it for a different
known rate, pass `--defsym DIVISOR=<clocks>`. The paired service test
in record 0004 uses the two builds of `uart-train.S` described below.

Build from the repository root. The linker script bounds all firmware
sections to addresses `0x00–0x6f`. The loader takes the flat binary.

```sh
out=$(mktemp -d)
riscv64-unknown-elf-as -march=rv32i_zicsr -mabi=ilp32 \
  ${DIVISOR:+--defsym DIVISOR=$DIVISOR} -o "$out/uart.o" spec/examples/uart-timer.S
riscv64-unknown-elf-ld -m elf32lriscv --no-relax -T spec/examples/uart-timer.ld \
  -Map="$out/uart.map" -o "$out/uart.elf" "$out/uart.o"
riscv64-unknown-elf-objdump -d "$out/uart.elf"
riscv64-unknown-elf-size "$out/uart.elf"
riscv64-unknown-elf-objcopy -O binary --gap-fill=0 --pad-to=0x70 \
  "$out/uart.elf" "$out/uart.bin"
wc -c "$out/uart.bin"
sha256sum "$out/uart.bin"
```

GNU Binutils 2.47.20260726 produced the following layout on 2026-12-03.

| Linked range (inclusive) | Contents | Bytes |
|---|---|---:|
| `0x00–0x3b` | Reset entry and setup | 60 |
| `0x3c–0x5b` | RX polling loop | 32 |
| `0x5c–0x6b` | Timer handler | 16 |
| `0x6c–0x6f` | Zero padding in the loader image | 4 |

The ELF has 108 B of text and zero bytes of read-only data, writable data
or BSS. Worst-case software stack use is **0 B**, including an interrupt
at any point in the poll loop. Neither path calls a function or accesses
`sp`. The handler uses `t4` as its only writable GPR and its only store
rearms COMPARE.
SERV holds the return PC in `mepc` in the private RF region (0002).
The default (`DIVISOR` = 1,600) 112 B image has SHA-256
`84e521867324443150c008d690d6a982d96b421c557aa36e27696323361d5a13`.
With `DIVISOR=256` (62,500 baud) the image has the same layout and
SHA-256 `9061855243db426c3e75ea61a3349cabe33c195cf6dcee1722c126ce3ed9eafd`.
The two linked examples establish capacity for those workloads. A claim
for another workload needs its link map, code and static data sizes, and
worst-case stack including interrupt entry within the same 112 B.
The contact loop polls GPIO and the UART example polls RX while servicing
the timer. A workload claiming both inputs must measure both polling gaps
under that load. Error-free baud, service time and the retraining interval
still require the integrated UART and timer.

### Software auto-baud with the timer interrupt enabled

The [runtime training image](../examples/uart-train.S) starts with a fresh
receiver and interrupts masked. The host holds RX idle high until the
poll loop is running, then sends one 8N1 `0x80` byte, LSB first. The
start bit and seven zero bits keep RX low for eight bit periods. Firmware
samples the synchronized level and reads COUNT after each detected edge.
On the rising edge it writes COUNT to COMPARE so the first interrupt is
pending. It writes the unsigned elapsed count divided by eight to DIVISOR,
enables timer interrupts, and consumes bytes. The host leaves an idle gap for
setup. The hardware UART boot protocol still uses `0x55` (0003).

Use the build commands above with `spec/examples/uart-train.S` as the
source. The 28 RV32 instructions occupy all 112 bytes, including the
handler at `0x60`. Static data, BSS and worst-case stack are each zero.
The binary SHA-256 is `e5b7f292f38761880264c183efb455b1d46f11d8cf45069ff5993e23dc2b746a`.
For the 10,000-baud fixed control, assemble the same source with
`--defsym FIXED_DIVISOR=1600`. This replaces the division by eight with
a load of 1,600 at the same address. Both images consume each ready byte
in a register and jump directly back to polling. They install the same
timer handler at `0x60` and rearm COMPARE 8,192 ticks after reading COUNT.
For each pair, keep the host bit period, training edge, payload bytes,
payload phase and drift identical regardless of the divisor programmed
by firmware.

In the paired run, each image consumed 1,536 host-timed completions with
zero errors or drops. The longest STATUS poll gap was 597 clocks in both
builds. Completion-to-read latency peaked at 635 clocks with training
and 637 with the fixed divisor. These figures measure firmware service
with the modeled receiver. [Paired measurements](../../verification/records/serv-component/20261204T063120Z-6f4e04f09a4340fc7215b3401af4ee809a59a689/README.md)

In the earlier trained-only sweep with a 1,600-clock training bit, the core programmed 1,581–1,604
clocks per bit. Across 48 runs it consumed all 1,536 modeled frame
completions in order with the timer interrupt active. The longest interval
between STATUS polls was 597 clocks and the longest completion-to-DATA-read
latency was 637 clocks. The stimulus supplied payload completions at the
measured divisor and at ±2% of that period. Physical serial decoding,
contact latency and retraining over PVT still require the MCU. [Stimulus and per-run measurements](../../verification/records/serv-component/20261204T042239Z-23af53e155146c321beddec1f67a8f03984123a7/README.md)

## Alternatives considered

- **A pinned suite patch for the deferred CSR/trap tests.** In the sibling
  sky130-riscv-soc, the operator approved a pinned ACT4 guard for two
  readback cases that require the unimplemented `time` and `timeh` CSRs.
  The record specifies when to retire the guard. On this MCU, the stock
  register initializer writes `mip` after the trap prologue sets up
  `mscratch`. SERV aliases those addresses, so the write corrupts the
  save-area pointer used by the applicable trap tests. The diagnostic
  omits the write and adjusts `mtvec` alignment. It still leaves
  `misalign-jal-01` with a signature mismatch because SERV lacks an
  illegal-instruction exception. The 16/16 criterion requires stock
  signatures. A local patch can help diagnose the failure. Using a
  patched suite for ratification would
  require an operator-approved superseding decision that pins the change,
  accounts for its effect on coverage, and defines when to retire it.
  [Sibling decision 0008, read 2026-12-07](https://github.com/2AMLogic/sky130-riscv-soc/blob/c12bb34ebde6aab5b4609e351eaf4002858a7baa/spec/decision-records/0008-archtest-mtime-csr-guard.md) ·
  [SERV privilege results](../../verification/records/serv-privilege/20261204T101531Z-be3e788d374ebea745675f03b4d02bff8d35b777/README.md#1-environment-finding-for-servs-implemented-csr-subset)

- **Chasing the suite's default branch** (`act4`, the ACT framework).
  Rejected: it is a different, migrating framework; SERV's own CI runs the
  classic layout, so the classic branch is the pattern with a proven
  integration at our pinned core. Moving to ACT later supersedes this
  record.
- **riscv-tests (the older `riscv/riscv-tests` suite).** Rejected:
  different harness, not what the pinned ecosystem (SERV CI) integrates;
  can be revisited only by record.
- **Unpinned "latest" suite** (what SERV CI effectively does with
  `riscof arch-test --clone`). Rejected for *this* repo: an unpinned suite
  makes recorded results non-reproducible, which the evidence rules
  forbid.
- **M/C suites "for completeness".** Rejected: running tests for
  unimplemented extensions measures nothing; the config is fixed in
  record 0001.

## Consequences

- The MCU harness inherits the suite and SAIL pins. It must account for
  the observed privilege initialization failure and repeat the ISA and
  product integration checks in Decisions 5–8.
- The compliance run is the ISA-level verification of the core row of
  `spec/target-spec.md`; passing the applicable suites and, for the enabled build, the cocotb CSR tests is what
  "passes the architectural tests" means everywhere in this repo.
- Suite moves (ACT migration) and model pins are versioned changes: new
  decision record, never a quiet re-pin.

# SERV core, shared-memory adapter and firmware probes

| Probe | Observed result |
|---|---|
| Generic synthesis, Servile top, external RF port | 613 generic logic and storage cells with CSRs off, 759 with CSRs on, excluding Yosys scope metadata. Both netlists passed `check -assert`. The count excludes the RAM, address protection, peripherals and physical implementation. |
| ISA signatures on private simulation memory | Each CSR configuration matched all 38 I programs and `Fencei.S`. SAIL finished all 16 selected privilege cases. With CSRs enabled, SERV timed out in all 16 before emitting a word. The stock and diagnostic outcomes are in [isa.tsv](isa.tsv). |
| Shared-memory adapter, 256-byte synchronous array with read hold | Each of 128 (CSR off) or 144 (CSR on) RF byte indices selected the expected physical byte, with x0 reading zero. Across the 28 firmware words, an RF write preempting each of the four possible beats preserved the fetched word. All 112 stalls per build passed. |
| CSR-off polling on the shared array | A preloaded RV32I program polled a modeled COUNT across wrap. After at least 4,096 elapsed ticks it wrote the expected value 91 to the GPIO OUT address. The model observed 24 COUNT reads. |
| CSR-on timer and polled RX on the shared array | All 48 runs consumed 32 distinct byte values in order. The timer handler ran 61–65 times per run. Maxima were 597 clocks between STATUS polls, 637 clocks from frame completion to acknowledged DATA read, and 16,589 clocks between DATA reads. [Per-run observations](uart-service.tsv) |

## Reproduce the probes

The [replay inputs on PR #6](https://github.com/2AMLogic/sky130-tiny-mcu/pull/6#issuecomment-7401163607) include the script and temporary stimuli used for these component checks. From an empty scratch directory, save the six named files and run `bash replay.sh /path/to/sky130-tiny-mcu`. The [provenance](provenance.json) gives the project revision, upstream revisions, model digest and tool versions. The replay builds both generic netlists, both ISA simulators and both shared-array configurations.

The ISA probe ran the selected test cases directly with XLEN=32, `TEST_CASE_1`, and `rvtest_mtrap_routine` for privilege. The unmodified Servile RTL used width 1, an 8-bit RF port, and disabled C and MDU. The Servant simulation wrapper connected an 8-bit private RF and checked accesses against a 2 MiB instruction/data memory. The ELF builds used each pinned plugin's model header and linker script and `-mno-relax` when assembling. With this binutils version, link-time `--no-relax` alone left compressed alignment instructions in the ADD test. SAIL ran with compressed instructions disabled. The driver required a successful halt and compared every signature word inside the linked bounds. Decompress [signatures.tsv.gz](signatures.tsv.gz) for the model outputs, including the empty timeout results.

The 13 environment-configuration programs and two compressed jumps require features outside the proposed core. Only CSR-on runs include privilege tests. The stock trap setup overwrites `mscratch` through SERV's `mip` alias. A diagnostic run omitted this one initialization in copies of both model environments. Thirteen cases then matched. Three completed with different signatures, `misalign-jal-01`, `misalign2-jalr-01` and `misalign-lw-01`. These diagnostic signatures leave all 16 stock cases open. [Tracked investigation](https://github.com/2AMLogic/sky130-tiny-mcu/issues/59)

## UART service conditions

The preloaded training image ran on the pinned Servile RTL and RF adapter with a one-port byte array. Model inputs were a two-flop synchronized RX level, a one-byte receive register and a 32-bit timer starting near wrap. The host supplied an idle-high line then the eight low bit periods of the training byte. Its nominal bit period was 1,600 clocks, equivalent to 10,000 baud at 16 MHz. Training start offsets of 1,000, 1,043, 1,086 and 1,129 clocks produced divisors of 1,581–1,604. The timer ISR rearmed COMPARE 8,192 ticks after reading COUNT.

The payload model presented 32 consecutive 8N1 **frame completions** at each learned divisor and at −2% and +2% of that period. Four payload offsets (0, 2,048, 4,096 and 6,144 clocks) changed the phase relative to interrupts. Each DATA read was checked against the next expected byte. This measures firmware service under the stated single-cycle peripheral response. End-to-end baud, retraining interval, pad timing and loader execution require the MCU receiver and board. The preloads bypass both boot paths.

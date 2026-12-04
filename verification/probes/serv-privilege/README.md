# SERV privilege-harness investigation probes

Cold-start inputs for `verification/records/serv-privilege/` (issue #59).
Runs standalone on the pinned SERV RTL (`olofk/serv` @
`f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8`), pinned `riscv-arch-test` 3.10.0
(`9bceaf5c02fa1131625bc6228b834e9e884c5801`, `old-framework-3.x`), and the
pinned SAIL-RISCV golden binary extracted from SERV's `verif/bin/sail-riscv.tar.gz`
(SHA-256 `ae5f008434b28660ce28dc4ec44b3711d597004e72dcdd6c0bff2ff15739d703`).

## Cold start

From an empty scratch directory (needs network access, `verilator`, and
`riscv64-unknown-elf-gcc`; `JOBS` caps parallelism, default `2`):

```sh
cp /path/to/sky130-tiny-mcu/verification/probes/serv-privilege/* .
bash replay.sh /path/to/sky130-tiny-mcu/verification/records/serv-privilege/<record>
```

`replay.sh` fetches the pinned upstream trees, verifies the SAIL archive digest,
builds `Vservant_sim` with an 8-bit private RF port (`width=1`, `rf_width=8`,
`with_c=0`, `with_mdu=0`, `with_csr` in `{0, 1}`, `memsize=2097152`), evaluates
all four environments below, exports `isa.tsv`, `divergences.tsv`, and
`signatures.tsv.gz` (`mtime=0`), and when given an archived record directory
compares all three files byte-for-byte, printing `REPRODUCED`.

## Evaluated environments

| Environment | Suite scope | `arch_test.h` | Compiler / header macros (both DUT and SAIL) | Purpose |
|---|---|---|---|---|
| `stock` | 38 `I`, 1 `Zifencei`, 16 `privilege` (55 total) | Unmodified (`9bceaf5c…`) | `-DXLEN=32 -DTEST_CASE_1=True`, plus `-Drvtest_mtrap_routine=True` on all 16 `privilege` files | Stock baseline (`CSR=0,1` for `I`+`Zifencei`; `CSR=1` for `privilege`) |
| `stock-rvtest-case` | 16 `privilege` | Unmodified (`9bceaf5c…`) | `-DXLEN=32` plus each file's own `RVTEST_CASE` `def` clauses for `ISA=RV32IZicsr_Zifencei`, `hw_data_misaligned_support=False` (omits `rvtest_mtrap_routine` on `misalign1-jalr-01.S`) | Unmodified suite + headers honoring per-test RISCOF macro selection |
| `diag-no-mip` | 16 `privilege` | Diagnostic copy omitting `csrw CSR_MIP, x1` (`arch_test.h:524`) | `-DXLEN=32 -DTEST_CASE_1=True -Drvtest_mtrap_routine=True` (`MTVEC_ALIGN=6` default) | Diagnostic isolating the `mip` (`0x344`) -> `mscratch` (`0x340`) write alias |
| `diag-no-mip-mtvec-align8` | 16 `privilege` | Diagnostic copy omitting `csrw CSR_MIP, x1` (`arch_test.h:524`) | `-DXLEN=32 -DTEST_CASE_1=True -Drvtest_mtrap_routine=True -DRVMODEL_MTVEC_ALIGN=8` | Diagnostic additionally aligning `Mtrampoline` to 256 B (`mtvec[7]=0`), isolating the `misa` (`0x301`) -> `mtvec` (`0x305`) read alias from `misalign-jal-01`'s illegal-instruction trap |

Both `diag-*` environments modify `arch_test.h` and are diagnostic evidence
only; neither qualifies compliance or alters any compliance target.

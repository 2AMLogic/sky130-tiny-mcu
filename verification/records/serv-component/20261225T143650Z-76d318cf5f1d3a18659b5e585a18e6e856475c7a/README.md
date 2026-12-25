# Signed `LH` and aligned-continuation jump controls on the CSR-off build

This record adds four cases to the CSR-free trap probe of record
`20261207T165329Z-07b88e5d74d49dc70534ccced8ef68de3afeb734`, which stays in the archive.
Build under test: pinned Servile RTL, `WITH_CSR=0`, width 1, 8-bit RF port,
C and MDU off (`v-isa-0` from `replay.sh`). Probe and runner revision:
`76d318cf5f1d3a18659b5e585a18e6e856475c7a`. [trap-probe.tsv](trap-probe.tsv)
holds all 16 cases; the 12 earlier rows are identical to the earlier record's.

| Case | Observed on `WITH_CSR=0` | Reading |
|---|---|---|
| `lh_off1_neg`: `lh` at +1, `[0x100]=0x04ff0201` | `ab`, loaded `0xffffff02`, halt | no trap; a signed `LH` sign-extends from bit 15 of its halfword |
| `jal_off2_ctl`, `jalr_off2_ctl`, `beq_off2_ctl` | `at`, halt | no trap; the jump to `ctl_base + 2` receives the aligned word at `ctl_base` (`jr a1`), which jumps to an aligned address |

The controls show that execution after a misaligned jump depends on the words
fetched. The three uncontrolled jump cases (`61`, no halt before the simulator
timeout) do not show that such a jump always hangs.

## Reproduce

In an empty scratch directory holding the probe files at the revision above,
fetch SERV, adapt Servant and build `v-isa-0` as `replay.sh` does, then run
`bash run-trap-probe.sh > trap-probe.tsv`.

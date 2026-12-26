# UART receive service with a matched fixed-divisor control

The trained and fixed binaries both occupy 112 bytes. Their only different
instruction is at `0x2c`, where the control loads 1,600 clocks per bit.
The RX loop starts at `0x4c` and the timer handler at `0x60`. Both builds
use the same initial COMPARE write, interrupt enables and 8,192-tick rearm.

Each of the 48 pairs received the same training edge, payload start phase,
32 payload bytes and frame-completion times. The independent nominal host
period was 1,600 clocks per bit (10,000 baud at 16 MHz). The payload sweep
varied that period by −2%, 0% and +2%. Each pair also saw the same number
of timer interrupts, ranging from 62 to 65 across the sweep.

| Firmware | Divisor (clocks/bit) | Frames | Errors / drops | Longest STATUS poll gap | Longest completion to DATA read | Longest DATA read gap |
|---|---:|---:|---:|---:|---:|---:|
| Trained | 1,581–1,604 | 1,536 | 0 / 0 | 597 clocks | 635 clocks | 16,589 clocks |
| Fixed | 1,600 | 1,536 | 0 / 0 | 597 clocks | 637 clocks | 16,589 clocks |

The bench injects completed frames into modeled MMIO. These measurements
cover how quickly firmware services a byte. Sampling errors, sustained
baud at the pins and the retraining interval need the integrated UART.
[Per-run measurements](paired-service.tsv)

## Reproduce

Set `project` to the absolute path of the revised checkout and run in an
empty scratch directory. The [provenance](provenance.json) pins the source
revision and both firmware binaries.

```sh
cp "$project"/verification/probes/serv-component/* .
old=20261204T042239Z-23af53e155146c321beddec1f67a8f03984123a7
new=20261204T063120Z-6f4e04f09a4340fc7215b3401af4ee809a59a689
JOBS=4 bash replay.sh "$project" "$project/verification/records/serv-component/$old"
cmp paired-service.tsv "$project/verification/records/serv-component/$new/paired-service.tsv"
```

This replay also reproduced the earlier ISA index, signature words and
learned-divisor UART service table. The stock CSR-enabled privilege run
still returned 16 empty signatures.

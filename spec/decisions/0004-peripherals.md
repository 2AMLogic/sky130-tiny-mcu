# 0004 — Peripherals: one timer, one UART; an explicit absent-list

- **Status**: proposed — **deferred from ratification** (operator ruling
  2026-12-05, PR #6). It stays `proposed` until the MCU implementation and
  routed measurements it depends on exist; a later PR then re-reviews it
  with fresh engineering and market keys. No target value changed.
- **Supersedes**: the README draft row "Peripherals: one timer, one UART"
  in its unenumerated form.
- **Superseded by**: none.
- **Spec rows**: `spec/target-spec.md` row 8 (Peripherals), § Memory map.

## Context

The draft fixes "one timer, one UART" but no register map and no explicit
statement of what is deliberately absent. The repo instructions require that
no register, peripheral or debug feature be included without an area
justification — so the absent-list is part of the decision, not a footnote.
Two ecosystem facts frame the choice (read **2026-11-19** at the pinned
commit, record 0001):

- Servile declares one interrupt input, `i_timer_irq`. With `WITH_CSR=1`,
  SERV handles that interrupt and "only implements a small subset of the CSR registers"
  (`doc/interface.rst`, `doc/servile.rst`). Any peripheral beyond polling
  needs to fit that single line or add core-adjacent RTL this repo does not
  own.
- SERV's own FPGA reference (Servant) ships "SERV, a timer, memory and a
  1-bit GPIO output pin" and bit-bangs its UART from software
  (`doc/servant.rst`) — the ecosystem precedent is that even the UART is
  optional glue. This repo makes the UART hardware because its boot
  fallback (record 0003) needs a receiver while the RAM is empty.

## Decision

1. **Timer: one 32-bit free-running up-counter** at the system clock, with
   one 32-bit compare register. Sample `signed32(COUNT − COMPARE) ≥ 0`
   each clock for `i_timer_irq`, using the low 32 bits of the difference.
   Software schedules deadlines less than 2³¹ ticks ahead.
   A write of a just-expired deadline asserts the IRQ on the next compare
   evaluation. Writing a future deadline clears it on evaluation, including
   across counter wrap. This follows the [pinned Servant timer](https://github.com/olofk/serv/blob/f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8/servant/servant_timer.v).
   No capture input, no prescaler, no second channel.
   Software timing/auto-baud (below) reads the counter directly.
2. **UART: one instance, 8N1, TX + RX**, programmable 16×-oversample-style
   receiver. DIVISOR holds system-clock cycles per serial bit. The RX level
   is readable as a status bit so software can measure the incoming bit period with the timer **before** a divisor is
   programmed (host auto-baud, runtime). TX/RX are polled; the UART raises
   no interrupt. TX pacing is by the **tx-ready status bit** (below), so
   firmware waits until the shift register is idle. A measured divisor is
   valid only while the combined host/receiver bit-period error (including quantization and ROSC
   drift) stays within a proposed ±2%. Retrain with a known pattern after
   clock-source or operating-point changes, between boot attempts and before
   that budget expires during runtime. Qualify rates using the actual SERV
   polling loop and synchronized RX. At application handoff clear DIVISOR
   and RX ready. While DIVISOR is zero, expose the synchronized level and
   inhibit frame reception. After the first nonzero write, start decoding
   on a fresh falling edge. At nominal 16 MHz, the proposed MCU acceptance
   point is at least 10,000 baud with the timer active. Also test 9,600 baud
   for a standard host console. Record that result separately from the
   10,000-baud minimum. For each rate build `uart-train.S` twice (0007).
   The control writes the ideal divisor rounded to the nearest clock
   (1,600 at 10,000 baud and 16 MHz). Both builds see the same training
   byte and use the same interrupt setup, timer handler and RX poll loop.
   Replay the same host-timed payload, phase and drift for each pair.
   Send distinct back-to-back 8N1
   bytes and sweep frame phase relative to both the clock and timer IRQ,
   including drift to each end of the combined ±2% budget. Trace each
   frame completion, STATUS poll and acknowledged DATA read. Record the
   longest STATUS polling interval, consecutive DATA-read interval and
   completion-to-consumption latency separately. For each completed byte
   require its DATA read by the next completion, including a read
   coincident with that completion. Compare the latency against the
   shortest transmitted frame (ten bit periods). For each
   qualified baud, report frame count and errors, longest service gap,
   interrupt load and maximum interval before retraining. Until then there
   is no guaranteed baud rate or PVT-wide accuracy. TX uses pin 5 when
   selected in PINMUX (0005).

   Reset clears RX ready. A completed valid frame fills the one-byte RX
   register and sets ready. An acknowledged DATA read returns the pending
   byte (zero if empty) and consumes it. If a frame completes on that
   same edge, latch the new byte and leave ready set. If the register is
   full and no DATA read occurs, keep the older byte and discard the new
   arrival. STATUS reads leave ready unchanged. Exercise these cases with
   distinct byte values and check DATA and ready on the next read.
3. **GPIO: 4 bits** (the post-boot flash pins of record 0005), per-pin
   output enable, output register, input register with a 2-FF synchronizer.
   Reset clears OE and OUT. Board use must follow the CS#/CIPO restrictions
   of record 0005. There are no per-pin interrupts.
4. **Register map** (peripheral window `0x4000_0000`–`0x4000_0FFF`,
   record 0002; unmapped addresses read `0` and ignore writes — never hang,
   the bit-serial bus has no error return):

   | Offset | Block | Register | Width | Notes |
   |---|---|---|---|---|
   | `0x4000_0000` | UART | `DATA` | 8 | write = TX byte, read consumes pending RX byte (see simultaneous arrival above) |
   | `0x4000_0004` | UART | `STATUS` | 3 | bit0 rx level (auto-baud), bit1 rx byte ready, bit2 tx ready (shift register idle — write `DATA` only when set) |
   | `0x4000_0008` | UART | `DIVISOR` | 16 | system-clock cycles per bit |
   | `0x4000_0100` | timer | `COUNT` | 32 | free-running, read-only |
   | `0x4000_0104` | timer | `COMPARE` | 32 | deadline reached or just passed ⇒ `i_timer_irq` (signed modular comparison above) |
   | `0x4000_0200` | GPIO | `OUT` | 4 | |
   | `0x4000_0204` | GPIO | `OE` | 4 | 1 = output |
   | `0x4000_0208` | GPIO | `IN` | 4 | synchronized inputs |
   | `0x4000_020C` | GPIO | `PINMUX` | 2 | bit 0 routes UART TX to pin 5, overriding GPIO2 OE/OUT. Bit 1 selects the external clock on pin 3 and forces GPIO0 input. Both reset to 0. |

   The TX select bit frees pin 8 for reset. The clock select bit enables
   the external source on pin 3. Both bits share one register
   in the GPIO block. Switch TX ownership only when TX is
   idle and CS# high. The cocotb peripheral tests and production firmware
   use these word-aligned addresses.
5. **Deliberately absent** — each absence is the area decision:
   - **Watchdog / second timer** — any WDT is a second timer; the block's
     size claim is the product, so exactly one.
   - **PWM outputs** — software can toggle GPIOs from the timer.
   - **ADC/DAC/analog anything** — this repo is a digital block with no
     analog half by charter (README).
   - **SPI/I²C slave, second SPI master** — flash reprogramming bit-bangs
     GPIOs (record 0003); an I²C device can be emulated in software if an
     application ever needs one.
   - **DMA** — no bus fabric to arbitrate; the Servile memory port is
     single.
   - **Debug module (JTAG/SWD/RISC-V DM)** — no pins exist for a TAP
     (record 0005); debug is the UART console. SERV ships no debug module.
   - **Vectored interrupt controller / UART or GPIO IRQ lines** — the core
     has one interrupt input (record 0001); everything else polls.
   - **Clock gating / power-management unit** — out of scope for a
     0.10 mm² digital canary; the clock is one root (record 0005).

## Alternatives considered

- **UART interrupt line**. Rejected: `i_timer_irq` is the core's only
  interrupt input; muxing a second source in would be a local core-adjacent
  addition with no area budget line. The service interval and sustained baud
  require the polling measurement above.
- **Timer capture input for hardware auto-baud**. Rejected for the target:
  the RX-level status bit + timer read achieves the same measurement in
  software; the hardware UART loader of record 0003 already contains the
  one place auto-baud genuinely must be hardware (empty RAM at boot).
- **More GPIOs by dropping the UART**. Rejected: the UART is the
  programming and debug surface (records 0003/0005); a GPIO-only part is
  unbringup-able.
- **Matching the sibling repo's peripheral richness** (boot ROM, OBI
  crossbar, 8-bit GPIO, 64-bit machine timer). Rejected: that repo's budget
  is 3.8 mm² and its goal is integration tooling surface; this repo's goal
  is the area row.

## Consequences

- Peripheral area is small but nonzero and lands in the flow reports that
  feed the AREA row; no peripheral exists that is not in this record.
- Ratifying row 8 will freeze this register map. Later changes require a
  new decision record so firmware written against the map stays valid.
- Exercise timer IRQ entry, a late compare write, rearming across wrap, return, and
  UART ready, divisor and framing in the peripheral bench. The MCU smoke
  firmware in record 0007 targets these registers and the RAM map of 0002.

"""Standalone boot-loader bench: behavioral ROSC, RAM write-port monitor,
behavioral SPI flash and UART host.

Clock and delay assumptions (all behavioral, none characterized):

* ROSC is an ideal square wave. Each test names its period: 62.5 ns
  (nominal 16 MHz) or 20 ns (a fast-ring stress case, not a qualified rate).
* MCU pad to flash CS#/SCLK arrival, including the active CS# rise: 5 ns.
* Flash clock-low to output valid: 6 ns. Flash output disable after CS#
  arrives high: 7 ns (tSHQZ). CIPO return flight: 2 ns.
* So after the MCU raises CS#, CIPO is treated as flash-driven for
  5 + 7 + 2 = 14 ns. Any MCU drive of pin 6 in that window fails.
* RTL is zero-delay: pad enable skew, setup/hold and analog rise/fall
  times are outside this bench.
"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, First, ReadOnly, RisingEdge, Timer

T_NOM, T_FAST = 62.5, 20.0
D_OUT, T_V, T_SHQZ, D_RET = 5.0, 6.0, 7.0, 2.0
T_SHSL = 10.0
IMAGE_BYTES = 112


def now():
    return cocotb.utils.get_sim_time("ns")


def u(sig):
    return int(sig.value)


class Bench:
    """Owns clock, monitors and models. Monitor failures are collected and
    raised by check(), so no unmet condition can be lost in a side task."""

    def __init__(self, dut, period=T_NOM, seed=1):
        self.dut, self.period = dut, period
        self.rng = random.Random(seed)
        self.errors, self.writes = [], []
        self.flash = None
        self.mode = None
        self.tasks = []
        self.monitoring = False
        self.last_write = 0.0

    def expect(self, cond, msg):
        if not cond:
            self.errors.append(f"{now():.1f} ns: {msg}")

    def check(self):
        assert not self.errors, "\n".join(self.errors[:20])

    async def start(self):
        d = self.dut
        d.reset_n.value = 1
        d.uart_rx.value = 1
        d.flash_cipo.value = 0
        d.force_gpio.value = 0
        d.f_out.value = 0
        d.f_oe.value = 0
        d.f_pinmux.value = 0
        d.uart_tx.value = 1
        self.tasks.append(cocotb.start_soon(
            Clock(d.clk, self.period, unit="ns").start()))
        await Timer(1, "ns")

    def randomize_state(self):
        """Deposit random values in every RTL state element."""
        x = self.dut.dut
        ld = x.u_loader
        for sig in (x.u_reset.sync, ld.state, ld.timer, ld.period, ld.bitcnt,
                    ld.addr, ld.shift, ld.training, ld.sclk, ld.cs_n,
                    ld.spi_drive, ld.released, ld.mem_we, ld.rx_sync,
                    self.dut.r_out, self.dut.r_oe, self.dut.r_pinmux):
            sig.value = self.rng.getrandbits(len(sig))

    def monitor(self):
        """Started by the first reset; before it, state is undefined."""
        if self.monitoring:
            return
        self.monitoring = True
        self.tasks.append(cocotb.start_soon(self._monitor()))

    async def _monitor(self):
        d = self.dut
        while True:
            await FallingEdge(d.clk)  # mid-cycle: values the next edge sees
            await ReadOnly()
            rst = u(d.core_rst)
            self.expect(u(d.loader_owns_ram) == rst,
                        "RAM ownership and core reset disagree")
            if u(d.mem_we):
                a = u(d.mem_addr)
                self.expect(rst == 1, "RAM write with the core released")
                self.expect(u(d.reset_n) == 1, "RAM write during reset")
                self.expect(a < IMAGE_BYTES, f"RAM write outside window: {a:#x}")
                self.writes.append((a, u(d.mem_wdata)))
                self.last_write = now()      # mid-cycle before the write edge
            if rst:
                oe = u(d.pad_oe)
                self.expect(not oe & 8, "pin 6 driven before handoff")
                self.expect(oe & 2, "CS# not actively driven before handoff")
                if self.mode == "uart":
                    self.expect(u(d.pad_out) & 2, "CS# low on the UART path")
                    self.expect(oe == 2, f"UART path pad_oe={oe:04b}")

    def safe_reset_pins(self):
        d = self.dut
        oe, out = u(d.pad_oe), u(d.pad_out)
        self.expect(oe == 0b0010, f"in reset pad_oe={oe:04b}, want 0010")
        self.expect(out & 2, "in reset CS# not driven high")
        self.expect(not out & 1, "in reset SCLK value not low")
        self.expect(u(d.core_rst) == 1, "in reset core not held")
        self.expect(u(d.mem_we) == 0, "in reset RAM write enabled")

    def cleared_state(self):
        ld = self.dut.dut.u_loader
        for name in ("state", "timer", "bitcnt", "addr", "training", "sclk",
                     "spi_drive", "released", "mem_we"):
            self.expect(u(getattr(ld, name)) == 0, f"reset left {name} set")
        self.expect(u(ld.cs_n) == 1, "reset left cs_n low")

    async def reset(self, strap, randomize=False):
        """Assert reset off-edge, check async assertion, release, and walk the
        2-flop release plus 256 edges. RX carries `strap` only in the window
        that edge 256 can see; it is the opposite everywhere else."""
        d = self.dut
        self.mode = None
        await RisingEdge(d.clk)
        await Timer(self.period * 0.2, "ns")
        if randomize:
            self.randomize_state()
            await Timer(1, "ns")
        d.reset_n.value = 0
        await Timer(1, "ns")            # no clock edge in between
        self.safe_reset_pins()
        self.cleared_state()
        self.monitor()
        d.uart_rx.value = 1 - strap
        for _ in range(self.rng.randint(3, 8)):
            await RisingEdge(d.clk)
        self.safe_reset_pins()
        await FallingEdge(d.clk)
        self.writes.clear()
        d.reset_n.value = 1

        sync = d.dut.u_reset.rst_n
        await RisingEdge(d.clk)
        await ReadOnly()
        self.expect(u(sync) == 0, "reset released after one flop")
        await RisingEdge(d.clk)
        await ReadOnly()
        self.expect(u(sync) == 1, "reset not released on the 2nd edge")

        ld = d.dut.u_loader
        for edge in range(1, 257):
            await FallingEdge(d.clk)
            # two flops: the value on the pad before edge 254 is in the
            # second flop when edge 256 samples it
            d.uart_rx.value = strap if edge == 254 else 1 - strap
            await RisingEdge(d.clk)
            await ReadOnly()
            if edge < 256:
                self.expect(u(ld.state) == 0, f"strap left early, edge {edge}")
                self.safe_reset_pins()
        self.expect(u(ld.state) == (1 if strap else 7),
                    f"edge 256: state {u(ld.state)} for strap {strap}")
        self.expect(u(d.pad_oe) == (0b0111 if strap else 0b0010),
                    "pad enables after strap")
        self.expect(u(d.pad_out) & 3 == 2, "CS# high / SCLK low after strap")
        self.expect(not self.writes, "RAM write before the strap sample")
        self.mode = "spi" if strap else "uart"
        await FallingEdge(d.clk)
        d.uart_rx.value = 0 if not strap else 1

    async def wait_release(self, cycles):
        for _ in range(cycles):
            await RisingEdge(self.dut.clk)
            await ReadOnly()
            if not u(self.dut.core_rst):
                # ownership moves on a later edge than the last write
                self.expect(now() - self.last_write >= 1.4 * self.period,
                            "handoff on the last write edge")
                return True
        return False

    def check_image(self, image):
        self.expect(len(self.writes) == IMAGE_BYTES,
                    f"{len(self.writes)} writes, want {IMAGE_BYTES}")
        self.expect(self.writes == list(enumerate(image)),
                    "RAM writes differ from the image")

    async def check_handoff(self):
        """Just after release: SCLK low, GPIO clear, CS# handed to pull-up."""
        d = self.dut
        self.expect(u(d.pad_oe) == 0, f"after handoff pad_oe={u(d.pad_oe):04b}")
        self.expect(u(d.pad_out) & 3 == 2, "after handoff CS#/SCLK values")
        for name in ("r_out", "r_oe", "r_pinmux"):
            self.expect(u(getattr(d, name)) == 0, f"{name} not clear")
        n = len(self.writes)
        for _ in range(50):
            await RisingEdge(d.clk)
            await ReadOnly()
            self.expect(not u(d.mem_we), "loader write after handoff")
            self.expect(not u(d.core_rst), "core reset re-asserted")
        self.expect(len(self.writes) == n, "writes after handoff")


class Flash:
    """SPI mode 0 NOR flash, only 05h and 03h. Keeps state across MCU reset."""

    def __init__(self, bench, image):
        self.b, self.image = bench, image
        self.busy_status_bytes = 0   # status bytes that will still read BUSY
        self.log = []                # one dict per transaction
        self.driving = False         # CIPO driven, as seen at the MCU
        self.cs_rise_at_mcu = None
        self.cs_rise_was_driven = False
        self.cs_high_at_flash = 0.0
        self.min_deselect = None
        self._release = None
        bench.tasks.append(cocotb.start_soon(self._run()))
        bench.tasks.append(cocotb.start_soon(self._contention()))

    def pins(self):
        d = self.b.dut
        oe, out = u(d.pad_oe), u(d.pad_out)
        cs = out >> 1 & 1 if oe & 2 else 1   # pull-up
        sclk = out & 1 if oe & 1 else 0
        copi = out >> 2 & 1 if oe & 4 else 0
        return cs, sclk, copi

    async def _contention(self):
        d = self.b.dut
        while True:
            await d.pad_oe.value_change
            await ReadOnly()
            if self.b.monitoring and u(d.pad_oe) & 8:
                self.b.expect(not self.driving,
                              "pin 6 driven while the flash drives CIPO")

    async def _turn_off(self):
        await Timer(D_OUT + T_SHQZ + D_RET, "ns")
        self.driving = False
        self.b.dut.flash_cipo.value = self.b.rng.getrandbits(1)

    async def _drive(self, bit):
        await Timer(D_OUT + T_V + D_RET, "ns")
        if self.cs_rise_at_mcu is None:
            self.driving = True
            self.b.expect(not u(self.b.dut.pad_oe) & 8, "CIPO/MCU overlap")
            self.b.dut.flash_cipo.value = bit

    async def _run(self):
        d = self.b.dut
        prev_cs, prev_sclk = 1, 0
        t = None
        out_bits, shift_in, nbits = [], 0, 0
        while True:
            await First(d.pad_out.value_change, d.pad_oe.value_change)
            await ReadOnly()
            if not (d.pad_oe.value.is_resolvable and d.pad_out.value.is_resolvable
                    or self.b.monitoring):
                continue
            cs, sclk, copi = self.pins()
            if cs != prev_cs:
                if not cs:
                    high = now() + D_OUT - self.cs_high_at_flash
                    if self.log:
                        self.min_deselect = min(high, self.min_deselect or high)
                        self.b.expect(high >= T_SHSL, f"CS# high {high} ns")
                    self.b.expect(sclk == 0, "mode 0: SCLK high at select")
                    self.cs_rise_at_mcu = None
                    t = {"cmd": None, "addr": None, "status": [], "data": 0,
                         "clocks": 0, "start": now()}
                    self.log.append(t)
                    out_bits, shift_in, nbits = [], 0, 0
                else:
                    self.cs_rise_at_mcu = now()
                    self.cs_rise_was_driven = bool(u(d.pad_oe) & 2)
                    self.cs_high_at_flash = now() + D_OUT
                    cocotb.start_soon(self._turn_off())
            elif not cs and sclk != prev_sclk:
                if sclk:
                    t["clocks"] += 1
                    shift_in = (shift_in << 1 | copi) & 0xFFFFFFFF
                    nbits += 1
                    if nbits == 8 and t["cmd"] is None:
                        t["cmd"] = shift_in & 0xFF
                    if t["cmd"] == 0x03 and nbits == 32:
                        t["addr"] = shift_in & 0xFFFFFF
                else:
                    if not out_bits:
                        byte = None
                        if t["cmd"] == 0x05 and nbits >= 8:
                            byte = 1 if self.busy_status_bytes > 0 else 0
                            self.busy_status_bytes -= 1
                            # upper status bits are don't-care for BUSY
                            byte |= self.b.rng.getrandbits(7) << 1
                            t["status"].append(byte)
                        elif (t["cmd"] == 0x03 and nbits >= 32
                              and self.busy_status_bytes <= 0):
                            i = t["data"]
                            byte = self.image[i] if i < len(self.image) else 0xA5
                            t["data"] += 1
                        if byte is not None:
                            out_bits = [byte >> k & 1 for k in range(7, -1, -1)]
                    if out_bits:
                        cocotb.start_soon(self._drive(out_bits.pop(0)))
            prev_cs, prev_sclk = cs, sclk

    def check_protocol(self, busy_bytes):
        e = self.b.expect
        e(len(self.log) == 2, f"{len(self.log)} transactions, want 2")
        if len(self.log) != 2:
            return
        poll, read = self.log
        e(poll["cmd"] == 0x05, f"first command {poll['cmd']}")
        e(len(poll["status"]) >= busy_bytes + 1, "too few status bytes")
        e([s & 1 for s in poll["status"][:busy_bytes + 1]]
          == [1] * busy_bytes + [0], "poll did not stop at BUSY = 0")
        # exactly the opcode plus whole status bytes (no truncated byte)
        e(poll["clocks"] == 8 + 8 * (busy_bytes + 1),
          f"poll clocks {poll['clocks']}")
        e(read["cmd"] == 0x03 and read["addr"] == 0, f"read {read}")
        e(read["clocks"] == 32 + 8 * IMAGE_BYTES,
          f"read clocks {read['clocks']} (dummy or short clocks)")


class Host:
    """UART host, 8N1 LSB first, bit period in ROSC cycles (may be fractional)."""

    def __init__(self, bench, cycles_per_bit):
        self.b, self.bit = bench, cycles_per_bit * bench.period

    async def level(self, v, ns):
        self.b.dut.uart_rx.value = v
        await Timer(round(ns, 2), "ns")

    async def frame(self, byte, stop=1):
        await self.level(0, self.bit)
        for k in range(8):
            await self.level(byte >> k & 1, self.bit)
        await self.level(stop, self.bit)
        self.b.dut.uart_rx.value = 1

    async def idle(self, bits=2.0, cycles=24):
        await self.level(1, max(bits * self.bit, cycles * self.b.period))

    async def load(self, image):
        await self.frame(0x55)
        for byte in image:
            await self.frame(byte)


def image_of(seed):
    r = random.Random(seed)
    return [r.getrandbits(8) for _ in range(IMAGE_BYTES)]


async def make(dut, period=T_NOM, seed=1):
    b = Bench(dut, period, seed)
    await b.start()
    return b


async def spi_boot(b, flash, busy=0, **kw):
    flash.log.clear()
    flash.busy_status_bytes = busy
    await b.reset(strap=1, **kw)
    # changes of RX after the sample must not matter
    async def wiggle():
        for _ in range(200):
            await Timer(b.rng.randint(1, 20) * b.period, "ns")
            b.dut.uart_rx.value = b.rng.getrandbits(1)
    w = cocotb.start_soon(wiggle())
    b.expect(await b.wait_release(4000 + 16 * busy), "SPI boot did not finish")
    await b.check_handoff()
    w.cancel()
    b.check_image(flash.image)
    flash.check_protocol(busy)
    b.check()


@cocotb.test()
async def test_spi_ready_from_unknown_state(dut):
    """Power-on X state, external reset, ready flash, one boot."""
    b = await make(dut)
    f = Flash(b, image_of(10))
    await spi_boot(b, f)


@cocotb.test()
async def test_spi_randomized_state_and_fast_clock(dut):
    """Random flop contents before reset; 20 ns ROSC for CS#/CIPO timing."""
    for seed, period in ((2, T_NOM), (3, T_FAST)):
        b = await make(dut, period, seed)
        f = Flash(b, image_of(seed))
        await spi_boot(b, f, randomize=True)
        dut._log.info("min CS# high at flash: %s ns", f.min_deselect)
        for t in b.tasks:
            t.cancel()
        await Timer(200, "ns")


@cocotb.test()
async def test_spi_blank_image(dut):
    b = await make(dut)
    f = Flash(b, [0xFF] * IMAGE_BYTES)
    await spi_boot(b, f, randomize=True)


@cocotb.test()
async def test_spi_busy_flash_across_mcu_reset(dut):
    """Flash stays powered and busy while the MCU is reset."""
    b = await make(dut, seed=4)
    f = Flash(b, image_of(4))
    f.busy_status_bytes = 10**6          # erase in progress
    await b.reset(strap=1)
    for _ in range(600):
        await RisingEdge(dut.clk)
    f.log.clear()
    await b.reset(strap=1)               # MCU-only reset; flash still busy
    f.busy_status_bytes = 10**6
    for _ in range(3000):
        await RisingEdge(dut.clk)
        await ReadOnly()
        b.expect(u(dut.core_rst) == 1, "released while BUSY")
    b.expect(len(f.log) == 1 and f.log[0]["cmd"] == 0x05, f"while BUSY: {f.log}")
    b.expect(len(f.log[0]["status"]) > 20, "not polling repeatedly")
    b.expect(all(s & 1 for s in f.log[0]["status"]), "model not busy")
    b.expect(not b.writes, "RAM write while BUSY")
    await Timer(1, "ns")
    f.busy_status_bytes = 0              # erase completes
    b.expect(await b.wait_release(4000), "no boot after BUSY cleared")
    await b.check_handoff()
    b.check_image(f.image)
    b.expect([t["cmd"] for t in f.log] == [0x05, 0x03], "command order")
    b.expect(f.log[-1]["addr"] == 0, "read address")
    b.expect(f.log[-1]["clocks"] == 32 + 896, "read clock count")
    b.check()
    # a short busy period with an exact status-byte count
    await spi_boot(b, f, busy=7)


@cocotb.test()
async def test_spi_interrupted_by_reset(dut):
    b = await make(dut, seed=5)
    f = Flash(b, image_of(5))
    await b.reset(strap=1)
    while len(b.writes) < 50:
        await RisingEdge(dut.clk)
    await spi_boot(b, f)                 # reset() checks pins and state


@cocotb.test()
async def test_handoff_against_worst_case_gpio(dut):
    """GPIO inputs all-ones through boot (ignored until handoff), then reset
    from an actively low bit-banged CS# with pin 6 being driven."""
    for seed, period in ((6, T_NOM), (7, T_FAST)):
        b = await make(dut, period, seed)
        f = Flash(b, image_of(seed))
        dut.force_gpio.value = 1
        dut.f_oe.value = 0xF
        dut.f_out.value = 0x0            # tries to drive CS# and COPI low
        dut.f_pinmux.value = 1
        await b.reset(strap=1)
        b.expect(await b.wait_release(4000), "no release")
        # OE[3] rises with `released`: the flash must already be off the pin
        b.expect(u(dut.pad_oe) == 0xF, "GPIO not connected after handoff")
        b.expect(not f.driving, "flash still on pin 6 at handoff")
        margin = now() - (f.cs_high_at_flash + T_SHQZ + D_RET)
        b.expect(margin > 0, f"pin-6 guard margin {margin} ns")
        dut._log.info("period %s ns: pin-6 guard margin %.1f ns", period, margin)
        b.check_image(f.image)
        # bit-banged select held low, then asynchronous reset
        await FallingEdge(dut.clk)
        dut.f_out.value = 0x0
        dut.f_oe.value = 0x7             # CS# driven low, pin 6 released
        dut.f_pinmux.value = 0
        await Timer(1, "ns")
        b.expect(not u(dut.pad_out) & 2, "bit-bang CS# not low")
        b.expect(not u(dut.pad_oe) & 8, "pin 6 not released for bit-bang")
        dut.f_oe.value = 0xF             # pin 6 driven too, to see reset drop it
        await Timer(1, "ns")
        dut.reset_n.value = 0
        await Timer(1, "ns")
        b.safe_reset_pins()
        dut.f_oe.value = 0xF             # even all-ones GPIO is overridden
        await Timer(1, "ns")
        b.safe_reset_pins()
        await spi_boot_forced(b, f)
        b.check()
        for t in b.tasks:
            t.cancel()
        await Timer(200, "ns")
        dut.force_gpio.value = 0


async def spi_boot_forced(b, flash):
    flash.log.clear()
    await b.reset(strap=1)
    b.expect(await b.wait_release(4000), "reboot did not finish")
    b.check_image(flash.image)
    flash.check_protocol(0)


@cocotb.test()
async def test_uart_boot_bit_periods(dut):
    """Valid training and 112 bytes at several (asynchronous) bit periods."""
    b = await make(dut, seed=8)
    for n, cpb in enumerate((8.6, 16.5, 100.3, 99.0, 101.7)):
        await b.reset(strap=0, randomize=n % 2 == 1)
        h = Host(b, cpb)
        await h.idle()
        image = image_of(100 + n) if n else [0x55, 0x00, 0xFF] + image_of(1)[3:]
        await h.load(image)
        b.expect(await b.wait_release(int(2 * cpb) + 50), f"no release @ {cpb}")
        await b.check_handoff()
        b.check_image(image)             # training byte is not in RAM
        b.check()


@cocotb.test()
async def test_uart_slowest_training(dut):
    """A nominal 16 MHz / 10,000 baud bit (1600 cycles) is measured."""
    b = await make(dut, seed=9)
    await b.reset(strap=0)
    h = Host(b, 1600)
    await h.idle(bits=1)
    await h.frame(0x55)
    await h.frame(0x3C)
    await h.frame(0xC3)
    b.expect(b.writes == [(0, 0x3C), (1, 0xC3)], f"writes {b.writes}")
    b.check()


@cocotb.test()
async def test_uart_idle_qualification(dut):
    """15 high samples do not arm; 16 do. 12-cycle bits keep every run inside
    a frame shorter than 16."""
    for high, armed in ((15, False), (16, True)):
        b = await make(dut, seed=high)
        await b.reset(strap=0)
        h = Host(b, 12)
        await h.level(0, 40 * b.period)
        await h.level(1, high * b.period)
        await h.frame(0x55)
        await h.frame(0x00)
        b.expect(len(b.writes) == (1 if armed else 0),
                 f"{high} high samples: writes {b.writes}")
        b.check()
        for t in b.tasks:
            t.cancel()
        await Timer(200, "ns")


@cocotb.test()
async def test_uart_bad_training_then_good(dut):
    b = await make(dut, seed=11)
    await b.reset(strap=0)
    h = Host(b, 40)
    ld = dut.dut.u_loader
    bad = [(0x54, 1), (0x57, 1), (0x45, 1), (0xD5, 1), (0x55, 0), (0xAA, 1)]
    for byte, stop in bad:
        await h.idle(bits=12)
        await h.frame(byte, stop=stop)
        await h.idle(bits=12)
        b.expect(not b.writes, f"wrote after training {byte:#x}/{stop}")
    # too short and too long training start bits
    for cycles in (4, 5000):
        await h.idle(bits=12)
        await h.level(0, cycles * b.period)
        await h.level(1, 40 * b.period)
    await h.idle(bits=12)
    b.expect(u(ld.state) == 8, f"not re-armed, state {u(ld.state)}")
    image = image_of(11)
    await h.load(image)
    b.expect(await b.wait_release(200), "no release")
    b.check_image(image)
    b.check()


@cocotb.test()
async def test_uart_framing_error_restarts_at_zero(dut):
    b = await make(dut, seed=12)
    await b.reset(strap=0)
    h = Host(b, 40)
    first, second = image_of(12), image_of(13)
    await h.idle()
    await h.load(first[:40])
    await h.frame(0x00, stop=0)          # framing error after 40 writes
    await h.idle(bits=4)
    b.expect(b.writes == list(enumerate(first[:40])), "partial load writes")
    b.expect(u(dut.core_rst) == 1, "core released after framing error")
    b.writes.clear()
    await h.load(second)
    b.expect(await b.wait_release(200), "no release after retrain")
    b.check_image(second)
    b.check()


@cocotb.test()
async def test_uart_interrupted_by_reset(dut):
    b = await make(dut, seed=14)
    await b.reset(strap=0)
    h = Host(b, 20)
    await h.idle()
    await h.load(image_of(14)[:50])
    await h.level(0, 3 * h.bit)          # mid-frame
    await b.reset(strap=0)
    image = image_of(15)
    await h.idle()
    await h.load(image)
    b.expect(await b.wait_release(100), "no release")
    await b.check_handoff()
    b.check_image(image)
    b.check()

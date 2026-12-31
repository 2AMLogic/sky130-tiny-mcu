"""Boot-to-firmware bench for rtl/tiny_mcu.v.

Each test resets the MCU, delivers a 112-byte image through the package pins
(SPI flash model or UART host, both from tests/boot), watches the shared RAM,
the CPU bus and the pads across the handoff, then checks what the firmware
does at the pins. Zero-delay RTL with a deterministic 16 MHz clock: no timing,
ring-oscillator or electrical claim.

MCU_CORRUPT_BYTE=N (negative control) inverts byte N of what is sent over
either boot path while the expected image stays fixed.
"""
import os
from pathlib import Path

import cocotb
from cocotb.triggers import FallingEdge, ReadOnly, Timer, with_timeout

from test_boot import D_RET, T_SHQZ, T_NOM, Flash, Host, now, u

HERE = Path(__file__).resolve().parent
IMAGE_BYTES = 112
# The longest UART boot and GPIO polling waits fit in 5 ms at 16 MHz.
# A simulation-time deadline also expires if the MCU clock never starts.
CASE_TIMEOUT_MS = 5
UART_BOOT_CYCLES = 40               # host bit period on the load path
TX_DIVISOR, TX_BYTE = 64, 0xA7      # uart.S
GUARD_OK = 0x3C                     # guard.S report byte
# guard.S targets: protected, RF-backed, alias of byte 0, and two addresses
# with no peripheral register behind them.
REJECTED_MEM = (0x70, 0x80, 0x100)
REJECTED_EXT = (0x4000000C, 0x40001008)


def image(name):
    data = [int(x, 16) for x in (HERE / f"{name}.hex").read_text().split()]
    assert len(data) == IMAGE_BYTES, f"{name}.hex holds {len(data)} bytes"
    return data


class Bench:
    def __init__(self, dut, expected):
        self.dut, self.x = dut, dut.dut
        self.period = T_NOM
        self.expected = expected
        self.rng = __import__("random").Random(101)
        self.errors, self.tasks = [], []
        self.monitoring = False
        self.writes = []            # loader writes at the RAM port
        self.last_write = None
        self.mem, self.ext = [], []  # accepted CPU transactions
        self.divisors = set()

    def expect(self, cond, msg):
        if not cond:
            self.errors.append(f"{now():.1f} ns: {msg}")

    def check(self):
        assert not self.errors, "\n".join(self.errors[:20])

    def latch(self, i):
        return self.x.u_mem.ram.row[i].byte_latches.o_data

    def gpio_regs_clear(self, when):
        gpio = self.x.u_periph.gpio
        for name in ("o_out", "o_oe", "o_pinmux"):
            self.expect(u(getattr(gpio, name)) == 0, f"{name} set {when}")

    async def monitor(self):
        x = self.x
        mcu_mem, ram = x.u_mem, x.u_mem.ram
        while True:
            await FallingEdge(self.dut.clk)  # the values the next edge samples
            await ReadOnly()
            if u(x.core_rst):
                self.gpio_regs_clear("in core reset")
                self.expect(u(self.dut.pad_oe) & 2, "CS# floating during boot")
                # RAM belongs to the loader: no fetch, no RF traffic
                self.expect(not u(ram.i_ren), "RAM read while loader owns it")
                self.expect(not u(mcu_mem.o_wb_ack), "CPU ack in core reset")
                self.expect(u(ram.i_wen) == u(x.boot_we),
                            "RAM write that is not the loader's")
                if u(ram.i_wen):
                    a = u(ram.i_waddr)
                    self.expect(a == u(x.boot_addr)
                                and u(ram.i_wdata) == u(x.boot_data),
                                "RAM write port does not carry the loader")
                    self.writes.append((a, u(ram.i_wdata)))
                    # The sampled write commits at the next rising edge.
                    self.last_write = now() + self.period / 2
                continue
            self.expect(not u(x.boot_we), "loader write after handoff")
            self.divisors.add(u(x.u_periph.uart.o_divisor))
            if u(ram.i_wen):
                a = u(ram.i_waddr)
                if u(x.rf_wen) and not u(mcu_mem.adapter.wb_en):
                    self.expect(a >= 0x80, f"RF write at {a:#x}")
                else:
                    self.expect(a < IMAGE_BYTES and u(x.mem_we),
                                f"CPU write reached RAM at {a:#x}")
            if u(x.mem_ack):
                adr, we = u(x.mem_adr), u(x.mem_we)
                fetch = u(x.u_core.core.wb_ibus_stb)
                self.mem.append((adr, we, fetch))
                if adr >= IMAGE_BYTES and not we:
                    self.expect(u(x.mem_rdt) == 0,
                                f"read {adr:#x} = {x.mem_rdt.value}")
            if u(x.ext_ack):
                adr, we = u(x.ext_adr), u(x.ext_we)
                self.ext.append((adr, we))
                if adr in REJECTED_EXT and not we:
                    self.expect(u(x.ext_rdt) == 0, f"read {adr:#x} not zero")

    async def check_handoff(self, flash):
        """Check pad ownership at the instant core reset is released."""
        await FallingEdge(self.x.core_rst)
        await ReadOnly()
        d = self.dut
        self.gpio_regs_clear("at handoff")
        self.expect(u(d.pad_oe) == 0,
                    f"runtime output enables at handoff: {u(d.pad_oe):04b}")
        self.expect(u(d.pad_out) & 2, "CS# value low at handoff")
        self.expect(self.last_write is not None
                    and now() > self.last_write,
                    "handoff not after the last boot write")
        self.expect(not self.mem, "CPU access before handoff")
        if flash:
            flash.check_protocol(0)
            self.expect(flash.cs_rise_at_mcu is not None and flash.cs_rise_was_driven,
                        "CS# was not actively driven high before handoff")
            self.expect(not flash.driving and now() >= flash.cs_high_at_flash + T_SHQZ + D_RET,
                        "handoff before the flash released CIPO")

    async def wait(self, cond, cycles, what):
        for _ in range(cycles):
            await FallingEdge(self.dut.clk)
            await ReadOnly()
            if cond():
                return
        self.check()                # report a monitor failure first
        raise AssertionError(f"timeout ({cycles} cycles): {what}")

    def check_image(self):
        """Loader writes and latch contents against the expected image."""
        got = [u(self.latch(i)) for i in range(IMAGE_BYTES)]
        bad = [i for i in range(IMAGE_BYTES) if got[i] != self.expected[i]]
        assert not bad, (
            f"RAM image mismatch at byte {bad[0]}: got {got[bad[0]]:#04x}, "
            f"want {self.expected[bad[0]]:#04x} ({len(bad)} byte(s) differ)")
        assert self.writes == list(enumerate(self.expected)), (
            f"{len(self.writes)} committed writes differ from the image")

    def check_unused_ram(self):
        for i in range(IMAGE_BYTES, 128):
            v = self.latch(i).value
            self.expect(not v.is_resolvable, f"unused byte {i:#x} written: {v}")

    async def cycles(self, n):
        for _ in range(n):
            await FallingEdge(self.dut.clk)


async def boot(dut, name, path):
    expected = image(name)
    sent = list(expected)
    corrupt = os.environ.get("MCU_CORRUPT_BYTE")
    if corrupt:
        sent[int(corrupt)] ^= 0xFF

    b = Bench(dut, expected)
    dut.reset_n.value = 1
    dut.uart_rx.value = 1
    dut.flash_cipo.value = 0
    dut.contact.value = 0
    flash = Flash(b, sent) if path == "spi" else None
    await b.cycles(4)
    dut.reset_n.value = 0
    dut.uart_rx.value = 1 if path == "spi" else 0       # strap
    await Timer(1, "ns")
    # A skipped write must not be hidden by an earlier test's image.
    for i in range(IMAGE_BYTES):
        b.latch(i).value = expected[i] ^ 0xFF
    b.monitoring = True
    b.tasks.append(cocotb.start_soon(b.monitor()))
    handoff = cocotb.start_soon(b.check_handoff(flash))
    await b.cycles(4)
    dut.reset_n.value = 1

    if path == "uart":
        await b.cycles(300)                             # past the strap sample
        host = Host(b, UART_BOOT_CYCLES)
        await host.idle()
        await host.load(sent)                           # 55h, then the image
    await with_timeout(handoff, 6000 * T_NOM, "ns")
    b.check()
    b.check_image()

    await b.wait(lambda: b.mem, 100, "first fetch")
    b.expect(b.mem[0] == (0, 0, 1),
             f"first CPU access (adr, we, fetch) = {b.mem[0]}")
    return b, flash


def finish(b, flash):
    if flash:
        b.expect(len(flash.log) == 2, "flash selected again at runtime")
    got = [u(b.latch(i)) for i in range(IMAGE_BYTES)]
    b.expect(got == b.expected, "firmware changed at runtime")
    b.check_unused_ram()
    b.check()


async def run_gpio(dut, path):
    b, flash = await boot(dut, "gpio", path)
    await b.wait(lambda: u(dut.pad_oe) == 0b1000, 3000, "GPIO3 output enable")
    for level in (0, 1, 0, 1, 0):
        await Timer(1, "ns")
        dut.contact.value = level
        await b.wait(lambda: (u(dut.pad_out) >> 3 & 1) == level, 2000,
                     f"GPIO3 = GPIO0 = {level}")
        # several loop passes: the level holds
        for _ in range(1500):
            await FallingEdge(dut.clk)
            await ReadOnly()
            b.expect(u(dut.pad_oe) == 0b1000, "output enables changed")
            b.expect((u(dut.pad_out) >> 3 & 1) == level, "GPIO3 glitched")
    finish(b, flash)


async def receive(b):
    """Decode one 8N1 frame on pin 5 (pad index 2)."""
    d = b.dut

    def tx():
        return u(d.pad_out) >> 2 & 1

    await b.wait(lambda: u(d.pad_oe) & 4, 4000, "UART TX selected on pin 5")
    b.expect(tx() == 1, "TX not idle high when selected")
    await b.wait(lambda: not tx(), 6000, "start bit on pin 5")
    bits = []
    await b.cycles(TX_DIVISOR // 2)
    for _ in range(10):
        await ReadOnly()
        bits.append(tx())
        b.expect(u(d.pad_oe) == 0b0100, f"pad_oe={u(d.pad_oe):04b} in frame")
        await b.cycles(TX_DIVISOR)
    b.expect(bits[0] == 0 and bits[9] == 1, f"framing: {bits}")
    return sum(bit << i for i, bit in enumerate(bits[1:9]))


async def run_uart(dut, path):
    b, flash = await boot(dut, "uart", path)
    byte = await receive(b)
    b.expect(byte == TX_BYTE, f"received {byte:#04x}, want {TX_BYTE:#04x}")
    finish(b, flash)


async def run_guard(dut, path):
    b, flash = await boot(dut, "guard", path)
    byte = await receive(b)
    b.expect(byte == GUARD_OK,
             f"report {byte:#04x}: a rejected read was nonzero or x31 changed")
    # every rejected access was issued and acknowledged, store then load
    for adr in REJECTED_MEM:
        got = [we for a, we, fetch in b.mem if a == adr and not fetch]
        b.expect(got == [1, 0], f"accesses at {adr:#x}: {got}")
    for adr in REJECTED_EXT:
        got = [we for a, we in b.ext if a == adr]
        b.expect(got == [1, 0], f"accesses at {adr:#x}: {got}")
    b.expect(b.divisors == {0, TX_DIVISOR}, f"DIVISOR values {b.divisors}")
    # x31 = 0x000005a5, stored downward from 0xff in the shared array
    rf = [u(b.latch(i)) for i in range(0x80, 0x84)]
    b.expect(rf == [0x00, 0x00, 0x05, 0xA5], f"x31 bytes {rf}")
    finish(b, flash)


@cocotb.test(timeout_time=CASE_TIMEOUT_MS, timeout_unit="ms")
async def spi_boot_gpio(dut):
    await run_gpio(dut, "spi")


@cocotb.test(timeout_time=CASE_TIMEOUT_MS, timeout_unit="ms")
async def uart_boot_gpio(dut):
    await run_gpio(dut, "uart")


@cocotb.test(timeout_time=CASE_TIMEOUT_MS, timeout_unit="ms")
async def spi_boot_uart_tx(dut):
    await run_uart(dut, "spi")


@cocotb.test(timeout_time=CASE_TIMEOUT_MS, timeout_unit="ms")
async def uart_boot_uart_tx(dut):
    await run_uart(dut, "uart")


@cocotb.test(timeout_time=CASE_TIMEOUT_MS, timeout_unit="ms")
async def spi_boot_guard(dut):
    await run_guard(dut, "spi")


@cocotb.test(timeout_time=CASE_TIMEOUT_MS, timeout_unit="ms")
async def uart_boot_guard(dut):
    await run_guard(dut, "uart")

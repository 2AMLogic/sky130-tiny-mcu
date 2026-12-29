"""Standalone tests of rtl/tiny_periph.v through its one bus port (issue #90).

The clock is 10 ns. Inputs change on falling edges, so every rising edge sees
settled values. The only hierarchical access is depositing timer.o_count to
reach the 32-bit wrap without 2**32 clocks.
"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge, Timer

CLK_NS = 10
M32 = 0xFFFF_FFFF

DATA, STATUS, DIVISOR = 0x4000_0000, 0x4000_0004, 0x4000_0008
COUNT, COMPARE = 0x4000_0100, 0x4000_0104
OUT, OE, IN, PINMUX = 0x4000_0200, 0x4000_0204, 0x4000_0208, 0x4000_020C

RX_LEVEL, RX_READY, TX_READY = 1, 2, 4

# (address, width, writable). DATA is separate transmit and receive paths.
RW_REGS = [(DIVISOR, 16), (COMPARE, 32), (OUT, 4), (OE, 4), (PINMUX, 2)]
RO_REGS = [STATUS, COUNT, IN]


async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, CLK_NS, unit="ns").start())
    dut.i_wb_adr.value = 0
    dut.i_wb_dat.value = 0
    dut.i_wb_sel.value = 0
    dut.i_wb_we.value = 0
    dut.i_wb_stb.value = 0
    dut.i_uart_rx.value = 1
    dut.i_gpio.value = 0
    dut.rst.value = 1
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    await FallingEdge(dut.clk)


async def xfer(dut, adr, we=0, dat=0, sel=0xF):
    """One bus transfer. Called at a falling edge, returns at the falling edge
    just after the transfer edge. The result is sampled before that edge."""
    dut.i_wb_adr.value = adr
    dut.i_wb_dat.value = dat
    dut.i_wb_sel.value = sel
    dut.i_wb_we.value = we
    dut.i_wb_stb.value = 1
    for _ in range(4):
        await FallingEdge(dut.clk)
        if int(dut.o_wb_ack.value):
            break
    else:
        raise AssertionError(f"no acknowledge at {adr:#010x}")
    # a write's read data is meaningless (COMPARE is unknown until written)
    rdt = None if we else int(dut.o_wb_rdt.value)
    await FallingEdge(dut.clk)
    dut.i_wb_stb.value = 0
    dut.i_wb_we.value = 0
    return rdt


async def read(dut, adr, sel=0xF):
    return await xfer(dut, adr, sel=sel)


async def write(dut, adr, val, sel=0xF):
    await xfer(dut, adr, we=1, dat=val, sel=sel)


async def clocks(dut, n):
    for _ in range(n):
        await FallingEdge(dut.clk)


# --------------------------------------------------------------- register map
@cocotb.test()
async def registers_widths_and_access(dut):
    """All nine registers: width, access mode, byte lanes, reset values."""
    await reset(dut)
    for adr in (DATA, DIVISOR, OUT, OE, PINMUX):
        assert await read(dut, adr) == 0, f"reset value at {adr:#x}"
    assert await read(dut, STATUS) == RX_LEVEL | TX_READY

    for adr, width in RW_REGS:
        mask = (1 << width) - 1
        for val in (M32, 0, 0xA5A5_A5A5, 0x5A5A_5A5A):
            await write(dut, adr, val)
            assert await read(dut, adr) == val & mask, f"{adr:#x} <- {val:#x}"
        await write(dut, adr, 0)

    # byte lanes
    for adr, width in RW_REGS:
        mask = (1 << width) - 1
        expect = 0
        for lane in range(4):
            await write(dut, adr, M32, sel=1 << lane)
            expect = (expect | (0xFF << (8 * lane))) & mask
            assert await read(dut, adr) == expect, f"{adr:#x} lane {lane}"
        await write(dut, adr, 0, sel=0)
        assert await read(dut, adr) == mask, f"{adr:#x} wrote with sel=0"
        await write(dut, adr, 0)

    # read-only registers ignore writes
    dut.i_gpio.value = 0x9
    await clocks(dut, 3)
    for val in (0, M32):
        await write(dut, STATUS, val)
        assert await read(dut, STATUS) == RX_LEVEL | TX_READY
        await write(dut, IN, val)
        assert await read(dut, IN) == 0x9
        before = await read(dut, COUNT)
        await write(dut, COUNT, val)
        after = await read(dut, COUNT)
        # three transfers edges apart, two clocks each
        assert after - before == 4, f"COUNT moved {after - before}"

    # a DATA write without lane 0 does not start a frame
    await write(dut, DIVISOR, 20)
    await write(dut, DATA, 0x55, sel=0xE)
    assert await read(dut, STATUS) & TX_READY


@cocotb.test()
async def unmapped_reads_zero_writes_ignored(dut):
    await reset(dut)
    values = {DIVISOR: 0x1234, COMPARE: 0x89AB_CDEF, OUT: 0x5, OE: 0xA,
              PINMUX: 0x2}
    for adr, val in values.items():
        await write(dut, adr, val)
    mapped = [DATA, STATUS, DIVISOR, COUNT, COMPARE, OUT, OE, IN, PINMUX]

    unmapped = [0x4000_000C, 0x4000_0010, 0x4000_00FC, 0x4000_0108,
                0x4000_01FC, 0x4000_0210, 0x4000_0300, 0x4000_0FFC]
    # aliases: flip each address bit above the window, for every register
    unmapped += [adr ^ (1 << b) for adr in mapped for b in range(12, 32)]
    # and each word-offset bit, where that does not land on another register
    unmapped += [a for a in (adr ^ (1 << b) for adr in mapped
                             for b in range(2, 12)) if a not in mapped]
    for adr in unmapped:
        assert await read(dut, adr) == 0, f"{adr:#010x} read nonzero"
        await write(dut, adr, M32)
    for adr, val in values.items():
        assert await read(dut, adr) == val, f"{adr:#x} disturbed"
    assert await read(dut, STATUS) & TX_READY, "an alias started TX"


@cocotb.test()
async def acknowledge_is_one_clock(dut):
    await reset(dut)
    dut.i_wb_adr.value = COUNT
    dut.i_wb_stb.value = 1
    acks = []
    for _ in range(6):
        await FallingEdge(dut.clk)
        acks.append(int(dut.o_wb_ack.value))
    assert acks == [1, 0, 1, 0, 1, 0], acks
    dut.i_wb_stb.value = 0
    await clocks(dut, 2)
    assert int(dut.o_wb_ack.value) == 0


# ---------------------------------------------------------------------- timer
def due(count, compare):
    return int(not ((count - compare) & 0x8000_0000))


async def irq_follows(dut, cycles):
    """For `cycles` edges, IRQ after each edge equals the signed comparison of
    the COUNT and COMPARE that the edge evaluated."""
    seen = []
    for _ in range(cycles):
        await ReadOnly()
        count = int(dut.timer.o_count.value)
        cmp = int(dut.timer.o_compare.value)
        await RisingEdge(dut.clk)
        await ReadOnly()
        irq = int(dut.o_timer_irq.value)
        assert irq == due(count, cmp), f"COUNT {count:#x} COMPARE {cmp:#x}"
        assert int(dut.timer.o_count.value) == (count + 1) & M32
        seen.append((count, irq))
        await FallingEdge(dut.clk)
    return seen


async def set_count(dut, val):
    dut.timer.o_count.value = val
    await Timer(1, unit="ns")


@cocotb.test()
async def timer_counts_and_wraps(dut):
    await reset(dut)
    await write(dut, COMPARE, 0x4000_0000)
    first = await read(dut, COUNT)
    await clocks(dut, 37)
    assert await read(dut, COUNT) - first == 39  # 37 idle + 2 per transfer
    await set_count(dut, 0xFFFF_FFF0)
    seen = await irq_follows(dut, 40)
    assert seen[15][0] == M32 and seen[16][0] == 0
    assert await read(dut, COUNT) < 64


@cocotb.test()
async def timer_irq_deadlines(dut):
    await reset(dut)
    for base in (0x100, 0x7FFF_FF00, 0xFFFF_FFC0):  # plain, sign bit, wrap
        await set_count(dut, base)
        # just-passed deadline: IRQ on the very next evaluation
        await write(dut, COMPARE, (base + 1000) & M32)
        await clocks(dut, 1)
        assert int(dut.o_timer_irq.value) == 0
        now = int(dut.timer.o_count.value)
        await write(dut, COMPARE, (now - 1) & M32)
        await clocks(dut, 1)
        assert int(dut.o_timer_irq.value) == 1
        # future deadline clears on evaluation, then reasserts at equality
        now = int(dut.timer.o_count.value)
        deadline = (now + 90) & M32
        await write(dut, COMPARE, deadline)
        await clocks(dut, 1)
        assert int(dut.o_timer_irq.value) == 0
        seen = await irq_follows(dut, 110)
        first = next(c for c, irq in seen if irq)
        assert first == deadline, f"asserted evaluating {first:#x}"
        assert all(irq == 0 for c, irq in seen[:seen.index((first, 1))])
        assert seen[-1][1] == 1

    # deadline beyond the wrap while COUNT is still below it
    await set_count(dut, 0xFFFF_FF00)
    await write(dut, COMPARE, 0x0000_0020)
    await clocks(dut, 1)
    assert int(dut.o_timer_irq.value) == 0
    # the signed window edges: 2**31-1 behind is due, 2**31 behind is not
    for behind, irq in ((0x7FFF_FFFF, 1), (0x8000_0000, 0)):
        await write(dut, COMPARE, 0)
        await set_count(dut, behind)
        await RisingEdge(dut.clk)
        await ReadOnly()
        assert int(dut.o_timer_irq.value) == irq, hex(behind)
        await FallingEdge(dut.clk)

    rng = random.Random(90)
    for _ in range(100):
        count, offset = rng.getrandbits(32), rng.randint(-6, 6)
        await set_count(dut, count)
        await write(dut, COMPARE, (count + offset) & M32)
        await irq_follows(dut, 8)


# ----------------------------------------------------------------------- UART
def frame_bits(byte, stop=1):
    return [0] + [(byte >> i) & 1 for i in range(8)] + [stop]


@cocotb.test()
async def uart_transmit(dut):
    await reset(dut)
    await write(dut, PINMUX, 1)
    for div in (16, 17, 139, 300):
        await write(dut, DIVISOR, div)
        for byte in (0x00, 0xFF, 0x55, 0xA3):
            assert int(dut.o_gpio.value) >> 2 & 1 == 1, "TX not idle high"
            assert await read(dut, STATUS) & TX_READY
            dut.i_wb_adr.value = DATA
            dut.i_wb_dat.value = byte
            dut.i_wb_sel.value = 1
            dut.i_wb_we.value = 1
            dut.i_wb_stb.value = 1
            await FallingEdge(dut.clk)  # acknowledge
            await FallingEdge(dut.clk)  # first clock of the start bit
            dut.i_wb_stb.value = 0
            dut.i_wb_we.value = 0
            line = []

            async def capture():
                for _ in range(10 * div):
                    line.append(int(dut.o_gpio.value) >> 2 & 1)
                    await FallingEdge(dut.clk)

            task = cocotb.start_soon(capture())
            assert not await read(dut, STATUS) & TX_READY
            await write(dut, DATA, byte ^ 0xFF)  # busy: must be ignored
            dut.i_wb_adr.value = STATUS
            await clocks(dut, 10 * div - 4 - 2)
            assert int(dut.o_wb_rdt.value) & TX_READY == 0, "ready early"
            await task
            expect = [b for b in frame_bits(byte) for _ in range(div)]
            assert line == expect, f"div {div} byte {byte:#04x}"
            assert int(dut.o_wb_rdt.value) & TX_READY, "not ready after stop"
            for _ in range(2 * div):
                assert int(dut.o_gpio.value) >> 2 & 1 == 1, "extra frame"
                await FallingEdge(dut.clk)


async def send(dut, byte, bit_ns, stop=1):
    """Drive one frame on RX with an exact, not clock-aligned, bit period."""
    for bit in frame_bits(byte, stop):
        dut.i_uart_rx.value = bit
        await Timer(bit_ns, unit="ns", round_mode="round")


async def wait_ready(dut, limit):
    for _ in range(limit):
        if await read(dut, STATUS) & RX_READY:
            return
    raise AssertionError("no byte received")


@cocotb.test()
async def uart_divisor_zero_and_first_edge(dut):
    await reset(dut)
    # STATUS follows the line, two flops late
    for level in (0, 1, 0, 1):
        dut.i_uart_rx.value = level
        dut.i_wb_adr.value = STATUS
        seen = []
        for _ in range(3):
            await RisingEdge(dut.clk)
            await ReadOnly()
            seen.append(int(dut.o_wb_rdt.value) & RX_LEVEL)
            await FallingEdge(dut.clk)
        assert seen == [1 - level, level, level], (level, seen)
    for byte in (0x00, 0x55, 0x80):
        await send(dut, byte, 40 * CLK_NS)
        assert not await read(dut, STATUS) & RX_READY
    assert await read(dut, DATA) == 0

    # divisor programmed while the line is already low: no frame until a fresh
    # falling edge
    dut.i_uart_rx.value = 0
    await clocks(dut, 10)
    await write(dut, DIVISOR, 40)
    await clocks(dut, 15 * 40)
    dut.i_uart_rx.value = 1
    await clocks(dut, 15 * 40)
    assert not await read(dut, STATUS) & RX_READY
    await send(dut, 0x6C, 40 * CLK_NS)
    await wait_ready(dut, 40)
    assert await read(dut, DATA) == 0x6C

    # clearing DIVISOR mid-frame abandons the frame
    task = cocotb.start_soon(send(dut, 0x3C, 40 * CLK_NS))
    await clocks(dut, 4 * 40)
    await write(dut, DIVISOR, 0)
    await task
    await clocks(dut, 40)
    assert not await read(dut, STATUS) & RX_READY


@cocotb.test()
async def uart_receive_tolerance(dut):
    """Distinct back-to-back bytes at -2 %, nominal and +2 % bit period."""
    await reset(dut)
    rng = random.Random(8)
    for div in (16, 17, 100, 139, 1600):
        await write(dut, DIVISOR, div)
        for scale in (0.98, 1.0, 1.02):
            payload = [0x00, 0xFF, 0x55, 0xAA, 0x01, 0x80]
            payload += rng.sample(range(2, 0x80), 2 if div > 500 else 10)
            await Timer(rng.randrange(1, 4 * CLK_NS * 10) / 10, unit="ns",
                        round_mode="round")

            async def host():
                for byte in payload:
                    await send(dut, byte, div * CLK_NS * scale)

            task = cocotb.start_soon(host())
            await FallingEdge(dut.clk)
            got = []
            for _ in range(len(payload)):
                await wait_ready(dut, 12 * div)
                got.append(await read(dut, DATA))
            await task
            assert got == payload, f"div {div} x{scale}: {got}"
            await clocks(dut, 2 * div)
            assert not await read(dut, STATUS) & RX_READY, "extra byte"


@cocotb.test()
async def uart_bad_stop_and_false_start(dut):
    await reset(dut)
    div = 50
    await write(dut, DIVISOR, div)
    for bad, good in ((0x00, 0x11), (0xFF, 0x22), (0xA5, 0x33)):
        await send(dut, bad, div * CLK_NS, stop=0)
        dut.i_uart_rx.value = 1
        await clocks(dut, 2 * div)
        assert not await read(dut, STATUS) & RX_READY, "bad frame accepted"
        await send(dut, good, div * CLK_NS)
        await wait_ready(dut, div)
        assert await read(dut, DATA) == good
    # a low pulse shorter than half a bit is not a start bit
    dut.i_uart_rx.value = 0
    await clocks(dut, div // 4)
    dut.i_uart_rx.value = 1
    await clocks(dut, 12 * div)
    assert not await read(dut, STATUS) & RX_READY
    await send(dut, 0x44, div * CLK_NS)
    await wait_ready(dut, div)
    assert await read(dut, DATA) == 0x44


@cocotb.test()
async def uart_ready_and_data_register(dut):
    await reset(dut)
    div = 40
    await write(dut, DIVISOR, div)
    assert await read(dut, DATA) == 0
    await send(dut, 0x5A, div * CLK_NS)
    await clocks(dut, div)
    for _ in range(3):  # STATUS reads preserve ready
        assert await read(dut, STATUS) & RX_READY
    await write(dut, DATA, 0x77)  # a transmit write does not consume
    assert await read(dut, STATUS) & RX_READY
    # full register and no read: the older byte stays
    await send(dut, 0xC3, div * CLK_NS)
    await clocks(dut, div)
    assert await read(dut, DATA) == 0x5A
    assert not await read(dut, STATUS) & RX_READY
    assert await read(dut, DATA) == 0
    # reset clears ready
    await send(dut, 0x99, div * CLK_NS)
    await clocks(dut, div)
    assert await read(dut, STATUS) & RX_READY
    dut.rst.value = 1
    await clocks(dut, 2)
    dut.rst.value = 0
    await clocks(dut, 1)
    assert not await read(dut, STATUS) & RX_READY
    assert await read(dut, DATA) == 0


async def send_and_read_at(dut, byte, div, offset):
    """Send `byte` and issue a DATA read whose transfer edge is `offset` rising
    edges after the frame starts. Returns the value read."""
    await FallingEdge(dut.clk)
    task = cocotb.start_soon(send(dut, byte, div * CLK_NS))
    await clocks(dut, offset - 2)
    value = await read(dut, DATA)
    await task
    await clocks(dut, div)
    return value


@cocotb.test()
async def uart_read_on_completion_edge(dut):
    await reset(dut)
    div = 40
    await write(dut, DIVISOR, div)

    # Find the completion edge: the rising edge, counted from the frame start,
    # after which STATUS shows ready.
    await FallingEdge(dut.clk)
    task = cocotb.start_soon(send(dut, 0x12, div * CLK_NS))
    dut.i_wb_adr.value = STATUS
    edge = 0
    while True:
        await RisingEdge(dut.clk)
        edge += 1
        await ReadOnly()
        if int(dut.o_wb_rdt.value) & RX_READY:
            break
        assert edge < 12 * div
    await task
    await clocks(dut, div)
    assert await read(dut, DATA) == 0x12

    for offset in (edge - 1, edge, edge + 1):
        for full in (False, True):
            if full:
                await send(dut, 0xD4, div * CLK_NS)
                await clocks(dut, div)
            got = await send_and_read_at(dut, 0x2B, div, offset)
            ready = bool(await read(dut, STATUS) & RX_READY)
            after = await read(dut, DATA)
            where = f"offset {offset - edge:+d} full {full}"
            if offset < edge:  # read before completion
                assert got == (0xD4 if full else 0), where
                assert ready and after == 0x2B, where
            elif offset == edge:  # same edge: old or zero, new stays pending
                assert got == (0xD4 if full else 0), where
                assert ready and after == 0x2B, where
            elif full:  # one edge late: the arrival met a full register
                assert got == 0xD4 and not ready and after == 0, where
            else:  # one edge late on empty: reads the new byte
                assert got == 0x2B and not ready and after == 0, where


# ----------------------------------------------------------------------- GPIO
def pads(dut):
    return int(dut.o_gpio.value), int(dut.o_gpio_oe.value)


@cocotb.test()
async def gpio_outputs_enables_inputs(dut):
    await reset(dut)
    for bit in range(4):
        await write(dut, OUT, 1 << bit)
        assert pads(dut) == (1 << bit, 0)
        await write(dut, OE, 1 << bit)
        assert pads(dut) == (1 << bit, 1 << bit)
        await write(dut, OUT, 0xF ^ (1 << bit))
        assert pads(dut) == (0xF ^ (1 << bit), 1 << bit)
        await write(dut, OE, 0xF ^ (1 << bit))
        assert pads(dut) == (0xF ^ (1 << bit), 0xF ^ (1 << bit))
        await write(dut, OUT, 0)
        await write(dut, OE, 0)

    # two synchronizer stages
    dut.i_wb_adr.value = IN
    previous = 0
    for value in (0x1, 0x2, 0x4, 0x8, 0xF, 0x5, 0x0):
        dut.i_gpio.value = value
        await RisingEdge(dut.clk)
        await ReadOnly()
        assert int(dut.o_wb_rdt.value) == previous, "one stage only"
        await RisingEdge(dut.clk)
        await ReadOnly()
        assert int(dut.o_wb_rdt.value) == value, "more than two stages"
        await FallingEdge(dut.clk)
        previous = value


@cocotb.test()
async def pinmux_and_reset(dut):
    await reset(dut)
    await write(dut, DIVISOR, 16)
    # CS# (GPIO1) driven high, TX idle, GPIO2 driving low
    await write(dut, OUT, 0b0010)
    await write(dut, OE, 0b0010)
    for gpio2_oe in (0, 1):
        await write(dut, OE, 0b0010 | gpio2_oe << 2)
        await write(dut, PINMUX, 1)
        assert await read(dut, STATUS) & TX_READY
        assert pads(dut) == (0b0110, 0b0110), "TX does not own pin 5"
        await write(dut, PINMUX, 0)
        assert pads(dut) == (0b0010, 0b0010 | gpio2_oe << 2)
    # while selected, the pad follows TX and ignores OUT[2]
    await write(dut, PINMUX, 1)
    await write(dut, DATA, 0x00)
    for out in (0b0110, 0b0010):
        await write(dut, OUT, out)
        assert pads(dut)[0] >> 2 & 1 == 0, "start bit not on pin 5"

    # bit 1 forces GPIO0 to input and exposes the select
    await write(dut, PINMUX, 0)
    await write(dut, OE, 0xF)
    assert pads(dut)[1] == 0xF and int(dut.o_ext_clk_sel.value) == 0
    await write(dut, PINMUX, 2)
    assert pads(dut)[1] == 0xE and int(dut.o_ext_clk_sel.value) == 1
    assert await read(dut, OE) == 0xF, "OE register must not change"
    dut.i_gpio.value = 1
    await clocks(dut, 3)
    assert await read(dut, IN) & 1

    # reset clears OUT, OE and both select bits, without waiting for a clock
    await write(dut, OUT, 0xF)
    await write(dut, PINMUX, 3)
    await Timer(1, unit="ns")
    dut.rst.value = 1
    await Timer(1, unit="ns")
    assert pads(dut) == (0, 0) and int(dut.o_ext_clk_sel.value) == 0
    await clocks(dut, 2)
    dut.rst.value = 0
    await clocks(dut, 1)
    for adr in (OUT, OE, PINMUX):
        assert await read(dut, adr) == 0

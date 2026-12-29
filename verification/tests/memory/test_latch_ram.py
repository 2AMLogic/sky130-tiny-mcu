"""Exercise the physical byte port, including bytes hidden from the CPU."""

import cocotb
from cocotb.triggers import Timer


async def tick(dut):
    await Timer(4, unit="ns")
    dut.i_clk.value = 1
    await Timer(10, unit="ns")
    dut.i_clk.value = 0
    await Timer(6, unit="ns")


@cocotb.test()
async def retention(dut):
    dut.i_clk.value = 0
    dut.i_ren.value = dut.i_wen.value = 0
    dut.i_raddr.value = dut.i_waddr.value = dut.i_wdata.value = 0
    await tick(dut)

    async def write(addr, data):
        dut.i_ren.value = 0
        dut.i_wen.value = 1
        dut.i_waddr.value = addr
        dut.i_wdata.value = data
        await tick(dut)

    async def read(addr):
        dut.i_ren.value = 1
        dut.i_wen.value = 0
        dut.i_raddr.value = addr
        await tick(dut)
        return int(dut.o_rdata.value)

    for addr in range(256):
        await write(addr, 0x55)

    for target in range(256):
        await write(target, 0xAA)
        for addr in range(256):
            expected = 0xAA if addr == target else 0x55
            got = await read(addr)
            assert got == expected, (
                f"write {target:#04x}, read {addr:#04x}: got {got:#04x}, expected {expected:#04x}"
            )
        # Keep all 255 possible victims distinguishable from the next payload.
        await write(target, 0x55)

    # Switch every address bit on adjacent writes. Read hold must survive
    # all the writes and idle cycles even as the input read address changes.
    assert await read(0x80) == 0x55
    for addr, data in [(0x7F, 0x0F), (0x80, 0xF0), (0x7F, 0xC3)]:
        dut.i_raddr.value = addr
        await write(addr, data)
        assert int(dut.o_rdata.value) == 0x55
    dut.i_wen.value = 0
    dut.i_raddr.value = 0x80
    await tick(dut)
    assert int(dut.o_rdata.value) == 0x55
    # Change the external request after sampling and again while the latch
    # is open. Only the address and payload presented at the rising edge count.
    dut.i_wen.value = 1
    dut.i_waddr.value = 0x36
    dut.i_wdata.value = 0x12
    await Timer(4, unit="ns")
    dut.i_clk.value = 1
    await Timer(5, unit="ns")
    dut.i_waddr.value = 0xC9
    dut.i_wdata.value = 0xED
    await Timer(5, unit="ns")
    dut.i_clk.value = 0
    await Timer(3, unit="ns")
    dut.i_waddr.value = 0xA5
    dut.i_wdata.value = 0x69
    await Timer(3, unit="ns")
    for addr in range(256):
        expected = {0x7F: 0xC3, 0x80: 0xF0, 0x36: 0x12}.get(addr, 0x55)
        got = await read(addr)
        assert got == expected, f"burst read {addr:#04x}: got {got:#04x}, expected {expected:#04x}"
    dut._log.info("256 target writes x 256 byte readbacks passed")

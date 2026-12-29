"""Servile memory and RF transactions through both wrapper configurations."""

import os

import cocotb
from cocotb.triggers import Timer

from test_latch_ram import tick


@cocotb.test()
async def memory_ports(dut):
    rf_size = 4 * (32 + 4 * int(os.environ["WITH_CSR"]))
    firmware = bytearray((i ^ 0x96) for i in range(112))
    registers = bytearray((i ^ 0x39) for i in range(rf_size))
    dut.i_clk.value = 0
    dut.i_rst.value = 1
    dut.i_wb_stb.value = dut.i_wb_we.value = 1
    dut.i_wb_sel.value = 15
    dut.i_wb_dat.value = dut.i_wb_adr.value = 0
    dut.i_rf_wen.value = dut.i_rf_ren.value = 1
    dut.i_rf_wdata.value = dut.i_rf_waddr.value = dut.i_rf_raddr.value = 0

    # Loader requests own the RAM during reset, including when the bus and
    # RF inputs are active. Discard loader writes above the firmware window.
    dut.i_boot_we.value = 1
    for addr in range(256):
        dut.i_boot_addr.value = addr
        dut.i_boot_data.value = firmware[addr] if addr < 112 else 0xCC
        await Timer(1, unit="ns")
        assert int(dut.ram.i_wen.value) == (addr < 112)
        assert int(dut.ram.i_ren.value) == 0
        await tick(dut)
        assert int(dut.o_wb_ack.value) == 0
    dut.i_wb_stb.value = dut.i_rf_wen.value = dut.i_rf_ren.value = 0
    # Leave a live loader request on address 0 throughout CPU operation.
    dut.i_boot_addr.value = 0
    dut.i_boot_data.value = 0xA5
    dut.i_rst.value = 0

    for index, data in enumerate(registers):
        dut.i_rf_wen.value = 1
        dut.i_rf_waddr.value = index
        dut.i_rf_wdata.value = data
        await Timer(1, unit="ns")
        assert int(dut.ram.i_waddr.value) == 255 - index
        await tick(dut)
    dut.i_rf_wen.value = 0

    async def word(addr, *, data=None, sel=15, stall=None):
        dut.i_wb_adr.value = addr
        dut.i_wb_stb.value = 1
        dut.i_wb_we.value = int(data is not None)
        dut.i_wb_dat.value = data or 0
        dut.i_wb_sel.value = sel
        for beat in range(4 if addr < 112 else 1):
            if beat == stall:
                dut.i_rf_wen.value = 1
                dut.i_rf_waddr.value = 7
                registers[7] ^= 0xFF
                dut.i_rf_wdata.value = registers[7]
                await Timer(1, unit="ns")
                assert int(dut.ram.i_wen.value) and not int(dut.ram.i_ren.value)
                assert int(dut.ram.i_waddr.value) == 248
                await tick(dut)
                assert int(dut.o_wb_ack.value) == 0
                dut.i_rf_wen.value = 0
            await Timer(1, unit="ns")
            assert int(dut.o_wb_ack.value) == 0
            assert int(dut.ram.i_wen.value) == (
                addr < 112 and data is not None and bool(sel & (1 << beat))
            )
            assert int(dut.ram.i_ren.value) == (addr < 112 and data is None)
            await tick(dut)
        assert int(dut.o_wb_ack.value) == 1
        if data is None:
            base = addr & ~3
            expected = int.from_bytes(firmware[base:base + 4], "little") if addr < 112 else 0
            assert int(dut.o_wb_rdt.value) == expected, f"word read at {addr:#x}, stall={stall}"
        elif addr < 112:
            for lane in range(4):
                if sel & (1 << lane):
                    firmware[(addr & ~3) + lane] = (data >> (lane * 8)) & 255
        dut.i_wb_stb.value = 0
        await tick(dut)
        assert int(dut.o_wb_ack.value) == 0

    for addr in range(0, 112, 4):
        for beat in range(4):
            await word(addr, stall=beat)
    # Address 0x6f selects lane 3 of the last word. Exercise every SEL mask
    # with data that differs from the current value in all four lanes.
    for sel in range(16):
        previous = int.from_bytes(firmware[-4:], "little")
        await word(0x6F, data=previous ^ 0xFFFFFFFF, sel=sel)
        await word(0x6F)
    for addr in [0x70, 0x7F, 0x80, 0xFF, 0x100, 0x1006F, 0x3FFFFF80, 0x80000000]:
        await word(addr, data=0xDEADBEEF)
        await word(addr)

    for addr in range(0, 112, 4):
        await word(addr)
    for index, data in enumerate(registers):
        dut.i_rf_ren.value = 1
        dut.i_rf_raddr.value = index
        await tick(dut)
        assert int(dut.o_rf_rdata.value) == (0 if index < 4 else data), f"RF byte {index}"
    dut._log.info("%d RF bytes and 112 interrupted word reads passed", rf_size)

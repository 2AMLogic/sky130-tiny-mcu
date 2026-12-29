"""The program must reach its result store before the cycle budget expires."""
import cocotb
from cocotb.triggers import RisingEdge


@cocotb.test()
async def program_stores_sum(dut):
    for _ in range(1000):
        await RisingEdge(dut.i_clk)
        if dut.i_wb_ext_ack.value == 1:
            assert dut.o_wb_ext_we.value == 1
            assert int(dut.o_wb_ext_adr.value) == 0x40000000
            assert int(dut.o_wb_ext_sel.value) == 0b1111
            assert int(dut.o_wb_ext_dat.value) == 42
            return
    raise AssertionError("no result store in 1000 clocks")

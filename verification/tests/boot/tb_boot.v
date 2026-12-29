// Bench wrapper: boot_top plus a stand-in for the GPIO registers (cleared by
// core_rst, as decision 0004 requires of their owner). `force_gpio` replaces
// the stand-in with bench values, to test the pin mux against a worst case.
`timescale 1ns/1ps
module tb_boot (
    input  wire       clk,
    input  wire       reset_n,
    input  wire       uart_rx,
    input  wire       flash_cipo,
    output wire [3:0] pad_out,
    output wire [3:0] pad_oe,
    output wire       loader_owns_ram,
    output wire       mem_we,
    output wire [7:0] mem_addr,
    output wire [7:0] mem_wdata,
    output wire       core_rst,
    input  wire       force_gpio,
    input  wire [3:0] f_out,
    input  wire [3:0] f_oe,
    input  wire [1:0] f_pinmux,
    input  wire       uart_tx
);
    reg [3:0] r_out, r_oe;
    reg [1:0] r_pinmux;

    always @(posedge clk or posedge core_rst)
        if (core_rst) begin
            r_out <= 4'd0; r_oe <= 4'd0; r_pinmux <= 2'd0;
        end

    boot_top dut (
        .clk(clk), .reset_n(reset_n), .uart_rx(uart_rx),
        .flash_cipo(flash_cipo), .pad_out(pad_out), .pad_oe(pad_oe),
        .loader_owns_ram(loader_owns_ram), .mem_we(mem_we),
        .mem_addr(mem_addr), .mem_wdata(mem_wdata), .core_rst(core_rst),
        .gpio_out(force_gpio ? f_out : r_out),
        .gpio_oe(force_gpio ? f_oe : r_oe),
        .uart_tx_sel(force_gpio ? f_pinmux[0] : r_pinmux[0]),
        .ext_clk_sel(force_gpio ? f_pinmux[1] : r_pinmux[1]),
        .uart_tx(uart_tx));
endmodule

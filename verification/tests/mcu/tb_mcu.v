// Board around the MCU top: pad resolution, CS# pull-up and a contact input
// on GPIO0. The flash model and UART host drive flash_cipo and uart_rx.
`timescale 1ns/1ps
module tb_mcu (
    input  wire       reset_n,
    input  wire       uart_rx,
    input  wire       flash_cipo,
    input  wire       contact,      // board drive on pin 3 when the MCU is not
    output wire       clk,
    output wire [3:0] pad_out,
    output wire [3:0] pad_oe
);
    // Pin 3 contact, pin 4 pull-up, pin 5 pulled low, pin 6 flash DO.
    wire [3:0] board = {flash_cipo, 1'b0, 1'b1, contact};
    wire [3:0] pad_in = (pad_oe & pad_out) | (~pad_oe & board);

    tiny_mcu dut (
        .reset_n(reset_n), .uart_rx(uart_rx), .pad_in(pad_in),
        .pad_out(pad_out), .pad_oe(pad_oe)
    );
    assign clk = dut.clk;
endmodule

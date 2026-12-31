// Deterministic stand-in for rtl/ring_oscillator.v: nominal 16 MHz.
`timescale 1ns/1ps
module ring_oscillator (output reg clk);
    initial clk = 1'b0;
    always #31.25 clk = !clk;
endmodule

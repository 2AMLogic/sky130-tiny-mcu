// Reset synchronizer: asynchronous assertion, two-flop release (decision 0005).
`default_nettype none
module reset_sync (
    input  wire clk,
    input  wire reset_n,  // pin 8, asynchronous, active low
    output wire rst_n     // asserted with reset_n, released on the 2nd rising edge
);
    reg [1:0] sync;

    always @(posedge clk or negedge reset_n)
        if (!reset_n) sync <= 2'b00;
        else          sync <= {sync[0], 1'b1};

    assign rst_n = sync[1];
endmodule
`default_nettype wire

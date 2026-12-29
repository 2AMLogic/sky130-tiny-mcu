// Free-running 32-bit counter with one compare register (0004 item 1).
module periph_timer (
    input  wire        clk,
    input  wire        rst,
    input  wire [3:0]  i_wr_compare, // per byte lane
    input  wire [31:0] i_wdata,
    output reg  [31:0] o_count,
    output reg  [31:0] o_compare,    // no reset: software writes it before use
    output reg         o_irq
);
    wire [31:0] diff = o_count - o_compare;

    always @(posedge clk or posedge rst)
        if (rst) begin
            o_count <= 32'd0;
            o_irq   <= 1'b0;
        end else begin
            o_count <= o_count + 32'd1;
            o_irq   <= !diff[31]; // signed32(COUNT - COMPARE) >= 0
        end

    integer i;
    always @(posedge clk)
        for (i = 0; i < 4; i = i + 1)
            if (i_wr_compare[i]) o_compare[8*i +: 8] <= i_wdata[8*i +: 8];
endmodule

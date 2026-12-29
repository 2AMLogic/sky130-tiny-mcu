// 256 rows of eight latches with one registered read port. Both ports sample
// requests on the rising edge. The selected byte opens on the following low
// phase, after the captured write address has had a half-cycle to settle.
`default_nettype none
module latch_ram (
    input  wire       i_clk,
    input  wire       i_wen,
    input  wire [7:0] i_waddr,
    input  wire [7:0] i_wdata,
    input  wire       i_ren,
    input  wire [7:0] i_raddr,
    output reg  [7:0] o_rdata
);
    reg       write_pending;
    reg [7:0] write_addr;
    reg [7:0] pending_data;
    reg [7:0] write_data;
    wire [7:0] bytes [0:255];

    always @(posedge i_clk) begin
        write_pending <= i_wen;
        write_addr <= i_waddr;
        pending_data <= i_wdata;
        if (i_ren)
            o_rdata <= bytes[i_raddr];
    end

    // Change the latch D bus at opening, a half-cycle away from closure.
    // At consecutive writes the closing row still sees its own data.
    always @(negedge i_clk)
        write_data <= pending_data;

    genvar index;
    generate for (index = 0; index < 256; index = index + 1) begin : row
        latch_byte byte_latches (
            .i_clk(i_clk), .i_select(write_pending && write_addr == index),
            .i_data(write_data), .o_data(bytes[index])
        );
    end endgenerate
endmodule
// Keep the clock qualification local to each row, after the address decoder.
(* keep_hierarchy = "yes" *)
module latch_byte (
    input wire i_clk,
    input wire i_select,
    input wire [7:0] i_data,
    output reg [7:0] o_data
);
    wire gate = !i_clk && i_select;
    always @* begin
        if (gate)
            o_data <= i_data;
    end
endmodule
`default_nettype wire

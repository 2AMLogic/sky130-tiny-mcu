// Four GPIOs and the pin mux (0004 items 3-4, 0005). Bit n is package pin n+3.
module periph_gpio (
    input  wire       clk,
    input  wire       rst,
    input  wire       i_wr_out,
    input  wire       i_wr_oe,
    input  wire       i_wr_pinmux,
    input  wire [3:0] i_wdata,
    output reg  [3:0] o_out,
    output reg  [3:0] o_oe,
    output reg  [3:0] o_in,       // second synchronizer stage
    output reg  [1:0] o_pinmux,   // [0] UART TX on pin 5, [1] external clock
    input  wire       i_uart_tx,
    input  wire [3:0] i_pad,
    output wire [3:0] o_pad,
    output wire [3:0] o_pad_oe
);
    // Asynchronous clear releases the pads even with no clock (0005).
    always @(posedge clk or posedge rst)
        if (rst) begin
            o_out    <= 4'd0;
            o_oe     <= 4'd0;
            o_pinmux <= 2'd0;
        end else begin
            if (i_wr_out)    o_out    <= i_wdata;
            if (i_wr_oe)     o_oe     <= i_wdata;
            if (i_wr_pinmux) o_pinmux <= i_wdata[1:0];
        end

    reg [3:0] in_meta;
    always @(posedge clk) begin
        in_meta <= i_pad;
        o_in    <= in_meta;
    end

    assign o_pad    = {o_out[3], o_pinmux[0] ? i_uart_tx : o_out[2], o_out[1:0]};
    assign o_pad_oe = {o_oe[3], o_pinmux[0] || o_oe[2], o_oe[1],
                       o_oe[0] && !o_pinmux[1]};
endmodule

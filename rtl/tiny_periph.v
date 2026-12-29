// Timer, UART and GPIO/pin mux behind one Servile extension port
// (spec/decisions/0004-peripherals.md; pins per 0005).
//
// Bus: the Servile extension Wishbone signals. Every strobe is acknowledged
// one clock later; side effects happen on the edge where stb and ack are both
// high. Addresses are word decoded (adr[1:0] ignored; SERV drives them zero)
// on all of adr[31:2], so aliases are unmapped. i_wb_sel gates writes per
// byte lane; a DATA read consumes whatever the lanes. Unmapped reads return
// zero and unmapped writes do nothing.
//
// rst asserts asynchronously and must deassert synchronously to clk (0005
// reset synchronizer, not part of this module).
//
// This module holds only the shared decode, acknowledge and read mux, so a
// hierarchical synthesis reports that cost separately from the three blocks.
module tiny_periph (
    input  wire        clk,
    input  wire        rst,

    input  wire [31:0] i_wb_adr,
    input  wire [31:0] i_wb_dat,
    input  wire [3:0]  i_wb_sel,
    input  wire        i_wb_we,
    input  wire        i_wb_stb,
    output wire [31:0] o_wb_rdt,
    output reg         o_wb_ack,

    output wire        o_timer_irq,

    input  wire        i_uart_rx,    // pin 7
    input  wire [3:0]  i_gpio,       // pad inputs, pins 3..6
    output wire [3:0]  o_gpio,       // pad output values
    output wire [3:0]  o_gpio_oe,    // pad output enables, 1 = drive
    output wire        o_ext_clk_sel // PINMUX[1]; clock switching is elsewhere
);
    always @(posedge clk or posedge rst)
        if (rst) o_wb_ack <= 1'b0;
        else     o_wb_ack <= i_wb_stb && !o_wb_ack;

    wire xfer   = i_wb_stb && o_wb_ack;
    wire window = i_wb_adr[31:12] == 20'h40000;
    wire [9:0] word = i_wb_adr[11:2];

    wire hit_data    = window && word == 10'h000;
    wire hit_status  = window && word == 10'h001;
    wire hit_divisor = window && word == 10'h002;
    wire hit_count   = window && word == 10'h040;
    wire hit_compare = window && word == 10'h041;
    wire hit_out     = window && word == 10'h080;
    wire hit_oe      = window && word == 10'h081;
    wire hit_in      = window && word == 10'h082;
    wire hit_pinmux  = window && word == 10'h083;

    wire [3:0] wr = {4{xfer && i_wb_we}} & i_wb_sel;

    wire [31:0] count, compare;
    wire [7:0]  rx_data;
    wire [2:0]  status;
    wire [15:0] divisor;
    wire [3:0]  gpio_out, gpio_oe, gpio_in;
    wire [1:0]  pinmux;
    wire        uart_tx;

    periph_timer timer (
        .clk(clk), .rst(rst),
        .i_wr_compare({4{hit_compare}} & wr),
        .i_wdata(i_wb_dat),
        .o_count(count), .o_compare(compare), .o_irq(o_timer_irq)
    );

    periph_uart uart (
        .clk(clk), .rst(rst),
        .i_wr_data(hit_data && wr[0]),
        .i_rd_data(hit_data && xfer && !i_wb_we),
        .i_wr_divisor({2{hit_divisor}} & wr[1:0]),
        .i_wdata(i_wb_dat[15:0]),
        .o_data(rx_data), .o_status(status), .o_divisor(divisor),
        .i_rx(i_uart_rx), .o_tx(uart_tx)
    );

    periph_gpio gpio (
        .clk(clk), .rst(rst),
        .i_wr_out(hit_out && wr[0]),
        .i_wr_oe(hit_oe && wr[0]),
        .i_wr_pinmux(hit_pinmux && wr[0]),
        .i_wdata(i_wb_dat[3:0]),
        .o_out(gpio_out), .o_oe(gpio_oe), .o_in(gpio_in), .o_pinmux(pinmux),
        .i_uart_tx(uart_tx),
        .i_pad(i_gpio), .o_pad(o_gpio), .o_pad_oe(o_gpio_oe)
    );

    assign o_ext_clk_sel = pinmux[1];

    assign o_wb_rdt =
          ({32{hit_data}}    & {24'b0, rx_data})
        | ({32{hit_status}}  & {29'b0, status})
        | ({32{hit_divisor}} & {16'b0, divisor})
        | ({32{hit_count}}   & count)
        | ({32{hit_compare}} & compare)
        | ({32{hit_out}}     & {28'b0, gpio_out})
        | ({32{hit_oe}}      & {28'b0, gpio_oe})
        | ({32{hit_in}}      & {28'b0, gpio_in})
        | ({32{hit_pinmux}}  & {30'b0, pinmux});
endmodule

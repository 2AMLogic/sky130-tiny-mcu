// Polled 8N1 UART (0004 item 2). DIVISOR is system clocks per serial bit.
//
// Neither direction has a bit counter: the shift register's own contents say
// when a frame ends, and a zero shift register means idle.
//
// The receiver samples once per bit, DIVISOR/2 clocks after the start edge
// and then every DIVISOR clocks. DIVISOR 1..15 is unsupported. A DATA write
// while DIVISOR is zero sends a frame with 65536-clock bits.
module periph_uart (
    input  wire        clk,
    input  wire        rst,
    input  wire        i_wr_data,
    input  wire        i_rd_data,    // acknowledged DATA read
    input  wire [1:0]  i_wr_divisor, // per byte lane
    input  wire [15:0] i_wdata,
    output wire [7:0]  o_data,       // zero when no byte is pending
    output wire [2:0]  o_status,     // {tx ready, rx ready, rx level}
    output reg  [15:0] o_divisor,
    input  wire        i_rx,
    output wire        o_tx
);
    always @(posedge clk or posedge rst)
        if (rst) o_divisor <= 16'd0;
        else begin
            if (i_wr_divisor[0]) o_divisor[7:0]  <= i_wdata[7:0];
            if (i_wr_divisor[1]) o_divisor[15:8] <= i_wdata[15:8];
        end

    // ---- transmit ---------------------------------------------------------
    // Loaded with {stop, data, start} and shifted right with zero fill, so it
    // reads zero exactly when the stop bit has had its full period.
    reg [9:0]  tx_shift;
    reg [15:0] tx_timer;
    wire       tx_busy = |tx_shift;
    wire       tx_tick = tx_timer == 16'd1;

    always @(posedge clk or posedge rst)
        if (rst)                        tx_shift <= 10'd0;
        else if (!tx_busy && i_wr_data) tx_shift <= {1'b1, i_wdata[7:0], 1'b0};
        else if (tx_busy && tx_tick)    tx_shift <= {1'b0, tx_shift[9:1]};

    always @(posedge clk)
        if (!tx_busy || tx_tick) tx_timer <= o_divisor;
        else                     tx_timer <= tx_timer - 16'd1;

    assign o_tx = tx_shift[0] || !tx_busy;

    // ---- receive ----------------------------------------------------------
    reg rx_meta, rx_sync, rx_prev;
    always @(posedge clk) begin
        rx_meta <= i_rx;
        rx_sync <= rx_meta;
        rx_prev <= rx_sync;
    end

    // A marker bit starts at the top and each sample shifts in above it:
    // 10'h200 before the start-bit sample; marker in bit 0, data in [9:2]
    // before the stop-bit sample.
    reg [9:0]  rx_shift;
    reg [15:0] rx_timer;
    wire       rx_busy  = |rx_shift;
    wire       rx_start = !rx_busy && rx_prev && !rx_sync;
    wire       rx_tick  = rx_busy && rx_timer == 16'd1;
    wire       rx_false_start = rx_shift == 10'h200 && rx_sync;
    wire       rx_done  = rx_tick && rx_shift[0] && rx_sync; // good stop bit

    always @(posedge clk or posedge rst)
        if (rst)                    rx_shift <= 10'd0;
        else if (o_divisor == 16'd0) rx_shift <= 10'd0;
        else if (rx_start)          rx_shift <= 10'h200;
        else if (rx_tick)
            rx_shift <= (rx_shift[0] || rx_false_start)
                        ? 10'd0 : {rx_sync, rx_shift[9:1]};

    always @(posedge clk)
        if (!rx_busy)     rx_timer <= {1'b0, o_divisor[15:1]};
        else if (rx_tick) rx_timer <= o_divisor;
        else              rx_timer <= rx_timer - 16'd1;

    // One-byte receive register. A full register keeps the older byte unless
    // it is being read on the same edge.
    reg [7:0] rx_data;
    reg       rx_ready;
    wire      rx_load = rx_done && (!rx_ready || i_rd_data);

    always @(posedge clk or posedge rst)
        if (rst)            rx_ready <= 1'b0;
        else if (rx_load)   rx_ready <= 1'b1;
        else if (i_rd_data) rx_ready <= 1'b0;

    always @(posedge clk)
        if (rx_load) rx_data <= rx_shift[9:2];

    assign o_data   = rx_ready ? rx_data : 8'd0;
    assign o_status = {!tx_busy, rx_ready, rx_sync};
endmodule

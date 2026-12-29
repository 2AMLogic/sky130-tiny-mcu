// Strap sample, SPI copy-boot and UART boot loader (decisions 0003 and 0005).
//
// Edge numbering: rst_n comes from reset_sync. Edge 1 is the first rising
// edge that sees rst_n high; the synchronized RX strap is sampled on edge 256
// and never again. A high strap copies 112 bytes from SPI flash, a low strap
// receives them over UART. `released` rises only after the last byte has
// been written and CS# has been high for GUARD cycles.
//
// SPI: mode 0, SCLK = clk / 2. COPI changes on the edge that lowers SCLK,
// CIPO is sampled on the edge that raises it. CIPO is not synchronized: the
// flash drives it in response to our own SCLK.
//
// UART: one `timer` is the strap counter, the idle qualifier, the training
// bit-period meter and the bit timer. A bit period of MIN_PERIOD to
// 2**BIT_W - 1 clock cycles is accepted.
`default_nettype none
module boot_loader #(
    parameter BIT_W      = 12,  // bit-period counter width (>= 8, holds 255)
    parameter MIN_PERIOD = 8,   // shortest accepted UART bit, in clk cycles
    parameter GUARD      = 2    // CS# high cycles before reselect / handoff (1..31)
) (
    input  wire       clk,
    input  wire       rst_n,      // from reset_sync
    input  wire       uart_rx,    // pin 7, asynchronous
    input  wire       flash_cipo, // pin 6 input

    output reg        sclk,
    output reg        cs_n,
    output wire       copi,
    output reg        spi_drive,  // drive SCLK and COPI pads (SPI path only)
    output reg        released,   // RAM, RF writes, fetch and core reset handoff

    output reg        mem_we,     // write on the rising edge that ends this cycle
    output wire [7:0] mem_addr,
    output wire [7:0] mem_wdata
);
    localparam [6:0] LAST_BYTE = 7'd111;

    localparam [3:0]
        S_STRAP     = 4'd0,
        S_SPI_SETUP = 4'd1,
        S_POLL_CMD  = 4'd2,   // 05h
        S_POLL_STAT = 4'd3,   // status bytes until BUSY = 0
        S_GAP       = 4'd4,   // deselect between 05h and 03h
        S_READ_CMD  = 4'd5,   // 03h + 24-bit address 0
        S_READ_DATA = 4'd6,
        S_U_IDLE    = 4'd7,   // 16 consecutive high samples
        S_U_ARM     = 4'd8,   // wait for the training start edge
        S_U_MEAS    = 4'd9,   // count the training start bit
        S_U_BITS    = 4'd10,  // sample start / data / stop
        S_U_WAIT    = 4'd11,  // wait for a payload start edge
        S_HOLD      = 4'd12,  // CS# high and settling before handoff
        S_DONE      = 4'd13;

    reg [3:0]       state;
    reg [BIT_W-1:0] timer;
    reg [BIT_W-1:0] period;
    reg [4:0]       bitcnt;
    reg [6:0]       addr;
    reg [7:0]       shift;
    reg             training;
    reg [1:0]       rx_sync;  // free-running; flushed long before edge 256

    wire rx = rx_sync[1];

    always @(posedge clk) rx_sync <= {rx_sync[0], uart_rx};

    assign mem_addr  = {1'b0, addr};
    assign mem_wdata = shift;
    // 05h: bits 5 and 7 of the opcode. 03h 000000h: bits 6 and 7 of 32.
    assign copi = (state == S_POLL_CMD && (bitcnt == 5'd5 || bitcnt == 5'd7)) ||
                  (state == S_READ_CMD && (bitcnt == 5'd6 || bitcnt == 5'd7));

    // Datapath: no reset, always written before it is used.
    wire spi_shifting = state == S_POLL_STAT || state == S_READ_DATA;
    wire uart_sample  = state == S_U_BITS && timer == 1;

    always @(posedge clk) begin
        if (spi_shifting && !sclk)
            shift <= {shift[6:0], flash_cipo};                 // MSB first
        else if (uart_sample && bitcnt >= 5'd1 && bitcnt <= 5'd8)
            shift <= {rx, shift[7:1]};                         // LSB first
        if (state == S_U_MEAS && rx)
            period <= timer;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state     <= S_STRAP;
            timer     <= {BIT_W{1'b0}};
            bitcnt    <= 5'd0;
            addr      <= 7'd0;
            training  <= 1'b0;
            sclk      <= 1'b0;
            cs_n      <= 1'b1;
            spi_drive <= 1'b0;
            released  <= 1'b0;
            mem_we    <= 1'b0;
        end else begin
            case (state)
                S_STRAP: begin
                    timer <= timer + 1'b1;
                    if (timer == 255) begin  // edge 256
                        timer     <= {BIT_W{1'b0}};
                        spi_drive <= rx;
                        state     <= rx ? S_SPI_SETUP : S_U_IDLE;
                    end
                end

                S_SPI_SETUP: begin  // SCLK already driven low; now select
                    cs_n  <= 1'b0;
                    state <= S_POLL_CMD;
                end

                S_POLL_CMD, S_POLL_STAT, S_READ_CMD, S_READ_DATA: begin
                    sclk <= !sclk;
                    if (!sclk) begin
                        if (state == S_READ_DATA && bitcnt == 5'd7)
                            mem_we <= 1'b1;
                    end else begin
                        bitcnt <= bitcnt + 5'd1;
                        if (state == S_POLL_CMD && bitcnt == 5'd7) begin
                            bitcnt <= 5'd0;
                            state  <= S_POLL_STAT;
                        end
                        if (state == S_POLL_STAT && bitcnt == 5'd7) begin
                            bitcnt <= 5'd0;
                            if (!shift[0]) state <= S_GAP;
                        end
                        if (state == S_READ_CMD && bitcnt == 5'd31) begin
                            bitcnt <= 5'd0;
                            state  <= S_READ_DATA;
                        end
                        if (state == S_READ_DATA && bitcnt == 5'd7)
                            bitcnt <= 5'd0;
                    end
                end

                // CS# rises one cycle after the last SCLK fall, then stays
                // high for GUARD cycles.
                S_GAP, S_HOLD: begin
                    cs_n   <= 1'b1;
                    bitcnt <= bitcnt + 5'd1;
                    if (bitcnt == GUARD) begin
                        bitcnt <= 5'd0;
                        if (state == S_GAP) begin
                            cs_n  <= 1'b0;
                            state <= S_READ_CMD;
                        end else begin
                            released <= 1'b1;
                            state    <= S_DONE;
                        end
                    end
                end

                S_U_IDLE: begin
                    addr  <= 7'd0;
                    timer <= rx ? timer + 1'b1 : {BIT_W{1'b0}};
                    if (rx && timer == 15) state <= S_U_ARM;
                end

                S_U_ARM:
                    if (!rx) begin
                        timer <= 1;
                        state <= S_U_MEAS;
                    end

                S_U_MEAS:
                    if (!rx) begin
                        if (&timer) begin
                            timer <= {BIT_W{1'b0}};
                            state <= S_U_IDLE;
                        end else
                            timer <= timer + 1'b1;
                    end else if (timer < MIN_PERIOD) begin
                        timer <= {BIT_W{1'b0}};
                        state <= S_U_IDLE;
                    end else begin
                        timer    <= timer >> 1;  // middle of bit 0
                        bitcnt   <= 5'd1;
                        training <= 1'b1;
                        state    <= S_U_BITS;
                    end

                S_U_WAIT:
                    if (!rx) begin
                        timer  <= period >> 1;   // middle of the start bit
                        bitcnt <= 5'd0;
                        state  <= S_U_BITS;
                    end

                S_U_BITS:
                    if (!uart_sample)
                        timer <= timer - 1'b1;
                    else begin
                        timer  <= period;
                        bitcnt <= bitcnt + 5'd1;
                        if ((bitcnt == 5'd0 && rx) ||                  // start
                            (bitcnt == 5'd9 && !rx) ||                 // stop
                            (training && bitcnt != 5'd9 &&
                             rx != bitcnt[0])) begin                   // 55h
                            timer  <= {BIT_W{1'b0}};
                            bitcnt <= 5'd0;
                            state  <= S_U_IDLE;
                        end else if (bitcnt == 5'd9) begin
                            bitcnt   <= 5'd0;
                            training <= 1'b0;
                            mem_we   <= !training;
                            state    <= S_U_WAIT;
                        end
                    end

                default: ;  // S_DONE
            endcase

            // The write in flight completes on this edge.
            if (mem_we) begin
                mem_we <= 1'b0;
                addr   <= addr + 7'd1;
                if (addr == LAST_BYTE) begin
                    bitcnt <= 5'd0;
                    state  <= S_HOLD;
                end
            end
        end
    end
endmodule
`default_nettype wire

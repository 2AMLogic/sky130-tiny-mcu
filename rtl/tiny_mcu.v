// The MCU top: SERV wrapper, shared latch memory, peripherals and boot block
// on one clock. Pad cells are not instantiated; pins 3 to 6 are exposed as
// input, output value and output enable (index 0 = pin 3).
//
// The clock is the ring oscillator. The package-pin clock fallback (decision
// 0005) is not implemented here: PINMUX[1] only forces GPIO0 to input.
`default_nettype none
module tiny_mcu (
    input  wire       reset_n,  // pin 8, asynchronous, active low
    input  wire       uart_rx,  // pin 7: strap, UART load and console input
    input  wire [3:0] pad_in,   // pins 3..6
    output wire [3:0] pad_out,
    output wire [3:0] pad_oe
);
    wire clk;
    ring_oscillator u_ring (.clk(clk));

    wire        core_rst;  // also loader ownership of the RAM
    wire        boot_we;
    wire [7:0]  boot_addr, boot_data;
    wire [3:0]  gpio_out, gpio_oe;

    // tiny_periph already applies PINMUX (UART TX on pin 5, GPIO0 forced to
    // input), so the boot pin mux gets resolved values and its own two
    // function selects stay off.
    boot_top u_boot (
        .clk(clk), .reset_n(reset_n), .uart_rx(uart_rx),
        .flash_cipo(pad_in[3]), .pad_out(pad_out), .pad_oe(pad_oe),
        .loader_owns_ram(), .mem_we(boot_we), .mem_addr(boot_addr),
        .mem_wdata(boot_data), .core_rst(core_rst),
        .gpio_out(gpio_out), .gpio_oe(gpio_oe),
        .uart_tx_sel(1'b0), .ext_clk_sel(1'b0), .uart_tx(1'b1)
    );

    wire [31:0] mem_adr, mem_dat, mem_rdt, ext_adr, ext_dat, ext_rdt;
    wire [3:0]  mem_sel, ext_sel;
    wire        mem_we, mem_stb, mem_ack, ext_we, ext_stb, ext_ack;
    wire [6:0]  rf_waddr, rf_raddr;
    wire [7:0]  rf_wdata, rf_rdata;
    wire        rf_wen, rf_ren;

    tiny_mcu_core u_core (
        .i_clk(clk), .i_rst(core_rst),
        .o_wb_mem_adr(mem_adr), .o_wb_mem_dat(mem_dat),
        .o_wb_mem_sel(mem_sel), .o_wb_mem_we(mem_we),
        .o_wb_mem_stb(mem_stb), .i_wb_mem_rdt(mem_rdt),
        .i_wb_mem_ack(mem_ack),
        .o_wb_ext_adr(ext_adr), .o_wb_ext_dat(ext_dat),
        .o_wb_ext_sel(ext_sel), .o_wb_ext_we(ext_we),
        .o_wb_ext_stb(ext_stb), .i_wb_ext_rdt(ext_rdt),
        .i_wb_ext_ack(ext_ack),
        .o_rf_waddr(rf_waddr), .o_rf_wdata(rf_wdata), .o_rf_wen(rf_wen),
        .o_rf_raddr(rf_raddr), .i_rf_rdata(rf_rdata), .o_rf_ren(rf_ren)
    );

    mcu_memory #(.RF_REGS(32)) u_mem (
        .i_clk(clk), .i_rst(core_rst),
        .i_wb_adr(mem_adr), .i_wb_dat(mem_dat), .i_wb_sel(mem_sel),
        .i_wb_we(mem_we), .i_wb_stb(mem_stb),
        .o_wb_rdt(mem_rdt), .o_wb_ack(mem_ack),
        .i_rf_waddr(rf_waddr), .i_rf_wdata(rf_wdata), .i_rf_wen(rf_wen),
        .i_rf_raddr(rf_raddr), .i_rf_ren(rf_ren), .o_rf_rdata(rf_rdata),
        .i_boot_addr(boot_addr), .i_boot_data(boot_data), .i_boot_we(boot_we)
    );

    tiny_periph u_periph (
        .clk(clk), .rst(core_rst),
        .i_wb_adr(ext_adr), .i_wb_dat(ext_dat), .i_wb_sel(ext_sel),
        .i_wb_we(ext_we), .i_wb_stb(ext_stb),
        .o_wb_rdt(ext_rdt), .o_wb_ack(ext_ack),
        .o_timer_irq(),  // the CSR-free core takes no interrupt
        .i_uart_rx(uart_rx), .i_gpio(pad_in),
        .o_gpio(gpio_out), .o_gpio_oe(gpio_oe), .o_ext_clk_sel()
    );
endmodule
`default_nettype wire

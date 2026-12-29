// Reset sequence, boot loaders and pin handoff. `clk` is the ROSC.
`default_nettype none
module boot_top (
    input  wire       clk,
    input  wire       reset_n,
    input  wire       uart_rx,
    input  wire       flash_cipo,
    output wire [3:0] pad_out,      // pins 3..6, see boot_pin_mux
    output wire [3:0] pad_oe,

    // RAM write port: the loader owns it while loader_owns_ram is high.
    output wire       loader_owns_ram,
    output wire       mem_we,
    output wire [7:0] mem_addr,
    output wire [7:0] mem_wdata,

    // High until handoff: holds the core, RF writes, fetches and GPIO regs.
    output wire       core_rst,

    input  wire [3:0] gpio_out,
    input  wire [3:0] gpio_oe,
    input  wire       uart_tx_sel,
    input  wire       ext_clk_sel,
    input  wire       uart_tx
);
    wire rst_n, sclk, cs_n, copi, spi_drive, released;

    reset_sync u_reset (.clk(clk), .reset_n(reset_n), .rst_n(rst_n));

    boot_loader u_loader (
        .clk(clk), .rst_n(rst_n), .uart_rx(uart_rx), .flash_cipo(flash_cipo),
        .sclk(sclk), .cs_n(cs_n), .copi(copi), .spi_drive(spi_drive),
        .released(released),
        .mem_we(mem_we), .mem_addr(mem_addr), .mem_wdata(mem_wdata));

    boot_pin_mux u_pins (
        .released(released), .sclk(sclk), .cs_n(cs_n), .copi(copi),
        .spi_drive(spi_drive), .gpio_out(gpio_out), .gpio_oe(gpio_oe),
        .uart_tx_sel(uart_tx_sel), .ext_clk_sel(ext_clk_sel),
        .uart_tx(uart_tx), .pad_out(pad_out), .pad_oe(pad_oe));

    assign loader_owns_ram = !released;
    assign core_rst        = !released;
endmodule
`default_nettype wire

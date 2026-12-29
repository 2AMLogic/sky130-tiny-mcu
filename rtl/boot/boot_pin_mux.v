// Pins 3 to 6: loader ownership before `released`, GPIO / UART TX after
// (decision 0005). The GPIO OUT, OE and PINMUX registers are not here; their
// owner must clear them while core_rst is high (decision 0004).
//
// Index 0 = pin 3 (SCLK/GPIO0), 1 = pin 4 (CS#/GPIO1),
//       2 = pin 5 (COPI/GPIO2/TX), 3 = pin 6 (CIPO/GPIO3).
`default_nettype none
module boot_pin_mux (
    input  wire       released,
    input  wire       sclk,
    input  wire       cs_n,
    input  wire       copi,
    input  wire       spi_drive,

    input  wire [3:0] gpio_out,
    input  wire [3:0] gpio_oe,
    input  wire       uart_tx_sel,  // PINMUX bit 0
    input  wire       ext_clk_sel,  // PINMUX bit 1: forces GPIO0 to input
    input  wire       uart_tx,

    output wire [3:0] pad_out,
    output wire [3:0] pad_oe
);
    assign pad_out[0] = released ? gpio_out[0] : sclk;
    assign pad_oe[0]  = released ? gpio_oe[0] && !ext_clk_sel : spi_drive;

    // The CS# value stays 1 unless GPIO actually drives it, so the handoff
    // cannot put a low on the pad while the output enable is turning off.
    assign pad_out[1] = released ? gpio_out[1] || !gpio_oe[1] : cs_n;
    assign pad_oe[1]  = released ? gpio_oe[1] : 1'b1;

    assign pad_out[2] = released ? (uart_tx_sel ? uart_tx : gpio_out[2]) : copi;
    assign pad_oe[2]  = released ? gpio_oe[2] || uart_tx_sel : spi_drive;

    assign pad_out[3] = gpio_out[3];
    assign pad_oe[3]  = released && gpio_oe[3];  // never driven by the loader
endmodule
`default_nettype wire

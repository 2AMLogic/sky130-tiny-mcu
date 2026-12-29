// Ratified CSR-free SERV configuration (spec decision 0001).
// Memory, extension devices and RF byte storage connect outside this module.
`default_nettype none
module tiny_mcu_core (
    input  wire        i_clk,
    input  wire        i_rst,

    output wire [31:0] o_wb_mem_adr,
    output wire [31:0] o_wb_mem_dat,
    output wire [3:0]  o_wb_mem_sel,
    output wire        o_wb_mem_we,
    output wire        o_wb_mem_stb,
    input  wire [31:0] i_wb_mem_rdt,
    input  wire        i_wb_mem_ack,

    output wire [31:0] o_wb_ext_adr,
    output wire [31:0] o_wb_ext_dat,
    output wire [3:0]  o_wb_ext_sel,
    output wire        o_wb_ext_we,
    output wire        o_wb_ext_stb,
    input  wire [31:0] i_wb_ext_rdt,
    input  wire        i_wb_ext_ack,

    output wire [6:0]  o_rf_waddr,
    output wire [7:0]  o_rf_wdata,
    output wire        o_rf_wen,
    output wire [6:0]  o_rf_raddr,
    input  wire [7:0]  i_rf_rdata,
    output wire        o_rf_ren
);
    servile #(
        .width(1),
        .rf_width(8),
        .with_csr(1'b0),
        .with_c(1'b0),
        .with_mdu(1'b0)
    ) core (
        .i_clk(i_clk), .i_rst(i_rst), .i_timer_irq(1'b0),
        .o_wb_mem_adr(o_wb_mem_adr), .o_wb_mem_dat(o_wb_mem_dat),
        .o_wb_mem_sel(o_wb_mem_sel), .o_wb_mem_we(o_wb_mem_we),
        .o_wb_mem_stb(o_wb_mem_stb), .i_wb_mem_rdt(i_wb_mem_rdt),
        .i_wb_mem_ack(i_wb_mem_ack),
        .o_wb_ext_adr(o_wb_ext_adr), .o_wb_ext_dat(o_wb_ext_dat),
        .o_wb_ext_sel(o_wb_ext_sel), .o_wb_ext_we(o_wb_ext_we),
        .o_wb_ext_stb(o_wb_ext_stb), .i_wb_ext_rdt(i_wb_ext_rdt),
        .i_wb_ext_ack(i_wb_ext_ack),
        .o_rf_waddr(o_rf_waddr), .o_rf_wdata(o_rf_wdata), .o_rf_wen(o_rf_wen),
        .o_rf_raddr(o_rf_raddr), .i_rf_rdata(i_rf_rdata), .o_rf_ren(o_rf_ren)
    );
endmodule
`default_nettype wire

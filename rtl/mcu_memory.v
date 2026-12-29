// Memory-side ports of Servile (rf_width=8) and the reset-time boot loader.
`default_nettype none
module mcu_memory #(
    parameter RF_REGS = 32  // 36 in the CSR evaluation build
) (
    input  wire             i_clk,
    input  wire             i_rst,
    input  wire [31:0]      i_wb_adr,
    input  wire [31:0]      i_wb_dat,
    input  wire [3:0]       i_wb_sel,
    input  wire             i_wb_we,
    input  wire             i_wb_stb,
    output wire [31:0]      o_wb_rdt,
    output wire             o_wb_ack,
    input  wire [$clog2(4*RF_REGS)-1:0] i_rf_waddr,
    input  wire [7:0]       i_rf_wdata,
    input  wire             i_rf_wen,
    input  wire [$clog2(4*RF_REGS)-1:0] i_rf_raddr,
    input  wire             i_rf_ren,
    output wire [7:0]       o_rf_rdata,
    input  wire [7:0]       i_boot_addr,
    input  wire [7:0]       i_boot_data,
    input  wire             i_boot_we
);
    localparam FIRMWARE_BYTES = 112;
    wire firmware = i_wb_adr < FIRMWARE_BYTES;
    wire [31:0] bus_data;
    wire bus_ack;
    reg unmapped_ack;
    always @(posedge i_clk)
        unmapped_ack <= !i_rst && i_wb_stb && !firmware && !unmapped_ack;

    assign o_wb_ack = bus_ack || unmapped_ack;
    assign o_wb_rdt = unmapped_ack ? 32'b0 : bus_data;

    wire [7:0] waddr, wdata, raddr, rdata;
    wire wen, ren;
    servile_rf_mem_if #(.depth(256), .rf_regs(RF_REGS)) adapter (
        .i_clk(i_clk), .i_rst(i_rst),
        .i_waddr(i_rf_waddr), .i_wdata(i_rf_wdata), .i_wen(i_rf_wen),
        .i_raddr(i_rf_raddr), .i_ren(i_rf_ren), .o_rdata(o_rf_rdata),
        .i_wb_adr(i_wb_adr[7:2]), .i_wb_dat(i_wb_dat), .i_wb_sel(i_wb_sel),
        .i_wb_we(i_wb_we), .i_wb_stb(i_wb_stb && firmware && !i_rst),
        .o_wb_rdt(bus_data), .o_wb_ack(bus_ack),
        .o_sram_waddr(waddr), .o_sram_wdata(wdata), .o_sram_wen(wen),
        .o_sram_raddr(raddr), .i_sram_rdata(rdata), .o_sram_ren(ren)
    );

    latch_ram ram (
        .i_clk(i_clk),
        .i_wen(i_rst ? (i_boot_we && i_boot_addr < FIRMWARE_BYTES) : wen),
        .i_waddr(i_rst ? i_boot_addr : waddr),
        .i_wdata(i_rst ? i_boot_data : wdata),
        .i_ren(!i_rst && !wen && ren), .i_raddr(raddr), .o_rdata(rdata)
    );
endmodule
`default_nettype wire

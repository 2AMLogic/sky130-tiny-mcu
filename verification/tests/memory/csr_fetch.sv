// Consecutive RF-backed CSR operations on the pinned CPU. Load the program
// through the reset-time port. Observe the fetch stalls and both signature stores.
`timescale 1ns/1ps
module csr_fetch;
    reg clk = 0, rst = 1, load = 0;
    always #10 clk = !clk;
    reg [7:0] addr, data;
    wire [31:0] adr, wdt, rdt;
    wire [3:0] sel;
    wire we, stb, ack, rf_we, rf_re;
    wire [7:0] wa, ra, wd, rd;
    servile #(.width(1), .rf_width(8), .with_csr(1)) cpu (
        .i_clk(clk), .i_rst(rst), .i_timer_irq(1'b0),
        .o_wb_mem_adr(adr), .o_wb_mem_dat(wdt), .o_wb_mem_sel(sel),
        .o_wb_mem_we(we), .o_wb_mem_stb(stb), .i_wb_mem_rdt(rdt), .i_wb_mem_ack(ack),
        .i_wb_ext_ack(1'b0), .i_wb_ext_rdt(32'b0),
        .o_rf_waddr(wa), .o_rf_wdata(wd), .o_rf_wen(rf_we),
        .o_rf_raddr(ra), .o_rf_ren(rf_re), .i_rf_rdata(rd)
    );
    mcu_memory #(.RF_REGS(36)) mem (
        .i_clk(clk), .i_rst(rst),
        .i_wb_adr(adr), .i_wb_dat(wdt), .i_wb_sel(sel), .i_wb_we(we),
        .i_wb_stb(stb), .o_wb_rdt(rdt), .o_wb_ack(ack),
        .i_rf_waddr(wa), .i_rf_wdata(wd), .i_rf_wen(rf_we),
        .i_rf_raddr(ra), .i_rf_ren(rf_re), .o_rf_rdata(rd),
        .i_boot_addr(addr), .i_boot_data(data), .i_boot_we(load)
    );

    reg [31:0] image [0:7];
    initial begin
        image[0] = 32'h05500093; // addi x1, x0, 85
        image[1] = 32'h05a00193; // addi x3, x0, 90
        image[2] = 32'h34009073; // csrw mscratch, x1
        image[3] = 32'h34019173; // csrrw x2, mscratch, x3
        image[4] = 32'h34002273; // csrr x4, mscratch
        image[5] = 32'h06202223; // sw x2, 100(x0)
        image[6] = 32'h06402423; // sw x4, 104(x0)
        image[7] = 32'h0000006f; // j .
        for (int i = 0; i < 32; i++) begin
            @(negedge clk);
            load = 1;
            addr = i;
            data = image[i/4][8*(i%4) +: 8];
        end
        @(negedge clk);
        load = 0;
        rst = 0;
        repeat (2000) @(posedge clk);
        $fatal(1, "timed out waiting for CSR signature");
    end

    integer stalls = 0;
    reg first_store = 0;
    always @(posedge clk) if (!rst) begin
        if (mem.wen && mem.ren) $fatal(1, "overlapping array requests");
        if (stb && !we && !ack && rf_we && (adr == 12 || adr == 16 || adr == 20))
            stalls <= stalls + 1;
        if (stb && we && ack) begin
            if (sel !== 4'hf) $fatal(1, "partial signature store");
            case (adr)
                100: begin
                    if (wdt !== 85) $fatal(1, "first CSR value %h", wdt);
                    first_store <= 1;
                end
                104: begin
                    if (!first_store || wdt !== 90 || stalls == 0)
                        $fatal(1, "second CSR value %h, stalls=%d", wdt, stalls);
                    $display("consecutive CSR instructions: stores=85,90 fetch stalls=%0d PASS", stalls);
                    $finish;
                end
                default: $fatal(1, "unexpected store at %h", adr);
            endcase
        end
    end
endmodule

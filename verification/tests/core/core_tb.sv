// Simulation-only memories. The large ISA images and the private RF never
// enter the synthesis source list.
`timescale 1ns/1ps
module core_tb #(parameter MEM_BYTES = 256);
    reg i_clk = 0;
    reg i_rst = 1;
    always #5 i_clk = ~i_clk;
    initial begin
        repeat (4) @(negedge i_clk);
        i_rst = 0;
    end

    wire [31:0] o_wb_mem_adr, o_wb_mem_dat, o_wb_ext_adr, o_wb_ext_dat;
    wire [3:0] o_wb_mem_sel, o_wb_ext_sel;
    wire o_wb_mem_we, o_wb_mem_stb, o_wb_ext_we, o_wb_ext_stb;
    reg [31:0] i_wb_mem_rdt;
    reg i_wb_mem_ack = 0;
    // Simulation has no external devices. Unmapped reads return zero.
    wire [31:0] i_wb_ext_rdt = 0;
    wire i_wb_ext_ack = o_wb_ext_stb;
    wire [6:0] o_rf_waddr, o_rf_raddr;
    wire [7:0] o_rf_wdata, i_rf_rdata;
    wire o_rf_wen, o_rf_ren;
    tiny_mcu_core dut (.*);
    serv_rf_ram #(.width(8), .csr_regs(0)) rf (
        .i_clk(i_clk), .i_waddr(o_rf_waddr), .i_wdata(o_rf_wdata), .i_wen(o_rf_wen),
        .i_raddr(o_rf_raddr), .i_ren(o_rf_ren), .o_rdata(i_rf_rdata)
    );

    reg [31:0] mem [0:MEM_BYTES/4-1];
    wire [$clog2(MEM_BYTES)-3:0] word_addr = o_wb_mem_adr[$clog2(MEM_BYTES)-1:2];
    string firmware;
    integer words;
    initial begin
        if (!$value$plusargs("firmware=%s", firmware) ||
            !$value$plusargs("words=%d", words) || words < 1 || words > MEM_BYTES/4)
            $fatal(1, "expected +firmware and its +words within test RAM");
        $readmemh(firmware, mem, 0, words-1);
    end

    always @(posedge i_clk) begin
        i_wb_mem_ack <= !i_rst && o_wb_mem_stb && !i_wb_mem_ack;
        if (!i_rst && o_wb_mem_stb && !i_wb_mem_ack) begin
            if (o_wb_mem_adr >= MEM_BYTES)
                $fatal(1, "out-of-bounds memory access at %h", o_wb_mem_adr);
            i_wb_mem_rdt <= mem[word_addr];
            for (integer lane = 0; lane < 4; lane = lane + 1)
                if (o_wb_mem_we && o_wb_mem_sel[lane])
                    mem[word_addr][8*lane+:8] <= o_wb_mem_dat[8*lane+:8];
        end
    end

    // The pinned SERV test environment writes ASCII signature words and a
    // final halt to these two extension addresses. CI observes its own store.
    string signature;
    integer fd = 0;
    initial if ($value$plusargs("signature=%s", signature)) begin
        fd = $fopen(signature, "w");
        if (fd == 0) $fatal(1, "cannot open %s", signature);
    end
    always @(posedge i_clk) begin
        if (fd != 0 && !i_rst && i_wb_ext_ack && o_wb_ext_we) begin
            if (o_wb_ext_sel != 4'hf)
                $fatal(1, "partial signature write at %h (sel=%b)", o_wb_ext_adr, o_wb_ext_sel);
            case (o_wb_ext_adr)
                32'h80000000: $fwrite(fd, "%c", o_wb_ext_dat[7:0]);
                32'h90000000: begin
                    $fclose(fd);
                    $display("signature complete");
                    $finish;
                end
                default: $fatal(1, "unexpected extension address %h", o_wb_ext_adr);
            endcase
        end
    end
    initial begin
        repeat (10000000) @(posedge i_clk);
        $fatal(1, "program timeout");
    end
endmodule

module adapter_check #(parameter CSR = 0);
  localparam N = 4*(32 + 4*CSR);
  localparam AW = $clog2(N);
  reg clk=0, rst=1, rf_we=0, rf_re=0, wb_stb=0, wb_we=0;
  reg [AW-1:0] wi=0, ri=0;
  reg [7:0] wd=0, qr=0;
  reg [5:0] word_addr=0;
  wire [7:0] wa,ra,d,q;
  wire we,re,ack;
  reg [7:0] mem[256];
  wire [31:0] wb_data;
  integer slot,beat,stalls, wordno;
  servile_rf_mem_if #(.depth(256),.rf_regs(N/4)) a(
    .i_clk(clk),.i_rst(rst),.i_waddr(wi),.i_wdata(wd),.i_wen(rf_we),
    .i_raddr(ri),.i_ren(rf_re),.o_rdata(q),.o_sram_waddr(wa),.o_sram_wdata(d),
    .o_sram_wen(we),.o_sram_raddr(ra),.i_sram_rdata(qr),.o_sram_ren(re),
    .i_wb_adr(word_addr),.i_wb_dat(32'h00000000),.i_wb_sel(4'hf),.i_wb_we(wb_we),
    .i_wb_stb(wb_stb),.o_wb_rdt(wb_data),.o_wb_ack(ack));
  task tick;
    #2; if(we && re) $fatal; clk=1; #2; clk=0; #1;
  endtask
  always @(posedge clk) begin
    if (we) mem[wa]<=d;
    if (re) qr<=mem[ra];
  end
  initial begin
    for(slot=0;slot<256;slot++) mem[slot]=slot;
    tick; rst=0;
    for(slot=0;slot<N;slot++) begin
      wi=slot; wd=slot^8'h96; rf_we=1; #1;
      if(!we || wa!==255-slot || d!==wd) $fatal;
      tick; rf_we=0;
      ri=slot; rf_re=1; #1;
      if(!re || ra!==255-slot) $fatal;
      tick; rf_re=0;
      if(q!==(slot<4 ? 0 : wd)) $fatal;
    end
    for(slot=0;slot<256-N;slot++) if(mem[slot]!==slot) $fatal;
    stalls=0;
    for(wordno=0;wordno<28;wordno++) begin
      for(beat=0;beat<4;beat++) begin
        word_addr=wordno; wb_stb=1;
        for(slot=0;slot<4;slot++) begin
          if(slot==beat) begin
            wi=7; wd=8'hc9; rf_we=1;
            #1; if(re||!we||wa!==248||ack) $fatal;
            tick; rf_we=0; stalls++;
          end
          #1; if(we||!re||ra!==4*wordno+slot||ack) $fatal;
          tick;
        end
        if(!ack || wb_data!=={mem[4*wordno+3],mem[4*wordno+2],mem[4*wordno+1],mem[4*wordno]}) $fatal;
        wb_stb=0; tick;
      end
    end
    $display("CSR=%0d RF-bytes=%0d interrupted word reads=%0d PASS",CSR,N,stalls);
  end
endmodule

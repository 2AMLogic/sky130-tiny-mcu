module training_probe #(parameter CSR=1);
  reg clk=0, rst=1;
  always #1 clk=~clk;
  localparam RB=$clog2(4*(32+4*CSR));
  wire [31:0] ma,md,mrd,ea,ed;
  wire [3:0] sel,es;
  wire mw,ms,ack,ew,ext;
  wire [RB-1:0] rwi,rri;
  wire [7:0] rwdata,rrdata,wa,ra,wd;
  wire rwe,rre,we,re;
  reg [7:0] q,mem[256];
  int cycles=0, first_edge, phase, start, ticks, drift, div=0, frame=0, frac=0, ix, sent=0;
  int received=0, drops=0, errors=0, maxwait=0, maxpoll=0, maxreads=0, lastpoll=0,lastread=0;
  int ready_at=0, irqs=0, wakeups=0;
  bit host_timed;
  wire signed [31:0] payload_ticks = host_timed ? ticks : div;
  int count_base='hfffff800;
  wire [31:0] count=cycles+count_base;
  reg [31:0] cmp=0;
  reg irq=0,ea_ack=0,ready=0,rx1=1,rx2=1;
  reg [7:0] data=0;
  wire [31:0] erd=ea=='h40000004 ? {29'b0,1'b1,ready,rx2}:
                  ea=='h40000000 ? {24'b0,data}:
                  ea=='h40000100 ? count:32'b0;
  servile #(.width(1),.rf_width(8),.with_csr(CSR)) cpu(
    .i_clk(clk),.i_rst(rst),.i_timer_irq(irq),
    .o_wb_mem_adr(ma),.o_wb_mem_dat(md),.o_wb_mem_sel(sel),.o_wb_mem_we(mw),.o_wb_mem_stb(ms),.i_wb_mem_rdt(mrd),.i_wb_mem_ack(ack),
    .o_wb_ext_adr(ea),.o_wb_ext_dat(ed),.o_wb_ext_sel(es),.o_wb_ext_we(ew),.o_wb_ext_stb(ext),.i_wb_ext_rdt(erd),.i_wb_ext_ack(ea_ack),
    .o_rf_waddr(rwi),.o_rf_wdata(rwdata),.o_rf_wen(rwe),.o_rf_raddr(rri),.i_rf_rdata(rrdata),.o_rf_ren(rre));
  servile_rf_mem_if #(.depth(256),.rf_regs(32+4*CSR)) adapter(
    .i_clk(clk),.i_rst(rst),.i_waddr(rwi),.i_wdata(rwdata),.i_wen(rwe),
    .i_raddr(rri),.o_rdata(rrdata),.i_ren(rre),.o_sram_waddr(wa),.o_sram_wdata(wd),.o_sram_wen(we),.o_sram_raddr(ra),.i_sram_rdata(q),.o_sram_ren(re),
    .i_wb_adr(ma[7:2]),.i_wb_dat(md),.i_wb_sel(sel),.i_wb_we(mw),.i_wb_stb(ms),.o_wb_rdt(mrd),.o_wb_ack(ack));
  string fname;
  initial begin
    if (!$value$plusargs("hex=%s",fname)) $fatal;
    $readmemh(fname,mem,0,111);
    if (!$value$plusargs("edge=%d",first_edge)) $fatal;
    if (!$value$plusargs("phase=%d",phase)) $fatal;
    if (!$value$plusargs("ticks=%d",ticks)) $fatal;
    if (!$value$plusargs("drift=%d",drift)) $fatal;
    // The original service sweep paced completions from the learned divisor.
    // Paired runs use an independent host clock for both firmware images.
    host_timed = $test$plusargs("host_timed");
    start=first_edge+12*ticks+phase;
    #10; rst=0;
  end
  wire pop=ext && ea_ack && !ew && ea=='h40000000 && ready;
  reg arrival;
  always @(posedge clk) begin
    cycles<=cycles+1;
    rx1<=!(cycles>=first_edge && cycles<first_edge+8*ticks);
    rx2<=rx1;
    if (we && re || ms && ma>=112) $fatal;
    if (we) mem[wa]<=wd;
    if (re) q<=mem[ra];
    ea_ack<=ext && !ea_ack;
    irq<=$signed(count-cmp)>=0;
    if (!rst && ms && ack && ma=='h60 && CSR) irqs++;
    if (ext && ea_ack && ew) begin
      if(ea=='h40000104) cmp<=ed;
      if(ea=='h40000008) begin
        div=ed;
        if(div<16 || 100*(div-ticks)>2*ticks || 100*(ticks-div)>2*ticks) $fatal(1,"div=%d",div);
      end
      if(ea=='h40000200 && !CSR) begin
        if(ed!=91 || cycles<first_edge || wakeups==0) $fatal;
        $display("poll fallback GPIO=%d COUNT reads=%d",ed,wakeups);
        $finish;
      end
    end
    if(ext && ea_ack && !ew && ea=='h40000100 && !CSR) wakeups++;
    if(ext && ea_ack && !ew && ea=='h40000004 && cycles>=start) begin
      if(lastpoll && cycles-lastpoll>maxpoll) maxpoll=cycles-lastpoll;
      lastpoll=cycles;
    end
    if(pop) begin
      if(data !== ((received*37+11)&255)) errors++;
      if(cycles-ready_at>maxwait) maxwait=cycles-ready_at;
      if(lastread && cycles-lastread>maxreads) maxreads=cycles-lastread;
      lastread=cycles;
      received++;
      ready<=0;
    end
    // Model the software-visible completion of back-to-back 8N1 frames.
    // The qualification DUT must supply the receiver, synchronizers and pad delays.
    arrival=0;
    if(CSR && cycles>=start && sent<32) begin
      frac=frac+100;
      if(frac>=10*payload_ticks*(100+drift)) begin
        frac-=10*payload_ticks*(100+drift);
        arrival=1;
      end
    end
    if(arrival) begin
      if(ready && !pop) drops++;
      else begin
        ready<=1; data<=(sent*37+11)&255; ready_at=cycles;
      end
      sent++;
    end
    if(received==32) begin
      if(errors || drops || irqs<2 || !maxwait || !maxpoll) $fatal;
      $display("div=%0d drift=%0d IRQ=%0d received=%0d errors=%0d dropped=%0d arrival_to_read=%0d poll_gap=%0d data_gap=%0d",div,drift,irqs,received,errors,drops,maxwait,maxpoll,maxreads);
      $finish;
    end
    if(cycles>1000000) $fatal(1,"timeout: div %d sent %d recv %d",div,sent,received);
  end
endmodule

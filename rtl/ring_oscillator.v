// Physical boot-clock candidate from decision 0005. Supply pins are implicit
// in the HD logical library. Characterize the buffered output in SPICE.
module ring_oscillator #(parameter integer STAGES = 739) (output wire clk);
    generate
        if (STAGES < 3 || STAGES % 2 == 0) begin
            $error("ring_oscillator requires an odd STAGES >= 3");
        end else begin : ring
            (* keep = 1, dont_touch = 1 *) wire [STAGES-1:0] stage_out;
            for (genvar i = 0; i < STAGES; i = i + 1) begin : stage
                (* keep = 1, dont_touch = 1 *)
                sky130_fd_sc_hd__inv_1 inv (
                    .A(stage_out[(i + STAGES - 1) % STAGES]),
                    .Y(stage_out[i])
                );
            end
            (* keep = 1, dont_touch = 1 *)
            sky130_fd_sc_hd__buf_1 tap (.A(stage_out[0]), .X(clk));
        end
    endgenerate
endmodule

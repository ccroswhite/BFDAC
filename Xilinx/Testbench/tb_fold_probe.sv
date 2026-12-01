`timescale 1ns / 1ps

// =============================================================================
// Fold-path impulse probe: SYM_FOLD_EN=1, NUM_PHASES=2, small TPP.
// Loads random-but-dumped coefficients into a behavioral URAM model, feeds one
// impulse, captures every interpolated_out. Python checker compares against
// the analytic symmetric extension h_full[k] = h[k] (k<N), h[2N-1-k] (k>=N).
// Full filter length = 4*NUM_MACS*TPP taps; half stored = 2*NUM_MACS*TPP.
// Output scale: each MAC accumulates 2*audio*coef (adreg = {a2,1'b0}).
// =============================================================================
module tb_fold_probe #(
    parameter int NM  = 4,
`ifdef FOLD_TPP
    parameter int TPP = `FOLD_TPP
`else
    parameter int TPP = 2048
`endif
);

    localparam int NP   = 2;
    localparam int CD   = NP * TPP;            // coef addresses per MAC (both phases)
    localparam int DW   = 24;
    localparam int CW   = 18;
    localparam int AW   = 48;
    localparam int NLAG = 2 * NM * TPP;        // input lags spanned (512)

    logic clk = 1'b0;
    logic rst_n = 1'b0;
    always #1.25 clk = ~clk;                    // 400 MHz

    logic                  nsv = 1'b0;
    logic signed [DW-1:0]  nsd = '0;
    logic signed [AW-1:0]  y;
    logic                  yv;
    logic signed [CW-1:0]  coef_in [0:NM-1];
    logic [$clog2(CD)-1:0] coef_addr;
    logic                  ovf;

    fir_polyphase_interpolator #(
        .NUM_MACS       (NM),
        .DATA_WIDTH     (DW),
        .COEF_WIDTH     (CW),
        .ACC_WIDTH      (AW),
        .NUM_PHASES     (NP),
        .TAPS_PER_PHASE (TPP),
        .SYM_FOLD_EN    (1'b1),
        .WIN_BRAM_EN    (1'b1),
        .SPLIT_MACS     (0),
        .RATE_SCALE_TPP (1'b1)
    ) dut (
        .clk               (clk),
        .rst_n             (rst_n),
        .rate_shift        (2'd0),
        .input_overrun     (ovf),
        .new_sample_valid  (nsv),
        .new_sample_data   (nsd),
        .interpolated_out  (y),
        .interpolated_valid(yv),
        .input_frame_done  (),
        .coef_in           (coef_in),
        .coef_lo_in        ('{default: '0}),
        .exp_in            ('{default: '0}),
        .coef_addr_out     (coef_addr)
    );

    // Behavioral coef store: cmem[mac][addr], random + dumped for the checker.
    // 2-cycle registered read matching the URAM IREG+OREG timing.
    logic signed [CW-1:0] cmem [0:NM-1][0:CD-1];
    logic signed [CW-1:0] cmem_i [0:NM-1];
    logic signed [CW-1:0] cmem_q [0:NM-1];

    always_ff @(posedge clk) begin
        for (int m = 0; m < NM; m++) begin
            cmem_i[m] <= cmem[m][coef_addr];
            cmem_q[m] <= cmem_i[m];
        end
    end
    always_comb begin
        for (int m = 0; m < NM; m++)
            coef_in[m] = cmem_q[m];
    end

    int cfd;
    initial begin
        cfd = $fopen($sformatf("fold_probe_coef_%0d.txt", TPP), "w");
        for (int m = 0; m < NM; m++)
            for (int a = 0; a < CD; a++) begin
                cmem[m][a] = CW'($urandom_range(-10000, 10000));
                $fwrite(cfd, "%0d %0d %0d\n", m, a, cmem[m][a]);
            end
        $fclose(cfd);
    end

    int ofd;
    initial ofd = $fopen($sformatf("fold_probe_out_%0d.txt", TPP), "w");
    int nout = 0;
    always_ff @(posedge clk)
        if (yv) begin
            $fwrite(ofd, "%0d %0d\n", nout, y);
            nout <= nout + 1;
        end

    task automatic send(input logic signed [DW-1:0] v);
        // drive nsv for one clk while the DUT is idle
        @(posedge clk);
        while (dut.state != 0) @(posedge clk);
        nsd <= v;
        nsv <= 1'b1;
        @(posedge clk);
        nsv <= 1'b0;
        nsd <= '0;
        // wait for the frame sweep to finish before next sample
        while (dut.state != 0) @(posedge clk);
    endtask

    initial begin
        rst_n <= 1'b0;
        repeat (20) @(posedge clk);
        rst_n <= 1'b1;
        // history_clear sweeps TPP addrs + 7 drain cycles after rst_n
        repeat (TPP + 40) @(posedge clk);
        $display("hist_clear=%0d state=%0d", dut.history_clear, dut.state);

        send(24'sh400000);                      // impulse (0.5 scale, exact in 2*prod)
        for (int i = 0; i < NLAG + 64; i++) begin
            send(24'sd0);
            if (i % 64 == 0) $display("  sent %0d, nout=%0d t=%0t", i, nout, $time);
        end

        repeat (200) @(posedge clk);
        $display("FOLD_PROBE done, %0d outputs ovf=%0d", nout, ovf);
        $fclose(ofd);
        $finish;
    end

endmodule

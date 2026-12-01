`timescale 1ns / 1ps

// =============================================================================
// Stereo-chain impulse probe at the persona sim geometry:
//   fir_polyphase_stereo NUM_MACS=4, SPLIT_MACS=2, TAPS_PER_PHASE=256
//   (Stage1A x2 @ TPP=2048 + Stage1B x8 halfband cascade -> 768k out)
// Coefficients are driven directly through coef_we from a file of
// (slot, addr, data) triples produced from the persona image payload —
// bypasses the slow dir-scan/AXI load but exercises URAM broadcast,
// split hi/lo slots, the exponent file, fold, and stage1b.
// =============================================================================
module tb_stereo_probe;

    localparam int NUM_MACS       = 4;
    localparam int SPLIT_MACS     = 2;
    localparam int TAPS_PER_PHASE = 256;
    localparam int DATA_WIDTH     = 24;
    localparam int COEF_WIDTH     = 18;
    localparam int ACC_WIDTH      = 48;
    localparam int NUM_SLOTS      = NUM_MACS + SPLIT_MACS + 1;

    logic clk = 1'b0;
    logic rst_n = 1'b0;
    always #1.25 clk = ~clk;                    // 400 MHz

    logic                        nsv = 1'b0;
    logic signed [DATA_WIDTH-1:0] ns_l = '0, ns_r = '0;
    logic signed [ACC_WIDTH-1:0]  out_l, out_r;
    logic                        out_v, frame_done, ovf;

    logic                          cwe = 1'b0;
    logic [$clog2(16*TAPS_PER_PHASE)-1:0] cwaddr = '0;
    logic signed [COEF_WIDTH-1:0]        cwdata = '0;
    logic [$clog2(NUM_SLOTS)-1:0]        cwmac  = '0;

    fir_polyphase_stereo #(
        .NUM_MACS       (NUM_MACS),
        .TAPS_PER_PHASE (TAPS_PER_PHASE),
        .DATA_WIDTH     (DATA_WIDTH),
        .COEF_WIDTH     (COEF_WIDTH),
        .ACC_WIDTH      (ACC_WIDTH),
        .SPLIT_MACS     (SPLIT_MACS)
    ) dut (
        .clk                (clk),
        .rst_n              (rst_n),
        .rate_shift         (2'd0),
        .input_overrun      (ovf),
        .new_sample_valid   (nsv),
        .new_sample_l       (ns_l),
        .new_sample_r       (ns_r),
        .interpolated_l     (out_l),
        .interpolated_l_valid(out_v),
        .interpolated_r     (out_r),
        .interpolated_r_valid(),
        .input_frame_done   (frame_done),
        .coef_we            (cwe),
        .coef_waddr         (cwaddr),
        .coef_wdata         (cwdata),
        .coef_wmac          (cwmac),
        .bank_select        (1'b0),
        .bank_load_target   (1'b0)
    );

    // ---- coefficient load from file -------------------------------------------
    task automatic load_coefs;
        int fd, code, slot, addr;
        logic [63:0] w;
        fd = $fopen("stereo_probe_coefs.txt", "r");
        if (fd == 0) $fatal(1, "cannot open stereo_probe_coefs.txt");
        while (!$feof(fd)) begin
            code = $fscanf(fd, "%d %d %h\n", slot, addr, w);
            if (code == 3) begin
                @(posedge clk);
                cwmac  <= slot[$clog2(NUM_SLOTS)-1:0];
                cwaddr <= addr[$clog2(16*TAPS_PER_PHASE)-1:0];
                cwdata <= w[COEF_WIDTH-1:0];
                cwe    <= 1'b1;
            end
        end
        @(posedge clk);
        cwe <= 1'b0;
        $fclose(fd);
    endtask

    int ofd;
    initial ofd = $fopen("stereo_probe_out.txt", "w");
    int nout = 0;
    always_ff @(posedge clk)
        if (out_v) begin
            $fwrite(ofd, "%0d %0d\n", nout, out_l);
            nout <= nout + 1;
        end

    int afd;
    initial afd = $fopen("stereo_probe_s1a.txt", "w");
    int na = 0;
    always_ff @(posedge clk)
        if (dut.s1a_valid_l) begin
            $fwrite(afd, "%0d %0d\n", na, dut.s1a_out_l);
            na <= na + 1;
        end

    // per-MAC fwd/rev partials at each snapshot boundary (s1a L engine only)
    int bfd;
    initial bfd = $fopen("stereo_probe_mac.txt", "w");
    int nsnap = 0;
    always_ff @(posedge clk) begin
        if (dut.u_l_fir.snap_en_reg) begin
            $fwrite(bfd, "%0d %0d %0d %0d %0d %0d %0d %0d %0d\n", nsnap,
                    dut.u_l_fir.mac_preg[0], dut.u_l_fir.mac_preg[1],
                    dut.u_l_fir.mac_preg[2], dut.u_l_fir.mac_preg[3],
                    dut.u_l_fir.mac_preg_rev[0], dut.u_l_fir.mac_preg_rev[1],
                    dut.u_l_fir.mac_preg_rev[2], dut.u_l_fir.mac_preg_rev[3]);
            nsnap <= nsnap + 1;
        end
    end

    // window chain: boundary regs + hp at every shift write
    int wfd;
    initial wfd = $fopen("stereo_probe_win.txt", "w");
    int nwr = 0;
    always_ff @(posedge clk) begin
        if (dut.u_l_fir.we_s3[0] && !dut.u_l_fir.clr_s3[0]) begin
            $fwrite(wfd, "%0d hp=%0d b3=%0d br1=%0d br2=%0d br3=%0d\n", nwr,
                    dut.u_l_fir.hp, dut.u_l_fir.boundary_reg[3],
                    dut.u_l_fir.boundary_rev_reg[1],
                    dut.u_l_fir.boundary_rev_reg[2],
                    dut.u_l_fir.boundary_rev_reg[3]);
            nwr <= nwr + 1;
        end
    end

    int acc_cnt = 0;
    always_ff @(posedge clk)
        if (dut.u_l_fir.sample_accept) acc_cnt <= acc_cnt + 1;

    task automatic send(input logic signed [DATA_WIDTH-1:0] v);
        ns_l <= v;
        nsv  <= 1'b1;
        do @(posedge clk); while (!dut.u_l_fir.sample_accept);
        nsv  <= 1'b0;
        ns_l <= '0;
    endtask

    initial begin
        rst_n <= 1'b0;
        repeat (50) @(posedge clk);
        rst_n <= 1'b1;
        repeat (2200) @(posedge clk);           // history_clear @ TPP=2048
        load_coefs();
        repeat (500) @(posedge clk);

        send(24'sh400000);                      // impulse
        for (int i = 0; i < 4 * NUM_MACS * 8 * TAPS_PER_PHASE + 2048; i++) begin
            send(24'sd0);
            if (i % 1024 == 0)
                $display("  sent %0d nout=%0d acc=%0d t=%0t", i, nout, acc_cnt, $time);
        end
        repeat (200) @(posedge clk);
        $display("STEREO_PROBE done, %0d outputs ovf=%0d", nout, ovf);
        $fclose(ofd);
        $fclose(afd);
        $fclose(bfd);
        $finish;
    end

endmodule

// tb_noise_waterfall — D1 RTL bit-exact noise waterfall (NOISE_BUDGET.md §5)
//
// Drives a -60 dBFS 1 kHz coherent sine (or digital silence with +SILENCE)
// through dac_dsp_core and captures all six waterfall probes simultaneously:
//   P1 n20k_interp.txt  interp_l      @768 kHz (2^41 = 1.0 FS)
//   P2 n20k_vox.txt     vox_l         @768 kHz (2^41)
//   P3 n20k_hb3.txt     hb3_l         @6.144 MHz (2^47)
//   P4 n20k_paced.txt   paced_l       @6.144 MHz (28 x 2^42)
//   P5 n20k_demcmd.txt  dem_cmd_l     @6.144 MHz (cell count, FS = 28)
//   P6 n20k_pop.txt     frame popcount(cascode_l) @cell_clk/8 (== countones(dem_out))
//        n20k_demout.txt dem_out_l    @6.144 MHz (thermometer word, P6 correlation)
//
// Analysis: utils/noise_waterfall.py — per-node integrated 20 Hz-20 kHz noise
// re each node's own fundamental + P5<->P6 frame-correlation check.
//
// Production schema-4 coef geometry (NUM_MACS=80, SPLIT_MACS=12) driven by
// real generated coefficients -- the boxcar smoke coefs are a ~256-tap
// moving average and null everything above ~3 kHz, so a 20 kHz stimulus
// can only be captured through the real Kaiser brickwall bank.

// NUM_MACS=4/SPLIT_MACS=2/TAPS_PER_PHASE=32: smallest schema-4 geometry
// driven by bfdac_voicing_gen.py (reference_bench Kaiser brickwall).
// stage1a_coef_packer.py's plain-Q17 path was rejected: its default
// cutoff=0.495 puts ~11.9 kHz edge -> -72 dB at 19.97 kHz. The voicing
// bank is flat at 20 kHz (audit: +0.00 dB tilt). Filter group delay
// ~512 input samples at this geometry; N_WARM must exceed it.

module tb_nw_20k;

    localparam int NUM_MACS    = 4;
    localparam int SPLIT_MACS  = 2;
    localparam int N_SLOT      = NUM_MACS + SPLIT_MACS;  // 6 URAM rows
    localparam int EXP_SLOT    = N_SLOT;                 // 6
    localparam int TPP         = 32;
    localparam int CDEPTH      = 16 * TPP;               // 512 words/slot
    localparam real CLK_PERIOD = 2.8;
    localparam int SAMPLE_GAP = 7440;   // dsp_clks between input samples (minus 1)
    // cell_clk locked to the real fill/drain ratio: pace_tick = cell_clk/8
    // must equal volumed_valid = 128/(SAMPLE_GAP+1) dsp_clks, so the pace
    // FIFO runs at zero net drift — no underrun stalls (was 62.5 MHz, 21%
    // stall frames). 8*cell_clk == (SAMPLE_GAP+1)/128 dsp_clk periods.
    localparam real CELL_CLK_PERIOD = (SAMPLE_GAP + 1) * CLK_PERIOD / 1024.0;
    localparam int N_IN      = 512;    // one sine period, input-domain
    localparam int N_WARM    = 1500;   // > NUM_MACS*TPP=1024-sample filter delay
    localparam int N_SKIP    = N_WARM * 128;
    localparam int N_CAP_DEF = 131072; // pace/DEM words = 21.3 ms @6.144 MHz
    int N_CAP;                         // +SHORT plusarg -> 8192 (smoke runs)
    localparam int K_CYC     = 213;   // ~20 kHz: 213/512 x 48k = 19968.75 Hz     // sine cycles over N_IN inputs
    localparam real PI       = 3.14159265358979;
    localparam real DRIVE    = 1.0e-3; // -60 dBFS (EIAJ DNR tone); 0 = silence
    real       drive = DRIVE;          // +DRIVE=<x> runtime override

    logic dsp_clk = 0, cell_clk = 0, sys_rst_n = 0;
    logic [23:0] audio_l = 0, audio_r = 0;
    logic new_sample = 0;
    logic coef_we = 0;
    logic [11:0] coef_waddr = 0;
    logic signed [17:0] coef_wdata = 0;
    logic [6:0] coef_wmac = 0;
    logic [31:0] sys_volume = 32'h001C0000;  // 28.0 NS code units = 6 Vrms FS
    logic [15:0] boot_envelope_gain = 16'hFFFF;
    wire sample_768k_tick;
    wire [63:0] cascode_l, cascode_r;

    always #(CLK_PERIOD/2)      dsp_clk  = ~dsp_clk;
    always #(CELL_CLK_PERIOD/2) cell_clk = ~cell_clk;

    dac_dsp_core #(.NUM_MACS(NUM_MACS), .SPLIT_MACS(SPLIT_MACS),
                   .TAPS_PER_PHASE(TPP)) u_dut (
        .dsp_clk(dsp_clk), .cell_clk(cell_clk), .sys_rst_n(sys_rst_n), .fir_rst_n(sys_rst_n),
        .audio_l(audio_l), .audio_r(audio_r), .new_sample(new_sample),
        .force_zero(1'b0),
        .coef_we(coef_we), .coef_waddr(coef_waddr), .coef_wdata(coef_wdata),
        .coef_wmac(coef_wmac), .bank_select(1'b0), .bank_load_target(1'b0),
        .sys_volume(sys_volume), .boot_envelope_gain(boot_envelope_gain),
        .voicing_en(1'b0), .voicing_k2('0), .voicing_k3('0),
        .cell_test_cfg('0), .cell_test_req(2'd0), .cell_test_safe(1'b0),
        .cell_test_dc_hold(1'b0),
        .rtz_rest_en        (1'b1),
        .bench_cmd(11'd0),
        .dpd_enable(1'b0), .dpd_cal_addr(), .dpd_cal_data('0),
        .sample_768k_tick(sample_768k_tick),
        .cascode_l(cascode_l), .cascode_r(cascode_r)
    );

    // ---------------- probe captures (dsp_clk domain) ----------------
    int f_i, f_v, f_h, f_p, f_c, f_o, f_d, f_e;
    int n_pace = 0, n_dem = 0, n_interp = 0, n_vox = 0, n_hb3 = 0, n_ef3 = 0;
    initial begin
        f_i = $fopen("n20k_interp.txt", "w");
        f_v = $fopen("n20k_vox.txt", "w");
        f_h = $fopen("n20k_hb3.txt", "w");
        f_p = $fopen("n20k_paced.txt", "w");
        f_c = $fopen("n20k_demcmd.txt", "w");
        f_o = $fopen("n20k_demout.txt", "w");
        f_d = $fopen("n20k_dither.txt", "w");
        f_e = $fopen("n20k_ef3in.txt", "w");
    end

    always @(posedge dsp_clk) begin
        if (u_dut.interp_l_valid && n_pace > N_SKIP/8 && n_interp < N_CAP/8) begin
            $fwrite(f_i, "%012x\n", u_dut.interp_l[47:0]); n_interp++;
        end
        if (u_dut.vox_l_valid && n_pace > N_SKIP/8 && n_vox < N_CAP/8) begin
            $fwrite(f_v, "%012x\n", u_dut.vox_l[47:0]); n_vox++;
        end
        if (u_dut.hb3_l_valid && n_pace > N_SKIP && n_hb3 < N_CAP) begin
            $fwrite(f_h, "%012x\n", u_dut.hb3_l[47:0]); n_hb3++;
        end
        if (u_dut.pace_valid) begin
            n_pace++;
            if (n_pace > N_SKIP && n_pace <= N_SKIP + N_CAP) begin
                $fwrite(f_p, "%012x\n", u_dut.paced_l);
                $fwrite(f_d, "%011x\n", u_dut.dither_l);
            end
        end
        if (u_dut.dem_valid_l && n_pace > N_SKIP && n_dem < N_CAP) begin
            $fwrite(f_c, "%02x\n", u_dut.dem_cmd_l);
            $fwrite(f_o, "%016x\n", u_dut.dem_out_l);
            n_dem++;
        end
        // EF3 stage-A registers: the EXACT inputs the shaper consumed
        // (u_off_r - 32*2^42 = data_in; dith_a = dither at latch edge)
        if (u_dut.u_ns_l.en_pipe[0] && n_pace > N_SKIP && n_ef3 < N_CAP) begin
            $fwrite(f_e, "%014x%011x\n", u_dut.u_ns_l.u_off_r[55:0],
                    u_dut.u_ns_l.dith_a[42:0]);
            n_ef3++;
        end
    end

    // ---------------- P6: per-frame cascode popcount (cell_clk) ------------
    // Sum countones(cascode_l) over the ON window only: cascode_iob is
    // registered, so the driven window appears at output divs 2..7 and the
    // off window lands on divs 0,1 — which now carry the 32/32 rest mask,
    // not zeros (rtz_rest_en). Counting divs 2-7 keeps pop = 6*cells-on
    // under both rest modes. Written on the div==0 boundary.
    int f_pop, frame_pops = 0;
    initial f_pop = $fopen("n20k_pop.txt", "w");

    always @(posedge cell_clk) begin
        if (n_pace > N_SKIP) begin
            if (u_dut.pace_div == 3'd0) begin
                $fwrite(f_pop, "%0d\n", frame_pops);
                frame_pops <= 0;
            end else if (u_dut.pace_div >= 3'd2) begin
                frame_pops <= frame_pops + $countones(cascode_l);
            end
        end
    end

    // ---------------- stimulus ----------------
    int smp;

    task send_sample(input logic [23:0] v);
        @(negedge dsp_clk);
        audio_l = v; audio_r = v; new_sample = 1'b1;
        @(posedge dsp_clk);
        @(negedge dsp_clk); new_sample = 1'b0;
        repeat (SAMPLE_GAP) @(posedge dsp_clk);
    endtask

    function automatic logic [23:0] sine_val(input int n);
        real x;
        if ($test$plusargs("SILENCE"))
            x = 0.0;
        else if ($test$plusargs("RAMP"))
            // +RAMP: repeated sawtooth clamped inside FS (a 24-bit sample
            // WRAPS past +/-1.0, injecting the opposite extreme).  Every
            // 64-sample cycle sweeps the code range, so the captured
            // window covers all codes wherever pipeline latency puts it —
            // the npy code trace, not the input, keys the measurement.
            x = -0.999 + 1.998 * ((n % 64 + 64) % 64) / 64.0;
        else
            x = drive * $sin(2.0 * PI * K_CYC * n / N_IN);
        return 24'(int'(x * 8388607.0));
    endfunction

    initial begin
        N_CAP = $test$plusargs("SHORT") ? 8192 : N_CAP_DEF; // +SHORT: smoke runs
        void'($value$plusargs("DRIVE=%f", drive));         // +DRIVE=<x> e.g. 0.891 for -1 dBFS
        void'($value$plusargs("VOLUME=%h", sys_volume));   // +VOLUME=<hex> e.g. 0x3FFFFF (~64.0, 22-bit field) -> sweep 0..64
        sys_rst_n = 0;
        repeat (32) @(posedge dsp_clk);
        @(negedge dsp_clk); sys_rst_n = 1;
        repeat (8) @(posedge dsp_clk);

        // REAL production coefficients (2026-12-08): the boxcar smoke set is a
        // ~256-tap moving average at 768 kHz — sinc nulls every 3 kHz, -27 dB at
        // 20 kHz — which silently killed the -1 dBFS 20 kHz tone at the DEM.
        // bfdac_voicing_gen.py --num-macs 4 --taps-per-phase 32 --split-macs 2
        // --rates 0 --personas reference_bench --emit-mem: schema-4 layout =
        // slots 0..1 outer mantissas, slots 2..5 interleaved {hi,lo} split
        // pairs, then 4 exponent words (wmac=EXP_SLOT, waddr=MAC idx).
        begin
            logic [17:0] coef_mem [0:N_SLOT*CDEPTH+NUM_MACS-1];
            $readmemh("nw_coef_ref.mem", coef_mem);
            @(negedge dsp_clk); coef_we = 1;
            for (int m = 0; m < N_SLOT; m++)
                for (int p = 0; p < CDEPTH; p++) begin
                    @(negedge dsp_clk);
                    coef_wmac = m; coef_waddr = p; coef_wdata = coef_mem[m * CDEPTH + p];
                end
            for (int e = 0; e < NUM_MACS; e++) begin
                @(negedge dsp_clk);
                coef_wmac = EXP_SLOT; coef_waddr = e; coef_wdata = coef_mem[N_SLOT * CDEPTH + e];
            end
            @(negedge dsp_clk); coef_we = 0;
            repeat (8) @(posedge dsp_clk);
        end

        for (smp = -N_WARM; smp < 0; smp++)
            send_sample(sine_val($test$plusargs("RAMP") ? smp : (smp + N_IN) % N_IN));

        smp = 0;
        while (n_pace < N_SKIP + N_CAP) begin
            send_sample(sine_val($test$plusargs("RAMP") ? smp : smp % N_IN));
            smp++;
            if (smp > 3 * N_IN + 40) begin
                $display("ERROR: capture did not complete (pace=%0d)", n_pace);
                break;
            end
        end

        $fclose(f_i); $fclose(f_v); $fclose(f_h);
        $fclose(f_p); $fclose(f_c); $fclose(f_o); $fclose(f_pop); $fclose(f_d); $fclose(f_e);
        $display("waterfall capture done: pace=%0d dem=%0d interp=%0d vox=%0d hb3=%0d",
                 n_pace, n_dem, n_interp, n_vox, n_hb3);
        $finish;
    end

endmodule

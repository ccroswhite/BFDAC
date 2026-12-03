`timescale 1ns / 1ps

// =============================================================================
// acku15s_dac_top -- Wire-only top level for XCKU15P stereo DAC
//
// Platform : Xilinx XCKU15P-2FFVE1517I on Alinx ACKU15S SOM (was XCVU13P/ACVU13)
//   - DDR4: 4x NT5AD512M16C4-HR x16 = 64-bit non-ECC, banks 66/67/68,
//   (SoM 5th chip NC: Xilinx MIG caps at 72-bit; ECC=72 unused - option a)
//     2666 Mbps, on-module 200 MHz ref AR32/AT32
//   - clk_200m: SoM 200 MHz user clock, B94_L5_P/N (G12/G11)
//   - mclk: GC pair B94_L6 (F11/E11) on J4
//   - QSPI flash 2x MT25QU512ABB1EW9 on-module (QSPI0 config / QSPI1 records,
//     fixed SoM pins - not on connectors)
//   - cascode buses: column-mirrored on J4 banks 69/70/71
//   - control/AP IOs: J1 banks 90/91; coefficient flash: J2 bank 65
//   - port->pin map: datasheets/acku15s_pinmap_proposal.csv
// Single-FPGA design
//
// Sub-modules:
//   dac_ddr4_if       : DDR4 MIG wrapper (uses on-module DDR4)
//   dac_coef_subsys   : Coefficient loading + bank management + CDC
//   dac_ctrl_plane    : SPI register file + relays
//   i2s_master_ingress: FPGA-master serial clocks and tagged return-data capture
//   dac_dsp_core      : FIRx16 + HB1/2/3 + volume + dither + NS
//                       + 64-element DEM + IOB-registered cascode outputs
//                         (1 pin per cell, 128 total; complement generated at
//                         the external reclock stage, Fig. 1b)
//
// Target: XCKU15P-2FFVE1517I, 278/302 MHz DSP clock
//
// Clock architecture (dual oscillator enables, Round 30):
//   Two CCHD-957 oscillators feed the shared XOCLK network through their
//   separate enable pins (U301 inverter / direct enable). U312 buffers the
//   selected XOCLK copy to the FPGA mclk_p pin; the LMK1C1108 trees
//   clock the external reclock FF stage: 128x MC100EP52 differential LVPECL
//   D-FFs (Round 29, Fig. 1b). Each FF resamples one LVCMOS18 cascode data
//   pin (resistive shift to its differential D input) and its Q/~Q outputs
//   drive the DMMT5551 steering-cell base pair (Fig. 2) - no CMOS translator.
//   The cascode IOBs launch on cell_clk (mclk-rate MMCM output, phase-aligned
//   to the reclock-FF clock), giving the FF D inputs ~13-16 ns of setup
//   (bom.md 1.4).
//   clk_sel (FPGA output) selects the active oscillator enable:
//     clk_sel = 0 -> 49.152  MHz (48 kHz family)
//     clk_sel = 1 -> 45.1584 MHz (44.1 kHz family)
//   ONE SPI register (0x03 base_rate_sel) drives BOTH the DSP family select
//   and the oscillator family (clk_source_sel is an alias in dac_ctrl_plane) -
//   they can never disagree. XOCLK can be disturbed during enable changes, so
//   sequencer below enforces the safe order in hardware: the register change
//   first reaches the automute FSM (rate_changed -> ST_MUTED, relay drive
//   drops, force_zero), then after MUTE_DELAY_CYCLES (physical relay release)
//   the MMCM is held in reset, clk_sel flips, and the MMCM relocks (~100 us).
//   sys_rst_n stays low until relock, flushing every dsp_clk/cell_clk-domain
//   pipeline (FIR, halfbands, NS, DEM, staging, cascode IOBs -> pins low).
// =============================================================================

module acku15s_dac_top #(
    // RELEASE geometry (ruling 2026-09-03): 256 x 256 = 1,048,576 taps, 4 MB/bank,
    // 31 filters on the 128 MiB coefficient flash unpacked. 1280 x 256 (5.24M)
    // is the proven upper bound (f15b P&R closed). Synth scripts may override.
    parameter int NUM_MACS = 80,    // NUM_MACS % MACS_PER_U == 0; taps = 16*NUM_MACS*TAPS_PER_PHASE (80 -> 5.24M @ TPP=256)
    parameter int SPLIT_MACS = 12,  // schema 4: main-lobe MACs {NUM_MACS-SPLIT_MACS..NUM_MACS-1} run 36b hi/lo coefs
    parameter int TAPS_PER_PHASE = 256, // Power of 2, <=256; taps = 16*NUM_MACS*TAPS_PER_PHASE
    parameter int CFLASH_DEVICE_ADDR_BITS = 28, // 28 for four 2-Gb devices; 27 for four 1-Gb devices
    parameter int MUTE_DELAY_CYCLES = 4_000_000  // 20 ms @ 200 MHz: automute relay
                                                 // physical release before the mux
                                                 // flips (shorten in simulation)
)(
    // Base Clocks & Reset (all differential)
    input  logic        clk_200m_p,    // SOM 200 MHz user clock, B94_L5_P (G12)
    input  logic        clk_200m_n,    // SOM 200 MHz user clock, B94_L5_N (G11)
    input  logic        mclk_p,        // Carrier LVCMOS18 clock copy, B94_L6_P (F11, GC)
    input  logic        mclk_n,        // B94_L6_N (E11, GC) - reserved, carrier no-connect
    output logic        clk_sel,       // Carrier enable polarity: 0=49.152, 1=45.1584 MHz

    input  logic        ext_rst_n,
    input  logic        test_select_n,
    input  logic        test_step_n,
    input  logic        pg_all,
    output logic        test_led,

    // I2S Ingress
    output logic        i2s_bclk,
    output logic        i2s_lrclk,
    input  logic        i2s_data,
    input  logic        i2s_data2,

    // ARM SPI Interface (Control Plane)
    // Dual host SPI — XMOS audio bridge + host AP (isolated on carrier).
    // Both read the full register map; write access is partitioned inside
    // dac_ctrl_plane (XMOS = audio-path subset, AP = full).
    input  logic        spi_xmos_sclk,
    input  logic        spi_xmos_cs_n,
    input  logic        spi_xmos_mosi,
    output logic        spi_xmos_miso,
    input  logic        spi_ap_sclk,
    input  logic        spi_ap_cs_n,
    input  logic        spi_ap_mosi,
    output logic        spi_ap_miso,
    output logic        spi_ap_irq_n,  // Active-low IRQ to AP
    output logic        fpga_irq_n,    // Active-low IRQ to XMOS (sticky errors)

    // Hardware Control Plane (Fig. 4d relay set)
    output logic        relay_line_mute,      // energized = line XLR unmuted
    // relay_hp_mute / relay_hp_rails removed 2026-11-14: no headphone stage
    // (OUTSEL register retired; line XLR is the only output).
    output logic [1:0]  relay_level,          // IDLE (driven 0): level is a digital gain cap since bom 7 ruling 2026-10-07; pins kept in the XDC, no-connect on J1

    // Debug / Status LED (BC33) + board-level debug LEDs (J1)
    output logic        led_status,
    output logic [3:0]  led_debug,     // [3]=clk_locked [2]=ddr4_calib [1]=i2s_err [0]=force_zero

    // QSPI Flash 1 -- on-module user flash (MT25QU512, fixed SoM pins:
    // AV11/AM12-AR13, not on connectors). Flash 0 accessed via STARTUPE3.
    output logic        qspi1_cs_n,
    inout  wire  [3:0]  qspi1_dq,

    // Carrier coefficient flash (bom item 18b): four Macronix MX66UM NORs
    // on one x1 SPI bus, bank-65 pins on J2. All four CS sites are active.
    // CFLASH_DEVICE_ADDR_BITS selects 2-Gb (28) vs 1-Gb (27) local addressing.
    // SCK is a user-IO forwarded copy of the engine clock.
    output logic        cf_sck,
    output logic [3:0]  cf_cs_n,
    inout  wire  [3:0]  cf_dq,

    // Direct cascode cell outputs -- IOB-registered on cell_clk, < 50 ps
    // inter-cell skew. 1 pin per cell, 64 per channel, 128 total. On ACKU15S:
    // column-mirrored on J4 banks 69/70/71 (L = cols A/B, R = cols C/D);
    // external MC100EP52 reclock FFs generate the
    // complementary base-drive pair (Fig. 1b)
    output logic [63:0] cascode_l,
    output logic [63:0] cascode_r,

    // DDR4 Interface -- banks 66/67/68, on-module 200 MHz ref (AR32/AT32)
    // TOPOLOGY (ACKU15S): 5x Nanya NT5AD512M16C4-HR x16 = 80 DQ non-ECC,
    // 10 GB, 2666 Mbps; 10 byte lanes.
    input  wire         ddr4_clkref_p,
    input  wire         ddr4_clkref_n,
    inout  wire  [63:0] ddr4_dq,
    inout  wire  [7:0]  ddr4_dqs_c,
    inout  wire  [7:0]  ddr4_dqs_t,
    inout  wire  [7:0]  ddr4_dm_dbi_n,
    output wire  [16:0] ddr4_addr,
    output wire  [1:0]  ddr4_ba,
    output wire  [0:0]  ddr4_bg,
    output wire  [0:0]  ddr4_cs_n,
    output wire  [0:0]  ddr4_cke,
    output wire  [0:0]  ddr4_odt,
    output wire         ddr4_act_n,
    output wire  [0:0]  ddr4_ck_t,
    output wire  [0:0]  ddr4_ck_c,
    output wire         ddr4_reset_n
);

    // ==============================================================
    // Clocks & Reset
    // ==============================================================
    logic clk_200m;       // Single-ended after IBUFDS
    logic mclk_ibuf;      // Single-ended after IBUF
    logic mclk;           // BUFG'd mclk (HDIO pin -> global route -> MMCM CLKIN1)
    logic dsp_clk;
    logic clk_locked;
    logic sys_rst_n, sys_rst_fir_n;
    logic base_rate_sel;
    logic clk_source_sel;

    // Differential-to-single-ended clock buffers
    IBUFDS u_ibufds_200m (
        .I  (clk_200m_p),
        .IB (clk_200m_n),
        .O  (clk_200m)
    );

    IBUF u_ibuf_mclk (
        .I  (mclk_p),
        .O  (mclk_ibuf)
    );

    // mclk_p is on bank 94 (HDIO). HDGC pins reach BUFGs but have no route
    // to MMCM sites (DRC PLHDIO-4) -- buffer onto the global clock network
    // so MMCM.CLKIN1 is legally sourced. BUFG insertion delay adds to the
    // pad->CLKIN1 path; CLKOUT1_PHASE=90deg margin re-verified at sign-off.
    BUFG u_bufg_mclkin (
        .I  (mclk_ibuf),
        .O  (mclk)
    );

    // --------------------------------------------------------------
    // Stream-rate transaction owns oscillator selection and path reset.
    // Mute precedes reset/switch/relock. The startup guard clears FIR history
    // before serial clocks restart. DDR remains running across rate changes.
    // --------------------------------------------------------------
    logic mmcm_rst, stream_path_reset, stream_busy, stream_clock_ready, serial_enable;
    logic [2:0] stream_rate_request, applied_stream_rate;
    logic stream_rate_toggle, stream_rate_ack, stream_source_valid;
    logic i2s_src_sel, stream_valid_sel;   // dual-source 2026-11-20: sel + muxed stream-live
    logic [4:0] i2s_rx_trim;
    logic core_stream_fault, serial_fault;
    // clk_200m launch regs (CDC-10) + their dsp_clk-side registers, all
    // declared here because the dsp_clk capture block above uses them.
    logic [2:0] level_target_q;
    logic       level_req_tog;
    logic [4:0] i2s_rx_trim_q;
    logic       stream_valid_sel_q;
    logic       stream_fault_dsp, i2s_fault_dsp;
    logic core_dpd_busy, dpd_deadline_miss, cal_write_reject_toggle;
    (* ASYNC_REG = "TRUE" *) logic [1:0] stream_fault_sync;
    (* ASYNC_REG = "TRUE" *) logic [1:0] audio_ready_sync;
    // dpd_deadline_miss is a sticky dsp_clk level (holds until sys_rst_n /
    // stream teardown), so a plain 2-FF level sync is CDC-safe.
    (* ASYNC_REG = "TRUE" *) logic [1:0] dpd_miss_sync;
    logic audio_frame_ready;
    always_ff @(posedge clk_200m) begin
        if (!ext_rst_n) begin
            stream_fault_sync <= 0;
            audio_ready_sync  <= '0;
            dpd_miss_sync     <= '0;
        end else begin
            stream_fault_sync <= {stream_fault_sync[0], stream_fault_dsp};
            audio_ready_sync  <= {audio_ready_sync[0], audio_frame_ready};
            dpd_miss_sync     <= {dpd_miss_sync[0], dpd_deadline_miss};
        end
    end
    stream_rate_controller #(
        .MUTE_CYCLES(MUTE_DELAY_CYCLES),
        .STARTUP_CYCLES(TAPS_PER_PHASE * 2 + 4096)
    ) u_stream_rate (
        .clk(clk_200m), .rst_n(ext_rst_n), .clk_locked(clk_locked),
        .requested_rate(stream_rate_request), .req_toggle(stream_rate_toggle),
        .ack_toggle(stream_rate_ack), .applied_rate(applied_stream_rate),
        .busy(stream_busy), .ready(stream_clock_ready), .mmcm_rst(mmcm_rst),
        .path_reset(stream_path_reset), .clk_sel(clk_sel), .serial_enable(serial_enable)
    );

    // SPI control signals (clk_200m -> dsp_clk)
    (* MARK_DEBUG = "TRUE" *) logic level_switch_req;
    logic stream_valid_dsp;
    logic base_rate_sel_sync;
    logic [2:0] level_target;

    // Reset synchronizer + 2-stage replicable fanout tree across SLRs.
    // Async assertion ensures immediate flush even while dsp_clk is stopped
    // during MMCM oscillator-switch resets; non-ASYNC_REG tree stages allow
    // Vivado to replicate sys_rst_n per SLR / DSP column.
    wire dsp_reset_release = ext_rst_n && clk_locked && !stream_path_reset;
    (* ASYNC_REG = "TRUE" *) logic [1:0] dsp_reset_sync;
    always_ff @(posedge dsp_clk or negedge dsp_reset_release) begin
        if (!dsp_reset_release) dsp_reset_sync <= 2'b00;
        else                    dsp_reset_sync <= {dsp_reset_sync[0], 1'b1};
    end

    (* MAX_FANOUT = 64 *) logic dsp_rst_lvl1_n;
    (* MAX_FANOUT = 64 *) logic dsp_rst_tree_n;
    always_ff @(posedge dsp_clk or negedge dsp_reset_release) begin
        if (!dsp_reset_release) begin
            dsp_rst_lvl1_n <= 1'b0;
            dsp_rst_tree_n <= 1'b0;
        end else begin
            dsp_rst_lvl1_n <= dsp_reset_sync[1];
            dsp_rst_tree_n <= dsp_rst_lvl1_n;
        end
    end
    assign sys_rst_n = dsp_rst_tree_n;

    // Dedicated FIR reset tree: u_stereo_fir carries ~8k sinks whose
    // release skew is benign (history_clear_sweep re-zeroes the window
    // BRAMs and clr_s3 clears accumulators post-reset), so its tree gets
    // the relaxed ~2 dsp_clk recovery in the XDC. sys_rst_n keeps
    // single-cycle recovery for one-hot FSMs and Gray pointers
    // (u_automute, u_coef_subsys) where release skew corrupts state.
    (* MAX_FANOUT = 64 *) logic dsp_rst_fir_lvl1_n;
    (* MAX_FANOUT = 64 *) logic dsp_rst_fir_tree_n;
    always_ff @(posedge dsp_clk or negedge dsp_reset_release) begin
        if (!dsp_reset_release) begin
            dsp_rst_fir_lvl1_n <= 1'b0;
            dsp_rst_fir_tree_n <= 1'b0;
        end else begin
            dsp_rst_fir_lvl1_n <= dsp_reset_sync[1];
            dsp_rst_fir_tree_n <= dsp_rst_fir_lvl1_n;
        end
    end
    assign sys_rst_fir_n = dsp_rst_fir_tree_n;

    // CDC: SPI control signals from clk_200m to dsp_clk domain.
    // svalid/rate_sel are single-bit levels -> 2-FF chains.
    // level_target uses the same toggle-handshake as sys_volume below:
    // level_target_q holds the word in clk_200m while level_req_tog toggles
    // on the SPI write pulse; dsp_clk captures the held word on the synced
    // edge. A 3x2-FF bit chain can skew by a cycle and present a torn
    // intermediate code to u_automute (CDC-6).
    // Power-only reset for dsp_clk state that must survive stream-rate
    // changes (asymmetric-reset fix 2026-11-22): sys_rst_n pulses on every
    // rate/source switch, but the automute relay latch, the level-cap state,
    // and the pg_all qualifier must hold through those events. Async-assert,
    // sync-release, same template as the reset trees above.
    (* ASYNC_REG = "TRUE" *) logic [1:0] pwr_rst_sync;
    logic pwr_rst_n;
    always_ff @(posedge dsp_clk or negedge ext_rst_n) begin
        if (!ext_rst_n) pwr_rst_sync <= 2'b00;
        else            pwr_rst_sync <= {pwr_rst_sync[0], 1'b1};
    end
    assign pwr_rst_n = pwr_rst_sync[1];

    (* ASYNC_REG = "TRUE" *) logic [1:0] svalid_sync_chain;
    (* ASYNC_REG = "TRUE" *) logic [1:0] rate_sel_sync_chain;
    (* ASYNC_REG = "TRUE" *) logic [2:0] level_req_tog_sync;
    logic [2:0] level_target_dsp;
    always_ff @(posedge dsp_clk) begin
        if (!sys_rst_n) begin
            svalid_sync_chain      <= '0;
            rate_sel_sync_chain    <= '0;
        end else begin
            svalid_sync_chain      <= {svalid_sync_chain[0], stream_valid_sel_q};
            rate_sel_sync_chain    <= {rate_sel_sync_chain[0], applied_stream_rate[0]};
        end
        // level handshake: power-reset only. Clearing on sys_rst_n would
        // revert level_target_dsp to 3'b000 across a rate change and make
        // u_automute see a bogus level-switch request to 2 Vrms.
        if (!pwr_rst_n) begin
            level_req_tog_sync     <= '0;
            level_target_dsp       <= 3'b000;
        end else begin
            level_req_tog_sync     <= {level_req_tog_sync[1:0], level_req_tog};
            if (level_req_tog_sync[2] ^ level_req_tog_sync[1])
                level_target_dsp <= level_target_q;
        end
    end
    assign stream_valid_dsp       = svalid_sync_chain[1];
    assign base_rate_sel_sync     = rate_sel_sync_chain[1];

    // clk_200m launch registers for the dsp_clk crossings above and for
    // u_i2s_ingress: sync inputs must be driven by a launch-domain
    // register, never a combinational mux (CDC-10). stream_valid_sel and
    // i2s_rx_trim are comb muxes inside u_ctrl_plane; level_target_q holds
    // the SPI word while level_req_tog carries the write pulse as a toggle.
    // All three are quasi-static, so one extra clk_200m is benign.
    always_ff @(posedge clk_200m) begin
        if (!ext_rst_n) begin
            level_target_q     <= 3'b000;
            level_req_tog      <= 1'b0;
            i2s_rx_trim_q      <= 5'd8;
            stream_valid_sel_q <= 1'b0;
        end else begin
            if (level_switch_req) begin
                level_target_q <= level_target;
                level_req_tog  <= ~level_req_tog;
            end
            i2s_rx_trim_q      <= i2s_rx_trim;
            stream_valid_sel_q <= stream_valid_sel;
        end
    end

    logic cell_clk;

    sys_clock_gen u_clk_gen (
        .mclk           (mclk),
        .rst_n          (ext_rst_n),
        .mmcm_rst       (mmcm_rst),
        .dsp_clk        (dsp_clk),
        .cell_clk       (cell_clk),
        .locked         (clk_locked)
    );

    // ==============================================================
    // Inter-module wires
    // ==============================================================

    // DDR4 ui_clk domain
    logic        ddr4_ui_clk;
    logic        ddr4_ui_clk_sync_rst;
    logic        ddr4_init_calib_complete;

    // AXI4 Read (coef_bank_loader <-> ddr4_if)
    logic [31:0] axi_araddr;
    logic [7:0]  axi_arlen;
    logic [2:0]  axi_arsize;
    logic [1:0]  axi_arburst;
    logic        axi_arvalid;
    logic        axi_arready;
    logic [127:0] axi_rdata;
    logic [1:0]  axi_rresp;
    logic        axi_rlast;
    logic        axi_rvalid;
    logic        axi_rready;

    // Coefficient write bus (dsp_clk domain)
    logic        coef_we;
    logic [$clog2(16*TAPS_PER_PHASE)-1:0] coef_waddr;  // coef index within MAC (16 phases * TAPS_PER_PHASE)
    logic signed [17:0]          coef_wdata;
    logic [$clog2(NUM_MACS+SPLIT_MACS+1)-1:0] coef_wmac;  // virtual slots: MACs + hi/lo + exponent

    // Bank switching (dsp_clk domain)
    logic        bank_select;
    logic        bank_load_target;

    // Boot envelope (dsp_clk domain)
    logic [15:0] boot_envelope_gain;

    // Voicing shaper control (Step 2): shadow set clk_200m -> applied set
    // dsp_clk via voicing_commit_ctrl inside dac_coef_subsys
    logic              voicing_sh_en;
    logic signed [26:0] voicing_sh_k2, voicing_sh_k3;
    logic [15:0]       voicing_sh_fid;
    logic              voicing_commit_toggle, voicing_ack_toggle;
    logic              voicing_en;
    logic signed [26:0] voicing_k2, voicing_k3;
    logic              voicing_swap_busy, voicing_err_toggle;
    logic [15:0]       voicing_applied_fid;
    logic              voicing_applied_en;
    logic              voicing_err_seen;      // clk_200m parity -> dsp reset park
    logic              voicing_bank_chg;      // dsp_clk toggle: any bank swap

    // Coef subsystem status (dsp_clk domain; load_err is a ui_clk level)
    logic [3:0]  current_bank_id;
    logic        mgr_busy;
    logic        bank_valid;        // dsp_clk level: FIR active bank holds a good load
    logic        coef_load_done;
    logic        coef_load_err;
    logic [2:0]  coef_load_err_code;

    // SPI control outputs (clk_200m domain)
    logic [31:0] sys_volume;
    logic [31:0] sys_volume_dsp;   // dsp_clk copy (toggle-handshake CDC below)
    logic [3:0]  coef_bank_id;
    logic        coef_load_start;

    // Named-filter toggle list (docs/coef_format_v2.md): filter_id is
    // resolved to a DDR4 bank image by coef_bank_loader's directory walk.
    // filter_next_id is readback-only (0x17) until shadow-bank preload lands.
    logic [15:0] filter_id;
    logic [15:0] filter_next_id;
    logic        filter_load_req;

    // I2S audio (dsp_clk domain)
    logic [23:0] audio_l;
    logic [23:0] audio_r;
    logic        new_sample;
    (* MARK_DEBUG = "TRUE" *) logic i2s_err;

    // Fault ORs are registered in dsp_clk AHEAD of the clk_200m
    // synchronizers: combinational logic into a sync stage can pass
    // sub-cycle glitches into the resolving flop (CDC-10). All sources
    // are dsp_clk levels, so registering adds only ~3 ns of latency,
    // irrelevant for sticky fault reporting.
    always_ff @(posedge dsp_clk) begin
        if (!sys_rst_n) begin
            stream_fault_dsp <= 1'b0;
            i2s_fault_dsp    <= 1'b0;
        end else begin
            stream_fault_dsp <= core_stream_fault || serial_fault;
            i2s_fault_dsp    <= i2s_err || core_stream_fault;
        end
    end

    // Mute / relay control (dsp_clk domain)
    (* MARK_DEBUG = "TRUE" *) logic force_zero;
    (* MARK_DEBUG = "TRUE" *) logic line_mute_drive;
    logic [2:0]                    level_relay_drive;
    logic                          switch_busy;

    // CDC: sys_volume (clk_200m) -> dsp_clk. The AP slews volume live over
    // SPI (user 2026-10-09: AP manages the slew), so the word must land in
    // dsp_clk atomically; a torn capture across a carry boundary would put a
    // wrong operand into the volume multiplier for one sample. Toggle
    // handshake: clk_200m flips vol_tog when the word changes, dsp_clk syncs
    // the toggle and captures the held sys_volume_q word. Consecutive SPI
    // frames are >= 40 SCLK apart, far longer than the 3-cycle capture latency.
    logic        vol_tog;
    logic [31:0] sys_volume_q;
    (* ASYNC_REG = "TRUE" *) logic [2:0] vol_tog_sync;
    always_ff @(posedge clk_200m) begin
        if (!ext_rst_n) begin
            vol_tog      <= 1'b0;
            sys_volume_q <= 32'h0;
        end else begin
            sys_volume_q <= sys_volume;
            if (sys_volume != sys_volume_q) vol_tog <= ~vol_tog;
        end
    end
    always_ff @(posedge dsp_clk) begin
        if (!sys_rst_n) begin
            vol_tog_sync   <= 3'b0;
            sys_volume_dsp <= 32'h0;
        end else begin
            vol_tog_sync <= {vol_tog_sync[1:0], vol_tog};
            if (vol_tog_sync[2] ^ vol_tog_sync[1]) sys_volume_dsp <= sys_volume_q;
        end
    end

    // Output LEVEL as a digital gain cap (bom 7 ruling 2026-10-07; dsp_clk).
    // The applied level code comes from the automute sequencer, which only
    // changes it while muted + force-zeroed, so the gain step is click-free.
    // Q0.17 gain relative to 6 Vrms full scale (17'h10000 = x1):
    //   6 V x1 | 4 V x2/3 | 2 V x1/3 | 0.6 V x1/10 | 0.2 V x1/30
    // Folded into the boot-envelope word the DSP volume stage already
    // multiplies by, so dac_dsp_core is untouched: env_level_gain =
    // boot_envelope_gain * level_gain >> 16 (one 16x17 DSP, slow control).
    // 6 V uses 17'h10000, not 16'hFFFF: the old Q0.16 "unity" computed
    // 0xFFFF*0xFFFF>>16 = 0xFFFE — unity in name only, -1 LSB forever.
    // SNR at the XLR follows the signal (analog floor ~1.4 uV rms is fixed):
    // 132.8 / 129.3 / 123.3 / 112.8 / 103.3 dB0 for 6 / 4 / 2 / 0.6 / 0.2 V.
    logic [16:0] level_gain;
    logic [15:0] env_gain_r;
    logic [32:0] env_product;
    (* use_dsp = "yes" *) logic [15:0] env_level_gain;
    always_ff @(posedge dsp_clk) begin
        case (level_relay_drive)
            3'b000:  level_gain <= 17'd21845;  // 2 Vrms   (x1/3,  -9.54 dB)
            3'b001:  level_gain <= 17'd43691;  // 4 Vrms   (x2/3,  -3.52 dB)
            3'b010:  level_gain <= 17'h10000;  // 6 Vrms   (x1,    exact 0 dB)
            3'b011:  level_gain <= 17'd6554;   // 0.6 Vrms (x1/10, -20.0 dB)
            3'b100:  level_gain <= 17'd2185;   // 0.2 Vrms (x1/30, -29.5 dB)
            default: level_gain <= 17'd21845;  // reserved codes -> 2 V (safe)
        endcase
        // Local input regs give the DSP48E2 clean AREG=1/BREG=1/MREG=1/PREG=1
        // absorption (DPIP-1 under -keep_equivalent_registers, REVIEW-12).
        // +33'h8000 turns the >>16 into round-half-up: 2 Vrms lands exactly
        // on 21845 at full envelope and 6 Vrms (0xFFFF8000>>16) still caps
        // at 16'hFFFF.
        env_gain_r     <= boot_envelope_gain;
        env_product    <= 33'(env_gain_r) * 33'(level_gain) + 33'h8000;
        env_level_gain <= 16'(env_product[32:16]);
    end

    // Sample tick (dsp_clk domain)
    logic        sample_768k_tick;
    logic        fir_frame_done;

    // Coefficient/SoM flash subsystem (x1 SPI controller in clk_200m domain)
    logic [7:0]  flash_cmd_opcode, flash_buf_wdata, flash_buf_waddr;
    logic [7:0]  flash_buf_raddr, flash_buf_rdata;
    logic [1:0]  flash_cmd_target;
    logic        flash_cmd_trigger, flash_cmd_busy, flash_buf_we;
    logic        flash_cmd_err;
    logic [31:0] flash_cmd_addr;
    logic        qspi_rd_req, qspi_rd_active, qspi_rd_byte_valid, qspi_rd_done;
    logic        qspi_rd_stall, qspi_rd_target, boot_src;
    logic [1:0]  qspi_sel_target, qspi_cf_cs_sel;
    logic [31:0] qspi_rd_addr;
    logic [23:0] qspi_rd_len;
    logic [7:0]  qspi_rd_byte;
    logic        qspi_sck, qspi_cs_n, qspi_mosi, qspi_sel_flash0, qspi_miso;
    logic        startup_eos;
    logic        boot_start;
    logic        boot_done, boot_ok, boot_crc_fail, boot_axi_fail, boot_format_fail;
    logic [7:0]  boot_record_count;
    logic [31:0] axi_awaddr;
    logic [7:0]  axi_awlen;
    logic [2:0]  axi_awsize;
    logic [1:0]  axi_awburst;
    logic        axi_awvalid, axi_awready;
    logic [127:0] axi_wdata;
    logic [15:0]  axi_wstrb;
    logic         axi_wlast, axi_wvalid, axi_wready;
    logic [1:0]   axi_bresp;
    logic         axi_bvalid, axi_bready;

    // ==============================================================
    // 1. DDR4 Memory Interface
    // ==============================================================
    dac_ddr4_if u_ddr4_if (
        .ddr4_clkref_p          (ddr4_clkref_p),
        .ddr4_clkref_n          (ddr4_clkref_n),
        .sys_rst_n              (ext_rst_n),
        .ddr4_dq                (ddr4_dq),
        .ddr4_dqs_c             (ddr4_dqs_c),
        .ddr4_dqs_t             (ddr4_dqs_t),
        .ddr4_dm_dbi_n          (ddr4_dm_dbi_n),
        .ddr4_addr              (ddr4_addr),
        .ddr4_ba                (ddr4_ba),
        .ddr4_bg                (ddr4_bg),
        .ddr4_cs_n              (ddr4_cs_n),
        .ddr4_cke               (ddr4_cke),
        .ddr4_odt               (ddr4_odt),
        .ddr4_act_n             (ddr4_act_n),
        .ddr4_ck_t              (ddr4_ck_t),
        .ddr4_ck_c              (ddr4_ck_c),
        .ddr4_reset_n           (ddr4_reset_n),
        .ui_clk                 (ddr4_ui_clk),
        .ui_clk_sync_rst        (ddr4_ui_clk_sync_rst),
        .init_calib_complete    (ddr4_init_calib_complete),
        .m_axi_araddr           (axi_araddr),
        .m_axi_arlen            (axi_arlen),
        .m_axi_arsize           (axi_arsize),
        .m_axi_arburst          (axi_arburst),
        .m_axi_arvalid          (axi_arvalid),
        .m_axi_arready          (axi_arready),
        .m_axi_rdata            (axi_rdata),
        .m_axi_rresp            (axi_rresp),
        .m_axi_rlast            (axi_rlast),
        .m_axi_rvalid           (axi_rvalid),
        .m_axi_rready           (axi_rready),
        .s_axi_awaddr           (axi_awaddr),
        .s_axi_awlen            (axi_awlen),
        .s_axi_awsize           (axi_awsize),
        .s_axi_awburst          (axi_awburst),
        .s_axi_awvalid          (axi_awvalid),
        .s_axi_awready          (axi_awready),
        .s_axi_wdata            (axi_wdata),
        .s_axi_wstrb            (axi_wstrb),
        .s_axi_wlast            (axi_wlast),
        .s_axi_wvalid           (axi_wvalid),
        .s_axi_wready           (axi_wready),
        .s_axi_bresp            (axi_bresp),
        .s_axi_bvalid           (axi_bvalid),
        .s_axi_bready           (axi_bready)
    );

    // ==============================================================
    // 1b. QSPI Flash Subsystem (2026-08-22 -- Steps 2+3 of flash/DDR4 wiring)
    //   - qspi_flash_ctrl: shared x1-SPI engine, three targets
    //       target 0 = SoM Flash 1 (coefficients, bank-65 pins)
    //       target 1 = SoM Flash 0 (bitstream, via STARTUPE3 -- ARM bin updates)
    //       target 2 = carrier coefficient flash (bank-70 pins, 100 MHz)
    //   - qspi_boot_loader: autonomous at EOS+calib -- stages coefficient
    //     records QSPI -> CRC32 -> DDR4; no ARM involvement (user ruling).
    //     Tries the carrier flash first, falls back to SoM Flash 1 (18a).
    //   - ARM update path: ctrl-plane regs 0x10-0x14 / 0x1A-0x1B
    // ==============================================================
    qspi_flash_ctrl #(
        .CF_CKDIV_LOG2       (1), // 200 MHz / 2 -> 100 MHz carrier SCK
        .CF_DEVICE_ADDR_BITS (CFLASH_DEVICE_ADDR_BITS)
    ) u_flash_ctrl (
        .clk            (clk_200m),
        .rst_n          (ext_rst_n),
        .eos            (eos_sync_boot[1]),
        .cmd_opcode     (flash_cmd_opcode),
        .cmd_target     (flash_cmd_target),
        .cmd_addr       (flash_cmd_addr),
        .cmd_trigger    (flash_cmd_trigger),
        .cmd_busy       (flash_cmd_busy),
        .cmd_err        (flash_cmd_err),
        .buf_wdata      (flash_buf_wdata),
        .buf_we         (flash_buf_we),
        .buf_waddr      (flash_buf_waddr),
        .buf_raddr      (flash_buf_raddr),
        .buf_rdata      (flash_buf_rdata),
        .rd_req         (qspi_rd_req),
        .rd_target      (qspi_rd_target),
        .rd_addr        (qspi_rd_addr),
        .rd_len         (qspi_rd_len),
        .rd_stall       (qspi_rd_stall),
        .rd_active      (qspi_rd_active),
        .rd_byte        (qspi_rd_byte),
        .rd_byte_valid  (qspi_rd_byte_valid),
        .rd_done        (qspi_rd_done),
        .spi_sck        (qspi_sck),
        .spi_cs_n       (qspi_cs_n),
        .spi_mosi       (qspi_mosi),
        .sel_target     (qspi_sel_target),
        .sel_flash0     (qspi_sel_flash0),
        .cf_cs_sel      (qspi_cf_cs_sel),
        .spi_miso       (qspi_miso)
    );

    // Boot gate: end-of-startup AND DDR4 calibrated (both synced to clk_200m).
    // These chains DO take ext_rst_n: it also resets the loader FSM and the
    // MIG, so a free-running chain would hold boot_start high for ~2 clk_200m
    // cycles after release and start staging into a re-calibrating DDR4.
    (* ASYNC_REG = "TRUE" *) logic [1:0] calib_sync_boot, eos_sync_boot;
    always_ff @(posedge clk_200m) begin
        if (!ext_rst_n) begin
            calib_sync_boot <= '0;
            eos_sync_boot   <= '0;
        end else begin
            calib_sync_boot <= {calib_sync_boot[0], ddr4_init_calib_complete};
            eos_sync_boot   <= {eos_sync_boot[0],   startup_eos};
        end
    end
    assign boot_start = calib_sync_boot[1] && eos_sync_boot[1];

    qspi_boot_loader #(
        .CF_DEVICE_ADDR_BITS (CFLASH_DEVICE_ADDR_BITS)
    ) u_boot_loader (
        .clk            (clk_200m),
        .rst_n          (ext_rst_n),
        .start          (boot_start),
        .rd_req         (qspi_rd_req),
        .rd_target      (qspi_rd_target),
        .rd_addr        (qspi_rd_addr),
        .rd_len         (qspi_rd_len),
        .rd_stall       (qspi_rd_stall),
        .rd_active      (qspi_rd_active),
        .rd_byte        (qspi_rd_byte),
        .rd_byte_valid  (qspi_rd_byte_valid),
        .rd_done        (qspi_rd_done),
        .boot_done      (boot_done),
        .boot_ok        (boot_ok),
        .crc_fail       (boot_crc_fail),
        .axi_fail       (boot_axi_fail),
        .format_fail    (boot_format_fail),
        .record_count   (boot_record_count),
        .boot_src       (boot_src),
        .ui_clk         (ddr4_ui_clk),
        .ui_rst         (ddr4_ui_clk_sync_rst),
        .m_axi_awaddr   (axi_awaddr),
        .m_axi_awlen    (axi_awlen),
        .m_axi_awsize   (axi_awsize),
        .m_axi_awburst  (axi_awburst),
        .m_axi_awvalid  (axi_awvalid),
        .m_axi_awready  (axi_awready),
        .m_axi_wdata    (axi_wdata),
        .m_axi_wstrb    (axi_wstrb),
        .m_axi_wlast    (axi_wlast),
        .m_axi_wvalid   (axi_wvalid),
        .m_axi_wready   (axi_wready),
        .m_axi_bresp    (axi_bresp),
        .m_axi_bvalid   (axi_bvalid),
        .m_axi_bready   (axi_bready)
    );

    // STARTUPE3: CCLK for both flashes (USRCCLKO) + Flash 0 (config) access.
    //   DO[0] = Flash 0 MOSI, DI[1] = Flash 0 MISO, DO[3:2] = WP/HOLD high,
    //   FCSBO = Flash 0 CS (driven only when sel_flash0)
    logic [3:0] startup_di;
    STARTUPE3 #(
        .PROG_USR      ("FALSE"),
        .SIM_CCLK_FREQ (0.0)
    ) u_startupe3 (
        .CFGCLK    (),
        .CFGMCLK   (),
        .EOS       (startup_eos),
        .PREQ      (),
        .DI        (startup_di),
        .DO        ({2'b11, 1'b0, qspi_mosi}),
        .DTS       (4'b0010),                     // only D1 (MISO) is an input;
                                                  // D2 (WP#) must DRIVE the '1'
                                                  // in DO or Flash-0 WP# floats
        .FCSBO     (qspi_sel_flash0 ? qspi_cs_n : 1'b1),
        .FCSBTS    (1'b0),
        .GSR       (1'b0),
        .GTS       (1'b0),
        .KEYCLEARB (1'b1),
        .PACK      (1'b0),
        .USRCCLKO  ((qspi_sel_target != 2'd2) ? qspi_sck : 1'b0),  // SoM ops only:
                                                  // carrier SCK stays off the
                                                  // shared SoM CCLK trace
        .USRCCLKTS (1'b0),
        .USRDONEO  (1'b1),
        .USRDONETS (1'b1)
    );

    // Flash 1 (coefficients) -- dedicated bank-65 pins, x1 mode:
    //   dq[0] = MOSI, dq[1] = MISO, dq[2]/dq[3] = WP/HOLD held high
    assign qspi1_cs_n  = (qspi_sel_target == 2'd0) ? qspi_cs_n : 1'b1;
    assign qspi1_dq[0] = qspi_mosi;
    assign qspi1_dq[1] = 1'bz;                    // MISO input
    assign qspi1_dq[2] = 1'b1;
    assign qspi1_dq[3] = 1'b1;

    // Carrier coefficient flash - bank-70 pins, x1 SPI (bom 18a). All outputs
    // re-registered on clk_200m so SCK / CS / MOSI leave the IOBs together
    // (one clk of common latency; the engine's SCK-low MOSI setup is unchanged).
    // Carrier fast reads skip the first returned bit to allow tCLQV settling;
    // 100-MHz timing still needs sign-off against the routed return path.
    // All four CS lines are supported/populated; no reserved CS sites.
    (* IOB = "TRUE" *) logic       cf_sck_q;
    (* IOB = "TRUE" *) logic [3:0] cf_cs_n_q;
    (* IOB = "TRUE" *) logic       cf_mosi_q;
    always_ff @(posedge clk_200m) begin
        cf_sck_q  <= (qspi_sel_target == 2'd2) ? qspi_sck : 1'b0;
        cf_mosi_q <= qspi_mosi;
        for (int i = 0; i < 4; i++)
            cf_cs_n_q[i] <= !((qspi_sel_target == 2'd2) && !qspi_cs_n &&
                              (qspi_cf_cs_sel == 2'(i)));
    end
    assign cf_sck   = cf_sck_q;
    assign cf_cs_n  = cf_cs_n_q;
    assign cf_dq[0] = cf_mosi_q;
    assign cf_dq[1] = 1'bz;                       // MISO input
    assign cf_dq[2] = 1'b1;                       // unused SIO2 in x1 mode
    assign cf_dq[3] = 1'b1;                       // unused SIO3 in x1 mode

    always_comb begin
        case (qspi_sel_target)
            2'd1:    qspi_miso = startup_di[1];  // SoM Flash 0 via STARTUPE3
            2'd2:    qspi_miso = cf_dq[1];       // carrier
            default: qspi_miso = qspi1_dq[1];    // SoM Flash 1
        endcase
    end

    // ==============================================================
    // 2. Coefficient Subsystem
    // ==============================================================
    dac_coef_subsys #(
        .NUM_MACS       (NUM_MACS),
        .SPLIT_MACS     (SPLIT_MACS),
        .TAPS_PER_PHASE (TAPS_PER_PHASE)
    ) u_coef_subsys (
        .ui_clk                 (ddr4_ui_clk),
        .ui_clk_sync_rst        (ddr4_ui_clk_sync_rst),
        .dsp_clk                (dsp_clk),
        .sys_rst_n              (sys_rst_n),
        .ext_rst_n              (ext_rst_n),
        .stream_rate            (applied_stream_rate),
        .enforce_stream_rate    (1'b1),
        .sample_768k_tick       (sample_768k_tick),
        .fir_frame_done         (fir_frame_done),
        .coef_bank_id           (coef_bank_id),
        .coef_load_start        (coef_load_start),
        .filter_id              (filter_id),
        .filter_load_req        (filter_load_req),
        .voicing_commit_toggle  (voicing_commit_toggle),
        .voicing_sh_en          (voicing_sh_en),
        .voicing_sh_k2          (voicing_sh_k2),
        .voicing_sh_k3          (voicing_sh_k3),
        .voicing_sh_fid         (voicing_sh_fid),
        .voicing_err_seen       (voicing_err_seen),
        .boot_ok                (boot_ok),
        .m_axi_araddr           (axi_araddr),
        .m_axi_arlen            (axi_arlen),
        .m_axi_arsize           (axi_arsize),
        .m_axi_arburst          (axi_arburst),
        .m_axi_arvalid          (axi_arvalid),
        .m_axi_arready          (axi_arready),
        .m_axi_rdata            (axi_rdata),
        .m_axi_rresp            (axi_rresp),
        .m_axi_rlast            (axi_rlast),
        .m_axi_rvalid           (axi_rvalid),
        .m_axi_rready           (axi_rready),
        .coef_we                (coef_we),
        .coef_waddr             (coef_waddr),
        .coef_wdata             (coef_wdata),
        .coef_wmac              (coef_wmac),
        .bank_select            (bank_select),
        .bank_load_target       (bank_load_target),
        .boot_envelope_gain     (boot_envelope_gain),
        .voicing_en             (voicing_en),
        .voicing_k2             (voicing_k2),
        .voicing_k3             (voicing_k3),
        .voicing_ack_toggle     (voicing_ack_toggle),
        .voicing_swap_busy      (voicing_swap_busy),
        .voicing_err_toggle     (voicing_err_toggle),
        .voicing_applied_fid    (voicing_applied_fid),
        .voicing_applied_en     (voicing_applied_en),
        .voicing_bank_chg       (voicing_bank_chg),
        .current_bank_id        (current_bank_id),
        .mgr_busy               (mgr_busy),
        .bank_valid             (bank_valid),
        .coef_load_done         (coef_load_done),
        .coef_load_err          (coef_load_err),
        .coef_load_err_code     (coef_load_err_code)
    );

    // Calibration coefficient store wiring (see section 3b)
    logic        cal_wr_toggle, cal_commit_toggle;
    logic [8:0]  cal_wr_addr, cal_rd_addr;
    logic [23:0] cal_wr_data, cal_rd_data;
    logic        cal_active_bank, cal_commit_pending, calibration_valid;
    // DPD engines (dsp_clk): cal-store read buses + enable
    logic [3:0][8:0]  dpd_cal_addr;
    logic [3:0][23:0] dpd_cal_data;
    logic             dpd_enable;         // ctrl plane, clk_200m
    logic             dpd_enable_sync;
    logic [1:0][7:0]  cell_test_cfg;
    logic [1:0]       cell_test_req, cell_test_ack;
    logic             cell_test_dc_hold;    // reg 0x22[0], clk_200m -> cell_clk
    logic             rtz_rest_en;          // reg 0x22[1], clk_200m -> cell_clk
    logic [10:0] bench_cmd;
    logic bench_req, bench_ack, bench_ready, bench_busy, bench_available;
    logic [31:0] bench_status;
    (* ASYNC_REG = "TRUE" *) logic [2:0] bench_ctrl_meta, bench_ctrl_sync;
    (* ASYNC_REG = "TRUE" *) logic [1:0] pg_all_sync;
    // bench_ready is a combinational AND inside u_dsp_core (cell_test_ready
    // && cell_test_safe) — registering it on dsp_clk puts a launch flop ahead
    // of the clk_200m synchronizer instead of a 4-term LUT cone (CDC-10,
    // REVIEW-12). Quasi-static bench flag: one dsp_clk is benign.
    logic bench_ready_dsp;
    always_ff @(posedge dsp_clk) begin
        if (!sys_rst_n) bench_ready_dsp <= 1'b0;
        else            bench_ready_dsp <= bench_ready;
    end
    always_ff @(posedge clk_200m) begin
        if (!ext_rst_n) begin bench_ctrl_meta <= 0; bench_ctrl_sync <= 0; end
        else begin
            bench_ctrl_meta <= {pg_all, sys_rst_n, bench_ready_dsp};
            bench_ctrl_sync <= bench_ctrl_meta;
        end
    end
    always_ff @(posedge dsp_clk) begin
        // Power-reset only: clearing this on sys_rst_n would drop the
        // pg_all qualifier on every rate change and re-open the XLR relay
        // through u_automute's sys_ready gate (mechanical click).
        if (!pwr_rst_n) pg_all_sync <= 0;
        else pg_all_sync <= {pg_all_sync[0], pg_all};
    end
    bench_test_controller u_bench_ctrl (
        .clk(clk_200m), .rst_n(ext_rst_n), .select_n(test_select_n), .step_n(test_step_n),
        .available(bench_available), .ready(&bench_ctrl_sync),
        .healthy(bench_ctrl_sync[2] && bench_ctrl_sync[1]), .rate_48(applied_stream_rate[0]),
        .cmd_ack(bench_ack), .cmd_req(bench_req), .cmd(bench_cmd),
        .busy(bench_busy), .led(test_led), .status(bench_status)
    );
    (* ASYNC_REG = "TRUE" *) logic [1:0] dpd_en_sync_ff;
    always_ff @(posedge dsp_clk)
        dpd_en_sync_ff <= {dpd_en_sync_ff[0], dpd_enable};
    assign dpd_enable_sync = dpd_en_sync_ff[1];

    // ==============================================================
    // 3. Control Plane (SPI + relays)
    // ==============================================================
    dac_ctrl_plane u_ctrl_plane (
        .clk                    (clk_200m),
        .ext_rst_n              (ext_rst_n),
        .spi_xmos_sclk          (spi_xmos_sclk),
        .spi_xmos_cs_n          (spi_xmos_cs_n),
        .spi_xmos_mosi          (spi_xmos_mosi),
        .spi_xmos_miso          (spi_xmos_miso),
        .spi_ap_sclk            (spi_ap_sclk),
        .spi_ap_cs_n            (spi_ap_cs_n),
        .spi_ap_mosi            (spi_ap_mosi),
        .spi_ap_miso            (spi_ap_miso),
        .spi_ap_irq_n           (spi_ap_irq_n),
        .fpga_irq_n             (fpga_irq_n),
        .level_switch_req       (level_switch_req),
        .level_target           (level_target),
        .mgr_busy               (mgr_busy),
        .bank_valid             (bank_valid),
        .coef_load_done         (coef_load_done),
        .current_bank_id        (current_bank_id),
        .coef_load_err          (coef_load_err),
        .coef_load_err_code     (coef_load_err_code),
        .cal_write_reject_toggle(cal_write_reject_toggle),
        .i2s_err                (i2s_fault_dsp),
        .switch_busy            (switch_busy),
        .clk_locked             (clk_locked),
        .ddr4_init_calib_complete (ddr4_init_calib_complete),
        .line_mute_status       (line_mute_drive),
        .sys_volume             (sys_volume),
        .base_rate_sel          (base_rate_sel),
        .clk_source_sel         (clk_source_sel),
        .coef_bank_id           (coef_bank_id),
        .coef_load_start        (coef_load_start),
        .filter_id              (filter_id),
        .filter_next_id         (filter_next_id),
        .filter_load_req        (filter_load_req),
        .cal_wr_toggle          (cal_wr_toggle),
        .cal_wr_addr            (cal_wr_addr),
        .cal_wr_data            (cal_wr_data),
        .cal_commit_toggle      (cal_commit_toggle),
        .cal_rd_addr            (cal_rd_addr),
        .cal_rd_data            (cal_rd_data),
        .cal_active_bank        (cal_active_bank),
        .cal_commit_pending     (cal_commit_pending),
        .calibration_valid      (calibration_valid),
        .flash_cmd_opcode       (flash_cmd_opcode),
        .flash_cmd_target       (flash_cmd_target),
        .flash_cmd_addr         (flash_cmd_addr),
        .flash_cmd_trigger      (flash_cmd_trigger),
        .flash_cmd_busy         (flash_cmd_busy),
        .flash_cmd_err          (flash_cmd_err),
        .flash_buf_wdata        (flash_buf_wdata),
        .flash_buf_we           (flash_buf_we),
        .flash_buf_waddr        (flash_buf_waddr),
        .flash_buf_raddr        (flash_buf_raddr),
        .flash_buf_rdata        (flash_buf_rdata),
        .boot_done              (boot_done),
        .boot_ok                (boot_ok),
        .boot_crc_fail          (boot_crc_fail),
        .boot_axi_fail          (boot_axi_fail || boot_format_fail),
        .boot_record_count      (boot_record_count),
        .boot_src               (boot_src),
        .dpd_enable             (dpd_enable),
        .cell_test_cfg          (cell_test_cfg),
        .cell_test_req          (cell_test_req),
        .cell_test_ack          (cell_test_ack),
        .cell_test_dc_hold      (cell_test_dc_hold),
        .rtz_rest_en            (rtz_rest_en),
        .bench_busy             (bench_busy),
        .bench_status           (bench_status),
        .bench_available        (bench_available),
        .stream_rate_request    (stream_rate_request),
        .stream_rate_toggle     (stream_rate_toggle),
        .stream_source_valid    (stream_source_valid),
        .stream_source_valid2   (),
        .stream_audio_ready     (audio_ready_sync[1]),
        .i2s_src_sel            (i2s_src_sel),
        .stream_valid_sel       (stream_valid_sel),
        .i2s_rx_trim            (i2s_rx_trim),
        .stream_busy            (stream_busy),
        .stream_clocks_ready    (stream_clock_ready),
        .stream_applied_rate    (applied_stream_rate),
        .stream_fault           (stream_fault_sync[1]),
        .dpd_deadline_miss      (dpd_miss_sync[1]),
        .voicing_sh_en          (voicing_sh_en),
        .voicing_sh_k2          (voicing_sh_k2),
        .voicing_sh_k3          (voicing_sh_k3),
        .voicing_sh_fid         (voicing_sh_fid),
        .voicing_commit_toggle  (voicing_commit_toggle),
        .voicing_ack_toggle     (voicing_ack_toggle),
        .voicing_swap_busy      (voicing_swap_busy),
        .voicing_err_toggle     (voicing_err_toggle),
        .voicing_applied_fid    (voicing_applied_fid),
        .voicing_applied_en     (voicing_applied_en),
        .voicing_bank_chg       (voicing_bank_chg),
        .voicing_err_seen       (voicing_err_seen)
    );

    // ==============================================================
    // 3b. Calibration Coefficient Store (Step 6.3/6.7, DECIDED Aug 2026)
    // ARM computes temperature-corrected cal values and writes them here over
    // SPI; the store swaps banks atomically at a sample boundary. The active
    // bank feeds the dpd_engine pair in dac_dsp_core (4 read ports, Step 4D.1).
    // ==============================================================
    cal_coef_store u_cal_store (
        .dsp_clk        (dsp_clk),
        .dsp_rst_n      (sys_rst_n),
        .sample_tick    (sample_768k_tick),
        .dpd_busy       (core_dpd_busy),
        .dpd_rd_addr    (dpd_cal_addr),
        .dpd_rd_data    (dpd_cal_data),
        .ctrl_clk       (clk_200m),
        .ctrl_rst_n     (ext_rst_n),
        .wr_toggle      (cal_wr_toggle),
        .wr_addr        (cal_wr_addr),
        .wr_data        (cal_wr_data),
        .commit_toggle  (cal_commit_toggle),
        .rd_addr        (cal_rd_addr),
        .rd_data        (cal_rd_data),
        .active_bank    (cal_active_bank),
        .commit_pending (cal_commit_pending),
        .write_reject_toggle(cal_write_reject_toggle),
        .calibration_valid(calibration_valid)
    );

    // ==============================================================
    // 4. I2S Ingress
    // ==============================================================
    i2s_master_ingress u_i2s_ingress (
        .dsp_clk                (dsp_clk),
        .cell_clk               (cell_clk),
        .rst_n                  (sys_rst_n),
        .enable                 (serial_enable),
        .source_valid           (stream_valid_sel_q), // clk_200m launch flop — comb mux would be CDC-10 (REVIEW-12)
        .rate_shift             (applied_stream_rate[2:1]),
        .rx_trim                (i2s_rx_trim_q),
        .src_sel                (i2s_src_sel),
        .i2s_bclk               (i2s_bclk),
        .i2s_lrclk              (i2s_lrclk),
        .i2s_data               (i2s_data),
        .i2s_data2              (i2s_data2),
        .audio_l                (audio_l),
        .audio_r                (audio_r),
        .new_sample             (new_sample),
        .i2s_err                (i2s_err),
        .transport_fault        (serial_fault),
        .audio_frame_ready      (audio_frame_ready)
    );

    // ==============================================================
    // 3a. Mute / Output Relay Controller
    // ==============================================================
    // Register u_stream_rate's clk_200m unmute-permit decode and synchronize
    // into dsp_clk before driving u_automute's one-hot FSM.
    logic stream_unmute_ok_200m;
    always_ff @(posedge clk_200m) begin
        if (!ext_rst_n) stream_unmute_ok_200m <= 1'b0;
        else            stream_unmute_ok_200m <= !stream_busy && stream_clock_ready;
    end

    (* ASYNC_REG = "TRUE" *) logic [1:0] stream_automute_sync;
    always_ff @(posedge dsp_clk) begin
        if (!sys_rst_n) stream_automute_sync <= 2'b00;
        else            stream_automute_sync <= {stream_automute_sync[0], stream_unmute_ok_200m};
    end

    // Test modes (cell-test enable bit / bench) are the only mid-session
    // relay-open events besides pg_all loss — factory/calibration path
    // (ruling 2026-11-15: relay clicks only at startup + hard faults).
    // All three raw sources are clk_200m-domain; test_active feeds
    // u_automute's FSM + sync-reset cone in dsp_clk, so each is 2-FF synced
    // before the OR — no comb-before-sync crossing (post-synth 2026-11-23:
    // raw bench_busy showed 33 uncovered clk_200m -> dsp_clk endpoints).
    (* ASYNC_REG = "TRUE" *) logic [1:0] cell_test_l_dsync = '0;
    (* ASYNC_REG = "TRUE" *) logic [1:0] cell_test_r_dsync = '0;
    (* ASYNC_REG = "TRUE" *) logic [1:0] bench_busy_dsync  = '0;
    always_ff @(posedge dsp_clk) begin
        cell_test_l_dsync <= {cell_test_l_dsync[0], cell_test_cfg[0][7]};
        cell_test_r_dsync <= {cell_test_r_dsync[0], cell_test_cfg[1][7]};
        bench_busy_dsync  <= {bench_busy_dsync[0],  bench_busy};
    end
    logic test_mode_active;
    assign test_mode_active = cell_test_l_dsync[1] | cell_test_r_dsync[1] |
                              bench_busy_dsync[1];

    // Relay sys_ready: a PLANNED stream-rate transaction (u_stream_rate.busy
    // covers MUTE_WAIT..STARTUP, including the intentional MMCM relock of a
    // 44.1k<->48k family switch) counts as "ready" so clk_locked dipping
    // mid-transaction does not click the mechanical relay. An UNPLANNED
    // unlock (state==RUN, busy==0) still opens it. Both raw sources are
    // 2-FF synced into dsp_clk before the OR — no comb-before-sync crossing.
    (* ASYNC_REG = "TRUE" *) logic [1:0] clk_lock_dsync    = '0;
    (* ASYNC_REG = "TRUE" *) logic [1:0] stream_busy_dsync = '0;
    always_ff @(posedge dsp_clk) begin
        clk_lock_dsync    <= {clk_lock_dsync[0], clk_locked};
        stream_busy_dsync <= {stream_busy_dsync[0], stream_busy};
    end
    wire sys_ready_relay = pg_all_sync[1] &&
                           (clk_lock_dsync[1] || stream_busy_dsync[1]);

    automute_controller u_automute (
        .clk              (dsp_clk),
        .rst_n            (sys_rst_n),
        .rst_relay_n      (pwr_rst_n),
        .sys_ready        (sys_ready_relay),
        .test_active      (test_mode_active),
        .unmute_req       (stream_valid_dsp && stream_automute_sync[1] && bank_valid),
        .base_rate_sel    (base_rate_sel_sync),
        .i2s_err          (i2s_err || core_stream_fault),
        .level_target     (level_target_dsp),
        .line_mute_drive  (line_mute_drive),
        .level_relay_drive(level_relay_drive),
        .force_zero       (force_zero),
        .switch_busy      (switch_busy)
    );

    // Relay follows the drive FSM; pg_all is an independent hard drop on top
    // of the FSM's sys_ready gate (belt-and-suspenders power-fault cut).
    assign relay_line_mute = line_mute_drive && pg_all_sync[1];
    assign relay_level     = 2'b00;   // no level relays on the board (bom 7, 2026-10-07)

    assign led_debug = {clk_locked, ddr4_init_calib_complete, (i2s_err || core_stream_fault), force_zero};
    assign led_status = boot_ok;

    // Debug ILA (control-plane clock, captures SPI/automute status)
    // Enable with +define+ILA_EN during synthesis
`ifdef ILA_EN
    ila_wrapper #(
        .PROBE_WIDTH (16)
    ) u_ila_ctrl (
        // NOTE: probe mixes domains — stream_valid_dsp / level_switch_req /
        // dpd_deadline_miss are dsp_clk signals sampled on clk_200m. All are
        // levels (valid/fault are sticky until reset), so only edge timing —
        // not value — is ambiguous. For pulse-accurate debug use a dsp_clk ILA.
        .clk   (clk_200m),
        .probe ({stream_valid_dsp, level_switch_req, fpga_irq_n,
                 line_mute_drive,
                 force_zero, i2s_err, dpd_deadline_miss, 9'b0})
    );
`endif

    // ==============================================================
    // 5. DSP Core (FIRx16 + HB1/2/3 + volume + dither + NS + DEM + cascode)
    // ==============================================================
    dac_dsp_core #(
        .NUM_MACS               (NUM_MACS),
        .SPLIT_MACS             (SPLIT_MACS),
        .TAPS_PER_PHASE         (TAPS_PER_PHASE)
    ) u_dsp_core (
        .dsp_clk                (dsp_clk),
        .cell_clk               (cell_clk),
        .sys_rst_n              (sys_rst_n),
        .fir_rst_n              (sys_rst_fir_n),
        .audio_l                (audio_l),
        .audio_r                (audio_r),
        .new_sample             (new_sample),
        .force_zero             (force_zero),
        .rate_shift             (applied_stream_rate[2:1]),
        .stream_fault           (core_stream_fault),
        .coef_we                (coef_we),
        .coef_waddr             (coef_waddr),
        .coef_wdata             (coef_wdata),
        .coef_wmac              (coef_wmac),
        .bank_select            (bank_select),
        .bank_load_target       (bank_load_target),
        // Layer-2 voicing shaper — applied set from voicing_commit_ctrl in
        // dac_coef_subsys (SPI regs 0x1D-0x1F; frame-synced atomic apply).
        .voicing_en             (voicing_en),
        .voicing_k2             (voicing_k2),
        .voicing_k3             (voicing_k3),
        .sys_volume             (sys_volume_dsp),
        .boot_envelope_gain     (env_level_gain),   // boot envelope x LEVEL cap (see level_gain above)
        .cell_test_cfg          (cell_test_cfg),
        .cell_test_req          (cell_test_req),
        .cell_test_ack          (cell_test_ack),
        .cell_test_dc_hold      (cell_test_dc_hold),
        .rtz_rest_en            (rtz_rest_en),
        .cell_test_safe         (force_zero && !line_mute_drive && pg_all_sync[1]),
        .bench_req              (bench_req),
        .bench_cmd              (bench_cmd),
        .bench_ack              (bench_ack),
        .bench_ready            (bench_ready),
        .dpd_enable             (dpd_enable_sync),
        .dpd_cal_addr           (dpd_cal_addr),
        .dpd_cal_data           (dpd_cal_data),
        .dpd_busy               (core_dpd_busy),
        .dpd_deadline_miss      (dpd_deadline_miss),
        .sample_768k_tick       (sample_768k_tick),
        .fir_frame_done         (fir_frame_done),
        .cascode_l              (cascode_l),
        .cascode_r              (cascode_r)
    );

endmodule

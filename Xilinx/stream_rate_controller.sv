`timescale 1ns / 1ps

// Control-domain transaction: rate_code={log2(native/base), family48}.
// The command bus remains stable until ack_toggle matches req_toggle.
module stream_rate_controller #(
    parameter int MUTE_CYCLES = 4000000,
    // clk_sel enables the XO E/D pins; a CCHD-957 needs ~2-5 ms to reach
    // stable output, and the MMCM must stay in RST until CLKIN oscillates
    // (UG572). 5 ms covers worst-case XO startup.
    parameter int SETTLE_CYCLES = 1000000,
    parameter int STARTUP_CYCLES = 4096,
    // LOCK_WAIT watchdog: a lock loss with relock_req==0 (same-family switch,
    // or a glitch in MUTE_WAIT/SETTLE/STARTUP) lands here with no mmcm_rst
    // pulse ever issued — an MMCM that needs RST to re-acquire would hang
    // forever without the timeout retry. 10 ms covers XO+MMCM lock time.
    parameter int LOCK_TIMEOUT_CYCLES = 2000000
) (
    input logic clk, rst_n, clk_locked,
    input logic [2:0] requested_rate,
    input logic req_toggle,
    output logic ack_toggle,
    output logic [2:0] applied_rate,
    output logic busy, ready, mmcm_rst, path_reset, clk_sel, serial_enable
);
    typedef enum logic [2:0] {MUTE_WAIT, RESET_CLOCK, SETTLE, LOCK_WAIT, STARTUP, RUN} state_t;
    state_t state;
    logic [31:0] timer;
    logic [2:0] target;
    logic request_epoch;
    // relock_req: a same-oscillator-family rate change (target[0] ==
    // applied_rate[0], e.g. 48k -> 96k) does not need an MMCM reset — only
    // the DSP pipeline flush that path_reset provides. Keeping clk_locked
    // high through such transactions also keeps the analog automute relay
    // quiet (no mechanical click on routine rate switches). An UNPLANNED
    // unlock always forces a full relock.
    logic relock_req;
    (* ASYNC_REG = "TRUE" *) logic [1:0] lock_sync;

    assign busy = state != RUN || req_toggle != ack_toggle;
    assign ready = state == RUN && lock_sync[1] && !busy;
    // Carrier hardware: low enables 49.152MHz, high enables 45.1584MHz.
    assign clk_sel = ~applied_rate[0];
    // mmcm_rst / path_reset / serial_enable are registered in the FSM block
    // below: a combinational decode of state[2:0] glitches on multi-bit
    // transitions (RUN=101 -> MUTE_WAIT=000 flips two bits; transient 001/100
    // drops serial_enable low mid-sample, an audible pop before MUTE_WAIT
    // even starts; RESET_CLOCK=001 -> SETTLE=010 can nick path_reset through
    // transient 000). Registered Moore outputs are glitch-free by
    // construction; the 1-cycle delay is negligible vs the timer scales.

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= RESET_CLOCK;
            timer <= 0;
            target <= 0;
            applied_rate <= 0;
            request_epoch <= 0;
            relock_req <= 1'b1;     // power-on: first acquire is a full relock
            ack_toggle <= 0;
            lock_sync <= 0;
            mmcm_rst <= 1'b1;
            path_reset <= 1'b1;
            serial_enable <= 1'b0;
        end else begin
            lock_sync <= {lock_sync[0], clk_locked};
            // Registered glitch-free outputs (CDC-10: comb decode of a
            // multi-bit state transition can glitch into async sync chains)
            mmcm_rst      <= (state == RESET_CLOCK || state == SETTLE) && relock_req;
            path_reset    <= state == RESET_CLOCK || state == SETTLE || state == LOCK_WAIT;
            serial_enable <= state == RUN || state == MUTE_WAIT;
            case (state)
                RUN: begin
                    if (req_toggle != ack_toggle) begin
                        target <= requested_rate;
                        request_epoch <= req_toggle;
                        // Family switch (44.1k<->48k) needs the MMCM reset;
                        // same-family changes keep the clock locked.
                        relock_req <= (requested_rate[0] != applied_rate[0]);
                        timer <= MUTE_CYCLES - 1;
                        state <= MUTE_WAIT;
                    end else if (!lock_sync[1]) begin
                        target <= applied_rate;
                        relock_req <= 1'b1;   // unplanned unlock: full relock
                        timer <= MUTE_CYCLES - 1;
                        state <= MUTE_WAIT;
                    end
                end
                MUTE_WAIT: if (timer == 0) state <= RESET_CLOCK;
                           else timer <= timer - 1;
                RESET_CLOCK: begin
                    applied_rate <= target;
                    timer <= SETTLE_CYCLES - 1;
                    state <= SETTLE;
                end
                SETTLE: if (timer == 0) begin
                           timer <= LOCK_TIMEOUT_CYCLES - 1;
                           state <= LOCK_WAIT;
                        end else timer <= timer - 1;
                LOCK_WAIT: if (lock_sync[1]) begin
                    timer <= STARTUP_CYCLES - 1;
                    state <= STARTUP;
                end else if (timer == 0) begin
                    // Lock never arrived and this transit may not have pulsed
                    // mmcm_rst (same-family relock_req==0, or a mid-SETTLE /
                    // STARTUP glitch). Force a full relock and retry.
                    relock_req <= 1'b1;
                    state <= RESET_CLOCK;
                end else timer <= timer - 1;
                STARTUP: begin
                    if (!lock_sync[1]) begin
                        timer <= LOCK_TIMEOUT_CYCLES - 1;
                        state <= LOCK_WAIT;
                    end else if (timer == 0) begin
                        ack_toggle <= request_epoch;
                        state <= RUN;
                    end else timer <= timer - 1;
                end
                default: state <= RESET_CLOCK;
            endcase
        end
    end
endmodule

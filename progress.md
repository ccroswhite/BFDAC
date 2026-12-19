# BFDAC Progress Notes — RTL + Analog Converter
_Last updated: 2026-12-14 (RESCELL PIVOT ratified: 2x D-FF per cell, ISO6760 moat, pi-filter locked at 680 nH)_

## RESCELL PIVOT — TEAM-APPROVED 2026-12-14
Cascode/BJT cell struck -> **2x D-FF per cell**: `sel -> FF1.D` direct, `sel -> SN74LVC2G04 inverter -> FF2.D`
(both FFs are units of the SAME SN74LVC374A package = ~30 ps leg matching, inverter jitter pre-clock-domain =
invisible). `Q_p -> Rp 2.2k -> cas_p`, `Q_m -> Rm 2.2k -> cas_m`. 4 cells per 374A pkg (constant conductance
per pkg) -> 16 pkgs/ch; inverter pkgs at the 374A D-pin edge, powered off the same per-pkg ferrite island.
- FROZEN PARTS (per channel / board): SN74LVC374ARGYR x16/x32 (4 cells/pkg, U1301-16/U2301-16);
  SN74LVC2G04DRLR x32/x64 (2 pkgs per FF pkg, U1401-32/U2401-32); RG1608P-222-B-T5 2.2k x128/x256 (+2 R_ld);
  ISO6760FDWR x11/x22 (64 sel + UNMUTE_EN + 1 spare per ch, U440-450 L / U451-461 R; F = fail-safe-low:
  unpowered -> muted for UNMUTE_EN, harmless idle-low for sel). V_VG = V_REF_DAC/2 via ACASA1002U1002P1AT
  10k/10k (0.05% ratio) -> U903-A OPA1612 buffer. V_REF_DAC = U912 LT3045 3.3 V (V8P3 input) for the
  FF/INV islands; ISO6760 VDD2 = V33FF_x (iso transition current stays OFF the reference rail, user ruling).
- CLOCK: 64 loads -> 16 (one per 374A pkg). STRUCK 6 leaf LMK1C1108 per channel (U306-311 L, U332-337 R)
  + dead 33R; root U302/U303 + 2 leaves remain -> MCLK01..16 / MCLKR01..16 (pkg clock on CORE, global net).
- MOAT: new `GND_FPGA` island - ISO6760 primary-side ground + ALL J4 connector ground pins partition onto it
  (user ruling). UNMUTE_EN crosses the moat: U602 (V18/GND_FPGA) -> iso -> UNMUTE_EN_A (analog) -> U601/U603.
- STRUCK with the cascode plant: Si1555DL M5/M6, 2SA1036K QR, DMMT5551, THAT300 quads, replica-FF, padding
  mirrors, bus bleeders, R_bias/C_q4, CASB2/VFR/VCM/VE1/VB1/PADB servos + their LDOs (U906 VE1, U908 P5A,
  U911 VEE15), R_off strings + V_ROFF LDO (U685), 16x AXC8T245. REF5F chain (U901/U902-A) kept stuffed -
  REVIEW ITEM (no rescell consumer).
- IV: R_f 270 -> 183 (RG3216N-1830), C_f 1.3n -> 1.9n (E24 nearest to 1.93n sim), R_ld 2.2k across diffout.
- PI-FILTER LOCKED 680 nH air-core (team data vote vs 10 uH/389 ns): -20.4 dB slam rejection @6.144 MHz for
  ~0.14 deg @20 kHz, 5% LC mismatch CMRR -78 dB class (vs -52 dB at 2 deg), no ferrite HD3 (u_r=1); the sr
  variant's extra +3.6 dB rejection is shunted by R_damp anyway. Parts: LQW2BASR68J00L (unshielded air-core)
  + GRM2165C1H153JA01D 15n + TNPW060327R0FEEA 27R + GRM1885C1H222JA01D 2.2n + TNPW060315R0FEEA/GRM1885C1H102JA01D snubber.
- 131GRX FULL RUN (16384 per, 2.67 ms, 32 ks solver): LS-fit at the EXACT tone f0=1031.25 Hz
  (coherent bin 11 of the 65536-word capture, NON-integer over the 16384 sim window -> any
  integer-bin FFT/LS analysis manufactures "harmonics" from fundamental leakage). Real numbers:
  analog HD2 -115.0 dBc (== D1 gate, zero margin), HD3 -130.5, HD4 -122.2, HD5 -131.4, HD6 -121.4,
  HD7 -124.7, HD8 -133.2 -> D1 MET at -1.0 dBFS (fund = 24.955 codes). Ideal popcount ref shows
  -104..-109 = fit floor of the integer-quantized reference (resid 0.645 codes vs analog 0.188),
  not real stream distortion. **RETRACTION: the earlier "-82 dBc HD2 floor in the RTL/gate-train
  kernel" and the "-30 dBc ideal HD2" readings were both mis-binned-analysis artifacts - no RTL
  HD2/HD3 defect exists. Any analysis on this stimulus must fit at f0 = bin11*Fs/65536, not an
  integer bin of the decimated window.** delay()-B-source OOM fixed (RC-skew replacement) - RAM flat.
- Verified: gen_kicad.py regen + kicad_xcheck PASS (674 endpoints/ch), bom.md regenerated (217 line items).


## ACCEPTANCE SPEC - RATIFIED 2026-09-23 (user: "lock in the design")
Goal: a noise floor beyond the dCS Vivaldi APEX (spec better than -113 dB0,
20-20k unweighted, 6 V) WITHOUT giving up the sound-quality class of dCS /
Chord / Mola Mola / Berkeley / MSB. 128 dB0 is a STRETCH, not a gate.
All figures: analog output, 6 Vrms balanced, 20 Hz-20 kHz unweighted, at the
cell-array cal temperature (temperature-indexed cal table, Step 6.6).
- MUST (go/no-go for hardware and for every future plant change):
    N1  noise >= 120 dB0 (<= 6.0 uV rms at 6 V)
    D1  every harmonic HD2..HD8 <= -115 dBc at -1 dBFS, any in-band fund
    D2  no spur > -120 dB0 (idle tones, DEM patterns, clock/PSU products)
    D3  19+20 kHz equal-tone IMD products <= -115 dBc
    L1  noise floor flat within 1 dB from -60 dBFS to digital silence and
        no level-dependent spurs (P7 long-record test - PROMOTED TO MUST:
        this is the test that separates "measures well" from the dCS class)
- STRETCH: 128 dB0; HD2/HD3 <= -125 dBc (parity with dCS's best harmonic).
- DESIGN RULE that follows: distortion class outranks the last dB of noise.
  A plant that lands 124-126 dB0 but buys 5-10 dB of harmonic margin is
  preferred over 128 dB0 with -116 dBc harmonics. The NPAR=2 front amp and
  the 0.6 ps jitter push were 128-driven and stay as fallbacks only.
- Status vs spec (sim, 45C, LOCKED plant + REAL LVC1G74 base drive, shipping
  chain 125lut + 125c3jw3 + DCOFF 0.5, MIDCODE 32.5 - R114, 2026-09-27):
  N1 128.1 dB0 (3-6 dB sim-to-bench loss still clears 120). D1 gate 126
  HD2 -128.3 / HD3 -135.1 / HD4-8 <= -128.2 dBc - BOTH stretches met.
  D3 gate 127 2f1-f2 -134.1 / 2f2-f1 -137.1. L1 gate 128 added floor
  -142.8 dB0, max bin -153.1 (idle tone killed by DCOFF 0.5). D2 met (R109).
  All MUSTs and both stretches met; hardware capture in progress (hw/kicad).

## Target platform
- XCVU13P-2FHGB2104I on Alinx ACVU13 SOM
- Single top-level: `vu13p_dac_top.sv`
- DSP clock: ~280–357 MHz derived from OCXO via MMCM
- I2S slave: up to 768 kHz (48k family) / 705.6 kHz (44.1k family), 32-bit stereo
- Configuration: ARM SPI master → `dac_ctrl_plane` (no I2C)

## Layout / fabrication constraints (user 2026-10-08 20:46)
- FAB + ASSEMBLY: **JLCPCB** fabricates AND populates the board. Reason: the
  user's own pick-and-place cannot place 0201, and there is no capacity for
  double-sided placement/reflow in-house. Consequences for the design:
  * part selection must stay within JLCPCB's assembly catalogue (basic /
    extended parts) or be consignable; check every BOM line against it.
  * (user 21:14) the 0201 worry was about the SoM, which arrives assembled -
    moot. CARRIER RULE: **0603 is the smallest R/C package**, dropping to
    0402 only where 0603 makes routing genuinely too hard (document each
    exception). Hand-reworkable everywhere by design.
  * stackup, via rules, min track/space, and controlled impedance follow
    JLCPCB's published capabilities (e.g. their 4/6-layer impedance stackups);
    pick the stackup before routing and record it here.
- BRING-UP POPULATION (user 21:14): the first one or two board spins are
  bring-up / tweak boards. Populate ONE channel only (e.g. R) and leave the
  whole L channel DNP; the shared parts (SoM connectors, clocks, power,
  control plane, flash) are populated. gen_kicad: give every per-channel part
  a DNP/variant attribute keyed on the channel so JLC's BOM/CPL export for the
  bring-up variant drops the L channel automatically; also mark bench-tuning
  parts (SET resistors, snubbers, terminations) in the BOM so they can be
  left DNP or fitted with starting values.
- TEST POINTS (user 21:14): add MANY - every rail, every reference, cell drive
  lines (a representative subset), clock nodes, the summing node / VCM /
  output stages, control-plane handshakes. Rules so they do not degrade the
  circuit: (a) analog/high-speed nodes get a small SMD pad or 0603 series-R
  stub tapped off the trace with the shortest possible stub, never a loop
  or through-hole pin on the signal path; (b) clock and cell-drive test points
  are stubs through a series resistor (e.g. 1k) so the probe does not load
  the line; (c) low-impedance / DC nodes (rails, references) can take
  through-hole or large pads freely; (d) every test point has a nearby GND
  pad or pin for a short-spring probe ground; (e) test-point placement is
  part of the match/capacitance budget review, not an afterthought.
- PASSIVE VENDOR POLICY (user 23:21-23:3x). Current gen_kicad passives are
  MY defaults, never discussed: Murata GRM ceramics (19 lines), Yageo RC
  thick / RT thin film (23), Susumu RG 0.1 % (8), Nichicon UKL (4), WIMA
  MKS (2). User preference: KEMET capacitors, VISHAY resistors (Rohm as
  occasional 2nd source). Re-point pass TODO (values/tolerances unchanged):
  R -> Vishay CRCW (non-critical thick), TNPW 0.1 %/25 ppm (precision),
  Rohm MCR 2nd source; C -> Kemet C0G + X7R, T52x polymer for pure bulk;
  keep Nichicon UKL where LOW-LEAKAGE is the spec (q4 base bypass, ref
  filters - Kemet has no equivalent, flag in bom); film -> Kemet R82 /
  Vishay MKP. TWO-TIER PRECISION (user): bring-up boards TNPW everywhere;
  production = TNPW + Vishay Z-foil (VSMP) in the linearity-critical
  positions. => critical positions go on 0805 PADS now (TNPW0805 <->
  VSMP0805 same land) so production is a BOM-only swap; bom gets a
  bring-up MPN and a production MPN column for those lines. Which
  positions are critical = tolerance SENSITIVITY SWEEP in the cosim decks
  (HD2/HD3, L/R gain match), expected ~10/channel: I/V R_f, cell
  current-set, build-outs, VCM/threshold dividers. Order of work: (1)
  sensitivity ranking, (2) vendor re-point + 0805 pads in gen_kicad,
  (3) JLC Basic/Extended/Global/Consign classification of the BOM.
  Still MISSING entirely: power sheet 17(d) LDOs/refs, AXC1T45-class
  translator MPN, mezzanine connectors, test points, mounting hardware.
  (Relay is NOT missing: K4 = Omron G6K-2F-Y DC12 confirmed in gen_kicad
  OUT_PARTS + bom 7, changed from AGN200A12 2026-10-08 for lack of a
  footprint; the stale "MPN TBD" status row in bom.md fixed 23:39.)
  YAGEO PURGED 2026-10-08 23:39 (user: bad experience, never again).
  All 23 Yageo lines -> Vishay, same value/size/tolerance:
    RC0402 thick 1 % (33R 100R 120R 2K2 4K7 470R 10K) -> CRCW0402xxxxFKED
    RT0402 thin 1 % (10R 100R 301R 1K35)              -> TNPW0402xxxxFEEA
                                                  (25 ppm; range 10R-100k OK)
    RT0603 thin 1 % (10R 100R 910R + template)        -> TNPW0603xxxxFEEA
                                                  (template codes -> 4-char
                                                  Vishay: 2R20 47R0 1K00)
    RT2010 574R (Rpad)   -> PAT2010E5740FST1 (0.8 W vs 0.5 W; TNPW e3 no
                            longer lists 2010/2512, PAT does, 25 ppm)
    RT2512 266R / 232R   -> PAT2512E2660FST1 / PAT2512E2320FST1 (1 W)
  Part-number formats checked against the Vishay TNPW e3 and PAT
  datasheets (tol F, TCR E = 25 ppm, EEA / ST1 packaging). gen_kicad
  regenerated, xcheck PASS, netlist: TNPW0402 x776, TNPW0603 x31, CRCW0402
  x179, PAT2010 x8, PAT2512 x8, zero RC/RT left. bom.md Rpad / items
  13-14 wording updated. Murata GRM, Nichicon UKL, WIMA remain for the
  planned vendor re-point pass.
  PRECISION 0603 POSITIONS - RULED 23:44 (user: Susumu has been reliable;
  pick whichever of Susumu/Vishay has the BETTER TOLERANCE per position).
  Datasheet comparison (Susumu RG catalogue vs Vishay TNPW e3):
    Susumu RG1608 W grade = 0.05 % / N 10 ppm, range 47 R..475k
           (V 5 ppm + P 0.02 % exist 100 R..10.2k but made-to-order, T5
           5000-pc reels - production option only)
    Vishay TNPW0603 best = 0.1 % B (Y 10 ppm >= 47 R, E 25 ppm from 1 R)
  -> Susumu wins everywhere it has range. Implemented as precision_r()
  in gen_kicad (value -> MPN): 47 R..475k -> RG1608N-xxxx-W-T1 (0.05 %);
  < 47 R -> TNPW0603xxxxBEEA (0.1 % 25 ppm; Susumu below 47 R is only
  0.1 % / 50 ppm); > 475k -> RG1608P-xxxx-B-T5 (0.1 %). Fixed entries
  upgraded 0.1 % -> 0.05 %: Rt 750 (x128), Rr1 10k (x256), Rsh 156, R_rc
  4.99k, all V_VG/CASB2/PADB divider discretes. Vishay where Susumu has no
  0.05 %: Rbo 10 R build-out, Re 35.7 (NOTE: the previous RG1608N-35R7-W
  MPN did NOT exist - W grade starts at 47 R; option to keep 0.05 % = 2 x
  71.5 R RG1608N-71R5-W in parallel, flagged in the part descr, not done).
  R_f stays RG3216N 0.05 % / 10 ppm; its code fixed 271 -> 2700 (RG3216
  is always 4-digit). 499k stays RG1608P-B (over the W range). xcheck
  PASS; netlist: RG1608N-W x425 over 16 values, RG1608P x4, RG3216N x4,
  TNPW0603-B x8. Production Z-foil tier for the sensitivity-ranked
  positions unchanged (0805 pads still TODO after the ranking).
  APPROVED RESISTOR VENDORS (user 23:49): Vishay, Susumu, STACKPOLE
  (Rohm occasional). Yageo banned. Stackpole = the thick-film jellybean
  2nd source (RMCF 0402 1 % for the CRCW positions; RNCP thin film 1 %
  as a TNPW-F alternate if supply needs it). To be recorded as the
  alternate column in the JLC classification pass.
  PACKAGE POLICY (user 23:51): 0402 ONLY out of necessity, 0603 default.
  Done in gen_kicad: every non-cell 0402 -> 0603 (clock 33 R series x73,
  mclk divider, all pull-ups/straps/LED/I2C R, gate stoppers Rg5/6, Csh
  50p, every 100n decoupling outside the cells) with Vishay CRCW0603 /
  TNPW0603 / Murata GRM188 (0603) MPNs. Remaining 0402 = cell array only:
  cff 100n x128 (FF-pin loop), rs/rp/rstop x768 (array area, base-pin
  stopper) - reason written in each part descr; revisit when the cell
  layout shows whether the SOIC-14/VSSOP-8 pitch leaves room for 0603
  anyway. xcheck PASS; netlist 0402 count = 896, all on CELL sheets.
- OUTPUT LEVEL = DIGITAL GAIN CAP, RTL DONE 2026-10-09 00:52-01:05 (bom 7
  ruling 2026-10-07 had left the RTL still driving relay taps). User asked
  how level works without relays + whether dCS's 0.2 V setting matters:
  answer = with digital level the analog floor (~1.4 uV rms at the XLR)
  is fixed and only the signal shrinks, so SNR-on-paper drops 132.8 ->
  103 dB0 at 0.2 V but absolute noise is at/below a power amp's own input
  noise; the low settings are a safety cap / volume-range convenience for
  direct-to-amp use. Ruled: add 0.6 V and 0.2 V (free), no analog
  switching (option A heat; unbuildable in the TIA at 0.2 V).
  RTL: SPI_W_LEVEL 0x02 now [2:0]: 000=2V 001=4V 010=6V 011=0.6V 100=0.2V.
    automute_controller: level_target/level_relay_drive [2:0]; level
      state in its own always_ff reset ONLY on rst_n; pending = (target
      stable 2 cycles) && (target != applied); applied in ST_SWITCHING.
      level_switch_req port kept but unused.
    vu13p_dac_top: level_gain LUT (Q0.16: 21845/43691/FFFF/6554/2185) x
      boot_envelope_gain -> env_level_gain -> dac_dsp_core
      .boot_envelope_gain (DSP core untouched). relay_level pins driven 0.
      level_target CDC chain 3 bits x 2.
    dac_ctrl_plane: cmd_level [2:0]; CTRL_STATE 0x12 layout now
      {clk_src[5], base_rate[4], outsel[3], level[2:0]} (was [4:0]).
  Two LATENT BUGS fixed by the restructure: (1) level_relay_int was in the
  mute-reset branch -> every SPI mute / i2s_err / rate change silently
  reverted the level to 2 V with no way to re-request the same code;
  (2) level_switch_req was a single 200 MHz pulse through a 2-FF 90 MHz
  chain (could be missed) and was cleared by the mute branch (write while
  muted lost). outsel still uses the pulse scheme - same exposure, HP path
  is removed anyway; leave.
  Tests: tb_automute +4 checks (level survives mute; muted write applied
  on next unmute pass, 0.2 V code) ALL PASS; tb_spi_ctrl_plane ALL PASS
  with the new CTRL_STATE layout; xvlog of top/automute/ctrl_plane clean.
  tb_vu13p_top not re-run (relay_level still [1:0] at the top port).
  VOLUME WORD BUG CONFIRMED + FIXED 2026-10-09 08:35 (user: "definitely
  wrong"): frame is {R/W, addr[7], data[24], crc8} so SPI_W_VOLUME could
  only ever store {8'h00, data[23:0]} -> max 0x00FFFFFF = -48.2 dB below
  the 0xFFFFFFFF every DSP TB + gen_golden_dsp.py used. Fix in
  dac_ctrl_plane: sys_volume <= {data[23:0], 8'h00} (0xFFFFFF ->
  0xFFFFFF00, -0.000003 dB vs simulated unity; 0 -> 0). NO resimulation
  needed: the DSP core / golden model / NS feed scaling were verified at
  the gain SPI now actually delivers. tb_spi_ctrl_plane [1] updated
  (0x001234 -> 0x00123400), ALL PASS. AP driver note: VOLUME is a 24-bit
  linear word, 0xFFFFFF = 0 dB.
  VOLUME RESET -> ZERO 2026-10-09 13:30 (user: at power-on/warm-up mute the
  volume should be zero). Was 0xFFFFFFFF = full scale: an UNMUTE without a
  prior VOLUME write would have played at the full 2 V cap. Now
  sys_volume resets to 0 in dac_ctrl_plane; power-on sequence is: K4
  de-energised (XLR shorted) + force_zero until UNMUTE; boot envelope
  fades 0 -> 1 after coef load (click suppressor only); LEVEL = 2 V;
  VOLUME = 0 until the AP writes it. tb_spi_ctrl_plane / tb_dac_ctrl_plane
  ALL PASS; tb_vu13p_top already writes VOLUME before UNMUTE.
  AP SEQUENCE RULING 2026-10-09 17:25 (user): reset/power-up = muted +
  VOLUME 0; the AP (over SPI) first writes UNMUTE, then steps VOLUME up to
  the user level; the AP owns the slew rate. No RTL ramp. Driver contract:
  UNMUTE (0x04) -> poll CTRL_STATE until relay engaged -> VOLUME (0x01)
  stepped from 0; on MUTE the AP should step VOLUME back to 0 first if it
  wants a fade (MUTE alone is an instant relay/force_zero cut).
  CDC FIX forced by this: sys_volume was consumed raw in dsp_clk (written
  in clk_200m, no synchroniser) - fine while it was a write-once-muted
  value, a tear risk once the AP slews it during playback (0x00FFFF00 ->
  0x01000000 could land as 0x01FFFF00 for a sample = click). vu13p_dac_top
  now has a toggle-handshake capture (vol_tog / vol_tog_sync[2:0] ->
  sys_volume_dsp) feeding dac_dsp_core; XDC line 83 false-path already
  covers clk_200m->dsp_clk. tb_vu13p_top ALL PASS (10).
- BOARD TOPOLOGY (user 21:23-21:26, agreed): production arrangement from
  spin 1 - do NOT build a same-side bring-up board and flip later, because
  the cell-drive match / capacitance budget would have to be tuned twice and
  the thermal operating point (temperature-indexed cal, 45C sims) would
  differ.
  * BOTTOM side: the ACVU13 SoM (8 x ADM6; SoM FPGA faces down and bolts to
    the tub floor = heatsink 1, via the 97.364 + 78 mm hole patterns), the
    4 x MT25Q coefficient QSPI flash (BGA-24, digital, next to J1 bank 70),
    and the power + application-processor connectors to the base tub.
    Tub connectors (user 21:28): BOARD-TO-BOARD MEZZANINE, no cabling. The
    base "tub" holds a POWER + APPLICATION-PROCESSOR board; the carrier
    mates to it from the bottom side, laterally beside the SoM (the SoM +
    heatsink project down to the tub floor, so the power/AP board cannot be
    under the SoM). Replaces J901 Mini-Fit (+12 V) and J501 2x10 AP header.
    Selection criteria (MPN pick with datasheets, bom item):
      - two connector classes, SAME stack height, same vendor family so the
        heights are catalogue-matched: (1) POWER blades for +12 V SoM
        (VU13P SoM is a 5-10 A class load - real power contacts, not pins)
        and the analog rails (+-15A, VEE15, VP10, V33FF, V33CLK, ... per the
        regulation split below), each with its OWN return (analog return,
        digital return, GND_AP kept separate across the connector);
        (2) SIGNAL mezzanine for the isolated AP side: SPI(4) + IRQ, I2S(4),
        AP_RST, I2C(2), PG/status, LED/debug, spares -> ~24-30 pins + GND_AP.
        Candidates: Samtec (matches the ADM6 already used): mPOWER/PowerStrip
        for power + Q Strip (QSH/QTH) / Edge Rate (ERM8/ERF8) / SEARAY for
        signal; Hirose FX/IT families as alternative. Blind-mate needs
        guide pins + float or a rigid standoff pattern shared by both boards.
      - stack height: driven by the tallest bottom-side part of the carrier
        and the power board's top-side parts; pick once, then both connector
        classes come from that height.
      - mating cycles / retention: screw-down standoffs between carrier and
        power board carry the mechanical load, not the connectors.
    REGULATION SPLIT (user 21:33, restating an earlier ruling; PSU design
    itself deferred): every analog rail is LINEAR - R-core transformer ->
    Schottky full-wave bridge + reservoir caps -> FIRST-STAGE LDO with heavy
    filtering (all on the POWER BOARD) -> comes across the mezzanine at
    ~1 V ABOVE the final value -> FINAL LDO ON THE CARRIER right at the sink
    drops it to the exact voltage. So the power connector carries one
    pre-regulated "V+1" feed per analog rail (plus its return), and the
    carrier power sheet 17(d) = final LDOs + local filtering only. The SoM
    +12 V is a SWITCH-MODE supply on the power board with an output filter
    and copious bulk capacitance for the VU13P's load steps; the carrier
    adds its own bulk + filter at J901's replacement (the SoM's +12 V pins).
    Header design: not now.
    B2B PARTITIONING (user 21:39, CONFIRMED 21:52: noisy digital on one side
    of the board, noise-sensitive on the other): THREE connector groups, all
    PUSHED TO THE PCB EDGE, bottom side.
      LEFT edge (NOISY/digital; J1/J2 side of the SoM: +12 V pins on J2,
        flash bank 70, clk_sel, ext_rst_n on J1):
        (a) +12 V SoM power b2b - **12 V @ 15 A** (user figure), fed by the
            switch-mode PSU; its own connector, own return. 15 A sizes the
            contacts: a power-blade part (several contacts in parallel, each
            derated), not a signal-pin connector; 12 V copper on the carrier
            = wide pour / planes from the connector to the J2 +12 V pins;
        (b) AP DATA signal b2b - isolated side (SPI+IRQ, I2S, AP_RST, I2C,
            status, debug, spares, GND_AP).
      RIGHT edge (analog; J5/J6 side: all 64 L cell-drive lines on J6
        banks 64/65, R channel to be assigned on J5/J6 as well):
        (c) ANALOG RAILS power b2b - one or more connectors, one "V+1" feed
            + return per rail, analog returns only; many rails -> allow
            several identical connectors rather than one huge one.
    Consequences: the base-tub power/AP board is effectively TWO boards
    (digital/12 V/AP under the left edge, linear analog PSU under the right)
    since the SoM + heatsink occupy the floor between them.
    Also LEFT/noisy (user 21:56): the relay H-BRIDGE DRIVER (level/output
    relay coils) - coil pulses and its supply belong with the digital side;
    relay coil wiring then crosses to the relays on the analog side as a
    twisted/adjacent pair over ground, far from the summing nodes.
    CLOCK FAN-OUT SIDE - DECIDED (user 21:57, self-corrected): TOP side,
    right next to the FF retimers where the clock is consumed; the clock
    crosses vias ONLY for the single MCLK_P/N pair to the SoM. Reasons:
    the tree is 2 x CCHD-957 -> LMK00304 -> LMK1C1108 root + 8 leaves ->
    64 x 33 R -> 64 cells, i.e. 64+ matched clock lines that all terminate
    on TOP; only ONE differential pair (MCLK_P/N LVDS from LMK00304
    CLKoutB0) goes to the SoM, and that single pair can drop through vias
    to J1 trivially. Bottom-side fan-out would put 64 matched lines through
    64 vias and populate the side we want to keep to connectors + flash,
    and would sit the XOs near the 12 V switcher feed. Plan-view placement
    (not layer): clock block on the top side in the strip ABOVE or BELOW
    the SoM footprint on the right half, so the leaves reach the cells and
    the LVDS pair reaches J1 (left edge) around the SoM corner; or move
    MCLK to a clock-capable pair on J5/J6, which removes the crossing.
    DONE 2026-10-08 21:59 (user: "move the MCLK to a clock-capable pair"):
    MCLK_FPGA -> J6-C30 = B65_L12_P / AW28 (true GC pair, bank 65, VCCIO
    1.8 V; _N = J6-C29 / AY28 left no-connect, reserved for an LVDS
    option); CLK_SEL -> J6-A19 = B65_L16_P / AR25. J1-A17/A16/B5 freed.
    Changed: gen_kicad alinx_used() + texts/descr; vu13p_dac_top.xdc
    mclk_p AW28 / mclk_n AY28 / clk_sel AR25 (IBUFDS->IBUF conversion of
    mclk still the carried TODO). Regenerated: xcheck PASS, ERC = the 2
    known CASB2 notes only, netlist confirms J6 C30 / A19. Free GC pairs
    left on J6: B65_L11, L13, L14, B66_L13, L14.
    CONFLICT FOUND + FIXED (user go 22:07): cascode_r[48..63] (DATR49..64;
    16 lines, not 32 as first stated) sat on J1 bank 69 = LEFT/noisy edge.
    Moved to bank 66 on J6: L15_P/N, L16, L17, L18, L19, L20, L21, L24
    (AT18 AU17 AR17 AT17 AP18 AR18 AP20 AR20 AN18 AN17 AN19 AP19 AM16 AN16
    AL20 AM20 = J6 B59/B58/A59/A58/C50/C49/C53/C52/A52/A51/A54/A53/B57/
    B56/B52/B51), GC pairs B66_L13/L14 untouched, VCCIO_66 already V18.
    Rewritten identically in vu13p_dac_top.xdc s8 and Alinx/
    cascode_pins_gen.txt; gen_kicad alinx_used() now asserts every
    cascode_r pin is on J5/J6; descr/texts updated. Checks: xcheck PASS,
    XDC 283 package pins no duplicates, ERC = 2 known CASB2 notes, netlist
    DATR on J5 = 48 / J6 = 16 / J1 = 0. J1 now carries ONLY flash + control
    plane (+ VCCIO/GND): the left edge is purely digital.
    XO supply V33CLK is a quiet right-side rail. The two reference clocks
    Y301/Y302 (CCHD-957 49.152 / 45.1584) are likewise TOP side, directly
    beside the LMK1C1108 root(s) (user 22:00): the XOCLK net (XO -> 33 R ->
    root U302/U303 + U312 FPGA copy) is the one node whose jitter is not
    retimed anywhere downstream, so it stays millimetres long, over solid
    ground, away from the cell drive bus and the 12 V area.
    All bottom parts OUTSIDE the SoM's 106 x 106 footprint;
    anything inside it must be low-profile (<= ~2 mm until the SoM bottom
    component height is read from the STEP; stack is 5 mm nominal).
  * TOP side: FF retiming, converter cells, analog/output stages, clocks,
    power regulators - the enclosure lid is heatsink 2 and the whole probe
    surface faces up. Test points for any SoM-side net are brought to the
    top via short stubs so the board is never flipped on the bench.
  * BRING-UP FIXTURE: tall standoffs on the 8 holes (clear of SoM + Alinx
    fan/heatsink and of the bottom harness), or a flat aluminium "bench tub
    floor" plate the SoM bolts to (= the real thermal path). Keep the Alinx
    FAN90X90 on the 78 mm pattern whenever the plate is not used.
- LENGTH MATCHING: the cell-array drive lines (FPGA -> J1..J8 -> cell base
  drivers, both channels) and the clock distribution must be length/delay
  matched; the cell-switching skew is part of the DEM/distortion budget, so
  treat the match tolerance as a spec item, not a routing nicety. Alinx's
  SoM-internal lengths (FPGA ball -> ADF6 pin) have to be pulled from the
  SoM design data and folded into the match - the carrier alone is not enough.
- CAPACITANCE BUDGET: every cell drive line gets an explicit load-capacitance
  budget (trace C per unit length for the chosen stackup + connector pin +
  driver input) so the edge rate at the switch base stays inside what the
  LVC1G74 drive / timing sims assumed. Longer runs must be re-simulated,
  not just matched. Record the per-net budget alongside the match table.

## SPI Frame Format
40 bits total: `{R/W[1], addr[7], data[24], crc8[8]}`
- R/W=0 write, R/W=1 read
- CRC-8 poly x^8+x^2+x+1, computed MSB-first over bits[39:8]
- Data field is 24 bits; ARM must not pass values > 24 bits

## SPI Register Map (as of 2026-09-03, `dac_ctrl_plane.sv`; TB coverage `tb_spi_ctrl_plane` / `tb_dac_ctrl_plane`)
Write and read address spaces are independent (same 7-bit address can mean
different things per R/W bit). Unknown read addr returns 0xDEADBEEF; unknown
write addr latches sticky[5].

| Addr | Dir   | Name | Description |
|------|-------|------|-------------|
| 0x01 | Write | VOLUME | 24-bit volume, LEFT-justified into the 32-bit multiplier word: sys_volume = {data[23:0], 8'h00}; 0xFFFFFF = unity (2026-10-09 fix, was right-justified = -48 dB cap) |
| 0x02 | Write | LEVEL | output level cap [2:0], DIGITAL gain: 000=2V 001=4V 010=6V 011=0.6V 100=0.2V rms (applied by automute while muted; survives mute; reset 2V) |
| 0x03 | Write | RATE | RTL draft: alias of STREAM_RATE 0x1A, three-bit native-rate code; old 0/1 meanings retained; verification pending |
| 0x04 | Write | UNMUTE | spi_unmute [0] |
| 0x05 | Write | BANK_LOAD (legacy) | coef_bank_id [3:0] + load trigger — fixed DDR4 slot, bypasses directory |
| 0x07 | Write | OUTSEL | 0=line XLR, 1=headphone |
| 0x08 | Write | FILTER_LIST_CTRL | [0]=clear toggle list; [1]=commit → select entry 0 (FILT_EMPTY if list empty; [0] wins if both) |
| 0x09 | Write | FILTER_LIST_APPEND | [15:0]=filter_id, up to 32 (FILT_FULL rejected) |
| 0x0A | Write | FILTER_SELECT | [16]=advance, [4:0]=index → `filter_load_req` (directory lookup, `docs/coef_format_v2.md`) |
| 0x0B | Write | DAC_MODE | [0]=video_mode (status only; host enforces eligibility) |
| 0x0C | Write | CAL_ADDR | cal_coef_store shadow write pointer [8:0] |
| 0x0D | Write | CAL_DATA | shadow-bank word [23:0], auto-increment (CAL_WRAP rejected) |
| 0x0E | Write | CAL_COMMIT | [0]=1 toggles atomic bank swap at sample tick |
| 0x0F | Write | CAL_RDADDR | active-bank readback address [8:0] |
| 0x10 | Write | FLASH_ADDR_LO | flash_cmd_addr [23:0] |
| 0x11 | Write | FLASH_ADDR_HI | flash_cmd_addr [31:24] + target flash select |
| 0x12 | Write | FLASH_CMD | 0x01 erase / 0x02 program / 0x03 read (FLASH_BUSY / FLASH_OP rejected) |
| 0x13 | Write | FLASH_DATA | page-buffer byte, auto-increment |
| 0x14 | Write | FLASH_PTR | [7:0] write ptr, [15:8] read ptr |
| 0x15 | Write | DPD_EN | [0]=dpd_enable |
| 0x16 | Write | STICKY_W1C | clear sticky bits [7:0]; also clears CMD_ERR_INFO |
| 0x17 | Write | FILTER_SELECT_ID | [15:0]=directory filter_id, bypasses the list (cur_index untouched) → `filter_load_req` |
| 0x18 | Write | CELL_TEST_L | [7]=enable, [6]=test-cell contribution (0 baseline / 1 add cell), [5:0]=cell index 0..63; [23:8]=0; independent left channel |
| 0x19 | Write | CELL_TEST_R | Same format, independent right channel |
| 0x1A | Write | STREAM_RATE | [2:0]={rate_shift[1:0],family48}; codes 0..7 = 44.1/48/88.2/96/176.4/192/352.8/384 kHz; other bits zero |
| 0x1B | Write | STREAM_VALID | [0]=AP-ready; zero on source stop/underrun; other bits zero |
| 0x1C | Write | I2S_RX_TRIM | [4:0]=additional DSP capture cycles (reset 8); source stopped/muted only |
| 0x10 | Read  | MAGIC | 0xDAC02026 |
| 0x11 | Read  | STICKY_ERR | [0] SPI CRC, [1] I2S err, [2] DDR4 calib lost, [3] MMCM unlock, [4] SPI frame length, [5] bad write addr, [6] rejected cmd OR filter load failed, [7] boot/flash error — any set bit asserts `fpga_irq_n` |
| 0x12 | Read  | CTRL_STATE | {clk_source_sel, base_rate_sel, outsel, level[1:0]} |
| 0x13 | Read  | COEF_STATUS | {bank_valid[12], mgr_busy[11], coef_load_done[10], clk_source_sel[9], base_rate_sel[8], current_bank_id[7:4], coef_bank_id[3:0]} — bank_valid = FIR active bank holds a successful load (0 until the first post-boot select) |
| 0x14 | Read  | MUTE_STATUS | {i2s_err, switch_busy, hp_mute, line_mute, unmute} |
| 0x15 | Read  | CLK_STATUS | {dpd_enable, ddr4_calib, clk_locked} |
| 0x16 | Read  | FILTER_LIST_STATUS | {video_mode[11], list_len[10:5], cur_index[4:0]} |
| 0x17 | Read  | FILTER_IDS | {next_in_list_id[15:0], cur_filter_id[15:0]} (informational; no preload) |
| 0x18 | Read  | CAL_STATUS | calibration_valid[11], cal_wr_ptr[10:2], cal_commit_pending[1], cal_active_bank[0] |
| 0x19 | Read  | CAL_RDDATA | active-bank word at CAL_RDADDR |
| 0x1A | Read  | BOOT_STATUS | {boot_record_count, boot_axi_fail, boot_crc_fail, boot_ok, boot_done, flash_cmd_busy} |
| 0x1B | Read  | FLASH_RDDATA | page-buffer byte at FLASH_PTR[15:8] |
| 0x1C | Read  | CMD_ERR_INFO | {addr[6:0], reason[3:0]} of the latest sticky[7:4] event: 1 BAD_ADDR, 2 FLASH_BUSY, 3 FLASH_OP, 4 FILT_FULL, 5 FILT_EMPTY, 6 FILT_RANGE, 7 CAL_WRAP, 8 FLASH_WDT, 9 FRAME_LEN, 0xA FILT_NOTFOUND, 0xB FILT_SIZE, 0xC TEST_BUSY, 0xD TEST_UNSAFE, 0xE TEST_FORMAT |
| 0x1D | Read | CELL_TEST_L | [8]=CDC command pending, [7:0]=last accepted L command; not an analog-settled indicator |
| 0x1E | Read | CELL_TEST_R | Same status for R |
| 0x1F | Read | BENCH_STATUS | Local button controller: busy[0], LED[1], mode[3:2], R-channel[4], step[11:5], rate[12], FSM[15:13], press count[18:16], cancel[19], fault[20]; full protocol in docs/coef_format_v2.md |
| 0x20 | Read | STREAM_STATUS | busy[0], clocks-ready[1], AP-ready[2], bank-valid[3], fault[4], applied rate[7:5], requested rate[10:8], capture trim[15:11], first complete valid PCM frame seen[16] |

Names/addresses/reason codes are defined once in `Xilinx/spi_regs.svh` (`SPI_W_*`, `SPI_R_*`, `SPI_ERR_*`, `SPI_STICKY_*`); `dac_ctrl_plane.sv` decodes exclusively through those macros. TBs keep numeric literals (they document the wire protocol).

## Clock Mux
- `clk_source_sel=0` → `clk_49m` (48/96/192/384/768 kHz family)
- `clk_source_sel=1` → `clk_45m` (44.1/88.2/176.4/352.8/705.6 kHz family)
- ARM must assert reset before switching (BUFGMUX_CTRL + MMCM relock required)

---

## Functional TODO Plan

> **Audit 2026-09-03** (after the filter-directory round, f15b timing closure).
> Items below marked [x] with a "CLOSED" note were completed by later work but
> never ticked here; items marked RTL-OUT had their FPGA half ruled out and
> remain open only as schematic/doc/host work. New RTL findings are TODO-16..24.
> **Open RTL work, in priority order: TODO-24 (1M-tap release config + P&R),
> TODO-23 (32-entry list + select-by-ID), TODO-16 (boot default / boot_load_done),
> TODO-19 (DDR4->FIR system TB), TODO-10 (cal support), TODO-5 (outsel relay
> ruling), TODO-17/18 (hygiene), TODO-20/21 (blocked on rulings/tooling);
> TODO-11 closed 2026-10-09 (superseded by the passive replica).**

- [x] TODO-1: `sys_clock_gen` CLKIN1_PERIOD=22.151 ns, CLKFBOUT_MULT_F=20, CLKINSEL=1, XDC documented
- [x] TODO-2: `gain_switch_busy` wired in `vu13p_dac_top`: automute→wire→ctrl_plane
- [x] TODO-3: `dac_ctrl_plane` header updated to "200 MHz on VU13P"
- [ ] TODO-4 (RTL-OUT, docs/schematic only): Temperature sensors (4 total, per Step 6.6 /
  R86-90 decision): (1) converter section, (2) I/V + reconstruction filter section,
  (3)+(4) one per V section (L/R). **RULED Aug 2026 (plan Step 6.7): sensors sit on the
  APPLICATION PROCESSOR's I2C bus; the ARM computes temperature-corrected coefficients
  and writes them into `cal_coef_store` over SPI (regs 0x0C-0x0F). NO FPGA sensor
  readout, NO FPGA I2C master, NO temp registers in the ctrl plane.** Remaining:
  schematic.html + bom.md (sensor MPN, placement, ARM I2C routing) + block diagram.

### RTL-vs-architecture audit gaps (2026-07-30; status refreshed 2026-09-03)

- [ ] TODO-5: **K3 input-select relay (line/HP) not wired.** Fig 4d + bom.md §7 commit a
  DPDT input-select relay per channel; `automute_controller` sequences `outsel_active`
  internally but exposes NO drive output — no top-level port, no XDC pin. bom.md's
  "(shared with level code, see automute)" note is inconsistent with a physical coil
  needing its own driver bit. Decide + wire: `relay_outsel` output through automute →
  `vu13p_dac_top` → XDC pin → bom.md §7 row correction.
  STATUS 2026-09-03: unchanged. Top ports are still `relay_line_mute / relay_hp_mute /
  relay_hp_rails / relay_level[1:0]`; `outsel_active` stays internal to automute (it
  only steers `hp_rails_drive`). NEEDS A RULING: (a) the line-mute + HP-mute relays
  ARE the output select (no K3 coil; close this item and fix bom.md §7), or (b) add a
  `relay_outsel` port + XDC pin (small RTL: expose `outsel_active`, sequence it inside
  the existing mute window).
- [ ] TODO-6: **Relay channel-count mismatch.** bom.md §7 lists every relay as ×2/unit
  (per channel) but the FPGA exposes ONE set of relay pins (`relay_line_mute`,
  `relay_hp_mute`, `relay_hp_rails`, `relay_level[1:0]`). Either the channels are ganged
  off one coil-driver bank (must be stated in schematic.html/bom.md + driver current
  budget for 2 coils/pin) or a second pin set is missing. Also: Fig 5b claims cold-start
  servo settle (~90 s) is "covered by output mute relay" — automute has only the 20 ms
  contact delay; the 90 s hold is implicitly ARM policy (spi_unmute) and must be
  documented as such (or a startup timer added).
  STATUS 2026-09-03: unchanged (one relay pin set, no startup timer). Doc/schematic
  item unless the startup-timer option is chosen.
- [ ] TODO-7 (RTL-OUT, schematic only): **Temperature sensor architecture** — count and
  placement DECIDED (4 sensors, Step 6.6/6.7); bus DECIDED (ARM I2C, not FPGA).
  Remaining: MPN selection + schematic.html / bom.md sections.
- [x] TODO-8: **Sensor-bus consequence on FPGA connectivity — CLOSED by ruling (Aug
  2026, plan Step 6.7):** sensors on the ARM's I2C bus; FPGA stays SPI-slave only.
  No I2C master, no SPI master, no temp registers.
- [x] TODO-9: **Predistortion + temp-comp datapath — CLOSED (2026-08-22, plan Step
  4D.1/4D.2):** `dpd_engine.sv` (per-channel 2-lane serial MAC, certified
  `dpd_fx_golden.py` fixed point, 42-cycle latency) embedded in `noise_shaper_ef3`
  Stage E; coefficients from `cal_coef_store.sv` (dual-bank, ARM-written over SPI
  0x0C-0x0F, atomic commit at sample tick); DPD_EN reg 0x15. Temp indexing is
  ARM-side by ruling (no FPGA temp mux). Verified bit-exact by `tb_dpd_engine`
  (2000 vectors x 2 ch, ON/OFF). Residual: `dpd_lag_rom.svh` holds the canonical
  basis — swap to the frozen cosim80c3j tuples when Step 6.4 tooling exports them
  (regen + resynth) → tracked as TODO-21.
- [ ] TODO-10: **Cal/test feedback-loop support absent** (Step 6.2a/6.3 commitments):
  known-vector playback engine, cal trigger/sync output to fixture, dither seed
  control, buffered master-clock export provision — no RTL, no top ports, no XDC pins.
  STATUS 2026-09-03: unchanged. `tpdf_dither_gen` has NO seed parameter or register
  (only DITHER_WIDTH); `dem_sort` has no seed. Playback engine + seed registers can be
  built now (ctrl-plane regs; playback source = DDR4 region or SPI-fed BRAM — needs a
  ruling); trigger/clock-export pins wait on the Step 6.2a cal-connector definition.
- [x] TODO-11: **Replica-DAC driver — CLOSED 2026-10-09, SUPERSEDED.** Fig 1 committed
  an FPGA "replica-DAC driver (2 aux outputs / rail)" (bom.md open item 6) to feed
  the Round-10 replica-feedforward casb bias with a code-tracking current copy.
  Rounds 80/91 replaced it with the PASSIVE replica (bom §3 locked 2026-09-24):
  the 64 cell FF Q/Q̅ pins are summed through Rr1 10k ×64 into ns1 (Rsh/Csh) and
  drive QR (2SA1036K V-I) -> casb. The code is already on the FF pins, so no aux
  DAC, no FPGA pins, no RTL. Fig 1 caption still needs the aux-output note removed.
- [ ] TODO-13: **Isolation barrier undocumented** (found 2026-07-30 during Phase 4D
  discussion). The application processor sits on the opposite wall of a galvanic
  isolator from the clean FPGA/DAC domain — this appears NOWHERE in schematic.html or
  bom.md. Document: which signals cross (ARM SPI slave link; anything else? I2S
  source domain TBD — user to confirm), isolator class/MPN, and clean-side domain
  assignment of every peripheral (QSPI flash, temp sensors, relays). RULING captured
  in plan Phase 4D: QSPI is a dedicated full-bandwidth coefficient bus, completely
  separated from the isolated ARM SPI control link. (Docs only — no RTL content.)
  **BARRIER REVIEW 2026-10-09 (user rulings):** inventory as built (bom §21,
  `ctrl.kicad_sch`): U501 ISO7741 SPI (3 fwd/MISO rev), U502 ISO7741 I²S + IRQ,
  U503 ISO7710 AP_RST_N, ISO1640 I²C (TMP117). (1) **Isolation KEPT** — it is the
  ground separation (AP has USB/Ethernet/display/switcher; GND_AP floats, clean
  ground defined by the analog star alone) and noise containment. A translator-only
  option was considered and rejected. **CORRECTION 2026-10-09 (user, TI datasheet):
  ISO7741/ISO7710 VCC is 2.25–5.5 V — NOT 1.8 V; the as-drawn "side 2 on V18" is
  invalid and no ≥ 100 Mbps isolator reaches 1.8 V (Si8641, ADuM342E, MAX14483 all
  checked). **RULED 2026-10-09 21:48 (user): ADI/Maxim MAX2244x family (1.71–5.5 V,
  200 Mbps grade, 50 Mbps characterised at 1.8 V) — U501 SPI = MAX22445CAWE+ (3/1,
  default HIGH: CS_N deselected with AP off), U502 I²S = MAX22445FAWE+ (3/1, default
  LOW: SDATA silence with AP off; replaces the SDATA pull-down), U503 reset =
  MAX22444CAWE+ (4/0, default HIGH: AP_RST_N released, 3 spare fwd).** FPGA side
  stays on V18, no translator block. Consequences: SPI 50 MHz fast mode OFF,
  practical ceiling ≈ 20–25 MHz (10 MHz guaranteed); I²S over the barrier ≤ 384 kHz
  × 64·fs. Stock VERIFIED (user, DigiKey + mfr 30k+). Remaining: pin maps vs
  max22444-max22446.pdf, t_PD max at 1.8 V, `ctrl.kicad_sch` regeneration (with
  the U502 direction swap). (2) **FPGA = I²S MASTER** —
  the DAC is the timebase (bom item 19(c)); as drawn the FPGA was slave with no MCLK
  crossing, i.e. two free-running clocks and periodic FIFO slips. Fix: FPGA generates
  BCLK/LRCLK from cell_clk; U502 sides swapped (SDATA AP→FPGA fwd; BCLK, LRCLK,
  fpga_irq_n FPGA→AP rev — same ISO7741); pull-down on SDATA (FPGA side) so an
  idle/unpowered AP reads as silence; no MCLK export, no AP external-MCLK
  requirement (item 22 criterion relaxed to "I²S slave mode"). Stream start: clocks
  free-run; AP writes rate/family register → FPGA switches (existing clk_sel/MMCM/
  mute sequence) → AP polls ready → AP enables slave TX → FPGA stream-valid detect
  → existing un-mute. (3) **Ready state = SPI status register, NO extra wire**
  (boot_load_done, switch_busy, mmcm_locked, stream_valid, muted); IRQ unchanged.
  (4) Coefficient-flash provisioning path (factory/JTAG vs streamed over control SPI
  into an FPGA flash-write path) still NEEDS A RULING. RTL work → TODO-27.
- [x] TODO-14: **Temperature-correction runtime process — CLOSED by ruling (Aug 2026,
  plan Phase 4D decision (b) + Step 6.6/6.7):** temperature-indexed table (≤9 °C
  spacing, 3 factory points, indexes BOTH static LUT and kernel) lives with the ARM;
  the ARM reads the sensors, picks/interpolates, and writes ONE working set into
  `cal_coef_store` (atomic commit). FPGA has no table, no temp index, no hysteresis
  logic. Remaining artifact (table format + generation formula) belongs to cal
  tooling (Step 6.4) and ARM software, not RTL.
- [x] TODO-15: **CRITICAL FIR bug found (2026-08-01 audit) + FIXED (user-ratified) +
  TB-VERIFIED.** The "1M-tap" FIR was functionally a 16k-tap filter: each MAC's
  `audio_in` was STATIC for the whole sweep, collapsing the 64 coefficients of every
  phase window into one boxcar-summed tap (history store was also 64× too shallow).
  Fix (audio-window redesign): per-MAC TAPS_PER_PHASE-deep distributed-RAM windows
  with systolic one-sample handoff (4-cycle, replaces the NUM_MACS+1 preload), one
  global tap-indexed read address pipelined co-timed with the URAM coef path;
  `polyphase_mac_engine` operand pipelines depth-matched (new A2 stage; pre-adder
  moved to stage 3) — the legacy 2-vs-3 stage skew and the accumulator-load timing
  (d8→d6) and SHADOW_DELAY (8+TL→6+TL) were additional latent boundary bugs exposed
  and fixed. Coefficient layout now DEFINED: c_m[p·TPP+t] = h[p+16·(TPP·m+t)].
  Verified: `tb_fir_window` (new, bit-exact vs mod-2^48 reference, random coefs +
  random audio, 40 samples × 16 phases) PASSES at 8×16 (2k-tap) AND 16×32 (8k-tap)
  configs. CONSEQUENCES / follow-ups:
  (a) Step 5.1 synthesis results are for the WRONG datapath — re-synth needed
      (expect +~24k LUT for 1.5 Mb window LUTRAM; audio BRAM removed);
  (b) deep-sweep 4M-taps-on-1024-MACs path now architecturally real: TPP=256 →
      sweep 4100 < 8333-cycle budget, URAM depth exactly fits (4096×72) — the
      67%-DSP/76%-BRAM congestion corner is AVOIDED;
  (c) coefficient-file generation tooling must produce the newly defined layout;
  (d) downstream TBs need re-run: tb_fir_polyphase_stereo, tb_fir_impulse_response,
      tb_dsp_core, tb_e2e_sine, tb_system_ddr4_to_fir;
  (e) debug TBs tb_fir_window_dbg.sv / tb_fir_window_trace.sv deleted after use.
  TB SWEEP RESULTS (2026-08-01, follow-up (d)):
  - tb_fir_polyphase_stereo: **PASS 7/7** after stimulus fix (history priming was
    NUM_MACS+2 samples — correct datapath needs the full K=NUM_MACS·TPP; the DC
    known-answer expectation 2·C·D·K was always the first-principles formula and
    now passes on the REAL math, old design passed it via the collapse coincidence).
  - tb_dac_dsp_core: **PASS** (integration, all tests; 128 updates/sample intact).
  - tb_e2e_sine: **RECALIBRATED + PASSING at the boxcar ceiling (2026-08-01,
    user-directed)**. Three stimulus fixes, ALL TB-side (RTL proven exact along the
    way): (1) boxcar coef 0x6000 → 0x1800 (÷4: corrected FIR sums 2·c·256/phase vs
    the old collapsed 2·c·64 — restores the R30 NS drive/headroom); (2) N_WARM 80 →
    300 (must exceed the now-real K=256 FIR history); (3) N_SKIP 0 → N_WARM·128
    (the 256-sample boxcar fill ramp no longer fits inside the Kaiser edge taper —
    capture-from-reset was polluting half the record; a contiguous 512-sample
    window of the periodic-512 sine stays bin-11 coherent). RESULTS: paced_l (NS
    input) SNDR **163.8 dB** (LTI chain pristine); DEM popcount **106.7 dB**,
    consistent with the −24.7 dB boxcar attenuation of bin 11 against the absolute
    EF3 floor (R30 baseline 135.8 − 24.7 ≈ 111 class), residual is noise-like (top
    bins ~196-199, NO harmonic structure at 22/33/44). During diagnosis the FIR
    output was verified **sample-exact (512/512)** against the true 256-boxcar
    convolution of the actual TB stimulus (the one mismatch red herring: SV int'()
    rounds, python int() truncates). Full-quality 136 dB-class gate needs designed
    1024-tap coefficients — queued with the coef-tooling TODO. Debug taps
    e2e_fir_l.txt/e2e_hb3_l.txt added to the TB (cheap, kept).
  - **Dead-code sweep (2026-08-01, user-directed)**: removed 13 unused RTL files
    (verified uninstantiated by grep of all RTL+TB instantiations): async_fifo_wide,
    async_fifo, lvds_blade_tx, lvds_serial_tx, dem_64, dem_mapper, dem_dwa,
    fir_polyphase_mono, fir_bram_controller, fir_rom_shard, coef_bram,
    shift_register_sipo, volume_multiplier; and 3 obsolete TBs: tb_dem_dwa,
    tb_fir_impulse_response, tb_dsp_core. Synth scripts glob *.sv → self-cleaning.
    NOTE found during sweep: `flash_bridge` is verified (tb_flash_bridge) but NOT
    yet instantiated in vu13p_dac_top (QSPI pins exist, bridge unwired) — belongs
    to the Phase 4D loader integration work.
  - tb_system_ddr4_to_fir: was FAILING (coef subsystem at production params while
    TB scaled to NUM_MACS=64; legacy multi-driver code needed --relax) —
    **RESOLVED 2026-09-03 by the TODO-19 rewrite, 30/30** (see RTL audit below).
  - tb_fir_impulse_response / tb_dsp_core: were OBSOLETE (dead hierarchy refs /
    LVDS-era ports) — **RETIRED in the dead-code sweep above (user-ratified)**.
- [x] TODO-12: **DDR4 MIG IP — CLOSED (plan Step 3.4 / 3C.1):** `ddr4_0` generated
  (`Xilinx/scripts/gen_ddr4_mig.tcl`, 5x MT40A1G16KD per SOM topology) + `axi_dwc_coef`
  width converter; `dac_ddr4_if_mig.sv` wraps them for synthesis (stub `dac_ddr4_if.sv`
  kept for sim). ui_clk CDC constraints live in `vu13p_dac_top.xdc` §9. In every
  routed run since f12; f15b closed timing with it.
- [x] **Step 4.4 residue — real-MIG system sim (2026-09-04): `Testbench/tb_vu13p_mig.sv`
  + `run_tb_mig.ps1`.** Full `vu13p_dac_top` with `dac_ddr4_if_mig` (real `ddr4_0`,
  BFM sim mode, precompiled microblaze/axi libs from the `ddr4_0_ex` example via
  `scripts/gen_ddr4_example.tcl` → `Xilinx/sim_mig/`), Micron `ddr4_model` x4 x16
  (`short` DQ shorts as in the reference `sim_tb_top`), behavioral SPI flash tapped at
  `u_dut.qspi_sck` (CCLK is not a user pin), NUM_MACS=4 / TPP=64 (loader minimum:
  COEF_DEPTH = one 1024-coef burst). Chain: calib (5.9 µs) → boot loader stages a
  64 B directory + 16 KB bank from flash over AXI (65 bursts, CRC ok, ~2.65 ms)
  → SPI list commit → directory lookup → bank_valid → FILTER_SELECT_ID unknown →
  sticky[6]/CMD_ERR 0xA. ~27 min wall per run.
  **BUG FOUND + FIXED:** coef write bus CDC in `dac_coef_subsys` was a per-write
  toggle synchronizer + qualified data bus; the loader emits 4 back-to-back
  `coef_we` at ui_clk = **300 MHz** (833 ps × 4 — the XDC §9 header still said
  "~200 MHz") while dsp_clk is 258 MHz → **21 % of writes dropped (3228/4096) and
  stale addr/data sampled**. The sim stub's slower ui_clk hid it; this would have
  corrupted every coefficient load on hardware. Fix: 32-deep gray-pointer async FIFO
  {mac, addr, data} (same pattern as the `qspi_boot_loader` FIFO), almost-full
  `coef_stall` back to `coef_bank_loader` (drain holds while stalled), and
  `coef_load_done` held until the FIFO has drained so the bank swap cannot overtake
  the last writes. XDC §9 items 3/4 rewritten for the FIFO pointers/LUTRAM
  (`cf_*ptr_*`, `cfifo_mem`). Regressions: `tb_system_ddr4_to_fir` PASS,
  `tb_coef_bank_loader` 7/7 (TB_TPP256). **Needs a re-route** (f17) to re-close
  timing and confirm the new §9 patterns bind (check for unbound get_cells warnings).
  **BUG 2 FOUND + FIXED (same TB, after bug 1):** all 4096 writes landed but 4032
  held wrong data (addr 16 got word 40 ...). AXI trace on both sides of
  `axi_dwc_coef` (`+define+TB_AXI_TRACE`): `dac_ddr4_if_mig.sv` tied `AxCACHE = 0`
  (Modifiable = 0), so the upsizer legally refused to pack — each 128-bit beat went
  out as a **narrow 16 B beat on the 512-bit bus** (`awlen` unchanged, rotating
  16 B strobes). `ddr4_0` is generated with `AxiNarrowBurst = false`, so it took
  every beat as a 64 B line → boot image written at 4× stride, scrambled. Fix:
  `s_axi_awcache/arcache = 4'b0011`; trace now shows 16×128 b → 4×512 b full-strobe
  beats. Would have broken every boot on hardware; invisible to the stub TBs.
  **RESULT: `tb_vu13p_mig` ALL PASS (T1-T4, 4096/4096 coef words correct, 2.71 ms
  sim / 37 min wall with trace).** Regressions after both fixes: `tb_vu13p_top` 10/10,
  `tb_system_ddr4_to_fir` PASS, `tb_coef_bank_loader` 7/7.
  Side note: the Micron model logs "Reading unwritten address" during boot writes
  even with DM enabled — MIG-internal, not a data error.
  **f17 route (2026-09-05, `scripts/impl_top_f17.tcl`, 1.5 h): WNS -5.152 — XDC
  miss, not a design problem.** Synth merged the FIFO output regs `{wmac,waddr,wdata}`
  into one vector `coef_waddr0_reg[*]`, so the §9 `-to coef_w*_reg` pattern matched
  nothing (1 critical warning) and 38 `cfifo_mem` → register paths were timed at the
  raw 0.002 ns ui_clk/dsp_clk edge alignment; all three post-route phys_opt passes
  burned on them. Gray-pointer constraints DID bind (req 3.3, slack +3.05). Residue
  elsewhere: adder tree level7→8 -0.698 / 2033 endpoints (SLR-hop routes; f16b
  closed it at +0.249 with identical geometry). XDC fixed: memory constraint is now
  `-from cfifo_mem*` with no `-to` (same as the boot-loader FIFO). **f17b**
  (`scripts/impl_f17b_place_route.tcl`, from `impl_f17_synth.dcp` with the fix
  applied explicitly): **TIMING CLOSED — WNS +0.164 / TNS 0.000 / WHS +0.010 /
  WPWS +0.039, 0 failing of 800,972 endpoints, 57 min** (`impl_f17b_route_timing.rpt`,
  `impl_f17b_routed.dcp` 132 MB). Pre-place CDC checks: mem/wptr/rptr requirement
  3.3 ns (slack +2.78/+3.05/+3.05); worst mmcm_clkout0→dsp_clk path now the FIFO
  read (req 3.3). `report_cdc`: mmcm_clkout0→dsp_clk 46 endpoints, all Safely Timed
  datapath-only (was the raw-edge group in f17). The adder-tree level7→8 residue
  vanished once phys_opt was no longer distracted. **This is the current release
  candidate build** (1M taps, both MIG-sim fixes in).

### RTL audit 2026-09-03 — new findings (filter-directory round complete)

Context: filter directory lookup (`coef_bank_loader` load_by_id, `coef_bank_manager`
{by_id,id} request + load_failed, `dac_coef_subsys` filter path + load_err export,
`dac_ctrl_plane` sticky[6] + CMD_ERR_INFO 0xA/0xB) implemented, TB-verified
(`tb_coef_bank_loader` 7/7, `tb_spi_ctrl_plane` 20/20, `tb_dac_ctrl_plane`,
`tb_vu13p_top` 10/10) and routed at 5M: **f15b WNS 0.000 / TNS 0.000 / WHS +0.007**
(`impl_f15b_route_timing.rpt`). Two XDC lessons folded into `vu13p_dac_top.xdc`
(match CDC endpoints on IS_SEQUENTIAL, not `*_reg` names — synth retimed
`bank_base` into `burst_addr__N` and renamed `state_reg` → `FSM_sequential_state_reg`)
and into the flow scripts (write the routed DCP BEFORE report_cdc/report_design_analysis
— the writer hung at 33.4 GB peak on this 27.7 GB box; DCP lost, reports intact).

- [x] TODO-16: **Boot default filter + stale `boot_load_done` (revised 2026-09-03 after
  user clarification of the filter-list requirement; IMPLEMENTED same day, see DONE).**
  FACTS: `dac_coef_subsys.sv` has `assign boot_load_done = 1'b1; // Placeholder`;
  `qspi_boot_loader.boot_ok` goes ONLY to status reg 0x1A; `coef_bank_manager`
  `ST_BOOT_WAIT` still assumes a boot loader filled FIR Bank B and swaps to it (the
  real boot loader fills DDR4, not a FIR bank) — so at reset it flips to an EMPTY
  Bank B and reports current_bank_id=0. Requests arriving before boot completes ARE
  queued (most-recent-wins), so an early ARM select is not lost.
  HOW THE LIST WORKS TODAY (verified in `dac_ctrl_plane.sv:106-108, 419-447, 552-561`):
  the ARM defines an ORDERED list once (0x08 clear, 0x09 append x N); entry 0 is the
  user's default BY CONVENTION; 0x0A advance/index steps through it FPGA-side (one ARM
  write per toggle, no IDs re-sent). Nothing auto-loads entry 0 — the ARM must issue
  FILTER_SELECT index 0 after building the list. The list lives only in FPGA volatile
  regs + ARM RAM → the FPGA CANNOT know the user's default at boot on its own, so an
  "FPGA-autonomous default from the directory" is the wrong shape.
  `filter_next_id` is readback-only (`vu13p_dac_top.sv:313`) — no shadow-bank preload
  of the next entry. `fade_out_req` is tied to 0 (`dac_coef_subsys.sv:300`): filter
  changes do NOT fade; the shadow bank fills while audio plays from the active bank,
  then swaps atomically (gapless) — load time is selection-to-effect LATENCY, not a
  mute. Per user (2026-09-03) the UX requirement is "select ANY filter at ANY time",
  so next-entry preload buys nothing and is DROPPED as a requirement.
  RULING (2026-09-03, implicit in discussion; confirm): **default filter = ARM policy**
  — on 0x1A boot_ok the ARM writes the list then FILTER_SELECT index 0.
  **DONE 2026-09-03:** (1) `dac_coef_subsys` takes `boot_ok` (clk_200m level, 2-FF
  sync) → `coef_bank_manager.ddr4_ready`; `ST_BOOT_WAIT` now just holds/queues until
  ready and goes IDLE with NO bank swap; new `bank_valid` output (set on the first
  successful swap) also fixes the latent same-bank shortcut that would have swallowed
  a legacy slot-0 request at reset. (2) `boot_load_done = bank_valid` → boot fade-in
  starts only after the first good load; envelope stays FULL_MUTE until then.
  (3) FILTER_LIST_CTRL 0x08 bit[1] = commit → select entry 0 (FILT_EMPTY reject on
  empty list; bit[0] wins if both). `bank_valid` exported to COEF_STATUS 0x13[12].
  TBs: new `tb_coef_bank_manager` 30/30 (T1-T8: boot hold, queue-before-ready,
  no phantom swap, slot-0 not swallowed, swap/valid, same-bank consume, failed load
  no swap, most-recent-wins); `tb_dac_ctrl_plane` T10 (commit, empty reject,
  clear-wins, 0x13[12]) → 39/39; `tb_vu13p_top` 10/10 (DDR4 stub calib=0 → manager
  parks in BOOT_WAIT, output muted, no regressions); system-level ordering in
  `tb_system_ddr4_to_fir` (TODO-19). Marked [x] below.
- [x] TODO-17: **Dead code DELETED 2026-09-03:** `flash_bridge.sv` + `tb_flash_bridge.sv`
  (superseded by `qspi_flash_ctrl.sv`). Script exclusion filters left as harmless no-ops.
- [x] TODO-18: **DONE 2026-09-03:** `Xilinx/spi_regs.svh` created (write/read addresses,
  magic, FLIST_MAX, sticky bit indices, CMD_ERR reason codes); `dac_ctrl_plane.sv`
  now decodes only via the macros (`include` resolves from the source dir, same
  as `dpd_lag_rom.svh`; TBs 39/39 + 27/27 after conversion). Stale headers fixed:
  `coef_bank_loader.sv` layout/timing block (parameterized, 1M/5M numbers, no-fade
  note), `dac_dsp_core.sv` parameter comments.
- [x] TODO-19: **DDR4→loader→FIR end-to-end simulation — REWRITTEN + PASSING 2026-09-03
  (30/30).** `tb_system_ddr4_to_fir` now parameterizes `dac_coef_subsys` (the old
  failure was the subsystem left at default params while the TB scaled the FIR),
  runs the RELEASE geometry TPP=256 with NUM_MACS scaled 256→64 (262,144 coefs,
  256 bursts per bank), ui_clk 300 MHz / dsp_clk 357 MHz, and its AXI model serves
  a 2-entry filter directory at `DIR_BASE_ADDR` (0x0101 ok → bank-2 region; 0x0202
  payload/2 → FILT_SIZE; 0x0404 absent). Tests: T1 request before boot_ok queued (no
  AXI, muted, BOOT_WAIT); T2 boot_ok → load, data-checked writes, swap, bank_valid;
  T3 fade-in starts after first load; T4 FIR impulse output valid/X-free (input at
  48 kHz = 16 ticks — the FIR needs 16×TPP cycles per input sample); T5 directory
  load by ID UNDER A RUNNING FIR (gapless path) → swap, no X afterwards; T6/T7 error
  codes 1/2 with no swap. No `--relax` needed (multi-driver TB code removed). Runner:
  `run_tb_ctrl_plane.ps1 tb_system_ddr4_to_fir` with `TB_DEFINES=SIM` (~45 s).
  Lesson recorded: drive TB stimulus with NONBLOCKING assigns after `@(posedge)`;
  blocking assigns in the same timestep raced the DUT and silently dropped
  `new_sample`. Still open (not RTL): the real `ddr4_0` sim model has never run in
  xsim — `tb_vu13p_top` uses the stub.
- [x] TODO-20: **Filter latency readback — CLOSED 2026-09-04, no readback.** User
  ruling: customers are NEVER shown delay numbers, and **video mode = exactly ONE
  reserved filter** (min-phase/short, zero-padded to the 4 MB bank at staging). So:
  no beat-1 capture in the loader, no ctrl-plane register; `latency_us` /
  `video_mode_eligible` remain `.bfc`/directory metadata for the filter builder only.
  Host enters video mode with DAC_MODE 0x0B[0]=1 + FILTER_SELECT_ID 0x17 (normal
  4.4 ms gapless load), exits by re-selecting the list entry. Latency budget kept at
  <=20 ms end-to-end: audio LAG is the tolerant direction (ITU-R BT.1359 detectability
  ~125 ms lag; ATSC IS-191 <=45 ms), so 5 ms vs 20 ms is immaterial for lip sync; the
  real problem video mode solves is the ~683 ms group delay of a 1M-tap linear-phase
  filter at 48 kHz. `coef_format_v2.md` updated (header notes, 0x0B semantics, Notes,
  open question 3 resolved). No RTL change.
- [x] TODO-25: **Single-URAM-bank question — RULED OUT 2026-09-04.** Asked whether one
  coefficient bank (vs A/B) would (A) allow >5M taps, (B) simplify switching,
  (C) cut congestion. (A) Only URAM halves (4 MACs/72-bit word instead of 2x2 banks);
  URAM was 10 % @ 1M / 50 % @ 5M and never the wall — LUT ~35 % / DSP ~21 % / timing
  at 0.000 @ 5M and the storage-per-filter argument are, and none scale with bank
  count. (B) Worse: writing the bank the FIR reads forces fade-out → load (4.4/22 ms)
  → fade-in on every toggle instead of gapless; the mute sequencing replaces the swap
  logic 1:1. (C) Negligible: the bank is a 2:1 mux on the URAM read slice + one
  registered select; the 5M congestion was the coef WRITE broadcast and MAC/window
  fabric, both unchanged. Decision: keep dual-bank 1M (f16b, WNS +0.249, URAM 10 %).
- [ ] TODO-26: **Level translators move to the FPGA side — RULED 2026-10-09 (user).**
  Trigger: routing/parts congestion in the cell array; user searched for a merged
  FF+translator and found none (SN74LV2T74-EP rejected: fmax min 34.3 MHz @3.3 V,
  ±5.5 mA drive, dual per package — bom.md item 12). Ruling: keep 1× SN74LVC1G74
  per cell; replace the 128 per-cell AXC1T45 with 16× SN74AXC8T245-class octals
  (8/channel) at the SoM connectors J1/J5/J6. **LOCKED 2026-10-09 (user, "beat the
  5 ns by a country mile; equalise SSN timing"): BOTH data segments length-matched —
  FPGA pin → translator (1.8 V) ±2.5 mm (≈ ±16 ps) within and across all 16 octals;
  translator → FF D (3.3 V) ±5 mm (≈ ±33 ps); Q/Q̅ intra-pair ±1 mm.** The RTZ ±5 ns
  window is the functional limit, not the layout target. SSN equalisation: 8 lines
  per octal, identical decoupling per octal, channels mirrored, translator B-sides
  on their own V33FF ferrite/C island (bom item 11 extended to report the translator
  SSN event vs the FF sampling edge). Clock tree: 3.3 V LMK1C1108 direct to FF CLK,
  FPGA mclk copy via 1G125 + divider; **tree re-matching LOCKED 2026-10-09 (user):
  XO → root → leaf → FF CLK ±5 mm end-to-end on all 128 paths, root/leaf feeds
  ±2.5 mm** (reverses the Round-30 "retired" note; leaf-to-leaf skew then = LMK1C1108
  part-to-part 280 ps max only). RTL/XDC unchanged. Hardware follow-ups: `gen_kicad` cell sheet drops
  U440–U567 (translator + its decoupling), fpga sheet gains U440–U455 on V18/V33FF;
  MPN at bom §9 pass; matched-length rule into the layout constraints.
- [ ] TODO-27: **I²S master mode + ready/status register (from TODO-13 ruling
  2026-10-09).** (a) `i2s_rx` slave → master: BCLK = 64·fs and LRCLK = fs divided
  from `cell_clk`, new top ports `i2s_bclk`/`i2s_lrclk` as OUTPUTS (XDC: direction
  flips on the existing bank-71 pins, SDATA stays input + weak pull-down); rate
  register (family via existing `clk_sel` + fs divider field) with the switch run
  through the existing mute/MMCM/`switch_busy` sequence; SDATA RX sample-delay
  register (two isolator crossings ≈ 25–35 ns round trip vs 10 ns half-period at
  768 kHz — same class as bom §21 SPI fast mode); stream-valid detect feeding the
  existing automute/un-mute. (b) Status register: boot_load_done, switch_busy,
  mmcm_locked, stream_valid, muted, i2s_err (read-only, synchronised). (c)
  `tb_vu13p_top`: 768 kHz I²S source becomes a slave model clocked from the DUT;
  add rate-change + ready-poll + stream-start sequence. Hardware side in bom §21.
- [ ] TODO-21: **DPD lag-tuple ROM swap** (from TODO-9): regenerate `dpd_lag_rom.svh`
  with the frozen cosim80c3j tuples once Step 6.4 tooling exports them, re-run
  `tb_dpd_engine` bit-exact gate, resynth. Tooling-gated.
- [~] TODO-22: **Host/tooling dependencies that gate RTL bring-up (not RTL work):**
  (a) DONE 2026-10: `utils/bfd_staging.py` — `pack` wraps raw payloads in v2
  .bfc containers (256B header, dual CRC-32); `image` lays payloads out in DDR4
  space, emits the BFDC boot-record chain (payload records + directory record
  at `DIR_BASE_ADDR`, 32B entries, zero terminator, `payload_bytes` validated
  against NUM_MACS*COEF_DEPTH per packing, >16 MiB payloads split into
  consecutive records), a JSON id↔name manifest, and optional $readmemh .hex;
  `verify`/`self-test` re-parse images against the `coef_bank_loader` dir
  equations. Tested end-to-end with `stage1a_coef_packer` payloads (3 filters,
  3.6 MB chain). (b) ratify the 4 open questions in `coef_format_v2.md`;
  (c) plan Step 4D.5 e2e analog gate needs Step 6.4 kernel export. Optional
  RTL: `coef_bank_loader` AR/R pipelining (header note) — ~20% latency gain
  only; the drain bus is the bottleneck (TODO-24).
- [x] TODO-23: **Filter list: 16 → 32 entries + direct select-by-ID — DONE 2026-09-03.**
  `dac_ctrl_plane.sv`: `FLIST_MAX=32` localparam (5-bit index, 6-bit len), shared
  `filter_adv_index`/`filter_sel_in_range` comb logic replaces the old ==16 special
  cases; FILTER_SELECT 0x0A index [4:0]; new write 0x17 FILTER_SELECT_ID (loads any
  directory ID, leaves cur_index untouched); readback 0x16 repacked
  {video_mode[11], len[10:5], idx[4:0]}. TB: `tb_dac_ctrl_plane` T6/T7 rewritten for 32
  (random access 16→2→29, wrap at 31), new T8 (select-by-ID + advance resumes from
  list) and T9 (FILT_FULL at 33rd append → sticky[6] + CMD_ERR_INFO {0x09,4}, W1C) —
  28/28; `tb_spi_ctrl_plane` unchanged 27/27. New runner
  `Testbench/run_tb_ctrl_plane.ps1 [tb]` (detached xsim pattern). Docs:
  `coef_format_v2.md` SPI tables + register map above.
- [ ] TODO-24: **Coefficient storage capacity → RELEASE TAP COUNT = 1M (user ruling
  2026-09-03).** Committed flash layout: Flash 0 (128 MiB) = golden + update bitstreams
  (64 MiB slots, CONFIGFALLBACK); **Flash 1 (128 MiB = 134,217,728 B) = ALL coefficient
  storage** (`vu13p_dac_top.xdc` §11/§12, `qspi_boot_loader` record chain). Current
  record format = 32-bit word per coefficient, copied verbatim into DDR4.
  | taps | coefs | 32-bit (today) | 24-bit packed | 18-bit packed |
  |---|---|---|---|---|
  | 5.24M (1280x256) | 5,242,880 | 21.0 MB → **6** filters | 15.7 MB → 8 | 11.8 MB → **10** |
  | 1M (1024x64 or 256x256) | 1,048,576 | 4.19 MB → **31** | 3.15 MB → 42 | 2.36 MB → **56** |
  (halve for separate 44.1k/48k designs per filter; 16 B record headers, directory
  lives in DDR4.) 32 filters at 5M taps (~380 MB packed) cannot fit the SOM flash.
  **RULING: initial release ships 1M taps** — 31 filters with NO RTL/format change,
  56 with 18-bit packing (optional headroom: unpack in `qspi_boot_loader`, small).
  5M taps remains a PROVEN capability (f15b P&R closed at 1280x256, WNS 0.000) held for
  a future option (needs baseboard flash / ARM→DDR4 filter streaming to exceed ~10).
  This SUPERSEDES the plan's 2026-08-22 "hold RTL at 5M, defer tap-count evaluation to
  pre-manufacturing" ruling — the driver is now storage, not FPGA cost.
  LOAD LATENCY (from `coef_bank_loader` structure, ui_clk 300 MHz, ST_DRAIN = 1 coef/
  cycle onto the single URAM write bus, sequential AR→R→drain, ~1300 cycles per
  1024-coef burst): 5M = 5120 bursts ≈ **22 ms**; 1M = 1024 bursts ≈ **4.4 ms**.
  DDR4 bandwidth is NOT the limit (~1 ms for 21 MB); AR/R pipelining → ~17.5 ms @ 5M;
  4-coef-wide write bus → ~4.5 ms @ 5M. Gapless in all cases (no fade), so these are
  button-to-effect latencies — imperceptible; no loader speed-up needed for 1M.
  **RULING 2026-09-03: geometry = 256 x 256** (keeps the TPP=256 deep-sweep URAM/window
  geometry f15b closed; only the MAC count shrinks). DONE: top default set to
  NUM_MACS=256 / TAPS_PER_PHASE=256 (`vu13p_dac_top.sv`); `scripts/impl_top_f16.tcl`
  (f15 flow at 256x256); unit TBs at the release geometry: `tb_coef_bank_loader`
  with TB_TPP256 (256 x 4096 = exactly the release bank: 1,048,576 writes / 1024
  bursts) 7/7, `tb_vu13p_top` 10/10, `tb_system_ddr4_to_fir` 30/30 (TODO-19).
  Plan amended (Design Decisions rows + Feature 2).
  **f16 synth (2026-09-03, 11.5 min, 0 critical warnings):** LUT 146,247 (8.46 %),
  FF 130,825 (3.79 %), DSP 685 (5.57 %), URAM 128 (10.0 %), BRAM 31 (1.15 %) —
  vs 5M: LUT ~35 %, DSP ~21 %, URAM 50 %. Placement reached Post-Placement
  **WNS +0.486** (5M closed at exactly 0.000), then Vivado VANISHED silently in
  place_design Phase 4.1 (Post Commit Optimization) — no ERROR, no hs_err dump, no
  Event Log entry, peak 15.3 GB / 27.7 GB. Synth DCP intact → restarted as
  `scripts/impl_f16b_place_route.tcl` (open synth DCP → opt → pblocks → place →
  route, f15b pattern).
  **f16b ROUTED + TIMING CLOSED (2026-09-03 21:15): WNS +0.249 / TNS 0.000 /
  WHS +0.010 / WPWS +0.039**, 800,403 endpoints, "All user specified timing
  constraints are met" (`impl_f16b_route_timing.rpt`); 0 critical warnings in
  opt/place/route. Runtime from synth DCP: place 39 min, phys_opt 2 min, route 21
  min, peak 14.8 GB — the whole flow now fits in one evening (5M needed ~3 h and
  peaked at 33 GB). Routed utilization: LUT 144,198 (8.34 %), FF 130,006 (3.76 %),
  DSP 685 (5.57 %), URAM 128 (10 %, 32/SLR), BRAM 31; per-SLR LUT 5.6-12.8 %.
  `impl_f16b_routed.dcp` (129 MB) + CDC/congestion reports written. The 1M release
  geometry is therefore RTL-complete and P&R-proven with +0.25 ns margin vs the 5M
  design's 0.000. REMAINING (tooling, not RTL): staging `payload_bytes` =
  4,194,304 B; `coef_format_v2.md` examples.

---

## Completed items
- [x] I2C master: multi-byte write, clock stretching
- [x] I2C master removed (no I2C devices planned)
- [x] i2s_rx: BCLK-domain rewrite for 768/705.6 kHz support
- [x] dac_i2s_ingress: toggle-sync CDC + dsp_clk watchdog
- [x] artix_dac_top.sv deleted; vu13p_dac_top.sv is sole top-level
- [x] LVDS, multi-FPGA role/sync infrastructure removed
- [x] Clock source mux (clk_source_sel) added to vu13p_dac_top
- [x] tb_i2c_master, tb_i2s_rx, tb_spi_ctrl_plane written and lint-clean
- [x] Full RTL lint: 0 errors, 0 warnings

## Converter Architecture — Record of Decisions to Date
- **Architecture**: Discrete unary current-steering DAC ("cascode cell" array), fully differential, 64 cells/channel
  - History: 256 cells/channel originally → reduced to 64 (PCB density/routing unbuildable at 256)
  - 64 confirmed sufficient 2026-07-12: quantization SQNR ≈147dB (65 levels, OSR 154, noise shaping); thermal floor ≈138dB; both clear the >128dB target
- **DEM is in the FPGA and is load-bearing**: `dem_64.sv` / `dem_dwa.sv` / `dem_mapper.sv` — 64-element DWA, first-order mismatch shaping, per channel (see BFDAC_IMPLEMENTATION_PLAN.md). Without it, 0.1% component matching → only ~80dB linearity; with it, mismatch becomes shaped out-of-band noise. Component tolerances (0.1% R_tail, THAT300 ΔV_BE) are sized ASSUMING DEM.
- **Noise shaping**: 5th/7th-order noise shapers in RTL → 64-level output at 6.144MS/s to the mapper
- **Post-converter analog**: I/V + V stage downstream of the converter — see "I/V + V Stage" section. DECIDED: virtual-ground transimpedance I/V → converter bus does not swing → 5V rail decision reopened.
- **dCS Ring DAC comparison (2026-07-12)**: same architectural family (unary sources + mapper at 2.8–6.1MS/s; Vivaldi ~46 sources, APEX 92/96). Our 64 sources at 6.144MS/s is in the same design space. Their source surplus = mapper freedom + duty spreading; we already have surplus (64 vs 33 needed levels).
- **Reference noise path (open)**: shared 1.25V reference noise is common-mode gain modulation across all 64 cells — needs aggressive RC filtering to stay below −130dB. Not yet designed.

## Design Rules — Whole Analog Path (recovered 2026-07-12)
- ~~NO integrated op-amps anywhere in the circuit~~ **REVISED 2026-07-12 — hybrid rule**:
  - **I/V core + servo: best-in-class IC op-amps** (TI/ADI — OPA1612-class for I/V core; loop gain IS linearity at 128dB targets, monolithic PSRR/matching win)
  - **Buffer (diamond) + V output stage: purely discrete Class A** — current delivery, thermal freedom, constant-rail-draw requirement
  - Rationale for revision: discrete-only sacrifices 50–60dB of distortion suppression (60–80dB discrete OL gain vs 130dB monolithic); rule was already porous (THAT300, LM4040, LDOs are ICs); composite keeps discrete Class A where it wins (power) and monolithic where it wins (precision)
- **NO capacitors in the audio path** — DC-coupled throughout (hence servo-based CM/offset control)
- Rationale: ultra-premium target — 128dB+ SNR, lowest distortion, highest linearity, no frequency-dependent phase shift
- Revisitable if a compelling case arises, but default to compliance
- Interpretation rulings:
  - RULED 2026-07-12: DC servo does NOT count against the no-capacitor rule — it only injects a DC offset to set common mode. REQUIREMENT: servo output must be extremely clean — no ripple, no noise (servo noise injects as CM directly; any imbalance in the injection network converts it to differential). Implies heavy filtering inside the servo, sub-Hz bandwidth, and matched injection resistors.
  - RULED 2026-07-12: shunt caps to ground ARE allowed for the reconstruction filter (no other way to remove shaped OOB noise). No series caps — signal never passes through a capacitor. Filter corner kept well above 20kHz so there is no filtering/phase shift in the 20Hz–20kHz band. Analog filter order/corner TBD (sized against 5th/7th-order shaper OOB spectrum).
- Sim note: ideal op-amps allowed as behavioral placeholders in LTspice during co-design; final implementation per the hybrid rule above.

## I/V + V Stage — Part/Topology Selections (2026-07-12 evening)
- **I/V core: OPA1612 (LOCKED)** — differential virtual-earth pair, one amp per rail
- **Servo: OPA189 (zero-drift, ±36V)** — sub-Hz bandwidth; chopper ripple killed by servo output filtering; ADA4522 as alternate
- **Diamond buffer: DISCRETE Class A** (fixed current-source bias) — BUF634A rejected for final design (Class AB → signal-dependent rail draw violates constant-rail-draw rule); acceptable as prototyping shortcut only
- **Noise shapers stay DIGITAL** (RTL `noise_shaper_5th/7th_order.sv`) — not an analog circuit, no change from IC decision
- **Reconstruction filter: PASSIVE LC** (series-L/shunt-C, corner ~300–500kHz) — active op-amp filters rejected (caps in feedback/signal path violate no-cap rule; adds noise/distortion after precision stages)
- **FLAGGED TENSION**: TIA stability may require a few pF feedback cap across R_f (signal passes through it at HF). Cascode keeps summing node ~pF which minimizes need. Decide via sim; would need a rule exemption.

## I/V + V Stage — Recovered Requirements (agreed previously, re-recorded 2026-07-12)
- **I/V stage**: virtual-ground transimpedance, followed by a **diamond buffer** with **servo steering to control common mode**
  - CONSEQUENCE: converter output bus does NOT swing → 5V rail/headroom analysis is obsolete; re-evaluate rail (3.3V candidate) and shared-cascode role (capacitance isolation from summing node, not swing shielding)
  - **Servo purpose (confirmed 2026-07-12)**: hold I/V OUTPUT common mode at **0V**, tracking drift of the whole circuit — implemented as servo-trimmed DC offset-current injection into the summing nodes (≈ I_rail_mid + V_sum/R_f ≈ 70mA/side at I_FS=50mA). DC-coupled, no caps. Offset source is IN the audio path → needs reference-grade quietness + matched injection resistors.
  - With CM=0 at I/V output: 2Vrms output setting ≈ unity gain from R_f; V stage provides 4V/6V gain, reconstruction filtering, load drive
- **V stage**: Class A output stage on **±15V rails** — no devices or circuit topology chosen yet; output current requirement NOT YET DECIDED
- **Output level selection**: SPI reg 0x02 drives relays selecting **2V / 4V / 6V** output
  - Use cases: headphones (direct), pre-amp, direct-drive power amplifier
  - NOTE: SPI register currently 1 bit ([0]) — needs 2 bits for 3 levels; update register map + RTL
  - Open: whether relays switch I/V feedback R or V-stage gain
- **Open items**: V-stage bias/output current spec (driven by headphone load case — e.g. 2Vrms into 32Ω ≈ 88mA peak, sets Class A bias ≥ that), device selection, reconstruction filter placement/order, servo design, noise budget allocation across I/V + V

## Power Architecture (recorded 2026-07-12)
- **±15V rail**: ADI LDOs (no TPS7A part reaches ±15V) — LT3045/LT3094-class ultralow-noise pos/neg. Power domain to be REDRAWN around this.
- **Lower analog rails**: cascaded **3× LDO** chains (TI TPS7A family) — multiplied PSRR, very low ripple/noise
- **V stage**: ±15V from linear supply, through multiple LDOs
- **FPGA only** gets switching supplies (current demand of VU13P makes linear impractical)
- Analog rails needed: ±15V (V stage, I/V, offset-injection source), 2.5V cascode bias (µA), 1.25V tail reference (µA), servo supply
- Note: 1.25V LM4040 + RC and 2.5V bias still need their own local filtering — LDO chain feeds them but shunt-reference noise is its own contributor

## ±15V Rail — 6.144MHz Switching-Current Analysis (2026-07-12)
- What the rail sees, decomposed (from cosim1/2 data):
  1. Offset-injection path: pure DC (I(R_off) ripple ±0.04µA — summing node pinned) — no switching content
  2. I/V signal draw: near-constant at audio rate by the converter's constant-sum property (per-rail TIAs draw anti-phase; sum ~constant)
  3. Switching residue: DEM transition glitches at 6.144MHz+, mA-scale — the real exposure
- Mitigation requirements (RECORDED as design rules):
  - **TIA REQUIREMENT: constant rail draw by construction** — Class A with fixed current-source pull-ups, signal steered internally
  - **Per-stage dedicated final LDO** (I/V and V stage separate outputs from common raw rail) — isolates V stage from I/V switching residue
  - **>1MHz passive filtering at every LDO output**: ferrite/L + multi-decade decoupling (100nF+10µF+bulk) — LDO PSRR is spent above ~1MHz, passives must take over; rail caps do NOT violate the no-audio-path-cap rule
  - Layout: keep 6.144MHz decoupling loops local to the converter/I/V; LDO should never see MHz content
- Verification RESULTS (bfdac_cosim3.cir, 2026-07-12): 20mVpp @ 1MHz injected at LDO output; LDO Zout (10mΩ+30nH) + bead (1µH/100Ω damp) + 10µF/100nF decoupling; R_off mismatched 0.1% worst-case; cells static so diff output = pure rail leakage
  - Filter attenuation @1MHz: 20mVpp → 0.49mVpp (−32dB, passive network alone)
  - CM at I/V output: 151µVpp (matches theory: ×R_f/R_off = ×0.31)
  - **Differential leakage: 151nVpp — −151dB rel. 2Vrms FS, at a grossly pessimistic 20mVpp/1MHz disturbance**
  - Total chain rejection: −102dB (filter × CM ratio × 0.1% mismatch), BEFORE reconstruction filter and V-stage CMRR are counted
  - Conclusion: offset-injection path is NOT the rail-noise weak point. Remaining exposure is the real TIA's PSRR (behavioral amp here is perfect) — measure again when discrete TIA replaces the E-source.

## Converter ↔ I/V Interface Contract (co-design working values, bfdac_cosim1.cir)
| Parameter | Value | Owner/notes |
|---|---|---|
| V_sum (servo CM setpoint) | 2.4V | servo; gives cascode V_CE ≈ 0.68V |
| I_FS | 50mA (sweep 25mA pending) | joint — SNR vs I/V burden |
| R_f | 56Ω | → ~2Vrms diff at FS; relay-switched value TBD |
| I/V DC source current | ~27mA/rail mid-code, ~54mA/rail at FS code (incl. static+bleed) | I/V output stage sizing |
| I/V output compliance | up to V_sum + I_FS·R_f ≈ 5.2V | fits ±15V rails easily |
| C at summing node | ~pF (cascode collector only) | converter keeps shared cascode |
| Cascode bias | 2.5V, near-zero current | quiet rail, easy to filter |

## Co-sim Findings (bfdac_cosim1.cir, 2026-07-12)
- **Virtual-ground topology verified end-to-end**: behavioral TIA holds sum nodes at 2.4V ±15µV; tails 774µA ±2µA; bus pinned 1.67–1.77V; off-side leakage <0.2µA — all with **1.8V LVCMOS drive** and a placeholder low-V_th FET (Vto=0.6V)
- **Switch FET spec confirmed by sim**: with Vto=0.6, source node sits at 1.09–1.18V → Q4 V_CE ≈ 0.55V, comfortably active. Real part needs V_GS ≤ ~0.9V at 781µA (Vto(max) roughly ≤0.75V for margin)
- **MAJOR SIMPLIFICATION — no converter power rail needed**: with virtual-ground I/V, ALL cell current is sourced by the I/V amps through R_f. The old 5V/3.3V analog VCC carries zero current (verified: I(V_supply)=0). Remaining converter rails: 2.5V cascode bias + 1.25V reference, both near-zero current → trivially filterable to very low noise. The 5V-vs-3.3V question is MOOT.
- **I/V burden quantified**: each rail's amp sources 14–39mA in this mid-code sim; at FS code ~54mA continuous. This is the Class A discrete TIA's design driver — and the live argument for the 25mA I_FS sweep.
- Placeholder FET model must be replaced with a real, model-verified low-V_th part before locking.

## Co-sim v2 Findings (bfdac_cosim2.cir — offset injection, CM=0)
- **CM=0 scheme verified**: 70mA injected per summing node (180Ω from +15V) → I/V outputs centered at 0V (residual CM ≈ −70mV from deliberately asymmetric test code — this is exactly what the real servo trims out). Differential swing ±0.7V in this partial-code sim; converter internals completely unaffected (tails/bus/sum node identical to v1).
- **Offset source noise gain to output is benign**: rail noise × (R_f/R_off) = ×0.31 per side, common-mode; differential leakage only via R_off mismatch → 0.1% parts + triple-LDO rail is ample.
- **OPEN — offset resistor dissipation**: 180Ω from +15V burns 0.88W per resistor (×4 stereo ≈ 3.5W of heat near the audio path, thermal drift risk). Better: drop from a lower clean LDO rail (e.g. +5V: 37Ω, 0.18W) or split across series/parallel resistor arrays for power spreading. Decide with the LDO rail plan.
- **Servo trim range needed**: at least ±100mV-equivalent (±2mA-scale injection trim) to cover code asymmetry + drift.

## MILESTONE — Co-sim v4: Full Composite I/V + Converter (bfdac_cosim4.cir, 2026-07-12)
- **First full-chain sim**: converter cells (1.8V drive, shared cascodes, offset injection) + REAL composite I/V — OPA1612 macromodel (Aol 130dB, GBW 40MHz, SR 27V/µs) + transistor-level discrete Class A diamond buffer (5551/5401 complements, 5mA sources) in-loop
- **STABLE**: static-cell run (bfdac_cosim4s.cir) is dead quiet — sum node 2.4000000V, PP = 0, no oscillation. Composite loop with discrete buffer in-loop is sound.
- **DC operating point correct**: tails 774µA, CM −71mV (servo's job), diff offset −3.9mV static (R_off 0.1% mismatch, servo trims)
- **Rail draw near-constant**: I(+15V) PP < 1mA with C_c fitted — Class A diamond doing its job
- **NEW QUANTIFIED PROBLEM — DEM glitch settling**: each 6.144MHz cell transition injects charge that rings/settles over ~50–100ns through the finite-GBW loop (sum node PP 0.66V at edges, output tails ~0.2V). Ideal amp hid this; real amp shows it. This is the pre-existing "switching glitch" open item, now measurable. Mitigation study needed: realistic IOB edges (not 1ns), crossing-point timing, summing-node charge reservoir, RTZ, C_f value. THIS IS THE #1 ANALOG WORKSTREAM.
- 47pF split-feedback comp caps (amp out → sum node) fitted as insurance; necessity not yet established (stable static both ways untested) — resolve during glitch study
- OPA1612 modeled as macromodel from datasheet params; swap in TI's official model (sbom396 zip → OPA1612.LIB) for final verification

## Co-sim v5 — OFFICIAL TI OPA161x Model Validated (bfdac_cosim5.cir, 2026-07-12)
- Official Green-Williams-Lis model (sbom396g → `OPA161x.LIB`, copied to LTspice folder; subckt `OPA161x IN+ IN- VCC VEE OUT`, powered from real ±15V nodes)
- **Static run (bfdac_cosim5s.cir): dead stable** — sum node PP = 0, avg 2.4001V (~100µV realistic input offset), tails 774µA, CM −68mV, diff −3.9mV → macromodel conclusions CONFIRMED by official model
- Toggling run: same DC health; glitch settling slightly worse than macromodel (quiet-window sum PP 120mV vs 69mV — real slew/overload recovery behavior) → reinforces glitch study as #1 workstream
- Composite architecture (OPA1612 + discrete Class A diamond in-loop + 47pF split-feedback comp) is VALIDATED with official silicon model

## Glitch Study Round 1 (bfdac_cosim6/7.cir, 2026-07-12)
Three mechanisms identified: (1) crossing-point/dead-zone error — code-dependent → distortion; (2) Crss gate feedthrough; (3) finite-GBW loop recovery.
- **v6 — realistic edges + make-before-break skew** (tedge=3n, skew stepped 0→3n):
  - Slow edges alone (skew=0) made it WORSE than 1n edges (sum quiet PP 197mV vs 120mV) — slower edges widen the break-before-make dead zone where the tail current has no path
  - Skew (FPGA ODELAY, make-before-break) fixes exactly that: 2–3ns skew cuts output glitch PP ~20% (0.62→0.48V) and settling tails ~10%; sum-node disturbance rises slightly (both-ON crowbar interval). **1–2ns skew is the sweet spot; free in FPGA fabric.**
- **v7 — summing-node charge reservoir** (C_sum stepped, C_f co-designed as sqrt(csum/(2π·Rf·GBW))+2p):
  - Bare reservoir cap WITHOUT C_f destabilizes the TIA (330p diverged) — C_f across R_f is mandatory companion
  - 330p+C_f: sum node PP 0.70→0.13V (great for cascode compliance), rail ripple halved, BUT settling tails 30mV→234mV — stored charge discharges slowly through the loop. **Big reservoirs trade spike amplitude for slow tails = wrong direction for settling-based linearity. Keep ≤100p if any.**
- **DOMINANT TERM = loop dynamics**: intended diff step is only 87mV (774µA×2×56Ω) but glitch PP is ~0.6V — 0.5V is loop overshoot/ring. Next lever: C_c/C_f compensation co-optimization for critically-damped settling (glitch study round 2), possibly a faster HF path.
- Context: this deck is worst-case observability (1 cell, no reconstruction filter). Criterion remains CODE-DEPENDENT glitch charge, not absolute amplitude.

## Glitch Study Round 2 — Compensation Sweep (bfdac_cosim8/8b.cir, 2026-07-12) [FINDINGS; DECISIONS PENDING]
2-D sweep C_c (split-feedback, amp-out→sum) × C_f (across R_f), skew=1n, tedge=3n, 21 points total:
- **Monotonic: smaller C_c always better, C_f optimum at 22p.** C_c=47p (the v4 insurance value) was actively hurting — it couples buffer-input swing back into the summing node.
- **PROPOSED (pending user decision): C_c = REMOVED (0), C_f = 22pF across each 56Ω R_f.** cf=47p trades marginal rise improvement for worse fall tails; cf=100p is 4× worse (slow discharge).
- Result vs v5 baseline: glitch PP 0.62→0.41V, settling tails 32→17mV, stable across all 21 points (no C_c needed for stability — R_f‖C_f compensates the composite alone)
- **Residual 0.4V spike is loop slew during the transition itself** (87mV intended step, OPA1612 27V/µs + 40MHz bound). It settles to <20mV within ~25ns — fast and mostly code-independent. Further reduction requires faster amp or architecture change; park unless code-dependence sim shows a problem.
- PROPOSED mitigation stack (pending user decision): (1) C_f=22p, no C_c; (2) 1–2ns make-before-break skew via FPGA ODELAY; (3) fast LVCMOS18 edges (do NOT slow); (4) no sum-node reservoir; (5) RTZ held in reserve.
- NEXT: code-dependence verification — multi-cell deck with different DEM patterns, measure glitch-charge variation vs code (the actual linearity metric).

## Glitch Study Round 3 — Code-Dependence QUANTIFIED (bfdac_cosim9.cir, 2026-07-12)
Deck: 8 live cells + 56-cell static equivalent; k∈{1,2,4,8} cells flip minus→plus simultaneously at t=200n; locked mitigations in place (C_f=22p, no C_c, 1n skew, 3n edges). Metric: excess glitch area glitch_q vs ideal step, normalized per cell.
- **DC step linearity PERFECT**: dstep = 84.9/169.8/339.6/679.2mV — exact ×2 progression (≤20ppm deviation). Static converter linearity is not the problem.
- **GLITCH CHARGE IS CODE-DEPENDENT**: q_per_cell = −5.28/−5.46/−6.57/−8.27 nV·s for k=1/2/4/8 — **+57% growth**. Deviation from ∝k at k=8 is ~24nV·s ≈ 2.6e-2 of a FS sample-area — catastrophic vs 128dB if uncorrected.
- **Root cause is large-signal overload at high k**: sum-node excursion grows 0.31→1.15V (k=1→8) — at k=8 the sum node dips far enough to violate cascode compliance (bus pinned ~1.8V, sum nominal 2.4V) and the loop slew-limits; settling tails explode 7mV→487mV at k=8.
- **Mitigation candidates for Round 4** (in order):
  1. **Per-cell edge staggering** — spread simultaneous flips 1–2ns apart via per-pin ODELAY (free, FPGA). Bounds the instantaneous current step to ~1-cell magnitude regardless of code.
  2. DWA transition-count limiting in RTL (cap cells-per-sample switched, spill to next sample) — trades slight DEM noise shaping for bounded k.
  3. Revisit small sum-node reservoir (~100p + C_f re-fit) purely to bound the excursion within cascode compliance.
  4. Raise sum-node setpoint (2.4→2.7V?) for more downward compliance margin — check OPA1612 CM and offset-injection budget.
- NOTE: worst case k=8-of-8 live cells here corresponds to k up to 64 on the real board — staggering/limiting is not optional, it is REQUIRED.

## Glitch Study Round 4 — Staggering vs Compliance Reservoir (bfdac_cosim9b/9c.cir, 2026-07-12) [FINDINGS; DECISIONS PENDING]
- **v9b — staggered flips (i×2ns ODELAY): made it WORSE.** q_per_cell −5.28→−10.1n (k=8), tails 850mV. Why: 2ns spacing << ~25ns loop recovery, so spikes pile onto an already-displaced sum node and the overload lasts LONGER. Spacing at ≥25ns is infeasible (64×25ns >> 163ns sample). **Staggering is ruled out as primary fix.**
- **v9c — reservoir sized for compliance (C_sum=2.2n + 4.7Ω ESR, C_f refit to 390p, no C_c): solves code-dependence in sim.**
  - q_per_cell = −9.76/−9.74/−9.58/−9.26 nV·s for k=1/2/4/8 — **flat within 5%** (was 57%)
  - Sum-node excursion 25→151mV (was 310mV→1.15V) — always inside cascode compliance, scales linearly
  - Settling is slower but LINEAR (tails scale ∝k) — linear settling = ISI/filtering, NOT distortion. The v7 "slow tails" objection was wrong for linearity purposes; what matters is staying in the linear region.
  - Per-transition charge magnitude rises (−5.3→−9.7n) but it is now code-INDEPENDENT → folds into benign HF, filtered out
  - Convergence: reservoir needs series damping (4.7Ω) + gmin/abstol relaxation in sim
- Candidate design principle (pending user review): make the sum node slow and linear, not fast — bound ΔV=Q/C inside compliance; let the TIA integrate at leisure. NOTE: nF-class caps at the sum node interact with the capacitor-minimalism rule for the audio path — user ruling required.
- SCALING TO 64 CELLS: excursion ∝k → k=64 needs ~8× more C (≈18n) or combine C_sum=2.2–4.7n with DWA transition-count limiting (cap k per sample in RTL). C_f re-fit accordingly. Residual 5% variation may be measurement-window artifact (extend sim to full settle for k=8).
- OPEN DECISIONS (user to ratify, 2026-07-12): (1) sum-node reservoir yes/no; (2) C_f value; (3) make-before-break gate skew yes/no (FPGA domain); (4) DEM/RTL-side mitigations (count limiting) on/off the table. Staggering at 2ns shown ineffective in sim (one configuration tested).

## Decision Review (user rulings, 2026-07-12)
- **Decision 1 — sum-node reservoir: ACCEPTED CONDITIONALLY.** In the working design, NOT locked. Conditions before lock: (a) ISI/settling interaction with V stage + reconstruction filter analyzed; (b) THD-class sim with the reservoir in place; (c) final C_sum/C_f sizing verified at k=64 equivalent.
- **Decision 2 — C_f across R_f: ACCEPTED with numeric phase bound.** Requirement: in-band phase contribution must stay within the quoted values — ≤0.16° at 20kHz (equivalent to a fixed ~22ns delay; group-delay dispersion sub-ps). Any C_f/R_f re-sizing must re-verify this bound (f_c = 1/(2π·R_f·C_f) must stay ≥ ~7MHz). 390pF@56Ω = 0.157° passes; larger C_f values require re-check against the bound.
- **Decision 4 — DEM transition-count limiting: INVESTIGATE FIRST (user ruling).** No RTL commitment. Required data before decision: DEM behavioral sim quantifying (a) transition-count statistics of current DWA vs capped/partial-rotation variants, (b) impact on mismatch noise shaping (SNDR with 0.1% element mismatch), (c) glitch-induced distortion using the SPICE-measured q(k) models with and without reservoir. See dem_study.py.
- **Decision 3 — gate-drive skew: OPTIONAL TUNING KNOB, not a requirement.** v9d sim (reservoir config, k=4, skew −1n→+2n) shows <1% glitch-charge sensitivity — the reservoir neutralizes the dead-zone mechanism. Skew is implemented as a runtime-settable ODELAY tap, DEFAULT = 0 (aligned edges), design must meet spec at default. Registered in the Tuning Knob Inventory below. Revisit only if hardware bring-up shows dead-zone effects beyond the behavioral FET model.

## DEM Study Round 1 (dem_study.py, 2026-07-12) — Decision 4 evidence
Behavioral 64-cell sim, 6.144MHz, −1dBFS 1kHz coherent sine, 0.1% element mismatch, glitch models from SPICE (q_pc(k) cosim9/9c), 2% rise/fall charge-asymmetry ASSUMED (unmeasured — key open input).
| scheme | k_mean | k_max | SNDR mismatch | SNDR glitch (no res) | SNDR glitch (reservoir) |
|---|---|---|---|---|---|
| thermometer (no DEM) | 0.0 | 32 | 76.5 | 99.8 | 96.6 |
| DWA classic | 27.7 | 64 | **127.8** | 27.9 | 44.4 |
| partial rotation r=1 | 2.0 | 32 | 117.7 | 96.2 | **97.2** |
| partial rotation r=2 | 4.0 | 32 | 117.1 | 94.6 | **97.2** |
| partial rotation r=4 | 8.0 | 32 | 121.1 | 76.0 | 78.4 |
| partial rotation r=8 | 13.9 | 32 | 104.9 | 49.2 | 54.8 |
- **KEY FINDING: classic DWA and glitch performance are fundamentally opposed.** DWA toggles ~2×code cells/sample (k_mean 28!) — its rotation makes consecutive selection windows disjoint. Any per-transition charge asymmetry × k(signal) → gross distortion (28–44dB class). Meanwhile low-switching schemes (r=1–2) keep glitch benign but give up ~10dB of mismatch shaping (118 vs 128dB).
- **No scheme in the simple rotation family achieves 128dB on both axes simultaneously.**
- Model caveats: (a) ASYM=2% is assumed — real value must be measured in SPICE (net differential charge, rise vs fall) and drives all glitch columns ~1:1 in dB; (b) differential cancellation physics: ON/OFF inject opposite charge, uniform part cancels, only Δcode + asym·k + q_pc(k)-nonlinearity survive; (c) mismatch numbers exclude quantization (real code comes from noise-shaped modulator upstream).
- NEXT: (1) measure real rise/fall charge asymmetry in SPICE; (2) explore DEM schemes beyond simple rotation (bidirectional DWA, segmented rotation, 2nd-order mismatch shaping with switching constraint); (3) re-run with measured asymmetry; then return Decision 4 to user with the real tradeoff curve.

## Asymmetry Measurement + DEM Study Re-run (bfdac_cosim10.cir, 2026-07-12)
- **cosim10: rise/fall charge asymmetry MEASURED = 0.0145%** (reservoir config, 1 cell up at 200n/down at 800n: q_rise=−9.752nV·s, q_fall=+9.754nV·s, net 1.4pV·s per cycle). Plateau return error 2.9µV — no memory effect visible at this resolution.
- CAVEAT: this is the TOPOLOGICAL asymmetry with identical models both sides. Real hardware adds component-mismatch asymmetry (FET pair Qg spread, R_f/C_f tolerance between rails) — SPICE cannot see that; budget separately (Monte Carlo with mismatched models, or measure on hardware).
- DEM study re-run with measured asym=0.0145%:
| scheme | SNDR_mis | SNDR_glitch (no res) | SNDR_glitch (reservoir) |
|---|---|---|---|
| DWA classic | 127.8 | 65.2 | 80.2 |
| partial rot r=1 | 117.7 | 97.3 | 97.4 |
| partial rot r=2 | 117.1 | 95.2 | 97.5 |
| partial rot r=4 | 121.1 | 94.6 | 97.7 |
- With realistic asymmetry the picture improves ~35–43dB but conclusion holds: **classic DWA still glitch-limited (80dB); partial rotation ~97dB; nothing reaches 128dB on both axes yet.**
- MODEL FIDELITY WARNING before drawing final conclusions: the ~97dB floor may be partly artifact — input code is a bare 6-bit quantized sine (no upstream noise-shaped modulator), so quantization products couple into k=|Δcode| and the glitch error nonlinearly. Refinement needed: drive dem_study with a real delta-sigma modulated code stream (the actual RTL input), which changes both Δcode statistics and in-band error content.
- STATUS: no DEM/RTL changes committed (Decision 4 remains open). Next data: (a) dem_study with modulator-generated code; (b) mismatch-asymmetry Monte Carlo in SPICE; (c) smarter DEM schemes.

## DEM Study Round 2 — Modulator-Driven + q_pc(k) Verification (2026-07-12/13)
dem_study.py now driven by real 2nd-order 65-level delta-sigma code stream (in-band SNDR of code = 133.5dB ✓, mean|Δcode|=1.0, max=3):
| scheme | k_mean | SNDR_mis | SNDR_glitch (reservoir) |
|---|---|---|---|
| thermometer (no DEM) | 1.0 | 76.5 | **105.5** |
| DWA classic | 27.7 | **148.0** | 80.2 |
| partial rot r=1 | 2.3 | 115.8 | 90.4 |
| partial rot r=2 | 4.0 | 114.5 | 84.3 |
- With real modulator code, DWA mismatch shaping is even better (148dB) but glitch unchanged (80dB). Minimal-switching is best for glitch (105dB) but worst for mismatch (77dB). **The tension is confirmed with realistic stimulus; no simple scheme achieves 128/128.**
- **q_pc(k) 5% variation is REAL, not a window artifact** (cosim9e, full 800n settle, tails µV-level: −9.753/−9.734/−9.578/−9.277 for k=1/2/4/8). This term now dominates glitch distortion (asymmetry is only 0.0145%).
- **Mechanism test (cosim9f): C_sum 2.2n→10n halves the variation (5.1%→2.4%)** — sub-linear in C, diminishing returns, and larger C_f collides with the Decision-2 phase bound. Brute-force capacitance won't reach 128dB alone.
- **PROMISING IDEA for round 3 (not simulated yet): constant-k DEM.** If every sample switches EXACTLY K cells (padding with code-neutral dummy swap pairs when fewer are needed), then both the asym·k term and the q_pc(k) term become constants → pure DC offset + fs-rate tone, zero in-band distortion, by construction. Chord's constant-activity philosophy implemented in the mapper instead of the elements. Costs: higher total glitch energy (out-of-band), mapper complexity, k_fixed ≈ 8–16 sizing, mismatch shaping must be preserved within the constrained selection. SIMULATE NEXT.

## DEM Study Round 3 — Does the q_pc(k) compression matter? QUANTIFIED YES (2026-07-13)
dem_study.py extended with error decomposition (modulator-driven code, reservoir models from cosim9e/9f, measured asym 0.0145%). Columns: full model vs compression-only (asym=0) vs asymmetry-only (flat q_pc):
| scheme | SNDR_mis | full (2.2n) | full (10n) | compression only | asym only |
|---|---|---|---|---|---|
| thermometer (no DEM) | 76.5 | 105.7 | 110.5 | 105.7 | 126.2 |
| DWA classic | 148.0 | 80.5 | 81.8 | 81.7 | 81.2 |
| partial rot r=1 | 115.8 | 90.7 | 95.7 | 90.6 | **128.9** |
| partial rot r=2 | 114.5 | 84.7 | 90.2 | 84.7 | 137.7 |
- **VERDICT: the q_pc(k) compression IS the dominant glitch-distortion mechanism** — for every low-switching scheme the full-model SNDR equals the compression-only SNDR to within 0.1dB. The asymmetry term alone would sit at 126–138dB for low-k schemes, i.e. AT/ABOVE target.
- **If the compression were fixed (flat q_pc), the glitch axis clears 128dB** for r=1/r=2 class schemes; remaining gap would be on the MISMATCH axis (r=1 = 115.8dB), not glitch.
- DWA classic is dead either way: at k_mean≈28 even the asym·k term alone caps it at 81dB.
- Bigger reservoir (10n) buys only ~5dB — confirms cosim9f: brute-force C is not the path.
- **CONSEQUENCE — two viable paths forward, both now justified:**
  1. ANALOG: isolate + fix the residual compression mechanism (cosim9f showed sum-node C explains only ~half; suspects: shared q4_base bias coupling, cascode V_CE/Early modulation, I/V large-signal gm) — target flat q_pc, then r=1/2 partial rotation suffices on glitch.
  2. DIGITAL: constant-k DEM (Round 2 idea) — makes BOTH terms constant by construction, sidesteps the analog mechanism, but must preserve mismatch shaping and needs mapper complexity.
- Both paths still need the mismatch axis solved (>115.8dB → 128dB): constrained-selection mismatch shaping study remains open regardless.

## DEM Study Round 4 — Industry Mapper Families Simulated (2026-07-13)
Context ruling (user): flip-flop retiming at the element is acceptable if needed; but the charge/glitch problem is topology-independent — mapper choice is the lever. Added dCS-style randomization and Chord-style constant-activity engines to dem_study.py:
| scheme | k_mean | SNDR_mis | gl 2.2n | gl 10n | gl idealIV | gl asymOnly |
|---|---|---|---|---|---|---|
| random subset (dCS-ish naive) | 19.3 | 99.2 | 81.1 | 84.9 | 87.2 | 87.0 |
| random rot r~U[1,8] | 8.4 | 100.6 | 76.2 | 82.5 | 96.8 | 105.1 |
| **constant-k K=4** | 4.5 | **110.9** | **99.5** | **105.7** | **118.4** | 130.9 |
| constant-k K=8 | 8.3 | 107.7 | 100.1 | 105.8 | 113.1 | 114.1 |
| constant-k K=16 | 14.1 | 113.8 | 94.8 | 95.2 | 95.5 | 95.2 |
- **Constant-k confirmed as the strongest glitch family** (K=4: 99.5dB today, 118.4dB with perfected analog) while keeping decent rotation-driven mismatch averaging (110.9dB). Beats every rotation scheme on glitch by ~9–15dB at equal switching activity.
- **NEW FUNDAMENTAL LIMIT FOUND — parity dither**: every cell toggle changes code by ±1, so toggles-per-sample parity ≡ Δcode parity. Constant-k must alternate k∈{K, K+1}; the resulting q_pc(K)↔q_pc(K+1) and asym·k modulation sets the residual floor (99.5 at 2.2n / 118.4 at ideal analog). k cannot be made strictly constant with 2-way steering cells — this is a topological fact, not an implementation detail.
- **Naive randomization is a dead end on BOTH axes** (mismatch 99.2 — white, unshaped, in-band; glitch 81). Validates that dCS's actual mapper is heavily *shaped* randomness refined over decades, not naive scrambling — reproducing it is a research program, not a feature.
- **Path to 128/128 with constant-k K=4**, budget by axis:
  - Mismatch (110.9 @ 0.1%σ): scales linearly with matching — 0.02%σ elements (precision foil R_tail + THAT300 binning) → ~125dB; or add shaped selection within the constant-k constraint; or calibration/trim.
  - Glitch (99.5 → 118.4 ceiling): needs the analog fixes (regulated cascode + amp linear-region work) to approach the 118 ceiling; the remaining 118→128 gap needs parity-dither mitigation (candidates: even-step modulator (−6dB SQNR), 2× mapper rate, or shaping the K/K+1 choice).
- STATUS: constant-k K=4 is the working mapper candidate. Decision 4 evidence now complete enough to bring back to user.

## DEM Study Round 5 — Parity Mitigation + Greedy Selection (2026-07-13)
Added to dem_study.py: parity-shaped K±1 choice, even-step modulator, greedy usage-balancing cell choice.
- **Greedy usage-balancing: free +7.3dB on mismatch** (110.9 → 118.2 for const-k K=4) at identical k stats. Pure mapper logic, no cost anywhere. ADOPTED into the working candidate.
- **Parity-shaping is a DEFERRED win**: k widens to {3,4,5} → loses 11dB while q_pc is compressed (88.1 vs 99.5 today), but its asym-only floor is 160.2dB. Only enable after analog flattens q_pc. FIX ORDERING: analog first, then par-shaping.
- **Even-step modulator ELIMINATED**: 33-level code stream caps at 127.5dB (< target) and larger |Δcode| worsens glitch (96.1 vs 99.5). Would need 3rd-order modulator to revisit; not worth it given par-shaping exists.

## Analog Study Round 6 — Regulated Cascode (bfdac_cosim12/12b/12c, 2026-07-13)
Per-rail gain-boost E-source drives cascode base to hold bus at 1.75V (idealized boost amp).
- cosim12 (real OPA1612 amp + reg cascode): compression 4.84% — unchanged, confirms Round 5: amp must be fixed first, reg cascode is invisible behind it.
- cosim12b (ideal I/V + A=200): 0.51% → 0.244%. cosim12c (A=1000): **0.116%**. Sub-linear in A → partially loop-gain-limited, partially base-swing Cjc injection (base must swing ΔVbe regardless of A; Cjc≈4.9p couples it into sum node). Discrete realization of the boost amp not yet designed — E-source is the ceiling.
- New dem_study column gl_regCas (ideal I/V + A=1000 q_pc). **MILESTONE — first configs to clear 128dB glitch:**
| scheme | SNDR_mis | gl today | gl idealIV | gl regCas |
|---|---|---|---|---|
| **const-k K=4 greedy-mis** | **118.2** | 99.5 | 118.4 | **128.3** |
| partial rot r=1 | 115.8 | 90.7 | 114.2 | **129.6** |
| const-k K=4 par-shaped | 113.1 | 88.1 | 109.1 | 121.3 (floor 160 as q_pc flattens further) |
- **Remaining gaps to 128/128**: (1) MISMATCH: 118.2 @ 0.1%σ → needs ~0.03%σ element matching (foil R_tail + THAT300 binning/trim) or shaped selection beyond 1st-order; (2) AMP REALISM: regCas column assumes ideal I/V — the real OPA1612 composite sits 28dB below its ideal (90.7 vs 118.4 for const-k). Closing the amp gap is now THE long pole.
- NEXT: (a) realistic amp study — what GBW/slew/topology approximates 'ideal enough' (target: sum-node error linear, not necessarily small); (b) discrete regulated-cascode boost amp design + re-measure; (c) matching budget decision (user, procurement cost).

## Analog Study Round 7 — Realistic Amp Requirements FOUND (bfdac_cosim13/13b, 2026-07-13)
Behavioral front amp (single-pole GBW + slew + tanh input stage, linear range = SR/2πGBW) in place of OPA1612; real diamond + real cascodes kept. Stepped k×cfg:
| cfg | GBW | slew | lin range | compression k=1→8 |
|---|---|---|---|---|
| 1 (≈OPA1612) | 40M | 27V/µs | 107mV | 2.16% |
| 2 | 120M | 80V/µs | 106mV | 1.22% |
| 3 | 400M | 270V/µs | 107mV | 0.57% |
| **4** | **40M** | **270V/µs** | **1.07V** | **0.51% = cascode floor** |
| 5 | 120M | 270V/µs | 358mV | 0.56% |
- **HEADLINE: GBW is irrelevant — input-stage LINEAR RANGE is the whole amp problem.** cfg4 (same 40MHz as OPA1612, 10× linear range) hits the ideal-amp floor exactly. The 151mV k=8 sum-node excursion vs OPA1612's ~107mV linear range is the mechanism. Amp selection criterion rewritten: wide-linear-range (heavily degenerated / JFET / CFB-class) input beats raw speed. NOTE: behavioral cfg1 gives 2.16% vs real OPA1612 4.9% — model captures ~half; real part has additional nonlinearities (CM, output stage); direction still decisive.
- **cosim13b — COMPOSED REALISTIC STACK** (cfg4 amp + regulated cascode A=1000): compression **0.141%** vs 0.116% ideal ceiling. The two fixes compose with no interaction penalty. New dem_study column gl_stack.
- **min-k greedy tested and ELIMINATED**: k=|Δcode| minimal switching gives best-class glitch (125.7) but mismatch collapses to 96.3dB — minimal switching starves the shaper of selection freedom. The const-k swap-pair padding IS the mismatch-shaping engine.
- **STANDINGS with realistic composed stack (gl_stack column):**
| candidate | SNDR_mis @0.1%σ | glitch |
|---|---|---|
| partial rot r=1 | 115.8 | **129.4** |
| const-k K=4 greedy | **118.2** | 126.4 |
- **GLITCH AXIS: SOLVED ON PAPER** (with: wide-linear-range amp + regulated cascode, both realistic). **MISMATCH AXIS is the sole remaining gap**: ~10dB (118→128). Paths: (a) element matching 0.03%σ (foil R_tail + THAT300 binning — procurement cost decision for user); (b) 2nd-order/vector mismatch shaping within the const-k constraint (open research); (c) calibration/trim DAC per cell.
- Analog hardware follow-ups now concrete: choose/design wide-input-range I/V front end (or pre-attenuate excursion); design discrete regulated-cascode boost amp (E-source A=1000 is idealized).

## DEM Study Round 8 — 2nd-Order Vector Shaping Within Constant-k: MISMATCH AXIS SOLVED (2026-07-13)
Upgraded greedy metric from usage integral (1st-order) to acc1 + g2·acc2 (2nd-order vector shaping, (1−z⁻¹)² target), selection freedom unchanged (same k stats, same glitch):
| scheme | SNDR_mis @0.1%σ | glitch (stack) |
|---|---|---|
| const-k K=4 greedy 1st | 118.2 | 126.4 |
| const-k K=4 2nd g2=.25 | 128.7 | 126.4 |
| **const-k K=4 2nd g2=.5** | **132.6** | **126.4** |
| const-k K=4 2nd g2=1 | 131.2 | 126.4 |
| const-k K=8 2nd g2=.5 | 141.9 | 113.9 |
- **+14.4dB from mapper logic alone; g2=0.5 optimal at K=4. NO component-matching upgrade needed** — 0.1%σ standard parts suffice; mismatch error is no longer the system limiter (now above the 133.5dB modulator code stream).
- Robustness vs σ (linear scaling): even 0.3%σ → ~123dB. **Drift/repeatability insensitivity built in** — the shaper nulls whatever the weights are, it never needs to know them. Directly addresses user's calibration-repeatability concern.
- **CALIBRATION ASSESSMENT (user asked to explore after shaping): DEMOTED TO OPTIONAL INSURANCE.** With 2nd-order shaping there is no mismatch gap left for calibration to close. If ever revisited: digital weighted-selection compensation in the mapper (uses measured w_i in the metric) — no analog trim, no repeatability exposure. Not planned.
- CAVEATS/FOLLOW-UPS: (1) 2nd-order vector shapers can have bounded-state/limit-cycle issues — verify acc bounds over long runs + multiple signal levels/DC inputs, add dithered tie-breaking if tones appear; (2) system budget now: code 133.5 ⊕ mismatch 132.6 ⊕ glitch 126.4 ≈ ~125dB total — remaining margin work is glitch (126.4 vs 128, needs the last analog nudge: regcas alone = 128.3) and possibly 3rd-order modulator for code-stream margin.
- **WORKING CANDIDATE LOCKED (paper): constant-k K=4 + 2nd-order vector shaping (g2=0.5), wide-linear-range I/V amp, regulated cascode.**

## Analog Study Round 9 — Discrete Error Amp vs Current Padding (bfdac_cosim14a–e, 15/15b, 2026-07-13)
Attempted discrete realization of the regulated-cascode error amp (per rail: CE stage Q_E w/ 2mA CS load + follower Q_F + comp), then a loop-free alternative.
- **cosim14 (Miller 22p)**: oscillates (loop crossover ~120MHz > follower/bus poles). **14b (100p + 47R base damp)**: worse, large-signal latch. **14c (1.2nF dominant pole at CE node, ~10MHz crossover)**: stable & clean for k=1,2 but k=4 rings and k=8 LATCHES (bus 1.75→0.78V, both rails; diagnosed via time-sliced measures in 14e): during the 1ns make-before-break window the flipping cells short the two buses; the resulting yank displaces the CE-node cap, recovery limited to I_L/C=1.7V/µs, cells fall out of compliance (Q4 saturates) → quasi-stable wrong state for >>600ns. Clamp diode (14d) didn't help — not the saturation-latch path. ALSO: even where stable, 14c q_pc flatness (0.9% k=1→2) was WORSE than plain cascode — a slow loop re-centers the bus AFTER the per-edge charge has already flowed; per-edge suppression requires ≳100MHz-class loop against a nF bus with ns edges. **Fast-enough discrete loop = genuinely hard analog problem; parked.**
- **cosim15 — CURRENT PADDING (loop-free)**: +50mA constant current per rail through the cascode (PNP source into sum node, NPN sink from bus; net-zero through R_f). Reduces relative rail-current modulation → smaller ΔV_BE excursion. Result: compression 0.51%→**0.243%**, unconditionally stable, tail_pp at baseline mV level. **Matches the A=200 regulated cascode with ZERO active loop.** 15b (150mA): 0.237% — NO further gain; the residual is not ΔV_BE-dominated (suspect: amp tanh cubic residue and/or Q5 Early/Cjc) → 50mA is the right size; floor identified.
- dem_study gl_pad column: **const-k K=4 (any greedy variant) = 124.6dB glitch with padding only** — 1.8dB below the full loop stack (126.4), no stability risk, ~50mW/rail extra dissipation.
- **DESIGN OPTIONS on the table (glitch axis, realistic hardware):**
  1. Padding only: 124.6dB — simple, robust, ships. Total budget ~123dB.
  2. Padding + revisit error amp with 3× smaller disturbance (may avoid latch; loop only needs the last 0.1%) — best case 126–128.
  3. Replica feedforward cascode bias (mapper/FPGA knows the code → drive casb with the correct Vbe(I) trajectory, no loop, matching-limited) — UNTESTED, elegant, could exceed the loop.
- Break-before-make gate timing was NOT explored as a fix for the bus-short latch (cells must never open-circuit tails) — but the skew knob exists; smaller overlap may soften the yank.
- **ADDENDUM — IC error amp evaluated (bfdac_cosim16, user question)**: behavioral unity-stable IC model (200MHz and 1GHz GBW, 870V/µs, ADA4817/OPA858-class) + 50mA padding: BOTH oscillate (tail_pp 1.2–2.1V). ROOT CAUSE: Q5 diffusion capacitance at padded current, Cπ ≈ gm·Tf ≈ 2.85S×453ps ≈ **1.3nF** → base-drive pole ~6MHz with 22Ω source — no amp IC can cross over above it. **KEY TRADE DISCOVERED: padding and fast loop are ANTAGONISTIC** (base pole ∝ 1/(gm·Tf); more rail current = slower base). Loop would want LOW rail current + RF-grade cascode (Tf~100ps) + sub-Ω drive — a different design corner, needs a proper frequency-domain design session, not transient shotgunning. IC-vs-discrete verdict: the blocker is the plant (Q5 base), not the amp implementation.
- **DECISION RECOMMENDED: ship the glitch axis on padding-only (124.6dB, zero risk); replica feedforward = the one untested idea that avoids loops entirely; fast-loop redesign = parked with documented requirements.**

## Analog Study Round 10 — REPLICA FEEDFORWARD + BUS CAPS: TARGET REACHED ON PAPER (bfdac_cosim17-series, 2026-07-13)
Replica feedforward: diode-connected replica cascode Q5R (casb=1.75+Vbe(I_copy)) biased by a code-tracking rail-current copy (B-source from gate signals; hardware = small replica DAC/cells from same FPGA outputs). Bonus: diode connection drives Q5 base at 1/gm≈0.35Ω — the stiff source the loops couldn't provide. All with 50mA padding.
| deck | config | compression |
|---|---|---|
| 17 | replica ff, realistic amp | 0.286% (no better than padding — static ΔV_BE wasn't the residual) |
| 17b | replica ff, near-ideal amp | 0.251% (floor isn't the amp either) |
| 17c | sensed-current 'perfect replica' | INVALID (sense path creates spurious feedback, oscillates) |
| 15c | padding only, tedge 3→10ns | 0.216% (edge transient confirmed as residual mechanism) |
| **17d/17e** | **replica ff + 100n BUS CAPS** | **0.0044% / 0.0040% — FLAT, realistic amp** |
- **MECHANISM RESOLVED: the ~0.24% post-padding residual was per-edge transient bus charge.** Big bus caps absorb it — but bus caps are only SAFE because the replica cancels the static ΔV_BE (otherwise C·ΔV ≈ 0.21nC/step swamps everything; this is why caps alone were never an option). **Feedforward and bus caps are complementary halves of one fix: ff kills static, caps kill transient.** 35× below the old idealized-loop ceiling, unconditionally stable, no loop anywhere.
- dem_study gl_ffwd column (q_pc from 17e): **const-k K=4 → 130.8dB glitch; K=4 par-shaped → 151.2dB** (the Round-4 'deferred win' of parity-shaping materialized exactly as predicted once q_pc went flat).
- **NEW COMBINED SCHEME: K=4 par+2nd g2=.5 (parity-shaping + 2nd-order vector greedy): SNDR_mis=130.6, glitch=151.2.**
- **SYSTEM BUDGET: code 133.5 ⊕ mismatch 130.6 ⊕ glitch 151.2 ≈ 128.7dB — AT TARGET**, now limited by modulator code stream + mismatch shaping, both digital and both with known upgrade paths (3rd-order modulator; K=6 or g2 tuning).
- **FINAL PAPER ARCHITECTURE: 64 cells + Q5551 shared cascode + 50mA padding sources + replica-feedforward base drive + 100n bus caps + wide-linear-range 40MHz I/V + constant-k K=4 parity-shaped 2nd-order-greedy mapper.** Zero feedback loops added, zero precision parts added, zero calibration.
- HARDWARE FOLLOW-UPS: (1) replica implementation choice (scaled replica cells vs small current DAC) + its matching/timing-skew sensitivity study; (2) bus cap grade (C0G at 1.75V bias) + effect on startup; (3) wide-linear-range amp part selection; (4) shaper long-run stability verification (still pending from Round 8); (5) re-verify asym term (cosim10) under the new analog stack — the 151.2 assumes old ASYM value.
- **BUS CAP SIZING + PHASE AUDIT (cosim17f/18, user requirement: no caps in audio path):** size sweep: 1n→0.139%, 4.7n→0.036%, **10n→0.0047% (= 100n), saturates**. AC analysis (signal current injected at bus): added phase is EXACTLY linear in f → pure group delay, no dispersion. 10n = +0.036° @20kHz (+5ns constant delay) on top of existing 0.205° path phase; 100n = +0.36° for zero extra glitch benefit; magnitude flat to µdB past 100kHz. Framing accepted into record: bus already carries ~1.6nF of NONLINEAR junction capacitance unavoidably; 10n C0G swamps it with linear dielectric (linearity improvement, not a new audio-path element; no series audio current flows through it since replica pins the node). **DECISION: 100n→10n C0G per bus in the final architecture.** Capless fallback if requirement hardens: matched-dynamics replica cells (untested).

## Verification Round 11 — Replica Sensitivity, Shaper Long-Run Stability, Asym Re-measure: ALL PASS (cosim19/19b/20, shaper_stability.py, 2026-07-13)
Closed the three open follow-ups from Round 10. Final architecture verified robust; budget IMPROVED to ~128.8dB.
- **Replica gain-error sensitivity (cosim19, rge ±1%/±5% on the feedforward current copy)**: compression 0.0042–0.0051% across the FULL ±5% range (nominal 0.0047%). Essentially INSENSITIVE — the bus caps absorb transients regardless, and a gain error only leaves (rge)×2.1mV of static ΔV_BE uncancelled. Replica DAC needs no precision: ±5% is trivially met by any implementation.
- **Replica timing-skew sensitivity (cosim19b, tsk 0.5/1/2/4ns replica lag behind main gates)**: ≤2ns → 0.005–0.006% (no degradation); 4ns → 0.017% (still 7× below the old ideal-loop ceiling). FPGA same-bank skew ≪1ns → non-issue. Both replica knobs have huge margin; **replica implementation de-risked**.
- **Shaper long-run stability (shaper_stability.py, standalone; 2^21 samples = 341ms, 6 inputs: −1dBFS sine, −60dBFS sine, silence, DC+0.5, DC irrational (√2−1), DC 99%FS)**: max|acc1| ≤ 13, max|acc2| ≤ 187 in ALL cases, second-half bounds ≤ first-half in ALL cases → **states bounded, no growth, no divergence**. Sine SNDR_mis 130.9 at 2^21 cross-validates dem_study's 130.6. Idle/DC worst in-band spurs −156 to −158dBc (structure only 22–25dB over a very low floor) — no audible limit-cycle tones. ONE flagged corner: DC at 99%FS (code 63.7) → single −130.1dBc spur (eligible-cell population collapses to ~1); still below the −128dB target and unreachable by audio, but if desired, clamping the modulator to ±31 levels restores selection freedom. **No dither needed; Round-8 caveat (1) CLOSED.**
- **Rise/fall asymmetry re-measure on final stack (cosim20 = cosim10 method on replica-ff + padding + 10n caps + realistic amp)**: q_net/q_avg = 0.71e-4 worst (k=4), vs 1.45e-4 on the old reservoir config — **2× better**. dem_study rerun with ASYM=0.71e-4: K=4 par+2nd g2=.5 → glitch **151.7dB** (was 151.2), SNDR_mis 130.6 unchanged. Round-10 follow-up (5) CLOSED.
- **UPDATED SYSTEM BUDGET: code 133.5 ⊕ mismatch 130.6 ⊕ glitch 151.7 ≈ 128.8dB — target met with verified margins.** Architecture unchanged from Round 10 (with 10n C0G bus caps per the phase audit). Remaining follow-ups are hardware selection only: replica implementation choice (now known to be non-critical), amp part selection, bus-cap startup behavior.

## Static Study Round 12 — NEW AXIS: STATIC INL FROM CASCODE BASE CURRENT (cosim22-series, 2026-07-13)
User asked about multi-tone AC testing → led to stepped-bias AC (cosim18b: code-dependent group delay ±1ns via Q5 1/gm, replica-frozen worst case), delay-vs-code transient (cosim21: edge-shape wiggle confirmed out-of-band, charge flat), and then a static DC transfer sweep (cosim22, code 0..56, tight reltol) which exposed a REAL problem:
- **Static INL: ±1.2ppm S-curve → HD2 −123.4dB / HD3 −122.7dB at −1dBFS. THIS DOMINATES THE BUDGET (misses the 128dB target on its own).** Confirmed not numeric (identical at reltol 1e-6/1e-8), not the amp (ideal E-source same), not Early (Vaf=100k same), not bleed (removed, same), not the live cells (idealized, same).
- **ROOT CAUSE (cosim22n): Q5's NON-IDEAL BASE CURRENT — Ise=2.511f/Ne=1.249 recombination component, Ib ≈ 115–188µA over the code range with I^(1/Ne)=I^0.8 curvature.** Ie is exact (set by the cells) but Ic = Ie − Ib, so Ib steals a nonlinearly code-dependent µA-level current from the output. Ise=0 → INL 0.0004ppm (−192dB). Replica feedforward CANNOT fix this (current-domain error, not voltage). Bowl is mostly common-mode between rails; the differential output already cancels ~7×; ±1.2ppm is the post-cancellation residue.
- **METHODOLOGY WARNING (recorded so it isn't repeated): two earlier 'eliminations' (22d Bf, 22h Ise) were regex edit failures — the model string 'Ise=2.511f Ikf=.3458' didn't match the pattern used; the deck ran UNCHANGED and produced a false negative. Always verify the edited line landed in the deck before trusting a null result.**
- **FIX CANDIDATES (untested):**
  1. **Replica base-current mirror (preferred, same loop-free spirit):** Q5R runs the same current as Q5 → its own Ib is an exact-law copy; mirror it INTO the sum node to refill what Q5's base steals. Matching-limited (~few %) → est. −122.7 → ≈ −150dB.
  2. MOSFET cascode for Q5 (zero DC gate current, kills the mechanism outright; trade: gm, matching, replica becomes Vgs-based).
  3. Cleaner BJT (lower Ise/higher ideality at 50–100mA) — device survey needed; DMMT5551 model is recombination-heavy.
- NOTE: static INL is a NEW budget axis (not mismatch, not glitch; DEM does not shape it — common to all cells). Without fix: ~121dB total.
- **FIX 1 VERIFIED (cosim23/23b, full realistic stack): Ib-compensation works.** Topology: third matched NPN Q5C per rail, base on the existing casb line (conducts the same replica current → generates the same-law Ib), collector returned to the 2.4V reference (V_CE matches Q5p), base current sensed and mirrored into the sum node (sim: F-source; hardware: small PNP mirror, TBD). Results: INL 1.17→**0.105ppm (11×)**, HD2 −123.4→**−147.1dB**, HD3 −122.7→**−141.8dB**. Mirror gain error ±5%: HD3 −138.9…−146.2 — worst case still 11dB below target; few-% matching trivial (note: Q5+Q5R+Q5C now = 3 matched NPN per rail — dual no longer suffices, candidate: THAT300 quad or 2× duals). All per-rail shared circuitry; ZERO per-cell impact (user concern addressed: cell = Q1/Q2 + Q4 + Rt + 2 pins, unchanged since BOM lock).
- **UPDATED BUDGET: code 133.5 ⊕ mismatch 130.6 ⊕ glitch 151.7 ⊕ static ≥138.9 ≈ 128.6dB — target held with the new axis included.**
- **MIRROR HARDWARE VERIFIED (cosim23d/e/f): full transistor-level implementation, INL 0.079ppm, HD2 −151.0 / HD3 −143.9 — better than the behavioral copy.** Final per-rail schematic: Q5C (matched NPN, base fed via QM1 from casb line, collector to vfr for VCE match, emitter forced by a SECOND replica-DAC output B_snk); QM1/QM2 PNP pair on casb senses Ib(Q5C); QM2 feeds QN1/QN2 NPN mirror (gnd-referenced) which SINKS the Ib copy from the sum node. Parts/rail: 3 NPN + 2 PNP + 1 extra replica-DAC output. LESSONS: (a) polarity — Q5 PULLS Ic from sum, so compensation must SINK from sum (source-into-bus and source-into-sum both INVERT the correction → 2.2ppm, INL doubles); (b) PNP-only mirror into sum saturates (Vec≈0.15V) — the NPN output stage is required; (c) Q5C's emitter cannot hang on a resistor-derived reference (v23c bug: 7.5k can't sink 95mA, Q5C starved, zero correction) — it needs the replica-current sink, which also improves matching (forced-Ie, same as Q5p).
- **FOLLOW-UPS CLOSED (cosim24/24b, 2026-07-15):** (1) Glitch recheck with the full comp network grafted into the cosim20 transient deck (incl. PNP junction caps Cjc=8p/Cje=10p/Tf=500p on casb & sum): q_pc flat to 0.005% across k=1..8, asym_frac worst 0.70e-4 @k=4 vs 0.71e-4 baseline — NO glitch degradation. (2) Temp stability (.temp 0/27/50C on cosim23f): INL 0.20/0.08/0.17ppm, worst HD2 −134.7 (50C), worst HD3 −139.9 (0C) — compensation tracks over temperature by construction (Q5C same die-law), ≥6.7dB margin at all corners, NO calibration needed. Remaining: BOM selection (3 matched NPN/rail + PNP pair; THAT320/340 quad candidates) and a full schematic document for the user.

## Glitch Study Round 5 — q_pc(k) Compression Mechanism ISOLATED (bfdac_cosim11a–d, 2026-07-13)
Idealize one suspect at a time on the cosim9e baseline (C_sum=2.2n, compression 4.89% k=1→8), k stepped 1/2/4/8:
| deck | idealization | q_pc k=1→8 (nV·s) | compression |
|---|---|---|---|
| 9e (baseline) | none | −9.753 → −9.277 | 4.89% |
| 11a | stiff q4_base (R_bias 100→1mΩ) | −9.770 → −9.294 | 4.87% |
| 11b | ideal cascode (V-pinned bus + 1:1 F-source conveyor) | −9.466 → −8.925 | 5.72% |
| 11c | ideal I/V (E-source 1e6, no GBW/slew limit) | −9.559 → −9.510 | **0.51%** |
| 11d | ideal I/V + ideal cascode | −9.2712 → −9.2713 | **~0.001% (flat)** |
- **RANKED ATTRIBUTION: (1) I/V loop large-signal behavior ≈ 4.4 points of the 4.9% — DOMINANT.** Sum-node excursion (25→151mV with k) drives the OPA1612 composite out of its linear small-signal regime (slew/GBW/gm compression). With ideal amp the sum node moves µV and compression collapses 10×.
- **(2) Real cascode (Q5551) ≈ 0.5%** — the entire residue left under an ideal amp; goes to zero when cascode is also idealized. Mechanism class: V_BE(log-I) bus-voltage shift × bus capacitance + Early/beta nonlinearity.
- **(3) Shared q4_base bias + tails/switches: negligible** (11a unchanged; 11d flat to 1ppm).
- dem_study ceiling column (gl_idealIV, cosim11c q_pc): **even a PERFECT amp caps glitch SNDR at 114.2dB (r=1) / 122.2dB (thermometer)** — the 0.5% cascode residue alone keeps 128dB out of reach for rotation DEMs.
- **CONSEQUENCE**: analog path to 128dB needs BOTH a much faster/more-linear I/V response AND a ~10× better cascode (regulated/gain-boosted cascode candidate). Realistic amp improvements alone land ~mid-90s→~110dB. Strengthens the case for constant-k DEM (digital path), where q_pc(k) flatness stops mattering by construction.
- Next candidate experiments: (a) regulated cascode (local loop holding bus node) → re-measure residue; (b) realistic amp upgrades (2× GBW, higher-slew composite front end) → where between 90.7 and 114.2dB do we land; (c) constant-k DEM behavioral sim (digital leg).

## Tuning Knob Inventory (authoritative — a knob not listed here does not exist)
Rules: (1) every runtime-configurable parameter is listed here with default, range, purpose, and tuning procedure; (2) DEFAULT VALUES MUST MEET FULL SPEC — knobs are for optimization on real hardware, never required for basic function; (3) each knob maps to an SPI register (register map task, pending).
| Knob | Domain | Default | Range | Purpose | Tune procedure |
|---|---|---|---|---|---|
| ~~Gate-drive skew (per-cell ODELAY, complement pin)~~ RETIRED Round 26 | — | 0 (aligned) | — | Knob removed by external reclock FFs (both gates resampled on one OCXO edge — default 0 was the verified spec-meeting value). Crossing trim fallback if bring-up shows dead-zone artifact: post-FF RC on g2 (board rework, not runtime) | n/a |
| Output level select | Analog/relay | 2V | 2/4/6V (2-bit) | Output range selection (existing, from V-stage design) | User-facing setting, not a trim |

## Cascode Cell BOM — PARTIALLY LOCKED (reopened 2026-07-12, see constraints)
- **Topology**: Differential current-steering cell + shared per-rail output cascode
  - Q1+Q2 (per cell): small-signal N-MOSFET differential switch pair — steers I_unit to bus+/bus−
  - Q4 (per cell): NPN tail current source — sets unit current I_unit
  - Q5 (per rail, SHARED): NPN common-base output cascode — collector to output rail, emitter to cell drain bus (pinned at V_cas − V_BE ≈ 1.8V), base at 2.5V
  - Bleed: 910Ω per rail (~2mA) keeps cascode conducting at code extremes
  - 1 FPGA pin per cell (128 total); complementary gate pair generated by the external reclock FF's Q/~Q at ~3.3V (Round 27 — supersedes the old "2 FPGA pins per cell, 1.8V direct drive")
- **Parts**:
  - Switch pair (Q1+Q2): **TBD — SELECTION REOPENED at ~3.3V FF drive (Round 27)**. Low Ciss/Qg (~50pF/~1nC) still required; the 1.8V V_GS constraint is GONE → 2N7002-class back in play. **DMN2041UVT still REJECTED** (474pF C_GS) — see key findings below.
  - Shared cascode (Q5): **DMMT5551** matched dual NPN (both rails in one package → V_BE drift common-mode)
  - Tail current source (Q4): **THAT300** (NPN matched quad, ΔV_BE ≤ 0.1 mV, SOIC-14) — current matching sets DAC linearity
- **Drive (Round 27): ~3.3V from external reclock FF Q/~Q** — FPGA no longer drives the gates directly (its 1.8V HP-bank limit is now irrelevant to the cell; 1.8→3.3V translation sits ahead of the FF D inputs where jitter is absorbed)
  - The old 1.8V requirement (V_GS at 781µA ≤ ~0.9V) is RETIRED; re-derive the source-node level and Q4 V_CE budget at the actual FF-rail V_GS. Datasheet V_GS(th) still insufficient evidence — verify with real SPICE model at operating current (DMN2041UVT lesson)
  - Candidate class: small-signal FETs, ~50pF Ciss / ~1nC Qg class (drive is now an FF, but gate charge injection into the bus still matters); 2N7002-class re-qualifiable
  - R_gate: **47Ω** per gate
- **Per channel (64 cells)**: 64× dual FET + 16× THAT300 + 1× DMMT5551 = 81 packages (+ reclock FF/translator stage, see bom.md §1.2)
- **Stereo total**: 128× dual FET + 32× THAT300 + 2× DMMT5551 = 162 packages
- **FPGA pins**: 128 total (64 per channel), 1 pin per cell, LVCMOS18

## Cascode Cell — Electrical Design (REOPENED pending I/V topology decision)
- **Supply voltage**: +5.0V (analog section) — chosen for full 1.95V swing + output cascode headroom with a RESISTIVE load. NOTE: if the planned I/V stage is a virtual-ground transimpedance input, the output bus does not swing, the headroom analysis changes entirely, and 3.3V may suffice — re-evaluate after I/V topology is decided
- **Tail current reference**: 1.25V (LM4040-1.2 shunt reference)
- **Unit cell current**: I_unit = (1.25V − 0.665V) / 750Ω ≈ **781 µA per cell**
  - R_tail: **750Ω** 0.1% (trimmed from 820Ω — measured THAT300 V_BE is 0.665V at this current, not 0.61V)
- **Full-scale output current**: I_FS = 64 × 781µA = **50 mA**
- **Output interface**: 39Ω 0.1% load resistors used in sims to date; ACTUAL output feeds the planned I/V + V stage (topology TBD). If virtual-ground I/V: no output swing, SNR budget moves to I/V feedback R + op-amp noise. If resistor-sense: 1.95V SE / 3.9Vpp diff swing stands (OUT: 3.05–5.0V) and V stage needs high CMRR at ~4V CM
- **Shared cascode bias**: **2.5V** at Q5 bases → cell drain bus pinned at ~1.8V; switches see ~constant V_DS, never the output swing
- **Voltage budget (5V)**: 1.95 swing + 1.2 cascode V_CE(min) + ~1.6 switch V_DS + 1.0 Q4 V_CE + 0.58 R_tail — fits with margin
- **Power per channel**: ~54mA × 5V = **~270 mW** (incl. 2×2mA bleed)
- **Stereo total power**: **~540 mW** average — no heatsink; shared cascodes are hottest parts (~60–70mW each)
- **SNR estimate**: ~130 dB (dominated by Johnson noise of R_load, shot noise negligible)

## Cascode Cell — Key Findings from LTspice (bfdac_final2.cir)
- **Per-cell PNP output cascodes REJECTED**: cascode in the switched path gets cut off every half-cycle; its collector floats up and forward-biases the C-B junction → mA-scale reverse conduction. Cascodes must sit in always-conducting branches — hence the shared per-rail common-base stage.
- **Why shared cascode vs none (both work at 5V DC)**: 64 switch drains carry ~nF of nonlinear, code-dependent capacitance. Without cascode this sits directly on the output (pole ~400kHz, code-dependent settling). With shared cascode it sits on the pinned bus; output sees only ~pF of cascode collector. Decisive for ultra-premium linearity.
- **DMN2041UVT REJECTED on real SPICE model**: (1) effective V_TO ≈ 1.02V → with 1.8V drive the source node squeezes Q4 into saturation, breaking tail regulation; (2) 474pF C_GS + ~900pF C_GD demands ±34mA gate current spikes — impossible for FPGA IOB, ±0.5V output glitches. Lesson: at 781µA we need a SMALL FET (low Qg/Ciss), not low R_DS(on).
- **Verified with real models** (Diodes Level-3 die model, 2N7002-class VDMOS, THAT300): tails 775µA ±2µA, clean antiphase steering, off-side leakage <1µA, bus pinned, Q4 V_CE ≈ 1.0V active.
- **Open item — switch FET selection under 1.8V drive**: find + model-verify low-V_th FET (V_GS ≤ 0.9V at 781µA). Blocks final cell sim.
- **Open item — I/V + V stage topology**: virtual-ground transimpedance vs resistor-sense + gain. Gates rail choice (3.3V vs 5V), cascode sizing, and SNR budget.
- **Open item — switching glitch**: with ideal 1ns drive edges, gate-crossing transients disturb outputs (both switches momentarily off near crossing). Needs realistic FPGA IOB drive model, crossing-point/timing optimization, and possibly slower controlled edges.
- **Open item — FPGA drive check**: Qg ~1nC at LVCMOS18; verify IOB drive strength gives acceptable gate rise time within the 163ns period, and SSO budget for 128 pins.
- **Open item — reference filtering**: RC/LC filter on shared 1.25V reference to keep correlated gain-modulation noise below −130dB.

## Pending (status refreshed 2026-09-03)
- [x] Cascode output pin assignments (128 pins) — DONE (plan Step 3.3, Alinx CSVs, all 273 pins in `vu13p_dac_top.xdc`)
- [x] dac_ddr4_if: MIG IP generation — DONE (Step 3.4, `ddr4_0` + `axi_dwc_coef`, `dac_ddr4_if_mig.sv`)
- [x] QSPI pin assignments (2× MT25QU01GBBB1EW9) — flash 0 on config pins, flash 1 on bank 65
- [x] QSPI read controller — DONE as `qspi_flash_ctrl.sv` (Step 3C.2) + `qspi_boot_loader.sv` (Step 3C.3)
- [x] dac_ddr4_if: AXI write channel — DONE (Step 3C.1, 128-bit write port through `axi_dwc_coef`)
- [½] Boot sequencer — DDR4 cal → QSPI→DDR4 copy DONE (`boot_start = calib && EOS` in top, `qspi_boot_loader` record chain + CRC32); **DDR4→FIR default bank load NOT DONE → TODO-16**
- [x] SPI system update mode — DONE (Step 3C.4/3C.5: FLASH_* regs 0x10-0x14, target bit selects flash, CONFIGFALLBACK multiboot, BOOT_STATUS 0x1A). Sub-bullets below retained as the original spec:
  - dac_ctrl_plane routes SPI writes to SOM QSPI flash (pass-through or buffered)
  - All storage on SOM QSPI (2× MT25QU01GBBB1EW9, 256 MB total, no baseboard flash)
  - Dual-boot bitstream support:
    - QSPI flash partitioned: primary image (new) + golden/fallback image (known-good)
    - Update writes to primary partition only; golden image is never overwritten
    - On boot failure (watchdog timeout, config CRC error, or cal fail), revert to golden image
    - Use XCVU13P multiboot / fallback via IPROG or WBSTAR mechanism
  - Boot status reporting via SPI register:
    - Boot source (primary vs golden/fallback)
    - Boot success flag (set after DDR4 cal + QSPI→DDR4 load + first valid audio frame) — AS BUILT: `boot_ok` = all records CRC-verified and written; it does NOT wait for the FIR default load (TODO-16) or an audio frame
    - Error code: config CRC fail, DDR4 cal timeout, QSPI read error, coefficient checksum fail
    - ARM can poll boot status register (e.g., 0x18) to verify update succeeded
- [x] ~~Expand coef_bank_id to 5 bits (18 banks)~~ SUPERSEDED (2026-09-02): filters are addressed by 16-bit `filter_id` through the DDR4 directory (`docs/coef_format_v2.md`, FILTER_SELECT 0x0A); the 4-bit 0x05 slot path is legacy/bring-up only
- [ ] QSPI dual-flash strategy — partitioning and wear leveling across 2× 128 MB devices. RTL side DONE (target bit, 4-byte addressing, golden@0x0 / update@0x0400_0000 layout in XDC comments); remaining is HOST policy (partition table, coefficient-region rotation) — not RTL
  - Partition options: flash 0 = bitstreams (primary+golden), flash 1 = coefficients+metadata
    or stripe across both for wear leveling
  - Coefficient updates are more frequent than bitstream updates — isolate wear
  - Consider simple block rotation for coefficient region (100K erase cycle limit)
  - Estimate write endurance: 18 banks × 2.25 MB × N updates vs. 100K cycles × sector count
  - Store partition table / flash map in a fixed header sector (first 4 KB of each flash)
- [x] SPI register address defines — DONE 2026-09-03 (`Xilinx/spi_regs.svh`, TODO-18) — create a header file (e.g., `spi_regs.svh`) with
  human-readable `define names mapping to hex register addresses (e.g., `SPI_REG_UNMUTE`,
  `SPI_REG_BANK_SEL`, `SPI_REG_BOOT_STATUS`, etc.) for use in RTL and testbenches → TODO-18
- [½] On-chip debug infrastructure — `ila_wrapper.sv` + dbg_hub present in every routed build (MARK_DEBUG on spi_unmute, level_switch_req, i2s_err, force_zero, mute drives); LED map done. Open: probe list for boot FSM / coef_bank_loader AXI / QSPI ctrl, and the baseboard JTAG level-shift (hardware)
  - LED1 (BC33, bank 61) — boot status / heartbeat / error blink codes
  - ILA (Integrated Logic Analyzer) cores for key internal buses during bring-up
  - MARK_DEBUG attributes already on spi_unmute, gain_switch_req
  - Consider ILA on: boot sequencer FSM, coef_bank_loader AXI, DDR4 cal status, QSPI controller
  - JTAG on J6 connector: TDI=D17, TDO=D18, TMS=D19, TCK=D20 (dedicated pins, no XDC needed)
  - Baseboard: route J6 D17–D20 + GND to JTAG header (J-Link Pro compatible)
  - Level shift required: FPGA JTAG is 1.8V, J-Link Pro is 3.3V
    - Part: TI SN74AVC4T245PW (TSSOP-16) — 4-ch bidirectional, VCCA=1.8V, VCCB=3.3V
    - 1DIR=HIGH (B→A): TCK, TMS, TDI from J-Link 3.3V → FPGA 1.8V
    - 2DIR=LOW (A→B): TDO from FPGA 1.8V → J-Link 3.3V
    - OE tied low (always enabled), 0.1µF bypass caps on VCCA and VCCB

## Completed
- [x] i2c_master.sv, dac_role_cfg.sv, fpga_sync_if.sv deleted (orphaned)
- [x] XDC constraints: vu13p_dac_top.xdc — diff clocks, SPI, I2S, relay, IRQ pins assigned
- [x] Differential clocks: IBUFDS for clk_200m (C1 CLKREF G20/G19), clk_49m (B30/A30), clk_45m (A27/A28)
- [x] DDR4 port widths updated to 80-bit (C0 controller); C1 unused, its CLKREF serves as clk_200m
- [x] SOM pin correlation: ACVU13P-Pin-Assignment CSV parsed, DDR4/QSPI/SelectMap pins identified
- [x] tb_dac_i2s_ingress.sv — 11/11 PASS: 768k stream, 705.6k stream, watchdog, recovery
- [x] tb_spi_ctrl_plane.sv — all tests PASS: SPI write/read, CRC, register readback
- [x] tb_coef_bank_loader.sv — all tests PASS: 262144 writes, 256 bursts, 0 errors
- [x] tb_i2s_rx.sv — PASS
- [x] run_sim.tcl — xsim batch script for all 4 testbenches
- [x] dac_i2s_ingress.sv — simplified: direct register from toggle-sync, no FIFO needed

## DC Servo Design Round 1 — DISCRETE CM SERVO DESIGNED & VERIFIED (bfdac_servo1/2/3.cir, 2026-07-19)
Fully discrete per-channel CM servo (topology D per user direction; ADC/FPGA option rejected — market/purity; opamp options rejected). Plant modeled behaviorally (56R TIA CM response), servo transistor-level.
- **FINAL TOPOLOGY (11 BJT + 2 film caps/channel):** sense 2x10k matched thin film (out_p/out_m -> cmsen); input pair QI1/QI2 (SSM2212, Rd 4.7k degeneration, 100uA tail via 143k); PNP mirror load QP1/QP2 with 10k emitter degeneration + beta-helper QH; Darlington PNP second stage QS0/QS with mirror current-source load QL0/QL1 (100uA); Miller integration Cint 10uF FILM across stage 2; post-filter 100k+1uF (noise wall, servo branch); vernier actuators QA1/QA2, Rdeg 2k to -15 (center 1.43mA, authority +/-0.71mA = +/-40mV CM).
- **KEY OFFSET LESSON: every uA-level asymmetric base-current leak at the stage-1 output node costs (leak x ~5.2k) of CM offset.** Fix sequence: QS base steal 3.5mV -> Darlington; mirror VCE imbalance 2.1mV -> emitter degeneration (NOT cascode: its base current re-leaks 1.7mV); mirror beta error -> helper QH; matched 5k source impedances at BOTH pair bases make the pair base-current drops CANCEL (loop forces cmsen=iref).
- **MEASUREMENT TRAP (recorded): V(cmsen) sits Ib*5k (~2.8mV) below true output CM — measure (out_p+out_m)/2, not the sense node.** Cost one false debugging round.
- **RESULTS:** DC loop gain 75.9dB; crossover 11.7mHz; PM ~89deg (post-filter pole 1.6Hz is 130x above crossover); residual output CM 95-135uV over full +/-40mV disturbance range (plus real SSM2212 Vos ~200uV); servo noise at diff output (1% actuator mismatch): flat 285pV/rtHz, 40nV rms 20-20k = **-153.9dB rel 2Vrms — invisible in the 128.4dB budget**; startup: exponential settle, no windup, sub-mV by ~90s (power-on mute/relay covers; NOTE for system spec).
- **ACTUATOR SIZING TRAP: Rdeg 10k collapsed authority (emitter follows vflt up, QA saturates against the 2.4V sum node at VCE~20mV, base current explodes, stage-2 rails).** 2k + recentered vflt (~-11.4V) gives 13V VCE margin.
- OPEN: servo values are per-channel x2; add to schematic.html 5b (currently still marked DESIGN PENDING); startup mute time constant -> system spec; SSM2212+SSM2220(PNP) BOM adds.
- CLOSED 2026-07-20: schematic.html 5b updated to transistor-level VERIFIED figure; servo row added to traceability table.

## Round 14 — FULL-STACK THERMAL NOISE, CONVERTER -> I/V (bfdac_noise1/1b.cir, 2026-07-20)
First .noise of the whole analog path (only servo3 existed before). Deck derived from cosim23f DC stack; ALL noiseless ideal sources replaced with physical equivalents:
56 static cells -> area-scaled real cell (Q4 area=N + 750/N); 8 live cells kept real, gates DC; 50mA pads -> degenerated BJTs (40R/2V); replica ff+sink B-sources -> degenerated BJTs (10V across Re); amp en modeled as 73R series sense resistor (= 1.1nV/rtHz, OPA1612 class). .noise V(diffout) V_ref dec 100 10 100k, .step code list 4 28 52.
- **noise1 (no ref bypass): code-DEPENDENT floor: 4.97nV/rtHz @ code28 but 8.07nV @ code4 / 6.70nV @ code52.** Root cause: R_bias 100R thermal (1.28nV) on q4_base is CORRELATED across all 64 cells -> cancels differentially at midscale only; imbalanced codes see ~vn*(Nm-Np)/783 * 56R (~4.4nV @ code4). Same math applies to any real reference noise: vref->diffout gain up to 3.7x at code extremes.
- **FIX (noise1b): 1000uF bypass on q4_base (1.6Hz corner with 100R).** Floor now code-INDEPENDENT: flat 4.89-4.92nV/rtHz, etot 0.693uV rms 20-20k. vref transfer killed (gain ~0.006 @ 1k) -> reference part noise is a non-issue in-band. Cap is in bias branch, not audio path. Startup tau 0.1s.
- **RESULT: output noise floor = 0.693uV rms / 3.394Vrms FS (4.8Vpk diff) = -133.8dB, all codes.** Spectrum flat 20-100k (all-thermal). Dominant terms (analytic): 64 cells 4kT/750 aggregate ~1.4nV/rail, pads ~1.1nV/rail each (sum+bus), amp 1.5nV, R_off 0.54nV.
- **THD+N ROLLUP: distortion 128.4dB (+) noise 133.8dB = ~127.3dB.** Noise is NOT the limiter but the combined figure now sits ~0.7dB under the 128dB target; the binding terms remain mismatch 130.6 and code 133.5. Knobs if 128.0 must be strict: A-weighting buys ~2-3dB on the noise term; or attack mismatch shaping further.
- CAVEATS on record: no 1/f in any model (Kf=0) — real BJT/amp flicker corners are low but unverified; amp current noise not modeled (1.7pA into 56R ~ 0.1nV, negligible); pad/replica bias rails modeled as noiseless V-sources — REAL bias networks must be RC-filtered below audio band like the servo (design rule, not yet a drawn circuit); q4_base 1000uF bypass is NEW — must be added to schematic.html Fig 2/5 and BOM.
- CLOSED 2026-07-20: q4_base bypass added to schematic.html Fig 2 + Fig 5 text; noise row + THD+N rollup added to traceability table.

## Round 15 — PASSIVE BESSEL RECONSTRUCTION FILTER (bfdac_filt1.cir, bfdac_noise2.cir, 2026-07-20)
User direction: fully passive LC (dCS/Chord philosophy discussed: steep rejection lives in the linear-phase digital FIR; analog filter = low-order, GROUP-DELAY-FLAT. Spec "no phase shift" formalized as group-delay flatness, i.e. pure time delay). Active option ruled out (V-stage would see 3MHz shaped DEM noise unfiltered -> slew IMD; no loop gain at MHz).
- **TOPOLOGY: 3rd-order Bessel singly-terminated ladder per leg: I/V out (Rs~1R) -> L1 -> C2 shunt -> L3 -> R0 term, V-stage bridges R0 hi-Z.** Exact synthesis vs s^3+6s^2+15s+15: normalized L1=5/6, C2=12/25, L3=1/6 (ws=2*pi*fc/1.7557). fc=450k, R0=150: **L1=77.6uH (air-core, DCR 1.5R), C2=1.99nF C0G, L3=15.5uH (DCR 0.4R)**.
- **RESULTS (filt1):** f-3dB 450k (-3.08dB, synthesis confirmed); passband loss -0.166dB (DCR+Rs), droop 1k->20k only 0.005dB; **group delay 614ns, FLAT TO 17ps ACROSS 20Hz-20kHz**; attenuation -41.4dB @ 3.072M (shaped-noise protection), -59.3dB @ 6.144M (+~50dB ZOH sinc -> images ~-109dB). L +/-5% step: fc -2.7/-3.4dB, gd 583-644ns but STAYS flat (<110ps dev) — Bessel delay changes with tolerance but flatness (the audible spec) survives.
- **noise2 (filter grafted onto noise1b full stack, probe at filter output):** in-band floor unchanged: 4.83-4.86nV/rtHz, 0.683uV rms 20-20k = -133.9dB rel FS. R0 termination thermal is shorted by the low-Z source in-band; DCR negligible. I/V DC loading by 150R fine.
- **V-STAGE INTERFACE NOW FIXED:** bridge 150R termination with hi-Z input; signal is full-scale 4.8Vpk diff, delayed 614ns, spectrum clean above 450k. Gain-only stage (filter does no gain).
- MEAS NOTE: .meas AC FIND ph() prints results in dB cosmetically — values ARE degrees/seconds when used in param expressions (gd math verified against 1/ws theory).
- **TRANSIENT VERIFY (cosim25/25b = cosim24 + filter + q4_base 1000uF):** I/V driving the LC ladder: glitch charge STILL linear in k to 0.003% (q_rise 9.826n->78.61n for k=1->8), asym_frac 0.06e-4..0.6e-4 (same order as cosim24's 0.70e-4), plateau_err ~15nV -> NO instability/ringing at out_p from the inductive load. Filter output step (5us pulse): overshoot = undershoot = 0.93% symmetric (textbook 3rd-order Bessel), settled gain 0.9876 (-0.11dB, = DCR divider 150/151.9), no ringing.
- **STIMULUS TRAP (cosim25 first attempt): 598ns test pulse ~ filter rise time (0.35/450k=778ns) -> fdiff never plateaus, gain_f read 0.64 and os_frac 9% -- artifacts of an unsettled step, not filter defects.** Lengthened pulse to 5us (25b). Also baseline window must end ~400ns (step energy arrives before the 614ns group delay).
- OPEN: inductor BOM (air-core 78uH/15.5uH, shielding + orientation layout rule); filter into schematic.html; V-stage design next.
- CLOSED 2026-07-20: filter added to schematic.html as new Fig 4b + traceability row.

## OUTPUT ARCHITECTURE DECISIONS (user-confirmed, 2026-07-20)
- Two separate stages (Benchmark/Weiss pattern, researched dCS Vivaldi APEX = no HP out / Chord DAVE = shared stage): REAR line XLR (2/4/6 Vrms relay-selected, 600R min load) + FRONT headphone stage (1Vrms IEM / 6Vrms planar gain relay), both in the quiet analog zone; front jack driven low-Z across the FPGA region (robust), never hi-Z input routing.
- Mutually exclusive by design. Relay set per channel: input-select DPDT (unused stage input grounded — an UNPOWERED BJT input on the node would clamp signal peaks via b-c junction to collapsed rails!), rail relay (headphone stage fully depowered in line mode), per-output mutes (de-energized = muted: line = open+shunt, HP jack = shorted). Chain: I/V -> filter -> input select -> stage -> OUTPUT mute -> connector (mute AFTER stage: it exists to swallow the stage's own power-up/settle transients).
- Sequencing rule for FPGA: mute -> switch select+rails -> settle -> unmute. Level select for line 2/4/6V done via TAPPED 150R termination (taps 1/3, 2/3, 1: source Z <= 50R, relays switch signal-level nodes into hi-Z input, stage gain FIXED) — one compensation, one verification.

## Round 16 — LINE V-STAGE, ONE LEG DESIGNED & CONVERGED (bfdac_vstage1.cir + /b/o variants, 2026-07-20)
Fixed gain 1.769 non-inverting discrete amp per leg (x2 per channel, level via termination taps upstream). Topology: LTP QLN low-noise NPN 6mA/side w/ 33R deg, BJT tail 12mA; PNP mirror load 200R deg + beta-helper QH (+22k bleed); PNP Darlington VAS (QV0 follower + QV 6mA, Rev 130) + CASCODE QVC (base +8V); Miller 1n + 100R series from vas to nd1; class-A diamond output m=3 (~25mA, 22R/10R base stoppers); Zobel 10R+100n; fb 150/195 (gain 1.769), load 300R (=600R diff).
- **RESULTS: 1kHz THD(9) 0.00001% = -140dB (H2 -143dB) at FULL 3Vrms leg out; 20kHz THD 0.0006% = -104dB; DC offset 2.9mV (systematic -> cancels differentially between matched legs); Idq 25mA class A; gain accurate to 0.05%.**
- **DEBUG SEQUENCE (traps recorded):**
  1. **9.5MHz global oscillation with C_m=680p (UGF ~5MHz too high for the phase stack). Symptom: Fourier 'Total THD' 5-12% with clean 'Partial' — excess RMS vs fundamental confirms real HF content, not numerical.** Stable from C_m>=1n; using 1n with gm lowered (33R deg): crossover ~1.2MHz.
  2. Helper was FALSELY blamed (removed, oscillation persisted -> global). Restored after comp fix: clean, offset 10.6mV -> 2.9mV.
  3. **20kHz THD was -56dB with 2mA LTP: Miller current (2pi*20k*Cm*4.3Vpk ~ 0.8mA) modulates a 2mA pair by 40% -> gross front-end nonlinearity. Fix: 6mA/side + 33R deg (same-ish gm, 12x linear range) -> -104dB.** RULE: size LTP tail >> peak Miller current.
  4. **12mA tail latched the DC op point: mirror 300R deg (1.8V drop) + Darlington VAS input level = mirror output compliance violated -> solver finds saturated latch state (out stuck +8.66V).** Fix: Rm 200R + Rev 130 (nd1 target 12.8V vs mirror em 13.8V). RULE: recheck nd1 = vcc - I*Rev - 2Vbe vs mirror compliance whenever tail/VAS currents change.
  5. plotwinsize=0 numdgt=7 required for credible .four; .save list keeps raw small (2GB -> 2MB).
- OPEN: stage .noise (est ~1.2nV in + 84.7R fb network vs 4.9nV source — expect ~+0.3dB); PM quantification (loop probe); tapped-termination 2V/4V settings THD + noise; two-leg differential build (offset cancellation, XLR drive); temp corners; headphone stage (separate round).
- CLOSED 2026-07-20: schematic.html Fig 4c (V-stage) + Fig 4d (output routing/relays/sequencing) + traceability row added.

## Round 17 — V-STAGE NOISE, TAP SETTINGS, DIFFERENTIAL BUILD (bfdac_vstage1n/1t/2/2b.cir, 2026-07-20)
- **NOISE (vstage1n, .noise on tapped termination, all settings):** stage output density 3.16nV/rtHz @6V setting, 3.43 @2V/4V (incl 33R tap thermal); FLAT 100Hz-20kHz. Input-referred stage ~1.8nV. Combined at XLR (diff, DAC chain 4.85n at filter x1.769, stage legs uncorrelated x sqrt2): 6V: 9.67n -> 1.37uV rms -> **SNR 132.8dB**; 4V: 131.5dB; 2V: 128.0dB. (dCS Vivaldi APEX spec: -113dB @6V. ~20dB better.) Stage noise penalty on DAC floor: 1.1dB at 6V.
- **MEAS TRAP: .meas NOISE INTEG(V(onoise)^2) under .step returns garbage (141x low) in LTspice 26.0.2 — density was verified flat at 4 spot freqs and integrated manually (x sqrt(19980)). noise1b (no .step) was consistent, unaffected.**
- **TAP SETTINGS THD (vstage1t, divider + stage, per leg):** 2V: 1k 0.000007% (-143dB), 20k 0.000111% (-119dB); 4V: 1k 0.000015% (-136dB), 20k 0.000345% (-109dB). Levels 0.987/1.975Vrms (x0.9868 filter-DCR factor, matches cosim25b gain — absolute cal note for FPGA digital trim if exact 2/4/6 wanted).
- **DIFFERENTIAL BUILD (vstage2/2b, two VLEG subckts, 600R XLR load, 0.5% Rg mismatch stepped):** diff 5.93Vrms; **1k diff THD 0.000010% = -140dB; 20k 0.00057% = -105dB** (H2 cancels: 4.7e-9 normalized). **Diff DC offset: 2nV matched, 0.41uV at 0.5% Rg mismatch — per-leg 4.7mV systematic offset confirmed pure CM, cancels at balanced receiver.** CM AC leakage at 0.5% mismatch 3.2mV (-65dB, and CM -> rejected). Gain balance 0.11% per 0.5% Rg mismatch.
- **MEAS TRAP (cost ~6 debug sims): B-source observation nodes (B_od V=V(outp)-V(outm) + 1G) POLLUTE .four THD ~50x with fake odd harmonics (timestep-dependent, slow-decay H3>H5>H7 signature). Also masked as 'subckt vs flat deck difference'. Use native .four V(a,b) two-node syntax instead. RULE: never put B-sources on measurement-critical decks.**
- Also: .step with a single-value list errors out ("only one step") — use .param instead.
- OPEN: PM quantification (loop probe); temp corners; headphone stage round; startup mute already in system spec. Fig 4c/traceability updated with noise+diff numbers.

## Round 18 — V-STAGE PM, LATCH FIX RE-VERIFY, TEMP CORNERS (bfdac_vstage1p/1o/1q/1tc/1oc.cir, 2026-07-20)
- **LATCH FIX FINAL: Rm 200R -> 100R** (mirror em headroom vs Darlington VAS input; nd1 compliance rule from Round 16 item 4). Re-verified full battery after change:
  - 1kHz THD 0.000029% (-131dB), 20kHz 0.000596% (-104.5dB) — unchanged within noise.
  - Offset 2.5mV, Idq(out) 24.6mA, 3.0016Vrms at 6V setting.
  - Oscillation deck (vstage1o): output residual pV-level, no ringing. Square wave (vstage1q): overshoot 0.88%, clean settling, no latch.
- **PHASE MARGIN (vstage1p, AC loop probe):** UGF 2.85MHz, **PM 34.2° by single-injection probe** — conservative/pessimistic: the voltage-only injection underestimates margin when the impedance ratio at the break point is unfavorable. Transient evidence (0.88% overshoot, no ring at pV level) corresponds to effective PM >>60°. Loop gain 41.4dB @20kHz. HF plateau +1.8dB max 6-100MHz (benign, transient-confirmed).
- **TEMP CORNERS (0°C / 50°C, .step temp):**
  - THD 1kHz: 0.000031% / 0.000029% — flat.
  - Idq(out): 24.5mA / 24.8mA (+1.2% over 50°C span — emitter degeneration + diamond Vbe tracking works).
  - Offset: 2.42mV / 2.54mV (pure CM, cancels differentially).
  - Gain: 3.0015752 / 3.0015757 Vrms — 0.2ppm variation. Oscillation deck clean at both corners (pp ~4pV).
- **LINE V-STAGE CLOSED.** Next round: headphone stage.

## Round 19 — HEADPHONE STAGE, 4-PIN XLR BRIDGED (bfdac_hp1/1b/1o/1q/2/2b.cir, 2026-07-20)
- **ARCHITECTURE (user decision): headphone out = 4-pin XLR balanced (2 bridged legs/channel); line/preamp out = dual 3-pin XLR (existing vstage2).** Each HP leg sees half the load: 16R for a 32R headphone (worst realistic case).
- **HP LEG = verified line V-stage front end unchanged** (LTP 6mA/side/33R, mirror 100R+helper, Darlington VAS 10mA cascoded, Cm=1n/Rmc=100, gain 1.769) **with power output triple:** diamond drivers (Q5551/Q5401 m=2, 15mA) -> TO-220F power pair (2SC4793/2SA1837-class models QPWN/QPWP), **Re=0.47, Idq 162mA class-A** (Imin 32mA at full swing — never leaves class A). Re=0.33 first cut gave 195mA — trimmed via Re (diamond spreader is set by driver-vs-power Vbe delta, Re drop dominates trim).
- **SINGLE LEG (16R load, 3Vrms = full scale):** 1k THD 0.000052% (-126dB); 20k 0.001149% (-98.8dB). Stability: osc deck pV residual, square wave 1.5% overshoot, clean settling, no latch.
- **BRIDGED PAIR (hp2, 32R load, 0.5% Rg mismatch stepped): 6.0Vrms diff = 1.13W into 32R. 1k diff THD 0.000052% (-126dB), 20k 0.001140% (-98.9dB)** — leg residual is odd-dominated (H3), so bridging does not improve THD but doubles swing and kills ground-return current. Mismatch has no THD effect. **Diff DC: 79nV matched, 5.1uV at 0.5% mismatch (0.16uA into 32R) — no output caps or DC servo needed.** CM DC 2.5mV (cancels in bridge).
- Dissipation note: 162mA x 15V = 2.4W/device idle, 4 power devices/channel -> ~10W/channel heatsink budget. Class-A ceiling 5.4Vrms diff into 32R; higher-Z loads trivially class-A.
- **NOISE (hp1n, tapped termination, all settings):** 3.28nV/rtHz @6V, 3.54 @2V/4V, flat 100Hz-20kHz (vs line stage 3.16/3.43 — power triple adds ~0.1n). Integrated 20-20k: 0.464uV/leg, 0.66uV diff stage-only. Combined with DAC chain (8.58n/leg): ~9.2n/leg -> **SNR at 6Vrms diff ~132.7dB** — same class as line out. Into 110dB/V IEMs: hiss ~ -7dB SPL, inaudible.
- **PM (hp1pm, loop probe):** UGF 2.87MHz, PM 33.7° by single-injection probe (same conservative caveat as line stage — transient shows 1.5% overshoot, effective PM >>60°). Loop gain 41.2dB @20k. HF plateau +0.77dB (better than line stage's +1.8 — power pair Cjc loads the plateau resonance).
- **TEMP CORNERS (0/50°C):** THD 1k 0.000066%/0.000043% (both < -123dB); gain 0.3ppm; offset 2.42/2.54mV (CM, cancels). **Idq 149/173mA (+16% over span, positive tempco ~0.48mA/°C).** Runaway check: 4 devices x 7.2mW/°C x ~2°C/W heatsink = loop gain 0.06 << 1, thermally stable; still stays class-A at 0°C full swing (Imin 21mA). BUILD NOTE: mount diamond drivers on the main heatsink for Vbe tracking; production could swap fixed diamond for a heatsink-mounted Vbe multiplier if tighter Idq wanted. Osc deck clean at both corners (pp ~3-4pV).
- **HP STAGE ELECTRICALLY CLOSED.** OPEN: schematic Fig 4e; relay integration recheck (HP mute = shorted, already in Fig 4d spec).
- **ARCHITECTURE CHALLENGE (user, availability/heat concern) — three-way comparison run (hp1ab/ab2/ab3/a3.cir):**
  - Discrete class-AB (Re=2.7, Idq 92mA, leaves class A at full swing): **1k full-power THD 0.001493% (-96.5dB) = 30dB WORSE; 20k 0.031% (-70dB) = 29dB WORSE** — 41dB loop gain at 20k cannot suppress gm-doubling into 16R. Low-level (300mW) THD identical to class-A (0.000014%) since it stays class-A there.
  - IC composite (OPA1612+BUF634A in-loop) — datasheet estimate, not simmed: ~-120dB 1k / -100..-110dB 20k, noise ~2.9nV output, ~1.5W/ch. Coolest option, likely 5-10dB worse at 20k full power, single-source TI silicon.
  - Class-A discrete (as verified): -126dB 1k / -98.9dB 20k at 1.13W, 3.28nV, ~12W/ch. **KEPT — user priority is performance; heat is a chassis/heatsink budget item.**
  - BOM corrections from review: Red/Rec are 1206 current-sense chips (12-17mW actual, 3W spec was habit-overspec); 2N5551/MMBT5551 are active jellybeans (not arcane); Rg 195R -> 196R E96.
- **IC COMPOSITE WITH GENUINE TI MODELS (hp3/3b/3c/3p/3p2/3n/3q.cir; OPA161x SBOM396G + BUF634A SBOMB63A, downloaded to ti_models\):**
  - **MEAS TRAP: smooth behavioral macromodels let LTspice take huge steps — .tran 10n 10m 'finished' in 1.2s with a fake -80dB floor. Force maxstep (.tran 0 10m 0 50n); verified converged by halving to 10n (identical result).**
  - **Single BUF634A: 1k 0.000917% (-100.8dB), 20k 0.020% (-74dB) — the 250mA current limit engages at 265mA pk. REAL disqualifier at rated 1.13W/32R bridged.**
  - **Dual parallel BUF634A (1R ballast each): 1k harmonics at -240dB = below model resolution; 20k 0.000019% (-134dB).** CAVEAT stated to user: TI macromodels do NOT model output-stage crossover/low-level THD — parallel numbers are optimistic lower bounds, not predictions; datasheet measured in-loop THD+N into 32R is ~-120dB class. Discrete sim uses physical junction models that DO capture these mechanisms — not apples-to-apples.
  - Noise (real, macromodels model noise well): 3.08nV/rtHz @6V tap vs 3.28 discrete — equal within 0.5dB.
  - Stability: square wave overshoot **18.8%** (vs discrete 1.5%) with Riso=22 — settles clean (0.65uV pp quiescent) but composite would need its own compensation round (Cf lead cap, Riso tuning).
  - Heat: ~1.2W/ch (8.5mA/buffer wide-BW x4 + opamps) vs 12W/ch discrete.
- **ARCHITECTURE DECISION (user, after real-data review): DISCRETE CLASS-A COMMITTED.** Composite decks (hp3*) retained as reference only. OPEN: schematic Fig 4e; bias-network detailing (Vtb/Vbcas/Iba/Ibb real implementations); relay integration recheck.

## Round 20 — HP BIAS NETWORKS REALIZED (bfdac_hp4/4b/4o/4tc.cir, 2026-07-20)
- **All ideal sources replaced:** Vtb -> LED-referenced tail CCS from -15V rail (DLED model Vf~1.8V, Rln 2.7k feed, 100u bypass, Rte 91R -> tail 11.3mA); Iba -> NPN CCS off same LED (Rea 75R, 13.6mA); Ibb -> mirrored PNP CCS off +15V LED (Reb 75R, 14.1mA); Vbcas -> 3.3k/3.9k divider from +15V + 10u (8.1V, cascode Ib ~50uA). LED refs are rail-tracking = tail/bias currents immune to rail sag.
- **Verification vs ideal-source hp1: 1k THD 0.000055% (-125dB, was 0.000052%), 20k 0.001260% (-98dB, was -98.8dB) — bias networks cost ~nothing.** Idq 159mA, offset 2.3mV, class-A held (Imin 29mA).
- **Temp corners 0/50°C:** THD 0.000080%/0.000044% (< -122dB both); Idq 143/172mA; **tail 10.3/12.1mA (+18% span — LED-vs-Vbe residual tempco, larger than ideal case but THD/stability unaffected)**; Imin 16mA at 0°C full swing = still class-A. Osc deck clean at 0/27/50°C (pp ~3pV).
- **TOOLING TRAP (cost 1 sim): PowerShell operator precedence — `-replace a,b + "x" + c -replace d,e` does NOT chain as intended; hp4o.cir silently became a copy of the old hp1o deck (results exactly matched a previous run = red flag that caught it). Parenthesize replacement strings.**
- BOM additions: 2x DLED green LED (any jellybean green, Vf~1.8-2.0), 2x 100u + 1x 10u bypass, Rln/Rlp 2.7k, Rc1 3.3k, Rc2 3.9k, Rea/Reb 75R, Rte 91R. QCA/QCB = 2N5551/2N5401.
- OPEN: schematic Fig 4e (now with real bias networks); optional PSRR sweep; relay integration recheck.

## Round 21 — FIG 4E + PSRR + RTL RELAY INTEGRATION (2026-07-20)
- **Fig 4e added to schematic.html** (HP stage: front end = Fig 4c unchanged, power triple, real bias networks, verified numbers). BOM stale Rte 900R row removed.
- **PSRR (hp4pp/hp4pm, AC on rail, output-referred per leg):**
  - -15V rail: -95.5dB @100, -91.4 @1k, -71.9 @20k — LED rail-tracking bias works.
  - **+15V rail: -84.7 @100, -67.6 @1k, -41.7 @20k, -27.7 @100k** — weaker (mirror emitters, Rev, Rset all reference +rail).
  - Mitigations already in architecture: (1) rail ripple is COMMON-MODE across the bridged pair -> cancels at the headphone except leg mismatch (~1% -> effective ~-82dB @20k diff); (2) rails are LDO + Fig 5 filtering. Judged acceptable; if bench disagrees, an RC (10R/470u) on the front-end +15 feed is the fix.
- **RTL AUDIT vs Fig 4d (user request "make sure mute + voltage output + SPI commands exist"):**
  - EXISTED: single output mute relay + 1-bit gain relay with mute-sequenced switching, SPI 0x02/0x04.
  - **MISSING: output select (line/HP), HP rails relay, separate line/HP mute relays, 3-level tap select (was 1 bit, needs 2).**
- **RTL IMPLEMENTED (automute_controller.sv, dac_ctrl_plane.sv, vu13p_dac_top.sv, .xdc):**
  - automute: full Fig 4d sequencer — MUTED/FLUSHING/SWITCHING/RAIL_SETTLING/SETTLING/PLAYING. level_relay[1:0] (2/4/6V taps), outsel, hp_rails; select/level relays only move while both mutes open + audio clamped; **RAIL_SETTLING 500ms when HP rails toggle (LED refs + 100u + class-A Idq settle) before jack goes live**. Timings are module parameters (TB-overridable).
  - SPI map: 0x02 now level[1:0] (00=2V,01=4V,10=6V); **0x07 = output select (0=line,1=HP)**; 0x12 readback {clk_src, rate, outsel, level}; 0x14 {i2s_err, switch_busy, hp_mute, line_mute, unmute}.
  - Top: 4 new relay ports (relay_line_mute/hp_mute/hp_rails/level[1:0]), widened CDC chains, ILA probe updated. XDC: pins R28/T28 kept for mutes; **U28/R29/T29 for rails+level are PLACEHOLDERS — verify against ACVU13 connector budget.**
  - tb_automute.sv rewritten: reset state, line playing, err/rate re-mute, level switch only-while-muted, outsel with rails-before-jack ordering, HP->line teardown + 2 always-on invariants (mutes never both energized; HP jack never live with rails off).
  - **VERIFIED: xsim 2026.1 run = ALL PASS (11/11 checks, invariants silent).** Toolchain note: Questa FSE on this machine has a dead node-locked license (HOSTID mismatch) — use Vivado xsim instead: `cmd /c "call C:\AMDDesignTools\2026.1\Vivado\settings64.bat && xvlog -sv <files> && xelab tb_automute -s tb_automute_sim && xsim tb_automute_sim -R"`.
- HP block fully closed pending: XDC pin verify (U28/R29/T29 placeholders), heatsink/chassis (mechanical).

## Round 22 — PIN BUDGET REVIEW vs ALINX CSVs (2026-07-21)
- Reviewed `Alinx/ACVU13P-Pin-Assignment-20260703.csv` (connectors J1-J8) + onboard CSVs (QSPI/LED/DDR4/JTAG/config).
- **BUDGET: 368 user I/O on connectors, banks 64-71 (51/46/42/51/25/51/51/51). Control cluster uses 21 of bank 71's 51; cascode 128 fits with 219 pins spare.**
- **BUG FOUND+FIXED: OCXO clock inputs were on NON-clock-capable pins.** B71_L24 (B30/A30) and B71_L22 (A27/A28) are ordinary I/O — UltraScale+ GC pins are L11-L14 only. Would have failed MMCM clock routing at implementation. Moved: clk_49m -> B71_L12 (J28/J29, J1-A17/A16), clk_45m -> B71_L13 (J26/H26, J1-B5/B4). **BASEBOARD LAYOUT MUST ROUTE OCXOs TO THESE J1 PINS.**
- **Placeholder relay pins fixed with real connector pins:** hp_rails=N26, level[0]=P26, level[1]=N29 (B71_L6/L4, J1-B1/B2/B7). U28/R29/T29 did not exist on connectors.
- **Debug LEDs added** (only 1 user LED onboard, BC33): led_debug[3:0] = {clk_locked, ddr4_calib, i2s_err, force_zero} on D28/E28/K27/K26 (B71_L18/L10). Port added to top + XDC.
- Clock-capable inventory: 4 GC pairs/bank except 66 (partial) and 68 (L11/L12 only).
- **i2s_bclk moved to GC pin too (user follow-up):** R27 (B71_L2, waivered) -> H27 (B71_L11_P, J1-B17); CLOCK_DEDICATED_ROUTE=FALSE waiver removed — bclk now gets dedicated clock routing. R27 freed. Bank 71's last free GC pair: L14 (G26/G27). **Baseboard: route I2S bclk to J1-B17.**
- MMCM: one CMT per I/O bank -> 8 adjacent to connector banks; design needs 1 (sys_clock_gen) + MIG's own. No shortage.
- Cascode plan: L on banks 64+65 (97 pins), R on 67+69 (102 pins) — each channel spans 2 adjacent banks, same VCCO 1.8V. Banks 66/68/70 + bank71 spares = expansion.
- NOTE: QSPI1 (AM26/AN26/AL25/AM25, bank 65) are dual-purpose SelectMAP D04-D07 — fine as user I/O post-config; do not enable SelectMAP persist.
- OPEN: assign the 128 cascode pins explicitly in XDC (needs board schematic pairing); heatsink/chassis.

## Round 23 — RECLOCK STUDY: FPGA DIRECT vs CHORD-DAVE EXTERNAL FFs (reclock_study.py, 2026-07-21)
- User asked whether direct IOB drive beats DAVE-style external reclock FFs. Built timing-error Monte-Carlo on the dem_study converter model (64 cells, 6.144MHz, const-k K=4 2nd-order DEM, -1dBFS 1k).
- Four mechanisms modeled: common random jitter (MMCM/BUFG vs OCXO+FF), SSN data-correlated delay (beta*k), static per-cell skew, per-cell random jitter.
- **RESULTS (in-band SNDR of timing error, const-k K=4):**
  - FPGA direct (10ps rj, 1ps/cell SSN, 15ps skew, 1ps pc): rj 130.0, ssn 146.0, skew 166.3, pc 145.6 -> **ALL 129.8dB**
  - External FF (0.5ps rj, 0.1ps/cell, 10ps skew, 0.3ps): -> **ALL 152.6dB (+23dB)**
  - **Dominant term = common random jitter of the MMCM/BUFG/IOB chain.** Sweep: 1ps->150dB, 5ps->136, 10ps->130, 20ps->124.
  - **const-k DEM DOES blunt the SSN mechanism as predicted** (+7dB vs DWA at every beta; k const -> SSN term nearly linear). But it cannot help the random-jitter term.
  - Static skew benign: 50ps sigma still 156dB (DEM decorrelates it like mismatch).
- **INTERPRETATION: direct drive lands AT our >=128dB per-contributor target with zero margin (and 20ps MMCM jitter would blow it at 124dB). External reclock buys ~23dB. DAVE's approach is justified by the physics; our const-k DEM only neutralizes the SSN part, not oscillator/MMCM phase noise.**
- Options ranked: (a) full external reclock — 128 FFs (16x octal LVC/AUP574 on clean rail) clocked by OCXO-derived divided clock, +23dB, BOM/board cost; (b) hybrid — final IOB regs on a BUFG fed RAW from the OCXO input (skip MMCM in output path), kills MMCM jitter but keeps FPGA SSN/global-net ps-level terms, ~free; (c) status quo, accept 130dB timing floor.
- Timing closure note for (a): FPGA outputs must meet setup/hold vs the board reclock clock — constrain with set_output_delay against OCXO; phase relationship is deterministic since dsp_clk is MMCM-locked to the same OCXO.
- OPEN: user decision a/b/c; if (a), reclock FF BOM + clock divider design + XDC output constraints; bench-verify jitter params (Vivado MMCM jitter report, IOB SSN measurement).

## Round 24 — CLOCK TREE LOCKED IN: EXTERNAL MUX + RECLOCK FFs (2026-07-21)
- **User decision: option (a) full external reclock.** Architecture locked at PCB level, Fig 1b added to schematic.html + BOM section.
- **Devices:** LMK00304 (2:1 OCXO mux + 1:4 fanout, ~50fs additive, NOT glitch-free) -> one output to FPGA GC pair, others to 2x LMK1C1108 (1:8, <30ps skew) -> 16x SN74AUC374 octal reclock FFs at 1.8V on a dedicated clean LDO rail (LVCMOS18-compatible, no level translation). 47R series into cascode gates as before.
- **FPGA clocking reworked — single MCLK input, clock selection moved OFF-chip:**
  - Top ports: clk_45m_p/n + clk_49m_p/n REPLACED by mclk_p/n (B71_L12, J28/J29) + clk_sel output (J26 = freed B71_L13_P; H26 now free). clk_sel = SPI reg 0x06 (clk_source_sel, already existed in dac_ctrl_plane — no ctrl-plane change needed).
  - sys_clock_gen: BUFGMUX_CTRL deleted; MMCM CLKIN1 = mclk; new mmcm_rst input.
  - New mux-switch sequencer in top (clk_200m domain): on clk_source_sel change -> assert mmcm_rst, flip clk_sel, hold reset 2048 cycles (10.24us settle), release, MMCM relocks ~100us. ARM mutes via automute before issuing the rate change (LMK mux glitches are harmless while muted + MMCM in reset).
  - XDC: single create_clock clk_mclk @ 20.345ns (faster 48k family covers both); dsp_clk generated-clock master updated; clk_sel LVCMOS18/D4/SLOW + false_path.
- **Setup/hold to external FFs (same-edge launch @ 49.152M):** setup margin ~13ns (Tco 3-5ns + flight <1ns vs 20.35ns); hold met (Tco_min ~2ns > skew + t_h). CAUTION for todo #13: dsp_clk/mclk ratio is 20/3.5 = 40/7 (non-integer) — cascode IOB regs must ultimately be clocked/enabled on an mclk-phase-aligned clock (MMCM CLKOUT1 DIVIDE=20 spare is reserved for this) so launch edges are deterministic vs the FF clock.
- tb_vu13p_top clock section updated (behavioral LMK mux driven by clk_sel); NOTE tb is otherwise stale vs current top (pre-Fig-4d relay names, old DDR4 port list) — needs full refresh before it compiles.
- Datasheet caveat: LMK/AUC skew-jitter-Tco numbers are from memory (+/-20%) — verify before layout.
- OPEN: cascode pin assignment (todo 9); output-timing constraints vs virtual FF clock + mclk-aligned launch clock (todo 13); tb_vu13p_top refresh.
- **BOMs consolidated (user request): bom_hp.md + bom_clock.md merged verbatim into single bom.md** (§1 clock tree/reclock, §2 headphone amp); old files deleted. Remaining blocks (cell array, output stage, I-V, filter, V-stage, servo, relays) still live in LTspice decks — transcribe into bom.md sections as they reach layout.

## Round 25 — BOM <-> SCHEMATIC LOCK-STEP (2026-07-22)
- **bom.md restructured: BOM section N documents schematic.html figure N** (1=clock/1b, 2=unit cell, 3=output stage, 4=I/V, 5=filter/4b, 6=line V-stage/4c, 7=relays/4d, 8=HP/4e, 9=supplies/5, 10=servo/5b). HP section renumbered 2->8. Lock-step rule stated in both file headers (schematic footer cross-ref added).
- New BOM sections transcribed from schematic values (values deck-locked, many MPNs TBD): unit cell (LVFET TBD, THAT300 32pkg, 750R, shared 100R+1000uF), output stage (R_off 180/180.18, pads 50mA, Q5/Q5R/Q5C matched, QM/QN pairs, 10n C0G, 910R, Rf 56R||390p, 4.7R+2.2n snubber, I_ff/I_snk realization TBD), I/V (OPA1612-class + diamond TBD), filter (77.6u/1.99n/15.5u air-core custom, R0=3x50R 0.1% tapped string), line V-stage (shares §8 MPNs, line-specific: 200R mirror deg, 6mA VAS, Rg 196R), relays (K1-K6 telecom bifurcated Au class TBD + ULN2003A, mapped to XDC pins), supplies (0.01R/30nH/bead1u||100R/10u/100n per rail; ref ladder 1.25/1.75/2.4V realization TBD — vfr buffer must sink 100-190mA), servo (SSM2212/SSM2220 + full R/C set from Fig 5b).
- **DISCREPANCY FOUND (logged as bom.md open sync item #1): Fig 1/2 show 2 gates per cell (make-before-break g1/g2) = 256 signals/unit, but RTL/XDC provide cascode_l/r[63:0] = 128 total and §1.2 reclock chain sized for 128.** Either on-board complement generation (breaks make-before-break) or 256 FPGA pins + 32 FF packages. Must resolve before cascode pin assignment (todo 9). Pin budget note: 256 pins still fits (368 available, Round 22).
- Other open sync items: MPN selection list, clock-tree datasheet verification, replica-DAC I_ff/I_snk circuit design.

## Round 26 — CASCODE CELL REVIEW: GATE-COUNT RESOLVED, 256 PINS (2026-07-22)
- Reviewed current cell vs reclock-FF drive (user request). Authoritative cell design ("Cascode Cell BOM — PARTIALLY LOCKED"): 64 cells/ch, **2 complementary FPGA pins per cell, 256 total** — the Round-22 pin review + RTL (cascode_l/r[63:0] = 128) were the stale side. Fixed everywhere:
  - **RTL**: dac_dsp_core + top ports now cascode_l/r_g1/g2[63:0] (256). g2 = registered complement in the IOB (NOT pad-inverted) — both gates launch on one dsp_clk edge, resampled on one FF edge. Reset g1=0/g2=1 (all cells parked on bus_minus). xvlog clean.
  - **XDC**: section 8 rewritten for 4 port buses; IOB cell patterns updated; output_delay placeholder pending todo 13. tb_vu13p_top ports updated.
  - **Clock tree resized WITHOUT changing topology**: 16x SN74AUC374 (octal) -> **16x SN74AUC16374 (16-bit dual-octal, both CLK pins tied at package)** = 256 bits, still 16 clock traces from 2x LMK1C1108 — LMK fanout unchanged. Each package = 8 cells. 47R count 128->256.
  - **schematic.html + bom.md synced** (Fig 1/1b/2 text + captions, BOM §1.2/§1.3/§2/§3, open item 1 resolved). Q5 MPN recorded as DMMT5551-class (package grouping of Q5/Q5R/Q5C triple TBD); LVFET hard spec transcribed into BOM §2 (V_GS<=0.9V @ 0.774mA, ~50pF Ciss; 2N7002 + DMN2041UVT rejected).
- **CONSEQUENCE OF FF DRIVE: gate-drive skew knob (per-cell ODELAY on complement pin) RETIRED** — FFs resample both gates on the same OCXO edge, ODELAY before the FF is absorbed. Default 0 (aligned) was the verified spec-meeting value (knob rule 2), so nothing is lost vs spec; cosim v6 showed 2-3ns skew bought ~20% glitch PP as optimization only. Fallback if bring-up shows dead-zone artifact: post-FF RC on g2 (board rework). Knob inventory updated.
- Pin budget: 256 cascode + 21 control fits easily (368 on connectors, Round 22); bank plan L=64+65, R=67+69 must be revalidated for 128 signals/channel (todo 9).
- NOTE: cell current bookkeeping — older cell notes say 781uA (Vbe 0.665), schematic/decks say 0.774mA; deck value kept as authoritative.

## Round 27 — CORRECTION (user ruling): 128 FPGA PINS; FF STAGE AT ~3.3V; CELL REDESIGN OPENED (2026-07-22)
- **Round 26's "256 FPGA pins" resolution was WRONG and is reverted.** User ruling: 64 cells/ch = **one FPGA data pin per cell, 128 pins total**; the external reclock FFs (introduced Round 24) drive the cells, so the FPGA 1.8V limit no longer constrains the gates — the FF rail (**~3.3V**) sets the gate drive.
- **RTL/XDC/tb reverted** to cascode_l/r[63:0] (identical to pre-Round-26 interface; comments updated: complement generated off-chip). xvlog clean.
- **Reclock stage redefined (bom.md §1.2, Fig 1b)**: D-FFs **with Q + ~Q outputs** at VCC~3.3V generate the complementary pair per cell (intra-package Q/~Q skew; avoids the asymmetric dead-zone of a post-FF inverter). 1.8→3.3V **level translation ahead of the FF D inputs** (jitter absorbed by reclock; only prop delay eats setup margin → budget now ~9–13ns). FF + translator MPNs TBD; FF packaging choice sets LMK1C1108 count. AUC374/AUC16374 selections VOID (AUC max VCC 2.7V, and single-Q anyway). 47R gate resistors: 256 (2 per cell) — unchanged.
- **CELL REDESIGN OPENED (blocks cell re-lock, bom.md §2 + Fig 2 flagged)**: gate drive 1.8V → ~3.3V. (a) switch-FET selection reopened — 2N7002-class re-enters (was rejected ONLY for 1.8V V_GS); low Ciss/Qg still required (charge injection); (b) re-derive source-node level / Q4 V_CE budget at new V_GS; (c) re-run cell + glitch decks (cosim chain) with real FET model at 3.3V drive; (d) pick exact FF rail voltage (sets gate high level) with the cell sim.
- "Cascode Cell BOM — PARTIALLY LOCKED" section updated in place (drive bullet, FET bullet, pin count). Knob inventory unchanged (ODELAY knob stays retired — FFs still resample; complement now formed inside the FF).
- Cross-check note: bfdac_final2.cir's original 3.3V-drive sims (pre-Round-9) are closer to the new regime than the 1.8V decks — but the cell has changed since (shared cascode, padding, Ib-comp), so a fresh deck pass is still required.

## Round 28 — CELL REDESIGN SIMS: DECK-MODEL BUG FOUND, BJT STEERING CELL PROPOSED (2026-07-22, decks bfdac_cosim26*/27*)
- Parts defined BEFORE sims (user rule: real models only): 2N7002/RK7002BM/QS6K1 (LTspice standard.mos vendor models; old `LVFET` was literally 2N7002 with Vto edited 1.6->0.6), SN74LVC74A FF + SN74AVC16T245 translator + TPS7A4700 rail recorded in bom.md §1.2.
- **FET OP window mapped (26/26b/26r)**: gate rail pinned to Vto+[1.1..1.45V] by the 0.58V tail / 1.75V bus sandwich. 2N7002: 2.8-3.05V (3.3V leaves VDS=96mV, goes TRIODE at +85C); RK7002BM: 3.1-3.35V; QS6K1: 2.4-2.65V. **5V/15V rail REJECTED with data (26p5)**: switch drops into triode, make-before-break shorts bus_plus<->bus_minus through ~4R each flip -> asym -30%..+15%. Raising the bus instead would drag sum node/R_off/replica/servo = full output-stage re-verification, for negative benefit (injection ~ swing x C).
- **LEGACY DECK BUG (major)**: cosim10/20/24 asym decks encode skew=1n in the g2 pulse WIDTHS (596n vs 598n) — the 'skew' param moves rise-overlap and fall-overlap OPPOSITELY (rise=skew, fall=2n-skew), which no FF ever does. The verified 0.71e-4 asym was measured at the matched point (skew=1n) of this convention; sweeping it produced phantom knife-edge sensitivity (6e-3/ns) that triggered this round's false alarm. **TRUE FF model = g2 exact delayed complement (equal 598n widths, skew = Qbar lag both edges).**
- **With the TRUE FF model (26f/27f): both cells are fine at delta=0**: 2N7002@3.3V asym 9.2e-5 (bounded <=1.1e-3 over +-1.5n); BJT cell 7.6e-5, slope 2.3e-3/ns.
- **Requirement derived via dem_study (asym_sweep.py, chosen K=4 par+2nd g2=.5 DEM)**: gl_ffwd = 151.7dB@0.71e-4, 150.8@2e-4, 142@1.15e-3, 128.4@5.9e-3 -> **need |asym| <= ~1e-3 => FF Q/Qbar skew |delta| <= ~0.4ns and matched edge shapes**.
- **NEW CELL PROPOSED + SIMMED (cosim27*): BJT emitter-coupled steering pair (DMMT5551 dual, same-die) with divider base drive** (FF 3.3V -> Rs 470R -> base, Rp 82R -> buffered VCM 1.6V; swing 1.36-1.86V around bus-safe levels). vs FET cell: **bus disturbance 2.2mV vs 89mV (40x)**, off-leak ~0.1nA, OP: c_s 1.17V / Q4 VCE 0.59V / switch VCE 0.58V; temp corners -20/25/85C asym stable ~0.8e-3 (27h); k-linearity clean (27k); replica timing skew ±2ns no effect (27r).
- Remaining sensitivities (both cells): Q/Qbar skew slope ~2.3e-3/ns and Q vs Qbar EDGE-RATE mismatch (±0.5ns of 2ns -> ±(3..9)e-3, 27g). RC base caps do NOT fix (27m/27n tried 22p/100p — worse). Full-overlap regime + two-phase replica also no (27q/27u — asym ∝ skew persists, mechanism cell-intrinsic at 50/50 state).
- **PROPOSED RESOLUTION (pending user ratification): ECL/PECL-class differential reclock FF (e.g., onsemi ECLinPS-EP MC100EP52 class) driving the BJT pair.** Guaranteed Q/Qbar skew <=30ps (-> asym ~1e-4), inherently matched complementary edge shapes, <0.2ps additive jitter, and LVPECL output levels (1.6-2.4V @3.3V VCC) land on the required 1.36-1.86V base window with a simple resistive shift — the classic ECL-driven bipolar current-steering architecture (PCM63 lineage). Replaces LVC74A/AVC16T245 selection in bom.md §1.2 if ratified.
- Decks: bfdac_cosim26{,b,r,s,t,L,u,v,w,x,y,z,z2,p5,p5t,f}.cir, bfdac_cosim27{,b,t,r,f,g,h,k,m,n,p,q,s,u}.cir in Documents/LTspice; asym_sweep.py in repo.
- OPEN: ratify BJT cell + ECL FF; then re-lock cell (§2/§1.2 BOM + Fig 1b/2), re-run noise deck with BJT cell, INL/static (Ib of switch pair — alpha error), full cosim chain + temp battery, FF MPN datasheet verification.

## Round 29 — RATIFIED + LOCKED: BJT CELL + MC100EP52; FIRST END-TO-END SIM PASSES (2026-07-22, bfdac_e2e1.cir)
- **USER RATIFIED** the Round-28 proposal. Locked into bom.md + schematic.html (Fig 1/1b/2 redrawn):
  - §1.2: **MC100EP52** x128 (differential LVPECL D-FF, VCC 3.3V TPS7A4700 rail, 1 per channel bank); FPGA 1.8V -> D via 3.6k/1k shift vs V_BB (new buffered 2.31V rail); LMK clock -> CLK via same network; **SN74LVC74A + SN74AVC16T245 REMOVED**; timing budget improves to ~13-16ns setup.
  - §1.1: LMK1C1108 count 9 -> **18** (2 roots -> 16 leaves -> 128 clock traces, single-FF packages).
  - §2: cell = **DMMT5551** same-die steering pair (1 pkg/cell), base networks **100R series + 165R to new buffered 1.00V rail** (swing 1.36-1.86V from PECL 1.6/2.4 levels); THAT300 tail/750R/1.25V line unchanged.
  - §9: added 1.00V steering-bias rail + 2.31V shift rail to reference ladder.
  - Open sync items 2 & 3 marked RESOLVED (datasheet verification of EP52 pinout/V_BB fanout/supply current still pending).
- **END-TO-END DECK `bfdac_e2e1.cir`**: PECL FF (behavioral 1.6/2.4V, 0.4ns edges, 30ps Qbar lag) -> 100/165 shift -> 8 live BJT cells + statics/padding -> shared cascode + replica + Ib-comp -> behavioral-amp I/V + real diamond -> 3rd-order Bessel filter (77.6u/1.99n/15.5u, 150R tapped, full-termination 6V tap) -> discrete line V-stage (VLEG from bfdac_vstage2g) -> 600R diff load. **Results: step_diff 1.194V (8 cells), chain gain 1.760 (theory 1.747: Av 1.769 x filter DC 0.9875), overshoot 0.42% (Bessel-clean), vo_cm -23mV, cell OP c_s 1.187V / Q4 VCE 0.61V / switch VCE 0.56V / tail 0.7699mA, plateau_err_e2e +2.0mV (window likely not fully settled - recheck with longer windows).**
- **SIM GOTCHA (documented for all future composed decks): the line V-stage has a reachable latched DC state** (Round 16/18 lineage - line variant kept Rm=200R). Standalone Newton finds the healthy OP; in the composed deck global Newton fails -> gmin stepping lands in the latch (out CM at -14.7V). Fix in-deck: `.nodeset` on VLEG internals (nd1 12.8, vb2 13.5, ev 14.2, cvc 8.7, vas/out/fb 0, bm 13.1). **Hardware watch item: verify line-stage start-up behavior on the bench; consider the HP-stage Rm=100R fix if bring-up shows latch.**
- NEXT (todo 28): sine-stimulus e2e (needs DEM-patterned cell drive), noise deck w/ BJT cell, static INL (alpha/Ib term), temp battery on e2e, EP52/LMK datasheet verification, XDC pin assignment (todo 9) + FF-clock timing constraints (todo 13).

## Round 30 — FPGA SIDE LOCKED TO ROUND-29 ARCHITECTURE: PINS, CELL_CLK RETIME, XDC TIMING (2026-07-22)
- **Todo #9 CLOSED — 128 cascode pins assigned** in `vu13p_dac_top.xdc` §8: L = banks 64+65, R = banks 67+69, explicit PACKAGE_PIN per bit generated from `Alinx/ACVU13P-Pin-Assignment-20260703.csv` (L-pair sites only, no T/VREF pins; conflict-checked against every other XDC assignment — 0 collisions; generator output kept in `Alinx/cascode_pins_gen.txt`). Bit order = LA-pair number; per-cell remap at layout is free (DEM decorrelates cell position).
- **Todo #13 CLOSED — mclk-phase-aligned launch + virtual-FF-clock output timing:**
  - `sys_clock_gen.sv`: MMCM CLKOUT1_DIVIDE 10→20 = mclk rate (45.1584/49.152 MHz), phase-aligned by the MMCM feedback loop; new `cell_clk` output on its own BUFG.
  - `dac_dsp_core.sv`: cascode IOB stage retimed dsp_clk→cell_clk via toggle-handshake CDC (staging stable ~8 cell_clk per 6.144 MHz DEM update; ASYNC_REG toggle sync + gated bus capture + IOB regs all on cell_clk; local 2-FF reset sync). IOB launch on a cell_clk edge = full mclk period at the MC100EP52 D input.
  - `vu13p_dac_top.sv`: cell_clk wired clock-gen → dsp core; header updated to Round-29 architecture (MC100EP52, no translator).
  - XDC: `create_generated_clock cell_clk` (CLKOUT1/BUFG); `set_max_delay -datapath_only 3.5` staging/toggle → cell-domain capture (kills the 89 ps dsp↔cell related-clock edge chase); false path into cell_rst_sync CLR; virtual `ff_clk` (20.345 ns) with `set_output_delay -max 2.5 / -min -1.5` on all 128 ports (flight 1.0 + shift 0.1 + EP52 setup 0.2 + LMK skew 1.0 margin; VERIFY vs datasheets before layout). Old dsp_clk-referenced output delays deleted.
- bom.md §1.3 pin row updated to ASSIGNED. NOTE: `BFDAC_IMPLEMENTATION_PLAN.md` is stale (still says LVDS cell outputs / XDC blocked / DWA DEM) — historical document, bom.md + XDC are authoritative.
- VERIFIED (todo #14, Vivado 2026.1 standalone xsim in `sim_run/`, unisims + glbl):
  - xvlog clean on all edited RTL (user-run + re-verified).
  - **REAL RTL BUG FOUND by unisim elaboration: `sys_clock_gen.sv` connected `CLKINSEL` on MMCME4_BASE — that port only exists on MMCME4_ADV.** Removed (clock select is external on the LMK00304 anyway). This would have failed first synthesis.
  - **`tb_vu13p_top.sv` REWRITTEN** (was several rounds stale: old port names, 64-bit DDR3-style bus, no CRC on SPI frames, nonexistent disable label). New tb: diff clocks, behavioral LMK00304 mux, 768 kHz-frame I2S source, CRC-8(0x07) 40-bit SPI master, defparam-shortened automute timers, FSM debug monitor. **ALL 7 TESTS PASS** (~135 us sim): MMCM lock, reset/mute state, SPI CRC+unmute→relay, cascode no-X, **cascode toggling through the new dsp_clk→cell_clk CDC (312 updates)**, I2S-stop→watchdog→relay drop. `tb_vu13p_top.tcl` added.
  - tb gotcha worth remembering: I2S LRCLK must be ≥ ~550 kHz (watchdog = 512 dsp_clk ≈ 1.8 µs between frames); a 384 kHz frame rate retriggers automute reset every ~2.6 µs (FSM never leaves FLUSHING — looks exactly like a broken unmute path).
  - `tb_dac_dsp_core.sv`: cell_clk port driven (40:7 ratio); 6/7 tests pass. **PRE-EXISTING FAILURE (not Round 30): FIR output `interp_l` is X-poisoned in xsim (URAM288 coefficient read path) → NS/DEM output rails to all-ones; test 5 (L/R independence) fails and tests 3/6 pass only coincidentally.** Needs URAM init / coef-write investigation — new todo.
- fpga_irq_n is LOW in all full-top sims by design: DDR4 stub holds init_calib_complete=0 → sticky_err[2].
- **DATASHEET VERIFICATION DONE (todo #28 doc half + bom item #5; sources: MC10EP52/D rev 7, LMK00304 SNAS578G, LMK1C110x SNAS717A):**
  - **FINDING 1 — MC100EP52 has NO V_BB pin** (SOIC-8: CLK/CLK̅, D/D̅, Q/Q̅, VCC, VEE; the IBB abs-max row is family boilerplate). §1.2 design assumed on-chip V_BB for D̅/CLK̅ bias → replaced with an external ≈2.1 V threshold rail (divider + buffer per FF group). Also: VIHCMR min = 2.0 V means the old 2.0 V center put the low state exactly at the limit → recenter to ≈2.1–2.2 V. New bom open item #8.
  - **FINDING 2 — FF rail power underestimated:** IEE = 35 typ / 47 max mA per FF + ≈7 mA load network ⇒ ≈2.7 A typ / 3.5 A max PER CHANNEL (≈18 W array). One TPS7A4700 (1 A) per channel is insufficient → ≥3 per channel or a 4 A-class LDO. New bom open item #7.
  - Good news: EP52 timing better than budgeted (tpd 330/410 ps, setup 50 ps, hold 0 ps, jitter 0.2 typ/1 max ps); LMK00304 51 fs / 50 ps skew confirmed; LMK1C1108 12–20 fs, 35/55 ps skew, but part-to-part skew 280 ps dominates leaf-to-leaf (still inside the 1 ns budget). LMK00304 non-glitch-free mux CONFIRMED by TI E2E #1348412. XDC output-delay constraints kept conservative (annotated with verified actuals).
  - bom.md §1 fully updated (banner, §1.1, §1.2, §1.3 reg 0x03, §1.4, open items 3/5 closed, 7/8 opened); XDC §8 comments updated; `BFDAC_IMPLEMENTATION_PLAN.md` banner-archived (todo #31 closed).
  - Remaining #28 sim sub-items (NOT doc work): noise deck w/ BJT cell, static INL (alpha/Ib), temp battery on e2e.
- **EP52 THRESHOLD-RAIL DESIGN (closes bom item #8; user-prioritized):** three buffered rails per channel from the FF 3.3 V LDO (ratiometric): **offset rail 2.49 V** (revised from 2.31 V; same 3.6k/1k networks → D pin swings 1.95–2.34 V center 2.15, CLK pin 1.95–2.67 V center 2.31; ≈40 mA/channel, buffer must sink), **THR_D 2.15 V** (64 D̅ pins; ≤9.6 mA DATA-DEPENDENT via IIH 150 µA vs IIL 0.5 µA), **THR_CLK 2.31 V** (64 CLK̅ pins, periodic). THR_D/THR_CLK deliberately SEPARATE rails: shared rail would convert data-dependent D̅ input current into clock-threshold modulation = data-dependent jitter. Margins: low-state VIHCMR 150/310 mV above the 2.0 V floor (old design sat exactly at it); VPP 390/720 mV vs 150 min; divider accuracy ±35 mV vs ±150 window. Jitter: pin slew 0.6–1.4 V/ns, σv<10 µV → <17 fs (negligible vs FF 0.2–1 ps). Realization: E96 divider → 1 µF RC (44 Hz) → dual op-amp buffer (OPA1678-class, MPN at §9 pass) → 2.2 Ω/10 µF → star → 10 Ω + 100 nF per pin (kickback isolation). bom.md §1.2 note + R41x/R42x rows + §9 rows updated. Nice-to-have before layout: LTspice kickback sanity of rail + network.
- **USER VETO — MC100EP52 RECLOCK STAGE (power/thermal):** verified ≈140 mW/cell static (42 mA × 3.3 V), ≈18 W array. User ruling: **hard thermal constraint made explicit** — drive electronics sit adjacent to matched DMMT5551 pairs; per-cell heat ⇒ gradient drift on the very parts doing precision steering. Target ≤ ~10 mW/cell, array ≤ ~1–1.5 W. ECL is static-bias (power independent of clock rate — no low-power slow ECL exists), so the family itself is disqualified, not just the MPN. bom §1.2 REOPENED (Round 29 design kept for record); open items 7/8 overtaken, new item 9. Round-30 threshold-rail design becomes contingent/retired if replacement is ratified. Candidate direction (NOT ratified): octal CMOS register (1–2 mW/FF dynamic) + **single-ended steering drive vs fixed buffered VREF** — sidesteps the Round-28 complementary-matching problem (skew=0 by construction, reference is static) instead of buying matched edges with a biased differential driver. Round 28 sims covered complementary drive ONLY; needed before ratification: cosim27-lineage single-ended variants — (a) rise-vs-fall edge-rate asym (slope 2.3e-3/ns, budget |asym| ≤ 1e-3), (b) emitter-node CM bounce/injection through the cascode (single-ended drive moves the pair CM by swing/2). If adopted: 128→16 clock leaf loads (LMK1C1108 18→≈3), FF rail mA-class, big BOM shrink.
- **COSIM28 CAMPAIGN — SINGLE-ENDED / LOW-POWER CMOS RECLOCK EVALUATION (user-directed; NO doc/BOM changes until ratified).** Decks bfdac_cosim28{,b,c,d,e,f,g,h}.cir vs 27f baseline (asym 7.6e-5 @skew0, slope 2.3e-3/ns). All power figures PASS the ≤10 mW/cell constraint; all asym figures FAIL or are marginal:
  - 28 single-ended vs mid-VREF (LVC574 real: Ro 23R, 2n edges, dtrf=tr/tf mismatch swept ±1n): asym 5.7e-2 @dtrf0 — Q41 tail cascode near-saturated in the minus state (emitter rides max(bases)−Vbe → state-dependent level, inherent to single-ended).
  - 28b levels raised (vcm 1.85/vhalf 1.90, clears sat): 1.1e-2 @dtrf0, slope 1.1e-2/ns, drive 8.8 mW/cell. 28c speedup caps: worse (1.5e-2) — reconfirms 27m/27n. 28d Cjc-comp caps: no change → Cjc coupling not dominant.
  - 28e complementary same-die CMOS (pre-register inverter idea), rs/rp ×3 + 22p base RC: asym −1.5e-3 @dtrf0 BUT slope 1.3e-2/ns → ±1n real LVC tr/tf band swings ±1.4e-2. 0.8 mW/cell. 28f cross-base cap: same class. 28h ideal-replica diagnostic: identical → the CELL is the transducer, not the replica path.
  - 28g micropower DMMT5551 commutator predriver (1.9 mA tail): −4.7e-3 @0, slope 1.4e-2/ns, ~8 mW/cell — commutation does NOT remove the input duty transduction.
  - **CONCLUSION: the steering cell transduces driver rise-vs-fall (duty) mismatch at ~1.1–1.4e-2 per ns in every topology tried. |asym| ≤ 1e-3 ⇒ need |tPLH−tPHL| + edge-shape mismatch ≤ ~100 ps at the bases — an ECL/LVDS-class spec that CMOS logic does not provide. Low-power single-ended CMOS FAILS as-is; complementary same-die CMOS is marginal at typicals and fails across the datasheet band.**
  - Ways out (user decision pending): (A) constant-transition-density coding (RTZ-class DEM in RTL) — makes per-event charge error code-independent (gain, not distortion); CMOS power ~1–3 mW/cell stands; needs dem_study verification + amplitude/noise cost; (B) per-cell driver with SPEC'D pulse skew ≤100 ps (LVDS-class tsk(p)) — 25–35 mW/cell ≈ 3–4.5 W array, over budget; (C) accept ~140 dB class at 1e-3–5e-3 asym.
- **RTZ-DEM VERIFICATION legs 1+2 (user-ratified direction: RTZ coding + 175-class FF retiming; ratification of BOM still pending legs 3/4):**
  - Leg 1 (`rtz_study.py`, reuses dem_study physics): (a) COMMON duty error a0·code residue = 164.9 dB even at the worst measured asym 2.7e-2 → the RTZ gain-linearization claim is numerically confirmed; (b) PER-CELL duty spread acts as extra static mismatch, DEM-shaped: with **DWA classic** (re-eligible — RTZ makes transition count k benign, so const-k is no longer required; +20 dB mismatch shaping vs const-k K=4) σ_d=5e-3 → 134.1 dB, 1e-2 → 125.2 dB; requirement: **cell-to-cell |tPLH−tPHL| σ ≤ ~400 ps for ≥134 dB** (81.4 ns pulse @6.144 MHz, 50% duty) — comfortably real for same-family CMOS FFs. DWA idle-tone check at other amplitudes still owed.
  - Leg 2 (`bfdac_cosim28j.cir`, 175-class complementary drive, k∈{1,2,4,8} cells pulsing simultaneously, dtrf∈{0,1n}, locally-anchored per-pulse charge, plotwinsize=0/reltol 5e-5): dtrf=1n (NRZ-catastrophic, asym 2.7e-2) → **−2.43 % uniform gain shift**, k-variation of the shift only 3.3e-4 over k=1..8 ✓; per-pulse charge flat to ≤6e-5 for k=1..4; **k=8 shows a reproducible +3e-4 uplift** — suspected STATIC bus-compliance effect (bleed/bus level vs code), common to NRZ, not RTZ-specific → folded into #28b static-INL deck + full-array e2e (#29). Drive power under RTZ ≈2.9 mW/cell ✓.
  - First-run artifact note: unanchored integration showed a fake linear-in-k compression from the 9.1 µs bus-bleed drift (R_bleed·C_bus); per-pulse local anchoring removes it.
  - Leg 3 (`rtz_noise.py`) — RTZ timing-error physics: pulse-POSITION jitter and close-in phase noise cancel (charge-invariant); pulse-WIDTH jitter (broadband, uncorrelated edge pair) is the common term; SSN shifts rise and fall edge groups by β_r·code and β_f·code, so only the rise-vs-fall DIFFERENCE Δβ survives, as a code² (HD2) term. Results @75% duty (preferred: amplitude cost only −2.5 dB, thermal floor 138→135.5 dB ✓): width jitter 80 fs → 139.5 dB ✓ (tree floor 50–80 fs); per-cell FF edge jitter η=0.5 ps → 137.6 dB, η≤1 ps required ≥131.6 dB; **SSN Δβ: 0.05 ps/cell → 104.7 dB, i.e., SHOWSTOPPER for multi-FF packages** (CMOS SSN is 10s of ps per simultaneously-switching output; a quad 175 couples 4 cells → code² distortion at 75–100 dB class even with the 1/n_pkg locality refinement). NRZ context: 80 fs common jitter → 171.9 dB (NRZ was jitter-insensitive; RTZ pays a real but affordable jitter bill).
  - **FF CHOICE OVERTURNED BY SSN: single-FF-per-package required** — candidate **74LVC1G74** (single D-FF, true Q/Q̅, native 3.3 V, SOT-23-6-class, ~1–2 mW dynamic, 64/channel, placeable adjacent to each steering pair; the Round-29 clock tree already assumed 128 single-FF leaf loads). With 1 FF/package, SSN count ∈{0,1} → per-cell effect, DEM-shaped ✓. Requires per-package rail isolation (R/ferrite + local C) so board-rail droop ∝code stays width-symmetric — bound in e2e battery.
  - Leg 4a (SN74LVC1G74 datasheet, TI rev G): fmax 175–200 MHz @3.3 V vs the ~12.3–24.6 MHz RTZ clock (2×/4× cell rate for 50/75 % duty) — huge margin ✓; tpd 2.2–7.1 ns window @3.3 V; "balanced outputs" feature; Icc static 10 µA ✓; dynamic ≈3–4 mW/cell at the RTZ clock + ~1–3 mW network ⇒ ≈5–7 mW/cell ✓. NOT spec'd (bench-verify items, tolerances now generous — see 4b): part-to-part |tPLH−tPHL| spread (need σ ≤ ~600 ps @75 % duty; typicals suggest 200–500 ps) and additive jitter (need ≤1 ps; LVC-class typ 0.2–0.5 ps).
  - Leg 4b (`dwa_tones.py`/`dwa_tones2.py`/`dwa_tones3.py`, 0.22 % combined sigma): DWA classic has real idle tones (peak −129.9 dBFS at −60 dBFS input — pokes above the 135.5 dB thermal floor); naive pointer dither destroys shaping (−109 dBFS). **WINNER: unconstrained sort-based 2nd-order vector shaper (acc1+0.5·acc2, argpartition per sample) — only legal under RTZ (toggles free): in-band −153 to −167 dBFS, peak tones ≤ −168 dBFS across all amplitudes incl. DC-offset provocations.** 25–40 dB better than DWA, tones dead. RTL cost: 64-way partial sort at 6.144 MHz (iterative over 8 cell_clk cycles). The margin also relaxes the duty-spread requirement ~3× (σ_d ~6e-3 → still ≈−143 dBFS).
  - Ratification-review Q&A (user challenges, all resolved in favor of the architecture): (1) **Manchester encoding evaluated and rejected** — pure Manchester nulls the baseband signal exactly (energy moves to Fs/2, the RF-DAC "mix mode"); the salvageable every-cell-pulses variant (dual-width/return-to-complement) keeps constant RISE count but the fall groups split c/(64−c) → same SSN code² term (still needs single-FF), costs −6 dB vs −2.5 dB, and has a higher signal-independent jitter floor (all 64 cells inject edges). RTZ 75 % dominates on every axis. (2) **Derived layout tolerances** (for bom §1 rewrite): Q/Q̅ intra-pair trace mismatch ≤ ~700 ps ≈ 12 cm (static per-cell → gain + shaped; sloppy routing gives <12 ps); clock-tree skew ≤ ~±5 ns ≈ ±80 cm (RTZ position-invariance: rise+fall from same leaf → charge invariant; residual = 1e-4 rad phase at 20 kHz + settle-window erosion; skew spread even helps by staggering SSN edge groups). Sub-ns length matching is dead; only analog cell matching (resistor networks, DMMT5551) keeps its constraints. (3) Single-FF area/routing concern resolved: Round-29 plan was already 128 single-FF SOIC-8 + tree for 128 leaves; SOT-23-6/DPW is 3–5× smaller, 18 W→<1 W; cost = ~384 isolation passives. (4) Literature for the RTZ/ISI claims: Remple & Galton TCAS-I 2016 (10.1109/tcsi.2016.2601026, ISI-in-DEM proof: gain vs shaped), Risbo et al. JSSC 2011 (10.1109/jssc.2011.2164965, hi-res audio ISI), ICECS 2018 RTZ+FIR (10.1109/icecs.2018.8617899), Nandi & Pavan JSSC 2013 SCRZ (10.1109/jssc.2013.2259012).
  - **ALL FOUR LEGS PASS. Converged architecture awaiting user ratification: FPGA (RTZ-encoded 75 % duty, sort-based 2nd-order vector-shaper DEM) → 1× SN74LVC1G74 per cell (single-FF package mandated by SSN, true Q/Q̅, adjacent to each DMMT5551 pair) → steering pair. ≈5–7 mW/cell, array <1 W. Bench-verify: 1G74 duty spread + additive jitter. Sim follow-ups: full-array RTZ e2e (#29), k=8 static uplift (#28b), board-rail SSN width-symmetry bound (36e).**
- **RATIFIED (2026-07-22, user) + DOCS SYNCED:** RTZ 75 % duty + sort-shaper DEM + 1× SN74LVC1G74/cell committed. `bom.md` §1 rewritten (§1 status LOCKED Round 30; §1.1 length matching retired; §1.2 new design + parts table incl. AXC1T45-class translator U440–U567 — **new finding: FPGA LVCMOS18 1.8 V < LVC VIH 2.0 V @3.3 V, translator required**, timing benign/retimed away; rs/rp 1.41k/246Ω vs VCM 1.85 V per cosim28j; EP52 section archived; §1.4 recomputed; open items 8/9 closed, 10 (bench-verify) / 11 (rail isolation) / 12 (translator MPN) opened). `schematic.html` Fig 1/1b + traceability table synced.
- **RTL IMPLEMENTED + ALL SIMS PASS (Round 30 RTZ/sort-shaper):**
  - `dem_sort.sv` NEW: unconstrained sort-based 2nd-order vector shaper. Counting-rank implementation (rank_i = #{j: M_j<M_i or tie j<i}, sel = rank<c), 2 comparison lanes/cycle → 34 dsp_clk latency (56-cycle budget @350 MHz). Metric M=2·A1+A2 (g2=0.5 ×2 integer-scaled); 24-bit signed accumulators (python-verified bounds: |A1|≤63, |A2|≤382 audio; ≤103k at sustained 0 dBFS overload, self-bounding). Integer-exact reference + golden vectors: `dem_sort_gen.py`; SNDR/tone re-check of the exact RTL algorithm (lexsort tie-break): `dem_sort_check.py` → −153.7/−164.6/−168.3 dBFS in-band, tones ≤ −168.3 ✓.
  - `dac_dsp_core.sv`: dem_dwa → dem_sort (valid_out replaces the fixed 3-stage delay pipe); RTZ phase counter in cell_clk domain (resets on CDC capture, gate high phases 1-6 → EXACTLY 6 cell_clk wide pulses regardless of CDC wobble; parks at phase 7/low when streaming stops); IOB regs gate `rtz_gate ? cell_cap : 0`.
  - `tb_dem_sort.sv` NEW (+ golden mem in Testbench/): reset / 2000-sample bit-exact golden match / popcount / latency / extremes / balance — **ALL PASS** (latency max 34, balance 127..129).
  - `tb_dac_dsp_core.sv` tests 3/5 adapted for RTZ (outputs pulse during streaming and park at 0 after drain — single-instant sampling replaced by windowed monitoring on cell_clk with concurrent streaming via fork/join). **ALL 7 PASS** — including TEST 3 signal-flow and TEST 5 L/R independence which previously failed under the "FIR URAM X-poisoning" flag (#32): FIR now demonstrably produces real signal end-to-end → #32 likely stale/environmental, downgrade and re-verify before closing.
  - `tb_vu13p_top.sv` unchanged: **ALL 10 PASS**, cascode CDC toggle count 312→625 updates (RTZ pulsing visible through the full top) ✓. `run_sim.tcl` source list updated.
  - Remaining from ratification: e2e sine/FFT chain (#29, includes full-array RTZ LTspice deck), bench-verify items (bom #10), rail-isolation bound (#11).
- **#29 E2E SINE/FFT CAMPAIGN (in progress — PAUSED 2026-07-22 evening, session budget). The e2e test is earning its keep: FOUR real pre-existing bugs found, three fixed+verified, one open anomaly.**
  - Test rig: `tb_e2e_sine.sv` (coherent 1031.25 Hz, −1 dBFS, 512 input samples → 65536 DEM updates, uniform-boxcar FIR coefs = LTI so spectral purity holds; captures dem_out_l/paced_l/dither_l hex streams) + `e2e_sine_fft.py`/`e2e_bisect.py`/`e2e_align0.py`/`e2e_state_probe.py`. Rate/level probe: `tb_rate_probe.sv`.
  - **BUG 1 (FIXED): halfband_x2 never interpolated** — per-input phase toggle emitted ONE output per input (16 updates/sample end-to-end instead of 128; the DAC would have run at 768 kHz). Fix: emit BOTH phases per input (passthru then filtered, OUT_SPACING=4/2/1 for HB1/2/3), plus **sample pacer** in dac_dsp_core: 256-deep FIFO + cell_clk/8 pop tick (FIR sweep bursts 128 updates into ~1024 clk; NS/DEM/CDC need even 6.144 MHz; overflow warns once — accelerated top-tb overruns legitimately). Verified: 16/32/64/128 per stage ✓, dem_enable spacing ≥45 clk ≥ dem_sort's 36, 0 drops.
  - **BUG 2 (FIXED): NS feed scaling** — old `stable_l[63:16]` (top-48 slice) delivered 2^-17 of the NS input range (−102 dB: converter would have output shaped idle noise with buried signal). Fix: `ns_feed()` = volumed[46:0]<<1 saturating (FIR FS lives at bit 46).
  - **BUG 3 (FIXED): noise_shaper_7th_order coefficients {7,6,5,4,3,2,1} have NTF(DC) = −3 — NO DC zero, in-band noise AMPLIFIED** (−16 dB SNDR standalone). Analysis (`ns_coef_check.py`): FIR-EF is hard-capped at 2nd order with ±28-level signals (headroom ~6 levels vs ||h||₁·1.5 feedback swing); higher order needs NTF poles. **NEW `noise_shaper_ef3.sv`: NTF=(1−z⁻¹)³/(1−z⁻¹/2)³, all-dyadic shift-add, 136 dB** (`ns_ef3_gen.py` integer-exact reference + golden; `tb_ns_ef3` ALL PASS incl. overload recovery). Swapped into core (dem_enable delay pipe unchanged, 6≥4 stages ok).
  - **BUG 4 (FIXED): tpdf_dither_gen advanced its 32-bit LFSRs ONE bit per sample** — consecutive dithers shared 31/32 bits → measured **50 % of dither power in-band** (white = 0.65 %) → unshaped floor at the quantizer. Rewritten: 2× xorshift64 full-state scramble per enable, TPDF ±0.5 level; measured white (0.57 % in-band) ✓. Dither enable moved volumed_valid→pace_valid (1 fresh value per NS sample).
  - **ANOMALY RESOLVED (2026-07-23): it was an FFT MEASUREMENT ARTIFACT, not hardware.** Chain of proof (`ns_identity_probe/ns_ntf_verify/ns_window_check.py`): RTL bit-exact vs model (0/65536); no clips/clamps; exact loop identity y·LSB = u+32·LSB+f−e holds to 0; truncation chain −305 dBc; e white. The bimodal 95.0-vs-136 dB rect-window SNDRs collapse to ~116 dB under Hann (both "modes") — **rectangular-window edge leakage of the out-of-band shaped noise** (noise state is not window-periodic even with a coherent sine); Hann's own sidelobes then floor at 116. Correct methodology: **Kaiser β=38 window (sidelobes <−280 dB), ±12-bin main-lobe exclusion** — `e2e_final_fft.py`.
  - **FINAL E2E RESULT (Kaiser, −1 dBFS 1031.25 Hz, boxcar coefs): in-system DEM popcount SNDR = 138.6 dB** (> 133.5 dB code budget line ✓); NS input (paced_l) = 152.9 dB; python EF3 = 142.2 dB. #29 RTL leg CLOSED.
  - **FULL REGRESSION after all swaps (2026-07-23): tb_dac_dsp_core 7/7 PASS, tb_vu13p_top 10/10 PASS, tb_ns_ef3 ALL PASS, tb_dem_sort unchanged.** Remaining #29 sub-item: full-array RTZ LTspice deck (analog leg); bench-verify (bom #10), rail isolation (#11), translator MPN (#12).
  - **#32 CLOSED (2026-07-23):** the "FIR URAM X-poisoning in xsim" flag is stale — FIR provably passes real signal end-to-end (tb_dac_dsp_core 7/7 incl. signal-flow and L/R tests; e2e sine captured 138.6 dB SNDR through the full chain). Was environmental/fixed by interim RTL changes.
  - **RTL CLEANUP (2026-07-23, user-ratified): DELETED `noise_shaper_5th_order.sv`, `noise_shaper_7th_order.sv`, `tb_noise_shaper.sv`.** Reason: both are FIR error-feedback shapers, and that architecture is **mathematically capped at 2nd order for this converter** — with a 64-level quantizer and the ±28-level signal plan, quantizer headroom is ~6 levels while FIR-EF feedback swing is ||h||₁·1.5 levels (binomial L=3 already overloads; the 7th-order's "stable" de-tuned coefficients destroyed the DC zero = Bug 3). Higher-order shaping requires NTF poles, which `noise_shaper_ef3` provides; it beats the code budget line by ~5 dB and system noise is dominated by thermal/DEM-mismatch anyway, so re-adding a higher-order FIR-EF shaper is pointless. Do NOT restore. Also: `run_sim.tcl` source list pruned; stale comment refs fixed (`dem_64.sv`, `tb_dac_dsp_core.sv`, `tb_e2e_sine.sv` header now documents N_SKIP=0 capture + Kaiser methodology). FULL SUITE RERUN post-cleanup: **PASS — tb_ns_ef3, tb_dem_sort, tb_dac_i2s_ingress (11/11), tb_coef_bank_loader, tb_halfband_x2 (updated for the Round 30 true-x2 contract: 2 out_valids/input, passthru-first ordering, doubled IR capture), tb_dac_dsp_core (7/7), tb_vu13p_top (10/10)**. PRE-EXISTING failures, NOT from this campaign (stale tbs vs evolved RTL, per git history): tb_i2s_rx (data mismatch), tb_spi_ctrl_plane (references removed ports relay_out_status/gain_switch_busy — doesn't elaborate), tb_fir_polyphase_stereo (procedural-driver conflict on cycle_count — doesn't elaborate). Deferred pending user direction. **STALE-TB TRIAGE COMPLETE (2026-07-23, user-directed): all 3 fixed — and two exposed REAL RTL BUGS.** (1) `tb_spi_ctrl_plane` rewritten for the level/outsel scheme (13/13 PASS) → **RTL BUG A: `level_switch_req`/`outsel_switch_req` could NEVER fire** — change detection compared `cmd_*` vs its 1-cycle-old copy, but both only update on the same single-cycle `ctrl_bus_valid`, so they were always equal at pulse time (relay switching dead in hardware). Fixed in `dac_ctrl_plane.sv`: compare incoming `ctrl_bus_data` vs current register. (2) `tb_fir_polyphase_stereo`: fixed tb `cycle_count` + `polyphase_mac_engine` dbg driver conflicts → tb then ran and exposed **RTL BUG B: URAM288 coefficient packing wrong for BWE_MODE=PARITY_INTERLEAVED** — each BWE bit gates data byte [8b+:8] + parity bit [64+b], NOT 9 contiguous bits; the old [17:0]/[35:18]/[53:36]/[71:54] lane layout straddled byte boundaries so odd-MAC coefs lost upper bits IN HARDWARE (DC known-answer = exactly half; even MACs only). The `ifdef SIM` behavioral model hid it (this was the true root of the old #32 'URAM X-poisoning' ghost). Fixed in `fir_polyphase_stereo.sv`: lane k={mac_odd,bank} stores coef[15:0] in data bytes [16k+:16] + coef[17:16] in parity bits [64+2k+:2]; behavioral model now mimics real PARITY_INTERLEAVED gating. tb passes 7/7 with BOTH the real URAM288 primitive (-L unisims_ver, no -d SIM) and the behavioral model. (3) `tb_i2s_rx`: tb defect only — it checked the un-synced priming frame (receiver aligns on first LRCLK edge, first L word legitimately incomplete); checker now skips frame 1, 6 frames sent, ALL PASS + proper verdict line. POST-FIX REGRESSION: tb_dac_dsp_core 7/7, tb_vu13p_top 10/10, tb_spi_ctrl_plane 13/13, tb_fir_polyphase_stereo 7/7 (URAM+behavioral), tb_i2s_rx PASS. NOTE: ad-hoc xsim runs of FIR tbs MUST either pass -d SIM or elaborate with glbl + -L unisims_ver; run_sim.tcl's 4-tb list does neither for URAM designs (its list doesn't include the FIR tb). Re-verified post-delete: tb_dac_dsp_core 7/7, tb_vu13p_top 10/10 PASS.
  - Files touched this leg: `halfband_x2.sv`, `dac_dsp_core.sv` (pacer+ns_feed+ef3+dither enables), `noise_shaper_ef3.sv` (new), `tpdf_dither_gen.sv` (rewrite), `tb_e2e_sine.sv`/`tb_rate_probe.sv`/`tb_ns_ef3.sv` (new), goldens `ns_ef3_golden.mem`, py: `ns_coef_check/ns_ef3_gen/e2e_sine_fft/e2e_bisect/e2e_ns_replay/e2e_dither_replay/e2e_align/e2e_align0/e2e_state_probe`.
- **SINGLE-REGISTER CLOCK CONTROL (user request):** SPI 0x03 (`base_rate_sel`) now drives BOTH the DSP family select and the LMK00304 OCXO mux; 0x06 removed/reserved (`clk_source_sel` is a comb alias in `dac_ctrl_plane.sv` — readback regs 0x12/0x13 keep their bit positions, both bits now always agree). The top-level switch sequencer additionally enforces mute-before-switch IN HARDWARE (was host-firmware convention): register change → automute `rate_changed` drops relay drives + force_zero → `MUTE_DELAY_CYCLES` wait (new top param, 20 ms @ 200 MHz for mechanical relay release; 10 µs in sim) → MMCM held in reset → `clk_sel` flips → 10 µs mux/OCXO settle → release → relock (~100 µs) → `sys_rst_n` flushes every dsp/cell-domain pipeline (FIR, halfbands, NS, DEM, staging, cascode IOBs; the 128 pins reset to 0 so the EP52 FFs clock a static all-off pattern during the switch) → automute auto-re-runs to PLAYING since `cmd_unmute` lives in the always-on clk_200m domain. New tb TEST 5 verifies the full order (mute-before-flip, flip-during-reset, relock, auto-re-unmute): **ALL 10 TESTS PASS**. ARM firmware note: rate change is now ONE write to 0x03; 0x06 writes are ignored.

## Rounds 31-32 - Full-Array RTZ Analog Verification (#29 leg): RATIFIED STACK FAILS; passive-termination study reaches 364ppm plateau (bfdac_cosim29..32 series, 2026-07-23)
- **Replica-DAC option C first (bom #6, cosim29 series, NRZ framework):** transistor-level replica verified. Naive area-scaled single cell FAILS (q_pc 0.004%->0.78%, edge-shape nonlinearity); **64-unit-cell replica array (v29g) = 0.025% flat, 131.3dB** through dem_study (vs 133.5 behavioral); robust to 2ns skew + 0.5% weight mismatch; compact scaled-device variant (v29m) 126.4dB. 5mA mirror bleed required for asym. User flagged footprint (~64 units/channel); decision deferred to the RTZ deck - then superseded by the RTZ finding below.
- **FULL-ARRAY RTZ DECK (cosim30, 64 real cells, RTL-faithful 8-phase timing): the ratified I/V+cascode stack CANNOT process full-scale RTZ.** At N=64 the loop enters a sustained ~7MHz relaxation ring (diffout -4.7..+8.2V, sum nodes +-0.6V, Q5p/Q5m alternately rectifying ~30% of each period, bus caps sloshing ~5nC). Invariant to bus caps 0.5n-10n, 10x amp (400MHz/2700V/us), C_f 390p-10n, C_sum 2.2n-100n. Root: RTZ moved 49.5mA/3ns full-code square steps into EVERY period; all NRZ verification assumed K=4 (3mA) steps. Waveform probe: utils/read_ltraw.py + rtz_wave_probe.py (new).
- **Round 31 (averaging I/V + stagger + behavioral RGC): all fail at 2% INL.** Steady-state exact-period INL metric (utils/rtz_inl.py; boundary-interpolated integration - nearest-sample windows fake mV-level INL). Current audit (rtz_audit.py): virtual ground clean to +-10uV; nonlinearity = +-0.8mA in avg Ie(Q5) - bus-side switch charge interacting with code-dependent bus trajectory. Ideal-cascode falsification: 5x better but amp then saturates - both stages implicated.
- **Round 32 (passive termination, commercial-DAC style, cosim32a-g): 14,000 -> 364 ppm via mechanism kills:**
  - replica-ff casb vs fixed: no difference at this level; bleed-R transduction EXONERATED (910->910k identical); raised bus (vfr 2.5V) no help; 8x4n stagger only ~2x (bus recovery tau > spacing).
  - bus caps: INL tracks bus_pp almost linearly (~1.1%/V transduction constant); 100n -> 59mV slam, 700ppm.
  - **MOSFET cascode kills the Ib-Jensen channel** (avg Ib nonlinear under slam ripple; Ib-comp tracks only the smooth replica current): 8100->927ppm @10n. Also deletes Q5C/QM/QN Ib-comp + snk-replica legs entirely.
  - **stiff gate drive** (47R->10R) cuts dip->Cgd->duty-modulation residual: 501->364ppm @100n.
  - **Plateau ~364ppm (HD2 ~ -70dB class vs -130 target). Root quantity: LVFET gate charge ~230pC/cell x64 = 15nC/period slam vs 94pC/period signal charge.**
- Remaining identified levers (unproven): low-Qg steering device (BJT quad / RF FET, 10-40x less charge), differential injection-cancellation caps, digital predistortion of the smooth static INL(N) bow (~100x on residual, needs cal). Composite could plausibly reach ppm-class = 2 more speculative legs + calibration infrastructure.
- **STATUS: Round 30 RTZ ratification is analog-unverified at target level. Options on table: continue passive-RTZ legs vs revert to NRZ+const-k (fully verified 131dB analog, driver-asym axis ~140dB accepted per Round 29 option C). USER decision pending.**

## Round 33 - Passive-RTZ BREAKTHROUGH: 364ppm -> 8.1ppm settled (bfdac_cosim33a-h, 2026-07-23)
- **Leg 1 (v33, BJT steering):** Q5551-class current-steering pairs replace the LVFET switches (base charge ~3-5pC vs ~230pC gate charge). Bus slam 42mV -> 1.8mV (25x). INL plateaus at ~250ppm - NEW floor, cap-independent.
- **Floor hunt (v33b/c/d):** double cascode: no change (not finite-ro); replica-law calibration 0.72-0.774m: no change; RGC on passive path: no change (295ppm).
- **v33e IDEAL-CASCODE ISOLATION: floor persists (316ppm) => lives in the CELL ARRAY. Smoking gun: 192mV/period slam on the SHARED q4_base 1.25V reference line** (couples through 64 tail Cjc/base paths; R_bias 100R line impedance; code-proportional -> modulates all 64 tails -> N^2 INL). Under NRZ this was K=4-scale and constant/sample (benign) - never seen before.
- **v33f: q4_base HF bypass (10u) with ideal cascode -> 0.54ppm** (measurement floor). Root cause CONFIRMED.
- **v33h COMPOSITE, settled (22n bypass, tau 2.2us, 13us run, serr 2e-5): max|INL| = 8.13ppm** (~-102dB HD class) with: BJT steering cells + MOSFET cascode (replica-ff casb; NO Ib-comp - deleted entirely) + q4_base bypass + 47n bus caps + passive 28R termination.
- **Emerging RTZ architecture is SIMPLER than the ratified one:** no precision loop in the switching path, no Q5C/QM/QN Ib-comp, no snk-replica leg. Still open: reconstruction filter + post-amp design (new sec 2 - passive termination = caps/Ls in audio path, needs user rule check), replica-ff realization (real cells vs B-source), remaining 8ppm decomposition, noise budget of the 28R termination, per-cell base decoupling as the hardware form of the q4_base fix.

## Round 34 - Termination-cap DECISION DATA (bfdac_cosim34a-e, 2026-07-23). User rule context: cap opposition = nonlinear phase (group delay) concern.
- Measurement note: q4_base bypass tau (2.2us) contaminated single-period INL windows; runs extended to 32.5us (13tau) + 10-period exact windows. Residual drift still limits reading to ~+-15ppm.
- **v34c: 12n C0G shunt at termination exposed cascode Vds-lambda modulation** (col node now slow -> code-dependent Vds on M5): 145ppm. **v34d DOUBLE MOSFET cascode fixes it: 32.4ppm = unfiltered baseline (v33h3 29.2ppm) within drift.** v34e BJT cascode instead: 110ppm (Ib channel returns) - MOSFET double cascode is the architecture.
- **Cap decision numbers (28R x 12nF = 473.7kHz pole, the only cap touching raw audio, shunt at 28R):**
  - in-band group-delay variation 0-20kHz: **0.60 ns** (phase 2.42deg @20k); droop 0.0077dB; both min-phase -> EXACTLY pre-invertible in the existing FPGA FIR (fold into polyphase coefs).
  - image @6.144MHz: -22.3dB after this pole alone; post-amp sees 232mVpp ripple, 2.85V/us slew demand (trivial).
  - termination Johnson noise: 136nVrms/20kHz diff vs 0.919Vrms FS -> **136.6dB SNR** before post-amp.
  - INL cost of the cap: **zero** (32.4 vs 29.2ppm, equal within measurement drift).
- **STATUS: passive-RTZ chain at ~30ppm (-90dB HD class); known-remaining smooth mechanisms (predistortion-eligible). Cap ruling awaited; measurement methodology needs an upgrade (drift-limited) before chasing <10ppm.**

## Round 35 - MEASUREMENT METHODOLOGY UPGRADE: floor ~5ppm; the ~30ppm was REAL (bfdac_cosim35/35b, utils/rtz_chop.py, rtz_chop2.py, 2026-07-23)
- New deck style: ONE continuous transient, NO .step (no cold restarts). Cells driven by B-sources gated on a PWL code schedule V(nsch); ref N=32 interleaved between every code segment (drift chopping); DNL pair 31/32/33; reltol 1e-5. Replica-ff law becomes analytic: I_p=krep*N*pw, I_m=krep*(64-N*pw).
- v35 (10-period segments) FAILED usefully: termination tau (336ns~2 periods) + q4_base tau (2.2us~13 periods) >> segment; 5-period discard left 9% of a 1.1V step in-window.
- **v35b (40-period segments, 20 discard): ref drift trace +-12uV pk (chopping removed 66,000uV of raw drift); segment sd 5-17uV -> floor ~5ppm.**
- **RESULT: max|INL| = 73ppm (discard method) / 98ppm (asymptote method), consistent; WORST AT MIDSCALE (N=16-32), 10x above the measurement floor => a REAL mechanism remains, |code-32|-symmetric signature (rail-interaction / replica-copy-asymmetry class).** DNL(31/32/33) = 0.06-0.6% LSB. Asymptote fit taus 350ns/1.2-2.2us confirm circuit time constants.
- Methodology verdict: chopping + 40-period segments + exact-period integration = trusted to ~5ppm. Gold-standard FFT run (real DEM sine vectors) still owed as final gate.
- NEXT (Round 36): midscale mechanism hunt with the trusted tool; then real replica cells, post-amp stage, spectral gate. Cap ruling: user leaning keep (12n C0G termination), not yet committed.

## Round 36 - Midscale mechanism found & killed: CASCODE DEVICE CAPACITANCE. Chain at ~24ppm, instrument-limited (bfdac_cosim36a-g, utils/rtz_chop_eval.py, 2026-07-23)
- v36a per-rail INL: both rails carry the same ~70ppm midscale bow, equal-and-opposite (adds in diff) -> mechanism in the shared cascode-stack physics, function of rail current.
- v36b ideal-cascode chop: cells CLEAN at the new floor (max 21ppm @ floor ~9) - confirms Round 33 cell verdict at 10x better precision.
- v36c/f cbus 220n (80-per segments, floor 1.8ppm): 62ppm - cap-INdependent. v36e fixed-casb (replica deleted): worse/drifty (115ppm, floor 50) - replica-ff stays.
- **v36g cascode devices swapped to 10x-lower-C model (Cgs 5p/Cgd 8p vs 50p/80p, same Kp): 73 -> 23.7ppm, AT the measurement floor (~18ppm).** Mechanism: casb repositioning charge - casb steps by dVgs(N) (sqrt-law bow) into device capacitance every period. CONFIRMED + KILLED. MPN consequence: cascode wants small-capacitance FETs at 100mA, NOT chunky power VDMOS.
- **STATUS: passive-RTZ chain measures <=24ppm (-92dB HD class), reading floor-limited; every identified mechanism killed; next resolution step needs longer-segment runs (floor scales ~1/sqrt) or the FFT gate. Remaining gap to -130dB: ~1.5 orders; predistortion (~100x on static bow) remains in reserve.**
- Architecture as of tonight: BJT steering cells + double MOSFET cascode (LOW-C devices) + replica-ff casb + q4_base bypass + 47n bus caps + 12n C0G termination (cap: user leaning keep, uncommitted) + passive 28R loads.

## Round 37 - GOLD-STANDARD FFT GATE (bfdac_cosim37, utils/gen_cosim37.py, utils/rtz_fft.py, 2026-07-23)
- Stimulus: REAL digital chain, bit-exact python references of RTL (ns_ef3_gen.step EF3 NS + dem_sort integer-exact selection) -> 16384-period vectors, -1dBFS 6.375kHz coherent tone, code range 6..59. Per-cell PWL drives (pwl37/) into the v36g deck (BJT steering, double LOW-C cascode, replica-ff, q4_base bypass, 12n C0G termination). One 2.67ms transient (~1h wall).
- Analysis lesson: windowed-FFT with discard destroyed coherence (fundamental skirt flooded band; kaiser mainlobe 28 bins > 17-bin harmonic spacing). Robust extractor = LS harmonic fit (quadratures h=1..8 + drift terms) on settled segment. Per-harmonic sensing floor (NS noise in 428Hz eq-BW): -115dBc.
- **RESULTS: IDEAL popcount of same vectors: all harmonics at the -115dBc floor (coherent-rect in-band SNDR of code stream = 140.8dB - digital chain holds the target). ANALOG: HD2 = -91.4dBc, HD3 = -93.6dBc in-band (HD4/5 -75dBc out-of-band, reconstruction filter territory).**
- **INTERPRETATION: -91dB HD2 matches the ~24ppm static midscale bow prediction (-92dB). DEM shapes cell mismatch but NOT code-level (array-physics) INL - as expected. NO new dynamic/transition-history mechanism above the -91dB level => the architecture has no hidden dragons; it is gated by the known smooth static bow (predistortion-eligible).**
- GATE VERDICT: architecture PASSES at its static-INL level; path to -130 = kill/predistort the remaining code-level bow. Ratification decision now data-complete.

## Round 38 - REAL-DEVICE MPN PASS on the cascode (bfdac_cosim38a-t, 2026-07-24)
- 3 vendor VDMOS candidates swapped into the v35b chopped deck (all 8 positions incl. replica diodes; self-biasing, no retune): **BSS145 113ppm (Vto 2.8, headroom-marginal); Si1555DL_N 58ppm (best); NDC7002N 66ppm** - vs 24ppm ideal-LVFET baseline. Floors 4-10ppm; errors real.
- **Si1555 signature is HIGHLY REPRODUCIBLE**: INL(N) = (-36, +2, +56, -14, -4, -4) identical across 6 independent perturbation decks (38b/f/h/l/n/q) => static + stable => predistortion-eligible exactly like the baseline bow.
- Mechanism forensics (all on Si1555): headroom vfr2 3.0->3.6V: 54ppm (no). m=4: 48ppm, m=16: 148ppm (paralleling confounded by 16x caps). Cgd linearized: 55ppm (not Cgd). Cjo->0: 137ppm. Cgs->50p only: 134ppm. Cjo->50p only: 58ppm. Cgs+Cjo=50p: 147ppm. External linear caps in D-S/G-S/ground positions: 56-117ppm (never better).
- **DECISIVE discriminator: Si1555 DC params + LVFET cap set = 23ppm (baseline!); LVFET DC + Si1555 caps = 54ppm.** The 24ppm baseline contains a fortuitous dynamic RTZ edge-charge CANCELLATION specific to the LVFET's exact {Cgs=50p, Cjo=50p, Cgdmax=80p/Cgdmin=12p} combination - no single param or external linear cap reproduces it. Vendor VDMOS switch-cap models are crude; a ppm-level cancellation must NOT be design-relied-upon.
- **VERDICT: honest real-device static INL = ~55-60ppm (-83dB HD2 class), stable signature, uncorrelated with device "quality" knobs. Consequence: code-level predistortion (already planned for the 24ppm bow, rd12) is PROMOTED from reserve to REQUIRED for -130dB; it handles 58ppm as easily as 24ppm since the signature is static. MPN pick: Si1555DL_N (dual N-ch SC-89, Vto 1.1V, 20V, low Qg) - headroom-comfortable at vfr/vfr2 = 1.75/3.0V.**

## Round 39 - FFT GATE ON THE REAL Si1555 DECK (bfdac_cosim39, utils/rtz_fft39.py, 2026-07-24)
- Same 16384-period real EF3+dem_sort vectors as Round 37 (pwl37/ reused), cosim37 deck with all 8 cascode positions on the Si1555DL_N vendor model. LS-harmonic-fit extractor (quadratures h=1..8 + drift; kaiser-FFT rejected per Round 37 lesson) rebuilt as rtz_fft39.py.
- **RESULTS: IDEAL popcount all harmonics -111dBc (uniform = noise floor). ANALOG: HD2 = -84.0dBc, HD3 = -80.8dBc in-band (HD4-8 out-of-band -86..-103dBc, reconstruction-filter territory).**
- **INTERPRETATION: -84/-81dBc matches the ~58ppm static signature prediction (-83dB class) - the ~8dB cost vs the Round 37 LVFET baseline (-91.4/-93.6) is fully explained by the static INL. NO new dynamic mechanism from the real device. Gate PASSES at its static level; predistortion carries the rest.**

## Round 40 - FULL 64-CODE INL LUT on Si1555 (bfdac_cosim40/40r, utils/gen_cosim40.py, utils/rtz_inl_full.py, utils/lut_compare.py, 2026-07-24)
- Chopped ref-32 measurement of ALL 64 codes (5080 periods, drift-interpolated): gain -30.978mV/cell, max|INL| 94ppm, floor ~7ppm. SIGN LESSON: LUT must use SIGNED gain (diffout falls with N); first predistortion attempt with |span| convention ADDED distortion (-79.9/-75.8) instead of cancelling - caught by the anti-distortion image test.
- REPRODUCIBILITY: forward vs REVERSED code order agree <1ppm at 55 of 63 codes; N=20-28 zone disagrees by +/-25ppm => HISTORY-DEPENDENT (hysteretic) zone, sets the static-LUT accuracy cap. Averaged fwd/rev LUT performs the same as forward within the gate resolution.

## Round 41 - LEVEL-AWARE PREDISTORTION (utils/dpd_study.py, utils/gen_cosim41.py, bfdac_cosim41, 2026-07-24)
- Concept validated exactly in code domain: EF3 quantizer feedback subtracts ACTUAL level (code + LUT) instead of ideal code; entire static INL is noise-shaped out of band. With self-consistent LUT: in-band SNDR 81.8 -> 141.6dB (Kaiser b38 estimator; rect readings are seed-bimodal, do NOT trust), HD2/HD3 -139dBc. Code stream carries visible anti-distortion image (-88dBc) - good sign-check diagnostic.
- FULL SPICE GATE (Si1555 deck, predistorted vectors): HD2 -84.0 -> -92.6dBc, HD3 -80.8 -> -94.7dBc. Static INL contribution removed; residual -92dB class is DYNAMIC (matches the N=20-28 hysteretic zone / bias-memory scale), invisible to any static LUT.

## Round 42 - DYNAMIC RESIDUAL FORENSICS + extended-DPD attempt (utils/toggle_probe.py, utils/dpd2.py, bfdac_cosim42, 2026-07-24)
- Toggle-count (switching-charge) hypothesis REJECTED: kt ~ 0.07uV/toggle, no harmonic change.
- Bias-memory hypothesis SUPPORTED in-sample: adding ema_tau(code) x poly(code) bilinear terms (taus 4/13.5/40 periods) collapses regression residual HD2 to -128dBc. Physical story: code-dependent bus current moves bias nodes (Q4 base tau 2.2us etc), bias state multiplies cell charge.
- BUT extended DPD FAILED out-of-sample (SPICE cosim42: HD3 back to -82.9): single-tone data cannot separate static poly / EMA products / reconstruction dynamics - the fit is not identifiable and injects wrong anti-distortion. Multitone or broadband ID stimulus required to fit dynamic terms honestly.
- STATUS: shipped result stands at HD2 -92.6 / HD3 -94.7dBc post-static-DPD (10-14dB from predistortion). Gap to -130 target is now entirely dynamic-mechanism territory. NEXT: (a) circuit-level kill of the N=20-28 hysteresis + bias-memory (stiffer q4_base / faster replica), or (b) multitone ID run for the bilinear corrector, or (c) both.

## Round 43 - MECHANISM DISCRIMINATORS (bfdac_cosim43/b/c/d/e, utils/gen_cosim43.py, 2026-07-24)
- Strategy pivot ratified with user: targets restated as noise floor >128dB (achievable via scale/paralleling) + THD as close to -120dBc as possible (verifiability limit: best silicon -120..-124, APx555 residual ~-120). Constant-activity/circuit fix chosen over FIRDAC switch until data says otherwise.
- 43a clamped columns (ideal I/V, uncorrected vectors): -83.7/-80.7 = identical to passive loads => static bow is IN THE CELLS, not the load; column swing (tau=2 periods) also NOT the dynamic mechanism (43b clamped + predistorted: -92.4/-94.1, same as unclamped).
- 43c C_q4 22n->100p: HD3 -75.5 (worse; statics changed, LUT stale - inconclusive but shows q4_base sensitivity).
- **43d C_q4 22n->10u (tau 2.2us->1ms, bias frozen below audio band): HD2 -92.4 -> -101.9 with the STALE LUT. Q4-BASE BIAS MEMORY CONFIRMED as the dominant dynamic HD2 mechanism** (its 2.2us tau = 13.5 periods matched the strongest EMA term in the Round 42 regression).
- 43e adding casb 10u + cbus 470n: statics changed massively (LUT invalid, -69/-76) - those mods need their own LUT and broke chopped-run settling (43.7mV drift); REJECTED for now.

## Round 44 - SLOW-BIAS DECK, FULL HONEST PIPELINE (bfdac_cosim44lut/44, utils/gen_cosim44.py, 2026-07-24)
- Config: C_q4 10u ONLY. LUT re-measured with SHUFFLED chopped schedule (random.Random(44)) so the 1ms bias tau sees a stationary average instead of a code-correlated ramp: max|INL| 89ppm, floor 6.6ppm, drift 12.7uV (ordered schedule was unusable at 34mV drift - lesson: slow bias requires randomized calibration order, true on the bench too).
- **FULL SPICE GATE (predistorted, matched LUT): HD2 -98.8 / HD3 -96.1 dBc; all out-of-band harmonics <= -99.** Progression: -84.0/-80.8 (R39) -> -92.6/-94.7 (R41 DPD) -> -98.8/-96.1 (R44 circuit+DPD). One 8-cent capacitor + calibration procedure = 15dB.
- REMAINING: ~-97dB class residual (hysteretic N=20-28 zone + tau~4-period term candidates: bus 47n/casb nodes - each needs its own LUT-matched round). Sensing floor of the 16384-period gate is getting close; longer runs or averaged gates needed for honest iteration below ~-105.

## Round 45 - EXTENDED GATE 65536 periods (bfdac_cosim45, utils/gen_cosim45.py, 2026-07-24)
- 4x gate on the slow-bias deck (C_q4 10u, cosim44lut LUT, BIN=67, 10.67ms transient, 76min sim). Per-harmonic sensing floor -87.6dBc (3dB better than 16k gates; floor is set by out-of-band NS noise surviving the boxcar, not by run length alone).
- **HD2 -97.9 / HD3 -95.9 dBc - reproduces R44 (-98.8/-96.1) within the floor. The ~-97dB residual is REAL and STABLE, not a sensing artifact or seed fluke.**

## Rounds 46-48 - HYSTERESIS ROOT CAUSE: SELF-OSCILLATION (bfdac_cosim46/47/48a-q, utils/gen_cosim46/48.py, utils/hyst_probe.py, utils/settle_zone.py, utils/probe48.py, 2026-07-24)
- The N=20-28 "hysteretic zone" is a marginal-stability SELF-OSCILLATION: codes 23-28 show an ~18-period quasi-cycle, +/-40-100uV pk on diffout segment std, while all other codes sit dead flat (<1uV). Explains the fwd/rev LUT +/-25ppm disagreement (R40): the "static" level in the zone depends on the oscillation phase at sample time.
- Loop: 47n bus caps against the inductive-looking source impedance of the M5 cascode in a specific current window. Kill matrix (probe48, seg std at c24/c27/c28): 48a control 38/42/52uV; bus-cap snubbers (b=3R3, c=10R) only MOVE the window; **48h mid series 10R: 6.5/6.4/0uV (20dB down); 48j mid 10R + 1n: 0.5/1.0/3.6uV (best kill)**.
- vfr2 stability window probe (48r/s/t/u = 2.5/3.5/4.0/2.0V): oscillating-code window MOVES with cascode bias (vfr2=2.0 quiets 24/28 but wakes c40 at 26uV; 4.0 quiets 27/28 but keeps c24) - no vfr2 value kills it globally. Confirms marginal loop through the cascode; bias tweak is not a fix.

## Rounds 49-50 - MID-NODE DAMPING, LUT-MATCHED GATES (bfdac_cosim49/49lut/50/50lut, utils/gen_cosim49/50.py, 2026-07-24)
- Full honest pipeline on both fixes (shuffled-schedule LUT re-measured on the modified deck, level-aware DPD, 16k gate):
- 49 (mid 10R + 1n): HD2 -88.7 / HD3 -87.8. 50 (mid 10R only): HD2 -89.4 / HD3 -87.1.
- **Both oscillation kills COST ~10dB vs the undamped deck (R44 -98.8/-96.1). The damping element sits in the signal-current path and adds its own code-dependent settling error that the static LUT cannot capture. Oscillation kill is NOT worth the trade at these values - REJECTED as implemented.**

## Round 51 - LUT AVERAGING (bfdac_cosim51, 2026-07-24)
- Base slow-bias deck, LUT = average of seed-44/seed-45 shuffled runs: HD2 -97.8 / HD3 -96.1 - identical to single-LUT R44 within the floor. LUT noise is not the limiter; the residual is the oscillation zone + remaining dynamic terms.
- STATUS after R45-52: converged plateau at HD2 ~-98 / HD3 ~-96 dBc. The residual is dominated by the codes-23-28 marginal oscillation, whose gentle kills (mid damping) cost more than they save. Remaining levers: (a) damping that stays OUT of the signal path (e.g. RC across the M5 cascode gate feed / gate stopper R, loop compensation not series loss), (b) DEM-level avoidance (skip codes 23-28 via NS clamp - zero analog cost, small NS penalty), (c) accept ~-96..-98dBc THD, which already beats the -95dBc class of premium commercial DACs and sits within reach of the APx measurement floor.

## Round 53 - GATE-STOPPER PROBE (bfdac_cosim53a-g, utils/gen_cosim53.py, 2026-07-24)
- Series R at the cascode MOSFET GATES (no drain current through it => no signal-path insertion loss, unlike the mid-series R of R49/50). Kill matrix (seg std at c24/c27/c28/c40 uV; control 38/42/52/0):
- a 22R M5: 9/15/0/1. b 100R M5: 1.0/1.5/1.9/2.3. c 470R M5: 0/6.8/7.7/1.9. **d 100R M5+M6: 1.3/1.0/1.1/0.9 - GLOBAL KILL, all codes <=1.3uV.** e 1k: 29/46/0/3 and f 2k2: 30/35/32/37 - WORSE (classic stopper sweet spot; too much R re-phases the loop). g 470R both: 0.1/9.5/9.9/0.1.
- Sim-speed tell: underdamped variants (22R/100R-single) grind at tiny timesteps (HF ring); damped variants run at full speed.

## Round 54 - GATE-STOPPER FIX, FULL HONEST PIPELINE (bfdac_cosim54lut/54, utils/gen_cosim54.py, 2026-07-24)
- Config: 100R gate stoppers on M5 AND M6 (53d) + slow bias (C_q4 10u). Two real resistors, zero signal-path cost.
- **LUT: max|INL| = 7.10 ppm (was 89 ppm on R44 deck!), floor ~3.4 ppm, drift 17.7uV. The marginal loop was not just noise - it was bending the whole static characteristic 12x.**
- **FULL SPICE GATE (predistorted, matched LUT): HD2 -102.1 / HD3 -109.4 dBc; ALL higher harmonics <= -111 (HD8 -123).** Progression: -84/-81 (R39) -> -92.6/-94.7 (R41) -> -98.8/-96.1 (R44) -> -102.1/-109.4 (R54).
- **ARCHITECTURE VERDICT (answers the "are we at the limit?" question): the -97dB plateau was NOT architectural - it was one device instability, fixed by two 100R resistors. The current-steering cascode architecture is NOT exhausted.** Remaining residual is HD2-dominated at -102; candidates: residual bias memory, LUT floor (7ppm ~ -103dB class - consistent!), even-order coupling. Next levers: LUT averaging on the quiet deck (floor now reachable), extended gate to confirm, HD2-targeted probing.

## Round 55 - LUT AVERAGING ON THE QUIET DECK (bfdac_cosim54lut2/55, 2026-07-24)
- Second LUT with seed-45 shuffled schedule: max|INL| 6.74ppm. Seed-44 vs seed-45 agreement: max|diff| 7.2ppm, rms 1.9ppm - LUTs now agree at the chop-measurement floor (drift ~3.4ppm class); the R40 +/-25ppm hysteretic disagreement is GONE with the oscillation.
- Gate with averaged LUT: HD2 -101.7 / HD3 -110.0 dBc - identical to R54 single-LUT (-102.1/-109.4).
- **CONCLUSION: HD2 ~-102 is NOT LUT-noise limited - it is a SYSTEMATIC even-order mechanism.** Candidates (differential structure should cancel even order, so look for P/N asymmetry): pwa/pwb RTZ pulse skew, krep*N vs krep*(64-N) replica asymmetry, single-ended bleed/bias coupling. Extended 65k gate (R56, avg LUT, gate-stopper deck) launched to confirm before the HD2-asymmetry round.

## Round 56 - EXTENDED GATE CONFIRMATION (bfdac_cosim56, utils/gen_cosim56.py, 2026-07-24)
- 65536 periods, BIN=67 (different tone freq than the 16k BIN=17 gates), avg LUT, gate-stopper deck: **HD2 -102.3 / HD3 -108.4 dBc; HD4-8 all <= -113.** Confirms R54/55 at 4x record length and different tone placement - the numbers are honest.

## Round 57 - HD2 DISCRIMINATOR: RTZ SKEW (bfdac_cosim57lut/57, utils/gen_cosim57.py, 2026-07-24)
- skew=0 (deck's deliberate 1ns pwb delay removed), full honest pipeline (own LUT: 11.5ppm): HD2 -102.6 / HD3 -109.1 - UNCHANGED. **RTZ pulse skew is NOT the HD2 mechanism** (statics from skew were already absorbed by LUT/DPD; also means the bench clock-matching requirement is relaxed at this level).
- **STATUS: HD2 -102 is systematic, reproducible across 4 independent gates (R54/55/56/57), even-order. Remaining candidates: replica-ff krep asymmetry (N vs 64-N), single-ended bleed/bias networks, BJT cell dynamic even-order, vp8/load common-mode conversion. Next discriminator ideas: inverted-signal gate (u -> -u, complex-HD2 phase comparison separates signal-even-order from fixed artifacts), krep trim probe, bleed symmetrization.**

## Round 58 - INVERTED-SIGNAL DISCRIMINATOR (bfdac_cosim58, utils/hd2_phase.py, dpd_study.py "inv" mode, 2026-07-24)
- Same avg LUT, same deck, u -> -u. Complex LS fit (utils/hd2_phase.py, absolute time reference):
- fund -90.8 -> +89.2 deg (exact 180 flip, sanity ok). HD3 +172.7 -> +0.9 deg (flips ~180 = textbook odd-order, tracks x^3). **HD2 -63.1 -> -78.4 deg at -101.7 -> -102.8 dBc = INVARIANT under inversion -> genuine quadratic (x^2) distortion of the differential transfer path**, not a fundamental-polarity-tracking artifact.
- Static residual can't explain it alone: LUT bow scale says 7ppm ~ -106 class, and the measured LUT reproducibility (2-3ppm rms) puts correctable statics below that. Points to DYNAMIC even-order: code-dependent settling in the BJT cells / symmetric CM->diff conversion.
- NEXT: amplitude discriminator (-7dBFS gate: pure x^2 -> HD2 dBc improves ~6dB, 1dB per dB of drive) - separates quadratic-transfer from residual-static, and directly quantifies the drive-level trade available on the bench.

## Round 59 - AMPLITUDE DISCRIMINATOR + GLITCH REGRESSION (bfdac_cosim59, utils/hd2_glitch.py, dpd_study.py dB arg, 2026-07-25)
- -7dB drive gate (code range 18..46, same avg LUT): **HD2 -102.6 dBc - dBc UNCHANGED vs -1dB drive => HD2_abs scales ~A^1, NOT A^2.** HD3 improved -110 -> -117 (odd-order scales as expected). Practical: drive backoff does NOT buy HD2 - it acts like a fixed fraction of signal.
- Combined verdict (R58 inversion-invariant + R59 A^1 scaling): **RECTIFICATION-CLASS mechanism (|x|-type), not quadratic transfer, not static residue.**
- Glitch-energy hypothesis REJECTED: |dN| and dN^2 regressors fitted jointly across gates 55/58/59 give kt = +746/+1383/-1303 u/unit - sign-inconsistent, not physical (utils/hd2_glitch.py; |N-32| regressor is collinear with the HD2 basis - uninterpretable, don't reuse).
- Remaining rectifier candidates: DEM cell-usage/rotation-rate dependence on |s|, EMA'd rail nonlinearity cross-terms, cascode CM disturbance ~ |code excursion|. NEXT discriminator: tone frequency (all gates so far sit at f0 ~ 6.3-6.4kHz(!); a BIN=37 gate at ~13.9kHz separates dynamic rectifier - phase/mag rotates with f - from static rectifier).

## Round 60 - FREQUENCY DISCRIMINATOR (bfdac_cosim60, BIN env var in dpd_study/hd2_phase, 2026-07-25)
- BIN=37 gate (f0=13.875kHz, 2.18x the usual 6.375kHz), same avg LUT: HD2 -96.6 / HD3 -103.8 dBc.
- **Both HD2 and HD3 rose ~5.5-6dB for a 2.18x (6.8dB) frequency step => residual distortion scales ~proportional to f0. The remaining mechanism is DYNAMIC (settling-class), uniform across even and odd order.** Phase rotation modest (HD2 -63 -> -82 deg).
- Full fingerprint of the residual: ~A^1, inversion-invariant (even part), ~f^1 => code-trajectory-dependent settling error (incomplete settling / slew asymmetry within the RTZ window), NOT static, NOT LUT-correctable, NOT glitch-count.
- **BIG PRACTICAL COROLLARY: distortion ~f means the standard 1kHz THD spec point extrapolates to HD2 ~ -119 dBc / HD3 ~ -126 dBc.** Our 6.4kHz gates were a stress test; at the customary audio measurement frequency this design is already in the -120dB class. In-band worst case (f0=10kHz, HD2 at 20kHz band edge): ~-99 dBc.
- Forward options: (a) RTZ timing margin (wider settle window / narrower twid trade), (b) faster cell switching edge, (c) dynamic DPD with memory terms (dN-dependent), (d) accept: report THD vs frequency curve, spec at 1kHz.

## Round 61 - RTZ TIMING + DRIVE-STRENGTH MATRIX (bfdac_cosim61a-e, utils/gen_cosim61.py, 2026-07-25)
- Five variants on the R54 config, full honest pipeline each (own LUT + DPD + 16k gate). NOTE: gates accidentally ran at BIN=37 ($env:BIN persisted in the shell) - turned out useful: 13.9kHz is the more sensitive stress point. Baseline (R60): HD2 -96.6 / HD3 -103.8.
- a tedge 3n->1n (faster edges): -95.5/-101.0 (worse; also 2.4x worse static INL 17ppm - edge feedthrough). b settle margin 1.5tc/5tc: -97.3/-102.5 (wash). c both: -95.7/-100.1 (worse). d overdrive vhi 1.7->2.0: -95.3/-100.9 (worse). e swing 0.9/1.9: -95.6/-100.6 (worse).
- **VERDICT: the settling-class residual is INSENSITIVE to (or degraded by) every RTZ timing/edge/drive-strength knob - the stock 3n/6tc/1.1-1.7V point is already a local optimum. Drive strength does NOT buy linearity. The residual lives in the transition charge dynamics themselves (code-trajectory-dependent switching charge, e.g. collector-node/Cob redistribution), not in incomplete settling.**
- Combined with R60 (~f scaling): remaining realistic levers are dynamic DPD (memory terms) or acceptance with THD-vs-f characterization (1kHz point ~ -119dBc HD2 by ~f extrapolation).

## Round 62 - THD vs FREQUENCY CURVE (bfdac_cosim62b5/62b11 + existing 55/60, 2026-07-25)
- Same deck + avg LUT at four tone frequencies (16k gates). ANALOG HD2/HD3 dBc:
- 1.875kHz: -108.3/-125.5 | 4.125kHz: -104.2/-118.0 | 6.375kHz: -101.7/-110.0 | 13.875kHz: -96.6/-103.8
- **HD2 slope is SUB-linear: ~f^0.65-0.75 (11.7dB rise over a 7.4x frequency span), not the f^1 assumed from the 2-point R60 fit. 1kHz extrapolation: HD2 ~ -112dBc.** HD3 falls faster toward LF and hits the code-domain floor.
- HONESTY FLAG: at 1.875kHz the IDEAL-popcount (NS+DEM+dither) floor is HD2 -114.1 / HD3 -118.4 - the analog LF points are within ~6dB of the code-domain floor of a 16k record; deeper LF readings need longer gates. (4.125k HD3 -118.0 vs floor -116.8: floor-limited, phase-cancellation artifact.)
- In-band worst case at 0dBFS: ~-97..-99dBc (top-of-band tones, harmonics land near/beyond 20kHz). Comparable to the best monolithic flagships (published 1kHz THD+N -120dB; measured 19kHz THD of ES9038/AK4499-class parts is -95..-105dBc).
- Correction lever identified: mechanism = per-period transition charge dependent on the code trajectory (N_prev -> N). Natural digital fix = 2D dynamic LUT E(N_prev,N) in the NS feedback, measured by a pair-transition chop protocol. This is the lever chip vendors DON'T have (we own the digital path).

## Round 63 - PAIR-TRANSITION MEASUREMENT (bfdac_cosim63, utils/gen_cosim63.py, rtz_pair.py, rtz_pair2.py, 2026-07-25)
- Random-walk pair chop: 2048 dwells x 8 periods over 9-code grid {6..58}, thermometer selection (nsch B-sources), R54 config. Deck reuses 54lut structure with PWL file schedule.
- PITFALL FOUND AND FIXED: dwell-differenced analysis (rtz_pair.py) is contaminated by the OUTPUT-FILTER LTI TAIL (rload*cbus ~ 1.3us ~ 8 periods; E1 dominated by 22.2mV/unit * dN linear term, and even the dwell "null" diagonal showed +/-12mV of history leakage).
- rtz_pair2.py does it right: joint fit of one-hot static levels + 16-tap FIR on code history + drift, THEN bin residual by (prev,curr). Null diagonal collapses to <=13uV. **Result: clean dynamic-nonlinearity matrix E_nl(a,b) up to +/-302uV (~150ppm of span, 20x the static INL), SE ~30uV, structure ~ h(a)-dominated (prev-code memory). Depth-2 binning shows same scale.** Saved cosim63_Enl.npy.

## Round 64 - DYNAMIC DPD, FIRST EMBED: NEGATIVE RESULT (bfdac_cosim64, utils/dpd_dyn.py, 2026-07-25)
- EF3 feedback extended to subtract L(prev,code) = code + err_static + E_dyn(prev,code), E_dyn bilinear-interpolated 9x9 -> 64x64 (diag forced 0). Gate at BIN=37: **HD2 -93.8 / HD3 -100.8, HD4 -101, HD5 -99.8 - WORSE than baseline (-96.6/-103.8, HD4/5 < -113). The correction ADDS structured error.**
- Diagnosis: TRANSFER GAP. The pair matrix was measured with THERMOMETER cell selection; the gate runs DEM ROTATION - for the same (N_prev,N) a different (much larger) set of cells toggles. E_nl(a,b) under thermometer != E under DEM. The h(a)-structure that dominates the matrix is not what the gate experiences.
- Next options: (1) toggle-aware correction - digital knows the exact DEM toggle set each period; model error = kt*n_toggle + rail terms, fit kt from a DEM-matched measurement; (2) DEM-matched pair chop (drive sel PWLs with dem_sort exactly as the gate does, measure E vs (N_prev,N) averaged over rotation states); (3) drop DEM in favor of pure LUT correction (statics are LUT-corrected anyway - DEM may be unnecessary and is itself a dynamic-error generator).

## Round 65 - NO-DEM GATES + SIGN DISCRIMINATOR (bfdac_cosim65/65b/65c, NODEM env in gen_cosim41, DYNSIGN in dpd_dyn, 2026-07-25)
- 65 (thermometer, static LUT only, BIN=37): **HD2 -96.6 / HD3 -103.7 - IDENTICAL to DEM baseline. The gate's dynamic distortion is INVARIANT to cell-selection pattern (DEM vs thermometer). DEM neither causes nor cures it; the error is a RAIL-LEVEL function of the code trajectory, not of which cells toggle.** (Also: DEM could be dropped in a LUT-corrected design with no HD penalty - architectural simplification option.)
- 65b (thermometer + E_nl DPD): -93.5/-100.8 + HD4/5 ~-101 - same degradation as R64. DEM transfer gap theory DEAD.
- 65c (E_nl DPD with FLIPPED sign): HD2 -92.5 - ALSO worse. Both signs degrade => injected HD2-band content is in QUADRATURE to the actual gate error. Not a sign bug - the (prev,curr) single-period model itself is wrong.
- E_nl robustness checked: FIR depth 24/32/48 -> offdiag 272-278uV, converged (not an FIR-truncation artifact). Pair error is real in the pair-chop plant.
- Tail analysis (offset-in-dwell binning, D=32): transition error rms by period offset = [85, 114, 82, 47, 28, 26, 30, 35]uV - **nonlinear transition error is SPREAD over ~4 periods with PEAK AT THE SECOND period (delayed response).** Superposition of these tails under per-period NS switching is NOT captured by a settled-state pair measurement -> the (prev,curr) LUT basis is fundamentally inadequate.
- **CONCLUSION: dynamic correction needs a memory-kernel (Volterra-class) model identified under GATE-LIKE excitation, not settled-state chop. We already have 8+ gate pavg records with known code streams - next round: Volterra-2 system ID directly on existing gate data (features: lagged code products, depth ~4), cross-validated across gates, then inverted in the NS loop. Zero new sims needed for the ID step.**

## Rounds 66-67 - VOLTERRA ID + EMBED: INVALIDATED, TWO TRAPS DOCUMENTED (utils/volterra_id.py, dpd_volt.py, bfdac_cosim67, 2026-07-25)
- R66: quadratic memory kernel (20 terms, lags 0..5) fit jointly on 10 gate records; leave-one-out "validated" HD2 within ~1dB/3deg on ALL gates. Looked spectacular. R67 embed: **HD2 -81.0 dBc - 15dB WORSE than baseline.**
- TRAP 1 (fatal): **every honest gate stream uses the same dither seed (rng 5) - leave-one-out cross-validation is NOT independent.** The kernel memorized dither/NS-noise product structure common to all records, not plant physics. BIN=37 gates (60/64/65*) have near-identical streams.
- TRAP 2 (scale/sign): cosim*_pavg.npy for gates is in DIFFERENT units than assumed (pavg-vs-code slope check: -0.0309 - matches rtz_inl gain, OK here) BUT code-domain evaluation of the fitted kernel on the raw NS stream predicts HD2 bins at -50dBc: the kernel MIXES out-of-band shaped noise into harmonic bins (quad products of full-scale NS noise). The real plant does not do this at that magnitude - more proof the fitted Q is noise-fit, not physics. (Also explains R64/65b/65c both-signs-worse: same class of contamination in E_nl embedding.)
- REQUIREMENTS FOR ANY FUTURE DYNAMIC ID (write these into the protocol): (1) independent dither seeds per record; (2) fit/validate only on in-band spectral projections where signal products dominate noise products; (3) before ANY embed, evaluate the kernel's code-domain action on the actual NS stream - its out-of-band-mixing must be below the target floor; (4) suspicously good validation = check excitation independence first.
- Baseline stands: gate 60 (static LUT, BIN=37) HD2 -96.6 / HD3 -103.8; R62 curve is the design signature.

## Rounds 68-71 - DYNAMIC DPD BREAKTHROUGH (utils/volterra_id2.py, dpd_volt.py, bfdac_cosim68a-d/69/70/71, 2026-07-25/26)
- R68 ID protocol (per R66/67 post-mortem): 4 new gates 68a-d with INDEPENDENT dither seeds 101-104 (DSEED env in dpd_study.py), BINs 37/37/17/11. Fit quadratic memory kernel (20 terms, lags 0..5) on IN-BAND complex spectral projections (bins 1..300, fund mainlobe excluded), nuisance (one-hot statics + FIR16 + drift) orthogonalized out. **Honest held-out validation: HD2 predicted within 0.1dB / ~1deg on ALL records including the 68a<->68b independent-seed pair.**
- R69 embed FAILED (-65.2 dBc): fitting on ORTHOGONALIZED features but applying the kernel RAW injects the nuisance-space content (628uV of static). TRAP 3 documented.
- R70 fix: decompose raw kernel action on nuisance basis (68a record), save stat[64]+firw[16]; embed subtracts them so only the true dynamic action (rms ~25uV) enters the EF3 feedback. **Gate 70 (seed 105): HD2 -114.9 (from -96.6, +18dB). HD3 -101.9 unchanged (odd-order needs cubic).**
- R71: cubic terms added (CUBIC=1, 19 terms lags 0..3, total 39). Held-out HD3 within 0.3dB/5deg. **Gate 71 (seed 105, BIN=37 = worst-case 13.875kHz 0dBFS): HD2 -118.7 / HD3 -120.0 / HD4-8 all <= -119. +22dB HD2, +16dB HD3 over static-LUT baseline. ALL harmonics below -118 dBc at the most hostile point in band.**
- Final digital chain: EF3 NS + TPDF dither + static LUT + 39-term Volterra-2/3 memory kernel (integer-friendly, ~78 mults/sample at 6.144MHz or LUT-able) in the quantizer feedback. Kernel files: cosim68c3_Q/pairs/stat/firw.npy.
- PENDING CONFIRMATION: (a) in-band tone gate (BIN=17, fresh seed) with c3 kernel; (b) amplitude robustness (-7dB drive); (c) longer-record floor check.

# NOISE/JITTER CAMPAIGN (opened 2026-07-26) - critical path to >128 dB
Distortion chapter closed at all-harmonics <= -118 dBc (R71). The other half of
the budget is untouched. Signal reference: fund ~0.87 Vpk diff (~0.62 Vrms);
128 dB SNR over 20 kHz requires total in-band noise <= ~245 nVrms.

## Budget lines to quantify (analytic first, then targeted cosim)
1. QUANTIZATION/DITHER FLOOR: EF3 + TPDF at 6.144 MHz, OSR 153. Code-domain,
   exact - compute with long records (no SPICE). NOTE: cosim runs EF3 (3rd
   order); RTL plan says 7th-order NS - reconcile order + stability first.
2. CLOCK JITTER: RTZ edges convert timing noise to charge error; error/sample
   ~ I_cell*n_active*sigma_t/T. Two flavors: (a) white jitter (broadband ->
   in-band 1/OSR share), (b) close-in phase noise of OCXO (folds directly).
   Experiment: perturb PWL edge times with given sigma_t (10ps/1ps/0.1ps rms),
   measure in-band floor vs sigma_t -> spec the OCXO + reclock flops.
3. REFERENCE/RAIL NOISE: cell current is set by rail + Rref; rail noise
   modulates ALL active cells coherently (scales with signal - multiplicative).
   Experiment: inject known noise PSD on the rail B-source, measure in-band.
4. THERMAL: cell resistors + rload + I/V stage. Analytic: 64 cells' noise
   contributions + output network. Verify R and topology from bom.md.
5. 1/f AND EX-NOISE of Si1555 cascodes: LTspice models may not include 1/f -
   check model cards; if absent, budget analytically from datasheet.
## Measurement-floor caveat
16k-period gates read to ~-112 dB; >128 dB verification needs either longer
gates (65k+), noise-free-difference methods (paired runs +/- injection), or
analytic extrapolation. Plan experiments as DIFFERENTIAL (with/without
injection) so the deterministic part cancels.
## Experiment queue
- N1: code-domain floor of the SHIPPING NS config (order, dither, 24-bit in)
- N2: jitter injection sweep (sigma_t = 10/1/0.1 ps white) on gate-71 deck
- N3: rail-noise injection sweep on gate-71 deck
- N4: analytic thermal/1-f budget spreadsheet from bom.md values

## Rounds 72-75 - VOLTERRA GENERALIZATION GAP: ROOT CAUSE + TWO FIXES (2026-07-26)
- Gate 72 (c3 kernel, BIN=17 in-band 6.375k, seed 106): HD2 -101.0 / HD3 -102.4
  dBc - 17dB worse than gate 71's BIN=37 result. Gate 73 (-7dB drive, BIN=37):
  all harmonics <= -105 (floor -75.4), HD3 -127.2 - amplitude robustness OK.
- ROOT CAUSE (TRAP 4): the ideal-popcount of the gate-72 stream shows HD2 -99.0
  dBc = the kernel INJECTS -99dBc of predistortion at BIN=17 where the plant's
  own HD2 is only ~-103 (held-out 68c). The stat/firw nuisance decomposition of
  the raw kernel action was computed ON RECORD 68a (BIN=37) ONLY - it is
  STREAM-DEPENDENT, and subtracting a BIN=37-derived split from a BIN=17 stream
  leaves residual STATIC nonlinearity content -> over-injection at any other
  tone frequency. Gate 71 worked because decomposition matched its own BIN.
- FIX A (R74): NUALL=1 in volterra_id2.py - decompose raw action on ALL FOUR
  records stacked (BINs 37/37/17/11) so the stat/firw split is BIN-independent.
  Kernel saved as cosim68c3j. Code-domain precheck at BIN=17 (seed 106):
  injected HD2 -103.5 (was -99.0, now matches plant), HD3 -115.0 (was -100.9),
  HD4 -120.6, HD5 -110.5. Gate 74 = SPICE confirmation, running.
- FIX B (R75): two new ID records with fresh independent seeds - 75a BIN=5
  (1.875k, seed 107), 75b BIN=27 (10.125k, seed 108), static-LUT streams via
  dpd_study.py. Will refit with EXTREC=1 NUALL=1 (kernel cosim68c3je) and
  gate at BIN=17 if Fix A alone is insufficient.
- TRAP 5 (tooling): first gate-74/75a/75b runs were INVALID - gen_cosim41.py
  still templated from bfdac_cosim39.cir (pre-R54 plant: no 100R gate-stoppers,
  C_q4 22n). Gate 74 read HD2 -83.9/HD3 -80.9 = the codes-23-28 oscillation +
  bias memory, not a DPD result. Generator fixed to template from
  bfdac_cosim72.cir (current plant); all three re-run.
- GATE 74 (Fix A, cosim68c3j kernel, BIN=17, seed 106, CORRECT plant):
  **HD2 -118.0 / HD3 -124.9, HD4-8 all <= -117.9 dBc.** Generalization gap
  CLOSED - matches gate 71's BIN=37 numbers. Root cause was the 68a-only
  nuisance decomposition, exactly as diagnosed.
- Records 75a/75b (static-LUT plants): 75a BIN=5 HD2 -115.1 / HD3 -123.7;
  75b BIN=27 HD2 -99.4 / HD3 -104.4 - plant distortion rises with frequency,
  consistent with the R62 signature.
- Fix B refit (6 records, BINs 5/11/17/27/37/37, EXTREC=1 NUALL=1 CUBIC=1,
  kernel cosim68c3je): held-out validation passes on EVERY record incl. the
  fresh-seed fresh-BIN pair (75a pred/meas -113.2/-113.2, 75b -99.0/-99.0).
  Kernel dyn-action out-of-band mixing -136.1 dBc. Gates 76 (BIN=23 UNSEEN
  frequency, seed 109) + 77 (BIN=37 worst case, seed 110) running as the final
  frequency-generalization cross-check.
- GATE 76 (cosim68c3je, BIN=23 = 8.625k UNSEEN in ID, seed 109): HD2 -117.1 /
  HD3 -120.7, HD4-8 <= -114.9 dBc. GATE 77 (BIN=37 worst case, seed 110):
  HD2 -122.1 / HD3 -116.4, all <= -110.7 (all harmonics OOB above 20k).
- **VERDICT: frequency generalization CONFIRMED. Gates 71/74/76/77 (BINs
  37/17/23/37, four different unseen seeds) all read every harmonic <= -116 dBc
  in-band-relevant, <= -110 dBc everywhere. Distortion campaign CLOSED.**
- SHIPPING KERNEL: cosim68c3je (39-term Volterra-2/3, lags 0-5 quad / 0-3
  cubic) + BIN-independent stat/firw split (NUALL). CALIBRATION IMPLICATION:
  per-board ID protocol MUST use records at >=4 tone frequencies spanning the
  band with independent dither seeds, and the nuisance decomposition MUST be
  computed jointly on all records (stream-dependent otherwise - TRAP 4).

## Noise campaign N1 - CODE-DOMAIN FLOOR (utils/noise_n1.py, 2026-07-26)
- RTL reconciliation: noise_shaper_7th_order was REPLACED in Round 30 by
  noise_shaper_ef3 (placeholder 7th-order FIR had NO DC zero). dac_dsp_core.sv
  ships EF3 + dem_sort = exactly the cosim config. No discrepancy.
- Shipping NS floor (EF3 + TPDF, 6.144MHz, 1M-sample records, Kaiser b38 +
  mainlobe excl, 4 seeds x 2 drives -1/-60dB): **147.5-148.0 dB re -1dBFS
  fund = 25-26 nVrms of the 245 nVrms (128dB) budget - ~1% of noise power.
  Drive-independent. N1 CLOSED: quantization is a negligible budget line.**
- Methodology note: first pass with rect window read one seed at 107dB - the
  R37 edge-leakage artifact of shaped OOB noise, NOT an idle tone (Kaiser
  reading for that seed: 147.3dB). Welch/hann equally unusable (98.5dB
  leakage-limited). Kaiser b38 is mandatory for all noise-floor readings.
- NEXT: N2 jitter injection sweep (sigma_t = 10/1/0.1ps white on RTZ edge
  times, gate-77 deck, differential with/without comparison), N3 rail-noise
  injection, N4 analytic thermal budget from bom.md.

## Noise campaign N2 - JITTER INJECTION (gen_cosim78.py / jitter_n2.py, 2026-07-26)
- Method: gate-77 deck with shared RTZ window sources pwa/pwb replaced by PWL
  trains, per-edge white gaussian jitter common to all 64 cells (reclock-flop
  model). DIFFERENTIAL readout pavg(78x)-pavg(77) cancels all deterministic
  content - not limited by the single-gate -81dBc sensing floor.
- Results (in-band 20Hz-20kHz, re -1dBFS fund 0.62Vrms, budget 245nVrms):
  sigma 10ps: 9.10 uVrms (96.7dB). sigma 1ps: 1.61 uVrms (111.7dB).
  sigma 0 CONTROL: 0.90 uVrms (116.7dB) = PWL-grid/solver reproducibility
  floor, NOT jitter. Floor-corrected slope: **~0.9-1.3 uVrms in-band per ps
  of white edge jitter** (matches analytic estimate ~6uV at 10ps within 4dB;
  in-band spectrum ~+5-8dB above flat-white share - signal-modulated).
- SPEC DERIVED: to hold the jitter line <= 100 nVrms of the 245 nV budget,
  **total white edge jitter (OCXO broadband + reclock flop additive) must be
  <= ~80-110 fs rms**. Achievable: clean reclock FF (NB7V52M/SY89871-class,
  30-100fs additive) + low-noise OCXO; close-in OCXO phase noise folds
  separately (not covered by this white-jitter sweep - N2b if needed).
- N2 CLOSED. Remaining: N3 rail-noise injection sweep, N4 analytic
  thermal/1-f budget from bom.md.

## Noise campaign N3 - RAIL/REFERENCE SENSITIVITY (gen_cosim79.py / rail_n3.py)
- Method: gate-77 deck, DC source replaced by B-source with 997Hz+9973Hz test
  tones; differential pavg(79x)-pavg(77); LS fit at tones + fund+/-tone
  intermod sidebands.
- vcc15 (+15V rail, 10mV tones): sens -121.6 to -134.6 dB V/V (all components
  < 9nV at diffout). **Cascode isolation makes the +15V rail a non-line: any
  ordinary LDO suffices.**
- V_ref (1.25V cell-current reference, 1mV tones): DOMINANT path. At 997Hz:
  direct 0.083 V/V + multiplicative sidebands at fund+/-f 0.113 V/V each
  (RSS 0.18 V/V); rolls -20dB/dec above the R_bias/C_q4 pole (100R+10uF,
  159Hz; tone2 9973Hz reads -41dB, confirming slope).
- Integrated: in-band rms = ~40 x e_n(vref) for flat e_n -> to keep the line
  <= 100nV of 245nV budget, e_n(vref) <= 2.5nV/rtHz - NOT practical for a
  reference+divider. FIX: raise C_q4 10uF -> 220uF (pole 159Hz -> 7.2Hz,
  x22 attenuation) -> spec relaxes to ~55nV/rtHz, trivially met
  (ADR445-class). Verification gate 79c (C_q4=220uF, same injection) running.
- Prior-art check (N4): rtz_noise.py 2026-07-12 already establishes thermal
  floor ~138dB (~78nVrms) - to be re-verified against current deck values
  (750R tails, 28R load) as N4.
- GATE 79c (C_q4 10uF -> 220uF, same V_ref injection): sidebands at 997Hz
  -44.7 dB V/V (was -18.9) = 25.8dB improvement, matching the 22x pole shift
  (159Hz -> 7.2Hz). **N3 CLOSED. Design action: C_q4 = 220uF; V_ref spec
  relaxes to e_n <= ~55nV/rtHz for a <=100nV budget line (ADR445-class +
  divider trivially meets it). CAVEAT: kernel cosim68c3je was identified on
  the 10uF plant - re-run ID records + verification gate after adopting
  220uF before any further distortion work.**

## Noise campaign N4 - ANALYTIC THERMAL BUDGET (utils/thermal_n4.py)
- Structural: p-side conducts k cells, m-side 64-k -> 64 tails ALWAYS active
  -> tail thermal line is code-independent.
- Line items at diffout (duty 6/8): tails 64x750R 0.91 nV/rtHz -> 129 nVrms
  (132.6dB); cascode shot (degeneration-suppressed, gmRt~22) 19 nVrms
  (149dB); 2x28R load proxy 136 nVrms (132.1dB). Core total 188 nVrms =
  129.3dB - passes 128dB but consumes 59% of budget power. NOTE: the 28R
  loads are a cosim proxy; real I/V virtual ground removes that line (I/V
  stage gets its own budget). Core-only (tails+shot): 130nV, 132.5dB.
- The old 'thermal floor ~138dB' note (2026-07-12) was optimistic vs the
  as-built 750R/0.75mA plan. Headroom exists via larger Rt (needs vee
  headroom) if the output-stage budget demands it.
- Open deck-idealized items to spec in hardware: 2x50mA padding sources
  (degenerated mirrors, Rdeg for <=50nV line), replica-FF current sources.
- **NOISE CAMPAIGN N1-N4 COMPLETE.** Budget stack (245nV total): thermal core
  130 + I/V stage TBD + jitter <=100 (80-110fs spec) + V_ref <=100 (220uF fix)
  + quantization 26 + rails ~0. RSS core+jitter+ref+quant = ~193nV -> ~2dB
  margin before the I/V line.

## Round 80 - PLANT FREEZE v80 + FINAL ID CAMPAIGN (utils/patch_v80.py, 2026-07-26)
- v80 plant = cosim72 + C_q4 220uF (N3 fix) + padding as degenerated BJT
  mirrors (Qpad/286R to vee15, ~50mA; replaces ideal I sources). Sanity gate
  80 (75b stream, BIN=27): HD2 -98.7 / HD3 -105.7 vs 75b -99.4/-104.4 -
  no new distortion signature. PLANT FROZEN.
- TRAP 6 (tooling, caught before any fitting): first 80a-f record streams
  were generated with dpd_study.py DEFAULT LUT (cosim40_inl.npy - pre-R54
  plant measurement). Injected ~-83 dBc of static HD3, identical across
  seeds/BINs (the deterministic tell). Verified by exact stream reproduction:
  the R68/75 records used cosim55lut_inl.npy (R55 averaged LUT). All six
  streams regenerated with cosim55lut_inl.npy; wasted batch killed.
  PROTOCOL NOTE: dpd_study.py LUT argument must ALWAYS be explicit; consider
  removing the stale default.
- ID records 80a-f: BINs 37/37/17/11/5/27, seeds 111-116, static-LUT streams
  (cosim55lut), v80 decks. Refit = volterra_id2.py V80=1 NUALL=1 CUBIC=1 ->
  kernel cosim80c3j; then dpd_volt embed + verification gates (unseen seeds,
  incl. unseen BIN).
- ID records 80a-f measured; frequency signature matches R62 (80a/b HD2 -95.7
  ~= 68a/b). Joint fit V80=1 NUALL=1 CUBIC=1: held-out HD2/HD3 within
  0.1-0.7dB on all six records.
- TRAP 7 (fit conditioning): RIDGE=0 fit passed held-out validation but the
  kernel carried 74.6mV of nuisance-space static content (2.2x the 68c3je
  kernel); embed gates 81/82 read a FLAT ~-98 dBc floor at ALL harmonics
  (R69-class signature - null-space directions of the in-band-projected fit
  are unconstrained and blow up). RIDGE sweep 0/1e4/1e6/1e8: held-out
  predictions IDENTICAL to 0.1dB, |static| 74.6mV -> 365uV, dyn rms 33 -> 14.6
  uV at 1e8. PROTOCOL: always fit with RIDGE=1e8-class shrinkage and check
  |static| of the raw-action decomposition BEFORE embedding (sane: <1mV).
  Kernel cosim80c3j re-saved with RIDGE=1e8 (max|q| 4.24 ucode/unit^2, was
  493). Gates 81 (BIN=23 unseen, seed 117) / 82 (BIN=37, seed 118) re-running.
- GATE 81 (cosim80c3j ridge kernel, BIN=23 UNSEEN in ID, seed 117): HD2 -113.0
  / HD3 -112.8, HD4-8 <= -112.4 dBc. GATE 82 (BIN=37 worst case, seed 118):
  HD2 -118.0 / HD3 -115.0, HD4-8 <= -115.4 dBc.
- **V80 CAMPAIGN CLOSED: frozen plant (C_q4 220uF + BJT padding mirrors) +
  kernel cosim80c3j certified - every harmonic <= -112 dBc incl. an unseen
  frequency and unseen seeds, matching the pre-freeze 76/77 numbers. The N3
  reference fix and hardware-realistic padding cost NOTHING in distortion.
  SHIPPING CONFIG: v80 plant + cosim55lut static LUT + cosim80c3j Volterra
  kernel (39 terms, RIDGE=1e8).**

## Round 83-85 - CAL TOLERANCE SIMS (Step 6.5, v80 plant, BIN=37 worst case, 2026-07-26)
- Gate 83 (kernel x1.1, seed 119): HD2 -118.5 / HD3 -119.7, HD4-8 <= -104.6.
- Gate 84 (kernel x0.9, seed 120): HD2 -114.9 / HD3 -118.3, HD4-8 <= -106.2.
- Gate 85 (.temp 45, 27C kernel+LUT, seed 121): HD2 -104.4 / HD3 -105.5,
  HD4-8 <= -111.4.
- **CONCLUSIONS: (1) kernel amplitude accuracy is NOT critical - +/-10%
  mis-scale costs <= 4 dB and every harmonic stays <= -104 (core <= -114);
  cal fit precision is not the limiter. (2) Temperature drift IS the
  limiter: +18C with a cold cal costs ~13-14 dB on HD2/HD3 (to -104/-105).
  Error amplitude ~linear in dT -> +/-5C window around cal temp holds
  ~-115 dBc class. RECAL SPEC (feeds 6.6): either regulate/settle chassis
  to within +/-5C of cal temp before critical listening, or store a
  temperature-indexed kernel (2-3 cal temps, interpolate). Factory cal at
  the enclosure's steady-state operating temp, not bench-cold.**

## Round 86-89 - STEP 6.6 DECISION EXPERIMENT: recal-at-temperature (2026-07-27)
- Q: does a FULL cal performed AT 45C restore 27C-class performance at 45C?
  (If yes -> temperature-indexed cal table is viable; if no -> thermal
  regulation is mandatory.) Staged cheapest-first.
- STAGE 1 (static): 54lut/54lut2 chop decks re-run with .temp 45 (~6 min
  each; utils/patch_temp.py adds .temp to any gen_cosim41 deck). 45C LUT
  (cosim86lut_inl.npy = avg of both runs): max|INL| 6.7ppm - same magnitude
  as 27C, but DECORRELATED from the 27C LUT (corr -0.17; delta 4.0ppm rms
  vs 1.4ppm run-to-run repeatability = real drift). Cell gain -32.71 vs
  -30.98 mV/cell = +5.6%/18C (~0.31%/C, Vbe/mirror tempco).
- STAGE 2 (gate 86, 45C plant, 45C LUT + 27C KERNEL, BIN=37 seed 122):
  HD2 -106.2 / HD3 -104.7 - only ~2dB better than gate 85 (stale
  everything). Static LUT refresh alone does NOT recover the loss ->
  the 13dB temp hit lives in the DYNAMICS (kernel shape, not just the
  5.6% gain scale - gates 83/84 proved +/-10% scale is benign).
- STAGE 3 (full 45C re-ID): records 86a-f (BINs 37/37/17/11/5/27, seeds
  123-128, streams from the 45C LUT, decks at .temp 45). Record signature:
  HD2 -92.7/-93.3 @BIN37 vs -95.7 at 27C (same shape, ~3dB hotter). Fit
  V86=1 NUALL=1 CUBIC=1 RIDGE=1e8 -> kernel cosim86c3j: held-out within
  0.5dB/0.9-16deg on all six, |static| 475uV (<1mV TRAP-7 gate), dyn
  action -138.7 dBc.
- VERIFICATION GATES (45C plant, 45C LUT + 45C kernel):
  Gate 87 (BIN=23 UNSEEN, seed 129): HD2 -112.2 / HD3 -117.1, HD4-8 <= -113.5.
  Gate 88 (BIN=37 worst, seed 130):  HD2 -115.4 / HD3 -119.9, HD4-8 <= -109.1.
  == 27C reference class (gates 81/82: -113.0/-112.8, -118.0/-115.0).
- **STEP 6.6 ANSWER: recal AT temperature FULLY restores performance.
  Temperature-indexed cal table (static LUT + Volterra kernel per temp
  point) is VIABLE; thermal regulation is NOT required. Note the static
  LUT decorrelates across 18C, so the table must index BOTH the LUT and
  the kernel - a kernel-only table would leave the ~4ppm static residue.**
- dT LADDER (BIN=37 worst case, 45C cal = cosim86lut + cosim86c3j):
    dT=0    (gate 88, .temp 45):   HD2 -115.4 / HD3 -119.9
    dT=4.5  (gate 90, .temp 40.5): HD2 -112.8 / HD3 -114.4
    dT=9    (gate 89, .temp 36):   HD2 -105.4 / HD3 -115.3
    dT=18   (gate 85, 27C cal):    HD2 -104.4 / HD3 -105.5
  HD2 loss is NOT linear in dT (R85 conjecture wrong): ~2.6dB at 4.5C,
  ~10dB at 9C, then saturates. +/-4.5C of a cal point holds the -112 dBc
  class; +/-9C does not (-105).
- **STEP 6.6 DECISION (final): temperature-indexed cal table, NO thermal
  regulation. Table = static LUT + Volterra kernel per cal temp, spacing
  <= 9C (worst-case distance 4.5C -> every harmonic <= ~-112 dBc),
  nearest-point selection (interpolation not needed at that spacing and
  untested). Requires a temp sensor AT THE CELL ARRAY (board NTC; FPGA
  die temp is a poor proxy for the discrete cells). Expected cell-temp
  range ~25-50C -> 3 factory cal points (e.g. 27/36/45C) = 3x(64-entry
  LUT + 39-term kernel + stat[64] + FIR[16]) per channel in QSPI -
  trivially small. Recal advisory flag if sensor leaves table range.
  Feeds Step 6.3 (kernel register file gains a temp index) and Step 6.1
  SOP (cal repeated at 3 chamber temps after burn-in).**

## Round 91-94 - PASSIVE REPLICA-FF RATIFIED (utils/gen_cosim91.py, patch_passive.py, r92_records.ps1, 2026-09-09..11)
- Q: can the ideal B-source replica drive (krep*N*pw into the cascode-gate
  replica MOSFETs) be built from real parts without losing the gate-88 class?
- NETWORK (leg b, ratified): each reclock FF output (Q for the m-rail, Qbar for
  the p-rail - both exist on SN74LVC1G74) -> 10k into one summing node per
  replica; 156R shunt to 5.94V bias, 50pF node C (tau ~4ns); 2SA1036K PNP V-I
  (35.3R degeneration, emitter rail 7.2V) sources 51.9..98.6mA into the
  diode-connected replica MOSFET. Second cascode gate (casb2) FIXED at 4.37V.
  THAT-array PNP rejected (beta collapse at 100mA, +/-20mA base current, bus
  p-p 35mV). Rs=1k rejected (6.4W bias network); Rs=10k = 0.64W.
- Gate 91a (both replicas passive) vs 91b (bus only, casb2 fixed), STALE 86 cal:
  -103.7/-100.0 vs -103.0/-100.4 -> a==b, second replica dropped (-2 PNP
  chains, -128 R, -1.2W/ch). Stale-cal reading is NOT the verdict (cf gates
  85/86) -> full R86-protocol recal on the leg-b plant.
- STAGE 1 (54lut/54lut2 at 45C, patched v80 + passive -> cosim92lut_inl.npy):
  max|INL| 4.05ppm (86lut 6.7), gain -32.7121 mV/cell IDENTICAL to 86lut,
  delta vs 86lut 2.8ppm rms (real; repeatability 0.92). Static plant untouched.
  NOTE: the R86 LUT decks were still pre-v80 (ideal padding); 92lut is the
  first LUT on the true v80 padding - no visible effect.
- STAGE 3 records 92a-f (BINs 37/37/17/11/5/27, seeds 131-136): HD2 ~3dB
  BETTER than 86 records, but a NEW HD3 term at -101..-104 dBc (86: -114..-120)
  = odd-order, replica-path mechanism (node lag / PNP gm law). Fit V92=1
  NUALL=1 CUBIC=1 RIDGE=1e8 -> kernel cosim92c3j: held-out <=0.1dB / <=2deg on
  all six INCLUDING the new HD3; |static| 432uV, dyn rms 15.4uV. Deterministic,
  <=5-sample memory, cubic-representable -> DPD removes it.
- VERIFICATION GATES (45C plant, 92lut + 92c3j):
    Gate 93 (BIN=37 worst, seed 137): HD2 -125.6 / HD3 -123.8, HD4-8 <= -106.5
    Gate 94 (BIN=23 UNSEEN, seed 138): HD2 -121.7 / HD3 -121.6, HD4-8 <= -120.9
  vs gate 88/87 (ideal replica): -115.4/-119.9, -112.2/-117.1. **PASS - the
  passive replica-ff is ratified for the schematic (leg b, Rs=10k, 2SA1036K).
  HD2/HD3 are 6-10dB better than the ideal-replica gates; HD7 -106.5 at BIN=37
  sits on the NS/DEM popcount floor for that stream (ideal popcount HD7 -105).**
- Power (per channel, deck rail currents): cells 0.06W, loads+cascodes 1.1W,
  padding 1.7W (1.43W of it in the two 286R -> pad from -5V saves ~1.3W/ch,
  rails item), replica MOSFETs 0.4W, replica V-I + bias 1.2W (leg b), vfr sink
  0.26W constant (I_p+I_m code-independent). ~4.2W/ch class vs 6.65W in the
  ideal-replica deck.
- TRAP 8 (tooling): SIX parallel LTspice -b runs on the 16-core box took 33h
  and were still <60% done (each solver spins 2-3.5 cores; oversubscription
  ~70x slowdown). Two at a time = 22min each. NEVER run more than 2.
- TRAP 9 (tooling): rtz_fft39.py CACHES cosim<tag>_pavg.npy and reuses it
  blindly. Analysing a partial/killed raw poisons the cache for the finished
  rerun (92d/e read HD2 -38/-20 dBc; fit held-out off by 40dB). Delete
  _pavg.npy whenever a raw is regenerated.
- Files: gen_cosim91.py (leg a/b explorer, deck 88 base), patch_passive.py
  (applies leg-b network to ANY v80 deck incl. thermometer-gated LUT decks),
  r92_records.ps1 (stage-3 driver; MUST be throttled to 2 runs - TODO),
  q91_check.py / q91_quick.ps1 (8us quick-look with rail powers),
  volterra_id2.py V92 record set. Cal artefacts: cosim92lut_inl.npy,
  cosim92c3j_{Q,pairs,stat,firw}.npy.

## BENCHMARK: dCS Vivaldi APEX - STATUS + PARITY CAMPAIGN (2026-09-12)
- dCS published/measured (spec sheet; Stereophile APx500, 6V out, 600R):
  residual noise better than -113 dB0 (20-20k unweighted); spurious
  < -105 dB0; L-R crosstalk -115 spec / >125 dB measured (113 at 20k);
  THD+N 0.00026% (-112 dB) at 1 kHz FS; HD3 -127 dB (highest harmonic);
  19+20k IMD 2nd-order difference -130 dB; >= 20-bit resolution.
- BFDAC as of gates 93/94 (SIMULATION, analog core, 45C, -1dBFS):
  HD2 -125.6/-121.7, HD3 -123.8/-121.6 = parity class. THD RSS -114 dBc at
  8.6k, but HD4-8 are on the 16k-record popcount floor (measurement-limited).
  Noise budget (N1-N4) core RSS 193 nV = -131 dB0 with I/V stage, 1/f, PSU,
  PCB NOT modelled. Jitter spec 80-110 fs white. Unaddressed: 1 kHz all-in-band
  THD, IMD, close-in phase noise, crosstalk, I/V stage noise.
- DECISION: complete the simulation set to high confidence of >= dCS on every
  published line BEFORE hardware. Then schematic -> hardware test.
- CAMPAIGN (one LTspice run at a time where >22 min; max 2 concurrent):
  [x] P1  Gate 95: 1 kHz-class THD, M=65536, BIN=11 (1031.25 Hz), seed 139,
          92lut+92c3j, HD2..HD8 all in band (94 min, 1 core).
          RESULT: HD2 -122.1, HD3 -122.1, HD4 -124.8, HD5 -124.4, HD6 -136.0,
          HD7 -125.3, HD8 -122.6 dBc -> THD (RSS HD2-8) = -115.5 dBc.
          vs dCS: THD+N -112 (BFDAC better by 3.5 dB before noise is added);
          HD3 -127 (dCS better by 5 dB). Kernel generalizes to 1 kHz although
          no ID record was below 1.9 kHz. NOTE gen_cosim41/dpd_volt take M
          from env; .tran is derived from M (was hard-coded from v72 - a 65k
          gate would have silently truncated at 16k).
  [x] P2  IMD: 19+20 kHz two-tone at -3 dBFS peak (dCS -130 at 1 kHz
          difference). dpd_volt BIN2 env (equal tones, peak sum = AMPDB);
          gate 96 = bins 51/53 at M=16384 (19.125/19.875 kHz; f2-f1 750 Hz,
          2f1-f2 18.375k, 2f2-f1 20.625k), seed 140, 92lut+92c3j. Readout
          utils/imd_read.py (LS basis of all <=3rd-order products - single
          FFT cannot resolve products 2 bins from the tones: Kaiser leakage).
          Code-stream floor f2-f1 -117.5 dB re peak.
          RESULT (analog, re -3 dBFS peak): f2-f1 (750 Hz) -129.4 dB;
          2f1-f2 (18.375k) -126.0; 2f2-f1 (20.625k) -126.0; all >= 2nd-order
          sums/harmonics above 38 kHz <= -121. vs dCS f2-f1 -130: PARITY.
          Both 95/96 are single-seed; the -122..-129 class is ~4-6 dB above
          the corrected-stream popcount floor, so they are analog-limited.
  [x] P3  Clock phase noise (N2b) - utils/pn_n2b.py (analytic) + gate 97
          (validation cosim, gen_cosim97.py / pn_read97.py).
          MECHANISM: both RTZ pulse edges are retimed from the same 49.152 MHz
          clock 6 cycles (122 ns) apart. Common slow edge displacement tau(t)
          leaves pulse WIDTH (charge) untouched, only moves POSITION =
          time-warp s(t - tau): sidebands 2*pi*f_sig*tau_rms re tone. Width
          error = tau(t_fall) - tau(t_rise): PN weighted by 4 sin^2(pi f Tw),
          -3 dB at 1.37 MHz -> ONLY THE BROADBAND FLOOR (>~1 MHz) MATTERS.
          Close-in (1/f^3, 1/f^2) PN of any audio-grade XO: ~170 fs rms
          <=20 kHz -> -179 dBc @1k, -153 dBc @20k. NOT a budget line. OCXO
          vs XO is irrelevant here (OCXO buys ppb stability, not floor).
          CLOCK CANDIDATES (no OCXO/XO was ever captured in bom.md - only the
          two frequencies): Crystek CCHD-957-25-45.1584/49.152 (user pick,
          XO, +/-25 ppm, ~82 fs 12k-20M, floor ~-169 - VERIFY on datasheet);
          NDK NZ2520SDA audio grade per NDKT02-00008 (-158 @1k, -172 @100k,
          43 fs; the per-frequency sheets carry a worse generic table);
          Taitien OX-U (floor -173). Osc-only width jitter: 81 / 57 / 51 fs.
          FINDING - THE TREE, NOT THE OSCILLATOR, SETS THE LINE: common path
          adds LMK00304 51 fs + 2x LMK1C1108 20 fs = 58 fs (verified R30) ->
          common line 109 nV (CCHD-957) / 90 nV (NZ2520SDA). The per-cell
          SN74LVC1G74 additive jitter is NOT datasheet-spec'd (bom open item
          #10, "0.2-1 ps, bench-verify"); it is independent per cell so it
          enters at ~sqrt(64)/40 = 0.2x the common sensitivity: 200 fs ->
          44 nV, 400 fs -> 88 nV, 1 ps -> 220 nV. Total jitter line:
          118-246 nV (CCHD-957), 100-238 nV (NZ2520SDA) over the FF range.
          **The 100 nV allocation needs per-FF <= ~200 fs AND the -172 floor
          part; with the 245 nV total budget (thermal 130 + ref 100 + quant
          26 = 166 RSS) the jitter line may take <= 180 nV -> per-FF <= ~0.6
          ps with CCHD-957. LVC1G74 additive jitter is now the single most
          important unmeasured number in the noise budget; if the bench
          says > 0.6 ps, fall back to an ECL FF (MC100EP52 class, ~0.2 ps
          spec'd) with a level shifter, or accept the line.**
          Gate 97 RESULT (21 min): gate-93 deck, all edges displaced by
          50 ps * sin(2 pi 1125 Hz t), differential vs 93: fund+/-1125 Hz
          sidebands -112.8 / -112.8 dBc vs time-warp prediction -113.2
          (0.4 dB); charge-modulation model (-73.8) ruled out by 39 dB.
          Per-bin differential sensing floor -146 dBc. MODEL VALIDATED:
          close-in clock PN is position-only; only broadband floor + per-FF
          additive reach the output.
          DECISIONS (2026-09-13, user): (1) keep the LMK00304 mux + LMK1C1108
          tree as designed (the OE-wire-OR alternative would save ~51 fs /
          ~20 nV; simplicity preferred). AD9558/LMK048xx-class PLL cleaners
          REJECTED: their -150..-160 floors are 10-20 dB worse than the XO
          and the floor is the only thing that matters. (2) Oscillator:
          Crystek CCHD-957-25 primary (user), NDK NZ2520SDA (NDKT02-00008)
          second source; both to bom.md s1 as Y301/Y302.
          (3) SN74LVC1G74 additive jitter handling: (a) design the FF
          environment - full-swing >=3 V/ns clock edges from the LMK1C1108
          leaf, per-FF ferrite + local decoupling from a dedicated low-noise
          3.3 V rail (delay sensitivity ~50-100 ps/V -> <=1 mV rms rail
          noise = ~0.1 ps); (b) bench-measure first (bom open item #10 ->
          FIRST hardware-test gate item, breakout: 1 LMK1C1108 + 10 LVC1G74
          + intended decoupling); (c) BOM hard spec <= 0.6 ps rms additive,
          fallback MC100EP52 / NB7V52M-class + level translator (Round 29
          costing exists); (d) pin the independence ratio by cosim.
          Perspective: even at 1 ps the total is ~297 nV = -126 dB0, still
          13 dB better than dCS's -113 dB0 - a margin question vs our own
          128 dB target, not a benchmark question.
          Gate 98 RESULT (142 min; gen_cosim98.py / jitter_n2c.py): gate-93
          deck, 64 cells x own pwa_i/pwb_i PWL (Q/Qb share the FF clock
          edge), sigma 10 ps independent per cell and edge; differential vs
          93: in-band 1.93 uVrms raw, 1.71 uV floor-corrected (0.9 uV N2
          control) = 0.171 uV/ps -> INDEPENDENCE RATIO 0.155 (paper 0.20).
          Per-FF line: 200 fs 34 nV, 400 fs 68 nV, 600 fs 103 nV, 1 ps 171 nV.
          Budget consequence: jitter line <= 180 nV with CCHD-957 common 109
          nV leaves 143 nV for the FFs -> **per-FF additive <= 0.84 ps**
          (NZ2520SDA: common 90 -> 156 nV -> <= 0.91 ps). BOM spec set to
          <= 0.8 ps (0.6 ps = comfortable). At 1 ps worst case total noise
          is ~270 nV = -127.2 dB0. P3 CLOSED; pn_n2b.py updated to 0.155.
  [ ] P4  Crosstalk: 2-channel deck stub (shared rails + reference + reclock
          bus), victim channel at digital zero, aggressor -1dBFS 1k/20k;
          target <= -120 dB. Board-level parasitics as parameters (rail
          impedance, mutual C between blades).
  [~] P5  I/V + output stage design + noise budget (0.69 Vrms core -> 2/6 V
          balanced; the 28R proxy loads are removed). Must hold the total
          <= 245 nV (128 dB) incl. 1/f of the chosen op-amps; then re-run
          gate 93-class on the combined core+I/V deck.
          DESIGN (2026-09-16/19, utils/iv_n5.py, utils/gen_iv5.py): per
          rail transimpedance whose summing node = col node held at the
          SAME 7.0 V DC it sits at today (plant-faithful; C_col 12 nF kept
          as RTZ slam absorber). OPA1612 (+in = 7.0 V ref) + BUF634A in
          the loop; Rf 270R || Cf 1.3n (450 kHz, = the old 28R||12n pole),
          BOTH from the buffer output; R_off from a feed rail into the
          summing node supplies the cascode DC. FS +/-31.5 mA (+/-28
          codes) -> 6.0 Vrms balanced DIRECTLY from the I/V (per-side
          +/-4.25 V pk). Stage 2 = 600R tap string on the existing K1/K2
          level relays (6/4/2 V) + OPA1612 unity buffer.
          DC FACTS (gate-99 probe caught the first pass wrong): the cells
          SINK from col, so for a 0 V output R_off must carry the cascode
          DC PLUS the 26 mA Rf current (7 V/270R); and the plant DC is
          asymmetric (unselected cells steer into bus_minus): I_p = 68,
          I_m = 80 mA at midcode -> I_off 94/106 mA, R_off_p != R_off_m.
          NOISE (28R domain, 20 Hz-20 kHz), analytic iv_n5.py, TI
          macro-model .noise agrees to 4% (symmetric test case 88.8 vs
          92.9 nV; NPAR=2 80.3 vs 82.3):
            feed +15 V, out 0 V : R_off 85/76R, I/V 137 nV -> stack 262 = 127.5 dB0
            feed +15 V, out 7 V : R_off 118/100R, I/V 115 -> 252 = 127.9 (needs diff stage 2)
            feed +15 V, NPAR=2  : I/V 117 -> 253 = 127.8
            feed +24 V, out 0 V : R_off 181/160R (1.6/1.8 W), I/V 93 -> 242 = 128.2
            feed +36 V, out 0 V : R_off 309/274R (2.7/3.1 W), I/V 76 -> 237 = 128.4
            feed +36 V, NPAR=2  : I/V 70 -> 235 = 128.5
            (pad 50 -> 10 mA, PLANT CHANGE, +15 V: I/V 104 -> 247 = 128.0)
          The feed-rail voltage is the lever (noise ~ sqrt(I_off/dV) and
          e_n*I_off/dV); stack uses the V_ref 100 / jitter 150 BOUNDS, so
          realistic totals are ~10-15 nV lower. LESSONS: (a) e_n sees
          R_off || Rf - noise gain 2.4-4, not 1; (b) Cf from the OP-AMP
          output lets the BUF634A input-current noise reach the output
          (+36 nV RSS) - Cf must hang on the buffer output (sim 100 -> 93).
          DECISION PENDING (user): R_off feed rail (+24 V recommended
          minimum; 4 resistors x 1.6-1.8 W per stereo unit) vs accept
          127.5-127.9 dB0 on +15 V. Gate 99 launched 22:01 on the +24 V
          variant (R_off only sets DC; distortion result is rail-agnostic).
          TOOLING TRAP 10: bfdac_iv5t.cir (3 ms .tran, 2 ns step, reltol
          1e-5, TI macro-models) ran >3 days / 10 GB raw without finishing
          - macro-models + RTZ edges collapse the timestep. gen_iv5.py now
          has a subprocess timeout and a 300 us/10 kHz tran; the gate-99
          deck will use a BEHAVIORAL amp (cosim24-style gm/C integrator +
          slew limit, GBW 40 MHz) for distortion, TI models for .noise only.
          iv5t status 2026-09-21: 434 CPU-h, raw 18.9 GB, sim time reached
          2.297 us of 3000 us (0.08 %), last 1000 records at ZERO time
          advance -> stalled in a timestep-collapse loop, will never
          finish. (Progress check recipe: parse the last record's time
          from the .raw tail - LTspice -b streams points as it goes; low
          RSS is normal.)
          GATE 99 RESULT (BIN=37, 92lut+92c3j baked into the code, +24 V
          variant, 25 min): analog HD2 -98.8 / HD3 -118.1 / HD4 -115.5 /
          HD5 -110.7 / HD7 -106.7 vs gate 93 -125.6 / -123.8 / <= -106.5.
          The ideal-popcount readout shows the baked pre-distortion at
          HD2 -95.6 / HD3 -99.8: on the 28R plant it cancelled to -125.6;
          on the I/V plant (col held at fixed Vds) the plant's own HD2 has
          a different magnitude/phase, so the 28R-identified kernel no
          longer cancels. => THE KERNEL DOES NOT TRANSFER; gate 99 is not
          a valid A/B. Required: re-run the ID campaign (r92_records.ps1
          record set + LUT + volterra_id2 fit) on the P5 plant, then a
          93-class gate. Positive: HD7 (popcount floor) unchanged, col
          residual +/-35 mV, DC lands as designed (probe 99s).
  [~] P6  1/f: cascode MOSFET + PNP replica + V_ref 1/f corner not in the
          LTspice models - analytic budget line (datasheet e_n curves) in
          thermal_n4.py; verify V_ref/C_q4 pole covers it.
          utils/flicker_n6.py (2026-09-19). NEW MECHANISM: C_bus 47 nF on
          each cascode source turns ANY gate (casb) voltage noise into
          output current, i = e_g*wC_bus = 0.48 A rms per V/rtHz white
          over 20 Hz-20 kHz (x2.9 with a 100 kHz 1/f corner). Lines (28R
          domain): M5 channel 8, MR diode 9, replica chain (ns1 78R
          Thevenin + FF/5.94/7.2 rails through the 2SA1036K, gain 0.07
          V/V) 31, vfr 20 nV/rtHz x 5% p/m mismatch 14, padding 2x286R
          (v80, N4-flagged) 43 -> P6 total 56 nV. SPECS: independent
          per-side casb noise <= 1.6 nV/rtHz white-equivalent per 30 nV
          line; vfr (common) <= 31 nV/rtHz at 5% mismatch. Si1555 1/f
          corner is NOT spec'd (100 kHz assumed) - bench item. casb2
          (4.37 V, top cascode) sees only device C -> non-line.
  [x] N7  FULL-PLANT SPICE .noise gate 100 (2026-09-21, utils/gen_noise100.py):
          gate-93 deck made static (cells 1..32 selected, RTZ window held
          ON), 28R proxies replaced by the P5 I/V (behavioral amp - the TI
          macro-models fail the 64-cell DC op point - with OPA1612 e_n/i_n
          injected by resistor-noise copiers; Cf on the buffer output), all
          references/rails given spec'd white e_n via copiers (V_ref 55,
          vfr/casb2/5.94/7.2 20, FF rail 15, V_VG 10 nV/rtHz). .noise
          V(diffout) 20 Hz-20 kHz, 28R domain, ~3 min each. Jitter 150 and
          quant 26 added analytically (time-domain lines).
          BASELINE (v93 plant, V_VG 4 V, +15 feed): SPICE 212.5 nV ->
          total 261 nV = 127.6 dB0. Breakdown (RSS over the 64 cells):
          tails 64x750R 144 (static ON; RTZ-duty-weighted ~130), THAT tail
          BJTs 55 (base shot 40 + rb 28 + collector shot 26), OPA e_n 73,
          R_off 67, **Qpad BJT mirrors 65 (base shot noise Ib=0.5 mA, NOT
          in the analytic budget)**, Q5551 steering pairs 45 (base shot),
          Rf 45, Rpad 286R 43, **Rg5 100R gate stoppers 27 (4kTR on casb x
          wC_bus - P6 mechanism confirmed in SPICE)**, bleed 910R 24.
          Common-mode rails (vfr, casb2, 5.94, 7.2, FF, V_ref, V_VG) read
          0.00 in the perfectly symmetric static deck - they cancel
          differentially; the mismatch leak stays analytic (P6: ~20 nV).
          VARIANTS (all with jitter 150 + quant 26):
            +MOSFET pad (Si1555, same 286R)          202.2 -> 253 nV = 127.84
            +Rg5 100 -> 10R                          200.6 -> 252 nV = 127.88
            +V_VG 3 V (+15 feed, R_off 141R)         197.2 -> 249 nV = 127.98
            V_VG 7 V, +24 V feed (R_off 170R)        193.0 -> 246 nV = 128.09
          READING: the SPICE gate lands 0.1-0.5 dB below the 128 dB0 target
          in every configuration; the differences between the rail/V_VG
          options are <= 0.25 dB. Static-ON tails overstate the core by
          ~14 nV (duty), which alone brings the +15 V / V_VG 3 V / MOSFET
          pad / Rg 10R case to ~128.0. The stack is dominated by things
          the I/V rulings do not touch: tails 130-144, jitter 150 (bound,
          FF 0.6 ps), OPA e_n 73, R_off 67. DECISIONS THIS ENABLES:
            (a) padding = MOSFET (or high-beta/Darlington) mirror - free
                65 nV; plant change but code-independent DC only, re-ID
                needed anyway for the I/V plant.
            (b) Rg5 10R (or bypass casb) - free 27 nV.
            (c) V_VG 3-4 V on +15 V is within 0.1 dB of the +24 V rail:
                NO new rail needed (reverts P5's 7 V choice to the July
                architecture's low summing node).
            (d) remaining headroom must come from jitter (oscillator/FF
                bench numbers) or a lower-noise front amp (NPAR=2: -13 nV
                on e_n) - not from the I/V DC network.
          CLOSURE RUNS (DUTY/MIS knobs added; cell groups Rt/Q/QS scaled by
          the 6/8 RTZ duty from the per-group .raw breakdown; MIS applies
          +5% to the m-side R_off, C_bus, R_f, Rg5 so the common-mode rails
          leak differentially). Ratified plant (MOSFET pad, Rg5 10R, V_VG
          3 V, +15 V feed, R_f 270):
            symmetric:      197.2 static-ON -> 180.1 duty -> 235.8 nV = 128.45 dB0
            5 % mismatch:   203.7 static-ON -> 186.4 duty -> 240.6 nV = 128.28 dB0
          Leak with 5 %: vfr 28 nV (P6 analytic 14 at R_off-only mismatch;
          the SPICE case also skews C_bus and Rg5), all others < 10.
          RESULT: 128.3 dB0 with jitter at its 0.84 ps bound, 4 nV under
          the 245 nV target. At 0.6 ps FF jitter (jitter line ~120 nV):
          ~128.9 dB0. Remaining unmodelled: MOSFET/PNP 1/f (P6 analytic
          56 nV line already inside the copier e_n specs), PSU/PCB.
  [x] RULINGS RATIFIED 2026-09-21 (user, after N7):
          1. V_VG = 3 V -> CORRECTED TO 4.0 V the same evening: the gate-100
             .op shows mid_p = 2.998 V (casb2 4.37 - Vgs 1.37 @ 74 mA), so
             V_VG 3 V puts M6 in triode (mid_p pulled to 2.86 V, Vds 0.14 V);
             at 4 V M6 has Vds 1.0 V (Vgs-Vt 0.27). Noise at 4 V, ratified
             plant, duty-weighted: 238.7 nV = 128.35 dB0 sym / 243.5 nV =
             128.17 dB0 at 5 % mismatch - still under 245 nV. USER ACK
             2026-09-21 22:05 -> V_VG = 4.0 V is the ratified value.
             2. R_f = 270R direct to 6 Vrms balanced, no
             line V-stage. 3. R_off feed = +15F (NO +24 V rail; P5's 7 V
             proposal withdrawn). 4. Padding mirror = Si1555 MOSFET (or
             equivalent no-base-current device); Rg5 = 10R. NPAR=2 front
             amp NOT designed in - dual-package footprint reserved as a
             jumper-level fallback if bench FF jitter lands > 0.7 ps.
          NEXT: re-ID campaign (R92 records) on the ratified P5 plant, then
          gate 93-class A/B, then P7/P8.

  [ ] P7  Long-record noise floor: 65k+ gate at digital silence and at
          -60 dBFS (dCS "20-bit resolution" test), Kaiser b38 readout.
  [ ] P8  Consolidated comparison table (sim vs dCS, line by line, with the
          measurement-floor caveats stated) -> go/no-go for hardware.
  [ ] TODO SCHEMATIC (hardware-test prerequisite): capture the ratified
          analog channel - 64 cells (750R tails, Si1555 double cascode, THAT
          NPN steering), v80 padding mirrors (pad from -5V per rails item),
          passive replica-ff (leg b: 64x10k sum, 156R/50pF node, 2SA1036K V-I,
          35.3R, 7.2V rail, casb2 fixed 4.37V), C_q4 220uF reference filter,
          reclock FF bank (SN74LVC1G74 x64, Q/Qbar), I/V stage (P5), rails
          (+15/-15/+8/+7.2/+5.94/-5, 3.3V logic), board NTC at the cell array
          (temp-table cal). Deliverables: KiCad schematic + bom.md reconcile +
          netlist-vs-LTspice-deck cross-check script.

## Step 5.1 — FIRST FULL VU13P SYNTHESIS (2026-07-27)
- TOOLING TRAP: two Vivado installs on this machine. 2025.2.1 CANNOT check
  out the license for xcvu13p ("feature Synthesis ... not found") even with
  XILINXD_LICENSE_FILE set and the FlexLM server up. **2026.1
  (C:\AMDDesignTools\2026.1, source Vivado\settings64.bat) is the correct
  version** — license (CORE tier, INCREMENTs versioned 2027.06, expires
  27-jun-2027, served 2100@localhost) checks out fine there. Always:
  cmd /c "call C:\AMDDesignTools\2026.1\Vivado\settings64.bat && vivado ...".
- RUN 1 (synth51.log): SYNTH_OK, 0 errors, 0 critical synth warnings, ~40 min.
  UTILIZATION (NUM_MACS=1024): LUT 148.8k (8.6%), FF 195.4k (5.7%),
  DSP 2062 (16.8%), URAM 512 (40%), BRAM 5.5 (0.2%), IOB 177/702.
  TIMING: all intra-clock setup MET — dsp_clk 280.87 MHz WNS +0.31 ns
  (762k endpoints). FAILURES were all inter-clock CDC paths
  (clk_200m<->dsp_clk, i2s_bclk->dsp_clk, cell_clk->ff_clk hold).
- ROOT CAUSE: create_generated_clock with -master_clock/-divide_by but no
  -add is REJECTED (CRITICAL WARNING 12-672) -> dsp_clk/cell_clk kept their
  auto-derived names (dsp_clk_unbuf/cell_clk_unbuf) and every
  set_false_path referencing dsp_clk/cell_clk silently matched nothing.
  FIX: name-only rename idiom on the MMCM output pins:
  create_generated_clock -name dsp_clk [get_pins u_clk_gen/u_mmcm/CLKOUT0].
  Also fixed BITSTREAM.CONFIG.CONFIGRATE 33 -> 31.9 (not a valid US+ enum).
- RUN 2 (synth51b.log): SYNTH_OK, 0 errors, 0 critical warnings. All CDC
  exceptions now apply. **SETUP TIMING MET: WNS +0.309 ns, TNS 0** (763k
  endpoints, dsp_clk @ 280.87 MHz). Utilization unchanged (LUT 8.57%).
  Remaining hold: (a) intra-dsp_clk THS -24.3k ns over 355k endpoints at
  WHS -0.095 — normal pre-route estimate, the router fixes hold; (b)
  cell_clk->ff_clk WHS -0.785 on the 128 cascode output ports vs the
  virtual ff_clk (output window -max 2.5 / -min -1.5). RTZ tolerates
  +/-5 ns pulse position, so the -min value is reviewable; defer to
  Step 5.2 implementation where clock insertion delays are real.
- STEP 5.1 DONE. Next: Step 5.2 (implementation run: opt/place/route on
  the synth_top.dcp checkpoint), still pending MIG IP for DDR4.

## Round 101 - RE-ID ON THE RATIFIED P5 PLANT (utils/patch_p5.py, r101_records.ps1, 2026-09-21)
- patch_p5.py: applies the ratified P5 plant to ANY v80+passive deck (LUT
  chop, record, gate): 28R proxies out, behavioral OPA1612-class I/V (cosim24
  recipe, GBW 40M / 27 V/us / Aol 1e6, ideal buffer), Rf 270 || Cf 1.31 nF,
  R_off 133/116 from +15 (68/80 mA midcode DC, out DC 0), V_VG 4.0, Rg5 10R,
  Si1555 MOSFET pad (gate 0.6 V -> ~50 mA). diffout = (out_m - out_p)*28/Rf
  so it FALLS with code like the proxy did (rtz_inl_full sign, rtz_fft39
  domain, dpd_volt GAIN_V -0.031 all unchanged). NOTE gen_cosim99 had the
  opposite sign (out_p - out_m) -> its kernel embed was sign-inverted; one
  more reason gate 99 was not a valid A/B.
- STAGE 1 (54lut_t45p5 / 54lut2_t45p5 = the R92 LUT decks + patch_p5, 7-9
  min each): gain -32.7147 mV/cell (92lut -32.7121: domain preserved to
  0.01 %). max|INL| 25.8 ppm vs 4.05 on the 28R plant - a smooth QUADRATIC
  bow (0.031 ppm/code^2, cubic-fit residual 1.4 ppm), run-to-run 0.96 ppm
  rms / corr 0.995 -> real and static. Mechanism (hypothesis): the amp
  cannot follow the RTZ waveform (9.7 V p-p at 6.1 MHz vs 27 V/us), so
  C_col 12 nF absorbs the ripple and the slew-limited (tanh) loop servos
  the AVERAGE; the mean col-node error is ripple-amplitude (code) dependent
  -> even-order static term. Exactly what the static LUT exists to remove;
  the dynamic part (if any) is the kernel's job - records decide.
  cosim101lut_inl.npy = avg of both runs.
  OPEN (P5 design): quantify col ripple; consider C_col 47 nF (ripple /4)
  and check the loop with the summing-node C (Cf/Rf 450 kHz pole).
- STAGE 3: r101_records.ps1 (records 101a-f, BINs 37/37/17/11/5/27, seeds
  151-156, streams from cosim101lut_inl.npy, throttled to 2 solvers).
  ~30 min per record (I/V nodes; R92 was 22). Record signature (SPICE,
  static LUT only): HD2 -110.5/-111.6 (BIN 37) .. -120 (BIN 5) vs R92
  ~-96: the virtual ground removes the load-nonlinearity HD2. HD3 -96.3/
  -97.5 @37, -100 @27, -104..-107 @17/11, -114 @5 - the R92 odd-order
  replica-path term (~-101..-104) is ~4 dB hotter at high BIN and strongly
  frequency dependent (dynamic). HD4+ <= -117.
  FIT (V101=1 NUALL=1 CUBIC=1 RIDGE=1e8) -> cosim101c3j: held-out HD2/HD3
  within 0.3 dB / 0.5 deg on ALL six (best fit so far; R92 was 0.1 dB/2
  deg). |static| 334 uV (<1 mV TRAP-7), |fir| 18.5 uV/unit, dyn rms 20.5
  uV, dyn-action floor -142 dBc. Deterministic and cubic-representable.
- GATES launched 23:52 (101lut + 101c3j, patch chain + patch_p5, .temp 45):
  gate 102 = BIN 37 seed 157 (worst, direct A/B vs gate 93 -125.6/-123.8),
  gate 103 = BIN 23 seed 158 (UNSEEN bin, vs gate 94 -121.7/-121.6).
- GATE RESULTS (38/33 min):
    Gate 102 (BIN 37): HD2 -115.8 / HD3 -119.6; HD4-8 -109.7..-121 (ideal
      popcount of the same stream -104.9..-116.4 -> HD4+ measurement-limited)
    Gate 103 (BIN 23): HD2 -119.5 / HD3 -115.5; HD4-8 -108.2..-127.6
      (popcount floor -107.8..-112.6)
  vs proxy-plant gates 93/94: -125.6/-123.8 and -121.7/-121.6.
  READING: the DPD TRANSFERS to the P5 plant (record 101a -110.5/-96.3 ->
  gate -115.8/-119.6: HD3 -23 dB, HD2 -5 dB), i.e. the ratified plant is
  calibratable and lands in the -116..-120 dBc class at 45C. But it is
  6-10 dB (HD2) / 2-6 dB (HD3) short of the 28R-proxy gates. The residue
  is the I/V stage's own dynamic error: the slew-limited loop (27 V/us vs
  a 9.7 V p-p demand at 6.1 MHz) leaves a code-dependent col-node
  ripple (gate-99 probe: +/-35 mV with C_col 12 nF) whose average error is
  not a memory-5 cubic Volterra (same mechanism as the 25.8 ppm static bow,
  dynamic part). This is a real hardware effect, not a modelling artefact:
  the OPA1612 input stage would be overdriven by the RTZ ripple in exactly
  this way (classic DAC I/V problem; the fix is more summing-node C or a
  passive pre-filter, not a faster amp).
  PROPOSED NEXT (P5 design, ~45 min probe before a full 4 h re-ID):
  C_col 12 -> 47 nF (ripple /4, slew demand /4; Cf/Rf pole stays 450 kHz,
  noise gain at HF 36 -> loop crossover ~1 MHz, stable): rerun the two LUT
  decks + ONE BIN-37 record and compare the record HD3 (-96.3 now). If the
  dynamic HD3 drops >= 8 dB, run the full R101 protocol at 47 nF.
  USER (2026-09-22): "suspicious of the current architecture" -> run BOTH
  a full re-ID at 47 nF AND an alternative architecture, in parallel.

## Round 104/105 - TWO I/V PLANTS, FULL RE-ID EACH (utils/r104_105.ps1, patch_p5.py, 2026-09-22)
- 104 = ratified P5 TIA, C_col 12 -> 47 nF (patch_p5 CCOL=47n). Everything
  else as R101.
- 105 = ALTERNATIVE ARCHITECTURE (patch_p5 IVMODE=rload): passive R_load
  100R from +15 to col (col DC 6.8/5.7 V p/m, M6 Vds ~3.8 V), C_col 12 nF
  as the RTZ filter (RC 1.2 us), RC pre-filter 100R/10 nF (160 kHz), then
  ONE OPA1612-class difference amp (R1 2k / R2 5.4k, gain 2.7 -> 6 Vrms).
  The amp never sees the RTZ ripple (0.34 V p-p at col -> ~7 mV at vf).
  This is the 28R-proxy plant (best gates ever, 93/94) made real: a
  resistive load + a V-stage that only handles audio. Sanity 3 us probe
  (tmp105): converges, DC as computed. R1 was 200R first: loaded col by
  ~8 mA and skewed p/m gain -> 2k (loading < 5 %).
  CAVEAT: noise of 105 NOT verified. 2k/5.4k resistors alone are ~2.3
  nV/rtHz in the 28R domain = over the whole budget; if 105 wins on
  distortion the V-stage needs a low-noise realization (small R with a
  buffered col, or a discrete/paralleled front end) and a gen_noise100
  variant before ratification.
- Protocol per variant = R101: 2 LUT decks -> cosim<V>lut_inl.npy; records
  <V>a-f (BINs 37/37/17/11/5/27; seeds 161-166 / 171-176); fit V<V>=1
  NUALL=1 CUBIC=1 RIDGE=1e8 -> cosim<V>c3j; gates <V>g37 (seed 167/177)
  and <V>g23 (168/178). 2-solver throttle, variants interleaved, ~4.5 h.
  Driver log: LTspice\r104_105.log. Compare vs gates 102/103 and 93/94.
- DESIGN LOCK (user, 2026-09-23 22:07, after the acceptance-spec analysis):
  everything upstream of the I/V is LOCKED as ratified (64 BJT-steered
  cells 0.75 mA / 750R, Si1555 double cascode, casb2 4.37 fixed, passive
  replica-ff leg b, v80 padding as Si1555 MOSFET mirror, Rg5 10R, C_bus 47n,
  reclock FF bank, EF3 NS + dem_sort, temperature-indexed LUT + c3j kernel).
  The I/V topology is the ONE open item and is decided by R104/105 under
  the acceptance spec, with this pre-agreed rule:
    * 105 (passive load + filtered V-stage) is ADOPTED if its gates meet D1
      with >= 5 dB more HD2/HD3 margin than 104, provided a low-noise
      V-stage realization simulates >= 124 dB0 (gen_noise100 variant).
    * otherwise 104 (TIA, C_col 47n) if it meets D1 with margin and holds
      N1 at >= 126 dB0; else TIA at 12n (gates 102/103) stands as the
      fallback that already meets the MUST set.
  After the I/V decision: P2/P3/P7 re-run on the locked plant (D2/D3/L1),
  then P8 table and schematic capture.
  RESULTS (campaign done 01:36):
  104 (TIA, C_col 47n): LUT max|INL| 15.6 ppm (was 25.8 at 12n; bow /1.7),
    run-to-run 0.46 ppm. Records HD3 -98.9/-99.0 @37 (101: -96.3/-97.5),
    HD2 -107.7 @37. Fit within 0.3 dB / 1 deg (104e 2 dB - low bin).
    GATES: 104g37 HD2 -114.4 / HD3 -116.0 (HD4-8 -107.5..-118.7);
           104g23 HD2 -120.4 / HD3 -113.4.
    -> NOT better than 102/103 (-115.8/-119.6, -119.5/-115.5). 4x less
    ripple at the amp bought nothing at the gate. Meets D1 marginally
    (HD6 @37 -107.5 is popcount-floor limited, as in 102).
  105 (passive load + V-stage, 12n/10n): INVALID RUN - measurement
    protocol, not physics. The passive poles (100R*12n + 100R*10n, ~2.2 us)
    do not settle in the LUT chop's 20-period (3.2 us) discard: max|INL|
    55000 ppm, refdrift 328 mV -> garbage LUT -> records -47 dBc -> gates
    +5 dBc. Lesson (TRAP 11): any plant with passive time constants
    > ~0.2 us needs a longer chop dwell (stretch_lut.py, SEG 80+) and a
    kernel lag budget that covers the filter memory.
- DIAGNOSIS REVISED (probe_p5.py, 3 us node probes, 2026-09-24): the
  slew-limit story is FALSE. TIA 12n: amp diff input 48 mV p-p, output
  slew 6.8 V/us (limit 27); TIA 47n: 17 mV, 2.4 V/us; 105b (rload, 3.3n/1n):
  40 mV, 5.4 V/us. Nothing is slew-limited, and 104's 3x smaller input
  error changed the gate by 0 dB. So the -116..-120 residue is NOT the
  I/V. What else changed between gate 93 (-125.6/-123.8) and gate 102?
  The gate-100 NOISE rulings that were never distortion-gated:
    (4a) padding mirror BJT -> Si1555 MOSFET, (4b) Rg5 100 -> 10R.
  Rg5 100R was introduced in R54 precisely to kill a codes-23-28 cascode
  self-oscillation (probe std 38-52 uV -> 1.3 uV). 10R may have brought
  marginal ringing back = dynamic odd-order error = the extra ~5 dB raw
  HD3 seen in every R101/R104 record vs R92.

## Round 106 - ISOLATE THE RESIDUE (utils/r106_diag.ps1, probe_p5.py, stretch_lut.py, 2026-09-24)
- Record-level A/B, BIN 37 seed 151 (= 101a's stream), one chop deck per
  plant for its own static LUT. Compare raw HD2/HD3 to 101a (-110.5/-96.3)
  and 92a (~-96/-101..-104):
    106a TIA + Rg5 100            106b TIA + BJT pad
    106c TIA + Rg5 100 + BJT pad  (= gate-93 plant with only the I/V swapped)
    106d 105b: passive R_load 100 + V-stage, C_col 3.3n / C_vf 1n (tau 0.43
         us, amp sees 40 mV), LUT chop at SEG 80.
  ~80 min. Driver log LTspice\r106_diag.log. Decision: whichever variant
  recovers the R92 raw HD3 (<= -101) names the culprit; then a full re-ID
  (R101 protocol) on the corrected plant, and the noise ruling that caused
  it is re-examined under the acceptance spec (N1 has 8 dB of margin -
  the 27 nV Rg5 line and the 65 nV pad-shot line are affordable if they
  buy back the -125 dBc class).
  RESULTS (done 10:04; LUTs 106a/b/c/d max|INL| 11.6/20.8/10.4/9.8 ppm):
                              HD2      HD3     (BIN 37; HD2 at record level is
    101a TIA, Rg5 10, MOSFET  -110.5   -96.3    mostly the static-LUT residue
    106a TIA, Rg5 100         -103.5  -100.0    of that deck -> not a
    106b TIA, BJT pad         -124.8   -96.6    discriminator; HD3 is)
    106c TIA, Rg5 100 + BJT   -102.1   -99.6
    106d passive load+V-stage -101.4   -93.4    (105 done properly: WORSE)
    92a  28R proxy, Rg5 100   -95.9   -101.3   (92b -104.2: seed spread ~3 dB)
  READING:
  * Rg5 IS the plant change that matters: 100R recovers 3.7 dB of raw HD3
    (-96.3 -> -100.0), within the seed spread of the R92 records. The
    padding-mirror device is irrelevant to HD3 (106b = 101a) -> MOSFET pad
    stays (noise-better).
  * 106d CLOSES the alternative-architecture question: with a resistive
    load the col node moves +/-0.9 V with signal and the cascode Vds
    modulation shows up as odd-order error (-93.4, worst of all); the TIA's
    virtual ground is what makes the double cascode linear. Plus its noise
    was already over budget. I/V = TIA, final.
  * Rg5 100R noise line is 27 nV -> RSS with 245 nV = +0.05 dB. Ruling 4b
    (10R) bought nothing measurable and cost ~4 dB of HD3: REVERSED.
- R107 LAUNCHED 16:38 (r104_105.ps1 -Only 107): full R101 protocol on the
  ratified TIA 12n plant + Rg5 100R (MOSFET pad kept), seeds 181-188,
  kernel cosim107c3j, gates 107g37 / 107g23 vs 102/103 and 93/94. ~2.3 h.
  Open choice for the user: C_col 12n (ratified, drawn) vs 47n (halves the
  static bow 25.8 -> 15.6 ppm, 3x less amp error, neutral at the gate).
- R107 RESULTS (done 18:26, 1 h 55):
  LUT: max|INL| 11.7 ppm (was 25.8 with Rg5 10 - the "static bow" was
    half ringing), run-to-run 0.95 ppm.
  Records (static LUT only): HD3 -101.4/-100.2 @37, -104.9 @27, -107.2 @17,
    -126.4 @11, -118.2 @5 = the R92 class back exactly. Fit: held-out
    HD2/HD3 within 0.2 dB / 0.7 deg on all six (best ever); |static| 384 uV,
    |fir| 13.5 uV/unit, dyn rms 16.2 uV.
  GATES (45C, 107lut + 107c3j):
    107g37 (BIN 37): HD2 -121.4 / HD3 -127.1   (102: -115.8/-119.6; 93: -125.6/-123.8)
    107g23 (BIN 23): HD2 -119.1 / HD3 -124.8   (103: -119.5/-115.5; 94: -121.7/-121.6)
    HD4-8: -108.4..-121.0, every one AT OR BELOW the stream's own
    ideal-popcount floor for that bin (-102.3..-116.5): shaped quantization
    noise read in a harmonic bin, not analog distortion.
  -> HD3 recovers fully (better than the proxy gates), HD2 +5.6 dB @37.
  D1 CLARIFICATION (spec wording): harmonics are judged as analog-added
  distortion, i.e. relative to the ideal-popcount floor of the same stream
  at the same FFT length; a bin sitting on that floor is compliant. The
  16384-pt gate resolves ~-105..-115 dBc per bin of shaped noise; the
  long-record P7/P2 tests are what resolve HD4+ to the -120s.
- I/V AND PLANT LOCK - FINAL (2026-09-24): P5 TIA (V_VG 4.0, R_f 270 || C_f
  1.3 nF, R_off 133/116 from +15F, OPA1612 single), C_col 12 nF, Si1555
  MOSFET padding mirror, Rg5 100R (ruling 4b REVERSED), everything else as
  ratified 2026-09-21. schematic.html Fig. 3 rulings box + caption updated.
  Noise: +27 nV RSS -> 246 nV = 128.1 dB0 (N1 margin 8 dB). C_col 47n
  remains an available refinement (bow 15.6 vs 11.7 ppm now - the case for
  it is weaker with the ringing gone); not adopted.
  NEXT: D2/D3/L1 on the locked plant (P2 spur/long record, P3 19+20k IMD,
  P7 -60 dBFS level-flat floor), then P8 comparison table.

## Round 108 - ACCEPTANCE TESTS D2/D3/L1 ON THE LOCKED PLANT (utils/r108_p.ps1, floor_read.py, 2026-09-24)
- Launched 19:02, 2 solvers, ~3.2 h. All gates: locked plant (TIA 12n,
  Rg5 100R, MOSFET pad), 45C, 107lut + 107c3j.
    108  D3  IMD 19+20 kHz -3 dBFS peak, M 16384 bins 51/53 (gate-96 recipe,
             seed 190) -> imd_read.py. Proxy: f2-f1 -129.4, 2f1-f2/2f2-f1 -126.0.
    109  L1  -60 dBFS 1 kHz, M 65536 (seed 191) -> floor_read.py
    110  L1  digital silence, M 65536 (seed 192) -> floor_read.py
    111  D1/D2 -1 dBFS 1 kHz, M 65536 (gate-95 recipe, seed 193) -> rtz_fft39
             HD2..HD8 all in band. Proxy: -122.1/-122.1/-124.8/-124.4/-136.0/
             -125.3/-122.6 (THD -115.5).
- floor_read.py (new): Kaiser(beta 38) spectrum of the period-average
  stream in dB0 re FS sine for IDEAL popcount / ANALOG / ADDED (= analog -
  ideal, the L1 quantity); in-band 20 Hz-20 kHz integrated power excluding
  the fundamental mainlobe (+/-15 bins) and, when the fundamental is above
  -40 dBFS, the HD2..HD20 mainlobes too (the IDEAL stream carries the
  intentional predistortion harmonics); max remaining in-band bin = spur
  (D2). Detrends DC/linear/quadratic. Validated on gate 95: fund reads
  -1.0 dBFS. LIMIT: at 1 kHz / 65536 the harmonics are 10.9 bins apart, so
  the full-scale long record cannot resolve a between-harmonic floor
  (beta 20 leaves 1 bin) - D2 at full scale is read from the rtz_fft39
  harmonics + the IMD gate; floor_read is the -60 dBFS / silence tool.
  Note: in a noiseless transient the "floor" is deterministic (shaped
  quantization + DEM + analog glitch); L1 asks that ADDED be level-flat
  and spur-free, and that ANALOG at -60 == ANALOG at silence within 1 dB.
  RESULTS (done 23:43; floor_read fixed after the run: fund_ideal had abs()
  before the mean, and low-level gates now take the code->volt gain from a
  full-scale gate via GAIN_TAG=111 - a 5-code record's own fit read
  +0.0029 V/code vs the true -0.0327):
    D3  gate 108 (re -3 dBFS peak): f2-f1 -117.8, 2f1-f2 -114.3, 2f2-f1
        -115.5; all >= 2nd-order sums above 38 kHz <= -114.7.
        -> 2f1-f2 MISSES D3 (-115) by 0.7 dB. Proxy plant did -129.4/-126.0.
        IDEAL stream: f2-f1 -100.0 (107c3j injects a strong 2nd-order term
        that the plant cancels to -117.8 = only 18 dB of cancellation vs 30 dB
        at 1 kHz), 2f1-f2 -114.6 -> the analog -114.3 IS the injected
        predistortion, uncancelled: the kernel's 3rd-order memory terms are
        wrong at 19-20 kHz. The ID records stop at BIN 37 (13.9 kHz @16384);
        19-20 kHz is extrapolation.
    D1  gate 111 (-1 dBFS, 1 kHz): HD2 -128.9, HD3 -124.6, HD4 -113.0,
        HD5 -132.0, HD6 -113.1, HD7 -134.8, HD8 -115.7 dBc.
        -> HD2 best ever (95: -122.1); HD3 0.4 dB short of STRETCH; HD5/HD7
        excellent. HD4/HD6 MISS D1 (-115) by 2 dB, HD8 marginal.
        IDEAL stream HD4/6/8 = -113.9/-114.1/-113.6: the analog even
        harmonics are the code stream's own content, i.e. INJECTED by the
        static LUT 107lut_inl / kernel and NOT cancelled (plant has no such
        HD4/6/8). Gate 95 IDEAL HD4/6/8 -117/-131/-116 became analog
        -125/-136/-123 (cancelled) - the 92 LUT was right, 107lut is not:
        LUT noise / structure at the ~1 ppm level shows up as even-order
        predistortion. Digital-side fix (LUT averaging or regularisation),
        not a plant issue.
    L1  gate 109 (-60 dBFS): ANALOG floor -139.2 dB0 (2.5-20 kHz, fund lobe
        excluded), max bin -149.1 dB0 - spur-free. ADDED -140.8 dB0 (544 nV).
        gate 110 (silence, same mask): ANALOG -131.1 dB0, but it is ONE LINE:
        12.012 kHz at -131.3 dB0 (ADDED -132.3, IDEAL -148 there, IDEAL floor
        -145). Excluding the line the silence floor is ~-145 -> level-flat.
        -> L1 as written (1 dB) FAILS on the tone; D2 (-120) passes by 11 dB.
        DIAGNOSIS so far: the line is at 12011.8 Hz = fs/511.5, present in the
        CODE STREAM at -148 dB0 for every dither seed (192/301/302 offline
        via dpd_volt) and absent at -60 dBFS -> a deterministic modulator
        idle pattern (EF3 + LUT/kernel feedback, period 1023) that the plant
        amplifies 17 dB. Static cell mismatch is NOT the amplifier
        (utils/dem_tone.py: dem_sort selection x 0.2% mismatch gives -182
        dB0 at 12 kHz for idx / random / rotating tie-breaks). Open: which
        plant error follows the pattern (glitch/switching activity) and
        whether an input-referred dither or an idle-pattern breaker kills it.
  VERDICT R108: N1 met; D1 fails HD4/HD6 by 2 dB (LUT-injected); D3 fails
  2f1-f2 by 0.7 dB (kernel extrapolation); D2 met; L1 fails on one -131 dB0
  idle line in silence. All three misses are in the DIGITAL ID/DPD chain,
  none in the locked plant.

## Round 109 - DIGITAL-CHAIN FIXES (utils/r109_p.ps1, inject_scan.py, idle_scan.py, reorder_lut.py, 2026-09-25)
User: "both, queued" (re-ID + idle-tone hunt); target remains better-than-APEX.
- OFFLINE DIAGNOSIS 1 (D1 HD4/6/8): utils/inject_scan.py runs dpd_volt and
  projects the CODE STREAM on the exact harmonic bins (full-M, no leakage).
  107lut + 107c3j @1k -1dBFS: HD2..8 -99.2/-117.1/-114.3/-126.0/-113.5/
  -126.0/-113.9 = gate 111 IDEAL to 0.4 dB. Zero LUT + 107c3j: HD4/6/8
  -116/-115/-117 -> the KERNEL injects them, not the LUT (static 107lut alone
  gives HD4/6/8 -133/-121/-134; 2-chop LUT noise is -135..-141).
  Culprit = the one-hot STAT table (kernel static-content decomposition):
  107c3j stat has 8.7 uV rms non-polynomial roughness (92c3j: 3.1 uV) =
  4 ppm of span, sprayed as high-order predistortion the plant does not
  have. Replacing stat by a sine-visit-weighted cubic (kernel suffix w3)
  drops 2.0 uV rms roughness and gives injected HD2..8 -99.6/-116.0/-124.1/
  -121.7/-140.1/-121.9/-121.5 (HD2 moves 0.4 dB, HD3 1.1 dB).
- OFFLINE DIAGNOSIS 2 (D3): volterra_id2 V109=1 = records 107a-f + the gate-108
  two-tone record (bins 51/53; tuple BINs now supported, fund lobes of both
  tones dropped). Hold-out on 108 with the 107-only kernel explains only
  half its in-band residual (4.6 of 8.8 uV rms) -> 19-20 kHz WAS
  extrapolated. Joint fit -> cosim109c3j (hold-outs unchanged, dyn-action
  -137 dBc); + stat->cubic -> cosim109c3jw3: injected two-tone products
  f2-f1 -107.7, 2f1-f2 -116.2, 2f2-f1 -115.5 (107c3j: -102.5/-114.0/-114.5).
- OFFLINE DIAGNOSIS 3 (L1 12.012 kHz line): utils/idle_scan.py. The silence
  stream's ACTIVITY statistics (|dcode|, code^2, code(n)code(n-1)) all carry
  the fs/511.5 line 25-28 dB above their medians - the modulator's noise
  power is periodically modulated in the idle state (EF3 + kernel loop;
  numpy dither has no such period). Any plant error tracking activity
  (glitch charge, residual bow) becomes the tone; popcount shows it only at
  -148. Kernel-dependent: 92c3j moves it to 13.89 kHz. Breakers (code^2
  proxy line / median, baseline -106.6/-131.8): DITH x2 -139/-125 but
  in-band stream noise +9 dB (rejected); DCOFF +0.25 code -124/-131;
  DCOFF +0.5 code -128/-131 (worst bin 6 dB over median) -> DC offset breaks
  the pattern with no noise cost. -90 dBFS input: worst bin -113.8 @7.9 kHz
  (15 dB over median) -> level-dependent tones exist below -60 dBFS; L1
  must be gated at -90 too. dpd_volt knobs added: DITH, DCOFF.
- LUT: reorder_lut.py makes independent chop decks (schedule reshuffled,
  seed 43+N for lut<N>; rtz_inl_full generalised to the same rule).
- CAMPAIGN launched 11:28 (~4 h): 4 chops lut3..6 -> cosim109lut_inl.npy
  (6-chop mean); gates with 109lut + 109c3jw3:
    112 D1 -1 dBFS 1 kHz 65k | 113 D3 19+20k 16k | 116 L1 silence |
    114 L1 silence + DCOFF 0.5 (mechanism test vs 110) | 115 L1 -90 dBFS.
  LUT: lut3..6 max|INL| 9.95-11.01 ppm, 6-chop mean per-chop dev 0.59 ppm rms,
  mean differs from 107lut by 0.33 ppm rms -> cosim109lut_inl.npy.
- READOUT-FLOOR DISCOVERY (post-run, 19:30): the raw imd_read/rtz_fft39 LS on
  a DISCARD-truncated record is LEAKAGE-LIMITED by the ~-30 dBc shaped OOB
  noise: ~-109 dB re peak at M 16384 (two-tone) and ~-118..-125 dBc at
  M 65536 - seed-random, right where D1/D3 sit. The exact full-M FFT of the
  code stream is ALSO limited (~-120 dBc: the modulator state is not
  circular, start/end discontinuity). Verified: raw LS on the bare NS
  stream (zero LUT, zero kernel) reads -109 at 2f1-f2 while its full-M FFT
  bin is -147 (noise) - the "-109 injected IMD3" was the tool.
  FIX: utils/lp_ls.py - zero-phase Kaiser windowed-sinc lowpass (130 kHz,
  ~100 dB stopband, 2049 taps) applied before the LS in imd_read.py and
  rtz_fft39.py (default on; LP=0 = old behaviour). Sensing floor now -136 dBc
  (65k) / -128 dB (16k); results stable vs DISCARD 1024..4096 and fc 30-130k.
  imd_read also prints stream-vs-analog phasors per in-band product
  (plant-own = analog - stream).
  RE-READS with LP-LS: gate 111 analog HD4/6/8 -113.3/-112.9/-116.0 (real,
  injection confirmed: IDEAL -116.9/-111.6/-116.4); gate 108 2f1-f2 was
  -136.7 (NOT -114.3) and f2-f1 -130.4 -> D3 never failed; gate 96 -143.1/
  -140.1; gate 95 analog HD2..8 -119.7/-122.9/-128.9/-124.7/-145.3/-125.9/
  -125.5. inject_scan.py's two-tone numbers (full-M FFT) are floor-limited
  and void; its 1 kHz numbers at -114 were confirmed by LP-LS.
  RESULTS (LP-LS readouts):
    D1  gate 112 (-1 dBFS 1 kHz): HD2 -137.4, HD3 -131.5, HD4 -133.5,
        HD5 -137.6, HD6 -129.5, HD7 -138.9, HD8 -151.5 dBc. IDEAL stream
        -99.0/-122.4/-125.6/-129.2/-122.9/-132.1/-139.7 -> the plant cancels
        HD2 by 38 dB, HD3 by 9 dB, and the w3 stat fix removed the HD4/6/8
        injection. D1 (-115) MET by >= 14.5 dB; HD3 STRETCH (-125) MET by 6.5.
    D3  gate 113 (19+20 kHz -3 dBFS): f2-f1 -156.4, 2f1-f2 -136.6, 2f2-f1
        -139.3 dB re peak (IDEAL stream -106.1/-120.3/-120.6). D3 (-115) MET
        by 21 dB; dCS benchmark (f2-f1 -130) beaten by 26 dB.
    L1  gate 116 (silence, 109c3jw3): ANALOG floor -134.1 dB0, but again one
        line: 19.654 kHz -134.6 (IDEAL -137.4 there - the idle pattern moved
        with the kernel, as idle_scan predicted; plant adds only 3 dB now).
        gate 114 (silence + DCOFF 0.5 code): ANALOG floor -143.8 dB0, max bin
        -153.2 dB0 (at the 94.5 Hz-bin thermal density, -151). IDLE TONE
        KILLED; ADDED -141.6 dB0 = 498 nV.
        gate 115 (-90 dBFS, no DCOFF): ANALOG floor -136.9, max bin -143.3 dB0
        at 15.496 kHz (ADDED -140.3 same bin) - a level-dependent line 8 dB
        above the per-bin thermal density; 109 at -60 (old kernel): -139.2,
        max -149.1.
  VERDICT R109: N1, D1 (+stretch), D2, D3 all MET with >= 6.5 dB margin on
  the locked plant. L1: the modulator idle pattern is the last open item -
  a +0.5 code input offset removes it in silence (gate 114) but -60/-90 dBFS
  have not yet been gated WITH the offset (115 without it shows a -143 dB0
  line). System cost of the offset: 0.5 code = 0.78 % FS = ~150 mV DC at a
  6 Vrms output -> needs a DC servo / AC coupling in the output stage, or a
  different pattern breaker.
  NEXT: gates -60 and -90 dBFS with DCOFF 0.5 + 109c3jw3 (2 x 95 min); then
  P8 comparison table.

## Round 110 - L1 CLOSURE (utils/r110_p.ps1, idle_scan.py, 2026-09-25)
User: "both" - DCOFF gates + offline DC-free breaker scan.
- Gates launched 19:38 (109lut + 109c3jw3 + DCOFF 0.5): 117 = -60 dBFS,
  118 = -90 dBFS, M 65536 each. Readout floor_read GAIN_TAG=112.
- OFFLINE BREAKER SCAN (idle_scan.py, kernel 109c3jw3, 109lut, levels
  silence/-90/-60; 'worst' = max in-band bin over median per proxy, pure
  noise gives 8-10 dB):
    none           27.5/29.7/27.5 (silence, 19.65 kHz) | 17.6/20.5/18.0 (-90) | 10.7 (-60)
    DCOFF 0.5      10.4/10.4/ 8.9 | 9.2/8.8/8.7 | 6.5/8.2/8.1   <- clean in ALL proxies, all levels
    OOB 0.5 fs/2   no effect (28)          OOB 0.25 fs/2 no effect
    OOB 0.5 fs/4    8.8/23.6/10.9 | 8.6/13.9/7.4 | ok  <- popcount clean, SWITCHING still tonal; +0.5 code at 1.5 MHz
    OOB 0.5 fs/3   18.9/26.8/20.2  (no)
    HPD 0.25 ord2  14.9/24.8/17.7  (no)
    HPD 0.25 ord3   7.5/16.9/ 8.2 | 9.5/8.8/10.5 | ok, but in-band stream noise +9 dB, code rms 0.91
    HPD 0.5 ord3    all <= 8.8 but in-band stream noise +18 dB (-146 dB0/bin > thermal -151) -> rejected
  Noise cost of DCOFF 0.5: in-band popcount median -159.9 vs -164.5 dB0/bin
  (silence), +2 dB at -90, +3.5 at -60 -> integrated ~-137 dB0, 9 dB under
  the -128 thermal floor. VERDICT: the +0.5 code input offset is the only
  breaker clean in popcount AND switching at every level.
  Implementation options for the analog DC (0.5 cell = 16 mV at the TIA,
  ~150 mV at 6 Vrms): (a) DC servo in the output stage; (b) a fixed
  half-weight current cell permanently on bus_minus that nulls the offset
  exactly (no loop, negligible noise) - preferred, to be added to the deck
  and re-gated once in a later round.
  DC-null realisation added: patch_p5.py MIDCODE env (default 32) sizes the
  R_off pair for the mean code; MIDCODE=32.5 nulls the DCOFF 0.5 offset at
  the summing nodes with the existing resistors (no servo, no extra cell).
  Gates 117/118 ran with MIDCODE 32 (16 mV DC at diffout, linear TIA -> AC
  results unaffected); the shipping deck uses 32.5.
  RESULTS (floor_read, GAIN_TAG 112; per-bin thermal density at 94.5 Hz
  bins = -151 dB0; DONE 22:43):
    117 -60 dBFS + DCOFF 0.5: ANALOG floor -143.4 dB0, max bin -149.8 @19.37k;
        ADDED -142.9 dB0 (428 nV), max added bin -152.7.
    118 -90 dBFS + DCOFF 0.5: ANALOG floor -142.1 dB0, max bin -150.1 @18.71k;
        ADDED -141.9 dB0 (481 nV), max added bin -152.5.
    114 silence + DCOFF 0.5 (R109): ANALOG -143.8, max -153.2; ADDED -141.6.
  -> Pattern floor level-flat within 1.7 dB from silence to -60 dBFS, every
  max bin at/below the thermal per-bin density, 14-16 dB under the -128 dB0
  thermal floor. No level-dependent lines (115's -143 @15.5k is gone).
  VERDICT R110: L1 MET. With R109: N1, D1 (+HD3 stretch), D2, D3, L1 all
  met on the locked plant with the shipped digital chain =
  109lut (6-chop) + 109c3jw3 + DCOFF 0.5 (+ MIDCODE 32.5 in the deck).
  NEXT: P8 - dCS Vivaldi APEX comparison table; optional confirmation gate
  of the MIDCODE 32.5 deck (expected identical).

## P8 + SCHEMATIC BUILD-OUT START (2026-09-26)
- P8 DONE: p8_comparison.md - every simulable dCS line beaten (noise +15,
  THD+N +11, worst harmonic +2.5, IMD f2-f1 +26 dB); crosstalk (P4) is the
  only dCS line not simulated. Recommendation GO for schematic/hardware.
- TOOL DECISION (user): KiCad 9 for capture (scriptable text format, free
  review, layout houses take it natively and Altium imports it).
- STEP 1 DONE: utils/ref_netlist.py -> hw/ref_netlist.{json,md}: 964
  elements of cosim112 -> 64 identical cells (8 hw + 6 sim-only each, zero
  deviations) + 50 global hw elements in blocks cascode / replica_ff /
  padding / bus / reference / iv / rails_refs; sim-only = FF drive, the
  behavioural op-amp, probes. Interface nets bsN1d/bsN2d/qN/qbN/v_vg; dead
  nets vcc15/vp8/vfr2.
- STEP 2 DONE (partial): bom.md 3/4 rewritten to the locked plant, 5/6/10
  SUPERSEDED, 9 reference ladder updated; schematic.html status banner.
  hw/reconcile.md holds 6 OPEN items needing a ruling before drawing - the
  important one: deck base-drive levels 1.1/1.7 V vs bom 1.36-1.85 V (all
  ID/LUT/kernel work used 1.1/1.7 -> size the LVC1G74 network for those).
- STEP 3 DONE: KiCad 10.0.6 installed. utils/gen_kicad.py writes
  hw/kicad/bfdac_analog.kicad_{pro,sch} + cell/core/iv/refs sheets straight
  from hw/ref_netlist.json (cell drawn once, instanced 64x with per-instance
  refs Q/R1011.., hierarchical pins BS1D/BS2D/Q/QB; shared nets as global
  labels; OPA1612+BUF634A per bom 4; PWR_FLAG rail table on REFS).
  utils/kicad_xcheck.py: kicad-cli netlist -> endpoint partition vs deck:
  1300 hardware endpoints / 543 nets, PASS (caught one R_f/C_f pin swap).
  ERC: 0 errors; 260 isolated-label warnings = the 64x4 BSn1D/BSn2D/Qn/QBn
  root labels waiting for the FF sheet. PDF/SVG exported to hw/kicad/.
- RULINGS 2026-09-26 (user: "proposals accepted", hw/reconcile.md CLOSED):
  base network rs 1.35k / rp 301 -> VCM 1.345 V gives the deck's 1.10/1.70
  (Rth 246, 24 mA/ch sink, 3.4 mW/cell); EP52 rails struck; vp8/vfr2 not
  drawn; R_off 133/116; casb2 replica-derived; Cb -> 220 uF (deck).
  bom.md 1.2 / 2 / 9 updated.
- STEP 4 DONE: cell sheet is now the complete cell - SN74AXC1T45 (drawn
  with the LVC1T45 DBV symbol) -> SN74LVC1G74 (74AUC1G74 symbol) + FB/100n
  + PWR_FLAG -> rs/rp network -> 10 R stoppers -> DMMT5551 pair; hier pins
  D / CLK. Root: DAT01..64 on J1/J2 (placeholder 1x32), MCLK_FF on J3;
  REFS table gained V33FF / V18 / VCM / MCLK_FF. xcheck PASS (1300 ep /
  543 nets, 512 kicad-only cell parts = 8 kinds x 64), **ERC clean**.
- R111 (utils/r111_p.ps1 + patch_drive.py, 15:06-18:29): G1 real drive
  (Bq -> Rout 25 -> rs 1350 / rp 301 -> VCM 1.345, Rth 246) + G2 MIDCODE
  32.5 (R_off 132.4/116.4), shipping chain 109lut/109c3jw3/DCOFF 0.5.
    120 L1 -60 dBFS: ADDED -144.8 dB0, max bin -155.5 -> PASS (117: -141.9)
    119 D1 -1 dBFS:  ANALOG HD2 -90.4 / HD3 -111.4 / HD4..8 -121.5 -122.7
        -117.9 -129.4 -146.1 dBc  -> FAIL (112: -137.4/-131.5). IDEAL stream
        identical to 112 (-99.1/-122.1): the plant no longer cancels the
        stream HD2 (LUT/plant mismatch or new plant nonlinearity).
- R112 (utils/r112_p.ps1, launched 19:09): isolate. 121 = ideal drive +
  MIDCODE 32.5 + DCOFF 0.5; 122 = real drive only (MIDCODE 32, no DCOFF).
  Hypothesis: the 246 R Thevenin source makes the base waveform depend on
  the base-current pulse of the steering transistor (state-dependent edge),
  a plant change the 109 LUT was not identified on -> either re-run the
  ID/LUT campaign on the real-drive plant (hardware cal is in situ anyway)
  or lower rs+rp.
  R112 READOUT (22:31):
    121 ideal drive + MIDCODE 32.5 + DCOFF: HD2 -139.1 HD3 -127.5 HD4..8
        -134.4 -172.1 -130.0 -136.6 -154.0 -> G2 + DCOFF at full scale PASS
        (D1 and HD3 stretch met). G2 CLOSED.
    122 real drive only: HD2 -90.3 HD3 -112.5 HD4..8 -122.3 -124.8 -117.8
        -132.9 -144.4 -> reproduces 119. THE 246 R SOURCE ALONE IS THE
        FAULT. Not LUT mismatch (would sit near the stream's -99): the plant
        ADDS even-order error - the pair's own base-current / C_bc
        transients through 246 R move the edge with the code-dependent bus.
- R113 (utils/r113_p.ps1, launched 10:14 09-27): compensated divider, Cs
  across rs / Cp across rp with Cs*rs = Cp*rp (flat k, DC power unchanged,
  base sees 1/(jw(Cs+Cp)) ~ 13 R at 100 MHz). 123 = 22p/100p, 124 =
  47p/220p, both D1 -1 dBFS with MIDCODE 32.5 + DCOFF. Pass = 121 class.
  Fallback if caps don't cure it: lower rs+rp (Rth 50 R = 10 mA/output,
  ~1.3 W/channel - violates the bom 1.2 thermal constraint) or re-ID.
  R113 READOUT: 123 (Cs 22p/Cp 100p) HD2 -62.7 HD3 -109.0 HD4 -93.1 HD6
  -106.4 HD8 -99.7 -> MUCH WORSE; compensation caps REJECTED (the 30 ns
  divider tail does not settle inside the RTZ gap; the FF pin is slammed
  through 25 R into 18 pF). 124 readout pending at time of writing.
- ROOT CAUSE (utils/drive_inl.py, 2026-09-27 13:00-13:40): static INL probe
  - PWL selections -> DC (cells 1..N on), 24 periods, AVG(out_m-out_p) vs N,
  3 s per point instead of 95 min. Ideal plant (121) has a 11 ppm parabolic
  bow (HD2 proxy -94.9 dBc) that the 109 LUT linearises to -137. Results
  (max |INL| ppm FS / HD2 proxy):
    ideal 10 R drive             11.4 / -94.9
    real rs1350/rp301, Rout 25   34.1 / -84.8   (= gate 122 plant)
    + Cs22/Cp100                 37.7 / -83.9   (static same; 123 fails dynamically)
    Rth 123 / 62 / 25, Rout 25   30 / 27.5 / 25
    Rth 246, Rout 0/5/10/25/50   17.6 / 20.7 / 24.1 / 34 / 50  (0.65 ppm/R)
    Rth 25 or 1, Rout ~0         12.0 / 11.4  (= ideal)
    Rth 25, Rout 25, replica Rr1 tapped BEFORE Rout (sim-only)  12.1 (= ideal)
  => the bow is NOT the Thevenin resistance (246 R adds ~6 ppm). It is the
  FF OUTPUT RESISTANCE x base-network current (25 R x 1.18/0.81 mA = 30/20
  mV) corrupting the FF-pin levels that the PASSIVE REPLICA-FF sums through
  Rr1 (10k): the feedforward's gain/offset no longer matches the cell
  currents -> residual bus movement prop. to N -> quadratic INL. Gate 122's
  -90.3 dBc is exactly the ideal-identified LUT meeting a plant whose bow
  is 3x larger, i.e. LUT/plant mismatch, not a new dynamic nonlinearity
  (L1 gate 120 passed with the real drive).
  IMPLICATIONS: (a) the plant with the real drive is still a smooth static
  bow (34 ppm), well inside what the R101 ID/LUT protocol linearises (42 dB
  on the ideal plant -> expect HD2 ~ -125); in hardware the LUT is
  identified in situ so Rout is absorbed; Rout drift (~0.4 %/K) moves the
  bow by ~0.06 ppm/K - negligible. (b) The replica gain (Rsh) should be
  sized for the loaded FF swing, 3.3 - Rout*(I_hi+I_lo) ~ 3.25 V, and the
  LVC1G74 Rout (23-37 R from IOH/IOL) belongs in the deck. (c) Rth itself
  is a minor term - keep rs 1350 / rp 301 (power) unless the re-ID says
  otherwise.
- R114 (user: "setup the recal"; utils/r114_recal.ps1, launched 15:47
  09-27, ~5-6 h): variant 125 = locked plant + patch_drive. Stage 1: 4
  chops 54lut3..6_t45p125 -> cosim125lut_inl.npy; stage 3: records 125a-f
  (seeds 211-216, static LUT) + 125t two-tone 51/53 (109c3jw3 stream);
  fit volterra_id2 VREC=125 (new generic selector) NUALL CUBIC RIDGE 1e8 ->
  cosim125c3j, inject_scan STATFIT=3 -> cosim125c3jw3; gates 126 D1 / 127
  D3 / 128 L1 -60 at MIDCODE 32.5 + DCOFF 0.5. Pass = 121/113/120 class.
  RESULTS (DONE 22:32):
    LUT 125lut: 4 chops max|INL| 35.1-35.4 ppm (= drive_inl's 34), per-chop
        dev 0.57 ppm rms, differs from 109lut by 11.4 ppm rms (the Rout bow).
    Records 125a-f: static-LUT HD2 -99.8..-116.9 dBc (same class as 107a-f);
        125t two-tone plant-own f2-f1 -95.4.
    Fit 125c3j: hold-outs within 0.2 dB / 1.8 deg on all six single-tone
        records; two-tone hold-out resid 5.4 of 9.2 uV rms; dyn-action
        -136.4 dBc. 125c3jw3: stat roughness dropped 2.4 uV rms.
    D1  gate 126 (-1 dBFS 1 kHz, LP-LS floor -136.4): HD2 -128.3, HD3
        -135.1, HD4 -131.7, HD5 -133.8, HD6 -128.2, HD7 -140.7, HD8 -152.4
        dBc. D1 (-115) MET by 13 dB; STRETCH -125 MET on BOTH HD2 (+3.3) and
        HD3 (+10). (121 ideal drive: -139.1/-127.5; 119/122 old LUT: -90.)
    D3  gate 127 (19+20 kHz -3 dBFS, floor -128): f2-f1 -128.1 (floor),
        2f1-f2 -134.1, 2f2-f1 -137.1 dB re peak. D3 MET by 13 dB.
    L1  gate 128 (-60 dBFS + DCOFF 0.5): ANALOG floor -146.7 dB0, max bin
        -156.6; ADDED -142.8 dB0 (433 nV), max added bin -153.1. MET (120:
        -144.8 / -155.5; 117: -142.9).
  VERDICT R114: with the REAL base drive (LVC1G74 Rout 25 -> rs 1350 / rp
  301 -> VCM 1.345) and the shipping deck (MIDCODE 32.5 + DCOFF 0.5), the
  re-identified chain 125lut + 125c3jw3 meets D1 (+both stretches), D3, L1.
  G1 CLOSED: the hardware base network stands as drawn; the bow it adds is
  static and is calibrated out in situ. Shipping digital chain is now
  125lut (4-chop) + 125c3jw3 + DCOFF 0.5. hw/reconcile.md + bom 1.2 updated.
  P8 revised (p8_comparison.md): worst harmonic margin +2.5 -> +1.2 dB,
  THD+N +11 -> +10 dB; the 19+20 kHz f2-f1 line now reads -128.1 (= the 16k
  LP-LS sensing floor; 125t record -128.3) vs dCS -130 -> UNRESOLVED, not
  lost. HD2 -128 is the LUT residual of the 34 ppm real-drive bow.
  OPTIONAL follow-ups: (a) 65k two-tone gate to resolve f2-f1 (~95 min);
  (b) 6-chop LUT or a 2nd-order-aware static fit to pull HD2 back toward
  the ideal-drive -137.
- R115 (user: "run the spice simulations before schematic build";
  utils/r115_p.ps1, launched 12:38 09-28, ~3.5 h): A = gate 129, 65k
  two-tone 19+20 kHz -3 dBFS (bins 204/212, 125lut + 125c3jw3, MIDCODE 32.5)
  -> imd_read floor ~-134 to resolve f2-f1. B = 8 more chops (lut, lut2,
  lut7..12) on the 125 plant -> cosim125lut12_inl.npy (12-chop mean, LUT
  noise 0.29 -> 0.16 ppm rms), kernel unchanged, gate 130 = D1 -1 dBFS 65k
  with the 12-chop LUT (vs 126 HD2 -128.3).
  READOUT (DONE 16:28): 129 sensing floor -134.6: f2-f1 -127.3 (REAL, not
  floor; dCS -130 -> -2.7 dB), 2f1-f2 -137.7, 2f2-f1 -139.6. 130 (12-chop)
  HD2 -124.3 / HD3 -132.4 / HD4 -142.8 / HD5 -140.7 / HD6 -129.1 -> HD2 did
  NOT recover (4 dB worse than 126). Diagnosis: 12-chop bow identical to
  4-chop (0.0519 ppm/cell^2), so chop noise is not the limiter; the residual
  2nd-order line is a few-% mismatch of the LUT bow predistortion (stream
  injects -87.7 HD2 / -95.2 f2-f1, plant-own the same): analog/stream
  129 f2-f1 2.45 % @ -3.7 deg, 126 HD2 0.93 % @ -34, 130 HD2 1.46 % @ -21.
  In-phase, same sign = static bow measured ~1-2.5 % larger than the plant
  shows under the NS stream (over-correction). 12-chop LUT NOT adopted.
  Tooling: rtz_inl.period_avg mask -> searchsorted (65k readout 30 min -> 10 s).
- R116 (utils/r116_p.ps1, launched 16:33, ~95 min): k2 trim. dpd_volt
  K2TRIM=0.985 scales the LUT x^2 term (deg-4 fit) by 0.985; gates 131 (D1
  65k, vs 126) and 132 (65k two-tone, vs 129). Prediction: f2-f1 ~-135,
  HD2 -129..-133. If met: p8 f2-f1 row -> resolved with margin, K2TRIM
  0.985 joins the shipping digital chain (a per-unit static trim in the
  filter/LUT loader, one scalar).
  READOUT (DONE 18:42): 131 HD2 -128.6 HD3 -135.1 HD4 -131.7 HD5 -133.7
  HD6 -128.1 HD7 -140.8 HD8 -156.1 (= 126 within 0.3 dB, seed-independent).
  132 f2-f1 -133.3 (floor -134.8; dCS -130 -> +3.3 dB), 2f1-f2 -137.7,
  2f2-f1 -137.7. Phasors: HD2 analog/stream 126 +0.77 % -j0.52 % -> 131
  -0.75 % -j0.51 %: the trim acted as an exact 1.52 % in-phase scalar, the
  quadrature -0.5 % is untouched (slow 2nd-order memory outside the 5-lag
  kernel - VCM / base-network time constants). f2-f1 in-phase 2.44 -> 1.23 %.
  The bow mismatch is frequency dependent (2.4 % @ 750 Hz, 0.8 % @ 2 kHz);
  0.985 is the balance point (0.98 would give f2-f1 ~-141 but HD2 -125).
  ADOPTED: K2TRIM 0.985 in the shipping chain (125lut + 125c3jw3 + DCOFF 0.5
  + K2TRIM 0.985). p8_comparison.md revised: all simulable dCS lines beaten.
  Open (not blocking): identify the slow 2nd-order memory term to take HD2
  from -128 toward the ideal-drive -137.
- STEP 5 (2026-09-28, CELL sheet parts pass, page-by-page review mode):
  gen_kicad.py now writes hw/kicad/bfdac.kicad_sym (+ sym-lib-table) with a
  5-unit THAT300 (units 1-4 = Q1..Q4 C/B/E, unit 5 = SUB pins 4/11); the
  tail NPN on CELL is one unit of Q301..Q316 (unit = cell mod 4, per-instance
  unit in the sheet instances), SUB pins on CORE -> GND. Steering pair is a
  real dual (Transistor_BJT:MMDT5551 symbol, value DMMT5551, units A/B of
  one Q10n2). place() gained MPN property + pinmap (deck C/B/E -> package
  pin); kicad_xcheck honours pinmap (per-instance list for the quad).
  Parts (CELL_PARTS table): SN74AXC1T45DBVR SOT-23-6; SN74LVC1G74DCUR
  VSSOP-8 (DCU pinout verified = 74AUC1G74 symbol: CLK1 D2 Qb3 GND4 Q5 CLR6
  PRE7 VCC8); BLM18PG121SN1D 0603 bead; GRM155R71C104KA88D 100n 0402;
  rs/rp/stoppers Yageo RT0402 thin film 1 % (1K35 / 301R / 10R); Rt 750 and
  Rr1 10k Susumu RG1608P 0.1 % 25 ppm 0603; DMMT5551-7 SOT-363; THAT
  300S14-U SOIC-14. xcheck PASS (1300 ep / 543 nets; Q301 pins 1/2/3,
  14/13/12, 5/6/7, 10/9/8 land on CELL01..04 CS/CE as intended), ERC 0
  violations, PDF/SVG + prev_cell.png regenerated, bom_cell.csv exported.
  REVIEW ITEMS for the user: (1) CLOSED 2026-09-28 - user supplied the
  THAT300 pinout: 1 C1 2 B1 3 E1 | 4 SUB | 5 E3 6 B3 7 C3 | 8 C4 9 B4 10 E4
  | 11 SUB | 12 E2 13 B2 14 C2. Q3/Q4 order corrected in THAT300_PINS
  (was 5/6/7, 10/9/8 as C/B/E -> now 7/6/5, 8/9/10); regenerated, xcheck
  PASS, ERC 0, netlist shows Q301 C/E = 1/3, 14/12, 7/5, 8/10 on
  CELL01..04 and bases 2/13/6/9 on Q4_BASE; (2) Rt / Rr1
  chosen 0.1 % 25 ppm (bom says "thin film" only) for inter-cell tempco
  drift of the calibrated LUT; (3) bead 120 R @ 100 MHz is the bom open
  item #11 placeholder; (4) refs Q301..Q316 numbering for the quads.
  Items 2-4 accepted by the user ("Go", 2026-09-28).
- STEP 6 (2026-09-28, CORE sheet parts pass): bfdac.kicad_sym is now built
  by a generic helper (_unit_from_device: Device graphics + real pin
  numbers) and carries THAT300, Si1555DL and 2SA1036K. FINDING: Si1555DL
  is a COMPLEMENTARY N+P pair (Vishay 71079: 1 S1, 2 G1, 3 D2, 4 S2, 5 G2,
  6 D1; device 1 = N), not a dual N - the old sheet note "pair M5p/M6p per
  package" was wrong; bom 3 already says "N half". So: one package per
  MOSFET (Q1-Q6, Q9, Q10 = 8/channel), unit A = N half wired, unit B = P
  half drawn in a strip with no-connects (pins 3/4/5 open). 2SA1036K
  (Rohm SMT3 = SC-59, footprint Package_TO_SOT_SMD:SC-59) as 1 E 2 B 3 C
  per the Rohm sheet - ** REVIEW: an AiT clone sheet lists B/E/C **.
  CORE_PARTS: Rg 100 RT0402 1 %; Re deck 35.3 -> 35.7 E96 RG1608P 0.1 %
  (+1.1 %, REVIEW); Rsh 156 RG1608P 0.1 %; Csh 50p C0G 0402
  GRM1555C1H500JA01D; Rpad 286 2512 1 W thin film TNPW2512286RBEEG (MPN
  pattern REVIEW); Cpadb 100u / C_q4 220u Nichicon UKL low-leakage radial
  (UKL1C101MPD 5x11 / UKL1C221MPD 6.3x11, REVIEW - leakage ~7 uA on the
  100 R feed = 0.7 mV static, fine); C_bus 47n C0G 0805 GRM21B5C1H473JA01L;
  R_bleed 910 / R_bias 100 RT0603 1 %. kicad_xcheck now honours pinmap for
  global parts too (M: D/G/S -> 6/2/1). xcheck PASS (1300 ep / 543 nets),
  ERC 0, netlist: Q1 D/G/S = 6/2/1 on COL_P/M6G_P/MID_P, Q7 C/B/E = 3/2/1
  on CASB_P/NS1P/E1P, P-half pins 3/4/5 in unconnected-* nets.
  prev_core.png regenerated.
  CORE review closed 2026-09-28 (user): (1) 2SA1036K 1 E 2 B 3 C confirmed;
  (2) Re -> Susumu RG1608N-35R7-W-T1 (0.05 % 10 ppm); (3) TNPW2512 does not
  exist -> Rpad = 2 x Yageo RT2010FKE07574RL in parallel (287 R, 0.35 W
  each in 1/2 W 2010 thin film; R9+R14, R10+R15); (4) caps = lowest
  leakage that is not piezo: Nichicon UKL (UKL1C101MED 6.3x11 for Cpadb,
  UKL1C221MPD 8x11.5 for C_q4) - MLCC would leak less but is
  piezoelectric on a bias node feeding 64 tail bases, polymer leaks ~100x
  more, film too big; (5) P halves now D2/G2/S2 -> GND (separate die).
  Regenerated: xcheck PASS, ERC 0.
  TODO (user, 2026-09-28): REVIEW Rpad dissipation - 0.72 W per rail
  (50 mA x 14.3 V across Rpad to the -15 V rail), ~2.9 W per stereo unit
  of heat near the matched parts is "extremely high". Logged as bom.md
  open item 13; options: shallower return rail (-5 V -> ~90 R, 0.23 W,
  redo N4/PSRR), lower padding current, more/larger legs placed away from
  the array, or a different padding topology. Decide before layout; the
  2 x RT2010 realisation is a placeholder.
- STEP 7 (2026-09-28, IV sheet parts pass, bom 4): IV_PARTS table.
  OPA1612AIDR SOIC-8 (unit B idle follower to GND, footprint reserved for
  NPAR=2); BUF634AIDR SOIC-8 (BW -> V-); R_f 270 Susumu RG3216N-271-W-T1
  (0.05 % 10 ppm, 1206 1/4 W: ~5 Vrms across = ~95 mW, too hot for 0603);
  C_f 1.3n C0G 0603 GRM1885C1H132JA01D; C_col 12n C0G 0805
  GRM2165C1H123JA01D; C_bus corrected to 1206 GRM3195C1H473JA01D (47n C0G
  50 V does not fit 0805); 100n X7R 50 V decoupling per supply pin added
  (kicad-only, C40-43/C50-53). FINDING: R_off carries ~83/95 mA across 11 V
  = 0.9/1.0 W per rail (3.9 W/unit) and no 0.1 % part exists at that power
  -> placeholder 2 x RT2512FKE07266RL (p) / 2 x RT2512FKE07232RL (m) 1 %
  in parallel (R21+R25, R22+R26); 1 % = ~220 mV output DC offset. Logged as
  bom open item 14, to be solved together with item 13 (padding current /
  return rail). xcheck PASS, ERC 0, prev_iv.png regenerated.
- STEP 8 (2026-09-28, FPGA interface + clock tree sheet, bom 1.1/1.3):
  new fpga.kicad_sch (A1) replaces the J1-J3 placeholders. Generic box
  symbol builder (_box_unit) in gen_kicad; local lib now also carries
  LMK1C1108 (TSSOP-16, pins per SNAS814A), LMK00304 (WQFN-32+DAP, pins per
  SNAS577G - both datasheets fetched and pin tables extracted), CCHD-957
  (4-pad, pinout FROM MEMORY - verify) and the two Alinx ACVU13P carrier
  connectors ACVU13P_J6 / ACVU13P_J1 (Samtec ADM6-60, 240 pins as 4 row
  units) generated from Alinx/ACVU13P-Pin-Assignment-20260703.csv: used
  pins passive, all 72/76 GND pins tied, every other pin electrical type
  no_connect (ERC-quiet, footprint keeps 240 pads). cascode_l[i] -> DATi+1
  from Alinx/cascode_pins_gen.txt (all 64 land on J6, banks 64/65);
  mclk_p/n = J1 A17/A16 (B71_L12), clk_sel = J1 B5 (B71_L13_P);
  VCCIO_65_EX + VCCIO_69/70/71 -> V18. Clock tree: Y301/Y302 CCHD-957 ->
  68/82 R attenuator + 100n AC into CLKin0/1 (CLKin* AC to GND), LMK00304
  U301 (SEL0 = clk_sel, SEL1 = 0, CLKout_TYPE = 01 LVDS, REFout_EN pulled
  up), CLKoutB0 LVDS -> FPGA MCLK_P/N, REFout -> 33 R -> root U302
  LMK1C1108 -> 33 R -> 8 leaves U304..U311 -> 33 R x 64 -> MCLK01..64
  (per-cell CLK hierarchical pins now individually labelled; the single
  MCLK_FF global is gone). New rail V33CLK on the refs sheet. FINDING:
  LMK1C1108 CLKIN is LVCMOS-only, so the roots are driven from REFout (95
  fs additive, vs the 51 fs LVPECL figure in bom 1.1) -> bom open item 15;
  footprints for ADM6 / CCHD-957 + bank-64 VCCIO check -> item 16. xcheck
  PASS, ERC 0 (fixed one stub short between the two AC caps), 69 pages,
  prev_fpga.png. FF retiming lives on CELL (translator + LVC1G74 + bead/C
  per cell, clocked from MCLKnn); clock distribution is this sheet.
- STEP 8b (2026-09-28, user ratified bom item 15 option 2): LMK00304
  removed from the FPGA sheet. Mux is now at the XO enables: clk_sel (10k
  pull-down, 48k default) -> Y302 E/D directly and -> U301 SN74LVC1G04 ->
  Y301 E/D; both XO outputs through 33 R (R301/R302) onto the shared XOCLK
  net -> R306 -> root U302 (R root U303 same net). FPGA mclk = U312
  SN74LVC1G125 copy of XOCLK -> 100/120 divider (R304/R305) -> J1 A17
  (B71_L12_P / J28) as LVCMOS18 single-ended; J1 A16 (mclk_n) now
  no-connect. Common-path jitter ~87 fs (XO 82 + 2 x 20) vs ~129 fs with
  REFout. One ERC hit fixed (local MCLK33 label collided with the leaf
  global -> FPGACLK_3V3). xcheck PASS, ERC 0, prev_fpga*.png regenerated.
  bom 1.1/1.3 + items 15/16 updated. TODO carried: FPGA XDC mclk IBUF on
  J28 (was IBUFDS); VERIFY CCHD-957 output high-Z when disabled + pinout;
  ADM6 footprint + module connector X/Y from the ACVU13P mechanical
  drawing / STEP (not in Alinx/, only pin CSVs).
- 2026-09-29 (user, power/thermal): refs sheet PARKED - bom open item 17.
  Rail inventory fixed (+-15, 3.3 x3, 12 V SoM pass-through, 5 V AP, 3.3 V
  AP support, relay coil; V18 comes FROM the SoM - fpga sheet note fixed).
  Thermal estimate ~9-11 W/channel analog, ~6-8 W of it bias-current return
  heat on +-15 (R_off, Rpad, replica chain, casb2 legs) -> shallow return
  rails are the lever (item 13). Eight reference voltages traced to their
  origins (plant node values, not design choices) -> consolidate to 3-4
  buffered nodes when the power architecture is ruled.
- 2026-09-29 N7 SHALLOW-RAIL GATE (gen_noise100.py + EROFF / VPADRAIL
  env, user request: "simulate 8 V / 48 R R_off"). Locked plant settings
  (PADMOS 1, RG5 100, MIS 0.1 %, DUTY 0.75, R_off rail e_n 10 nV/rtHz).
  Baseline +15/-15: 128.29 dB0 (target 128.1).
    R_off rail  +8 V (45R)  126.58 FAIL   (R_off 47->78 nV, OPA e_n x(1+Rf/Roff)
                                          3.2->7: 51->113 nV; rail e_n invisible)
                +10 V (68R) 127.51 FAIL
                +12 V (90R) 127.95 FAIL;  +12 V NPAR 2 128.25 PASS
    Rpad return -5 V (76R)  127.92 FAIL;  -5 V NPAR 2 128.10 marginal
                -8 V (139R) 128.15 PASS
    Combined +12 / -8 / NPAR 2            128.10 (at target) -> saves only
                                          ~1.4 W/channel.
  READING: resistor current source i_n^2 = 4kT I / V_drop -> heat at fixed
  noise is P = V I ~ I^2; the drop is not a free lever. Real lever = the
  padding current (50 -> 25 mA/rail = x1/4 heat at equal noise, re-ID).
  Ve1 source / casb2 return rails have no signal-path noise constraint ->
  still free wins. Recorded bom item 17(g).
  RULING (user, 12:39): "we don't have a choice, we need to deal with the
  heat" - R_off / Rpad keep +-15 (items 13/14 CLOSED as accepted heat,
  padding stays 50 mA, no re-ID). Actions: Ve1 source + casb2 return to
  shallow rails at the power design (free); thermal zoning in layout (all
  bias-return resistors in one chassis-coupled zone away from the matched
  array); enclosure budget analog ~18-20 W + HP 20-24 W (switchable) + SoM.
- 2026-09-29 (user, evening): enclosure = three cooled "tubes" (power /
  SoM / FF+converter+IV+HP), two-stage regulation (remote pre-reg ~1.5 V
  above + local LDO at every consumer) - bom item 17(h). Competitive power
  context noted (BFDAC >100 W is the VU13P; analog ~18-20 W is normal R-2R).
- 2026-09-29 (user): CARRIER COEFFICIENT FLASH - bom open item 18. Target
  10M taps symmetric -> 5.24M unique x 18 b = 11.8 MB/filter; 64 filters =
  755 MB = 6.0 Gbit (user's "2 Gb / 16 GB" corrected). RULED 4 x MT25QU02G
  = 8 Gb on one quad bus, 4 CS, 9 carrier IOs (1.8 V bank) -> 90 filters.
  RTL follow-ups: second flash target on user IO, 18-bit + symmetric unpack,
  folded-FIR 10M P&R gate (10M NOT proven; 5M closed at URAM 50 %).
  SCHEMATIC DONE: U320-U323 + R320-R324 + C360-C363 on the FPGA sheet, J1
  bank 71 (CLK L18_P, DQ0 L18_N, DQ1 L10_P, DQ2 L10_N, DQ3 L6_P, CS0 L6_N,
  CS1 L4_P, CS2 L4_N, CS3 L23_P, RST L23_N). xcheck PASS, ERC 0,
  prev_fpga.png + prev_fpga_flash.png regenerated (kicad-cli pdf -> pymupdf).
  Ball map / 5x5 footprint TO VERIFY (bom item 18).
  DATA-PATH AUDIT (user: "make sure the FPGA can move this data"): RTL is
  x1 SPI @ 50 MHz (6.25 MB/s) -> 1.9 s per 12 MB filter, and the boot loader
  stages EVERY record at boot -> 755 MB ~ 2 min: FAIL as-is. ARM programming
  = 1 byte per 40-bit frame -> 50-200 kB/s -> hours for the library: FAIL.
  RTL items recorded in bom 18(d): quad read 0x6C >= 50 MHz (0.5 s/filter),
  streaming 4 B/frame program mode (~10 min library), boot = directory +
  default filter only, cmd_target -> index with addr[29:28] device select.
  Hardware side is sufficient (MT25QU02G 133 MHz SDR quad).
- 2026-09-30/10-01: THERMAL SIM (bom 17(k)). utils/thermal_zones.py
  (lumped) + utils/thermal_board2d.py (2-D FD, 220x160 mm 4-layer, splits
  at 15 % fill, tube wall 300x140x70). 19.9 W line-out / 41.9 W with HP.
  Array 58/53/49 C (bare/anodised/finned), HP step +14/+10.5/+7.4 K, D
  (FF+clk) hottest zone. Co-located mirrors track to 0.00 K across the HP
  step; static rises/gradients calibrate out; dominant post-cal drift =
  QR1 Veb (HD3 -134.6 -> -133.2 @5 K, -130.3 @ anodised HP step); CASB2
  fixed-divider term 0.3 dB @5 K, 1-2 dB @ HP step. Premature "RULED:
  SERVO" entry withdrawn.
  USER RULINGS 2026-10-01: (1) CASB2 = FIXED REF7050 divider + production
  trim (temperature handled by the indexed cal); (2) HP amp AND I/V amp get
  significant passive radiators, FF/clock strip too (D wall-coupled; target
  = "finned" case or better: array <= 50 C, HP step <= 7 K); (3) temperature
  sensors already in the design for compensation - place at array, wall, D
  to validate the model on the prototype.
  (4) QR1 Veb COMPENSATOR ADDED (user: "cal can't compensate" - no actuator
  on the replica bias): same-type 2SA1036K diode-connected in the VB1 branch,
  ~10 mA (residual ~0.17 mV/K from the VT ln(75/10) density term, ~10x),
  touching QR1; chain trim absorbs the static offset. HD3 held within 0.3 dB
  over the 7.4 K HP step (was -132.0).
  (5) 10:42 CASB2 RULING REVISED (user): SERVO, superseding (1). Same
  reasoning as (4): the indexed cal has no actuator on casb2, so only the
  loop compensates temperature; it also removes lot Vth spread, M6
  self-heating offset and the production trim. OPA1612-class, sense mid_p
  via >=100k + C (corner << 1 Hz), crossover 0.1-1 Hz, output clamp for
  start-up, mid_m unservoed.
- 2026-10-01/02: CASB2 SERVO GATE (user: run the deck before locking).
  (a) Sense audit, utils/servo_sense.ps1/.py: locked plant, M 2048 / BIN 3,
  333 us, AMPDB -1/-20/-60 with V(mid_p) V(mid_m) saved. mean(mid_p) =
  3010.2 / 3006.4 / 3006.1 mV -> +4.1 mV (0.09 % of casb2) full-scale vs
  idle from the Vgs sqrt nonlinearity (analytic est. 11 mV); fundamental
  ripple +-30 mV, raw p-p 110 mV; mid_m static -28 mV vs mid_p.
  (b) Loop deck, utils/servo_loop.py (launch = detached LTspice, report =
  parse): reduced M6 leg + behavioural op-amp with e_n/i_n copiers, sense
  2x499k + 1 nF, integrator C_i, R_o 100 / C_g, diode clamp 6 V. All four
  variants PM 90-93 deg, zero overshoot, loop gain -107 dB at 9 kHz.
  OPA1612: 23 nV @ 10 Hz (i_n x 1 M) FAILS 20 nV; OPA1656 (FET): 4.7 nV
  (C_i 1 uF, f_c 0.16 Hz, settle 4.8 s) / 9.3 nV (220 nF, 0.72 Hz, 1.0 s).
  SELECTED: OPA1656, C_i 1 uF (noise margin, slower envelope tracking of the
  4 mV level term). Ruling CONFIRMED; recorded in bom 17(i)/(k) and sec 9.
- 2026-10-05 USER RULINGS (bom item 20): (1) sec 8 HP AMP REMOVED for this
  version (power/heat) - K3/K5/K6 struck, FPGA T28/N26 freed, 41.9 W case
  and the HP thermal step gone; design point = 19.9 W line-out, only the
  <= 5 K ambient/warm-up excursion remains (servo + Veb compensator stay,
  now with margin). (2) Relays: user researching MPNs; heat is a criterion;
  sec 7 now carries the criteria (latching preferred -> pulse driver +
  forced power-on state; dry-circuit Au contacts; coil rail). (3) NEW sec 20
  temperature sensing: I2C to the AP across digital isolators (ISO1640 per
  isolated domain), 6-8 sensors at A/D/W/(T)/ambient; domain count TBD with
  grounding plan. 20:19 user: TMP117 (cheaper, spec'd long-term drift) and
  ISO1610 ruled; AP side of the isolation deferred. TMP117 has 4 addresses
  and the isolators merge all segments into one bus -> >4 sensors needs an
  AP-side TCA9548A mux or a second AP I2C controller (user; decide with the
  AP side). 20:23 user: QSPI needs no isolator (FPGA-only); AP<->FPGA
  control SPI MUST be isolated, target 50 MHz -> new bom sec 21. Timing
  finding: MISO round trip = 2 isolator crossings (8-13 ns each) + FPGA tCO
  = 22-32 ns vs the 10 ns half-period, so standard SPI timing caps at
  ~15-20 MHz through ANY isolator. 50 MHz needs an AP SPI controller with
  RX sample delay (option A) or echoed clock; ADuM3150 SPIsolator reaches
  40 MHz only. Part class 150 Mbps 3/1 (Si8641 / ADuM342E; ISO7841 100
  Mbps). 20:31 RULED (user): SINGLE SPI at a realistic frequency - 12.5 MHz
  guaranteed standard-timed mode on any AP; 50 MHz fast mode if the AP has
  a programmable RX sample delay (now an AP selection criterion) with
  boot-time MISO training; QSPI rejected (bidirectional lanes -> 11
  isolator channels + DIR control; only provisioning would benefit). One
  3/1 isolator. 20:33 RULED (user): TI ISO7741 (3/1, 100 Mbps, tPD max
  16 ns, PWD 4 ns) -> guaranteed standard-timed mode drops to 10 MHz (12.5
  has zero margin at max tPD); 50 MHz fast mode unchanged (window ~12 ns;
  SCLK toggle = 100 Mbps = the device rating, no headroom above 50). IRQ
  channel if added: ISO7742 or ISO7761. Datasheet figures to VERIFY.
  20:38 user CONFIRMED TI ISO7741 after the Si8641 comparison (Skyworks
  only buys 12.5 vs 10 MHz fallback and 50 MHz headroom; supply favours TI;
  footprint-compatible fallback kept in the table).
- 2026-10-05 20:55 CARRIER COEF FLASH (bom 18a): user wants a 2 Gb QSPI
  device on the carrier for coefficient growth. Audit: qspi_flash_ctrl
  already drives BOTH SoM flashes (Flash 0 bitstreams via STARTUPE3,
  Flash 1 128 MiB coef on bank 65, x1, SCK = USRCCLKO); Flash 1 = ~10
  filters at 10M taps. No 4 Gb single-CS NOR exists; 2 Gb/CS is the cap.
  Device: MT25QU02GCBB8E12-0SIT RULED (user 20:59). Assembly constraint
  recorded: external CM builds the board - 0201 / BGA / two-sided are all
  fine, hand-solder is never a selection criterion.
  Pins: bank 70 is entirely free on J1 (51/51, VCCIO_70 = V18) ->
  CF_CLK J35, CF_CS0_n J36, CF_DQ0..3 H36/G36/H34/G34; CS1-3 reserved
  H37/H38/G37 (free-pin scan: utils-free PowerShell over the Alinx CSV vs
  XDC PACKAGE_PINs: 64:3, 65:30, 66:42, 67:3, 68:25, 69:35, 70:51, 71:31).
  RTL follow-ups listed in 18a (2-bit target, forwarded SCK on user IO at
  25 MHz first pass, boot-target select w/ fallback, XDC, tb T5) - NOT
  started; awaiting go-ahead.
- 2026-10-05 21:35 CARRIER FLASH RTL DONE (user go-ahead 21:00). Files:
  qspi_flash_ctrl (2-bit cmd_target, rd_target boot input, sel_target /
  cf_cs_sel outputs, dev_addr() masks addr[31:28] for the carrier, per-
  target SCK divider CF_CKDIV_LOG2=3 -> 25 MHz), qspi_boot_loader
  (BOOT_FROM_CARRIER=1, one-shot fallback to SoM Flash 1 when the carrier
  header != MAGIC; parse is the if-TRUE branch so an X/z header from an
  absent part falls through; boot_src output), vu13p_dac_top (cf_sck /
  cf_cs_n[3:0] / cf_dq[3:0], IOB-registered SCK/CS/MOSI, 3-way MISO mux),
  dac_ctrl_plane + spi_regs.svh (FLASH_ADDR_HI[9:8] target, BOOT_STATUS[13]
  boot_src), XDC s11b (bank-70 pins per 18a, LVCMOS18, MISO input delay +
  multicycle 4/3 vs clk_200m, DQ2/3 false path).
  Sim: tb_qspi_subsys rewritten with a {device,addr}-keyed flash model;
  T1-T6 PASS (T5 carrier boot boot_src=1, T6 chip-1 ARM erase/program/
  read with 28-bit masking; T1/T2 implicitly exercise the fallback).
  tb_flash_wdt, tb_dac_ctrl_plane, tb_spi_ctrl_plane PASS. tb_vu13p_top /
  tb_vu13p_mig got the cf_* ports + pullup on cf_dq[1] (absent carrier).
  ENV NOTE: xsim needs the local FlexLM server (Xilinx.lic is a floating
  licence: SERVER csc3 2100, lmgrd in C:\AMDDesignTools\win_flexlm_*);
  it was down after a reboot - xvlog/xelab run without it, xsim does not.
- 2026-10-05 23:05 CARRIER FLASH COUNT RULED (user): 2 x MT25QU02G
  populated + 2 DNP sites, 4 Gb. Arithmetic: 5,242,880 x 18 b = 180 x 64 KiB
  exactly, +header = 181 sectors = 11.86 MB/filter -> 22 per 2 Gb, 45 per
  4 Gb (user wants 30+ across the 44.1/48 families). User Q&A: (1) count
  was inconsistent across RTL (4 CS), 18a (1) and gen_kicad (4) - now 2+2
  everywhere; (2) no length-matching provision existed; ruled NOT needed
  (65 ps/10 mm vs 20 ns half-period) - total length <= 75 mm and <= 10 mm
  stubs are the real rules (MISO round trip); (3) placement ruled: carrier
  top side beside J1 A19-A26/B19-B29, not under the SoM (heat, 85 C part,
  ADM6 stack height unverified). FOUND + FIXED: gen_kicad still had the
  09-29 bank-71 pins and a CF_RST IO; moved to the bank-70 set (XDC s11b is
  master), RESET# strapped, DQ2/DQ3 bus pull-ups R324/R325, 33R R326 on
  CF_CLK at J1, place() gained dnp=. Regenerated; kicad_xcheck PASS.
- 2026-10-05 23:16 SUPERSEDED -> ALL FOUR POPULATED (user): requirement is
  30+ designs x BOTH base rates (44.1k/48k are distinct coefficient sets)
  = 60+ filters = 5.7 Gb; 3 devices = 66 (10 % margin), 4 = 90 (50 %).
  CFLASH_POPULATED = 4, no DNP; XDC s11b / bom 18a / symbol descriptions
  updated; regenerated, kicad_xcheck PASS. Pending RTL recap given to the
  user: item 18 (a) 18-bit packed format (capacity numbers depend on it),
  (1) quad read 0x6C >= 50 MHz (today x1/25 MHz = ~4 s per filter switch),
  (2) streaming program mode, (3) boot = directory + default filter only,
  (b) 10M-tap folded-FIR P&R gate.
- 2026-10-05 23:25 D1=A (RTL now, re-evaluate after), D2=C (format RTL +
  background build). FINDING on item 18 (a): "symmetric expansion in the
  loader" is moot - 10M is only reachable with the FOLDED FIR (pre-adder),
  where the URAM holds the unique half and the mirror is a datapath
  property; an unfolded 10M (2560 MACs) is 100 % URAM / ~45 % DSP / ~70 %
  LUT and not viable. So (a) = 18-bit packing only; the fold is (b).
  DONE (a): coef_bank_loader packed mode - directory byte 0x14 packing
  (0 = v1 32-bit, 1 = 18-bit x7 per 16 B beat, continuous MAC-major
  stream, no per-MAC alignment, last burst short), payload_bytes check per
  packing (ceil(N/7)*16: 2,396,176 @1M, 11,983,728 @5.24M = 0.571x v1),
  unknown packing -> code 2, legacy slot path stays v1. Flash image =
  payload verbatim (boot loader unchanged). tb_coef_bank_loader +T8
  (packed load, every write checked, 147 / 586 bursts) +T9 (packed size /
  unknown packing -> code 2): 9/9 PASS at TPP 64 and TPP 256.
  coef_format_v2.md: header 0x68 packing, directory 0x14, payload
  section rewritten incl. the fold rule (phase_type 0 required for a
  folded build; asymmetric filter = fold off at half length). Capacity
  unchanged: 183 sectors/filter -> 22 per 2 Gb, 90 per 8 Gb.
  BACKGROUND: scripts/synth_f18_5M_cf.tcl - first synth of the carrier-
  flash RTL at the proven 5M geometry (s11b binding checks, refreshed
  LUT-as-memory baseline for the fold estimate). 10M P&R itself needs the
  fold RTL first (no meaningful run possible yet).
  Fold feasibility (from f15b 5M routed): LUT-as-memory 289k/791k = 36.6 %
  is the window history; fold doubles it -> ~73 % of SLICEM capacity with
  DSP/URAM unchanged - feasible on paper, timing is the risk (5M closed
  at exactly 0.000). BRAM/URAM alternatives for windows ruled out (5120
  parallel single-cycle reads).
- 2026-10-06 08:26 synth_f18 RESULT: 0 errors / 0 critical warnings, 32.5
  min; 9 cf_* ports, u_flash_ctrl/rx_sr_reg x7 bound, MISO path
  requirement 5.0 ns (s11b multicycle applied); LUT 536,200 (31.0 %),
  URAM 640 (50 %), DSP 2733 (22.2 %) = f15b baseline +0.6 % LUT for the
  carrier-flash logic. synth_f18_5M.dcp kept. (The script's "IOB
  candidate 0 FFs" lines are a bad query - net driver is the OBUF - not a
  finding; IOB packing is a place-stage check.)
  D6 = B (user): 10M taps PARKED until the PCB is at manufacturing; 5M
  stays the proven ceiling, packed format + carrier flash unchanged.
  Back to BOM / schematic build-out.
- 2026-10-06 STEP 9 (REFS sheet parts pass, bom 9): refs.kicad_sch (A2) is
  now the realised reference/bias block, not a PWR_FLAG table. REFS_PARTS
  in gen_kicad.py; REF7050 added to bfdac.kicad_sym (SNAS781 Table 6-1:
  1 EN 2 VIN 3/4/5/8 GND 6 OUTS 7 OUTF, FKH = DGK). Chain: U901 REF7050
  (ONE per board) -> 4.99k + 10u FILM (3.2 Hz) -> U902A OPA1656 FET buffer
  = REF5F -> dividers (RG1608P 0.1 % for V_VG/CASB2/PADB taps, ACAS 0612
  arrays for VFR/VCM/VREF/VE1 - 2 of 4 elements used) -> U903 OPA1612 x2
  buffers (V_VG, VREF; 10 R + 47u UKL + 1u C0G); U904A + BCP56 servoed
  150 mA SINK for VFR; U904B + BC847 Vbe-mult + BCP56/BCP53 class-A pair
  on a new +5A (U908 LT3045, 49.9k SET) for VCM (Iq 40 mA); U905A x1.442
  -> U906 LT3045 SET = VE1 7.2 V from VP10 (new +10 pre-reg input, power
  sheet); VB1 = VE1 - [57.6 R + diode-connected 2SA1036K Q902 at 10 mA]
  via 590 R -> U905B buffer (Veb compensator, dVB1/dVeb = -0.91); U902B
  CASB2 servo exactly as gated (2x499k + 1n, C_i 1u, 100 R / 100u, 6.2 V
  clamp) on a global mid_p (CORE MID_P made global); U907 OPA1656 PADB
  current servo (diff-amp 0.25 x (padb_ep - VEE15), integrator vs 3.568 V
  tap, 1k -> PADB_BASE, 2.7 V clamp; padb_ep made global). CASB2_P/M are
  one node after the servo (stoppers on CORE) - kicad_xcheck MERGE map
  added for the deck's two sources. E96 set-point residues: V_VG +0.08,
  VREF -0.15, VFR -0.14, VCM -0.10, VE1 +0.14, CASB2 tap +0.07, PADB -0.2 %.
  New footprints: LT3045 MSOP-12-EP, SOT-223, SOD-123, R_Array 4x0612,
  Analog LCC-8 (REF70 FKH), MKS2 7.2x7.2 / 7.2x2.5 film, CP 5 mm.
  RESULT: xcheck PASS (1300 endpoints / 542 nets), ERC 0 errors, 1
  warning = the intentional CASB2_P/CASB2_M join. Three layout-collision
  shorts (R920 on R919's GND stub, REF_VIN flag on the V18 row, R933/R934)
  found by a point-connectivity diag and fixed. bom 9 rewritten to the
  realised rows. VERIFY before purchase: ACAS ordering-code format, WIMA
  MKS2 MPNs, LT3045 ILIM/PGFB strapping.
- 2026-10-06 STEP 9b (user: simulate before locking) utils/refs_loop.py -
  launch/report pattern of servo_loop.py, 11 LTspice decks (behavioural
  op-amps with e_n/i_n copiers, Si1555DL_N / Rohm 2SA1036K deck models,
  GENERIC BCP56/BCP53/BC847 fits). Three design errors found and fixed in
  gen_kicad (xcheck PASS, ERC clean after):
  (1) VFR sink polarity was inverted (vfr on -in; an NPN sink pulls DOWN so
      vfr belongs on +in). Now PI error amp: ref via 1k, 1u film + 100 R
      from the output. First noise pass 28 nV @ 10 Hz (OPA1612 i_n x 14k)
      -> divider 11.8k/6.34k replaced by 1.18k/634 (R_th 412). RESULT
      f_c 530 Hz, PM 96 deg, T(1 Hz) 93 dB, 5.5 nV @ 10 Hz, start-up max
      1.748 V no overshoot, +-0.1 % at 15 ms.
  (2) PADB diff-amp inputs mirrored (PD_OUT = -3.57 V, integrator railed
      on the clamp, I_pad 55.7 mA). padb_ep moved to the + side. RESULT
      f_c 0.38 Hz, PM 103 deg, T(9 kHz) -86 dB, padb_base 1.7 nV @ 10 Hz,
      start-up peak 55.6 mA (clamp) -> 50.15 mA p/m in 1.2 s, gate 0.66 V.
  (3) VB1 static: 5.960 V with R928 57.6 -> 59.0 gives 5.947 V. Compensator
      verified over -20..90 C: QR1 current tempco +0.039 %/K vs +0.435 %/K
      fixed (11x).
  VCM pair as drawn: f_c 374 kHz, PM 159 deg, |Z| 12 mOhm @ 100 kHz,
  5.8 nV, 23 mA x 50 ns RTZ pulses -> -0.33 mV, class A held (I_q lands
  ~54 mA with the generic BC847; trim R921 on the bench). Open: VFR
  start-up ordering (replica current before op-amp rails -> VFR rises to
  VE1) -> power-sheet sequencing or clamp; re-run VCM with vendor models.
- 2026-10-07 STEP 9c (user: real vendor parts + models, then re-simulate)
  hw/models/nexperia_bjt.lib (Nexperia BCP56-16, BCP53-16, BC847B,
  BC817-40, BC807-40, BAT54 SPICE); refs_loop.py switched to them, op-amp
  output current limit modelled (tanh - the hard limit() broke the AC op
  point), VFR stress case added (replica current 40 ms after the ref).
  User: "why such a large transistor?" -> the VCM pair only moves +-24 mA
  about ~40 mA I_q; SOT-223 was sized for 5 V x 40 mA. RULED (user, both
  suggestions): VCM rail 5 V -> 3.3 V (U908 SET 49.9k -> 33.2k, net still
  p5a) and BC817-40/BC807-40 SOT-23 replace BCP56/BCP53 there -> 0.08 W
  each. Q901 stays BCP56-16 SOT-223 (0.21 W, the one real power node).
  Start-up ordering: D903 BAT54 from the VFR error-amp output to GND
  (base >= -0.4 V vs V_EBO 5 V, PI cap cannot wind up) - NO sequencer IC.
  RESULTS (vendor models): VFR f_c 480 Hz PM 96, 5.5 nV @ 10 Hz, realistic
  start-up 1.748 V max; stress 2.6 V for ~10 ms then settled, base min
  -0.41 V, clamp 35 mA. VCM f_c 373 kHz PM 160, 5.8 nV, -0.33 mV on the
  RTZ pulses, I 41/65 mA class A held, P 0.079/0.075 W. PADB f_c 0.38 Hz
  PM 103, 50.15 mA p/m. VB1 unchanged. gen_kicad updated (xcheck PASS, ERC
  clean), bom 9 rows rewritten.
  NEXT: power sheet (item 17(d): +-15A, VEE15, V_ROFF LDO + filter, VP10,
  V33FF, V33CLK); 16 before layout; item 18/18a RTL items when the FPGA
  work resumes; relay MPNs when the user's research is in.
- 2026-10-07 STEP 10 (user: "account for the SoM connectors" + control
  plane with an isolation barrier, I2S included; AP undecided). Two new
  sheets: som.kicad_sch (J2/J3/J4/J5/J7/J8 symbols from the Alinx CSV via
  alinx_used()/conn_nets() shared with J1/J6 on the FPGA sheet; +12 V
  Mini-Fit J901 + bulk; Xilinx 14-pin JTAG J902 from J6; BOOT_M straps DNP;
  every VCCIO -> V18, VP/VN -> GND, MGT pins no-connect) and ctrl.kicad_sch
  (U501 ISO7741 SPI, U502 ISO7741 I2S + IRQ back, U503 ISO7710 AP_RST_N ->
  EXT_RST_N, U504 ISO1610 I2C -> 4x TMP117 on V33D, AP header J501 2x10,
  LED_DBG0..3 + SOM_PG via MMBT3904). XDC: ext_rst_n now has a pin (R27 =
  B71_L2_N = J1-A1, s5b); relay_hp_* pins left unassigned (bom 8 struck).
  Refs rails table extended (V33D, V12SOM, VAP_IO, GND_AP; 2 columns).
  BUG FIXED: cascode_map() regex needed one space before "[get_ports" and
  silently dropped cascode_r[48..63] (column-aligned lines) -> 48/64; now
  64/64. xcheck PASS; ERC = 64 isolated DATRnn (R channel not drawn) + the
  known CASB2_M/P note. bom.md: sec 20/21 "REALISED" paragraphs, new sec
  22 (SoM carrier + "real components still missing" table), open item 22
  (AP decision). Pin maps of ISO7741/7710/1610/TMP117 are from memory ->
  VERIFY; Samtec ADM6 footprint to be downloaded, not drawn.
  NEXT: AP direction (today list) -> J501 becomes a connector or a module;
  relay MPNs -> sec 7 sheet; R channel instance; power sheet last.
- 2026-10-07 STEP 10b (user: Samtec ADM6 catalog PDF). Catalog page has
  the envelope only (60 x 0.635 + 4.72 = 42.82 x 5.00, -01.5 = 2.90 /
  3.32 mm, 5 mm stack with ADF6-03.5); the land pattern is the separate
  Samtec print "RECOMMENDED PCB LAYOUT FOR ADM6-XXX-XX.X-XXX-X-X-X" Rev A
  (ECN-358211) - fetched (Farnell + Trenz mirrors) into datasheets/.
  gen_kicad.write_local_footprints() now writes hw/kicad/bfdac.pretty/
  Samtec_ADM6-60-01.5-L-4-2-A.kicad_mod + fp-lib-table from TABLE 1 -60
  (B 37.465 / C 40.27 / A 42.82), rows +-0.79 / +-1.75, pad 0.356, NPTH
  0.95 diagonal at +-1.27, chamfers at A01/D60. Rendered via kicad-cli
  and checked against the print; ERC footprint-link clean. All eight J
  connectors reference bfdac:Samtec_ADM6-60-01.5-L-4-2-A. bom sec 22
  footprint paragraph rewritten; "footprints to obtain" list shrinks to
  CCHD-957 / MT25QU02G / TMP117-EP.
- 2026-10-07 19:40 USER: AP direction PARKED (bom item 22) - not a
  carrier blocker; J501 2x10 header is the committed isolated interface
  for this revision (isolators are level-translating, VAP_IO 1.8 or 3.3).
  NEXT (FPGA board MVP, in order): R-channel instance (CELL x64 / CORE /
  IV / clock root U303 consuming DATR01..64) -> sec 7 output routing once
  relay MPNs land -> pin-map VERIFY pass (ISO7741/7710/1610, TMP117,
  CCHD-957, MT25QU02G) -> power sheet last.
- 2026-10-07 STEP 11 (user: "proceed with the secondary channel").
  gen_kicad: the cell/core/iv/refs code moved out of main() into
  build_channel(ch, ...) and runs twice. Sheet.chan drives (a) a _L/_R
  suffix on every channel-local global label (SHARED_NETS = rails,
  REF5/REF5F, GND exempt) and (b) chan_ref() designator offsets for R
  (cells +1000, refs 9xx->7xx, Q3xx->Q4xx, core/IV +60 - +50 first
  collided R core C51-53 with L IV C50-53). L-only blocks: rails PWR_FLAG
  table, U901 REF7050 chain + U902A buffer (R's U702A = spare follower).
  New files cell_r/core_r/iv_r/refs_r.kicad_sch + clkr.kicad_sch (U303
  root, U330-U337 leaves, R350/R351/R360-367/R600-663, C370-396) via a
  shared fanout() helper; XOCLK now a global net. Root on A1: 2 x 64
  CELL sheets (CELLLnn / CELLRnn) + 10 sub-sheets, explicit sheet names
  (CORE_L / IV_R ... - duplicate sheet names would have been an ERC
  error). SOM sheet designators 9xx -> 8xx (collided with REFS R901 /
  C901-C907). kicad_xcheck: loops over both refmap instances (cell/global
  and cell_r/global_r) + a new channel-short test (no L deck endpoint
  shares a KiCad net with an R endpoint off the shared rails). RESULTS:
  xcheck PASS 1300/542 per channel, no shorts; ERC 2 (the CASB2_M/P
  notes, now one per REFS sheet); no annotation errors (dup-ref scan
  shows only the intentional THAT300 multi-unit Q3xx/Q4xx). bom sec 22
  "Right channel - DONE" paragraph; missing-components table shrinks to
  relays / AP / power / 3 footprints / pin-map VERIFY.
  NEXT: sec 7 output routing (relay MPNs) -> pin-map VERIFY pass ->
  power sheet.
- 2026-10-07 20:31 USER RULING: relay = Panasonic AGN220A12 (GN, 2 Form
  C, dual-coil latching, 12 V coil, Au-clad Ag-Pd twin contacts; AGN
  preferred over the TQ2SA-L2-12V runner-up for size). Coil rail =
  V12SOM branch; driver = ULN2003A per channel (6 pulsed low-side
  outputs = 3 relays x set/reset); FPGA pulse timing (20 ms) is an RTL
  follow-up; power-on mute pulse rule stands. bom sec 7 + missing table
  updated. Datasheet VERIFY list: coil R / must-operate, min pulse
  width, TH vs SMD suffix (X/Z), 1 A/30 VDC + dry-circuit rating.
  NEXT: sec 7 sheet in gen_kicad (K1/K2/K4 x2, ULN2003A x2, R0 tap
  string, XLR, mute shunt) once the datasheet is in datasheets/.
- 2026-10-07 20:36 GN DATASHEET READ (ASCTB13E 2022.10, saved as
  datasheets/Panasonic_GN_relay_mech_eng_gn.pdf). CORRECTION: the GN
  family has NO 2-coil latching (functions 0 / 1 = 1-coil latching /
  6 = high-sens); AGN220A12 is not in the catalog -> the 20:31 "dual
  coil + ULN2003A" ruling was from memory and is withdrawn. Also 10.6 x
  5.7 x 9.0 mm (standing; misses the <= 6 mm preference). Verified:
  1-coil latching 12 V = 1440 R / 8.3 mA / 100 mW, set/reset <= 75 %,
  pulse >= 10 ms; contacts AgPd + Au-clad, 1 A 30 VDC, 10 uA/10 mV.
  bom sec 7 rewritten as a 3-way decision: (A) AGN210A12 + DRV8220
  H-bridge per relay (1.8 V logic OK), (B) TQ2SA-L2-12V 2-coil +
  ULN2003V12, (C) AGN200A12 non-latching + ULN2003V12 (0.84 W held).
  WAITING on the user.
- 2026-10-07 20:45-21:25 MUTE GUARANTEE + MEMS EVALUATION (user asked
  how the output stays muted until init completes, then proposed MEMS
  relays, ADGM3144/ADGM3121). Mute: a latching K4 cannot guarantee
  muted-at-power-up without a pulse; a single-side-stable K4 with the
  NC contact grounding the output does (coil off = muted, no FPGA/no
  power needed); unmute = FPGA GPIO AND DONE AND power-good. MEMS:
  datasheets/adgm3144.pdf (Rev. 0) read and compared to the GN sheet on
  numbers only. ADGM3144 wins held power (8 mW vs 100 mW), area (10x),
  cycles (1e8), off-isolation (-119 dB). Fails: abs max +-7 V on /
  +-10 V stand-off vs 48 V P48 at the XLR (4.8x over; GN 750 Vrms /
  1500 V surge); RF-pin ESD 150 V HBM Class 0B at a human-touched
  connector; open-only (cannot ground the muted output -> sec 7 rule
  fails, node floats on 10 M); THD only published at -103 dBc @ 0.88
  Vrms/300 R vs -140 dB target at 3 Vrms (37 dB short, unproven);
  dRon 0.8 R -> 0.27 % leg imbalance vs 0.1 % budget. Secondary: VINH
  2.0 V (level shifter from 1.8 V bank), 10 MHz charge-pump
  feedthrough, 80 V VCP by the output, continuously-on wear-out. The
  power/area wins are on non-binding constraints and do not offset
  abs-max failures. Earlier replies that scored the MEMS wins before
  the fails read as "defending" it; the user asked for the ultimate
  position.
- 2026-10-07 21:31 USER RULING - DECISION MADE: electromechanical
  relays, NO MEMS at this point. Technology closed; reopen only for a
  MEMS part with >= +-50 V stand-off, >= 2 kV HBM on the RF pins and
  published THD <= -140 dB at >= 3 Vrms/300 R. bom sec 7 + missing
  table updated. Recommended variant set (awaiting explicit
  confirmation): K4 = AGN200A12 single-side stable (NC = output to
  GND, 140 mW held/channel, 0.28 W/unit), K1/K2 = AGN210A12 1-coil
  latching + DRV8220 H-bridge (zero held). Coil rail V12SOM.
  NEXT: confirm variant set -> sec 7 sheet in gen_kicad (K1/K2/K4 x2,
  drivers, R0 tap string, XLR, mute shunt, unmute gating) -> pin-map
  VERIFY pass -> power sheet.
- 2026-10-07 21:52 USER CONFIRMED the variant set ("if by math the
  electromechanical relay is best, we use it"; K4 recommendation
  honoured): K4 = AGN200A12 single-side stable (NC grounds the output,
  140 mW held/channel), K1/K2 = AGN210A12 1-coil latching + DRV8220
  H-bridge each, K4 low-side switch gated by relay_line_mute AND DONE
  AND power-good, all coils on V12SOM. High-sensitivity AGN26xA12 for
  K4 considered and not taken (70 C ambient ceiling vs 80 mW/unit).
  GN strengths recorded for the design: 1500 V open-contact / 2500 V
  contact-coil surge (FCC68 / Telcordia), AgPd+Au dry-circuit contacts
  (10 uA/10 mV), 2 Form C grounding of the unused side, NC-contact
  fail-safe mute, <= 4 ms, 50e6 mechanical life; weak points 9 mm
  height and 1-coil-only latching (-> H-bridge driver). bom sec 7 +
  missing table updated. Relay decision CLOSED.
  NEXT: sec 7 output-routing sheet in gen_kicad (K1/K2/K4 x2, DRV8220
  x4, K4 switch x2, R0 tap string, XLR, unmute gate) -> pin-map VERIFY
  pass -> power sheet.
- 2026-10-07 22:02 R0 LEVEL STRING - FOUND NON-FUNCTIONAL (user: "the
  circuit is not functional"). The R0 taps were the sec 5 filter
  termination bridged by the hi-Z V-stage; ruling 2 (2026-09-21)
  removed both and nothing replaced the level mechanism. CORRECTION to
  my 21:57 claim: R_off is NOT independent of R_f - iv_n5.py line 14 /
  bom 4 size I_off = I_DC + V_VG/R_f so the output sits at 0 V DC; a
  switched R_f moves the output DC (180 R -> +1.33 V, 90 R -> +2.67 V)
  unless R_off is switched with it. Options costed: (B) output divider
  Z_out = 0.222 R_s -> -1.74 dB load-dependent at 600 R, rejected;
  (A) parallel-add R_f||C_f + R_off add on one contact per level
  (540||0.67n + 1486 R -> 4 V; 135||2.6n + 371 R -> 2 V; pole fixed,
  DC fixed, loop never opens) but buffer DC sink 14.8 -> 22.2 -> 44.4
  mA: +0.77 W/unit at 4 V, +3.1 W/unit at 2 V held, +4 relays +4
  DRV8220 +8 networks; (C) digital: LEVEL caps VOLUME, SNR 132.8 /
  129.3 / 123.3 dB0 sim, N1 is defined at 6 V, D1 improves, zero parts.
  Recommended (C).
- 2026-10-07 22:14 USER RULING: "go with your suggestion" -> (C)
  DIGITAL LEVEL, K1/K2 + R0 string STRUCK; XLR = Neutrik NC3MAH
  placeholder (connector decision deferred); build-out 10 R per leg
  outside the loop taken as default (revisit); PG_A15 = placeholder
  net from the power sheet. STEP 12 gen_kicad: new out.kicad_sch (A3)
  - R670-R673 10 R RG1608P, K601/K602 AGN200A12 (local box symbol,
  coil 1/8, COM 4/5, NC 3/6, NO 2/7 ** VERIFY p.7 **, SMD footprint
  TODO), J601/J602 Connector_Audio:XLR3_Ground (NC3MAH placeholder),
  U602 SN74LVC1G11 @ V18 = RLY_LINE_MUTE AND FPGA_DONE AND PG_A15 ->
  UNMUTE_EN -> U601 ULN2003V12 (Transistor_Array:ULN2003A symbol,
  SOIC-16 D, COM = V12SOM) -> coils. FPGA_DONE = new carrier pin J2 A1
  VUP_SELECTMAP_DONE (alinx_used). CTRL_PINS: RLY_LEVEL0/1 removed
  (P26/N29 now no-connect on J1; RTL ports remain); ctrl-sheet NC
  stubs for the relay nets removed. OUT_PARTS table added. RESULTS:
  gen OK, xcheck PASS 1300/542 both channels, ERC 2 (CASB2 notes),
  netlist: OUT_P_L = C23/R23/U3.6/R670.1, OBP_L = R670.2/K601.2,
  KC_L = K601.8/U601.16, FPGA_DONE = J2.A1/U602.3, PG_A15 =
  R674.2/U602.6. bom sec 4 R_ld struck, sec 7 rewritten (ruling,
  realised sheet, table), missing table updated. Remaining for sec 7:
  AGN200A12 footprint + pin VERIFY, XLR decision, PG_A15 source
  (power sheet), SoM DONE pull-up VERIFY, RTL LEVEL -> digital cap.
  NEXT: pin-map VERIFY pass (ISO7741/7710/1610, TMP117, CCHD-957,
  MT25QU02G, AGN200A12) -> power sheet.
- 2026-10-08 10:54 K4 RELAY CHANGED (user): AGN200A12 -> Omron
  G6K-2F-Y DC12. User could find no Panasonic pin map / footprint;
  his reading of the GN diagram (COM 3/6, NC 2/7, NO 4/5) equals the
  map decoded from the KiCad Relay:G6K-2 symbol graphics (armature
  rests on the filled NC contact at pins 2/7; coil 1(+)/8) - two
  sources agree, and the G6K has a library footprint
  (Relay_SMD:Relay_DPDT_Omron_G6K-2F-Y). User chose the Omron for
  lowest coil power (100 mW vs 140 mW); the 70 C ambient ceiling is
  accepted because K4 is at the rear-panel/XLR edge of a ~20 W box
  (TMP117 ambient sensor validates). Also surveyed: Kemet EE2-12NU
  (lib symbol + footprint, 140 mW, pins coil 1/12, COM 4/9, NC 3/10,
  NO 5/8 by the same decode) kept as the 85 C fallback. gen_kicad:
  local AGN200A12 symbol removed, OUT_PARTS k4 = G6K-2F-Y DC12,
  K601/K602 = Relay:G6K-2 pins 1 V12SOM / 8 KC_x / 3,6 XLR / 4,5
  build-outs / 2,7 GND. xcheck PASS, ERC 2, netlist XLR_HOT_L =
  J601.2/K601.3, OBP_L = K601.4/R670.2. bom sec 7 + missing table
  updated. G6K coil/contact figures are from memory -> VERIFY vs
  en-g6k.pdf in the pin-map pass.
- 2026-10-08 12:30 PIN-MAP VERIFY PASS (datasheets/ TI_ISO7741,
  TI_ISO7710, TI_ISO1640, TI_TMP117, Omron_G6K; pdf2txt.py moved to
  pymupdf for the encrypted Omron PDF). Results:
  * ISO7741 (SLLSEP4K): box symbol correct.
  * ISO7710 (SLLSER9E) D package: **from-memory map was WRONG** -
    VCC1 = pins 1 AND 3, IN = 2, GND1 = 4, GND2 = 5, OUT = 6, NC = 7,
    VCC2 = 8. Ours had IN on 3 (AP_RST_N shorted to VCC1) and GND1 on
    2. Fixed: pin 3 = VCC1B -> VAP_IO, pin 2 = INA.
  * ISO1610: TI 404 - the MPN does not exist. The bidirectional I2C
    isolator is **ISO1640** (SLLSFC2D, ISO1640BDR). Pin map identical
    to our box (1 VCC1 2 SDA1 3 SCL1 4 GND1 | 5 GND2 6 SCL2 7 SDA2
    8 VCC2) but supply is NOT 1.71-5.5 V as bom sec 20 said: side 1
    3.0-5.5 V, side 2 2.25-5.5 V. Sides swapped so the TMP117 bus
    (V33D) is side 1 and the AP (VAP_IO) is the wider side 2 ->
    constraint: VAP_IO >= 2.25 V (AP still open, item 22).
  * TMP117 (SNOSD82D): box correct; thermal pad not internally
    connected, datasheet recommends leaving it unsoldered on rigid PCB.
  * G6K-2F-Y DC12 (en-g6k p.3/p.6, page rendered and read): 12 V coil
    1,315 ohm / 9.1 mA / ~100 mW (memory said 1,440 / 8.3), must
    operate <= 80 %, release >= 10 %, max 150 %, -40..70 C, P-level
    10 uA @ 10 mV, bifurcated crossbar Ag/Au-alloy. Terminal diagram
    (top view): coil 1(+) / 8(-), COM 6/3, NC 7/2, NO 5/4 = the
    schematic (K601.1 = V12SOM, .8 = ULN sink: polarity right).
  gen_kicad regenerated; xcheck PASS 1300/542 per channel; ERC 2
  (CASB2 notes); netlist U503/U504/K601 pins dumped and checked
  (utils/_netpins.py). bom sec 20/21 + missing table updated.
  STILL OPEN: CCHD-957 (Crystek URL 404 - fetch by hand), MT25QU02G
  ball map, BOOT_M strap need, SoM DONE pull-up/level (Alinx manual).
- 2026-10-08 13:50 CCHD-957 VERIFIED (user dropped datasheets/CCHD-957.pdf,
  Rev N 25-Aug-2026; page 2 rendered and read). Pad table: 1 E/D,
  2 GND, 3 OUT, 4 Vcc = our box. Tri-state table: E/D open or >= 0.7 Vcc
  active, <= 0.3 Vcc High Z (200 ns disable, 1.5 mA standby) -> the
  bom 1.1 "mux at the XO enables" scheme is valid. Footprint written in
  write_local_footprints(): bfdac:Crystek_CCHD-957 from the SUGGESTED
  PAD LAYOUT - 4 pads 0.050 x 0.090 in (1.27 x 2.28), centres 0.200 x
  0.280 in (5.08 x 7.11), body 0.560 x 0.360 in (14.2 x 9.14), pin 1
  at the dot corner (top view bottom-left), CCW. FP["CCHD957"] on the
  symbol and FPGA_PARTS xo/xo2. Regenerated: xcheck PASS, ERC 2,
  Y301 netlist 1 CLK_SEL_N / 2 GND / 3 XO0 / 4 V33CLK.
  STILL OPEN: MT25QU02G ball map, BOOT_M strap need, SoM DONE
  pull-up/level (Alinx manual).
- 2026-10-08 15:10 MT25QU02G VERIFIED (datasheets/Micron_MT25QU02G.pdf =
  mt25q-qlkt-U02-CBB-S-IT Rev C, fetched from part-elec mirror; Micron
  URLs 404). Fig. 4 rendered: **from-memory ball map was WRONG** -
  RESET# was on B4 (actually VCC) and VCC on C3 (actually DNU), so the
  flash would have had no supply. Real: A4 RESET#, B2 C, B3 VSS, B4 VCC,
  C2 S#, C4 W#/DQ2, D2 DQ1, D3 DQ0, D4 HOLD#/DQ3. Pin-config "8" in the
  MPN = dedicated RESET# (internal pull-up) + HOLD# shared on DQ3; our
  V18 strap on RESET# and 10k on DQ3 are right. Footprint written:
  bfdac:Micron_T-PBGA-24_6x8mm_Layout5x5_P1.0mm (Fig. 6: 5x5, 1.0 mm,
  dia 0.40 SMD pads, 6x8 body, A1 absent, 24 pads). Regenerated: xcheck
  PASS, ERC 2, U320 netlist A4/B4 -> V18, B3 -> GND, data balls OK.
  USER 2026-10-08: no dedicated ACVU13P manual exists -> BOOT_M strap /
  SoM DONE pull-up stay bring-up items, not datasheet items. Pin-map
  VERIFY pass COMPLETE.
  NEXT: power sheet (17(d)) or XLR connector decision / PG_A15 source.
- 2026-10-08 19:30 SoM CONNECTOR PLACEMENT from Alinx's own files (user:
  no layout drawing exists for the ACVU13 B2B connectors, but the AXVU13G
  carrier .brd and the SoM DXF/STEP are in Downloads\Alinx).
  * ACVU13_BOT.dxf (Allegro export, board coords from top; copied to
    datasheets/): utils/som_connectors.py clusters PIN_BOTTOM into 8 x
    240 pads, exact ADM6/ADF6 pattern (rows +-0.79/+-1.75, span 37.465),
    centres +-47.499 / +-22.159 from the SoM centre; mounting holes on a
    78 mm square (+-39), corner cutouts r 3.175 at +-48.68.
  * AXVU13G.1.0_.brd is Allegro 16.6 binary - KiCad 10's Allegro importer
    (pcbnew.PCB_IO_MGR.Load(ALLEGRO)) reads it: 1010 footprints, 16 Cu
    layers, 38k tracks, nets intact. utils/brd_connectors.py dumps J1-J8
    (242 pads each) with pin names + nets: resolves J numbering AND pin
    A1 per connector. Table -> gen_kicad.SOM_CONNECTORS (SoM centre
    origin, y up): J1/J2 left edge rot -90 (pin 1 bottom, row A
    inboard), J3/J4 bottom rot 0 (pin 1 right, row A inboard), J5/J6
    right rot 90 (pin 1 top, row A inboard), J7/J8 top rot 0 (pin 1
    right, row A OUTBOARD). Alinx mounts the SoM turned 90 deg vs the
    SoM's own frame; no mirror.
  * FOOTPRINT FIX: Alinx's ADM6 NPTH are pin-1 end ON the centreline and
    pin-60 end 1.27 toward row A. Re-read the Samtec print: it says the
    same - my 2026-10-07 "+-1.27 diagonal" was a misread. Fixed in
    write_local_footprints().
  * gen_kicad.write_som_seed_board() -> hw/kicad/som_seed.kicad_pcb:
    J1-J8 placed with our footprint around (150,150), 100x100 SoM
    outline + 78 mm hole marks on Cmts.User. Separate file so it can
    never clobber a real layout.
  * utils/som_seed_check.py (KiCad python): every pad of all 8
    connectors vs the Alinx board after centre alignment -> worst
    deviation 0.0001 mm, PASS.
  RESOLVED from ACVU13.1.stp (utils/step_probe.py, text parse of the
  cylinders + product list; copied to datasheets/): SoM outline is
  **106 x 106** (DXF BG_OUTLINE -3..103), not 100. Two hole sets:
  corners +-48.682 (97.364 mm square, 4.318 from the edge) = product
  'MH_250H125' = dia 3.175 hole / 6.35 pad -> the M3 STANDOFFS; inner
  +-39 (78 mm square) = dia 4.0 / 5.5 ring on the SoM = heatsink/fan
  through-bolts (STEP has a FAN90X90 product). The Alinx carrier .brd
  has BOTH sets, all drilled dia 4.0 (rings 6.35 / 5.5). gen_kicad:
  SOM_SIZE 106, SOM_MOUNT_HOLES both sets with drill/ring; seed board
  redrawn and re-checked (PASS 0.0001 mm). USER 19:13: the 78 mm set
  are SUPPORT STANDOFFS (centre support under mating force; the SoM's
  fan/heatsink shares the pattern) - relabelled. Swept the Alinx carrier
  for any other drill >= 0.8 mm under the 106 x 106 SoM area: none
  besides the 8 holes + 16 ADM6 alignment NPTH; carrier rings are
  plated on isolated nets (Net_2..9). STILL OPEN: keep-out height
  under the SoM (5 mm nominal stack; STEP z is component-local, so
  measure the tallest SoM bottom part in a CAD viewer).
    - 2026-10-11 17:55 POL LDO / PRE-REG / UNMUTE INTERLOCK LOCKED (user) ->
      bom 17(m). Per-LDO headroom from datasheets (LT3045/LT3094 1.0 V PSRR
      condition + 1 % + harness = 1.2 V on 15 V rails, 1.1 V VE1, 1.0 V on
      3.3 V; ADP7158 0.7 V; TPS7A20 0.3 V), ceiling 1.5 V. Pre-reg rails:
      P16A +16.2 / N16A -16.2 / V8P3 +8.3 (new, VE1 only) / V4P3 +4.3 (new,
      all 3.3 V LDOs; replaces V4P0); VP10 deleted. POL heat 2.7-3.4 W
      stereo. Datasheet strapping found BOTH existing LT3045s (U906/U908)
      wrong: ILIM floating (must be GND) and PGFB to GND (forces 2 mA
      fast-start -> OUT rails to V_IN). PGFB dividers on all 7 LT30xx
      (887k/412k/180k over 20k, 1 nF) = PG at 90 % + fast start. PG_ALL =
      wired-AND of 7 PG + TPS3890 on V33FF (VDD from V4P3, SENSE 649k/100k;
      ADP7158/TPS7A20 have no PG pin), 10k to V18 -> U602 (replaces R674
      dummy) AND FPGA GPIO; MUTE_N from firmware after config + PG_ALL +
      heat-soak timer (120 s placeholder, derive from thermal_n4.py).
      Sequencer/PMIC rejected. Rail taxonomy recorded (digital / digital-in-
      analog-path / converter / I-V / SoM).
      NEXT: draw POL stage on the power sheet, fix U906/U908, PG_ALL nets on
      OUT + CTRL, pre-reg rail flags; verify TPS3890 pinout/400 mV ref.
    - 2026-10-11 20:17 RAIL TELEMETRY LOCKED (user) -> bom 17(m2): TI
      UCD90120A on the TMP117 sensor I2C bus (V33D, behind ISO1640), 12 MON =
      8 POL + 4 pre-reg rails via dividers (negative-rail network VERIFY);
      telemetry + NV fault log only, NOT in the mute path (PG_ALL wired-AND
      + TPS3890 unchanged, no level shifter - open-collector to V18). AP
      configures it over the bus at boot (PMBus = I2C transactions): Fusion
      export checked in as data, USER_DATA config version -> replay +
      STORE_DEFAULT_ALL + SOFT_RESET if blank/mismatch; polling for alerts;
      4-pin PMBus header DNP. Rejected ADM1266 / UCD9090A / ADS7138.
      NEXT unchanged: draw POL stage (power sheet), fix U906/U908, PG_ALL on
      OUT + CTRL, UCD90120A + dividers + header on CTRL, pre-reg flags.

    - 2026-10-12 DUAL-MONO POL + 2x UCD90120A LOCKED (user) -> bom 17(m3):
      all 8 POL rail types per-channel (nets *_L/*_R); L/R matching via shared
      REF5F (calibrated anyway); VEE15/VE1 shared would couple channels;
      V33CLK shared would run LT3045 at abs-max. Counts: 14x LT30xx + 2x
      ADP7158 + 2x TPS3890; PG_ALL = wired-AND(14 PG, 2 supervisor) + 10k
      to V18. Telemetry = 20 rails > any single monitor (UCD90240 obsolete,
      UCD90160A/ADM1266 short) -> 2x UCD90120A on the sensor bus, each
      covering its channel's 8 POL + shared pre-regs; distinct addresses via
      analog PMBUS_ADDR0/1 resistor straps (0x7E default prohibited; clear of
      TMP117 0x48-0x4B; strap values VERIFY). RESET/TRST/TDI/TMS straps per
      datasheet; PMBALERT# pullup present, unrouted.
      NEXT: draw power sheet (14 LDOs + 2 ADP7158 + 2 TPS3890 + PG_ALL),
      move U906/U908 class LDOs off REFS, PG_ALL on OUT+CTRL, 2x UCD + 20
      MON dividers + straps + DNP header on CTRL, pre-reg flags.

    - 2026-10-12 POWER ARCHITECTURE DRAWN + VERIFIED (gen_kicad.py ->
      hw/kicad/, xcheck PASS / ERC clean):
      POWER sheet: J603 Mini-Fit 2x3 pre-reg entry (P16A/N16A/V8P3/V4P3 +
      2x10u bulk each), PG_ALL wired-AND node + R1701 10k pull-up to V18,
      U1701 TPS389001 supervisor on V33FF (VDD=V4P3 survives a V33FF
      collapse; SENSE 162k/100k -> 3.01 V trip, VITN 1.15 V per SBVS227 -
      the earlier '400 mV' figure in 17(m) was wrong). POL placement per
      user ruling (non-pre-reg LDOs live on the sheets they power): REFS
      x2 carries U906 VE1 (SET driven by U905A via VE1_SET_x), U908 P5A,
      U909 P15A, U910 N15A, U911 VEE15 (LT3045/LT3094, PGFB dividers
      mandatory - the old PGFB->GND strapping held the part in 2 mA fast
      start and pegged OUT; EN/UV->IN, ILIM->GND, VIOC->GND on the 3094s);
      IV x2: U685 V_ROFF LT3045 + BLM18 bead/bulk (VROFF_RAW -> v_roff);
      CLKR: U340 V33CLK; XLAT: U460 V33FF ADP7158 (REF/BYP/REF_SENSE/
      VREG bypass per datasheet); CTRL: U512 V33D TPS7A2033 + U510/U511
      2x UCD90120A (distinct resistor-strapped addresses 10k/10k vs
      10k/20k on analog PMBUS_ADDR0/1, on SENS_SCL/SDA behind ISO1640;
      13/13 MON inputs each - U510 covers the L POLs + V33CLK/V33FF/
      V33RLY + 4 pre-regs, U511 the R POLs + V33D/V18/V12SOM + same
      pre-regs = every rail on the board is monitored; neg rails via
      100k-to-rail + 10k-pull-up-to-V33D + BAT54 clamp; straps: RESET
      10k+1nF, TRST/TRCK 10k down, TDI/TMS/PMBALERT 10k up, PMBUS_CNTRL
      GND; J505 4-pin PMBus service header DNP). OUT: R674 dummy ->
      PG_ALL into U602 unmute gate (PG_ALL AND RLY_LINE_MUTE AND
      FPGA_DONE); FPGA J1 PG_ALL pin wired on CTRL. DEVIATION from 17(m3)
      text: V33CLK/V33FF stay BOARD-SHARED (single nets, not _L/_R) -
      the clock fanout and translator/FF islands are single shared
      silicon, so per-channel rails there would join at the same pins;
      dual-mono applies to the six analog rail types + V_ROFF.
      VERIFICATION: kicad_xcheck RESULT: PASS (L/R 1300 endpoints, no
      channel shorts); ERC = the 2 known warnings only (CASB2_P/M
      intentional tie on each REFS). Debug root causes fixed: refdes
      collisions vs the 1xxx/2xxx cell-ref space (new parts moved to
      U17xx/R17xx/5xx/685+/480+/526-599/8xx-safe bands), and a systematic
      layout bug - vertically stacked passives at <12.7 mm pitch have
      overlapping pin stubs (R pin2-GND stub lands on C pin1-SET stub,
      10-11 mm pitch rows chain-merged MON divider columns rail->GND,
      same for strap columns and 8 mm decap stacks; fixed by >=14-15 mm
      pitch or column offset; C1711 stub end coincided with U1701 pin2
      stub -> V4P3 shorted to GND, moved). No PWR_FLAG on PG_ALL (OC
      wired-AND, not a rail) and removed the V33D/V33CLK/V33FF/V33RLY
      flags now that real on-board drivers exist.
      NEXT: layout/annotation review of the generated sheets; sheet-
      metal/harness interface (J603 pinout vs the tube); bom.md part-list
      refresh against the generated refdes set.

    - 2026-10-12 K4 RELAY TYPE RE-CONFIRMED (user): non-latching G6K-2F-Y
      DC3 stays. Held cost accepted: 33 mA / ~100 mW per channel on
      V33RLY while unmuted (~200 mW box total) - the premium for
      de-energised = muted (spring NC shunt works with no power, no
      FPGA). Latching (G6KU + H-bridge) rejected for the MUTE path:
      holds last state through power loss, cannot guarantee NC on
      mid-play failure. Coil economiser (PWM the driver ~55 % after
      pick) rejected by user: PWM on a coil rail adjacent to the XLR is
      a potential noise injection not worth ~100 mW. Level select stays
      DIGITAL (LEVEL register); no K1/K2, no H-bridges, no latching
      relays remain in the design.

    - 2026-10-12 TEST POINTS DRAWN (gen_kicad.py -> 134 x Connector:TestPoint
      + 16 x 1k isolation resistors): helpers tp()/tp_stub() implement the
      21:14 rules - (a/b) signal, clock, cell-drive and summing nodes reach
      a 1.0 mm SMD pad through a 1k series stub on a TP_* local net so the
      probe can never sit on the signal path; (c) rails / references /
      control / GND get THTPad_2.0x2.0 hook pads; (d) every bank ends in
      GND pads.  Map: POWER 9 (P16A/N16A/V8P3/V4P3/V18/PG_ALL/SNS_V33FF +
      2xGND); REFS_L 22 + REFS_R 19 (P15A/N15A/VEE15/VE1/P5A/V8P3/V4P3,
      VB1/VCM/VFR/VREF/V_VG/CASB2_P/PADB_BASE/PADB_EP/VE1_SET/MID_P, L-only
      REF5/REF5F, GNDs); IV 11/ch (V_ROFF/P16A/N15A/P15A/V_VG, OUT_P/M on
      1.0 mm pads, COL_P/COL_M through R688/R689 1k, 2xGND); CLKR 7
      (V33CLK/V4P3, XOCLK + MCLKR01/64 through R845-847 1k, 2xGND); FPGA 5
      (MCLK_FPGA + MCLK01/64 through R327-329 1k, CLK_SEL, GND); XLAT 11
      (V33FF/V18/V4P3, DAT01/32/64 + DATR01/32/64 through R470-475 1k,
      2xGND); CTRL 15 (V33D/V12SOM/SENS_SCL/SDA/SPI x4/EXT_RST_N/
      FPGA_IRQ_N/LED_DBG0/I2S_BCLK/I2S_DATA, 2xGND); SOM 12 (V12SOM/V18/
      FPGA_DONE/JTAG x4/BOOT_M x3, 2xGND); OUT 12 (V33RLY/V4P3/
      RLY_LINE_MUTE/FPGA_DONE/PG_ALL/UNMUTE_EN, OUT_P/M L+R on 1.0 mm
      pads, 2xGND).  Layout review still owed: pad keep-outs against the
      match/capacitance budget (rule e) are layout-time placement, not
      drawn geometry.
      VERIFICATION: kicad_xcheck RESULT: PASS (1300 endpoints/channel);
      ERC = the same 2 intentional CASB2_P/M warnings - no new violations,
      no net merges (134 TPs resolve in bfdac_analog.xml).

    - 2026-10-12 REGULATION TIER B + 3-CONNECTOR HARNESS LOCKED + DRAWN
      (user): compared shared-final-LDO (A) vs shared-pre + per-channel-POL
      (B) vs fully-mono (C). A rejected: a shared final node removes
      LDO-PSRR isolation of channel-correlated rail currents -> crosstalk
      ~-110..-130 dB0, marginal vs the -120 dB0 spur spec. B locked (= the
      drawn design; residual ~-140 dB). C unnecessary (pre-reg drift is
      invisible after LDO regulation). User's 3-edge connector plan drawn:
      J506 2x12 left edge (CTRL) absorbs J501 + J801 = 3x V12SOM + 3x GND
      + AP-domain set (SPI/I2S/IRQ/RST/I2C/VAP_IO/GND_AP); J603 top +
      J604 bottom (POWER) = 2x4 each carrying the SAME shared pre-reg
      rails P16A/N16A/V8P3/V4P3 + per-rail GND - tube Y-fans-out, each
      channel's POL cluster draws from its own harness leg. J801 struck.
      VERIFICATION: xcheck PASS, ERC = 2 known warnings; J506/J603/J604
      pin nets confirmed in bfdac_analog.xml. Mini-Fit family + signal
      blades near 12 V = VERIFY at connector selection.

    - 2026-10-13 MEZZANINE CONNECTOR FAMILIES SELECTED + DRAWN (user):
      ~30 mm board-to-board stack, split power/signal accepted. Survey:
      no single-shell blade hybrid reaches 30 mm (mPower <=20 mm,
      PowerStrip/30 ~14 mm, mP/SEARAY8/Gecko-MT <=10 mm; FX18 reaches it
      but only ~12 A on MF contacts). LOCKED (bom 17(m6)):
      J506 = Hirose FX18-40 socket (10-45 mm mated family) - AP digital
      set, odd pins = signals, even = GND_AP beside each; SOM_PG added.
      J507/J508 = Wuerth REDCUBE press-fit terminals (M4, 60-100 A class)
      = +12 V/GND board-to-board feed AND conductive standoffs.
      J603/J604 = 0.100" 2x4 stacker headers (Samtec TW/ESQT class,
      ~3 A/pin vs <=0.5 A/rail) - same four shared pre-reg rails.
      VERIFICATION: xcheck PASS; ERC = 2 known CASB2 warnings + 3
      footprint_link warnings (BFDAC_Footprints FX18/REDCUBE not drawn
      yet - layout task). J801/J501 absorbed; stale doc refs updated.

    - 2026-10-14 PER-CELL MEASUREMENT, INDEPENDENT L/R + SUMMING ACCESS:
      SPI writes 0x18 (L), 0x19 (R): enable[7], add-cell[6], index[5:0].
      Reads 0x1D/1E return pending[8] + accepted command[7:0]. Baseline
      selects the next 32 cells cyclically excluding the cell under test;
      test state adds only that cell (32 vs 33), retaining normal 6/8 RTZ.
      A non-enabled channel runs a fixed 32-cell background while the other
      is tested; both may be independently enabled. No I2S/coefficient
      stream is required: diagnostics use the existing cell_clk/8 pacer.
      Mute required before enable; DSP waits 4,000,000 consecutive clocks
      with force_zero and both relay drives low. UNMUTE rejected while
      either diagnostic is enabled or either CDC command is pending.
      Handshakes hold each command bus until acknowledged; reserved bits
      and busy/unsafe commands report sticky[6] + reason C/D/E.
      Measure each cell from settled pre-relay OUT_P/M baseline/test delta
      at the same index. Summing taps check compliance/settling, not cell
      current directly. Existing L COL_P/M taps TP987/988 via R688/689,
      R TP787/788 via R788/789 confirmed. Added dedicated SMD GND pads
      TP992/993 (L), TP792/793 (R): 138 TPs total, IV 13/channel.
      Corrected probe claim: 1k reduces loading, does not eliminate it;
      10 pF gives ~16 MHz probe-path pole. Low-C active probe, never 50 ohms.
      Full host procedure: docs/coef_format_v2.md, per-cell section.
      VERIFICATION: tb_cell_measurement PASS, 260 pattern windows covering
      all 128 cells, L/R independence, busy/format/mute rejects, six-clock
      pulses, command readback, reset and normal-path restoration.
      tb_dac_ctrl_plane regression PASS; tb_vu13p_top full elaboration PASS
      (existing DDR-width/unconnected-port warnings remain). xcheck PASS,
      including new permanent checks for all four probe/resistor/GND/output
      paths; ERC 0 errors, same 5 warnings (2 CASB2 + 3 connector footprints).
      Run targeted simulation: Xilinx/Testbench/run_tb_ctrl_plane.ps1
      tb_cell_measurement (runner supplies SIM/include path); direct
      xvlog/xelab/xsim stages were used for this run. Not yet validated:
      hardware measurements, analog settling/load budget, physical ground
      proximity/stub placement, synthesis/P&R timing and CDC reports.

    - 2026-10-14 MANUAL BRING-UP UI + THREE TESTS + RAIL LEDs LOCKED/DRAWN:
      User: two buttons; Button 1 press count within three seconds selects
      CELL/DC/FREQUENCY, Button 2 advances one held measurement condition.
      Continuous 1/2/3 Hz test LED accepted throughout acquisition; off means
      no active test, not measurement pass. Extra STEP after final RIGHT
      condition completes; no auto-wrap. SELECT hold two seconds cancels.
      bench_test_controller.sv: 10ms debounce, fixed 3s selection window,
      held-button/no-autorepeat handling, safe-start wait, request/ack FSM,
      explicit completion/cancel, persistent mute and clock/PG fault abort.
      All tests run LEFT then RIGHT. CELL has 128 conditions/channel;
      DC has offsets 0,+1,-1,+4,-4 cell-equivalents; FREQUENCY has 1..20kHz
      held tones, peak four cell-equivalents, 32-bit DDS / 1024x16 sine ROM.
      bench_test_stimulus.sv feeds the existing core: cell bypass retains
      RTZ, DC/tone bypass FIR/volume/DPD but retain NS/DEM/RTZ. No AP/I2S/
      coefficients/DDR initialization required. Independent I/V injection
      and a separate V-gain stage were NOT added; these test the full chain.
      SPI 0x1F exposes mode/channel/step/FSM/fault. Local test cannot steal
      an active/pending SPI cell test; SPI unmute/rate/cell writes blocked
      while local owns. Explicit UNMUTE required after completion/abort.
      GPIO: SELECT M29/J1-D20, STEP L29/J1-D19, LED L28/J1-D17 (bank 71).
      Fixed an existing dangerous pin conflict: PG_ALL N29/J1-B7 was still
      an obsolete level-relay output in XDC; now an input used for test
      safety. Undrawn legacy relay_level[1] moved to spare K28/J1-D16.
      New BRINGUP sheet: SW9000/9001 Wuerth 434133025816, 10k to V18 + 1k
      series. D9023 test LED is driven by FPGA through Q9001 MMBT3904,
      nominal 100uA from V12SOM/102k ONLY, not V33D or analog power.
      D9000..9022 = 23 rail indicators: 4 pre-regs + 12 channel POLs +
      V12SOM/V18/V33CLK/V33FF/V33D/V33RLY/VAP_IO. Negative polarity and
      GND_AP isolation preserved. V18 sensed via Q9000, LED powered by
      V12SOM for voltage headroom. Kingbright APT1608LSECK/J3-PRV 0603 red,
      nominal ~100uA (Vf/visibility first-article check required); steady
      operation, removable series resistor for comparisons, no reference/
      bias/SET/summing-node loading. Rails must still be measured.
      VERIFICATION: controller TB PASS (317 checks, every test step and
      L/R boundary, debounce, 1/2/3Hz, selection rejection, cancel, fault,
      held buttons, delayed ACK, reset); stimulus TB PASS (346 checks,
      80 tone frequency cases across both clock families/channels, DC,
      CDC, invalid commands and fault shutdown); cell/core integration
      TB PASS (262 pattern windows + all ten manual DC conditions through
      NS/DEM + manual tone output + mute/fault handling). Control-plane
      regression PASS including local/SPI arbitration and status readback.
      Full top-level elaboration PASS; existing DDR TB width warnings remain.
      Generator regenerated, xcheck PASS (1300 deck endpoints/channel,
      summing taps plus new UI/rail LED checks); ERC remains 0 errors and
      5 known warnings (2 CASB2 + 3 connector footprint links).
      No full FPGA synthesis/P&R or physical measurements run. Board layout,
      new CDC/timing sign-off, analog settling, external acquisition accuracy
      and 100uA LED visibility remain first-article/implementation checks.
      The DDS is a bring-up frequency-response source, not a certified
      -115/-125dBc distortion-test stimulus. Full operating/register details
      are in docs/coef_format_v2.md; runner supports tb_bench_controller,
      tb_bench_stimulus and tb_cell_measurement and checks TB_PASS markers.

    - BRING-UP PARTS + LED CURRENT LOCKED (user approval): SW9000/SW9001
      remain Wuerth 434133025816; all 24 new LEDs remain Kingbright
      APT1608LSECK/J3-PRV. Nominal LED current increased from 100uA to
      500uA for bench visibility (supersedes the earlier current entries).
      Resistors: +/-16.2V 28.7k; +/-15V 26.7k; 12V direct 20.5k;
      8.3V 13k; 7.2V 10.7k; 4.3V 4.99k; 3.3V 3.01k.
      Buffered V18/test LEDs use 20k from V12SOM; both MMBT3904 base
      resistors changed to 10k for adequate drive at 500uA. V18 sensing
      now draws roughly 100uA from V18 separately from its V12SOM LED load.
      VAP_IO is sized for 3.3V; at 2.25V it is dimmer (~150uA assuming
      Vf=1.8V). Exact brightness/current still require a first-board check.
      No RTL or test sequencing changes. Schematics regenerated; xcheck
      PASS including explicit 500uA resistor/driver-value checks; nominal
      sizing calculation PASS. ERC: 0 errors, same 5 known warnings
      (2 CASB2 naming ties and 3 unimplemented connector footprint links).

    - REPOSITORY CHECKPOINT / GITHUB HYGIENE (user requested): ignore local
      simulator stdout/stderr, crash dumps, logs, raw e2e captures, KiCad
      session files/reports/plot exports, PDF extraction scratch, duplicate
      vendor ZIP downloads, thermal-result arrays and local Devin settings.
      Fifteen previously tracked reports/raw captures removed from the Git
      index ONLY; local files retained. Golden vectors, source scripts,
      design notes, vendor CAD/PDF references, all current KiCad sheets,
      project libraries, PCB seed and frozen reference netlists retained.
      Keep these inputs versioned: schematic regeneration imports vendor
      footprints from datasheets/, and xcheck consumes hw/ref_netlist.json
      plus hw/kicad/refmap.json. Raw e2e captures are produced by the e2e
      testbench and must be regenerated before running capture-analysis tools.
      Validation before checkpoint: Python compileall (utils/analysis_archive)
      PASS; xcheck PASS; ERC 0 errors / 5 known warnings. Fresh XSim runs:
      tb_bench_controller, tb_bench_stimulus, tb_cell_measurement,
      tb_dac_ctrl_plane, tb_spi_ctrl_plane and tb_dpd_engine all PASS.
      Project-source whitespace checked; original vendor CAD and generated
      PCB-seed whitespace preserved. No full synthesis/P&R was run. The
      mezzanine mating-part/footprint selections remain provisional and
      precede physical layout; this checkpoint is not manufacturing sign-off.

    - SYSTEM ARCHITECTURE / SENIOR ENGINEERING REVIEW HANDOFF:
      Created docs/SYSTEM_ARCHITECTURE.md revision 0.1 against Git baseline
      a7483c1bce6efacb386d27e6f2965bb8e24da593, linked from README.md.
      Covers intent/acceptance, signal and numeric flow, clock/reset/CDC,
      memory/boot/control/calibration, converter/I-V interface, power/ground,
      PCB/mechanical intent, manual tests and verification limitations.
      Includes 20 open findings with evidence, proposed priority and closure
      actions, plus architecture/FPGA/circuit/layout/physical review gates.
      Concrete source disagreements include I2S direction, MCLK signaling,
      clock-select polarity and SPI cell-test versus automute busy semantics.
      Additional review concerns include rate/watchdog compatibility, DPD
      deadline at the actual 45/46-cycle cadence, AP isolation crossing,
      coefficient-bank consistency, calibration operating point and safety.
      Prior passing unit/ERC checks do not close these integration findings.
      Documentation-only work: no RTL/circuit fixes or new hardware claims.
      Source links checked against tracked files; clock/rate/delay arithmetic
      checked. Existing verification results are labelled reported evidence,
      not tests rerun during document preparation. Senior review still owed.

    - 2026-10-16 STREAM CLOCK/RATE OWNERSHIP LOCKED (user):
      AP owns knowledge/notification of the PCM stream sample rate and format.
      FPGA validates the request and owns coherent MCLK selection, interpolation
      ratio and derived I2S BCLK/LRCLK, including safe transition/readiness.
      FPGA = I2S master; AP = slave transmitter. Oscillators remain the physical
      converter/reclock MCLK source; no separate AP MCLK export.
      Maximum native PCM input = 384kHz. Supported-rate intent:
      44.1/48 -> x128; 88.2/96 -> x64; 176.4/192 -> x32; 352.8/384 -> x16.
      Conversion remains 5.6448/6.144MHz; BCLK=64*Fs for two 32-bit slots.
      AP does not independently program oscillator/core/interpolation ratios.
      AP filter selection is policy; FPGA validates rate compatibility.
      Unsupported rate/format requests rejected; mute/quiesce, configure,
      flush/reset and applied-rate/readiness precede normal playback.
      Source-ready/underrun contract still needed: locally generated clocks
      do not prove the AP is transmitting valid audio.
      Recorded in SYSTEM_ARCHITECTURE.md revision 0.2, bom.md and the protocol
      document. The existing RATE family bit and fixed-x128 datapath do not
      implement this contract. Register encoding, rate-dependent filters and
      processing, I2S master RTL, watchdog and timing validation remain pending.
      R01/R04 ownership/rate decisions are settled; R01-R04 implementation
      findings remain open. Documentation update only; no RTL changes.

    - 2026-10-16 R01-R04 RTL IMPLEMENTATION DRAFT (verification pending):
      Added stream_rate_controller (mute/reset/select/relock/startup) and
      i2s_master_ingress (BCLK/LRCLK outputs, 32-bit slots/24-bit capture,
      tagged delayed DATA sampling, source-ready and frame-cadence checks).
      Added rate codes 0..7, source-ready and RX-trim SPI writes/status.
      Master-clock copy uses IBUF/LVCMOS18; physical clk_sel=~family48.
      FIR executes 16/8/4/2 active phases; memory retains full sixteen-phase
      bank layout, unused phases padded, per-rate filters required.
      FIR history clears on path reset; pacer primes with 128 entries and
      exposes sticky overflow/underflow plus FIR input-overrun faults.
      Production loader validates directory family/shift/active tap count;
      incompatible metadata/legacy untagged slots fail with code 3.
      DDR reset now follows external reset, not audio PLL/rate reset.
      Rate changes clear source-ready, unmute, DPD enable and bank-valid;
      AP must reload/verify required state and explicitly resume.
      Updated top/MIG testbench pin directions and clock-family mapping;
      added controller, serial-delay/rate matrix and full-pipeline tests;
      extended FIR, filter-loader and SPI tests. Detached runner:
      Xilinx/Testbench/run_stream_rates.ps1 (Vivado syntax/elaboration +
      simulation; no synthesis/place/route). Compile/regression outcomes
      not yet established. FPGA place-and-route remains ON HOLD per user.
      R03 enable-voltage hardware check, physical capture-phase qualification,
      R05 DPD deadline and remaining audit findings are not closed.
      Detached verification launch (2026-10-16): process 33672 exited during
      xvlog compile before any elaboration/simulation. Cause: the new
      rate-metadata loader tests called wait_for_load_done without its
      mandatory timeout argument. Corrected both call sites to use the
      bench's one-million-cycle timeout. No Vivado synthesis/place/route ran.
      Compile/regression results remain pending a fresh detached launch.

    - SYSTEM DESIGN DOCUMENT REBUILT (user-directed):
      docs/SYSTEM_ARCHITECTURE.md revision 1.0 now describes the intended
      product and complete system: goals, AP/SoM/carrier roles, audio path,
      rate matrix, FPGA processing, clock ownership/distribution, analog
      cells/cascodes/replica/I-V, power/ground/thermal architecture, planned
      physical arrangement, operating sequences, calibration and bring-up.
      Added system, processing, clock, power/domain and operating-flow views.
      The earlier audit is preserved in docs/IMPLEMENTATION_REVIEW.md,
      including finding identifiers R01-R20 and their closure gates. Its
      baseline and later RTL-draft context remain explicit; no findings
      were silently closed and no detached verification logs were inspected.
      README now introduces the system design first and links the review
      separately. Existing rate-matrix links retain their Section 4.2 anchor.
      User clarification recorded: PCB LAYOUT HAS NOT STARTED. All floorplan,
      placement, routing and mechanical assembly discussion is design intent;
      the existing SoM connector seed is a mechanical reference only.
      Documentation-only changes; no RTL, schematics or PCB edits.
      Validation: 103 local document links/anchors checked, rate-matrix
      arithmetic checked for all eight rates, code fences/whitespace checked.
      Findings R01-R20 and review gates match the pre-rebuild record unchanged.

    - 2026-10-16 MULTIRATE RTL VIVADO REGRESSION (source tree at run):
      Detached `run_stream_rates.ps1` completed; xvlog compile and all 14
      xelab/xsim jobs passed: stream-rate controller, 24 I2S family/rate/
      return-delay cases, FIR x16/x8/x4/x2, eight-rate I2S/FIR/HB/pacer/RTZ
      pipeline, rate-aware coefficient loader (including legacy V2 and V3),
      SPI/control, bench controller/stimulus, cell measurement and stubbed
      top-level integration. Vivado emitted two existing testbench-scope
      warnings (`n_before`, `lo`), no compiler errors. Logs are ignored local
      files at `logs/stream_rates_native_v5/`; no logs were added to Git.
      This evidence does NOT include synthesis, place-and-route, timing/CDC or
      I/O sign-off, real-MIG simulation, board measurements or physical
      isolation/capture-phase qualification. R03 clock-enable electrical
      levels and R05 DPD deadline remain open; no manufacturing/bitstream
      release approval is implied.

    - 2026-10-16 AUDITOR-FINDING FOLLOW-UP (RTL draft; verification pending):
      Retained the 3.25 MMCM divider setting (nominal 49.23 DSP clocks per
      converter update; fixed converter MCLK). Added a sticky DPD
      feedback-deadline monitor at the next Stage-A read; a miss faults/mutes
      the stream. DPD busy now qualifies calibration-bank activation.
      CAL_DATA/CAL_COMMIT writes while a commit is pending are rejected by
      control-plane status and a store-side interlock/event. Calibration-valid
      status gates DPD enable. The calibration store ignores stale write/commit
      toggle edges while its DSP domain warms after a rate reset.
      Added DPD period-49/50 golden tests, period-45..50 deadline-boundary
      tests, RTZ inter-capture assertions, calibration commit/pending/reset
      tests and DPD/calibration control interlocks.
      The previously completed 14-test suite predates these changes.
      The expanded run logged in logs/auditor_fixes_v1/summary.log completes
      these cases; detailed test status follows. 3.25-divider Fmax, routed
      timing/CDC and analog qualification remain open; synthesis/place/route
      remains on hold.

    - 2026-10-17 AUDITOR DPD/CALIBRATION FOLLOW-UP REGRESSION:
      Set the DSP MMCM divide to 3.25 for 49.23 DSP clocks per conversion.
      Added a deadline guard keyed to the next Stage-A consumption, DPD busy
      signalling, calibration commit-idle qualification, pending-write
      rejection/error reporting, calibration-valid status, and toggle
      synchronizer warm-up suppression across rate resets. DPD enable now
      requires muted playback, a ready FIR bank and activated calibration.
      Regression process 32508 completed before these changes and is historical.
      Process 35772 completed the revised 19-job run: xvlog, all elaborations
      and all simulations PASS, including DPD golden runs at EN_PERIOD=49/50,
      deadline-boundary cases 45..50, exact-eight-cell RTZ interval checks,
      calibration idle-swap/pending-write/stale-toggle reset tests and SPI
      DPD/calibration interlocks. Two testbench-scope warnings remain
      (`n_before`, `lo`); no compile errors. Evidence log:
      `logs/auditor_fixes_v1/summary.log` (ignored/local, not in Git).
      No synthesis, place-and-route, timing/CDC report, real-MIG simulation,
      analog capture or board test was run. The 3.25 divider's FPGA Fmax,
      DPD physical deadline and all remaining manufacturing gates remain open.

    - 2026-10-17 FIR FILTER-BANK BOUNDARY FOLLOW-UP:
      Confirmed the filter-bank manager switched immediately on loader
      load_done; its former sample_tick input was tied low. Added an FIR
      input_frame_done marker after all rate-selected polyphase outputs for a
      native input sample. The manager now waits for this boundary before
      swapping, allowing the bank-select read-mux pipeline to settle before
      the next sweep. Added manager boundary-wait checks and native-frame
      completion counts to the 8-rate pipeline regression. Detached Vivado
      suite process 33632 completed 20 configured simulations PASS, including
      the bank-manager boundary guard, native-frame completion count at all
      eight rates, and preceding DPD/calibration regressions. Summary:
      `logs/fir_bank_boundary_v1/summary.log` (local/ignored). This follow-up
      is committed in `bf48d90`; synthesis/place/route and hardware evidence
      remain outstanding.

    - 2026-10-17 HALF-BAND/AUTOMUTE FOLLOW-UP:
      Corrected halfband coefficient scaling to Q1.17, retained products at
      full precision through accumulation, and pipelined the center sample
      alongside the product path. Updated DC/impulse expected values and added
      a fast-legal-spacing center-alignment test. Automute delays now use the
      302.474 MHz maximum-family DSP clock; switch_busy clears in stable mute/
      play and stays asserted during relay sequencing. Added automute and
      safe-muted cell-test regression cases. The 22-job expanded Vivado suite
      passed at process 10364: xvlog, all elaborations and all 22 simulations
      PASS, including halfband DC gain/center alignment and automute/cell-test
      behavior. Two existing testbench-scope warnings remain (`n_before`, `lo`).
      Logs: `logs/halfband_automute_v2/summary.log` (local/ignored). No synthesis,
      place-and-route, routed timing/CDC, real-MIG, relay-hardware or analog
      qualification was performed.

    - 2026-10-17 STEREO DITHER / AXI LOADER FOLLOW-UP:
      Gave the L/R TPDF generators distinct reset seeds and widened the
      uniform difference through the EF3 input so the full +/-1 LSB range is
      retained. Updated the RTL golden-vector generator and regenerated the
      DPD vectors. The coefficient loader now waits for the registered final
      FIFO write before reading, rejects any non-OKAY RRESP after draining the
      burst, reports loader code 4/CMD_ERR_INFO detail[11], and clears a
      failed FIFO epoch at the next load. Packed mode suppresses the terminal
      MAC-index increment; its `pk_left==1` boundary already prevents padded
      coefficients from being emitted.
      Vivado suite process 15684 completed 23 jobs PASS, including the
      4096-sample stereo-TDPF range/independence check, DPD golden tests at
      49/50/56 cycles, loader error/retry without reset, and all previous
      stream, calibration, halfband, automute, control and top tests. Two
      existing testbench-scope warnings remain (`n_before`, `lo`).
      Logs: `logs/dither_loader_v1/summary.log` (local/ignored). No synthesis,
      place-and-route, STA/CDC closure, real DDR4 MIG, or hardware/analog
      qualification was run. Noise studies using the previous half-range
      dither profile need requalification.

    - 2026-10-17 QSPI BOOT / BACKPRESSURE FOLLOW-UP:
      Confirmed the existing payload packer places the first stream byte in
      AXI lane 0; the prior byte-reversal trace was reversed. The SPI model
      checks DDR readback byte-for-byte. MISO is sampled during the SCK-high
      phase before the nonblocking falling-edge update reaches the pin; the
      mode-0 readback tests pass. Added conservative 25 MHz SoM SCK while the
      exact SoM Flash 1 MPN remains unverified.
      Fixed the async FIFO full comparator to use the inverted Gray MSBs and
      lowered the registered read-stall threshold to ten words. Added a
      sustained AXI backpressure test. The 30-bit DDR AXI aperture and 24-bit
      flash read length are now enforced against record headers; malformed or
      out-of-range headers set format_fail and do not launch a write job.
      Targeted QSPI simulation in `logs/qspi_findings_v1b/xsim_console.txt`
      passed T1-T8, including byte order, stalled-FIFO recovery and invalid
      address/alignment/length rejection. Full regression process 27524 stopped
      at cell-measurement elaboration because Vivado could not rewrite a reused
      `xsim.dir` snapshot; no RTL error was reported. The runner now assigns
      unique snapshot names per run. Retry process 32484 completed all 24
      configured simulations PASS, including `qspi_boot_backpressure`.
      Summary: `logs/qspi_audit_v3/summary.log` (local/ignored). Two existing
      testbench-scope warnings remain (`n_before`, `lo`). No synthesis,
      place-and-route, routed timing/CDC, physical flash timing or hardware
      qualification is claimed.

    - 2026-10-17 CONTROL/CDC/CLOCK AUDIT DISPOSITION:
      R07 is already corrected in RTL: `switch_busy` is low in stable mute and
      play, and only high through relay-transition states; SPI cell-test checks
      also require both mute drives inactive. Calibration writes use the
      documented held-bus/toggle protocol, a 5.0 ns XDC max-delay constraint,
      and one accepted value per complete SPI frame; pointer wrap is rejected.
      These constraints still need routed endpoint/CDC sign-off. The
      STREAM_STATUS concatenation is exactly 32 bits. Clock RTL has an explicit
      top-level IBUF for the single-ended mclk copy, active-high MMCM reset,
      and BUFG feedback. The 3.25 divider is intentional (49.23 DSP clocks per
      conversion, tested at 49/50); reverting to 3.5 would invalidate the DPD
      deadline fix. Updated stale LMK00304 mux comments to the actual
      dual-CCHD-957 enable/shared-XOCLK topology. Physical enable VIH/VIL,
      oscillator switching/reclock timing, routed timing/CDC and hardware
      qualification remain open.

2026-10-26: Tub-1 AC entry + auto 115/230 VAC select drawn (bom 17p,
ACENTRY sheet, on_board=no): IEC/switch/fuse/MOVx3/CM choke/X2+Y2 chain,
22R/10W series soft-start + K900 timed bypass (~1.65 s TLC555 arm),
single G2RL DPDT select relay with series/230 V fail-safe default,
LM393+TLV431 secondary-side sense on the 9 VAC aux rail, D817 latch,
R||C coil economizers. Transformers now THT on the Tub-1 PCB - J701/J702
deleted, 8 per-diode 100n+22R snubbers added on PREREG. All MPNs
PROPOSED pending user validation; transformer pinout/footprint TBD at
part receipt. Regenerated; pinmap + xcheck PASS.

2026-10-26 - ACENTRY geometry rebuilt + root-cause fixes (bom 17p follow-up):
* Found the 'annotation errors' root cause: Samtec_SEAF40 emitted (text)
  elements inside library symbol units -> the ENTIRE bfdac.kicad_sym failed
  to parse silently (KiCad reported all 158 bfdac uses as lib_symbol_issues
  and behaved as if everything was unannotated). Fixed: dropped the text
  elements; lib now parses (sym upgrade passes, ERC lib issues gone).
* Rebuilt ACENTRY on reach rules: vertical discretes >=17 mm pitch,
  horizontal D >=20 mm, box symbols >=45 mm. Fixed transformer 30 mm
  pitch (stub overlap), 13 mm diode pitch, 10 mm MOV/Y-cap stacks, and the
  U810/R816 + D818/D819 label collisions. Post-check: union-find shows
  zero merged nets, zero floating labels; AC9_1 super-net resolved.
* Generator now emits (no_connect) on unmapped pins: 832 pre-existing
  pin_not_connected errors on J603/J604 + J7703/J7704 SEAF pass-through
  connectors cleared.
* Fixed: Y2 fp alias (_MKS4 suffix), relay fp aliases to real library
  names, snubber-R local labels on global AC6 nets (same_local_global),
  5x bad PWR_FLAGs on LDO-driven V4P3_x (pin_to_pin), prereg refs
  renumbered +7000 (real duplicate refs vs refs sheet).
* ERC final: 0 errors, 7 warnings - 4x AC18_* isolated labels (18VAC ->
  +-16.2/8.3 V Tub-1 section never drawn; documented OPEN item j),
  2x CASB2_M/P doc ties, 1x GND/SNS_V33FF_L label - all pre-existing.
* Relay shortlist for user review logged in bom 17p item (k):
  K901 = G2RL-24-DC5 (drawn) vs RT424005 vs JW2SN-DC5V;
  K900 = G5LE-14-DC5 (drawn) vs RT114005-class.

* Relay pin maps VERIFIED against manufacturer figures (bom 17p item (d)
  CLOSED). G5LE-14-DC5: coil 2/5, COM 1, NO 3, NC 4 (user-supplied
  internal-connections figure). G2RL-24-DC5: coil datasheet 1/8 =
  footprint A1/A2; datasheet COM 3/6 = 11/21, NC 2/7 = 12/22,
  NO 4/5 = 14/24 (IEC pad names cross-checked vs pad positions).
* Replaced custom bfdac:RLY_SPDT/RLY_DPDT box symbols (wrong pin map:
  coil 1/2, sequential contacts) with stock Relay:G5LE-1 / Relay:G2RL-2;
  rewired place() net maps to physical pin numbers. Regen clean,
  ERC 0 errors / 6 known warnings, xcheck + SEAF pinmap PASS.
* RELAY SELECTION LOCKED (user 2026-10-27, 'go with the Omron devices'):
  K900 = G5LE-14-DC5 SPDT 10 A, K901 = G2RL-24-DC5 DPDT 8 A, both 5 V
  coil, both THT on Tub-1. bom 17p item (k) closed; TE/Schrack
  RT424005 / RT114005 kept on record as alternates only.

2026-10-27 - CM choke L900 selected + schematic pin-pair bug fixed (bom 17p item (e) CLOSED):
* Evaluated mains CM chokes for the ~140 VA @ 115 V (~1.3 A RMS) load:
  Schaffner RN212-2-02-1M8 (2 A/1.8 mH toroid, ~5.3k DigiKey stock),
  Wurth WE-CMB 744822222 (2 A @ 70 degC / 2.2 mH - rejected, 33-wk
  factory LT), TDK/EPCOS B82733V2192B001 (15 mH frame-core - rejected:
  OPEN FRAME construction, not potted/enclosed; also backordered to
  2027) and B82733F2232B001 (best availability/inductance but same
  open-frame objection + horizontal mount).
* LOCKED (user): Schaffner RN222-2-02-6M8 - 2 A / 6.8 mH / 156 mOhm,
  300 VAC, 1500 VAC w-w / 4000 VAC w-case, ENEC+UL+VDE, fully potted
  UL94V-0 housing, THT vertical (31 x 18 x 29.6 mm). ~3.8x the CM
  inductance of the RN212 baseline; self-shielding toroid = safe next
  to the R-core transformers. ~2.1k DigiKey stock (817-2206-ND).
  Second source on record: RN212-2-02-1M8 (10 x 15 mm grid, different fp).
* PIN-PAIR BUG found during datasheet verification: the drawn
  bfdac:CM_CHOKE symbol paired L through pins 1/4 and N through 2/3,
  but the RN-series windings are (1-2) and (3-4) - as soldered each
  winding would have bridged AC_L to AC_N (dead short at the fuse).
  Symbol redrawn: winding A pins 1-2 = line, winding B pins 3-4 =
  neutral; verified on regenerated sheet (1=AC_L_F, 2=AC_L_FILT,
  3=AC_N_SW, 4=AC_N_FILT; dotted ends 1 & 3 same column = compensated).
* New footprint bfdac:Common_Mode_Choke_Schaffner_RN222 (15 x 12.5 mm
  pin grid, 18 x 31 mm body, O1.1 drills); old 4P placeholder deleted.
* Regen + KiCad 10 normalize; ERC 0 errors / same 6 known warnings;
  xcheck PASS; SEAF pinmap PASS; ACENTRY union-find zero merged nets.

2026-10-27 - Power-entry module J900 selected; SW900 + board fuse deleted:
* Evaluated Schurter PEMs (C14 + fuse + switch + filter in one chassis
  part) vs the drawn 3-part chain (6100.3100 inlet + chassis rocker +
  F900 on Keystone clips). User found DD12.9111.111 (10 A, 1-pole fuse);
  review of the full datasheet variant table changed the pick.
* LOCKED (user confirmed DigiKey stock): DD12.4121.111 (486-1294-ND) -
  4 A standard filter (2x1.5 mH CM choke + 100n X2 + 2x2.2n Y2 + 1M
  bleed) + 2-pole fuseholder + 2-pole rocker, screw-on A portrait,
  6.3 mm QC tabs. Internal order inlet->fuse->switch->filter (fuse
  first = protects everything; switch kills the whole filter).
* Variant rulings: 4 A over 10 A (5x the CM inductance - same can,
  fewer turns per amp - at 3x load margin); 2-pole fuse fuses BOTH
  legs for Schuko/reversible-plug markets; standard filter over
  medical M5 (Cy wanted for CM attenuation; total chassis Y ~13.8 nF
  -> ~0.5 mA leakage @230 V < 3.5 mA Class-I limit). Ground-choke
  variant 3-102-855 noted, not taken (thin stock, RoHS flags).
* Accessories to order: 4301.1401 Fingergrip 2-pole drawer (required,
  module ships without it) + RC320 rear cover + 2x 0001.2509 T2A.
  Panel: 29.8 x 49.3 mm portrait cutout, 2x M3, ~60 mm depth.
* Schematic: J900 pins are now the PEM load-side tabs (AC_L_IN/AC_N_IN/
  AC_PE); MOVs + L900 inputs rewired onto them; SW900/F900 place calls,
  swm PARTS entry, bfdac:SW_2P symbol and Fuse_ClipPair_5x20mm
  footprint all deleted. Fuse pins made global-label class to match
  J900 (same_local_global_label fixed pre-ERC).
* Regen + KiCad 10 normalize; ERC 0 errors / same 6 known warnings;
  xcheck PASS; SEAF pinmap PASS; 132 wires / 0 dangling / 0 merged.
* WIRE ENTRY added (user: solder-direct, 14 AWG): the PEM swap removed
  the board's only mains landing (the deleted fuse clips) - J910 = 3x
  O2.3 mm solder pads on 15 mm pitch (fp Mains_SolderPad_14AWG_3P, 10 mm
  pad-edge clearance) at the AC-zone edge; same AC_L_IN/AC_N_IN/AC_PE
  nets as J900 (the wires ARE the net). Harness: 14 AWG stranded,
  insulated FASTON-250 receptacle on the DD12 tab end, soldered into
  J910 on the board end; wire-tie strain relief within ~25 mm. Regen
  clean: ERC 0 errors / 6 known warnings; xcheck + pinmap PASS.
* WIRE ENTRY REVISED (user: Phoenix COMBICON, preferred method): J910
  solder pads replaced by a rated connector pair - board header =
  Phoenix MSTBV 2,5/3-GF-5,08 (order 1777086, 3-pos 5.08 mm vertical,
  threaded screw flange, 12 A / 320 V III/2 / 4 kV surge, UL94 V0) on
  stock fp ..._ThreadedFlange_MountHole so the flange screws bolt
  through the board and plug/pull + 14 AWG wire stiffness never loads
  the solder joints; wire-side plug = MSTB 2,5/3-STF-5,08 (order
  1777992, screw-clamp tension sleeve 0.2-2.5 mm2 = 24-12 AWG incl.
  14 AWG, M3 flange screws 0.3 Nm). PEM end unchanged: insulated
  FASTON-250 receptacles on the DD12 tabs. Custom
  Mains_SolderPad_14AWG_3P footprint deleted from the generator +
  bfdac.pretty. Regen + KiCad 10 normalize: ERC 0 errors / 6 known
  warnings; xcheck PASS; SEAF pinmap PASS; 135 wires / 0 dangling;
  J910 pins verified 1=AC_L_IN / 2=AC_N_IN / 3=AC_PE.
* SURGE CLAMPS UPGRADED (user ruling, option A "premium"): 3x S14K275
  baseline replaced - RV901 (L-N differential) = Littelfuse
  TMOV14RP275E thermally-protected MOV (275 VAC / 430 V var / 6 kA,
  2-lead so it drops into the existing 7.5 mm disc fp; internal
  thermal disconnect = opens safely at end-of-life instead of a hot
  short). RV902/903 (L-PE, N-PE common-mode) = Bourns ISOM5-275-B-L2
  IsoMOV hybrid MOV+GDT (275 VAC MCOV, 10 kA Imax, <10 uA leakage @
  MCOV, ~30 pF - GDT isolates the MOV from small transients so it
  doesn't age, and blocks ALL steady-state PE leakage; end-of-life
  blows the line fuse cleanly per Bourns). New fp
  bfdac:Varistor_IsoM5_D14_P10.0mm - IsoM5 leads are on 10 mm pitch,
  NOT the 7.5 mm MOV pitch (tape-spec R dimension, verified). TVS
  ruled out on the primary: wrong energy class for mains surge -
  secondary-side TVS stays an option. Closes open item (g) MOV-vs-GDT.
  Regen + KiCad 10: ERC 0 errors / 6 known warnings; RV901=TMOV /
  RV902+903=IsoM5 verified on sheet.
* UNIVERSAL-INPUT ARCHITECTURE PARKED (2026-10-28, user): the purchased
  R-core transformers are believed to have single primaries (no
  alternate/tapped windings) - the drawn K901 primary-select chain
  (relay + sense-before-select logic) assumes DUAL 115 V primaries and
  is therefore PROVISIONAL until the vendor winding spec arrives.
  Dual-secondary count also unknown until receipt. Decision deferred -
  new open item (l) in bom.md 17p. Options recorded for the re-review:
  (1) rewind/reorder with dual 115 V primaries, keep K901 as drawn;
  (2) move K901 to the secondary side switching series/parallel
  secondaries (SELV relay - needs dual secondaries per rail);
  (3) drop the select relay entirely - single 230 V primary with
  secondaries ratio'd for 115 V operation so first-stage regulation
  absorbs ~2x input at 230 V (V4P3 OK on TPS7A4501 20 V max; +-18 VAC
  chain would need a new HV first stage - ~50 V peak; aux rail needs
  a ~12 V clamp for the TLC555; R900 pulse re-check; transformer VA
  ~2x at 230 V); (4) 115 V-only product. No schematic change made.
* SHARED-RAIL PRE-REG STAGES DRAWN (2026-10-28, user ruling: design the
  +-15 V and 8 V rails for 115/120 VAC mains; stop evaluating 230 V -
  universal input stays parked under bom 17p(l)). Closes 17p open item
  (j); new bom item 17q. PREREG bottom strip: T902 2x18 VAC series-aided
  18-0-18 -> 4x STPS10L60D (2 per polarity) + RC snubbers -> +-24 V raw
  (2x 10 mF/50 V per rail + film + bleeder) -> U7801 LM317 = P16A
  +16.24 V / U7802 LM337 = N16A -16.24 V (Susumu 240/2.87k, 10 uF/50 V
  in/out caps, 1.5k min-load bleeders, ~4 W each -> tub heatsink).
  T903 9 VAC -> 4x STPS10L60D bridge + snubbers -> ~12 V raw (2x 10
  mF/25 V) -> U7901 TPS7A4501 = V8P3 8.35 V (59k/10k). Outputs on the
  pre-allocated shared SEAF pads of both J7703/J7704. Plain LM317/337
  over the HV variants / cap-multipliers: ~8 V in-out at 115 V basis,
  the carrier LT3045/LT3094 POLs own the noise budget.
  Debug trail: (1) first pass shorted N16A to GND - output bypass cap
  and bleeder were on a 12.7 mm vertical pitch and their 6.35 mm pin
  stubs met at one coordinate; spread all three rails' cap/bleeder
  pairs to 15-16 mm. (2) REFS_L rails-table PWR_FLAGs on P16A/N16A/V8P3
  became pin_to_pin errors against the new regulator OUT pins - removed
  (same rule as V4P3_x), names kept as text. (3) CT tie was first done
  by stacking GND + AC18_2 + AC18_3 labels on PREREG; KiCad then named
  the merged ground net "AC18_2" and xcheck failed 33 checks (every
  GND-referenced BRINGUP/COL check) - moved the tie to T902's S2/S3 pins
  on ACENTRY so GND stays GND; VERIFY winding dots at receipt (reversed
  pair => tie S2+S4). Final: ERC 0 errors / 2 warnings (CASB2 doc ties
  only; the 4 AC18 isolated-label warnings are gone), xcheck PASS, SEAF
  pin-map PASS, PREREG union-find clean.

* ACENTRY REWIRED FOR TAPPED-PRIMARY TRANSFORMERS (2026-10-30).
  Original transformer order slipped to next year; replacement set
  procured from Alibaba R-core listings and LOCKED AS FINAL (user
  ruling - no alternate-part fallback; receipt checks are wiring
  confirmation only) - all tapped 0/115/230 V
  primaries + SCN electrostatic screen: T900/T901 = 2x RN-20 2x6 V/2.5 A
  (parallel both windings, dot-ends together; T900 ~42% duty at ~2.1 A
  RMS, T901 ~38%), T902 = 1x RN-35 4x18 V/0.7 A (parallel pairs then
  series-aided -> 18-0-18 CT ~57%/winding), T903 = 1x RN-10 2x9 V/0.83 A
  (winding 1 -> V8P3, winding 2 -> dedicated aux on new AC9A_1/AC9A_2
  nets feeding VSEL_AUX - galvanic split from V8P3, improvement over the
  shared-winding plan). bom 17n transformer-set sentence revised, 17q
  basis note updated.
  UNIVERSAL INPUT UN-PARKED - bom 17p(l) resolved by a fifth option not
  in the parked list: K901 no longer crosses two primaries (series/
  parallel); it picks which TAP gets the line feed - COM = AC_L_SS,
  NC = TAP230 bus (de-energized = safe 230 V, unchanged fail-safe),
  NO = TAP115 bus (energized on low-line detect). Both G2RL-2 poles
  paralleled for contact margin. P0 -> AC_N_FILT on all four; SCN ->
  AC_PE. Sense-before-select chain unchanged (aux charges on the safe
  tap, LM393 samples the 200k/36.5k divider, D817 latches).
  Chassis-mounted transformer leads land on Phoenix wire-to-board
  connectors LOCKED 2026-10-30 (user): Phoenix MSTBV 2,5/4-GF-5,08 =
  1777099 for all positions (4-pos 5.08 mm vertical, threaded flange,
  12 A / 320 V; mate MSTB 2,5/4-STF-5,08, 14-24 AWG):
  J920/22/24/26 = 4-pos primary (0V/115tap/230end/SCN->PE), J921/23/27 =
  4-pos secondary, J925+J928 = 2x 4-pos secondary (T902 quad). Winding parallels
  and the T902 CT tie are done in board copper at the connector - every
  winding gets its own pins; GND tie still lives at the transformer
  side, not label-stacked. New symbols XFMR_TP4S (8p) / XFMR_TP8S (12p);
  footprints still TBD placeholders pending vendor mechanicals.
  Note drawn on sheet: the idle tap stays live (~115 V on TAP115 at
  230 V mains, ~230 V on TAP230 at 115 V mains) - both buses are
  mains-domain for creepage. Open: dot/lead-color verify at receipt,
  connector MPNs + tap-bus creepage, fuse re-check at 230 V, threshold
  re-derivation vs measured regulation. Verify: regen, ERC 0 errors /
  2 known warnings, xcheck PASS, SEAF pin-map PASS.

* V12SOM SOURCE DRAWN - Mean Well LRS-200-12 (2026-10-30, user ruling;
  un-parks the 17(d) 12 V switcher). PS900 = enclosed chassis SMPS,
  200 W / 12 V / 17 A, universal 90-264 VAC input - its mains feed
  taps AC_L_IN/AC_N_IN/AC_PE on new header J930 (1777086, 3-pos)
  UPSTREAM of the L900 CM choke + CX901 X2: parallel with the linear
  mains at board entry, so the choke+X2 sit BETWEEN the SMPS and the
  transformer primaries (SMPS->linear EMI barrier, reciprocal
  attenuation; SMPS keeps MOV + DD12 + internal filtering toward the
  cord; own inrush limiting, no tap-select needed). DC side: J931 = 3 x V12SOM + J932 = 3 x GND, both
  1777086 (3 paralleled 12 A pins per pole = 36 A vs ~15 A planning
  figure), polarity-marked on-sheet per user ruling: J931 value
  '+12V' -> Conn1/J506 V12SOM bank (C2-C11/D2-D11/E2-E11, west edge,
  closest to SoM); J932 value '12V-' -> J506 GND perimeter. Note: the
  SMPS mains nets stay LOCAL labels per ACENTRY convention (AC_* are
  sheet-internal); first pass used globals and drew two
  same_local_global_label warnings - fixed to match. bfdac:PSU_ACDC
  box symbol added (all-passive pins, chassis doc symbol like the
  transformers). Still open: tub-side SEAF mate physically carrying
  V12SOM to carrier J506's 30-contact bank (same gap as V33_IF_IN),
  LRS-200 mounting/airflow, output trim setting. Verify: regen, ERC
  0 errors / 2 known warnings, xcheck PASS, SEAF pin-map PASS.

* SMPS EMI topology + harness dress (2026-10-30, after user question on
  mains-noise bleed): J930 mains tap moved UPSTREAM of L900/X2 so the
  CM choke sits between the SMPS and the transformer primaries - the
  conducted barrier is reciprocal at zero cost (SMPS keeps MOV + DD12
  + internal filter toward the cord). Concern ranking clarified on
  sheet: the caged LRS-200 is a small point source; the real path is
  the WIRING - LAYOUT note added: twist J930 L/N, keep clear of J92x
  secondary bundles (spatial coupling would bypass the copper barrier),
  twist J931/J932 +- pair, cage bonded to chassis, distance from the
  R-cores. Verify: regen, ERC 0 errors / 2 known warnings, xcheck PASS,
  SEAF PASS.

* AP POWER + ARCHITECTURE RULINGS (2026-10-30, user): (1) V12SOM is
  SoM-EXCLUSIVE - nothing else may load it; the isolated-DC/DC-off-
  V12SOM option for VAP_IO is REJECTED. (2) VAP_IO = alternate 5 V
  source, user to select (separate from V12SOM; candidates: second
  small SMPS off the J930 upstream-mains node - its output is
  floating by construction which the GND_AP domain needs - or an
  external 5 V inlet). (3) AP = XMOS alone CANNOT host the
  phone-app API server (xCORE networking = lib_ethernet MAC + stale
  xTCP; no credible TLS/HTTP/mDNS path); architecture = XMOS as
  USB-audio engine (UAC2 endpoint + the FPGA's I2S slave TX) +
  companion host processor = single SPI master to the FPGA
  (rate/volume/filter/unmute) + API server + I2C telemetry + cal
  uploads. XMOS<->host private link (UART/I2C/GPIO) lives entirely
  inside GND_AP - zero new isolators, zero J506 changes, carrier
  contract unchanged. No display/UI on the box; control = phone app
  over network API. VAP_IO budget now ~6-10 W class (XMOS ~2 W +
  host). Open: host class (MCU vs Linux SoM - decides whether
  network audio streaming is possible later), network PHY (wired
  Ethernet vs WiFi), the 5 V source part, whether the UAC
  descriptor must offer DSD (FPGA contract is PCM-only).

* AP PARTITION REVISED (2026-10-30, user ruling - supersedes the
  "host = SPI master" line above): XMOS owns ALL FPGA-facing
  communication - SPI master (every register write incl.
  rate/valid/unmute), I2C master (telemetry, proxied to host), I2S
  slave TX, and the source mux. The companion host is a pure
  source+UI device: WiFi/Ethernet/Bluetooth + API server + decoders;
  it never touches FPGA registers - all requests go over the
  XMOS<->host private link (UART/I2C/GPIO, inside GND_AP) and XMOS
  translates to the SPI contract. AUDIO LINK = FPGA-clock-domain
  forwarding: the FPGA's BCLK/LRCLK fan out to the host's SAI port,
  which runs as a SECOND I2S slave TX clocked by the DAC XO - the
  whole audio path (USB, network, BT) is synchronous to the master
  clock; NO ASRC, no drift. Single SDATA merge via a 2:1 mux gate
  (SN74LVC2G157-class, XMOS selects: USB mode = XMOS drives, host
  mode = host SDATA passes through) - preferred over XMOS
  passthrough since a 1-bit pipeline offset would trip the FPGA
  cadence_fault alignment check. Wire cost XMOS<->host: control
  link + BCLK/LRCLK fwd + host SDATA = all inside GND_AP, zero
  isolator/J506 impact. Sequencing: host requests rate -> XMOS
  STREAM_RATE -> clocks_ready -> host starts SAI slave DMA ->
  XMOS STREAM_VALID -> UNMUTE. Bluetooth-audio requirement forces
  HOST = Linux SoM (BlueZ/A2DP/LDAC): CM4-class or i.MX8M Nano +
  radio; VERIFY SoM SAI slave-mode support at BCLK <= ~24.6 MHz.

* SECOND I2S SOURCE REALISED (2026-10-30, user ruling): the host app
  processor becomes a second I2S slave TX sharing the FPGA's
  BCLK/LRCLK, with its OWN return wire - no shared-SDATA mux needed.
  Path: host SAI -> AP domain -> J506 pad 27 (AP_I2S_DATA2; pad
  stolen from the 14-contact GND_AP field, 13 remain) -> U503
  MAX22444CAWE+ channel 2 (was a tied-off spare; IN3/IN4 remain
  spare - natural SOM_PG candidates) -> I2S_DATA2 -> FPGA pin H28
  (B71_L11_N, J1-B16, the differential partner of I2S_BCLK) ->
  top-level mux (i2s_src_sel ? i2s_data2 : i2s_data) ->
  i2s_master_ingress. NEW REGISTER FIELD: SPI 0x1C bit [5] =
  i2s_src_sel (0=XMOS/USB, 1=host); [4:0] stays rx_trim;
  muted/source-stopped-only like the rest of that register - the
  host decides the source, XMOS writes it, FPGA implements.
  U503 is default-HIGH so R506 10k pull-down on I2S_DATA2 keeps
  host-absent = silence. HOST PATH RTT ~35-55 ns worst -> clean to
  192 kHz; 384 kHz on the host path still wants the resp_lag
  parameter in i2s_master_ingress (open; also derisks the USB path
  at 384k). AP part-selection criterion added: host must have an
  SAI/I2S port capable of slave TX (i.MX8M does; CM4 TBD). Verify:
  regen, ERC 0 errors / 2 known warnings, xcheck PASS, SEAF PASS.

  XMOS DUAL-SPI VALIDATED (2026-10-30): lib_spi (v4, xcore-200 +
  xcore.ai) = SPI master AND slave components, multiple concurrent
  instances, 75 Mbps ceiling, all CPOL/CPHA. Ch1 = master to FPGA
  (4x 1-bit ports + 1 clkblk + thread; mode-0 10-12.5 MHz trivial).
  Ch2 = slave to host (4x 1-bit ports + 1 clkblk + thread; verified
  25 Mbps, ~2 us CS-to-first-clock setup + ~2.3 us inter-transaction
  gap - spidev cs_setup delay at host config). Host = SPI master on
  the private link; add 1 GPIO IRQ line XMOS->host for async msgs
  (USB rate change etc.) since a slave can't initiate. Whole-XMOS
  port budget ~17x 1-bit + ~4 clkblk vs 48+/6-per-tile - fits.

  SPI SPEED RE-RATE (2026-10-30, user: run the bus as fast as it can
  for FPGA updates): isolator bandwidth is NOT the gate (150 Mbps at
  1.8 V - a 50 MHz clock passes). The FPGA-side oversampled slave is:
  SCLK needs ~15 ns half-periods for reliable edge capture at
  clk_200m -> SPEC FAST MODE = 25 MHz (4 samples/half-period), ~33
  MHz absolute ceiling, 50 MHz needs an SCLK-clocked slave domain
  (redesign, not justified). MISO round trip ~60 ns at 1.8 V -> XMOS
  samples MISO 1-2 cycles late at fast mode (port timing - trivial).
  bom.md section 21 re-rated.

AP/BASE-BOARD SHEET DRAWN (2026-11-01): ap.kicad_sch - separate PCB
(on_board=no), ref block 850-899. XMOS XU316-1024-QF60B CONFIRMED
(user: 3.3 V IO variant to match the committed AP domain; QF60A pin
map verified, B shares die/package/pinout). USB v1 chain drawn per
the two-moat model: J852 USB-B (shell->CHASSIS_PE) -> D851 USBLC6-2SC6
ESD -> L851 CM choke -> U852 ISOUSB211DPR moat (side1 on cable VBUS
via internal LDOs, side2 on VAP_IO; pin map verified SLLSFC5D Table
4-1) -> U851 XMOS -> existing U501-504 carrier moat. USB_GND never
meets GND_AP (ERC-clean). Support: U853 IS25LP016D QSPI boot flash
+ CS pull-up + BOOTSEL pull-down (QSPI-master mode), Y851 24 MHz xtal
+ Rf 1M + load caps (values TBD w/ crystal), L852 600R PLL_AVDD
ferrite, 4.7k RST_N PU to VAP18 + 100n, J851 JTAG hdr placeholder
(XTAG TBD), J853 2x10 host-SoM link placeholder (private SPI
host=master, IRQ doorbell, I2S on FPGA clocks, AP_RST_N OD), TP850/851
(VAP5, CHASSIS_PE). Power: VAP_IO=3.3V AP rail (regulated on-board
from VAP5; crosses J506 to isolator supplies), VAP18=1.8V, VAP09=0.9V
core; regulator tree + VAP5 source still open. New bfdac symbols:
XU316_QF60 (3 units), ISOUSB211, USB_B, USBLC6, QSPI_FLASH. XMOS pin
map: FPGA SPI X0D32/33/35/36, I2S X0D37/38+X0D40, I2C X0D41/42,
AP_IRQ_N X0D43; host SPI slave X0D00/29/39/11 + IRQ X0D30; USB attach
X1D16; SPDIF reserved X1D22 (NC). All non-XMOS MPNs PROPOSED pending
user cross-check. Bugs found+fixed during ERC bring-up: PWR_FLAG
needs snapped coords; passive rows need >= ~13 mm pitch (stub
overlap shorted VAP09/GND_AP); Crystal_GND24 has stacked pins 2/4
(case pads, same net = benign); dup refs vs som sheet (moved AP to
850-899 block); VAP_IO/GND_AP already carry project flags.
Verified: regen clean, ERC 0 errors / 2 known CASB2 warnings,
xcheck PASS, SEAF PASS. bom.md item 23.

QSPI FLASH RULED (2026-11-01, user): U853 = IS25LP016D-JBLE -
ISSI SOIC-8 208mil variant (the stocked one: ~41k at DigiKey vs
0 for the originally-proposed 150mil -JNLE). Footprint changed to
Package_SO:SOIC-8_5.3x5.3mm_P1.27mm (std JEDEC 208mil - ISSI
datasheet section 10.1 is the JEDEC package, no custom land
pattern needed). Supply check: XMOS boot needs only SFDP-capable
QSPI NOR (libquadflash self-configures, no fixed device list) at
~20 MHz boot-ROM read - every 104-133 MHz candidate qualifies.
Alternates same package: MX25V1635FM2I, W25Q32JVSSIQ; 150mil-only
parts do not fit. Regen clean, ERC 0 errors / 2 known warnings,
xcheck PASS.

QSPI FLASH MAP NOTED (2026-11-01, user): U853 identity + memory
map recorded for a future host-side upgrade path - JEDEC ID (9Fh)
= 9D 60 15 (VERIFY Table 8.5 on first silicon), 2 MiB, 256 B page,
4 kB uniform sectors. XMOS boot partition: loader+factory @0,
CRC-versioned sector-aligned upgrades (loader picks highest valid,
safe vs partial writes), data partition tail via
--boot-partition-size. Host model: host AP does NOT share the
QSPI bus (XMOS owns it for boot); upgrades go host -> XMOS
SPI-slave -> libquadflash, or lib_xua USB DFU. Noted on the
ap.kicad_sch sheet text + bom.md item 23. Regen clean.

SOURCE-SELECT CONTROL MODEL RULED (2026-11-01, user): user picks
the input in the app -> host AP sends SELECT_SOURCE over the
private SPI link (host=master -> XMOS slave). If USB selected:
XMOS enables the UAC2 audio interface, measures the negotiated
stream rate, writes FPGA STREAM_RATE + handshake + src_sel=USB
(SPI 0x1C bit5). If USB NOT selected: XMOS keeps UAC2 enumerated
with the audio interface parked at alt-setting 0 (still reachable
for control/DFU, cannot stream) - NOT a soft-detach - and writes
src_sel=HOST/SPDIF. FPGA applies the new src_sel only at a mute
boundary (existing muted-only rule). Symmetric rule: the losing
source stops driving its I2S_DATA wire (host tri-states
AP_I2S_DATA2 -> R506 pull-down = silence; XMOS idles I2S_DATA).
Private-link command set (minimum): SELECT_SOURCE {USB, HOST_SAI,
SPDIF(future)}, QUERY_STATUS (active src, rate, USB attach),
optional SET_RATE_REQ; XMOS -> host doorbell on AP_IRQ_N for
async events (USB attach/detach, rate change, stream fault) then
host polls QUERY_STATUS. ~ms scale OK - all changes are
mute-boundary.

NETWORK-SOURCE FORMAT PATH (2026-11-01, user): for WiFi /
Ethernet / Bluetooth sources the host AP owns stream ingestion
AND decode - file/codec header parsing (FLAC, MP3, AAC, ALAC,
LDAC, SBC, aptX, ...) happens entirely on the host; only PCM
crosses AP_I2S_DATA2. Private-link additions: the host sends the
selected device AND the decoded PCM format descriptor - extend
the command set with SET_FORMAT {sample_rate, word_length,
channels} sent at stream start AND on every track change
(gapless albums with mixed rates = repeated SET_FORMAT). XMOS
mirrors each accepted format to the FPGA via STREAM_RATE + the
existing rate-change handshake (busy/applied/fault - same
machinery as UAC2 rate changes) at a mute boundary. Ordering:
host sends SET_FORMAT -> waits for XMOS doorbell/status confirm
-> then enables SAI output; never starts mid-frame. Codecs that
don't decode to the PCM rates the FPGA contract supports are
host-side resampled or rejected at the app layer - the FPGA
contract stays PCM-only.

ERROR-PATH CLARIFICATION (2026-11-01): PCM-only contract CONFIRMED
(user) - everything else unsupported. Correction to the "no path
back" concern: the private SPI link IS the path back - every
command returns a status word on the response leg (ACK /
NAK_UNSUPPORTED_FMT / NAK_BUSY) so the host learns synchronously
when a SET_FORMAT is rejected, and AP_IRQ_N + QUERY_STATUS expose
the FPGA view (applied_rate, stream_fault, stream_clocks_ready,
USB attach). Failure attribution: decode/corrupt-file errors are
host-side (host owns decode, flags "unsupported file" itself);
DAC-side rejects come back as command NAKs or QUERY_STATUS faults
("format not supported by DAC"). Two distinct user messages.

ERROR-AGGREGATION MODEL RULED (2026-11-01, user): the XMOS is the
single error concentrator for the whole DAC. Chain: FPGA raises
FPGA_IRQ_N (sticky errors, crosses the U50x moat) -> XMOS IRQ
service reads the FPGA status registers over the control SPI
(stream_fault, stream_clocks_ready, cal_write_reject_toggle,
cal_commit_pending, automute events, dpd_deadline, boot status) ->
XMOS merges them with ITS OWN faults (USB errors, SPDIF lock
loss, flash-write failure, watchdog) into a unified error surface
-> raises AP_IRQ_N doorbell -> host polls QUERY_STATUS and maps
the code to a user notification. The host NEVER reads FPGA
registers - every error arrives pre-digested through the XMOS.
Spec implications: (a) the private-link protocol needs a shared
error-code enum - FPGA status bits get translated to codes, not
passed through raw; (b) QUERY_STATUS payload = active src + rate
+ error code + fault details; (c) severity classes: FATAL
(stream stopped - user must act), WARNING (recovered - logged +
notify), INFO (rate/source change, USB attach); (d) the same
surface covers command NAKs (synchronous) and async faults
(doorbell). Error enum to be defined in the firmware protocol doc
alongside the FPGA status-map in spi_regs.svh.

2026-11-01 (cont): USB VBUS transient protection added - D852 SMBJ5.0A
(PROPOSED - Littelfuse; alternates same JEDEC DO-214AA/SMB land:
ST SMBJ5.0A-TR ~37k DigiKey, Bourns/Eaton/YAGEO; smaller alternates
SMAJ5.0A / PTVS5V0S1UR need a pad change). Ruling context: user
asked whether reverse-polarity diodes were needed on the USB moat -
answer NO: the USB-B connector is keyed so reverse VBUS is
pathological, and a series diode drop would violate the ISOUSB211
VBUS1 4.25 V minimum at a 4.75 V low-VBUS (a P-FET ideal diode
would be the correct part if it were ever wanted). The real gap
was VBUS transients: D851 USBLC6 protects D+/D- only - it uses
VBUS as its clamp rail and does not clamp VBUS itself. D852 sits
at J852's VBUS pin (USB_VBUS -> USB_GND, cable-side island),
5 V standoff / Vbr 6.4-7.0 / Vclamp 9.2 V @ 65.3 A / 600 W -
kills the fast edge, C851/C852 absorb residue; sustained
overvoltage is not covered (not a real failure mode on a keyed
USB-B with no PD negotiation). SMBJ5.0A chosen for the 600 W
rating + deepest multi-vendor drop-in availability on one
footprint; no vendor land pattern needed (JEDEC DO-214AA).
Verify: regen clean, xcheck PASS, ERC 0 errors / 2 known CASB2
warnings. Recorded in bom.md item 23.

2026-11-01 (cont): AP power-tree direction settled in discussion
(implementation still open - the regulator tree is undrawn):
- XMOS needs THREE external rails, no internal core LDO:
  VAP_IO 3.3 V (VDDIO + USB_VDD33 + flash + isolator side-2s,
  ~160-230 mA worst case), VAP18 1.8 V (VDDIOB18 + USB_VDD18 +
  PLL_AVDD, ~30-50 mA), VAP09 0.9 V core (datasheet all-tiles
  ceiling ~1-1.5 A; projected real use 0.3-0.6 A).
- Regulator map: VAP09 = the ONLY buck (synchronous, ~2 A class);
  VAP18 = LDO from VAP_IO (75 mW at 50 mA - buck would be wrong
  trade); VAP_IO = the entry rail.
- Entry-rail candidate PROPOSED by user: Mean Well RS-25-3.3
  enclosed AC/DC 3.3 V / 6 A (~3 kVAC I/O isolation - dedicated
  floating brick for the AP island, consistent with the parked
  LRS-200 idea but right-sized). 6 A is ~24x our need; check RS
  series is happy at ~4% load and mounting/airflow per layout
  rules. HELD PENDING host-SoM input voltage (todo): if the SoM
  wants 5 V, enter at 5 V (RS-25-5 / LRS-35-5) and regulate all
  three rails on-board instead.
- Sequencing collapse: if VAP_IO is the entry rail, the XMOS
  sequence (IO rails -> core -> RST_N) reduces to ONE gated EN
  on the VAP09 buck + a supervisor releasing RST_N on VAP09 PG -
  the VAP18 LDO self-sequences off VAP_IO. Sequencer part still
  open: LM3880-class hardware sequencer (dumb, deterministic)
  vs AP-domain UCD90120A-class PMBus sequencer on the XMOS local
  I2C (preferred direction - rail faults then flow into the
  AP_IRQ_N/QUERY_STATUS error surface like everything else; same
  part family as the two carrier UCDs).

2026-11-01 (cont): USER RULING - the ENTIRE application island is
powered by the Mean Well RS-25-3.3 (3.3 V / 6 A enclosed AC/DC,
~3 kVAC I/O isolation = the island's own floating ground domain).
Every other island voltage is derived on-board: VAP_IO = brick
out directly, VAP18 = LDO, VAP09 = buck. The 6 A rating covers
the WHOLE island not just the XMOS: XMOS ~0.3-0.5 A + host SoM
~0.5-3 A + WiFi/BT ~0.3-1 A + Ethernet ~0.3-0.8 A + misc -> total
~2-5 A, margin ~1.2-3x.
Constraints this ruling bakes in (now binding):
- Host SoM MUST accept 3.3 V input (or on-module regulators from
  3.3 V) - 5 V-input-only modules are ruled out. Added to the
  SoM selection criteria.
- No 5 V peripherals on the island without a boost (e.g. a
  future USB-A host port's VBUS would need 3.3->5 V).

2026-11-01 (cont): USB connector RULED = USB-C (user), replacing the
drawn USB-B. J852 is now a stock Connector:USB_C_Receptacle on
footprint USB_C_Receptacle_HRO_TYPE-C-31-M-12 (16-pin USB 2.0-only
receptacle, SMD + THT shield anchors, JLC-stocked std part;
alternates Amphenol 12401610E4-2A / GCT USB4105 mid-mount).
Presentation: board edge behind a MILLED face pocket - chassis
wall 5-8 mm, no panel-mount part required (user ruling).
Wiring: CC1/CC2 -> R855/R856 5.1k Rd pull-downs to USB_GND
(advertises UFP device, 5 V default - no PD); A6/B6 D+ and A7/B7
D- strapped via shared symbol pins; SuperSpeed TX/RX + SBU NC
(XMOS PHY is USB 2.0 HS 480 Mbps - ~20x the UAC2 384k/32b
~24.6 Mbps requirement, so USB 3.0 is irrelevant). Shell still
bonds to CHASSIS_PE, never to USB_GND/GND_AP. Custom bfdac:USB_B
symbol removed from the emitted library. The earlier "keyed
connector" arguments carry over unchanged - USB-C is also keyed,
and a UFP with no PD still only ever sees 5 V on VBUS. Verify:
regen clean, ERC 0 errors / 2 known CASB2 warnings, xcheck PASS.

2026-11-01 (cont): USB-C connector part picked - J852 = GCT
USB4085-GF-A (PROPOSED - user cross-check; ~27.7k Newark + more
incoming, ~40k element14). USER RULING: cage/shell must be
through-hole for max durability -> went one better: USB4085 is
the ONLY USB-C receptacle found where BOTH the shell stakes AND
all 16 signal pins are through-hole (16 active + 8 dummy/retention
stakes, GCT selection guide: PCB pin type = thru-hole, shell
stake = thru-hole). Stainless shell, gold flash, 10-20k cycles,
5A/48V, R/A top-mount. Stock KiCad footprint
USB_C_Receptacle_GCT_USB4085 uses the same A1-A12/B1-B12/SH pad
numbering as the stock symbol = drop-in, zero schematic rewiring.
Trade-off noted: THT leads add ~1-2mm stub inductance vs SMD -
acceptable at USB-HS 480 Mbps edge rates, mechanical retention
wins. Hybrid alternates recorded (SMD pins + THT cage): HRO
TYPE-C-31-M-12 (JLC-stocked, assembly fallback), Wurth
632723300011, Amphenol 12401610E4-2A. Milling note for chassis:
pocket must admit the plug BOOT (~12x7mm min, ~14x8 for chunky
plugs) since the USB-C tongue is only ~6.5mm - it can never reach
a socket face behind 5-8mm of wall. Verify: regen clean, ERC 0
errors / 2 known CASB2 warnings; emitted sheet shows the new fp.

2026-11-01 (cont): J852 = GCT USB4085-GF-A confirmed by user ->
RULED. (Correction to the record: hybrid parts DO also have THT
shell stakes - but USB4085 is the only full-THT receptacle, pins
and cage alike, so it is strictly the best answer either way.)

2026-11-01 (cont): AP-island power entry DRAWN - PS901 = Mean Well
RS-25-3.3 RULED (user): dedicated 3.3 V / 6 A enclosed brick for
the ENTIRE AP island (XMOS + host SoM + radios + Ethernet ~2-5 A;
its I/O isolation floats GND_AP).  ACENTRY: J933 = 3-pos Phoenix
MSTBV 2,5/3-GF-5,08 mains feed tapping AC_L_IN/AC_N_IN/AC_PE
upstream of the CM choke, same as J930.  AP sheet (the AP section
of the primary-reg board): J854 = 4-pos Phoenix MSTBV
2,5/4-GF-5,08 (1777099) DC landing - ** POLARITY ** pins 1-2 =
+3.3 V (VAP_IO), pins 3-4 = -V return (GND_AP), mirroring the
brick's paired output terminals.  VAP5 STRUCK - the brick feeds
VAP_IO directly: J853 host-link pin 1 repointed VAP5 -> VAP_IO,
TP850 now a VAP_IO probe, sheet text rewritten.  Remaining AP
power-tree work: VAP18 LDO + VAP09 buck + sequencer/RST_N
supervisor (todo 9).  Verify: regen clean, xcheck PASS, ERC 0
errors / 2 known CASB2 warnings.

2026-11-01 (cont): XMOS rail budgets pulled from the XU316-1024-QF60B
datasheet (S14.6 Power Consumption) and the regulator tree settled
two rulings:

- VAP09 (0.9 V core): I(VDD) max 1.11 A @ 800 MHz grade (0.83 A @
  600 MHz).  BUCK RULED (user) = TI TPS628502DRLR - 2 A
  peak-current-mode sync buck, SOT583, ~25 mOhm FETs, +/-1 % VOUT in
  PWM (0.9 V tolerance is +/-5 %), PG output feeds the RST_N chain,
  MODE pin -> forced-PWM (no PFM burst smear on the island) +
  external clock sync 1.8-4 MHz.  ~90-92 % at 3.3->0.9 V/1 A vs
  ~85-87 % TLV62569 and ~89-91 % TLV62585 - low-side FET RDS(on)
  dominates at the 27 % duty cycle.
- VAP18 (1.8 V): total ~55 mA max (USB_VDD18 36 mA max HS +
  VDDIOB18 ~5-20 mA) -> LDO confirmed correct (a buck would buy
  ~70 mW for worse noise + double the parts); candidate review in
  progress.
- Corrections: PLL_AVDD is a 0.9 V domain (0.855-0.945 V) -> hangs
  off VAP09 behind the L852 ferrite, NOT VAP18; USB_VDD33 = 1 mA
  in HS (25 mA only in FS tx) - VAP_IO stays dominated by VDDIO
  drive + isolators.
- Sequencing rules captured: rails monotonic + within ~50 ms of
  each other; VDDIOL/R/T valid before RST_N release (boot straps
  live on VDDIOL).

2026-11-01 (cont): XMOS POWER TREE DRAWN on the AP sheet - user
ruling "follow what XMOS has prescribed" = discrete sequencing,
NOT a PMIC. The AP-domain UCD90120A idea is struck for this job:
a $15 13-rail PMBus monitor for a 3-rail/1-pin sequence (the two
carrier UCDs stay - they monitor 26 analog rail taps). Chain:

- U854 TLV74318PDBVR (RULED, SOT-23-5): VAP_IO -> VAP18 fixed
  1.8 V LDO, 300 mA on a ~55 mA rail, EN->VAP_IO always-on =
  self-sequences off the entry rail. NOTE: the "P" suffix =
  active output pulldown, NOT power-good - no PG pin exists
  (earlier claim corrected). Rail validity is supervised.
- U856 TPS389001DSET (PROPOSED - same part as carrier U1701/1702):
  VDD=VAP_IO, SENSE watches VAP18 through R857/R858 39.2k/90.9k
  (Susumu 0.05 %) = ~1.65 V trip vs the 1.62 V VDDIOB18 min,
  MR->VDD, C882 CT delay. RESET open-drain + R859 10k pull-up =
  AP09_EN -> the VAP09 buck cannot start until the 1.8 V IO bank
  is proven = XMOS IO-before-core ordering for $0.70 total.
- U855 TPS628502DRLR (RULED): VIN=VAP_IO, EN=AP09_EN, MODE->VIN
  = forced-PWM, R861 0R COMP/FSET->GND = internal 2.25 MHz,
  R862/R863 49.9k/100k FB -> 0.899 V + C881 Cff, L853
  XAL4020-102MEC 1 uH shielded (PROPOSED, ~27 mOhm DCR),
  C878 10u in / C879+C880 2x10u out. PG open-drain WIRE-ANDs
  XMOS_RST_N alongside R854 pull-up + C861 delay -> reset
  releases only when the LAST rail is up = XMOS Fig-27 order
  VDDIO -> VDDIOB18 -> VDD -> RST_N proven transitively.
- Key topology detail found while drawing: TPS389001 cannot watch
  0.9 V (VITN=1.15 V) - it watches VAP18 instead, and the buck's
  own PG certifies VAP09. One supervisor, zero ambiguity.
- New bfdac symbols: TLV743P (SOT-23-5), TPS62850 (SOT-583-8);
  TPS3890 symbol reused. VAP09 keeps a PWR_FLAG (arrives through
  passive L853); VAP18 flag removed (now driven by U854.OUT).
- Sheet text updated: POWER block rewritten, DEFERRED list no
  longer names the regulator tree, XMOS POWER TREE text block at
  the tree itself.
Verify: regen clean, xcheck PASS, ERC 0 errors / 2 known CASB2
warnings. bom.md item 23 updated.

2026-11-01 (cont): power-tree VERIFY flags reviewed and closed:
- C882 CT (U856): SBVS227 eq.1 verified - tPD(r) = CCT x 1.23 V /
  1.15 uA = ~1.07 ms/nF -> 10 nF gives ~11 ms between VAP18-proven
  and buck-EN release; staggers the core ramp inside XMOS's 50 ms
  window. Keep 10 nF.
- C881 Cff: WRONG VALUE FIXED - TPS62850x ds recommended-settings
  table lists 10 pF for every output-voltage row; was 22 pF, now
  GRM1885C1H100JA01D 10 pF C0G.
- L853: specs pulled from Coilcraft - XAL4020-102MEC = DCR
  13.3/14.6 mOhm typ/max (description corrected from ~27), Isat
  8.7 A, Irms 9.6 A @ 40C; factory + disti stock ~12k. Alt on
  record: XGL4020-102 (45% lower DCR).
- Supply cross-checks: TLV74318PDBVR and TPS628502DRLR both ACTIVE
  and broadly stocked (ti.com direct lists the buck low but disti
  stock in the thousands); TPS389001DSET already a BOM part at
  U1701/U1702. All PROPOSED flags remain for the user's own
  distributor check per the rules.
Verify: regen clean, xcheck PASS, ERC 0 errors / 2 known CASB2
warnings.

2026-11-01 (cont): VAP18 LDO RULED (user) = TLV74318PDBVR as drawn
at U854. For the record: user surfaced TPS6285020MQDRLRQ1 during
the search - rejected as a candidate; it decodes as the fixed-1.8V
automotive BUCK variant of the VAP09 switcher family, not an LDO
(a switcher on a 55 mA rail buys ~70 mW for an inductor + ripple
on the USB_VDD18 PHY supply). Same-land SOT-23-5 alternates on
record: TPS7A2018PDBVR, LP5907-1.8, TLV75518PDBVR. Verify: regen
clean, xcheck PASS (MPN-text-only change, ERC baseline holds).

2026-11-01 (cont): rail-presence LED audit complete - every LDO/buck
output now has an indicator (user request). Three gaps found and
filled on BRINGUP: (1) V4P3_LC (U705 TPS7A4501, the FF dual-mono
split branch added after led_rails was written) -> direct LED,
4.99k like the other 4.3 V branches. (2)+(3) VAP18/VAP09 ->
MMBT3904-buffered like V18_PRESENT but re-referenced to the AP
domain: base 4.7k from the rail (VAP09 @0.9V still forces beta ~8
saturation), 1M pulldown, LED current ~500uA from VAP_IO through
2.74k returning to GND_AP - moat never crossed. VAP09 lighting
requires the U856/U855 sequence to complete = visible order check.
Buffered-indicator tuple generalised to (source,title,supply,ret,
rbase,rled,x,y). Also fixed stale "D9023" ref in the MANUAL TESTS
text -> named "TEST_ACTIVE" (ref drifts when the list grows).
xcheck synced: V4P3_LC in both tuples, AP buffered pair checked
(R9116->VAP18, R9119->VAP09, R9118/R9121->VAP_IO, Q9002/Q9003
emitter->GND_AP, values 4.7k/2.74k). Verify: regen clean, xcheck
PASS (22 endpoints / 27 direct indicators), ERC 0 errors / 2
known CASB2 warnings.

2026-11-02 (cont): VAP18/VAP09 LEDs REMOVED per user ruling - the two
AP-rail rails get test points, not indicators (V4P3_LC direct LED
kept; buffered pair + its xcheck checks and bom lock-list entries
reverted). Rail test-point audit + additions across BOTH boards:
- AP sheet (separate PCB): bank TP852..860 after TP850/851 -
  VAP18, VAP09, PLL_AVDD, USB_VBUS, USB_GND, GND_AP + control
  probes AP09_EN / XMOS_RST_N; all AP-domain returns to GND_AP.
- PREREG sheet (tub-1, previously ZERO test points): bank
  TP7700..7722 - VRAW6_L/R, VRAW16P/N, VRAW9, all AC secondaries
  (AC6_L1/L2, AC6_R1/R2, AC18_1/4, AC9_1/2), and all 8 regulator
  outputs P16A/N16A/V8P3/V4P3_L[A,B,C]/V4P3_R[A,B], + GND pads.
- Main board already covered (converter/IV/refs/clk/fpga/som/
  ctrl/out/xlat/power TP banks verified intact); CTRL gained
  VAP_IO + GND_AP hook pads at the J506 isolator entry.
- BUG FIX found in audit: L852 (PLL_AVDD ferrite) was fed from
  VAP18 (1.8 V into a 0.945 V-max rail) - pin 1 now VAP09.
Regression found+fixed: prereg TP tuples written ("G","p16a")
bypassed the G() uppercase rule -> 8 lowercase orphan globals =
8 isolated_pin_label + 240 similar_labels warnings. Routed
through G() -> labels join the existing P16A/V8P3/V4P3_* nets.
Verify: regen clean, xcheck PASS, ERC 0 errors / 2 known CASB2
warnings (kicad-cli must run with cwd=hw/kicad or forward-slash
paths - backslash args get mangled under git-bash).

2026-11-02: XMOS debug connector + JTAG flash path
-------------------------------------------------
- J851 upgraded from the 1x8 "TBD debug header" placeholder to a
  20-pin xSYS2 receptacle (Conn_02x10_Odd_Even, 1.27 mm 2x10 SMD
  header class, FTSH-110-01-F-DV-K-TR PROPOSED) - XTAG4-cable
  compatible, JTAG-only subset per XU316 ds App F.2:
    pin 1 = VAP18 (VREF_JTAG, JTAG sits in the 1.8 V IOB bank)
    pin 2 = XMOS_TMS   pin 4 = XMOS_TCK   pin 6 = XMOS_TDO
    pin 8 = XMOS_TDI   pin 10 = XMOS_RST_N
    pins 3/5/7/9 = GND_AP
    pins 11-20 = NC (VREF_LINK + xLINK on X1D16-19 left off;
    X1D16 is already committed to USB_ATTACH and XMOS rates
    the link advanced-debug-only)
- FPGA JTAG unchanged: J802 on som.kicad_sch (Xilinx 14-pin
  2 mm pinout, VREF = V18) verified intact.
- QSPI flash: YES, flashed over JTAG - XU316 ds sec 12: JTAG
  programs flash/OTP by loading code that writes it; xflash
  over XTAG4 writes U853 (IS25LP016D) directly. DFU over USB
  remains the field path once a valid image is in flash.
- AP sheet DEFERRED text updated (XTAG no longer deferred) and
  bom.md item 23 describes the xSYS2 interface.
- REGRESSION ROOT CAUSE found while debugging 21 ERC violations:
  the xsys2 Description string contained a raw '"' (0.05" IDC)
  emitted unescaped into the .kicad_sch property -> string
  terminated early, parser swallowed the rest of the symbol
  instance -> the sheet's label-net joining collapsed (all
  power rails "not driven", input pins "not driven", labels
  "isolated"). Fix: write "0.05in" not '0.05"'. Bisected by
  reverting symbol (still failed -> property text, not symbol)
  then object-level diff of HEAD vs working file.
Verify: regen clean, xcheck PASS, ERC 0 errors / 2 known CASB2
warnings (baseline). gen_kicad.py emitter does not escape '"'
in property strings - keep inch-marks out of emitted text.

2026-11-03: J7705 - the third pre-reg SEAF (Conn1/J506 mate)
-----------------------------------------------------------
User ruling: the pre-reg board mates ALL THREE main-board SEAF-40
sites through SEAR-40 interposers - SEAF sockets on both boards,
male pins live on the riser/interposer card (no SEAM parts on our
PCBs). Added J7705 on the PREREG sheet: full 240-pad mirror of
seaf_conn1_map() so pad N meets pad N through the interposer.
Roles flip vs the main board: V12SOM (30-pad bank) is SOURCED on
this assembly (LRS-200-12 -> J931/J932 harness on acentry); the
V33_IF_IN source stays TBD on this board; row-A AP_* signals,
SOM_PG and VAP_IO/GND_AP are pass-through to the AP section -
its physical interconnect is undecided until the AP processor
path is picked. Layout: three sites must land at identical XY on
both boards (J506 west / J603 north-center / J604 south-center,
all B.Cu on the main board).
AP sheet DEFERRED text corrected (no more "SEAM mate to J506").
check_seaf_pinmap.py extended: J7705 labels verified pad-for-pad
against seaf_conn1_map(). bom.md connector section updated.
Verify: regen clean, pinmap check PASS, xcheck PASS,
ERC 0 errors / 2 known CASB2 warnings.

2026-11-03 (cont): AP processor - VAR-SOM-AM62P direction
-------------------------------------------------------
User converged on VAR-SOM-AM62P (TI AM62Px, quad A53 1.4G + R5F
800M) over VAR-SOM-MX93: (a) WiFi needs the P line on current
Variscite assembly (WiFi6+BT5.4 certified, Murata 2EL/2DL,
WBD/WBE options); (b) McASP clocks to 50 MHz = real margin on
the 24.576 MHz BCLK slave-TX edge case vs i.MX SAI ~25 MHz
boundary; (c) same SODIMM-200 pin2pin socket family (dual-qual
with MX8M-NANO/MX93 stays possible); (d) $69 vs $59 - irrelevant
at BOM scale. Inventory is a wash: both ship in 4 working days
from Variscite direct (stock configs, no MOQ; custom 25+).
User will request 2 eval modules from Variscite. NO eval kit -
$400 wrapper declined; validate on our own carrier or a minimal
jig. Toradex Verdin AM62 WB kept as Mouser-stockable fallback.
Distro: user accepts owning Yocto (+ Debian images for bench).
bom.md item 22 has the PROPOSED entry (MX93 - needs rewriting
to AM62P once user confirms the module pick).

AP board needs (next work):
- SODIMM-200 socket symbol + footprint (NO stock KiCad SODIMM
  footprint - custom, socket MPN TBD; VAR-SOM-AM62P datasheet
  has the full 200-pin list tables - MCSPI0/1/2, McASP0/1/2,
  UARTs, GPIO/reset, power pins)
- RGMII1 GbE: PHY is ON the module (EC option) -> carrier needs
  RJ45 jack w/ magnetics only (MagJack-class); RGMII2 goes to
  carrier PHY if a second port is ever wanted (NC for now)
- SoM<->XMOS wiring: private SPI (host=master: MCSPI ->
  HOST_SCLK/MOSI/MISO/CS_N + HOST_IRQ_N), I2S slave-TX lane
  (McASP AXR + shared BCLK/LRCLK = AP_I2S_DATA2 path), AP_RST_N,
  VAP_IO 3.3V in, GND_AP, test points on the interface
- J853 2x10 host-SoM placeholder becomes redundant once the
  SODIMM socket lands - fold its net assignments into the SoM
  connector instead of duplicating
- U.FL antenna pigtails through chassis for WiFi/BT

2026-11-03 (cont): connectivity + update-architecture RULINGS
-----------------------------------------------------------
- Ethernet-only for v1 (user): matches the whole dCS/MSB/
  Lumin/Nagra reference class - none of them ship WiFi/BT in
  the DAC. No plastic RF window needed on the aluminum
  enclosure; SoM may be ordered non-WBD or radio left idle.
- Single USB face: J852 USB-C = XMOS UAC2 only. SoM's 2x USB
  unexposed (debug header at most).
- UPDATE PATH = Ethernet -> AP only (user ruling): the
  application processor is the command-and-control upgrade
  manager for the ENTIRE system: itself, the XMOS QSPI (U853),
  the FPGA QSPI binary storage, and the half-fold stream
  coefficient storage. DFU on the XMOS USB is REMOVED except
  as needed for UAC2 operation - not a product update path.
- Update order: subordinates first, AP self last (a self-
  reboot kills the orchestrator). AP applies a signed bundle
  of all payloads, versions/checks each, roll back on failure.
- Work items created: XMOS flash-write agent over the private
  SPI link; FPGA in-system QSPI writer (SPI block ingest ->
  ICAP + MT25QU02G, golden+multiboot for brick-safety); AP
  update-manager app; JTAG (J851/J802) remains factory+recovery.

2026-11-03 (cont): AP carrier plan - VAR-SOM-AM62P (user: assume
modules arrive, plan on this being the SoM)
----------------------------------------------------------------
Carrier-side BOM (module carries LPDDR4/eMMC/PMIC - nothing else
needed on our board):
- SODIMM-200 socket, RIGHT-ANGLE DDR2-class (module lies
  parallel to carrier) - MPN TBD/PROPOSED (TE/JAE/Foxconn class);
  custom footprint (no stock KiCad SODIMM land)
- GbE: RJ45 MagJack only (PHY is on-module, MDI pairs to jack)
- Power: VAP_IO 3.3 V in + bulk decoupling (SoM PMIC onboard)
- SoM<->XMOS: MCSPI -> HOST_SCLK/MOSI/MISO/CS_N + HOST_IRQ_N;
  McASP slave-TX -> AP_I2S_DATA2 + shared BCLK/LRCLK; AP_RST_N;
  UART console header; test points on all interface nets
- USB: 2x USB2.0 on header/unexposed (service/dongle escape)
- RTC battery (opt), boot-mode straps if needed, reset logic
- NOT needed: SDRAM, eMMC, LDOs, PHYs, radio/antenna parts,
  exposed USB port
- J853 2x10 placeholder folds into the SoM connector nets
Gate: VAR-SOM-AM62P 200-pin pin-list (datasheet tables have it)
for the connector wiring; socket dimensional drawing for the fp.

2026-11-03 (cont): SODIMM-200 socket + GbE jack DRAWN on ap.kicad_sch
-------------------------------------------------------------------
J855 = custom bfdac:VARSOM_SODIMM200 symbol (5 units x 40 flat pins
1..200) for VAR-SOM-AM62P; footprint bfdac:SODIMM-200_TBD pending
socket MPN.  Nets from the datasheet pin-list: VCC_SOM 32/34/36/103-
111 -> VAP_IO, 35x GND + AGND195 -> GND_AP, MCSPI1 75/79/70/77 ->
HOST_*, McASP0 117/72/69 -> AP_I2S_BCLK/LRCLK/DATA2 (host I2S lane),
UART0 83/85 -> J857 console header, USB0 -> J858 service header
(unexposed), 63/65 -> HOST_IRQ_N/AP_RST_N (GPIO VERIFY), 49 HOST_PG,
98 SOM_RST_N (reset source TBD) on TP861/862, ETH0 MDI pairs 3-12 ->
J856 RJ45_LED_Shielded (GbE MagJack MPN TBD) + LED 15/16, USB VBUS/DRVVBUS
NC (USB off in v1).  J853 2x10 placeholder removed - folded into J855.
xcheck PASS; ERC = 2 CASB2 + 6 TBD-footprint warnings (all expected).
bom.md item 22 rewritten MX93 -> AM62P with verify list.
OPEN: SODIMM socket MPN + fp, GbE MagJack MPN + fp, pin-list VERIFY
items, SOM_RST_N source, McASP slave-TX bench check on eval module.

2026-11-03 (cont): Ethernet port - isolation + ESD drawn
-------------------------------------------------------
GbE path complete on ap.kicad_sch (moat model, cable domain floats):
- J856 SH -> CHASSIS_PE (was GND_AP - shield bonds to chassis at
  the panel, same rule as USB shell)
- D860-867 = 8x low-cap TVS (~1-3 pF, RClamp0521-class PROPOSED)
  on all PHY-side MDI lines -> GND_AP
  (superseded 2026-11-19: replaced by 2x TPD4E05U06DQAR quad ESD
  arrays = D860/D861, RULED user; USON-10 DQA 1x2.5 mm, 0.5 pF/line;
  D860 protects pairs A+B, D861 pairs C+D; vendor land pattern
  DQA0010A copied to bfdac:TI_DQA0010A_USON-10)
- R870/R871 470R series Rs on the MagJack LED pins -> VAP_IO
- Bob-Smith documented as text requirement (4x75R CT join +
  1nF/2kV -> CHASSIS_PE) - needs the real jack's CT pins at MPN
  selection, so it's a note not floating parts
- Isolation = the MagJack transformer itself (~1.5-2.25 kVrms);
  Ethernet is its own external barrier like the USB moat
xcheck PASS; ERC = 2 CASB2 + 6 TBD-footprint warnings.
OPEN: GbE MagJack MPN (must bring CT pins out or integrate
bob-smith) + SODIMM socket MPN - both deferred to Variscite reply.

2026-11-03 (cont): mains-select + sequencing ARCHITECTURE RULINGS
----------------------------------------------------------------
USER RULINGS (all 2026-11-03):
- Controller = SMPS-powered (VAP_IO/RS-25-3.3, always-alive
  universal input), NOT transformer-aux powered. VSEL_AUX's
  logic-supply role DIES; old LM393+TLC555 aux-sense chain is
  REPLACED by direct mains sense: mains->bridge->HV R-string->
  hot-side zener rail->TLV431 WINDOW detector (90-165V band)->
  opto->comparator. Opto ON = "115V mains positively detected"
  = energize select relays; dark (high-line/no-mains/dead
  sensor) = stay TAP230-series = SAFE for every single fault.
  ~165V boundary + hysteresis (208V services exist).
- Select = series/parallel on DUAL-PRIMARY coils (user: the
  purchased R-cores have two SEPARATE primary wire sets, NOT
  a tapped 0/115/230 winding). 230V=series (NC, safe default):
  L->P1a, P1b-P2a join, P2b->N. 115V=parallel: L->P1a+P2a,
  P1b+P2b->N. = 2 switched poles per transformer = 1 DPDT
  select + 1 SPST stage-enable per xfmr (or pooled 4PDTs).
  The drawn K901 TAP-select scheme was for tapped primaries
  and is WRONG for this part - being reworked.
- Staging: ONE LM3880 6-output sequencer times the transformer
  energize relays in order (kills simultaneous inrush); R900+
  K900 soft-start stays, K900 bypass asserts LAST. Order
  T903->T902->T900->T901 (small->large inrush), all staged
  equally now that T903's aux isn't the logic supply.
- UV supervision (option A = LM3880 + TPS3890s, user pick over
  UCD90120A PMBus telemetry): TPS3890 x8 on pre-reg rails ->
  wire-AND PREREG_PG; +1 on VAP_IO into XMOS_RST_N chain.
  Per-rail telemetry = future UCD90120A upgrade, not v1.
- POWER DOCTRINE REVISED (user): dual-mono lives ONLY at the
  FINAL LDOs (per-monoblock). Transformers + pre-reg are
  SHARED so drift tracks channel-to-channel; extra pre-reg
  LDOs exist ONLY for derating (thermal/PSRR/current). =>
  T900/T901 consolidate to shared-for-capacity (not L/R);
  V4P3_L*/R* branch names consolidate to shared V4P3 branches;
  J603/J604 maps + supervision list shrink (~6 rails).
RELAY MPN REVIEW PENDING (user wants options before ruling):
  select DPDT 3V-coil: G2RL-2-DC3 (in design), Finder 40.52,
    JW2SN-DC3V; pooled 4PDT: MY4-DC3, Finder 55.34;
  staging SPST 3V-coil: G5LE-1-DC3 (in design), G2RL-1A-E-DC3,
    Finder 40.61.3. Footprints after MPN ruling.

2026-11-03 (cont): relay set RULED + brick bumped RS-25->RS-50
-------------------------------------------------------------
- Relay MPNs (verified vs distributor listings this time -
  prior suggestions from memory were wrong, flagged by user):
  select = 8x G5LE-14-DC3 (SPDT 10A/250VAC, 3V coil), stage =
  4x G5LE-1A-DC3 (SPST-NO 10A/250VAC, 3V coil), K900 bypass =
  G5LE-14-DC3.  All 3V-coil, all on VAP_IO.
- Coil load: 13 x ~400 mW @ 3.3V ~= 6.3 W worst-case (115V
  mode) -> brick bumped RS-25-3.3 (6A) -> RS-50-3.3 (~10A,
  same chassis-mount/footprint).  BOM + gen_kicad updated.
- Still open: draw the acentry rework (opto window-sense +
  LM3880 staging + series/parallel select on dual-primary
  coils), consolidate V4P3 branch naming, 8+1 TPS3890
  supervisors -> PREREG_PG.

2026-11-03 (cont): P16A/N16A pre-reg swap COMMITTED
---------------------------------------------------
LM317/LM337 REPLACED (user ruling): 6x parallel LT3045EMSE
(U7801-U7806) = P16A +16.2V; 6x parallel LT3094EMSE (U7807-U7812)
= N16A -16.2V.  Reason: class-A I/V+V loads ~0.5A continuous ->
~3.9W/rail spread 6 dies = ~0.65W each, ~39C junction margin;
0.8uVrms/90dB matches downstream family.  Per ADI parallel
topology: shared SET node (600uA x 27.0k = 16.2V), ~20mR ballast
per OUT (MPN TBD PROPOSED), OUTS->common node, shared PGFB
475k/10k -> PG_ALL, EN/UV->IN.  Old 240/2.87k dividers, ADJ
caps, bleeders removed.  bom.md 17q rewritten.  Regen + xcheck
PASS.  OPEN: ballast MPN, ERC re-run.

2026-11-03 (cont): input-UVLO added on all prereg LDOs
-----------------------------------------------------
Every prereg regulator now has its own input-UVLO (was autostart
SHDN/EN->IN - user flagged 2026-11-03):
- 5x V4P3 TPS7A4501 (U7701-7705): SHDN divider 33.2k/10k ->
  ~5.6V trip on ~7.5V VRAW6 (SHDN thresh ~1.3V; VERIFY vs the
  pin's ~3uA pull-up + threshold spread)
- U7901 V8P3 TPS7A4501: SHDN divider 68k/10k -> ~10.1V trip on
  ~12V VRAW9
- 6x LT3045 + 6x LT3094 (U7801-7812): shared EN/UV divider
  130k/10k -> ~17.2V trip on ~24V VRAW16 (~1.23V thresh)
Layer split: LDO self-UVLO = input-side self-protection; the
TPS3890 supervisors (still to draw) = output-side PG reporting
-> PG_ALL/mute/AP.  Regen + xcheck PASS.

2026-11-03 (cont): MAINS ARCHITECTURE LOCKED (user ruling)
---------------------------------------------------------
FINAL topology (user locked): SMPS 3.3V (RS-50-3.3 -> VAP_IO)
powers ALL control: mains opto window-sense + sequencer + SSR
drives.  NO R-core ever powers logic - VSEL_AUX chain DELETED.
- SSR cell = 2x 650V superjunction NMOS back-to-back (common-
  source) + photovoltaic gate driver (VOM1271/TLP3906 class)
  + MOV + 100R/10nF snubber + gate bleeder.  ~10mA LED drive,
  ~40mA total hold on VAP_IO.  Zero coil power.
- Unified banks: all P1 windings = Bank A, all P2 = Bank B.
  Select = 3 SSRs: S1 bus_B->N + S2 bus_A->L (115V parallel),
  S3 bus_A<->bus_B (230V series join).  S4 = R900 bypass.
  Hardwired: all P1a->feed, all P2b->N.  Interlock: {S1+S2} vs
  S3 mutually exclusive (cross-conduction = L-N short).
- Soft start = R900 ALONE in shared feed upstream of select
  split (covers all legs with 1 element), ~2-5W surge-rated
  wirewound NOT 25W - bypassed by S4 ~300ms in.  No secondary
  soft-start needed (primary limit covers cap charge too).
- Sequencer = MAX34460A PROPOSED (vs UCD90120A - user reviewing;
  drives 4 SSR LEDs, monitors 8 prereg rails, PMBus to AP,
  4 remote temp sensors bonus).
- Transformer symbols: dual-primary P1a/P1b/P2a/P2b replaces
  tapped P0/P115/P230; J92x primary connectors 4-pin -> 5-pin.

2026-11-03 (cont): SSR acentry rework DRAWN (gen + regen clean)
----------------------------------------------------------------
- XFMR_TP4S/TP8S: dual-primary P1A/P1B/P2A/P2B + SCN (tapped
  P0/P115/P230 deleted); J92x -> Conn_01x05 5-pin primaries.
- 4x SSR blocks via ssr() helper: S1(SEL_B->AC_N_FILT) S2(SEL_A->
  AC_L_SS) S3(SEL_A<->SEL_B join) = select; S4 bypasses R900.
  Each = 2x back-to-back Q_NMOS (mosfet650 PROPOSED) + SSRDRV
  photovoltaic driver + MOV + 220k gate bleeder + 330R LED set.
- Opto window-sense: hot-side bridge + HV R-strings + 5.6V
  zener + 2x TLV431 (90/165Vac window) -> 4N35 opto -> LOWLINE;
  LM393 (VAP_IO) -> SEL_PAR vs SEL_SER complementary drives.
- Sequencer U815 = MAX34460A box (PROPOSED, pins TBD): EN1-3 ->
  SEL_SER/SEL_PAR/BYPS, GPI <- LOWLINE, PMBus + ALERT to AP.
- VSEL_AUX / TLC555 / tap-select relays / economizers DELETED.
- Refdes: SSR = Q950+/U950+/RV910+/R9500+ (9xx collisions fixed).
REMAINING: xcheck annotation warning (likely benign multi-unit
cell/ap - VERIFY); ERC re-run; J92x 5-pos Phoenix land TBD;
SSR MPN set (driver + 650V FET) to spec; window trip verify.

2026-11-03 (cont): SSR cell FULLY SPECED + ERC cleanup
-----------------------------------------------------
Parts RULED: STP65N045M9 x2/SSR (45mR TO-220), VOM1271 PV driver
(SOP-4, integrated turn-off), S14K275 MOV, 100nF X2 + 47R snubber,
220k gate bleeder, ISOM8110 opto-emulator (capacitive, no LED
aging - replaces 4N35), TLC555 ~300ms BYPS delay + NMOS sink
buffers w/ 1M pull-downs (PMIC dropped entirely).
ERC state: all real errors cleared (spacing collisions, bridge
net types, window-sense topology LO_R/HI_R taps, zener D815
orientation, PC817 pin swap 3=EMITTER->GND_AP/4=COLLECTOR->LOWLINE,
HVP/HVN PWR_FLAGs).  REMAINING: 2x multiple_net_names WARNINGS -
GND_AP/VAP_IO + HVN/LO_N label-attach on shared stubs, likely
pin-stub overlaps at dense label clusters -> VISUAL CHECK in
schematic editor needed to confirm no real net merge (VAP_IO to
GND_AP through LED R + NMOS is the suspicious path - if the PV
driver LED_A/LED_K stubs touch, that's the short to fix).

2026-11-13: PEQ REMOVED from FPGA production signal path (user ruling)
---------------------------------------------------------------------
- The 8-band stereo double-precision parametric EQ (`dac_peq_engine.sv`,
  Milestone 4) is DELETED from the design to recover LUT/BRAM/DSP
  resources for future features. EQ/voicing is NOT part of the FPGA
  signal path; any future tone/EQ function must be re-added as a new
  feature, not assumed present.
- `dac_dsp_core.sv`: PEQ params/ports (`PEQ_BANDS`, `peq_enable`,
  `peq_coef_wr_*`, `peq_coef_swap_req`, `peq_active_bank`) and the
  `u_peq` instance removed. HB1 now consumes FIR/interpolator output
  directly (`interp_l`/`interp_l_valid`, `interp_r`/`interp_r_valid`)
  — the PEQ was never wired at the top level (all ports default-tied),
  so this also removes a live-but-uncontrolled block from production.
- `tb_dac_peq_m4.sv` deleted; `run_all_milestones.sh` M4 step removed,
  integration compile no longer references `dac_peq_engine.sv`
  (milestones now 1..3 + integration).
- `vu13p_dac_top.sv` chain comments, `fir_polyphase_stereo.sv`
  downstream-timing comment, `vu13p_dac_top.xdc` `u_peq`
  reset-constraint comment updated.
- Signal chain is now: FIRx16 -> HB1/2/3 -> volume -> pace -> dither
  -> NS -> DEM -> IOB/RTZ cascode.
- Measured recovery (post-synth, NUM_MACS=128/TPP=256): ~2.5K LUT
  primitives (~78.1K CLB LUTs vs ~80.8K), ~6.6K FDRE, 8 DSP48E2, 0
  BRAM/URAM — the unconnected peq_* ports meant synthesis had already
  constant-folded the biquad datapath to a passthrough; what remained
  was coefficient-bank/control residue. Gain is structural headroom,
  not tiles.

2026-11-13 (cont): Production geometry -> 5.24M taps (NUM_MACS=80)
-----------------------------------------------------------------
- Retarget for the ACKU15S (XCKU15P) move: stored coefs 80*16*256 =
  327,680 -> 5.24M effective taps. `vu13p_dac_top` default and
  `run_synth_8m.tcl` env default 128->80.
- `fir_polyphase_stereo`: URAM broadcast grouping generalized —
  `pick_grp_sz()` picks the largest divisor of NUM_URAMS <=
  TARGET_GRP_U (20 URAMs -> 2x10 groups; 32 -> 2x16 unchanged).
  Replaces the "NUM_MACS multiple of 64" restriction.
- Validated: elab NUM_MACS=80 (NUM_URAMS=20, GRP=10, GROUPS=2,
  SUPER=1) and =128 (identical to pre-change) pass asserts;
  tb_dac_dsp_core ALL PASS; run_all_milestones 1..3 + integration
  bit-exact. KNOWN-STALE: `Testbench/tb_fir_polyphase_stereo.sv`
  (red since TWO_STAGE_EN=1 became default ~Oct, last green Aug 19)
  — models single-stage x16 pacing, needs rework or retirement.

2026-11-13 (cont): ACKU15S SoM migration begins — pin map + memory parts
----------------------------------------------------------------------
- Target FPGA: XCKU15P-2FFVE1517I (industrial, -2). NOTE: KU+ device
  family was NOT installed in Vivado 2026.1 — user installing the
  Kintex UltraScale+ library now; builds blocked until it lands.
- `datasheets/acku15s_pins.csv`: J1-J4 connector tables parsed from
  the ACKU15S V1.0 User Manual (472 rows, ~640 signal pins):
  J1 = banks 90/91/93 (24 each, VCCO via J4); J2 = banks 64(48)+65(42)
  VCCIO-adjustable; J3 = +12V power, boot straps, JTAG; J4 = banks
  69/70/71 (48 each) + 94 (16) + MGT quads 224-231.
- On-SoM fixed: DDR4 banks 66/67/68; QSPI0 boot flash (bank 0);
  QSPI1 (bank-65 internal); 200 MHz sys clock; LEDs.
- MEMORY PARTS (user): DDR4 = 5x Nanya NT5AD512M16C4-HR (x16, 80-bit
  total, 5GB, 2666 Mbps max) — MIG component config input; QSPI =
  2x Micron MT25QU512ABB1EW9 (64MB each: config-pins device +
  bank-65 repository).
- TODO: cascode_l/r (2x64 SE outputs) bank assignment — candidates
  banks 64+65 (J2, 90 pins) vs 69+70 (J4, 96 pins).
- Carrier mating connectors: 4x Samtec ADM6-60-01.5-L-4-2-A-TR
  (240-pin board-to-board, mates the SoM's J1-J4). Datasheet +
  footprint PDFs already in datasheets/ (samtec_adm6*.pdf) for the
  future KiCad symbol/footprint work.
- SoM mechanicals: 80mm x 80mm board, 4x corner mounting holes inset
  3.18mm from each edge (user manual Fig 2.8.1, top view only).
  OPEN: J1-J4 connector XY placement / datum is NOT in the manual —
  need ALINX mechanical DXF/STEP or the AC(K)U15 baseboard reference
  files (precedent: ACVU13_BOT.dxf for the VU13P SoM). Carrier layout
  is blocked on this.

2026-11-13 (cont): ACKU15S pinmap audit — proposal verified + pins.csv fixed
---------------------------------------------------------------------------
- Full audit of `acku15s_pinmap_proposal.csv` (164 ports) vs
  `acku15s_pins.csv` + Vivado package DB (xcku15p-ffve1517-2-i):
  all ports covered, zero duplicate pins, all jpin->fpga_pin pairs
  verified against connector tables, zero non-GP pins, mclk on
  IS_GLOBAL_CLK pair (F11/E11, B94_L6). Proposal is structurally sound.
- CORRECTION to earlier note: J4 has NO MGT rows — all SerDes quads
  are on J1 (cols C/D + rows 47-60 of A/B), J2 (rows 32-60 C/D), and
  J3 (rows 7-50 all cols). The cascode connector carries only
  low-speed single-ended IO. J4 GND: full-width ground rows every
  ~3 rows on all 4 columns (19 per column pair) — good SSO return
  density for the 128 cascode drivers.
- Power architecture confirmed: J3 = +12V input + VCCIO_69(D4)/70(C4)/
  71(B4) — cascode bank VCCO is carrier-fed through J3; J4 A1 =
  VCCO_90_91_93_94 (bank-94/mclk VCCO); J4 B1/C1/D1 = POWER_SCL/SDA/
  POWER_ALT (SoM VCCO-adjust I2C + alt power); J2 A28/A29 =
  VCCIO_64/65. All user-IO bank VCCOs are carrier-supplied -> 1.8V
  everywhere = LVCMOS18.
- JTAG on J2 B1/B2/C1/C2 (TDI/TDO/TMS/TCK). J3 carries a full
  SelectMAP slave port (DATA0-7, CCLK, DONE, INIT_B, PROG_B, RDWR_B)
  + BOOT_M0/M1/M2 straps — SelectMAP_DATA4-7 share balls with QSPI1
  flash pins (AM12/AN12/AR12/AR13); relevant when boot-failover
  resumes.
- pins.csv fix (9c001f8): 12 pins restored that the PDF table parser
  dropped — VCCIO_64/65/71, VCCO_90_91_93_94, POWER_SCL, BOOT_M1,
  SELECTMAP_INIT_B, SELECTMAP_PROG_RAM_B, FMC1/2_VREF rows,
  B65_T2U/T3U. All 960 pins (4 conn x 240) now present.
- Open review items for user: cascode bit-order within banks
  (permutable for escape routing); cf_* on bank 65 vs bank 64;
  16 spare bank-71 IOs reserved adjacent to cascode_r.

2026-11-13 (cont): ACKU15S connector-end orientation constraint + mirrored cascode
--------------------------------------------------------------------------------
- USER CONSTRAINT (sketch): carrier layout has FF retimer block on one
  side of the SoM and AP/XMOS/pre-reg on the other; all AP-facing
  signaling (I2S, SPI, IRQ, reset, relays, LEDs, test) must exit on
  the connector end OPPOSITE the cascode/FF-facing end.
- SoM geometry: all 4 connectors (J1-J4) are in a row along ONE edge
  (structural fig shows ~5 footprints, unlabeled). "Opposite sides"
  = opposite ends of the row. If numbered sequentially, J1/J4 are
  the two ends.
- Current map already satisfies this: J4 = cascode_l/r + mclk (FF
  end), J1 = all AP-facing slow IO (opposite end), J2 = cf_* +
  VCCIO_64/65 (adjacent J1 end), J3 = power/boot/SelectMAP/MGT
  (middle). Nothing AP-facing on J4, nothing analog-facing on J1.
- VERIFY on mechanical datum arrival: confirm which physical end of
  the connector row is J4 vs J1. If reversed, swap connector roles
  in the pinmap (polarity is already correct; only numbering could
  flip).
- cascode_l/r re-mapped (5b962b0) to column-mirrored layout: L on J4
  cols A/B, R on cols C/D, both spanning the same 32 signal rows
  (14-60) so every L[i]/R[i] pair sits at the same connector row at
  mirrored column positions = symmetric carrier fan-out + equal
  length per channel. Spares: J4 rows 8-12 (8/side) + bank-94
  remainder. Final sign-off still requires P&R (IOB packing + skew).

2026-11-14: Dual-SPI host access — XMOS + AP independent slave ports
-------------------------------------------------------------------
- USER DECISION: AP gets direct SPI access to the FPGA (was: XMOS is
  the sole SPI master, AP forwards through XMOS). The AP SPI bus is
  digitally isolated on the carrier (3 fwd + 2 rev channels: sclk/
  mosi/cs_n fwd, miso + spi_ap_irq_n back — MAX22445-class 3/1 + a
  single-channel part for IRQ; isolator doubles as the 1.8V<->3.3V
  level shifter, no 8T245 needed on the AP path).
- RTL (dac_ctrl_plane): renamed spi_* -> spi_xmos_*; added spi_ap_*
  + spi_ap_irq_n. Two spi_slave instances -> per-port pending-slot
  write arbiter (XMOS wins ties, drains into shared ctrl_bus
  decode); per-port read_addr latches; shared reg_read() function
  feeds both readback registers.
- DRAFT per-port write ACL (access-review TODO pending): XMOS may
  write only {NOP, VOLUME, LEVEL, RATE, UNMUTE, OUTSEL, DAC_MODE,
  STICKY_W1C, STREAM_RATE, STREAM_VALID, I2S_RX_TRIM}; filter/bank/
  cal/flash/bench/cell-test writes are AP-only. Denied XMOS write =
  BAD_ADDR (sticky[5] + CMD_ERR_INFO), does NOT execute.
- CTRL_STATE[6] = last_wr_src (0=XMOS, 1=AP) — bring-up debug for
  ownership fights.
- Pinmap: spi_xmos_* on J1 bank 90 (sclk moved GND-adjacent: cs A7,
  mosi A8, sclk A9, miso A11, irq A12); spi_ap_* on bank 91 col A
  (cs A17, mosi A18, sclk A19, miso A21, irq A22 — sclk/miso flank
  GND A20). Both on the AP-facing J1 end, opposite cascode J4.
- TB (tb_dac_ctrl_plane): existing spi_* tasks now drive the AP
  port; new xmos_* driver; T10-T13 verify XMOS deny (no execute +
  BAD_ADDR), XMOS-allowed write, dual readback, last_wr_src — ALL
  PASS.
- VU13P XDC: spi_* -> spi_xmos_* renamed; spi_ap_* gets IOSTANDARD/
  false-path only (auto-placed on VU13P dev builds; real pins on
  ACKU15S J1).
- TODO added: SPI register access review — finalize the XMOS/AP
  write partition + ownership policy for the firmware protocol doc.

## 2026-11-14 — Dual-SPI schematic: XMOS + host-AP buses (gen_kicad.py + regen)

User: "follow what we already have for the XMOS SPI in the current schematic ... update the schematic with the new SPI bus, SPI bus names." Net names now match the RTL ports from c0a477a.

- **Rename (no pin moves):** AP-domain `AP_SPI_*` -> `XMOS_SPI_*` (the XMOS's FPGA SPI master, pads 1-7 row A unchanged); FPGA-side `SPI_*` -> `SPI_XMOS_*` (U501 outputs, J1 pins T26/R26/H29/G29 unchanged).
- **New host-AP bus:** `AP_SPI_*` (AP domain) -> U509 MAX22445CAWE+ (SCLK/CS_N/MOSI fwd + MISO back, same orientation as U501) -> `SPI_AP_*`; `SPI_AP_IRQ_N` FPGA->AP through U513 MAX22445FAWE+ (sides swapped like U502; F-variant = IRQ reads asserted while FPGA domain down; 3 spare channels). C513-C516 decoupling.
- **J506 row A:** pads 29/31/33/35/37 = `AP_SPI_SCLK/CS_N/MOSI/MISO/IRQ_N`, GND_AP interleave preserved (was spare GND_AP). J7705 mirror updates automatically via `seaf_conn1_map()`.
- **FPGA J1 (ACVU13P, provisional):** SPI_AP_* on B71_L13_P/N + B71_L14_P/N, SPI_AP_IRQ_N on B71_L6_P (struck RLY_LEVEL0 reclaimed). ACKU15S pinmap already has the real picks (J1 bank 91).
- **J855 SODIMM:** AP_SPI_* on pins 80/39/45/41 + AP_SPI_IRQ_N on 61 = proposed MCSPI2 IOSet (McASP0/MMC1-region balls) — VERIFY vs Variscite pin-list (assembly options, D0/D1 convention).
- **TPs:** TP514-517 relabeled SPI_XMOS_*, new TP527-531 for SPI_AP_* + SPI_AP_IRQ_N.
- Verify: regen clean; `check_seaf_pinmap.py` PASS (240/240); zero stale generic `SPI_*` labels; no B71 pin collisions. `kicad_xcheck.py` RESULT: FAIL(1) — **PRE-EXISTING** (identical on HEAD): VAP_IO merged into the GND_AP net somewhere (netlist shows 498-node GND_AP absorbing VAP_IO label endpoints, e.g. R9020.1, all C501-516 AP-side cap pins). Real schematic bug worth its own pass — union-find on labels+wires found no label pair, so the merge is symbol-pin mediated. Suspects: SEAF40/J855 pin geometry or a power-flag overlap. TODO added.
- Docs: `docs/SEAF_PIN_ASSIGNMENTS.md` row-A table updated; bom.md item 21/22/23 annotated (U509/U513, three-bus model: XMOS_SPI / AP_SPI / HOST_*-private).

## 2026-11-14 — ACKU15S-4 RTL rework: vu13p_dac_top -> acku15s_dac_top (KU15P migration begins)

- `git mv` `Xilinx/vu13p_dac_top.sv` -> `acku15s_dac_top.sv` and `vu13p_dac_top.xdc` -> `acku15s_dac_top.xdc`; module renamed. Header now documents the ACKU15S platform: XCKU15P-2FFVE1517I, DDR4 5x NT5AD512M16C4-HR (80-bit non-ECC, banks 66-68, 2666 Mbps, ref AR32/AT32), clk_200m = SoM user clock B94_L5 (G12/G11), mclk on B94_L6 GC pair, qspi1 = fixed SoM pins (not connector), cascode col-mirrored J4 69/70/71.
- DDR4 widened 64->80 DQ / 8->10 DQS/DM in top + both `dac_ddr4_if` variants (stub + mig wrapper; mig file marked PENDING regen for the Nanya/KU15P config).
- `tb_vu13p_top.sv`/`tb_vu13p_mig.sv`: module ref renamed, DDR4 wires widened, mig TB now instantiates 5x x16 memory models (was 4 for the 64-bit config).
- All TCL scripts bulk-updated: top name + `xcvu13p-fhgb2104-2-i` -> `xcku15p-ffve1517-2-i` (17 part refs). `elab_top.tcl` now excludes `dac_ddr4_if_mig.sv` (IP-bound until ACKU15S-3) and reports ELAB_OK.
- XDC header marks every pin assignment PENDING rewrite from `datasheets/acku15s_pinmap_proposal.csv` (ACKU15S-2).
- Verify: `synth_design -rtl` elaboration on xcku15p-ffve1517-2-i = 0 errors (286 pre-existing lint warnings); `tb_vu13p_top` xvlog clean. Port names unchanged vs pinmap CSV; no ports added/removed.

## 2026-11-14 — ACKU15S-2 XDC + ACKU15S-3 MIG regen (in flight)

### XDC regenerated (utils/gen_acku15s_xdc.py — rerunnable)
- All 315 PACKAGE_PINs reassigned: connector signals from acku15s_pinmap_proposal.csv
  (cascode col-mirrored J4 A/B vs C/D rows 14-60; SPI/I2S/ctrl J1 banks 90/91; cf_* J2
  bank 65); fixed SoM pins from manual (clk_200m G12/G11 HDGC, mclk F11/E11 B94_L6,
  qspi1 AV11+AM12/AN12/AR13/AR12, DDR4 banks 66-68).
- MANUAL GOTCHA: _acku15s_manual.txt DDR4 pin-number column is MISALIGNED at PDF page
  breaks (blank cells shift pins up ~2 rows). Resolved every signal via its unique
  IO_L* name through _ku15p_pkgpins.csv — 141/141 unique, verified on unshifted rows.
- DDR4 now 80-bit (D0-79, 10 byte lanes, DM0-9, DQS0-9); addr[14:16] map to dedicated
  SoM WE_B(AP31)/CAS_B(AP34)/RAS_B(AP35) pins per JEDEC cmd encoding. ALERT_B(AK34)/
  PAR(AV32) unused in non-ECC config.
- led_status moved off bank-61 LVCMOS12 -> J1-B4 LVCMOS18. spi_ap_* pins added (were
  auto-placed on VU13P dev).
- VU13P SLR pblocks removed (KU15P is monolithic — no SLRs). Reset-relaxation and
  all CDC/max_delay/multicycle constraints preserved verbatim.
- Sanity: 53/53 RTL ports covered, 0 dup pins, 0 bad port names.

### MIG regen launched (detached)
- scripts/gen_ddr4_mig.tcl rewritten: xcku15p-ffve1517-2-i, DataWidth 80, AXI 640,
  TimePeriod 750ps (2666 Mbps), ref clk 200MHz. MemoryPart = MT40A512M16LY-075
  (listed Micron 8Gb x16 DDR4-2666) as config-compatible stand-in for Nanya
  NT5AD512M16C4-HR — VERIFY timings or move to CustomParts CSV.
- dac_ddr4_if_mig.sv: mig_* AXI nets widened 512->640, wstrb 64->80.
- Run: vivado -mode batch -source scripts/gen_ddr4_mig.tcl
  logs: Xilinx/gen_mig.log / gen_mig_stdout.log (detached, still running)

### MIG width finding (BLOCKING decision needed)
Empirical, from Vivado batch runs: ddr4_v2_2 C0.DDR4_DataWidth valid values are
{8,16,32,64,72} — 80-bit non-ECC is NOT supported by the Xilinx MIG (the old
VU13P note "maxes at 72-bit" was correct). The SoM's 5th x16 chip maps to the
ECC lane: 64-bit data + 8-bit ECC = 72-bit interface (5th chip half-used) is
the intended "all 5 chips" config; ECC param exists (C0.DDR4_Ecc) but was
disabled at DW=64 — enable path TBD (likely memory-type dependent or GUI).
Also learned: CONFIG set ordering matters — TP/ICP first, then MemoryPart,
then DataWidth last; AxiSelection dict cascades DW back to part-min. For an
80-bit... for a 64-bit config AxiDataWidth valid = {32,64}.
OPTIONS: (a) 64-bit non-ECC, chip5 NC (VU13P-equivalent); (b) 64+8 ECC=72-bit
using chip5 (coefficient-store SEU protection — needs Ecc enable figured out);
(c) custom non-MIG controller for true 80-bit (not recommended).
RTL/XDC currently at 80-bit pending decision.

### 2026-11-14 — Option (a) ruled: 64-bit non-ECC DDR4
- Xilinx MIG caps DataWidth at 72; 80-bit non-ECC impossible. 5th x16 chip NC.
- Reverted 80-bit widening: top/dac_ddr4_if/tb_vu13p_mig back to dq[63:0],
  dqs/dm[7:0]; XDC byte-8/9 pins removed (293 pins total).
- AXI topology preserved: AxiDataWidth=512 is valid for DW=64 (full
  bandwidth, ~21 GB/s @ 333 MHz ui_clk — coefficient-load todo downgraded
  to capacity check: 4GB vs 8GB store map).
- IP config ordering finally cracked: {TP,ICP} -> MemoryPart -> AXI dict
  (no width) -> DataWidth LAST; verified CHECK dw=64/axi=512/tp=750 in
  gen_mig.log; OOC synthesis in flight (detached).
- Remaining delta vs VU13P: capacity 8GB->4GB, addr width 33->32.

### MIG regen COMPLETE (gen_mig.log: MIG_OK)
- ddr4_0 + axi_dwc_coef generated + OOC-synthesized for xcku15p-ffve1517-2-i:
  MemoryPart MT40A512M16LY-075 (Nanya stand-in), DW=64, AxiDW=512, TP=750ps,
  ref 200MHz, AxiAddressWidth=32 (4GB).
- Stub interface verified vs dac_ddr4_if_mig.sv: c0_ddr4_adr[16:0], dq[63:0],
  dqs/dm[7:0], s_axi_* 512b/[31:0] — all match.

### Build-script family renamed 8m -> 5m (design is 5.24M taps)
- run_synth_8m/run_pnr_8m/run_build_8m/close_8m/finish_8m -> *_5m equivalents;
  OUT_DIR default build_5m; bitstream name acku15s_dac_5m.bit (was vu13p_dac_8m.bit);
  run_build_5m.sh NUM_MACS default fixed 128->80 to match the .tcl.
- audit_*.tcl/check_641.tcl checkpoint paths + pw_check.ps1 updated to build_5m.
- NOTE: in-flight synth run (launched pre-rename) still writes synth_8m.log + build_8m/.

### Xilinx/ dir cleanup (script+artifact consolidation)
- ALL run/build scripts moved Xilinx/*.tcl|sh|ps1 -> Xilinx/scripts/ (incl.
  run_*_5m, close_5m, finish_5m, audit_*, check_641, suppress_warnings, pw_check,
  run_all_milestones, tb_fir_stereo_m5, plus historical synth/pnr experiments).
- Outputs consolidated under Xilinx/build/: build/5m (current: post_synth.dcp,
  synth.log, *.rpt), build/mig (MIG-gen logs), build/archive (107 stray
  logs/jou/wdb/pb/backup/stdout files).
- OUT_DIR default build/5m in all scripts; run_build_5m.sh invokes
  scripts/run_*.tcl; convention unchanged: run Vivado from Xilinx/.
- .gitignore: Xilinx/build_*/ -> Xilinx/build/.
- Xilinx/ root now = RTL/XDC sources + sim-data .txt + dirs only.

### ACKU15S-6 P&R attempt 1: PLHDIO-4 on mclk_p (HDIO bank 94)
- place_design DRC: mclk_p (F11, B94_L6 HDGC) drives MMCME4_BASE.CLKIN1 -- HDIO
  pins cannot reach MMCM sites. clk_200m (G12, same bank) is OK (IBUFDS->BUFG only).
- FIX: IBUF -> BUFG -> u_clk_gen.mclk (acku15s_dac_top.sv). BUFG output is a
  legal MMCM CLKIN source; adds ~insertion delay to pad->CLKIN1 -- CLKOUT1_PHASE
  90deg margin must be re-verified in sign-off reports.
- Re-synth required (checkpoint stale) then P&R.

### ACKU15S-6 cont: clk_200m IOSTANDARD fix (12-1411)
- Bank 94 is HDIO: LVDS IOSTANDARD illegal (CW 12-1411 during XDC parse).
  Fixed XDC + gen_acku15s_xdc.py fixup: LVDS -> DIFF_HSTL_I_18 (1.8 V VCCO
  HDIO-legal differential input, LVDS-swing compatible).
- run_pnr_5m.tcl re-applies the property after open_checkpoint so a
  pre-fix dcp still gets the corrected standard.

### ACKU15S-6 P&R attempt 2 -> routed, timing FAIL (WNS -2.081/TNS -1210)
Post-route audit (scripts/_diag_reset*.tcl on post_route.dcp):
- 8439/10355 failing endpoints = dsp_rst_tree_n reset fanout (6 replicas);
  6.6ns relaxation was scoped to u_l_fir/u_r_fir only -- gen_ch coef banks +
  rest of dsp_core uncovered. FIX: broad set_max_delay 6.6 -from $rst_src_cells.
- 1291 endpoints = u_dem_l/FSM_sequential_state_reg[2] fanout -> added to
  force_replication list in run_pnr_5m.tcl.
- clk_200m->dsp_clk 0.005ns beat (level_target chain): -from cmd_level_reg*
  renamed to level_target_reg -> now -from [get_clocks clk_200m].
- pace_*_reg /R pins actually CLR; u_r_fir/rate_shift_q trimmed; job_words
  renamed -> filters broadened. cfifo/cal/fifo_mem startpoint warnings remain
  (pre-existing mem-inference name churn, partial application).
- All fixes mirrored in acku15s_dac_top.xdc + pnr refresh block (dcp is stale).

### ACKU15S-6 P&R TIMING CLOSED on KU15P
- Final: WNS +0.011 ns, WHS +0.007 ns, 0 failing endpoints, 0 routing errors.
- dsp_clk 302.5MHz, mmcm_clkout0 333MHz, all CDC crossings met.
- Fixes that landed: broad 6.6ns rst-tree relaxation, dem_l FSM replication,
  level_target clock-scoped -from, pace/rate_shift/job filter fixes.
- write_bitstream REMOVED from run_pnr_5m.tcl per user (no bitstream for now).

### 2026-11-15 SPI access-review rulings + headphone path removal
- RULING (user): VOLUME (0x01) and LEVEL (0x02) -> AP-only. UAC2 volume
  control disabled on the USB path; the streamer/AP application owns both.
  XMOS wr_denied mask updated; spi_regs.svh + SPI_BUS.md marked.
- RULING (user): UNMUTE (0x04) ownership deferred ("probably needs to
  change") — stays XMOS+AP for now, still stream/fault-gated.
- RULING (user): OUTSEL (0x07) REMOVED — no separate headphone XLR/amp
  stage. Retired to reserved addr; write -> BAD_ADDR.
- Headphone-path RTL struck: automute_controller outsel FSM +
  hp_mute/hp_rails drives + ST_RAIL_SETTLING removed (line-mute-only
  sequencer); top ports relay_hp_mute (E5) / relay_hp_rails (A6) removed,
  pins freed in XDC + acku15s_pinmap_proposal.csv; outsel CDC chains and
  hp_mute sync dropped; CTRL_STATE[3] and MUTE_STATUS[2] now reserved 0;
  cell_test_safe hp term removed; ILA probe list updated.
- TBs: tb_automute rewritten for line-only seq (TB_PASS);
  tb_spi_ctrl_plane + tb_vu13p_top + tb_vu13p_mig rewired to the AP bus
  (they exercise AP-only regs); tb_dac_ctrl_plane T11/T13 moved from XMOS
  VOLUME to XMOS STREAM_VALID (0x1B). tb_spi_ctrl_plane all PASS;
  tb_dac_ctrl_plane TB_PASS; tb_automute TB_PASS.
- SPI_BUS.md updated: 0x07 REMOVED row, VOLUME/LEVEL ruled AP-only,
  UNMUTE deferred, XMOS-allowed set now 8 regs.
- TODO added: strip board-side headphone circuitry if any remains in
  gen_kicad sheets (bom 8 already struck relay_hp_* nets — verify).

### 2026-11-15 SPI rulings batch 2: RATE XMOS-only, DAC_MODE removed
- RULING (user): RATE (0x03) / STREAM_RATE (0x1A) -> XMOS-ONLY. XMOS is the
  sole audio source to the FPGA (USB or AP-network relay), so the stream
  rate always originates there. wr_denied is now bidirectional: XMOS mask
  unchanged, AP mask denies 0x03/0x1A.
- RULING (user): DAC_MODE (0x0B) REMOVED - video-sync streaming not
  supported. video_mode output, decode, FILTER_LIST_STAT[11] -> reserved 0.
- TBs: rate writes rerouted to XMOS bus (xmos_write added to
  tb_spi_ctrl_plane + tb_vu13p_top); tb_dac_ctrl_plane T5 updated.
  tb_dac_ctrl_plane TB_PASS; tb_spi_ctrl_plane all PASS (0 FAIL).
- DISCUSS (not yet ruled): STREAM_VALID 0x1B is the "stream actually live"
  flag gating relay_line_mute/UNMUTE - still required even with XMOS as
  sole source. I2S_RX_TRIM[4:0] = FPGA-master I2S capture-point trim
  (still useful); [5] src_sel muxes i2s_data2 host path (dead if XMOS-only).
  STICKY_W1C lets XMOS clear shared AP-domain errors - ownership TBD.

### 2026-11-15 Three-tier mute architecture implemented (R1 ruled)
- RULING (user): relay transitions are AUDIBLE -> relay must never cycle
  mid-session. It energizes ONCE at startup (sys_ready = clk_locked &&
  pg_all) and stays closed for the session. Mid-session relay open ONLY
  on pg_all loss (extreme power error) or cell-test/bench entry
  (factory-only path; calibration is a factory option).
- Runtime mute events (i2s_err, rate change, unmute=0, stream stop) are
  ALL handled by the digital clamp (force_zero) - no click on dropped
  USB or format changes.
- RTL: automute_controller rewritten - states ST_OPEN/SETTLING/ARMED/
  FLUSHING/PLAYING + ST_SWITCHING/ST_LVL_SETTLE for the level cap; new
  inputs sys_ready + test_active; i2s_err/rate/unmute now land in ARMED
  (digital clamp, relay stays). acku15s top: test_mode_active =
  cell_test_cfg[*][7] | bench_busy; relay_line_mute = line_mute_drive &&
  pg_all_sync (stream/fault/bench gating removed).
- cell_test_safe unchanged (force_zero && !line_mute && pg_all) - test
  entry now sequences relay open via test_active first.
- UNMUTE (0x04) is now purely digital (releases clamp; stream-readiness
  gating at top unchanged). Ownership still open (SPI_BUS R1a).
- TBs: tb_automute rewritten for the new model (16 checks incl. relay
  never cycles on i2s_err/rate/level, opens on test_active + pg_all
  drop); tb_cell_measurement moved to AP SPI port (CELL_TEST is AP-only)
  + automute ports; tb_vu13p_top TEST 2/3/5/6 re-scoped to digital
  clamp semantics; stale RAIL_SETTLE_CYCLES defparam removed;
  fir_stage1b_interp8.sv added to tb_cell_measurement file list.
- Results: tb_automute TB_PASS, tb_cell_measurement TB_PASS (262 windows),
  tb_vu13p_top ALL TESTS PASSED (9).

### 2026-11-15 UNMUTE (0x04) retired — stream arm = STREAM_VALID
- RULING (user): two mute notions only — zero output voltage (VOLUME /
  stream transitions / STREAM_VALID) vs relay disconnect (startup +
  major power events only). A dedicated UNMUTE register duplicated
  STREAM_VALID, so 0x04 was retired -> writes now BAD_ADDR.
- automute unmute_req = stream_source_valid && stream_clocks_ready &&
  bank_valid (combinational from stream state, no explicit request).
- STREAM_VALID=1 inherited the cell-test/bench reject UNMUTE had (a live
  stream cannot arm while diagnostics own the output).
- cmd_unmute/spi_unmute struck from dac_ctrl_plane; CELL_TEST/RX_TRIM/
  DPD unsafe paths now key on stream_source_valid; MUTE_STATUS[0] rsvd 0.
  Top: unmute_sync_chain -> svalid_sync_chain (carries source_valid);
  XDC pin name updated.
- TBs: tb_dac_ctrl_plane unmute tests converted to stream-arm checks
  (source_valid clears on takeover/rate/fault, arm blocked during local
  test + diagnostics); tb_spi_ctrl_plane test[4] -> STREAM_VALID write,
  test[10] expected 0x0A (bit0 rsvd); tb_cell_measurement UNMUTE writes
  -> STREAM_VALID; tb_vu13p_top 0x04 writes removed.
- Results: tb_dac_ctrl_plane TB_PASS (107), tb_spi_ctrl_plane 25/0,
  tb_automute TB_PASS, tb_cell_measurement TB_PASS (262 windows),
  tb_vu13p_top ALL 9 PASS.

### 2026-11-15 STREAM_VALID (0x1B) -> XMOS-only (R4b ruled)
- RULING (user): XMOS controls all streaming — bit rate, stream type —
  so the whole stream lifecycle {RATE, STREAM_RATE, STREAM_VALID} is
  XMOS-owned. AP writes to 0x1B now denied BAD_ADDR.
- STREAM_VALID is now the sole stream-arm path (post-UNMUTE retirement):
  unmute_req = stream_source_valid && clocks_ready && bank_valid.
- TBs: all AP-bus 0x1B writes re-bused to xmos_write (tb_dac_ctrl_plane
  x12, tb_spi_ctrl_plane x1, tb_vu13p_top x3); tb_dac_ctrl_plane T11 now
  verifies the AP deny (BAD_ADDR); tb_cell_measurement gained an XMOS
  SPI bus + xwr task for its STREAM_VALID writes.
- Results: tb_dac_ctrl_plane TB_PASS, tb_spi_ctrl_plane 0 FAIL,
  tb_cell_measurement TB_PASS (262 windows), tb_vu13p_top ALL 9 PASS.
- Split is now clean: XMOS owns stream lifecycle {RATE, VALID, TRIM},
  AP owns user-facing {VOLUME, LEVEL} + provisioning/diagnostics.

### 2026-11-15 I2S_RX_TRIM (0x1C) removed entirely (R3 ruled)
- RULING (user): [4:0] capture-delay trim is calculable/negligible —
  ignore for now -> hardware fixed at reset value (i2s_rx_trim = 5'd8
  constant; STREAM_STATUS[15:11] now reports the fixed value).
- RULING (user): [5] src_sel dead — XMOS is the sole audio source.
  Removed: i2s_src_sel output, the i2s_src_sel?i2s_data2:i2s_data mux,
  the i2s_data2 top-level port, and pin B2/J1-A6 constraints (freed).
- 0x1C writes now -> BAD_ADDR. STREAM_STATUS[15:11] = fixed 8.
- TBs: tb_dac_ctrl_plane trim tests converted to fixed-8/deny checks;
  trim status readback expected 8.
- Results: tb_dac_ctrl_plane TB_PASS, tb_vu13p_top ALL 9 PASS.

### 2026-11-15 STICKY_W1C (0x16) -> masked XMOS W1C (R4 ruled)
- RULING (user): AP owns BOOT_FLASH/FLASH_OP/DDR4_CALIB and its own SPI
  bus errors; XMOS owns its SPI bus errors + I2S errors; AP keeps full
  access for debugging.
- Implemented as a write mask rather than denial: XMOS W1C writes are
  ANDed with STICKY_XMOS_W1C_MASK = 8'b0001_0011 {SPI_CRC[0], I2S_ERR[1],
  FRAME_LEN[4]}. AP-domain bits (DDR4_CALIB[2], PLL_UNLOCK[3],
  BAD_ADDR[5], CMD_REJECT[6], BOOT_FLASH[7]) are masked off, and XMOS
  writes never clear the CMD_ERR_INFO debug record. AP W1C clears all
  bits + CMD_ERR_INFO.
- TB: tb_dac_ctrl_plane T14 verifies the mask (bad-CRC XMOS frame sets
  bit0, denied write sets bit5; XMOS W1C 0xFF clears only bit0, leaves
  bit5 + CMD_ERR_INFO; AP W1C clears all). TB_PASS.
- NOTE: bits 0/4 are bus-shared — either bus can raise them; the mask
  lets XMOS clear them regardless of which bus errored (documented).

### 2026-11-16 Confirm batch: all AP-only registers ruled (R5/R7-R10)
- RULINGS (user, all confirmed AP-only — XMOS never writes):
  DPD_EN (0x15), CELL_TEST_L/R (0x18/0x19), FILTER_LIST_CTRL/APP,
  FILTER_SELECT, FILTER_SELECT_ID (0x08/0x09/0x0A/0x17),
  FLASH_ADDR_LO/HI/CMD/DATA/PTR (0x10-0x14), BANK_LOAD (0x05 — kept as
  debug/recovery hook for manual DDR4 bank loads).
- Implementation already matched the draft partition (XMOS denied ->
  BAD_ADDR); this commit is doc-only. Every write register now has a
  firm access ruling.

### FINAL write-access partition (all ruled)
- XMOS-only : NOP?, RATE 0x03, STREAM_RATE 0x1A, STREAM_VALID 0x1B
- XMOS-allowed : STICKY_W1C (masked to {CRC,I2S,FRMLEN})
- AP-only : VOLUME, LEVEL, BANK_LOAD, FILTER_*, CAL_*, FLASH_*, DPD_EN,
            CELL_TEST_L/R
- Removed : OUTSEL 0x07, DAC_MODE 0x0B, UNMUTE 0x04, I2S_RX_TRIM 0x1C
- Reads   : unrestricted on both ports

### 2026-11-16 Board-side headphone/second-source cleanup (todo #6/#7)
- AUDIT RESULT: no headphone-amp circuitry was ever drawn in the KiCad
  sheets (bom 8 struck 2026-10-05). K601/K602 line-mute relays +
  U601/U602/U603 unmute gate = the only relay path (correct, kept).
  Transformers T900-T903 already carry no HP-dedicated winding.
- RESIDUE REMOVED: the dead AP second-I2S-source path (board side of the
  src_sel/i2s_data2 RTL removal 2026-11-15):
  * CTRL_PINS: I2S_DATA2 (B71_L11_N/H28) dropped -> J1 pin no-connect.
    (Correctness: H28 is reassigned to cascode_l[53] on the ACKU15S
    pinmap - a driven input there would have fought a cascode output.)
  * seaf_conn1_map: Conn1 pad 27 AP_I2S_DATA2 -> GND_AP (also updates the
    J7705 pre-reg mate - same map feeds both).
  * U503 ch2 -> spare (IN2 to GNDA, OUT2 NC), R506 10k pull-down removed.
  * AP sheet J855 pin 69 (MCASP0_AXR0) -> no-connect.
- STALE ANNOTATIONS FIXED (fpga/ctrl/ap sheets): hp pins now say REMOVED
  from RTL (not "struck, ports exist"); I2S_DATA2 gone; relay_level pins
  correctly noted as REUSED (P26->SPI_AP_IRQ_N, N29->PG_ALL).
- docs/SEAF_PIN_ASSIGNMENTS.md pad 27 -> GND_AP; bom.md struck-style
  notes appended to the U503 + AP-interface entries.
- Sheets regenerated; check_seaf_pinmap PASS x3. kicad_xcheck FAIL(1) =
  pre-existing VAP_IO/GND_AP bringup issue (verified on clean HEAD -
  todo #1, not introduced here).

### 2026-11-16 ACKU15S carrier migration: 8x ADM6 (ACVU13P) -> 4x ADM6 (ACKU15S)
- DATA LAYER REWRITTEN (gen_kicad.py): alinx_connectors/cascode_map/
  CTRL_PINS/CFLASH_PINS -> som_connectors() (datasheets/acku15s_pins.csv,
  manual V1.0 tables) + xdc_port_map() (acku15s_dac_top.xdc ';#' comments =
  authoritative port->conn-pin map) + PORT_LABELS (port->net names) +
  som_used().  som_used() ASSERTS the XDC pin map matches the manual CSV
  pin-for-pin - generation would have failed on any disagreement (it passed).
- CONNECTOR ROLES (4x Samtec ADM6-60-01.5-L-4-2-A-TR, 240 pins each):
  J4 = both cascode buses -> DATnn/DATRnn (col-mirrored, ruling 5b962b0) +
       mclk_p/n diff pair (B94_L6) + VCCO_90_91_93_94 + PMBus NC;
  J1 = control plane banks 90/91 (dual SPI, I2S, IRQs, ext_rst_n,
       RLY_LINE_MUTE, PG_ALL, LED_DBG/TEST_*, CLK_SEL);
  J2 = coefficient flash bank 65 + JTAG + SYSMON VP/VN + VCCIO_64/65;
  J3 = +12V x8 + SelectMAP(DONE->FPGA_DONE) + BOOT_M0..2 + VCCAUX_PG->SOM_PG
       + VCCIO_69/70/71.  All MGT quads + unmapped pins no-connect, GND tied.
- NC BY RULING: mclk_n (single-ended mclk_p drive), relay_level[0:1]
  (struck, driven 0), led_status (on-module LED1), i2s_data2 (removed).
- VCCO DIRECTION REVERSAL: on the ACKU15S the CARRIER feeds the SoM bank
  VCCOs (manual: "J2 connects to the carrier's adjustable VCCIO_64/65,
  J4 -> carrier VCCO_90_91_93_94").  V18 is now a REQUIRED carrier rail -
  regulator part TBD (was SoM-fed on the ACVU13P).  Flagged in fpga-sheet
  text + bom.md; part selection is a new open item.
- +12V: 8 J3 contacts (~10-20A at 1.34A/pin) vs ~5-8A KU15P load = OK.
- som_seed.kicad_pcb: 8-conn ACVU13P pattern replaced by a 4-conn
  PLACEHOLDER square inside an 80x80 outline, marked TBD - the ACKU15S
  connector XY datum is still blocking (needs Alinx DXF/STEP).
- xcheck [BRINGUP] J1 pin expectations updated (B13/B14/A16/B12).
  FAIL(1) remains = pre-existing VAP_IO/GND_AP merge (todo #1).
- bom.md section 22 rewritten (4-conn table, struck history kept);
  SYSTEM_ARCHITECTURE/IMPLEMENTATION_REVIEW SoM name + RTL/XDC links
  updated; stale i2s_data2 row removed from acku15s_pinmap_proposal.csv.
- Regenerated + verified: SEAF PASS x3, xcheck FAIL(1) pre-existing only,
  no ACVU13P/J5-J8/I2S_DATA2 net labels in any generated sheet.

2026-11-16: SEAF-40/SEAR-40 board-to-board links -> PCIe card-edge sockets
- User ruling: SEAR-40 riser not purchasable -> all three links become PCIe
  edge sockets + user-made riser PCBs with card-edge fingers at both ends.
  Sizing by signal + contact current (user ruling): Conn1/J506 = PCIe x16
  (164 contacts), Conn2/J603 + Conn3/J604 = PCIe x4 (64 each) - sizes differ
  to prevent mis-mating.
- Conn1 map: side A = carrier power (V12SOM A1-A20 = 20 contacts ~22 A at
  ~1.1 A/finger vs ~15 A plan, GND returns A21-A56/A61-A82, V33_IF_IN
  A57-A60 inside the return field); side B = AP domain (signal row keeps
  old SEAF row-A order with odd-signal/even-GND_AP interleave, VAP_IO x5
  B25+B45-B48, GND_AP field). No GND_AP on side A, no carrier GND on side B.
- Conn2/3: side B = shared rails P16A/N16A/V8P3 (6 pins each + GND returns),
  side A = independent V4P3 branch rails (6 pins each + returns; LC slot is
  GND on J604 which has only two branches).
- gen_kicad.py: PCIE_PINS/PCIE_UNITS/PCIE_FP tables, pcie_conn1_map(),
  pcie_conn23(), gconn(), _pcie_symbol() (two-column units so 42-pin units
  fit the 60 mm pitch), write_pcie_footprints() (PROVISIONAL parametric THT
  staggered-tail land, VERIFY vs vendor drawing - socket MPN TBD),
  place_pcie(), --pcie-pinout-only flag. place() multi-unit pin-instance
  filter generalized to all bfdac: symbols.
- utils/check_seaf_pinmap.py -> utils/check_pcie_pinmap.py (symbol/fp pad
  counts, per-unit pin->label match on all six connector instances,
  AP/carrier ground separation, J507/J508 absent).
- docs/SEAF_PIN_ASSIGNMENTS.md -> docs/PCIE_PIN_ASSIGNMENTS.md; bom.md
  connector section rewritten; SYSTEM_ARCHITECTURE/IMPLEMENTATION_REVIEW/
  layout-notes updated.
- Verify: regen clean; check_pcie_pinmap PASS x3; kicad_xcheck FAIL(1) =
  pre-existing VAP_IO/GND_AP merge (unchanged); zero live SEAF/SEAR refs in
  generated sheets (struck-history annotations only).

2026-11-16b: PCIe socket MPN + land locked - Amphenol 10165968 Gen6 SMT
- User supplied SnapEDA download (10165968_113Y000LF): Amphenol PCIe Gen 6
  vertical SMT card-edge family; backward compatible + footprint-
  interchangeable with Gen 1-5; 1.0mm pitch, 1.57mm card, ~11.25mm above
  board, 30uin gold, solder-retention hold-downs.
- MPNs: Conn1 x16 = 10165968-113Y000LF (164pos, Newark 25AM4158 ~$10);
  Conn2/3 x4 = 10165968-111T300LF (64pos). Family datasheet saved:
  datasheets/Amphenol_PCIe_Gen6_10165968.pdf (CODICO mirror).
- Land: PCIe_x16_Amphenol_10165968 imported from the SnapEDA Amphenol
  drawing-derived footprint (0.53x2.0mm SMT pads, A/B rows +/-3.6mm, 3.0mm
  key gap between positions 11/12, SH1/SH2 retention pads at body ends).
  PCIe_x4_Amphenol_10165968 derived from it (64 pads, 39mm body) - far-end
  SH position flagged for x4 drawing confirm. STEP + ref symbol in datasheets/.
- Current rating caveat (family datasheet): 1.1A min/pin applies to the 8
  CEM power + 8 nearest ground pins; all contacts identical copper-alloy,
  V12SOM bank runs ~0.75A/contact - documented in bom/PCIE_PIN_ASSIGNMENTS.
- gen_kicad.py: PCIE_FP -> Amphenol names, PCIE_MPN table added,
  write_pcie_footprints() + TBD files deleted; symbol datasheet property ->
  family PDF. Checker updated: unquoted smd pads, SH pads, key-gap geometry.
- Verify: regen clean; check_pcie_pinmap PASS x3 (incl. new geometry
  asserts); xcheck FAIL(1) = pre-existing VAP_IO/GND_AP (unchanged).

2026-11-16c: PCIe lands VERIFIED vs Amphenol customer drawing 10165968 rev A
- User supplied datasheets/10165968.pdf = official 4-sheet customer drawing
  (PDS rev A): p1 connector, p2 mating card-edge (riser) spec, p3 recommended
  PCB layout + per-size DIM table (36/64/98/164), p4 PN code + notes.
- x16 land fully verified: 0.53x2.00 pads @1.00, rows +/-3.60, 3.00 key gap
  at pos 11/12, SH pads 3.0x5.0, TWO dia-1.2 locating holes (x=0.0 in key
  notch + x=73.15 inside SH2's left edge, dia-1.8 copper annulus) - already
  in the SnapEDA footprint; confirmed vs DIM K=73.15 AND STEP-model dia-1.0
  pegs at the same coords.
- x4 land: fixed derived footprint's end locating hole 73.15 -> 23.15
  (=DIM K for 64pos, 1.2 left of SH2); now drawing-verified too.
- New doc facts: PN code decode (housing/plating/positions/pickup/pkg);
  note 7 = ground bussing inside connector -> mask top-layer copper under
  the body bounded region; SH clips = soldered metal -> tie to local GND or
  float at layout. Riser card-edge spec captured (1.57+-0.13, 0.60 fingers
  @1.00, 1.90 notch, 12.15 edge->B1, 20deg bevel, no tie bar at A1/last).
- Verify: regen clean; check_pcie_pinmap PASS x3 (incl. hole asserts);
  xcheck FAIL(1) = pre-existing VAP_IO/GND_AP only.

## 2026-11-16 - schematic audit + PREREG refdes collision fix
- Audit sweep of all 21 generated sheets: zero dangling labels project-wide (the 64 cell sheets' D/CLK hierarchical pins do land - root sheet carries all 256 DATnn/MCLKnn/DATRnn/MCLKRnn globals to the xlat/fpga/clkr sheets; earlier "single-use" reading was a scan artifact of excluding the root sheet).
- Footprints: all referenced bfdac: lands exist except SODIMM-200_TBD + RJ45_GBE_MAG_TBD (both known-TBD items: J855 host SoM, J856 RJ45); PCIe x16/x4 lands verified present. TBD-named placeholders exist for XFMR_Rcore_TP4S/TP8S.
- MPN/property classification: zero IC/connector/xfmr refs missing MPN; zero unannotated refs.
- FOUND+FIXED: 14 duplicate reference designators on prereg.kicad_sch (xcheck "annotation errors" warning). Three generator bugs: (a) branch-LDO rb spacing bi*2 overlapped +1..+4 spread (R7723/24, R7733/34); (b) shared-rail banks derived R/C refs from U-base rbase - N16A (7807+off) overlapped P16A (7801+off) and the AC18 snubbers at 7841 (C7841-44, C7851/52, R7831/32, R7841); (c) R7902 emitted twice in the V8P3 section (pi R + ADJ 59k). Fix: bi*2->bi*5, bank R/C refs split off rbase into per-bank ob (P16A ob=7801 unchanged, N16A ob=7831 -> R7851-65/C7871-82), AC18 snubbers -> 7891-94, V8P3 ADJ top -> R7907. Regen: 0 duplicate refs; bom.md ref callouts updated.
- Verify: check_pcie_pinmap PASS x3; kicad_xcheck back to pre-existing FAIL(1) only (VAP_IO/GND_AP merge); annotation warning cleared.

## 2026-11-16 - voicing step 1: dac_voicing_shaper + dsp_core hookup
- New Xilinx/dac_voicing_shaper.sv: single-channel k2/k3 polynomial shaper
  instantiated stereo at the interp_l/r -> u_hb1_l/r node (768/705.6 kHz).
  y = x + k2*(u^2 - dc_est) + k3*u^3; dc_est 1-pole tracker (>>>16/sample,
  ~1.8-1.9 Hz corner) strips k2 DC shift. Formats: u=Q2.25 (data_in[42:16],
  FS=2^41, 4x headroom), u_sq/u_cu=Q3.15, k2/k3=Q2.25 on DSP48 A-ports,
  harm=Q5.40 -> <<1 back to data domain, sat48 at +-2^47 rail.
- 6-stage in_valid-gated pipeline (~5-sample latency); out_valid strobes
  once per in_valid, data updates on the strobe edge -> identical sample
  spacing into HB1. ~5 DSP48E2/channel (10 stereo).
- voicing_en=0 -> x_d5 straight through, 0-LSB bit-exact bypass.
- dac_dsp_core: added voicing_en/voicing_k2/voicing_k3 ports; shaper pair
  inserted between u_stereo_fir and u_hb1_l/r.
- acku15s_dac_top: voicing ports tied to 0 until SPI registers land (step 2).
- tb_dac_voicing_shaper.sv smoke TB: bypass bit-exactness + 5-sample latency
  vs 16-deep history, k2-only voiced deviation + DC-injection mean ~0,
  out_valid strobe count.
- Elab check: vivado -mode batch scripts/elab_top.tcl, detached,
  log Xilinx/elab_voicing.log.
- TB found+fixed real bugs: (a) dc tracker >>>16 dead zone at 18-bit Q3.15
  precision -> replaced with DC_SHIFT sub-LSB accumulator (param, HW=16,
  TB uses 8 for ~256-sample tau); (b) unsigned part-select in error path
  -> $signed casts; (c) TB sine48 $rtoi 32-bit saturation -> longint cast;
  (d) TB phase-2 missing x_hist updates.
- tb_dac_voicing_shaper PASS: errors=0 bypass vs real sine (5-sample
  latency), 7984/8000 voiced, post-convergence DC inject -73.5k LSBs.
- Committed 53ee7a3. Elab re-check vs parameterized module running
  detached: Xilinx/elab_voicing2.log.

## 2026-11-16 (cont.) - voicing step 1 audit + TB hardening -> PASS
- Post-commit audit of dac_voicing_shaper.sv found+fixed:
  (a) CRITICAL: bare part-selects are unsigned (IEEE 1800-2017 11.8.1) —
      usq_full[52:35]*u1_d made u^3 positive on negative half-cycles, and
      dc_acc[...] part-select corrupted tracker error -> signed wires +
      $signed() casts on every arithmetic slice;
  (b) CRITICAL: ucu_cl tested ucu_full[42] (not true sign bit [44]) ->
      inverted polarity on 100% of reachable cubic overflows; now clamps
      symmetric +-131071 off ucu_full[44];
  (c) CRITICAL: u_norm tested u_slice[26] (=data_in[42], not sign) ->
      polarity inverted for |x|>=4FS; exact -2.0 allowed -> u^2=+4.0
      wrapped usq_w to -4.0; now tests data_in[47], clamps to
      +2^25-1 / -(2^25)+1 (exact -2.0 excluded);
  (d) Timing: single-cycle 27x27 cascade -> 27x18 u1*u_hi square +
      18x27 cubic, all four products clk-pipelined (AREG/MREG/PREG
      absorbable), ~4 DSP48E2/channel, +1.5ns slack @302MHz; u1_c1/u1_c2
      pair u1 with the product pipes so every product reflects ONE sample;
      sample latency dropped 5->2 strobes, zero added clk-domain latency
      since inputs only change at strobes >=16 clk apart;
  (e) (* use_dsp = "yes" *) on usq_p1/ucu_p1/hp2/hp3 vs fabric-CARRY8
      lowering when k's are constant;
  (f) translate_off assertion: in_valid spacing >=5 clks.
- TB hardened: 0 dBFS coherent sine (bin 53/4096) -> 3-bin DFT measures
  H2=-60.0 dBc / H3=-94.0 dBc EXACT theory; k3 exercised (was 0); P1
  bypass now holds k2=67109/k3=-2684 hot -> true 0-LSB mux test; P3
  overdrive burst +-4FS/+-1.7FS -> output sign never inverts (od_err=0).
- dc_avg=-2.11e6 scare resolved: NOT an RTL bias — usq_ac[n] is the exact
  first difference of dc_acc, so diff_sum over a non-coherent window
  telescopes to 2*k2*(dc_acc_end-dc_acc_start) = +-100k dc_acc 2w-ripple
  leakage. Predicted -2,110,198 vs measured -2,110,202 (4 LSB). Fix:
  gate ALL accumulators to the coherent 4096-sample window (integer
  H1/H2/H3 cycles -> boxcar mean on spectral nulls).
- FINAL: [tb_voicing] PASS — errors=0, voiced=8196, od_err=0,
  dc_avg=+3294 (~2*k3*-0.5LSB ucu_w floor = -158 dBFS), E[usq_ac]=0.0,
  E[ucu_q]=-0.6. dc_est=15726 snapshot is instantaneous 2w ripple on
  dc_acc at DC_SHIFT=8 (pk ~+-400-640 LSBs; 16384-15726=658 matches
  trough) — NOT a mean bias: u*u_hi floor truncation cancels over a
  symmetric cycle (<0.5 LSB), and HW DC_SHIFT=16 drops the ripple
  256x to ~2 LSBs.
- Elab re-check detached: Xilinx/elab_voicing3.log (pending ELAB_OK).

## VOICING STEP 2 — SPI-controlled voicing path (audit complete)
- Register map (AP-only): 0x1D=VOICING_K2, 0x1E=VOICING_K3 (24-bit signed
  field = raw Q2.25 low bits, sign-extended to 27b — k2=+2.0e-3 -> 67109,
  k3=-8.0e-5 -> -2684, no <<3 in firmware), 0x1F=VOICING_CTRL
  [0]=en [7:4]=preset [8]=commit; read 0x21=VOICING_STATUS
  (busy/commit_pending/applied_preset/applied_en/last_load_failed).
- voicing_commit_ctrl.sv (dsp_clk): shadow fields cross quasi-statically
  on a toggle-synced commit -> field-only change applies at next
  fir_frame_done; preset change = fade-out (coef_mute_envelope ~5.3ms
  smootherstep) -> bank mgr request filter_id=VOICING_ID_BASE+preset ->
  swap confirmed via mgr_current_bank -> apply at fir_frame_done ->
  fade-in -> ack toggle. Failed load: restore audio, err toggle, preset
  NOT applied.
- Audit fixes (user):
  Bug1 K2/K3 write arms missing !wr_rejected -> torn shadow mid-commit; fixed.
  Bug2 {data,3'b000} quantized k to 8 LSBs -> sign-extend {3{b23},b23:0};
       covers [-0.25,+0.25) at full 2^-25 LSB.
  Bug3 4-bit applied_preset free-run thru 2FF sync -> binary skew on
       status reads; now captured in clk_200m ONLY on synced ack edge
       (applied_* static >= full sync latency before ack flips).
  Catch4 manual BANK_LOAD/FILTER_SELECT/_ID/LIST_CTRL[1] now reject
       TEST_BUSY while voicing_commit_pending||vo_busy (bidirectional).
  Catch5 dsp_clk reset during oscillator switch desynced BOTH toggle
       parities: commit_sync/commit_d free-run (never reset -> commit_d
       tracks -> no phantom edge); FSM reset parks ack_toggle<=
       commit_sync[2] (kills permanent pending) and vo_err_toggle<=
       err_seen_sync[1] (kills phantom error). NEW back-channel:
       dac_ctrl_plane exports voicing_err_seen -> dsp_clk reset park.
       Trade-off: no auto re-commit after dsp reset — shadow stays
       dormant in bypass until AP re-commits (avoids F00x bank load
       racing coef re-staging).
- Verify: [tb_vcommit] PASS x2 (field-only/preset-swap/failed-load,
  post-Catch5 re-run); elab_step2.log ELAB_OK — 232 Info/286 W/
  0 CW/0 E, zero voicing-related warnings, no wr_rejected regression.

## VOICING STEP 2b — explicit filter_id commit (uniform voice state)
- Architecture locked: Voice State = {voicing_en, k2, k3, filter_id[15:0]},
  one uniform 4-tuple from AP. RTL holds ZERO persona/variant/rate
  convention — generic shaper + generic 16-bit directory loader only.
- SPI_W_VOICING_FILTER_ID = 0x20 [15:0] raw directory ID, reset 16'hFFFF;
  FFFF = "don't touch bank" sentinel -> field-only commits (orthogonal
  voice+manual-filter composition). VOICING_CTRL back to [0]=en [8]=commit
  only; VOICING_PRESET_MAX/preset/variant all retired.
- want_swap = (fid != FFFF) && ({1,fid} != mgr_current_bank) — bank_valid
  DROPPED so post-boot commit loads default persona+filter with no fades
  (boot envelope already mutes; did_fade <= bank_valid).
- applied_filter_id is DERIVED from mgr_current_bank (by_id ? id : FFFF) —
  manual loads (0x05/0x08/0x0A/0x17) self-invalidate; A->manual B->voicing
  A reloads correctly. No tracking state to desync.
- voicing_bank_chg toggle in dac_coef_subsys flips on ANY bank swap ->
  clk_200m captures vo_afid_r on the synced edge (tear-free; covers manual
  loads with no ack edge). vo_aen_r stays on ack edge.
- Status 0x21: {applied_filter_id[31:16], 10'd0, commit_pending[5],
  swap_busy[4], load_err_seen[3], applied_en[2], fid_is_sentinel[1],
  sh_en[0]} — locked format.
- Generator/firmware convention (opaque to RTL): filter_id =
  {persona[6:0], filter_idx[5:0], rate[2:0]}; persona 127 reserved so
  FFFF stays out of generated space -> 127x64x8 IDs.
- DIR_MAX_ENTRIES 256 -> 1024 (32KB scan inside 64KB 0x3FFF_0000 window);
  ~20 personas x 6 filters x 8 rates headroom.
- K2/K3 kept at sign-extended raw Q2.25 (2^-25 LSB, Bug-2 fix) — contract
  doc's "sh_k2[26:3] LSB=2^-22" flagged as stale.
- Verify: tb_vcommit PASS (6 phases: sentinel field-only, raw 0x0050 swap,
  failed load, manual-invalidation, FFFF sentinel, post-boot no-fade);
  elab_fid2.log ELAB_OK 286W/0E zero voicing warnings; XDC lint 14/14
  (new bchg path + current_bank_r sourced afid bus).
- PARKED memory-voicing axis (Nagra-class): chain is Wiener(L-N-L) —
  static k2/k3 covers house sound; two incremental extensions noted:
  (a) 1-pole ~80Hz leaky integrator -> u_lf^3 term inside
  dac_voicing_shaper = transformer flux 1/f LF saturation (~2 DSPs,
  capped below corner = physical); optional u_lf^2 for DC-biased core;
  (b) asymmetric-charge RC-bias state var = blocking/bias-wander
  (dual-time-constant envelope modulating k2, ~3 DSPs); ceiling =
  pruned Volterra templated on dpd_engine's certified structure.
  dpd_engine stays dedicated to cell cal (2.77us memory vs ms/s-scale,
  post-volume inside EF3 loop).

**2026-11-19c — POWER-DOC CLEANUP + PREREG LABEL-MERGE BUG FIXED (found during cleanup).** Cleanup: dead `lm317`/`lm337` symbol defs + parts entries and `host20` removed; REFS rail table + shared-rail text now name the actual LT3045/LT3094 banks (was "driven: U7801 LM317"); stale "115 V mains only" strings updated to universal input; `cldo50` repurposed as the LT3045/3094 bank IN cap (drawn: C7848 on VRAW16P_F / C7878 on VRAW16N_F — datasheet min 4.7 uF was missing); bom 17q OPEN item now says LT3045/LT3094 thermal check (was "LM317/337 heatsink sizing"); VCCIO direction corrected everywhere — SoM takes +12 V ONLY and exports bank VCCOs to carrier V18 (no carrier V18 reg; todo #4 RESOLVED, VERIFY remains: all VCCIO pins one rail vs per-bank). **BUG:** the 6-die pre-reg banks were pitched at 25 mm so die i's OUT-side label anchor and die i+1's IN-side anchor snapped to the SAME point — different-named labels coincided and merged: VRAW16P_F folded into BAL_P16A0 (IN shorted to the ballast/OUT node on dies 0-4; die 5 OK = no neighbor). P16A fixed by 28 mm pitch; N16A still merged because the ballast R's pin-1 stub then landed on the next die's IN anchor — ballast moved ux+15->ux+17. Netlist now: 12 clean 3-node BAL_* nets, VRAW16x_F = 21 nodes (6 INs + pi-R + ENUV top + IN cap). xcheck back to FAIL (1) = pre-existing VAP_IO/GND_AP only; PCIe pin-map PASS.

**2026-11-20 — J856 GbE MAGJACK COMMITTED: Abracon ARJM11C7-502-AB-ER2-T (user).** Replaces the
last dangling land reference (bfdac:RJ45_GBE_MAG_TBD). Vendor CAD (SnapEDA/Abracon, under
datasheets/LIB_ARJM11C7-502-AB-ER2-T/) transcribed verbatim into bfdac.pretty/Abracon_ARJM11C7-502
— legacy `(module` file re-emitted natively: P1-P10 signal grid (2.54 row/1.27 stagger, 0.9 drill),
P11-P14 LED pins (1.02 drill), MH3/MH4 plated shield stakes -> CHASSIS_PE, MH1/MH2 3.25 NPTH posts.
New bfdac:ARJM11C7_502 symbol mirrors the vendor pin names (TD1-4+/-, CT1/2, A/K_GRN, A/K_YEL, SH).
Wiring vs 502 schematic (ds p16): TD1-4 = MDI A/B/C/D; P5/P6 PHY-side CTs NC (internally bussed);
LEDs green=LINK/yellow=ACT via R870/R871 anode Rs to VAP_IO (colour map + 470 R VERIFY vs SoM
drive). **Bob-Smith is INTEGRATED** (4x 75R pair-CTs -> 1nF/2kV -> shield) — old "external
termination required" note rewritten. Netlist: 8 MDI nets = 3 nodes each (SoM+J856+D860/861),
LEDs 2 nodes, shield = 2 stakes. xcheck FAIL(1) = pre-existing VAP_IO/GND_AP only; PCIe PASS.
Remaining AP-board opens: J857/J858 header MPN+land, USB HS mux part, fuse/rbal/rpi/rsnubx/r470
MPN batch, XU316 speed grade.

**2026-11-20b — SCOPE RULING (user): transformers + SMPS are handled separately** — removed from
the open-parts/verification scope (XFMR_Rcore placeholders, J910/J930/J933 SMPS connectors, dot/
regulation checks, XFMR footprints stay parked until the user brings that work back).
**2026-11-20c — AP I2S SOURCE RESTORED + USB MUX DRAWN (user ruling: dual-input architecture
returns).** AP = second I2S slave-TX source; the USB HS mux now exists ONLY for AP->XMOS DFU.
Schematic: J855 pin17 (MCASP0_AXR1, free) = AP_I2S_DATA2 -> carrier U503 ch2 (MAX22444C spare
fwd channel resurrected) -> I2S_DATA2 -> FPGA i2s_data2 on B2/J1-A6 (freed pin back in use,
bank 90 same as i2s_data).  BCLK/LRCLK fanout to the SoM was already drawn (pins 117/72).
U857 = TS3USB30EDGSR VSSOP-10 (PROPOSED): D+/D- common -> XMOS USB pins, D1 -> U852/J852
external path (S=0), D2 -> SoM USB0 host (S=1); OE_N -> GND_AP, S = USB_MUX_SEL (J855 pin68,
SPI0_CS1/GPIO1_16) with R860 4k7 pull-down = external path default; VCC=VAP_IO+C864; U852 DD
pins renamed USB_PC_DP/DM.  J855 94/106 renamed USB0_DRVVBUS/USB0_VBUS (VBUS sense workaround
TBD - board-level host link, no real 5 V).  AP-side attach when muxed to SoM = HOST_SPI fw
flag, no extra hardware (X1D16 stays on V1OK).  gen clean, PCIe pinmap 3/3 PASS, xcheck
FAIL(1) = pre-existing VAP_IO/GND_AP only.  PHASE 2 next: i2s_data2 RTL port + dual-capture
frame-aligned src mux in i2s_master_ingress + src_sel register bit + SPI_BUS.md; PHASE 3:
tb dual-source/frame-boundary/fault-isolation tests.  Open decisions logged as todos #25-27
(mux variant DGS vs RSW, AXR1 pin17 vs AXR0 pin69, src_sel ACL AP-write/XMOS-read).

## 2026-11-20 Phase 2/3 — dual-source I2S RTL (Option A, user-ruled)
- `i2s_master_ingress`: `i2s_data`/`i2s_data2` muxed pre-capture via `src_sel`;
  select OR trim change -> pipeline clear + frame re-arm (flush+reload, no torn
  frames). Per-source trim (paths differ: U502-rev+XU316 vs U503-fwd+McASP0).
- `spi_regs.svh`/`dac_ctrl_plane`: 0x1C restored as I2S_SRC (AP-only by ACL
  construction): [0]src_sel [1]svalid2 [4:2]rate_req_src2 [12:8]trim1 [20:16]trim2.
  Per-source declared rates; FSM re-rates when SELECTED declared rate != applied
  (shared clock pair — deselected source conforms or idles). XMOS RATE writes
  stored while deselected, apply only when XMOS selected.
- STREAM_STATUS 0x20 extended: src_sel[17] svalid_ap[18] rate_req_src2[21:19].
- Top: `i2s_data2` port, muxed stream_valid_sel -> ingress+svalid chain.
- Tests: NEW tb_i2s_dual_src (select flush/no-torn-frames/deselected-garbage
  isolation/trim — 4 cases PASS); tb_dac_ctrl_plane updated for 0x1C (PASS);
  tb_vu13p_top TEST7 src_sel+valid-mux propagation (12/12 PASS).
- SPI_BUS.md updated (0x1C I2S_SRC entry, 0x20 map, rulings log R3/R4b).
- Full suite detached: logs/stream_rates_dualsrc/summary.log

## 2026-11-20 dual-source correction — select != rate (user ruling)
- FLAW (user-identified): select write unconditionally re-rated whenever the
  selected declared rate != applied -> selecting an IDLE source churned the
  clock onto a STALE declaration (spurious mute+relock, then re-rate again at
  stream start). Select and rate are different decisions.
- FIX: rate applies only when the SELECTED source is LIVE — (a) select-to-
  armed-source applies its stored declared rate; (b) a source's own ARM
  (0x1C[1] sel=1 / XMOS 0x1B sel=0) applies its declared rate if it diverged
  while deselected; (c) XMOS RATE write while selected — unchanged.
  Bare select of an unarmed source = pure pin mux, zero clock consequence.
- TB: tb_dac_ctrl_plane now MODELS the FSM apply (applied_rate tracks
  stream_request on toggle) — the constant 3'd5 was creating impossible
  declared!=applied states. New checks prove: unarmed select no re-rate,
  deselected declare stores-only, arm applies diverged rate + consumes arm.
- tb_dac_ctrl_plane PASS, tb_spi_ctrl_plane PASS, tb_vu13p_top 12/12 PASS.
- NOTE: detached suite logs/stream_rates_dualsrc compiled PRE-FIX RTL —
  re-run after it finishes.

## 2026-11-20 dual-source semantics SETTLED — inductive-invariant audit + two fixes
- MODEL (final): state sigma=(s,r1,v1,r2,v2,R,m). Invariant I: ~m & v_s=1
  => R=r_s. Fire condition: fresh-declare-by-selected OR selected-live with
  declared!=applied. Proved by induction over the 3 write events (E1 XMOS
  RATE, E2 XMOS VALID, E3 AP 0x1C) that I is preserved by every event.
- FIX 1 (idempotence): XMOS RATE rewrite of same rate previously fired an
  unconditional relock. Now delta-gated on data[2:0]!=stream_applied_rate;
  invalidate semantics retained (RATE write = stream restart). E1 line ~841.
- FIX 2 (symmetric declare): AP [4:2] change while sel=1 is a FRESH DECLARE
  (ap_decl_new, line ~431) -> applies immediately, symmetric to XMOS RATE.
  i2s_src_apply = (sel_valid_new || ap_decl_new) && sel_rate_new!=applied.
- REACHED-STATE PROOF: v_s=1 & R!=r_s is unreachable in stable state (arm/
  declare either fires-and-consumes or confirms R=r_s). Liveness: apply-
  writes during busy rejected atomically (wr_rejected), FSM fixed-sequence.
- FIRMWARE CONTRACT (not RTL-enforceable): r_s=declared rate must equal the
  true encoding rate — I2S carries no rate metadata; a lying declaration
  produces wrong-rate audio undetectably. Owned by XMOS/AP drivers.
- RESIDUAL asymmetry (documented, deliberate): XMOS same-rate RATE rewrite
  invalidates stream (restart semantic); AP same-value 0x1C write is inert.
- TB: eager-declare + same-rate-no-relock cases added; applied_rate model
  tracks toggles. tb_dac_ctrl_plane / tb_spi_ctrl_plane / tb_vu13p_top
  (12/12) ALL PASS post-fix.
- Full suite relaunched detached: logs/stream_rates_dualsrc_v2/summary.log
  (v1 log was pre-fix RTL).
- DOCS: SPI_BUS.md 0x03/0x1C rows + spi_regs.svh comment updated to the
  two-leg apply rule.

## 2026-11-20 RULING (user): dual-I2S architecture KEPT — USB-mux simplification deferred
- User considered reverting to single-path (AP audio via U857 USB mux into
  XMOS, one I2S into FPGA) for simplicity. DECIDED: keep dual-I2S — plumbing
  is in place, verified, and preserves two properties the USB path loses:
  (a) PC UAC device stays enumerated across source switches (USB mux would
      physically unplug the PC's device on every internal switch);
  (b) same-rate switch = pin-mux + frame re-arm (~us), not USB re-enumeration.
- USB-mux fallback remains a documented simplification option if dual-session
  maintenance burden grows. U857 retained regardless (XMOS DFU path).
- Rate model confirmed: per-source declaration storage — rate_req_src1
  (XMOS, 0x03/0x1A), rate_req_src2 (AP, 0x1C[4:2]), stream_rate_request,
  stream_applied_rate. Apply clears valids, NOT rate registers — displaced
  source re-arms onto its stored/fresh declaration.
- Renegotiation contract (settled in discussion): divergent-rate displacement
  kills the session mechanically (valids cleared + wire re-rated); displaced
  source discovers via STREAM_STATUS poll / wire LRCLK measurement / own
  underrun, re-declares if rate changed, re-arms. Same-rate displacement
  leaves the session alive (seamless resume — TEST7 verified).
- OPEN ITEMS deferred to firmware-contract doc (todo 9):
  * H1: "session preempted" sticky bit + IRQ per source — push notification
    of displacement instead of poll/discover.
  * H3: rate_req_src1 not readable while deselected — AP selects back blind;
    expose in a status field for pre-announce.
  * Arm-echo proposal: arm write carries rate echo, FPGA compares vs applied —
    converts stored-declaration trust into confirmed-at-arm (protocol option).
  * G2 scoped out: content provenance vs declared rate is unverifiable at the
    serial layer — contract obligation on source firmware only.

2026-11-21: tb_fir_polyphase_stereo FIXED — 7/7 PASS under TWO_STAGE_EN=1
----------------------------------------------------------------------
- Root causes (stale TB vs two-stage x2->x8 cascade, not DUT bugs):
  * Priming depth: legacy `NUM_MACS*TAPS_PER_PHASE+2` = 66 samples filled
    ~6% of the folded S1A window. True DC window = NUM_MACS*2*S1A_TPP =
    1024 samples; measured 1040 primes still left ±0.002% ripple (window-
    edge effect). Probe-proven convergence: 2064 sends -> EXACTLY flat
    0x080000000000. Added S1A_TPP/S1A_EFF_TPP/HIST_SAMPLES/PRIME_SAMPLES
    localparams.
  * DC formula: `2*C*D*NUM_MACS*TAPS_PER_PHASE` (single-stage) ->
    `2*C*D*NUM_MACS*S1A_EFF_TPP` (fold doubles effective taps/phase).
    S1B halfband cascade verified analytically unity DC gain per stage
    (folded coef sum = 32768 = 2^15 -> mid = 2D*Σc/2^16 = D).
  * TEST 2: first-ever frame emits ZERO finals — S1B pacing engine needs
    FIFO/center-delay priming; added 48 zero-sample warm-up.
  * TEST 7: old code waited for 2 FINAL outputs (~500+ cy) before the
    overrun sample — by then S1A's ~280cy ST_SHIFT/ST_SWEEP accept window
    had closed, so the sample was legitimately ACCEPTED (overrun=0 was
    correct DUT behavior). Now strikes at +16 cy, inside the window.
- Probe instrumentation confirmed acceptance is NOT the limiter:
  2055/2056 sends accepted at FULL_BURST spacing, zero overruns.
- run_stream_rates.ps1: polyphase job restored (skip comment removed).
- Full suite relaunched detached -> logs/stream_rates_dualsrc_v4/summary.log

2026-11-21 (cont): stream_pipeline X-regression — TB port rot, not RTL
----------------------------------------------------------------------
- v3+v4 suite: tb_stream_pipeline $fatal "FIFO/serial/X fault" @728.5us,
  deterministic. Passed 8/8 in stream_rates_native_v5 (2026-10-16).
- Instrumented fatal -> f=0 r=0, stream_fault=0, serial_fault=0,
  cascode_l = ALL X. Root cause: dac_voicing_shaper added to dac_dsp_core
  (53ee7a3, Nov 17) introduced inputs voicing_en/k2/k3; unconnected in TBs
  -> Z inputs -> k2/k3 into shaped path -> shaped=X; voicing_en=X bypass
  mux can't resolve passthru vs X -> cascode all-X. tb_dac_dsp_core was
  additionally missing force_zero + cell_test_*/bench_cmd (same Z->X
  mechanism via gated_audio).
- Fix: tie-offs in all 5 dsp_core-instantiating TBs — tb_stream_pipeline,
  tb_dac_dsp_core, tb_cell_measurement, tb_rate_probe, tb_e2e_sine:
  .voicing_en(1'b0), .voicing_k2('0), .voicing_k3('0), + missing
  force_zero/cell_test_*/bench_cmd where absent. Instrumented fatal kept.
- Verified standalone: tb_stream_pipeline TB_PASS 8/8, tb_dac_dsp_core ALL
  PASS, tb_cell_measurement TB_PASS.
- Full suite relaunched detached -> logs/stream_rates_dualsrc_v5/summary.log

2026-11-21 (cont2): dsp_core_gain suite-FAIL = false-positive $error spam
----------------------------------------------------------------------
- Symptom: suite marks dsp_core_gain FAILED although TB prints ALL TESTS
  PASSED. Runner regex treats any "Error:" line as failure.
- Root cause: dac_voicing_shaper's sim-only strobe-spacing check compared
  $time deltas to hardcoded 50 (assumed 10ns clk). TB dsp_clk is ~3.3ns;
  strobes arrive ~45ns = ~13.6clk — satisfies the intended >=5clk rule but
  violates 50ns -> 1230 Error lines. Would also false-fire on production
  timing (>=8clk x 2.8ns = 22ns < 50ns).
- Fix: check now counts clk CYCLES between strobes (clks_since < 5 ->
  $error). translate_off only; zero hardware impact.
- Verified: tb_dac_dsp_core rerun -> 0 shaper errors, ALL TESTS PASSED.
- Full suite relaunched detached -> logs/stream_rates_dualsrc_v6/summary.log

2026-11-21 (cont3): FULL SUITE GREEN — 27/27 PASS
----------------------------------------------------------------------
- logs/stream_rates_dualsrc_v6/summary.log: all jobs PASS incl. the three
  repaired this session: fir_polyphase_stereo (two-stage TB rework),
  stream_pipeline + dsp_core_gain (voicing port tie-offs + cycle-counted
  strobe check). Dual-source dual-I2S architecture fully regression-clean:
  i2s_dual_src, control (incl. eager-AP-declare + same-rate no-relock
  cases), spi, top all green.

2026-11-21 (cont4): AP owns the island I2C bus — SoM I2C0 assigned
----------------------------------------------------------------------
- User rethink resolved: sensor bus master moves XMOS -> VAR-SOM-AM62P I2C0.
  Chain: TMP117 x4 + UCD PMBus (SENS_SDA/SCL @V33D) -> U504 ISO1640 ->
  AP_SDA/AP_SCL (@VAP_IO) -> J506 side-B pads -> AP board -> J855.87/88 ->
  SoM I2C0 (Linux i2c-dev; temp-indexed cal LUT + thermal validation +
  over-temp now direct userspace reads, no XMOS driver/HOST_SPI relay).
- J855 pin map: m[87]=AP_SDA (I2C0_SDA, ball A24), m[88]=AP_SCL (I2C0_SCL,
  ball B25 = BOOTMODE06).  Boot-strap analysis (VAR-SOM-AM62P ds Rev 1.03
  8.23.4): BOOT_SEL pin 42 owns source select (float=eMMC); BOOTMODE06 has
  on-SOM 10k PU and R503 2.2k pulls SAME direction -> strap stays 1; no
  active driver exists in the SYS_NRSTIN_3V3+1ms window -> SAFE.
- XMOS X0D41/42 -> NC (freed).  R502/R503 2.2k pull-ups unchanged.
- gen_kicad.py regenerated; check_pcie_pinmap PASS; xcheck FAIL(1) =
  pre-existing VAP_IO LED return only (unchanged, todo #4).
- bom.md: sensor-bus master text updated, deferred-port row resolved,
  J501-era tail note superseded.
2026-11-21 (cont5): VAP_IO/GND_AP net merge FIXED — todo #4 closed
----------------------------------------------------------------------
- Root cause: label-anchor collision, same class as the 11-19 prereg
  VRAW16x_F merge.  On the ACENTRY sheet the two U810 (LM393) divider
  strings were pitched 13 mm apart vertically: R817 pin-2's GND_AP label
  anchor and R818 pin-1's VAP_IO label anchor snapped to the identical
  point (580.39, 198.12).  Different-named global labels coinciding merge
  the nets in the netlist - VAP_IO fully absorbed into GND_AP (0 vs 337
  endpoints), which xcheck surfaced as the R9020 bring-up LED return
  reading GND_AP instead of VAP_IO.
- Fix (gen_kicad.py ~line 4054): second divider string moved down 3 mm -
  R818 205->208, R819 218->221.  Strings now 16 mm apart, label anchors
  ~3 mm clear.
- Audit: scripted a full cross-net label-collision scan over all 19
  generated sheets - ZERO same-coordinate different-name label pairs
  remain (was exactly this one).
- Verify: netlist now shows VAP_IO 85 endpoints / GND_AP 252; R9020.1 =
  VAP_IO, D9020.1 (K) = GND_AP.  kicad_xcheck RESULT: PASS (was FAIL(1)
  since the LED rail check was added).  check_pcie_pinmap PASS x3
  unchanged.  Generated hw/kicad regenerated in sync.
- Ground-domain rule intact: VAP_IO island rail returns only via GND_AP;
  the fix was purely positional - no netlist/weakening changes.
2026-11-21 (cont6): AP-board open lands CLOSED — DFU_EN PD + J857/J858 + MPN batch
----------------------------------------------------------------------
- R864 = NEW 4.7k pull-down on XMOS_DFU_EN (rpu4k7 class, CRCW06034K70FKEA):
  J855.69 AP GPIO floats until pinmux; PD wins over AM62P internal PU
  (~20 k) -> ~0.6 V < VIL = DFU disarmed by default; AP drives high to arm
  (2026-11-18 DFU-is-AP-only ruling).  Netlist: {J855.69, R864.1, U851.55}.
- J857 (1x3 SoM UART0 console) + J858 (1x4 USB0 service) get real lands:
  Samtec TSW-103-07-G-S / TSW-104-07-G-S, new FP key HDR1x3 + new part key
  hdr1x4 (was one generic HDR2x10 placeholder covering both).
- MPN batch assigned (all PROPOSED, user supply-chain gate unchanged):
  r470  -> CRCW0603470RFKEA (housekeeping 1 %, same as rled);
  rbal  -> WSL0603R0200FEA Vishay Power Metal Strip 0603 20 mR 1 %
           (old 'ERJ-3GEY0R20V-class' pointer was wrong - that's a 200 mR
           part; thick-film alt ERJ-3BSJR02V 5 %);
  rsnubx-> PR01000104709JAC00 (PR01 1 W metal film 47 R, non-wirewound);
  rpi   -> PR02/PR03 per value: 0R47 = PR02000204707JAC00 (PR03's range
           starts 0.68 R), 3R9 = PR03000203908JAC00, 4R7 = PR03000204708JAC00;
  fuse_t-> Littelfuse 372 series TR5 TIME-LAG per rating: T1A = 37211000411,
           T1.6A = 37211600411, T4A = 37214000411.  NOTE: the old
           '373/Wickmann 372 class' note was backwards - 373 is FAST-acting;
           372 is the correct T-rated TR5 family.
- bom.md: ballast MPN line updated (WSL0603R0200FEA).
- Verify: regen clean; xcheck RESULT: PASS (R864 in netlist, correct nets);
  PCIe pinmap PASS x3; cross-net label-collision audit = 0.
2026-11-21 (cont7): STREAM-GATE / forced-renegotiation contract DOCUMENTED
----------------------------------------------------------------------
- Ruling (user): EVERY selection transition forces a stream reset on BOTH
  affected sources, unconditionally - teardown+refuse on deselect,
  forced-renegotiate on select.  No conditional state checks: remote stream
  state (UAC2 negotiated / AP network sessions) is opaque to the FPGA, so
  convergence must be by construction.  Same philosophy the RTL already
  enforces internally (apply unconditionally consumes svalid*).
- UAC2 surface fully enumerated - no better in-spec mechanism exists:
  host SET_INTERFACE is the ONLY stream control (one direction only);
  device->host = AC interrupt-EP notifications only.  Notification-capable
  controls relevant: CS_CLOCK_VALID_CONTROL (semantically exact - our gate
  literally IS clock validity, XMOS is I2S slave on FPGA clocks),
  TE_CONNECTOR (secondary), TE_UNDER/OVERFLOW + CX_CLOCK_SELECTOR (wrong
  semantics).  No suspend/pause/resume/abort verb in UAC2 or UAC3.
- XMOS-blessed path confirmed in lib_xua v5.5.0 sources: interrupt EP +
  Clock-Entity validity IS the library's designed host-notification
  mechanism (XMOS doc: clockgen->decouple interrupt "based on the AC2.0
  status/interrupt endpoint feature").  Currently gated behind
  XUA_SPDIF_RX_EN||XUA_ADAT_RX_EN.  Required deltas documented in
  FIRMWARE_CONTRACT.md 1.4 (6 items: EP unconditional, ID_CLKSRC validity
  = gate not hardcoded-1, gate transitions drive setClockValidity,
  SET_INTERFACE stall while gated = the only non-library behavior,
  I2S-TX stop via weak user functions, declare-on-every-negotiation).
- Trigger/force chain documented 1.3: AP 0x1C write -> src_sel ->
  fpga_irq_n doorbell (NEW IRQ term needed - sticky_err full) +
  poll fallback -> XMOS reads STREAM_STATUS gate = (src_sel==0)&&!fault
  -> CLOCK_VALID notification + stall + TX stop -> host renegotiates ->
  declare -> arm -> two-leg apply -> unmute.
- Boot note: i2s_src_sel resets to 0 (XMOS) - gate-open default pending
  boot-sequence section.
- Open bench items: host reaction to CLOCK_VALID->0 mid-stream on
  usbaudio2/AppleUSBAudio/ALSA (spec defines notification, not reaction);
  lib_xua version pin; feedback-EP NAK tolerance; AP gate-override bit
  deferred (src_sel suffices - AP owns all selects anyway).
- NEW FILE: FIRMWARE_CONTRACT.md - first content of todo-9 contract doc.
  H1 preempted-sticky superseded by unconditional-reset ruling; H3
  (rate_req_src1 readback, free SS[24:22]) + arm-echo remain open.
2026-11-21 (cont8): FIRMWARE_CONTRACT.md sections 2-6 + open items ruled
----------------------------------------------------------------------
- Rulings applied (user: "if we agree on that approach, I agree") - all
  follow from never-trust-remote-state / force-renegotiation:
  R1 STREAM_EVENT W1C reg (addr TBD ~0x21): preempt_xmos[0]/preempt_ap[1]
      doorbell -> fpga_irq_n / spi_ap_irq_n.  sticky_err 8/8 -> new reg.
  R2 rate_req_src1 readback -> STREAM_STATUS[24:22] free bits,
      INFORMATIONAL SHADOW ONLY (never authorization).
  R3 arm-echo: XMOS 0x1B gains [4:2] expected-rate echo, FPGA x-checks
      vs rate_req_src1, mismatch -> reject + STREAM_EVENT flag.
      AP exempt (0x1C declare+arm already atomic).
- Doc'd: boot section (src_sel resets 0/XMOS but gates closed while
  !clocks_ready; HOST_IRQ_N holdoff SYS_NRSTIN_3V3+1ms ruled; AP writes
  I2S_SRC early in boot); DFU_EN (AP-only, R864 PD disarmed default,
  AP drives high to arm); HOST_SPI min surface (ATTACH flag for U857
  attach sense, heartbeat; explicitly NOT a 2nd gate authority);
  I2S_SRC pointer + note that source-change forces reneg even when a
  same-source same-rate rewrite would be idempotent.
- RTL deltas queued (not yet implemented): STREAM_EVENT reg + IRQ terms,
  SS[24:22], 0x1B[4:2] echo check.
2026-11-21 (cont9): STREAM-GATE RTL DELTAS IMPLEMENTED + TB GREEN (unit)
----------------------------------------------------------------------
- STREAM_EVENT register (contract R1-R3, FIRMWARE_CONTRACT.md s2):
  write 0x21 W1C [2:0] (XMOS masked {0,2}, AP all); read 0x22 =
  {rsvd, rate_req_src1[5:3] shadow-RO, echo_mismatch[2], preempt_ap[1],
  preempt_xmos[0]}.  Shadow moved off STREAM_STATUS (24-bit data field;
  SS only had [23:22] free).
- Preempt events: src_sel transition -> flag on deselected source;
  ANY rate apply -> both flags (clock regime destroyed for everyone);
  busy/fault/!clocks_ready auto-clear -> flag per source that held svalid.
- IRQs: fpga_irq_n = sticky_err | ev[0] | ev[2]; spi_ap_irq_n =
  sticky_err | ev[1]  (was shared sticky-only).
- Arm-echo MANDATORY on XMOS 0x1B[4:2] (3'b000 is a legal rate - no
  sentinel): mismatch refuses arm (no relock) + echo_mismatch flag.
  Format check relaxed to [23:5].  AP exempt (0x1C declare+arm atomic).
- BUG FOUND+FIXED (pre-existing): SPI_W_I2S_SRC (0x1C) +
  SPI_W_VOICING_FILTER_ID (0x20) were missing from the wr_addr_invalid
  decode - every legit write flagged sticky[5] BAD_ADDR (still executed;
  wr_exec never gated on invalid).  Caught by new IRQ checks.
- TBs updated for mandatory echo: tb_dac_ctrl_plane (existing arms +
  NEW T15 a-e: deselect doorbell+IRQ polarity both directions, XMOS
  masked W1C, apply preempts both, echo refuse/arm, fault-consume
  preempt), tb_spi_ctrl_plane, tb_vu13p_top.
- tb_dac_ctrl_plane: TB_PASS (all incl. T15).  Full 27-test suite
  running detached -> logs/stream_rates_gate_v1/summary.log.
- Docs: SPI_BUS.md rows 0x1B/0x21(w)/0x22(r) + XMOS-allowed list +
  voicing 0x1D-0x20 rows added (were undocumented); FIRMWARE_CONTRACT.md
  R1-R3 marked implemented w/ real addresses.

## cont10 — REPOSITORY REORGANIZATION (2026-11-23, user-directed)
Root was 15+ loose files; Xilinx/ mixed RTL with logs, goldens, dead modules; sim_run/ held
stale artifacts. Reorganized using established precedent (datasheets/, analysis_archive/, hw/):
- DELETED (untracked, all gitignored regenerable): *.jou, *.backup.*, *.pb, *.out, *.err,
  stray *.log, nul, __pycache__, .Xil, xsim.dir droppings (kept live Testbench/xsim.dir —
  suite running; kept build/, sim_mig/ — sim_mig needed by run_tb_mig.ps1).
- ARCHIVED -> analysis_archive/: dead RTL (artix_dac_master.xdc, i2s_rx.sv,
  dac_i2s_ingress.sv + tb_dac_i2s_ingress.sv + tb_i2s_rx.sv), eval/dual_port_mac_pair.sv,
  obsolete run_sim.tcl (referenced 6 modules deleted in July), all sim_run/ contents,
  root analysis .py x15, root output dumps (dem_out*, stab_out, bom17_dump, dfx_runtime,
  erc_report), golden_vectors/{Xilinx stray goldens, coeffs_*, e2e_*.txt, timing dumps}.
- MOVED -> datasheets/: isousb211, xu316_ds/xu316b_ds, lmk*.txt, try.pdf, pkg36.png,
  xmos_docs.html. schematic.html -> docs/. cascode_cell_falstad.txt -> hw/.
- MOVED: Xilinx/tb_fir_*.sv x5 -> Xilinx/Testbench/legacy_fir_milestones/;
  stage1a_coef_packer.py -> utils/. Fixed path refs in run_all_milestones.sh +
  tb_fir_stereo_m5.sh (Testbench/ prefix, ../utils/ packer path).
- Xilinx/ is now pure RTL (33 .sv + spi_regs.svh + dpd_lag_rom.svh + xdc) + Testbench/ +
  scripts/ + coefs/ + ip/ + generated dirs (build/, sim_mig/).
- VERIFIED: xvlog analyzes dac_ctrl_plane + tb from new layout; moved TBs have no
  readmemh deps; no script references sim_run/. Historical doc refs (progress.md,
  IMPLEMENTATION_PLAN) intentionally left — they describe past state.
- CAVEAT: utils/fir_rtl_model.py + gen_fir_coefs.py reference Xilinx/fir_*.txt paths
  (now archived); update paths if those generators are re-run.

## cont11 — GATE CONTRACT VERIFIED: FULL SUITE 27/27 PASS (2026-11-22)
run_stream_rates.ps1 @ logs/stream_rates_gate_v1: all 27 sims PASS, 0 FAIL.
Covers R1-R3 deltas (STREAM_EVENT W1C + preempt bits + source IRQs, rate_req_src1
shadow, mandatory 0x1B[4:2] arm-echo), T15a-e unit tests, plus the BAD_ADDR decode
fix (I2S_SRC/VOICING_FILTER_ID now in valid-address case). Suite ran clean across
the mid-run reorg — reorganized tree verified end-to-end.

## cont12 — EXTERNAL REVIEW CRITICALS FIXED (2026-11-23, reviewer findings 1.1-1.5, all verified pre-fix)
- 1.1 torn multi-bit CDC: level_target[2:0] no longer crosses via 3 indep 2-FF
  chains. New vol_tog-style handshake: level_switch_req pulse toggles
  level_req_tog + holds word in level_target_q (clk_200m); dsp_clk edge-detect
  captures into level_target_dsp -> u_automute. level_switch_req no longer
  dangles (was ILA-only). XDC: dead level_req_sync_chain_reg[0]/D pin ->
  level_req_tog_sync_reg[0]/D; multi-bit rule retargeted q->dsp regs.
- 1.2 unconstrained ingress CDC: i2s_data2 got its own 2-FF ASYNC_REG chain;
  src_sel now muxes SYNCHRONIZED data in dsp_clk (was comb mux feeding
  data_sync[0]). clk_200m launch regs added for comb-mux outputs feeding syncs:
  stream_valid_sel_q, i2s_rx_trim_q (CDC-10). XDC: data2_sync/sel_sync
  false-paths + 5ns datapath bound on rx_trim (quasi-static, change-detect
  flush converges).
- 1.3 comb OR before sync: stream_fault_dsp + i2s_fault_dsp registered in
  dsp_clk ahead of clk_200m syncs; u_ctrl_plane .i2s_err now i2s_fault_dsp.
- 1.4 unscoped reset relax: RTL split — dedicated dsp_rst_fir_tree_n feeds
  u_stereo_fir only (new dac_dsp_core.fir_rst_n port); XDC 6.6ns relax now
  -from $rst_fir_cells only. sys_rst_n keeps single-cycle recovery for
  automute/coef_subsys FSMs + Gray pointers. Dead $rst_src_cells removed.
- 1.5 cf_sck MISO hold: set_multicycle_path 2 -hold -> 1 -hold (xdc ~844).
  Continuous 10ns launch clock means next bit launches 5ns before the 20ns
  capture; -hold 2 gave a degenerate 0ns check. NOTE: post-route hold slack
  must be re-checked — may expose a real violation needing IOB retime.
- VERIFIED: xvlog 0 err all-RTL; tb_i2s_dual_src PASS (4 cases),
  tb_vu13p_top 12/12, tb_dac_dsp_core ALL PASS (new port tied in 5 TBs).
- NOT SIM-COVERED: XDC rules (need next impl run: report_cdc CDC-6/10,
  TIMING-6/7, hold slack on cf_dq[1], level_req_tog pin match).

## cont13 — REVIEW-4 FINDINGS (2026-11-22, reviewer: "Silent FIR, Corrupted Samples & DPD Wraparound")
- 1.1 FALSE POSITIVE: fir_rst_n was already wired (.fir_rst_n(sys_rst_fir_n) via
  dedicated dsp_rst_fir_tree fanout) — stale reviewer snapshot, no action.
- 1.2 CRITICAL, FIXED+VERIFIED: vol_valid_pipe was 6-deep vs 4-stage data path —
  valid fired 2 cycles late, each valid captured the NEXT sample's data
  (x0 dropped, x7 duplicated). Now [3:0] pipe, volumed_valid=pipe[3].
- 1.3 LATENT, HARDENED: y==64 would wrap hist[0]/y_r[5:0] (unreachable today —
  NS Stage-D clamps code_c via range_c to 0..63). Added defensive clamp on
  hist/y_r + sim-only range warning; hist now shifts on EVERY y_valid (was
  gated by dpd_enable -> stale lags on re-enable).
- 1.4 CRITICAL, FIXED+VERIFIED: dpd_engine latency was ~42-43 cycles vs 49.23
  budget (80/13 clock ratio) — near-zero slack. Step-0 meta ops now issue on
  the launch cycle, fin triggers one cycle earlier (p[4]==IDLE && p[5]!=IDLE),
  launch drains opA_p/opB_p + suppresses stale s1-meta/s6-acc on the launch
  edge (overrun-safe relaunch). tb_dpd_engine: 2000x2 golden BIT-EXACT,
  corr latency now 40 cycles vs 44 budget. Also registered the fin[1]
  dynamic shift + gf==0 guard + use_dsp on muls.
- 2.1 MEDIUM, FIXED+VERIFIED: pace_div/pace_tgl now reset by cell_rst_n (was
  sys_rst_n = wrong domain); cell_rst_n generator moved above pacer. RTZ
  reworked: rtz_gate = pace_div phases 1-6 (crystal-locked, zero CDC jitter);
  dem_update_tgl/cell_capture_en now only refresh cell_shadow; cell_cap
  switches at pace_div==7 frame boundary (no truncated/early cascode pulses,
  and last word holds on stall instead of old park-at-0=-FS). Verified:
  tb_stream_pipeline 8/8 (capture cadence 8, RTZ run-length 6).
- 2.2 MEDIUM, FIXED: voicing_shaper hp2/hp3 got +1 PREG stage (hp2_m/hp3_m);
  combined_volume now sys_volume[21:0]x{1'b0,env} single 26x17 DSP48E2 with
  AREG/BREG/MREG/PREG + round-to-nearest (envelope 0xFFFF ~exact unity, was
  truncating 28 LSB). FS_SHIFT==41 elaboration assert added.
- 2.3 MEDIUM, FIXED: dem_sort mj0/mj1 MAX_FANOUT=16 + mj0/mj1/jpair_d reset;
  pace_fifo read registered (pace_fifo_dout -> RAMB DOA_REG) with write-
  forward when wptr==rptr (empty-FIFO fill).
- TB FIX (tb_dac_dsp_core TEST2): old L==R bit-exact check was vacuous under
  old parked RTZ (drain samples read 0==0) and is architecturally invalid
  since 9fefafa made L/R dither independent — now checks mid-scale
  thermometer window (28..36 cells, skip legitimate 0 off-phase/drain).
  All 8 tests pass.
- REGRESSIONS: relaunching tb_system_ddr4_to_fir + tb_vu13p_top detached.

### cont13 verification results (final RTL, post-review-4):
- tb_dpd_engine: ALL PASS — 2000x2 golden bit-exact ON+OFF, corr latency 40cyc
  vs strict 44cyc budget (was ~42-43; launch-issue+early-fin verified live).
- tb_stream_pipeline: 8/8 (capture cadence 8 cell_clk, RTZ run-length 6).
- tb_dac_dsp_core: 8/8 (TEST2 -> mid-scale thermometer window; bit-exact L==R
  invalid since 9fefafa independent L/R dither + vacuous under old parked RTZ).
- tb_vu13p_top: 12/12 PASS (compiled fresh post-edit 21:37).
- tb_system_ddr4_to_fir: TB_PASS T1-T7 (21:43, incl. T7 err code 2 +
  bank_valid held + no-write invariants).
- logs/stream_rates_gate_v1 27/27 PASS was the PRE-EDIT baseline (16:07-16:16).
- IN FLIGHT: review4_gate_v1 — full 27-stage stream-rates gate on final RTL
  (run_stream_rates.ps1, logs/review4_gate_v1/summary.log; compile+rate_control
  already green at launch).
- GATE REGRESSION FIX (post-commit): review4_gate_v1 failed filter_rate —
  my review-2.4 bank-stride "shift-add" inlined the NUM_MACS*COEF_DEPTH*4
  DEFAULT, ignoring the BANK_SIZE_BYTES override (TB uses 4MB production
  slots for 1MB sim filters; every non-zero legacy bank issued ARs 4x too
  low, 256 errors/bank). Reverted to load_bank_id*BANK_SIZE_BYTES — the
  param is an elaboration constant so it folds to shifts anyway. Standalone
  tb_coef_bank_loader re-run: ALL 11 TESTS PASSED, 0 errors. Relaunched
  gate as logs/review4_gate_v2.
- GATE REGRESSION FIX 2 (tb_spi_ctrl_plane): stream_applied_rate was left
  unconnected when base_rate_sel changed to derived-assign
  (=stream_applied_rate[0]) — output read Z (tests [2]/[9]). Added TB
  applied-rate model (request toggle -> applied next cycle) + port hookup.
  The rate-apply then correctly rang the stream_event doorbell (v1 had
  passed vacuously: applied=Z made !=applied false so no event fired);
  added 0x21 W1C next to the 0x16 sticky clears at the 5 IRQ-release
  checks per the contract. 25/25 PASS, 0 FAIL. Gate relaunched v3.
- GATE REGRESSION FIX 3 (tb_cell_measurement + REAL RTL BUG): two layers.
  (a) REAL regression from R4-2.1: free-running rtz_gate replayed the last
  cell_cap word at 75% duty forever on stream stall/diagnostic exit —
  "diagnostics did not exit without audio". Old rtz_phase parked when
  captures stopped. Fix: cell_alive watchdog in cell_clk domain (set on
  cell_capture_en, clears after 16 missed cell_clk = 2 frames) qualifies
  cascode emission; frame timing stays pace_div-locked (zero jitter kept).
  (b) Same tri0->logic unconnected-input hazard as tb_spi_ctrl_plane:
  stream_busy/stream_clocks_ready/stream_fault/stream_audio_ready +
  stream_applied_rate unconnected -> bench_available=X -> FSM stuck.
  Added explicit ties + same request->applied model. TB_PASS: 262 windows,
  manual cell/DC/tone end-to-end. Sweep: only spi+cell TBs were affected;
  tb_dac_ctrl_plane was already wired. Gate relaunched v4.
- review4_gate_v4: 27/27 PASS, 0 FAIL on final RTL (22:48). Full stream-
  rates gate green with all review-4 fixes + three gate-caught regressions
  resolved (bank_base param override, spi TB applied-rate model, RTZ stall
  watchdog + cell-measurement TB hookups). RTL epic verification complete;
  only synth_1 post-synth checks remain (tag_pipe_0 SRL + inference).

## REVIEW-5 (external audit batch, 2026-11-23) — ALL VERIFIED, committed 6dcf538
Verdicts: all 6 critical + 3 medium findings REAL (2.4 N/A — TB not in tree).
- 1.1 IREG_PRE_B("TRUE") -> FALSE: real URAM288 read is now 2-cycle like the
  `ifdef SIM model (was 3 — extra addr pipe stage misaligned every coef read
  in hardware while sims passed).
- 1.2 QUAD_URAM_EN 1->0 in dac_dsp_core: QUAD mode ignored
  bank_select/bank_load_target entirely — filter loads would have written the
  LIVE bank mid-playback (~22 ms corrupted transients). Dual-bank costs
  80/128 URAMs (62.5%) at NUM_MACS=80. L/R bank-sharing optimization deferred.
- 1.3 carrier MISO moved from !sck_int to sck_int==1 (high phase): capture
  now lands 15 ns after the falling-edge launch — matches the XDC §11b model
  (was 10 ns, under the ~11.5 ns real path). rx_skip consumed on high-phase
  edges; last bit still captured before op_busy clears.
- 1.4 cal_coef_store: dsp_rst_n(sys_rst_n) asserted on every rate change was
  reverting active_sel->0 (zero bank) + clearing calibration_valid ->
  SPI_W_DPD_EN rejected until 512-word re-upload. Now ext_rst_n synced into
  dsp_clk (dsp_hard_rst_n) resets bank state/toggles; dsp_rst_n no longer
  touches them (also removes the toggle_sync_warm skew window).
- 1.5 rd_req edge-trap -> rd_served flag: a level rd_req raised while
  u_flash_ctrl was mid-ARM-op could never re-trigger IDLE -> boot deadlock.
  rd_served sets on accept, clears when rd_req drops (loader drops on done).
- 1.6 STARTUPE3: USRCCLKO gated to sel_target!=CARRIER (was masked only by
  the carrier probe pumping 136 clocks; also removes 100 MHz noise on the SoM
  CCLK trace) + new CCLK_WARM state emits 4 dummy sck clocks post-EOS for
  UG570's ~3 swallowed handoff edges.
- 2.1 qspi_boot_loader: first burst clamped to next 256 B boundary
  (max_beats_256b = 16 - w_addr[7:4]) — 16-B-aligned dest_addr + fixed
  16-beat bursts could cross 4 KB (AXI A3.4.1).
- 2.2 cmd_addr/cmd_opcode latched on cmd_trigger (GAP re-read them live);
  gap_cnt 8->20 clk_200m = 100 ns > 50 ns t_SHSL2 min.
- 2.3 rd_data readback now CE-qualified by a >=8-cycle rd_addr stability
  timer -> CDC-15 clock-enable crossing instead of CDC-1/CDC-6 (sign-off gate).
- 2.4 N/A: tb_dsp_voicing_e2e.sv not in repo (notebook baseline only).
Verified: tb_qspi_subsys ALL PASS (T5 carrier boot over new sampling),
tb_cal_coef_store 8/8 (T8 updated: bank+valid must SURVIVE dsp reset,
still checks no fabricated commit), tb_fir_polyphase_stereo all pass,
tb_stream_pipeline 8/8, tb_dac_dsp_core 8/8.
review5_gate_v1: 27/27 PASS, 0 FAIL, first run (Xilinx/logs/review5_gate_v1).
Residual: synth_1 post-synth checks (tag_pipe_0 SRL, DSP48/BRAM inference)
now also cover the IREG_PRE_B + QUAD_URAM_EN changes.

## cont — REVIEW-6: 4/4 findings FIXED + VERIFIED (2026-11-23)
- 2.1 polyphase_mac_engine: $signed(dsp_a2)+$signed(dsp_a2) -> {dsp_a2,1'b0}
  explicit shift, forward + reverse lanes. A+A cannot map into the DSP48E2
  D±A pre-adder (A=AREG2, D=DREG1 structure mismatch); shift is a pure wire,
  kills any fabric CARRY8/FF fallback. Identical math, latency preserved —
  phase_sync_d6 / SNAP_PIPE_DELAY untouched.
- 2.2 fir_polyphase_interpolator: u_adder_tree/u_adder_tree_rev now
  .rst_n(rst_n && !rate_flush). Previously a rate_flush during tree drain
  (up to G1+G2+T3 = 41 cy) let a stale valid_out increment cap_phase_idx,
  inverting Phase 0/1 for all subsequent frames.
- 2.3 (* max_fanout = 16 *) on t1_idx/t2_idx — single counters were driving
  hundreds of mux-select loads across the die. Deferred: snap_buf mux
  pre-register into DSP48E2 CREG + use_dsp on acc1/acc2/sums — pending
  post_synth_dsp_drc.rpt evidence (DPIP-1 / DPIP warnings).
- 2.4 elaboration assert G1>=2 && G2>=2: snap_buf[1:G1-1] with G1=1 gives
  reversed [1:0] bounds and unguarded snap_buf[t1_idx=0] access.
- Section 1 (cycle-level verify + 48b headroom): confirmed vs pipeline
  trace, no change needed. FS_SUM stays at 4 guard bits below ±2^47.
Verified: tb_fir_polyphase_stereo all 7 PASS.
review6_gate_v1: 27/27 PASS, 0 FAIL, first run (Xilinx/logs/review6_gate_v1).
Residual: post-synth DSP DRC for adder-tree CREG/mac-engine packing.

## cont — REVIEW-7: stereo DPD monitor split + dither seed guard (2026-11-23)
- Stereo AND masking (REAL): single u_dpd_deadline_monitor wired
  result_started(ns_y_l && ns_y_r) / correction_applied(corr_l && corr_r)
  was blind to single-channel faults (silent channel never armed pending;
  1-cycle-skewed corr_valid never cleared it -> false miss or dead monitor).
  Now u_dpd_mon_l + u_dpd_mon_r, dpd_deadline_miss = miss_l | miss_r —
  identical under lockstep, independent on divergence.
- Firmware visibility: dpd_deadline_miss was ILA-only. New dpd_miss_sync
  2-FF (sticky level -> plain level CDC) -> dac_ctrl_plane input ->
  STREAM_STATUS[22] (RO, sticky until teardown). Distinguishes DPD timing
  overrun from i2s/FIFO faults folded into stream_fault. spi_regs.svh +
  SPI_BUS.md updated.
- tpdf_dither_gen: initial assert SEED1/SEED2 != 0 + (s==64'h0)?SEED:s
  recovery per lane (xorshift64 absorbing-0 lockup via SEU/param override).
- Confirmed no-change: same-cycle sample_advance && correction_applied
  boundary (matches noise_shaper_ef3 Stage-A semantics), dpd_lag_rom 39
  terms/lag<=5/cal range 64..102, TPDF zero-mean + xs64 period/seeds.
Verified: review7_gate_v1 27/27 PASS, 0 FAIL (Xilinx/logs/review7_gate_v1).

## cont — REVIEW-8: bench SEND deadlock + synth stub-collision guard (2026-11-23)
- 1.1 MMCM/ff_clk: insertion-delay concern ALREADY resolved post-route —
  post_route_timing_summary cell_clk->ff_clk: setup 7.56–11.19 ns, hold
  3.47–5.65 ns over 128 endpoints (the documented 90deg CLKOUT1_PHASE fix
  holds). MMCME4_ADV conversion declined: zero measured benefit, would
  invalidate all timing data. Re-verify on next route (report predates R5).
- 1.2 bench deadlock (REAL, self-reinforcing): SEND waited unconditionally
  for ack_sync while ack needed 4 pace_tick pulses; sys_rst_n/dsp_clk loss
  -> stimulus held in reset -> ack never rises -> bench_busy wedges ->
  blocks the stream restart that would resume pace_tick. Fixes:
  * stimulus: ack asserts on req_sync at dsp_clk (4-phase handshake completes
    in ~3 dsp_clk regardless of pace_tick); ack_delay removed.
  * controller: SEND_TIMEOUT param (CLK_HZ/50 = 20 ms prod; TBs pass 256)
    -> fault + IDLE on ack starvation; SELECTING cancel -> IDLE direct
    (applied always 0 there).
- 2.1 sine amplitude confirmed intentional (+/-4 NS code units ~= -18 dBFS,
  matches DC steps); multiplier shrunk to 20x6 (INC<2^20, steps<=19).
- 2.2 button false-path already in XDC; SELECTING->IDLE applied.
- 2.3 run_step4_signoff.tcl does not exist; all live synth scripts already
  exclude dac_ddr4_if.sv stub + use ffve1517-2-i. synth_top.tcl was the one
  unfiltered glob -> added same lsearch exclusion (stub ui_clk=0 would
  constant-fold the boot/coef AXI path if it ever won).
Verified: tb_bench_controller 318 checks (incl. new SEND-timeout test),
tb_bench_stimulus 346 checks.
review8_gate_v1: 27/27 PASS, 0 FAIL (Xilinx/logs/review8_gate_v1).

## 2026-11-23 post-synth harvest + CDC constraint repair (post-R8 synth)
Fresh synth on post-R8 RTL (build/5m/post_synth.dcp). Findings + fixes:

- DPIP/DPOP DRC: all 36 hits are MIG MicroBlaze waivers from the DDR4 IP's own
  XDC — zero on our RTL.
- Utilization: URAM 80/128 (62.5%) confirms dual-bank mode live (IREG_PRE_B=FALSE,
  OREG_B=TRUE verified in dcp); DSP 537/1968; LUT ~14%; BRAM36 349.
- Inference checks: tag_pipe_0 = FDCE (KEEP/shreg_extract held); MAC DSPs
  AREG=2 ADREG=1 MREG=1 PREG=1 (shift packing works); adder-tree acc10 (Tier-1)
  CREG=0 exactly as review-6 predicted — mux pre-register question now
  evidence-backed, deferred to P&R pressure decision.
- Timing violations found were CONSTRAINT DRIFT, not logic bugs — XDC
  exception scopes went stale as R4-R8 RTL added/renamed registers:
  * staging->cell_cap exception renamed to cell_shadow (shadow stage added in
    ac718bb; 128 uncovered endpoints, WHS -5.615 report noise — path was
    always functionally safe via the 8-cell_clk stable window).
  * dsp_rst_fir_* CLR pins escaped *dsp_rst_lvl1/tree* patterns (FIR reset
    tree added post-R4) -> patterns widened to *dsp_rst*lvl1/tree*.
  * voicing_sh_* exception scoped -to pend_* but want_swap reads sh_filter_id
    combinationally into FSM/did_fade cones -> -to [get_clocks dsp_clk].
  * load_err exception missed third consumer loader_err_lvl (subsys level).
  * first-stage sync FPs added: audio_ready/dpd_miss (dsp->200m),
    clk_lock/stream_busy dsync (data lands on /S pin -> pin-name filter).
- REAL RTL fix: test_mode_active OR'd raw clk_200m signals (bench_busy +
  cell_test_cfg[*][7]) into u_automute's dsp_clk FSM/sync-reset cone —
  unsynchronized crossing. Now each source gets a 2-FF ASYNC_REG chain before
  the OR (matches the sys_ready_relay "no comb-before-sync" convention).
  bench_busy->automute showed 33 uncovered endpoints at -1.678 WNS.
- dsp_clk intra-domain 118K hold-fails at synth = normal pre-route noise
  (old post-route WHS +0.007 — router/phys_opt fixes holds). Not a regression.
- async_default -1.305 = MIG-internal rst_input_async (IP-side, not ours).
- Verified on dcp: all new exceptions resolve objects + cover the violations;
  remaining clk_200m->dsp_clk fails are bench paths that the new RTL sync
  cuts (needs re-synth to confirm).

## 2026-11-23 post-synth VERIFY: CDC repair confirmed clean (synth_postr8_v2)
Re-synth on 61f14bc (XDC scope fixes + test_active 2-FF syncs):

- ALL inter-clock setup groups now CLEAN: dsp_clk->cell_clk +3.261 (was
  -5.615 hold/128ep), clk_200m->dsp_clk +3.304 (was -1.678/38ep),
  dsp_clk->clk_200m +4.623 (was -0.452/2ep), mmcm_clkout0->dsp_clk +2.533
  (was -1.006/1ep). bench_ctrl->u_automute paths gone — the dsync chain
  cut them as designed.
- Overall WNS -1.678 -> -0.476. Remaining negatives are non-actionable:
  mmcm_clkout0 intra -0.476/17ep = MIG-internal axi_dwc->bid_fifo (IP
  territory); cf_sck_ext->clk_200m hold -2.543/6ep = cf_dq input holds,
  pre-route noise (was +3.211 clean post-route); dsp_clk intra 118K hold
  = pre-route noise (was +0.007 post-route).
- Net: all constraint drift repaired, zero logic-level CDC crossings left
  unsynchronized or unconstrained.

## 2026-11-24 noise floor: D1 measured end-to-end + D2 re-run (post-LMK00304)
First direct measurement of the RTL digital noise floor (N1 spec >-120 dB0)
plus clock-domain re-analysis. Net: consolidated estimate ~2.4 uV XLR ~ -128
dB0, ~8 dB under spec. No defects found; one TB artifact explained.

- **D1 waterfall** (new tb_noise_waterfall.sv + utils/noise_waterfall.py,
  131k-word captures, -60 dBFS coherent tone AND +SILENCE, 6 Vrms unity):
  P1-P4 clean at -157/-157/-193/-157 dBFS (SNR 82.7 dB consistent, no
  truncation growth through interp->vox->hb3->paced).
- **P5 dem_cmd** showed -128.6 dBFS with a 20-200 Hz wander. Long root-cause
  hunt resolved it WITHOUT finding a bug: replaying ns_ef3_gen on the EF3's
  own captured (u_off_r, dith_a) register streams reproduces the pedestal
  exactly (5.31e-11 in-band, both) — same dynamical system. The wander is a
  post-reset attractor basin, signal-dependent (absent at u=0), decaying
  over ~21-43 ms; model ran 786k continued samples, never returns. Settled
  orbit floor -136.3 dBFS, no spur >-149.7, median bin -174.
- **Silence**: RTL dem_cmd -147.2 dBFS == model u=0 prediction to 0.1 dB
  (codes 29-35, clean quarters). L1: idle ~11 dB quieter than the tone
  orbit (limit cycles need signal) — favorable direction.
- Forensics notes: bit-level model-vs-RTL mismatch (~46% +/-1 at tone) is
  chaotic error-feedback divergence, statistically identical. EF3 golden
  T1-T3 passes only WITH ns_ef3_golden.mem in the sim dir (missing file
  loaded X -> vacuous T2 "pass" + poisoned T3 — earlier "T3 fail" was that
  artifact). dither_l is signed[42:0] -> decode hex with v-2^43 (wrong
  widths produce fake asymmetric dither + false pedestal).
- **P6 artifact explained**: nw_pop has 166,749 frames vs 131,072 dem_valids
  — TB cell_clk runs 62.5 MHz (CLK_PERIOD*40/7 from tb_e2e_sine) so
  pace_tick=7.8125 MHz outdrains the 6.144 MHz fill -> ~21% stall frames,
  cell_alive watchdog drops, cascode legitimately zeroes (33561 stalls,
  deterministic, identical both runs). Real hw cell_clk=49.152 MHz,
  fill/drain XO-locked -> no underrun. Analyzer now reports stalls and
  checks dedup'd nonzero pops as an in-order subsequence of 6*dem_out.
- **D2**: pn_n2b.py TREE_FS still carried the removed LMK00304 (51 fs) —
  corrected to two LMK1C1108 levels (28 fs). Common width-jitter 85 fs ->
  93.9 nV; per-FF 0.6 ps -> ~139 nV ~1.20 uV XLR vs 1.9 uV gate.
  cell_clk->ff_clk on Nov-22 route: 128/128 endpoints, WNS 7.56/WHS 5.65.
  Flagged allocation inconsistency: pn_n2b self-gate 100 nV vs the 150 nV
  line in flicker_n6/iv_n5 — reconcile when the bench number lands.
- **Open**: per-FF additive jitter still the #1 bench number (<=0.8 ps
  required, 0.6 comfortable). pnr_postr8 died in physopt — re-verify
  cell_clk->ff_clk on the next completed route (todo #12).
- Commits: 3ee7ef3 (D1 waterfall+analyzer), 032be53 (D2 + consolidated),
  plus this doc update.

## 2026-11-24 todo #14 review: IV/V stages — "why no MOSFETs?" — closed, no action
Device audit: MOSFETs ARE used where their physics wins (M5/M6 Si1555DL
cascodes — high-Z gate, Vgs exploited by the casb2 servo; Mpad — kills the
65 nV base shot line). The IV/V path itself is a pure op-amp TIA
(OPA1612+BUF634A, Rf 270/Cf 1.3n, no discrete V-stage — superseded §5/§6),
so there is no position for a discrete MOSFET; the only device-type choice
is the amp input pair: BJT-input OPA1612 (1.1 nV) over FET (OPA1656 4.5 nV)
because e_n dominates at the summing node. FET-input IS used where i_n
dominates (casb2 servo OPA1656, 1M sense). BJTs remain in cells/tails/refs
because matched-NPN arrays (DMMT5551 <1 mV, THAT300) beat MOSFET Vth
matching by 10-50x, and the V_eb compensation scheme needs junction physics.

## 2026-11-24 todo #15 schematic network-overlap review: TWO REAL MERGES FOUND + FIXED
New tool utils/sch_netscan.py (sexp union-find, wires+labels per sheet).
Cross-checked every candidate against the kicad-cli netlist (ground truth).
KiCad semantics verified empirically: wire<->wire joins at shared endpoints
or junction dots only; a wire ENDPOINT on another wire's interior does NOT
connect, but a LABEL anchored mid-wire DOES bind - the classic silent merge.

* BUG 1 (ap.kicad_sch, USB mux, drawn 2026-11-20): U857 TS3USB30E S-pull-down
  R860 at x=195 put its pin-1 stub label USB_MUX_SEL anchored at
  (195.58,33.02) - ON the pin-4 (XMOS_USB_DP) stub. Label bridged DP into
  SEL: netlist had U851.29 (XU316 USB_DP pad!) + U857.4 inside USB_MUX_SEL,
  no XMOS_USB_DP net. XMOS D+ was shorted to the mux select = dead USB.
  FIX: R860 moved x 195->190 (label floats free; G() joins by name anyway).
  Verify: XMOS_USB_DP = {U851.29, U857.4}; SEL = {J855.68, R860.1, U857.1}.
* BUG 2 (acentry.kicad_sch, mains sense): U812/U813 TLV431s placed exactly
  25.4 mm apart => U812.K pin and U813.A pin COINCIDE at (532.13,189.23):
  pin-on-pin short merged LO_N into HVN. LO_N = opto LED cathode -> U812 K
  (the ~90 Vac low-line window switch). Merged => LED cathode hard-tied to
  the aux return = opto flag stuck = wrong 115/230 tap select possible.
  FIX: U813 moved x 545->552. Verify: LO_N = {U812.1, U814.2} separate;
  HVN keeps rectifier/anodes only. Both U812.1 and U814.2 off HVN.
* refs CASB2_M/P merge = INTENTIONAL (bom 9 ruling: one servo feeds both
  Rg6 stoppers; xcheck MERGE table already encodes it). 15 prereg
  candidates = scanner artifacts (sub-grid label offsets), netlist clean.
* 0 floating labels. xcheck PASS, pre-existing annotation warning only.

## 2026-11-24 todo #16 (partial): J92x Phoenix land VERIFIED vs datasheet
Part: MSTB 2,5/x-GF-5,08 horizontal (1776524 4-pos, 1776537 5-pos;
user ruled 2026-11-20).  KiCad stock lands used:
PhoenixContact_MSTB_2,5_{4,5}-GF-5,08_1x0{4,5}_P5.08mm_Horizontal_
ThreadedFlange_MountHole.
Phoenix datasheet/drilling diagram vs land:
  pin 1x1 mm -> drill 1.4 mm (Phoenix spec, exact match)
  pitch 5.08, span a = 15.24 (4pos) / 20.32 (5pos)
  mount holes NPTH 2.4 mm at +/-5.08 outboard of end pins, +2.5 mm
    plug-side offset = Phoenix drilling diagram; fits ISO 1481/7049
    ST 2,2x6,5 self-tappers (0.3 Nm)
  pad 2.08x3.6 oval -> 0.34 mm annular ring (Phoenix-gen land)
Process note for the build doc: Phoenix says flange screws go in
BEFORE wave soldering.  STILL OPEN (bench): window-trip verify.

## 2026-11-24 todo #17: SPI status/error register doc audit — closed (commit 757b6f6)

Verified every SPI read register in `spi_regs.svh` against `dac_ctrl_plane` `reg_read()`
packing and `SPI_BUS.md`: all 18 addresses (0x10-0x22) and all 16 `SPI_ERR_*` reason
codes (0x0-0xF) covered. Four doc bugs fixed:
- `SPI_BUS.md` was missing the entire 0x21 `VOICING_STATUS` row (table jumped
  0x20 -> 0x22). Added: `applied_filter_id[31:16]`, `commit_pending[5]`,
  `swap_busy[4]`, `load_err_seen[3]`, `applied_en[2]`, `fid_is_sentinel[1]`, `sh_en[0]`.
- `MUTE_STATUS[0]`: doc listed `unmute` — RTL hard-0, retired 2026-11-15.
- `FILTER_LIST_STAT[11]`: doc listed `video_mode` — RTL rsvd-0, removed 2026-11-15.
- `spi_regs.svh` header comment said `commit_pending = VOICING_STATUS[8]` — that's
  the `VOICING_CTRL` commit bit; the status bit is [5].

## 2026-11-24 todo #8: coefficient store @ 64-bit DDR4, 8GB -> 4GB reassessed — FITS

- SoM reality (ACKU15S manual + `gen_ddr4_mig.tcl`): 5 x Nanya NT5AD512M16C4-HR
  (1 GB each) on an 80-bit bus; MIG ruled 64-bit non-ECC 2026-11-14 (option a — the
  fifth x16 is the ECC byte, unused since 80-bit non-ECC is unsupported).
  **Usable = 4 GB.**
- Exposed aperture: 30-bit AXI = **1 GB window** — the RTL can never address more
  than 1 GB regardless of physical size, so the 8GB->4GB physical drop is free.
- Need: filter banks are staged on demand via `coef_bank_manager` (only current +
  preload resident, ~tens of MB); even full-library residency is 90 x 4.19 MB =
  377 MB at the 1M-tap release geometry — inside the 1 GB window with 2.7x margin.
  Worst-case 10M taps full residency = 90 x 21 MB = 1.9 GB would fit 4 GB physical
  (but exceeds the 1 GB window — a window/aperture limit, not a capacity limit).
- Verdict: **4 GB is >=4x the exposed window; no functional loss.** The binding
  constraint is the 30-bit aperture, not the DIMM.
- Doc fix: `IMPLEMENTATION_REVIEW.md` L403 still said "physical capacity is 8 GB"
  (ACVU13P-era) — corrected to 4 GB with the ECC-byte note.

## 2026-11-24 todo #7: VAR-SOM-AM62P CPU-die face — CONFIRMED, closed

- AM62Px die is on the module **top/component side** — the face shown in datasheet
  Figure 5 (mechanical drawing, edge fingers at bottom, 4 plated mounting holes at
  the far corners). Source: Variscite VHP-AM62P heat sink kit datasheet —
  "attach the thermal pad on top of the AM62Px processor ... assemble the heat
  sink on top side of the VAR-SOM-AM62P."
- Orientation on the carrier: in a standard SODIMM-200 right-angle socket the
  module lies parallel to the carrier, component side UP (away from carrier) —
  die has free air / heatsink access from above; the plated mounting holes double
  as the heatsink anchors.
- Bonus finding (feeds the #20 host-SoM power/thermal item): the heatsink kit is
  **VHP-AM62P** (datasheet §12.2 still says "PN: TBD"). Kit = heatsink + TG-A6200
  thermal pad precut 20x20 mm x 2 mm (6.0 W/mK) + 4x M2x10 DIN965 screws, torque
  ~0.113 Nm. Variscite caveat: heatsink "mainly used for CPU/GPU intensive
  applications" — our job list (SPI master + 1 I2S lane + Ethernet) is light;
  heatsink likely optional, evaluate at bench.

## 2026-11-24 todo #6: connector X/Y datum register — docs/CONNECTOR_DATUMS.md written

Harvested every J-connector across all sheets (references, values, footprints,
MPNs, descriptions) and wrote a per-connector datum register covering:
- Rear panel (J601/J602 XLR NC3MD-H-B, J852 USB-C, J856 RJ45, J900 DD12-PEM):
  datums = panel cutout centres / shell centrelines on board edge.
- SoM (J1-J4 Samtec ADM6-60): pin A01 + alignment NPTH datum known from the
  Samtec print (footprint done); **X/Y still BLOCKED on Alinx STEP (item #10)**.
- PCIe interboards (J506 x16, J603/J604 x4 <-> Tub-1 J7705/J7703/J7704):
  pin-1 datum, shared datum plane required between the two boards.
- Host SoM socket (J855 TE 1612618-4 SODIMM-200): socket datum + Variscite
  4-hole standoff pattern (62.52 mm span) must register; MAC8 TH-1.6-3.0-M2-B.
- Phoenix harness landings (J854, J910, J92x, J93x): pin-1 datum, land verified
  2026-11-24; plug exits parallel to board -> keep near edges.
- Open items listed: Alinx STEP, Variscite standoff XY, J852/J856 edge offsets,
  J851 proposed MPN.

## 2026-11-24 todo #13: ANALOG VERIFY all-zero cascode -> 0V XLR — DISPROVEN, it's FULL-SCALE

Measured on `bfdac_cosim132` (full P5 plant, all 64 sel sources held constant,
`.meas` over the op-point transient):

| cascode state | diffout (XLR-domain) | out_p / out_m | col_p / col_m |
|---|---|---|---|
| all-zero (all cells -> bus_minus) | **+1.044 V** | -4.42 / +5.65 V | 4.000 / 4.000 V |
| all-ones (all cells -> bus_plus)  | **-0.888 V** | +5.82 / -2.74 V | 3.99 / 4.01 V |
| midscale ~32 (silence, per D1)    | ~0 V | centred | 4.0 V |

- cascode bit = STEERING (cell tail -> bus_plus or bus_minus); there is no
  "cell off" — every tail always feeds one of the two TIA sum nodes. All-zero
  is therefore a full-scale output state (+1.04 V at the XLR-domain node,
  ~+10 V across the TIA outputs, inside amp swing), NOT silence.
- Consequence: any fault path that drives all-zeros to the cascode pins with
  the relay closed = full-scale blip. Coverage check: (a) `staging` resets to
  '0 at sys_rst_n -> all-zero at boot, but relay is open until boot_ok +
  commanded unmute -> hidden; (b) `force_zero` live-mute drives FIR input to 0
  -> dem emits midscale codes (~32) -> ~0 V, correct; (c) `cell_alive` gate
  drops cascode to 0 on pace-underrun frames — a full-scale pulse IF it could
  reach the pins with the relay closed; in hardware the pace FIFO is XO-locked
  (underrun impossible, D1 session finding) and a genuine stream loss fires the
  watchdog -> relay drops anyway. TB stall frames are a clock-ratio artifact.
- The verify item as titled is therefore resolved: expectation was wrong, the
  measured behaviour is understood, and every live-state path that can emit
  all-zeros is already covered by the relay/watchdog. No design change needed.

## 2026-11-24 todo #23 (partial): repository cleanup — superseded part data + strays

Removed (all recoverable from git history):
- `datasheets/try.pdf` — a Wayback Machine bot-block HTML page saved as .pdf
  (627 B of error text, never a real document).
- `datasheets/ACVU13.1.stp` (35 MB) + `ACVU13_BOT.dxf` (1.7 MB) — old
  ACVU13P SoM mechanical data; SoM is now the ACKU15S (per bom, the old
  mapping lives in git history). Largest file in the repo by far.
- `Alinx/ACVU13P*` pin-assignment CSVs (6) — same superseded SoM.
- `datasheets/TI_ISO7741.pdf`, `TI_ISO7710.pdf` — isolators superseded
  2026-10-09 by MAX2244x.
- `datasheets/ADI_ADGM3144.pdf` (13 MB) — MEMS switch rejected 2026-10-07
  (rejection rationale recorded in bom; reopen criteria documented there).

KEPT deliberately: `tb_vu13p_top.sv`/`tb_vu13p_mig.sv` — names are stale but
the TBs were refreshed to drive `acku15s_dac_top` and are live in the runner
scripts; `utils/gen_cosim*.py` — one-shot generators tied to logged
experiments (reproduce-path); `Xilinx/scripts/impl_*`/`synth_*` — milestone
run records; `xu316_ds.pdf` — QF60A datasheet used for the pin-map
verification note; `VARiscite-SOM-AM62_Datasheet.pdf` — VAR-SOM family
doc; `analysis_archive/` — intentional archive.

Note: .gitignore already covers all sim droppings (xsim.dir, *.rpt, Xilinx/build
850 MB, logs, ip/**, sim_mig, clockInfo.txt) — `git status` clean, nothing
untracked leaking into the tree.

## 2026-11-24 todo #21: AP<->XMOS audit — HOST_SPI surface drafted + REAL HW GAP FOUND

Netlist audit of the AP<->XMOS link (`/AP/` nets):
- HOST_SPI (SCLK/MOSI/MISO/CS_N on J855.75/70/77/79 -> U851.40/7/47/6) +
  HOST_IRQ_N doorbell (J855.63 -> U851.54) — wires all present.
- USB_ATTACH = ISOUSB211 U852.23 -> U851.33 (X1D16): senses the PANEL-side
  cable, NOT the U857 mux direction — the contract's AP-written ATTACH flag
  is still needed for mux state.
- XMOS_DFU_EN (J855.69, R864 pd) + USB_MUX_SEL (J855.68, R860 pd -> D1
  default) — both AP-driven, as ruled.
- **GAP: XMOS_RST_N = {C861, J851.10, R854, TP857, U851.21, U855.6} — no AP
  path.** A hard-wedged XMOS (SPI+USB dead) is unrecoverable except by mains
  power; AP09_EN is supervisor-driven, not AP-reachable.

FIRMWARE_CONTRACT.md updated:
- §5 HOST_SPI command surface PROPOSED (read set: fw_version/alive_counter/
  state/last_error/mux_seen; write set: heartbeat_kick/soft_reset/enter_dfu
  requiring DFU_EN pin + command; ATTACH flag semantics clarified vs the
  U852 pin-23 attach sense).
- New §7: hard-reset proposal — one AP GPIO joins the open-drain
  XMOS_RST_N wired-AND (no FET, 4.7k pull-up). Candidate free J855 pads:
  **97** (NC in EC config, zero contention — preferred), 62/64 (GPIO1_45/47,
  +1ms holdoff rule), 80 (GPIO1_48). PIN PICK = USER RULING (one wire in
  gen_kicad after ruling).
- Watchdog policy + multi-DFU arbitration ladder written (exclusive
  update-session lock; DFU sequence: DFU_EN -> enter_dfu cmd -> mux flip ->
  attach confirm -> DFU -> restore).

## 2026-11-24 todo #20 (partial): resp_lag capture-offset — VERIFIED already implemented

The isolator-latency fix the bom asked for ("384 kHz wants the resp_lag
capture-offset in i2s_master_ingress on BOTH source paths") is in place:

- `rx_trim_src1`/`rx_trim_src2` = 0x1C [12:8]/[20:16], per-source (XMOS vs AP
  McASP0 paths have different isolator crossing counts), default 5'd8,
  selected by `i2s_src_sel`, readback STREAM_STATUS[15:11].
- `i2s_master_ingress.delay_cycles` = 46/23/11/6 (rate_shift 0-3) + rx_trim
  (0-31) — capture point shifts in dsp_clk units (278/302 MHz => ~3.3-3.6 ns
  granularity, 0-112 ns range). Two MAX22445 crossings at max tPD ≈ 44 ns
  sit well inside the range.
- Trim changes flush + re-arm framing (muted-only per contract).

REMAINING = bench calibration only: measure the real per-path latency at
A5 and set the two trim values. No RTL work needed.

## 2026-11-24 SCOPE RULING (user): mains power supply OUT OF SCOPE for now

User direction: "the real questions are based around the RTL, retiming,
cascode, IV and V outputs, leaving the power supplies perfect models since
these will probably not be the dominant factor."

- Window-trip verify (#16 second half): closed as analytic-only. The sense
  ladder was fully decoded from the netlist: HVP (unfiltered rectified
  mains, no bulk cap) -> R811/R812/R813 (3x330k) -> SENSE -> R814 (12k) ->
  HVN; C811 100nF on SENSE => tau ~0.77 ms << half-line, so trips key on the
  |sine| PEAK. U812 trips when LO_R ~ SENSE > 1.24 V (window bottom);
  U813 trips when HI_R = 0.545*SENSE > 1.24 V and drags LO_R below U812's
  threshold (window top). Thevenin of the ladder at SENSE = 990k into
  12k||22k = 7.76k => SENSE = 7.8 mV/V of HVP peak.
  Resulting nominal window: **~113 Vac rms bottom, ~207 Vac rms top**
  (HVP peaks ~160 V / ~292 V). TLV431A +-1 % Vref moves each edge ~+-2 V.
  Notes: bottom edge gives parallel-select down to ~103 Vac-equivalent
  headroom below the 115 V -10 % corner (margin); the 207 V top edge sits
  essentially ON the 230 V -10 % corner (207 V) - a low-tolerance 230 V
  service selects parallel and over-volts the secondaries by ~10 %. Flag
  for review if universal input matters; bench verify parked with the rest
  of the supply.
- Also de-scoped: Tub-1 ACENTRY+PREREG layout, transformers + SMPS,
  LT3045/3094 thermal checks. All mains-domain VERIFYs parked.

## 2026-11-24 17(i) leftovers launched: cb2m100 + padmis (detached)

bom CASB2/pad rows asked for two variants that were written but never run:
- `126s_cb2m100`: CASB2_P +100 mV (realistic M6p/M6m Vth spread under one
  servoed casb2 node; mid_m unservoed).
- `126s_padmis`: Rpad_m 286->280 R (~+1 mA p/m padding mismatch = Mpad
  Vth spread under one gate node).
Launched via sweep_refs.ps1 -Only (log: sweep_cb2m100.log). Gate-126
recipe: M 16384 / BIN 3 (1.125 kHz), DCOFF 0.5, MIDCODE 32.5, kernel
cosim125c3jw3, baseline = 126s (-1 dBFS): HD2 -128.5 / HD3 -134.6 /
HD4 -132.3 / HD8 -150.9, per-harmonic floor -130.8 dBc.
First launch attempt silently no-oped: -Only arrived as one string
"cb2m100,padmis" and `$Only -contains` produced an empty name list; fixed
by passing the list through -Command.

## 2026-11-25 RTL BUG FOUND + FIXED: rev-path unsigned '0 ternary (persona post-peak tail)

cap_0000_impulse.txt's post-peak tail (±5e10, ~90k outputs, -32 dB
filter-shaped echo, ~775 FS pedestal) root-caused to
polyphase_mac_engine.sv: both preg_rev_out ternaries used unsized '0,
making the conditional unsigned and degrading >>> to logical >>:
- gen_split_lo: rev_en ? dsp_preg_rev + ((dsp_preg_rev_lo+4096)>>>13) : '0
  -> negative rev partials inject +2^35 = +3.44e10
- gen_exp_shift: rev_en ? (dsp_preg_rev+rnd_bias)>>>exp_r : '0
  -> injects +2^(48-exp) on negative partials
Explains everything: fwd untainted (no ternary), leading half clean
(rev contributes exact zeros), standalone probe clean at all depths
(exp=0 -> >>>0 sign-invariant), failure precisely when impulse enters
win_rev[3] (split engine, >>>13). Fix: '0 -> 48'sd0 both branches.
Adder-tree + TB ? : '0 sites are value-selects (no shifts) - benign.

Verification (tb_stereo_probe): post-peak residual 5.3e10 -> 1.1e9
(48x, quant scale); rev[3] fires correctly through mirror transit.
rev[0..2] still empty at run end - stimulus too short for window
transit (need ~16384+ shifts); extended run in flight (sp_run.log).

Also confirmed: sample_accept cannot clobber emit_active (emit drains
2 cycles before input_frame_done enables the next accept - the
emit_active<=0 under sample_accept is unreachable defensive code).
TB pacing bug was wait(state==0) NBA race -> double-nsv -> every other
send dropped (ovf=1, half write count); fixed with sample_accept
handshake in send().

Full verification (extended sp_run, 34,816 sends at strict 1:1
sample_accept pacing): impulse marched win_rev[3->2->1->0] exactly on
schedule (boundary_rev_reg fired at shifts 10240/12288/14336),
rev[0..3] partials all fired in order, s1a IR bit-exact symmetric
(mirror-diff = 0 with +1 phase-emit alignment), final post-peak
residual ~1.1e9 = 1 LSB of the Q1.17 stage-1B ROMs at 2^47 scale
(quantization floor). ovf=1 flag is benign (latches on any nsv pulse
spanning a non-accepting edge; sends:writes = 1:1).

## 2026-11-25 (cont.) PERSONA RUN CONFIRMED CLEAN + validator fixed

Re-ran tb_persona_projection FID 0x0000 impulse after three runner
false starts: (a) PowerShell execution-policy block, (b) a stray '@('
line in run_persona_projection.ps1 making it unparseable (removed),
(c) proj.hex lives in build/voicing_sim4 and must be copied into the
Testbench dir (xsim cwd; -Image path arg got backslash-mangled through
Start-Process -ArgumentList - copied manually instead).

The "tail persisting post-fix" scare was a stale-capture artifact:
the persona sim had never actually re-run since the fix, so
cap_0000_impulse.txt still held pre-fix data until this run.

Post-fix persona result: impulse response BIT-EXACT vs expected
cascade - peak-aligned residual max 2.6e5 vs peak 2.18e12 (~7 orders
down = rounding LSBs), mirror-diff exactly 0, dc_gain 16.0000 FS
(ratio 1.0000), gain delta -0.00 dB at 1k/20k, image floor identical
to expected. validate_persona.py: 6/6 PASS.

validate_persona.py analyze_impulse also fixed: spectral checks were
raw-LSB hanning-window FFT bins vs audit 0 dB (gain +163 dB constant)
plus window leakage inflating image_floor ~13 dB. Now peak-aligns
measured vs expected IR, common span, same FFT, and reports
meas-vs-exp deltas (gain_1k/gain_20k) and meas vs exp image floor.

Instrumented dumps remain wired in tb_persona_projection.sv
(cap_<fid>_s1a/mac/win.txt: s1a stream, per-MAC fwd/rev partials at
snapshot, boundary/boundary_rev regs at shift writes) - useful for
the remaining personas; strip before regressions if file I/O matters.

## 2026-11-29 TUB-1 POWER: selector repaired, +-16.2 V buck pre-reg, transformer bench data

**Mains selector (user ruling "A"):** opto window selector repaired + T903 aux-winding OV
trip added (bom 17p "CURRENT SELECTOR"). Fixes: LM393 pull-ups, comparator polarity (opto ON =
115 V proof), 10 uF average-responding sense, U813 across the opto LED, 85/140 V window,
mains-rated 2512/1206 resistors, hysteresis, one-shot U816 latch (Q/QN = no overlap),
SEL_ARM / SEL_ARM_D timing (renamed from ARM/ARM_D - AP naming clash), SSR LED 10.8 mA,
OV-trip latch, D823 timer reset. Pure hardware; AP readback deferred (user).

**Transformer bench data (user, unloaded, 121.34 V mains):** 2x18 V/1.0 A = 21.59 VAC,
2x9 V/0.6 A = 10.83 VAC, 2x6 V/2.5 A = 7.46 VAC (meter AC filter >20 Hz; the >200 Hz
readings under-read 60 Hz). Rise 1.14-1.18x. At 132 V line: VRAW16 32.7 V, VRAW9 15.9 V,
VRAW6 10.7 V, aux 15.9 V vs 19 V trip (wrong wiring >= 24 V).

**+-16.2 V pre-reg UN-PARKED -> buck (user):** T902 = 2x18 VAC/1.0 A, one coil per rail into
its own bridge (no centre tap); LMR38010FDDAR per rail (negative one floating, output to GND),
400 kHz free-run, 2-stage damped LC, then the unchanged LT3045/LT3094 banks (bom 17q).
Also fixed: VRAW16 bleeder 1k -> 4.99k (was 1.1 W in 0.5 W), raw 100 n 16 V -> 50 V,
LDO EN/UV 130k -> 120k. ERC 0. xcheck FAIL (29) is the separate in-progress IV-sheet
L_iso/R_damp refdes collision (L71/L72/R71-R73 shared by both channels), not PREREG.

**Open:** bench the buck chain; V8P3 winding rating if the 0.6 A 9 V part replaces the RN-10;
MPN review list (TNPW numeric value codes etc.).

- **Bridge diodes (2026-11-29, user ruling): silicon Schottky on all power-rail bridges, no SiC.** ngspice steady-state comparison (per-diode 22 R/100 n snubbers, assumed 100/50 uH leakage): 18 V bridge Si Schottky 26.72 V / 29.9 mV ripple / 28.2 uV 0.3-30 MHz / 0.19 V/us vs SiC IDK20G120C5 26.15 V / 29.9 mV / 28.0 uV / 0.19 V/us; 9 V identical except Vdc 11.79 vs 11.25 V. Buck input ripple (63 mV RMS 0.3-30 MHz) is ~67 dB above any rectifier HF. D7801-D7808 MBR10100 (generic) -> Vishay V10P10-M3/86A (SMPC, custom footprint bfdac:D_Vishay_SMPC_TO-277A_K1A2, pad 1 = K tab, pad 2 = both anode leads); 6/9 V stay STPS10L60D, sense bridges stay S1J-13-F, R7902 stays 4.7 R. xcheck PASS, ERC 0/0.
- **2026-11-29 follow-up (user ruling):** 6 VAC (D7701-D7708) and 9 VAC (D7901-D7904) bridges also moved from TO-220 STPS10L60D to V10P10-M3/86A, so all 20 power-bridge legs share one SMD MPN. V10P10 VF 0.51 V typ @5 A vs STPS10L60D ~0.48 V @10 A: 6 V low-line trough loses ~0.1-0.3 V of its ~1.3-1.5 V margin.
- **2026-11-30:** bridge snubber caps (20 x, C7771-74/C7781-84/C7891-98/C7941-44) GRM1885C2A104JA01D (does not exist) -> Murata GRM31C5C2A104JA01L 100 n 5 % C0G 100 V 1206; LMR38010 VIN HF bypass C7811/C7826 split to KEMET C0805F104K1RACAUTO 100 n 10 % X7R 100 V 0805 (open-mode, AEC-Q200).

## 2026-11-30 noise floor re-check after Si1555DL -> Si1553CDL-T1-GE3 (obsolete part)
Model: Si1553CDL_N VDMOS fitted to the Vishay datasheet (Ron 0.325 R, gfs 1.5 S @ 0.7 A -> Kp 1.6,
Ciss/Coss/Crss 38/14/6 pF, Rg 7.2 R, Vto 1.0 V assumed - datasheet gives only 0.6..1.5 V); vendor PSpice model not obtained.
- N7 full-plant .noise (gen_noise100.py, locked plant: PADMOS 1, RG5 100, MIS 0.1 %, DUTY 0.75, EROFF 10 nV; new env CASMOS):
    Si1555DL_N  240.1 nV = 128.29 dB0  (reproduces the 2026-09-29 baseline)
    Si1553CDL_N 240.3 nV = 128.29 dB0  -> PASS (target 245 nV = 128.1 dB0, margin 0.18 dB)
- P6 analytic MOSFET 1/f stack (flicker_n6.py, new env KP): M5 8.1 -> 8.6 nV, MR 9.3 -> 9.8 nV, replica 31.4 -> 35.1 nV
  (lower gm(MR)); P6 total 56.0 -> 58.3 nV; budget stack 241.9 -> 242.5 nV = 128.2 dB0. Adding the M5/MR 1/f lines to
  the SPICE total: ~240.7 nV = 128.27 dB0. Objective still met.
- Loop sims (servo_loop / refs_loop): casb2 4.378 -> 4.309 V, PADB gate 0.664 -> 0.590 V; loop f_c, PM, noise, settling unchanged.

## 2026-11-30 analog power-rail noise, end of LDO chains (FF -> cascode -> I/V)
- Chain (+-16.2 V, feeds V_ROFF/P15A/N15A/VEE15): reservoir ~150 mVpp 120 Hz (calc) -> LMR38010 ~0.3 mVpp 120 Hz
  (assumed ~55 dB line rejection), ~5 mVpp 400 kHz (calc) -> 2x LC: 400 kHz ~3 uVpp (-124 dB) -> 6x LT3045/LT3094 bank:
  ~5 nVpp 120 Hz, ~1 nVpp 400 kHz, own noise 0.14 uVrms (20 Hz-20 kHz) -> POL LT3045/LT3094: own noise 0.35 uVrms
  = 2.45 nV/rtHz band-average (DS 0.8 uVrms 10 Hz-100 kHz, LT3041 spectral shape) - upstream > 80 dB below it.
  V33FF = ADP7158 own noise ~1.34 uVrms 20 Hz-20 kHz (~9.5 nV/rtHz avg, from DS 1.6 / 0.9 uVrms figures).
- gen_noise100 BUG FIXED: FF-rail copier Rn_ff was anchored on a comment absent from cosim93 and its node was only
  referenced inside B-sources (LTspice drops such a node) -> no prior run carried FF-rail noise. Now inserted next to
  Vcb2 with an E-source terminal. New env: RAILEN (per-rail e_n override, + vcc15/vee15 copiers), NSEL (static code), TOP.
- Coupling (1 uV/rtHz per rail, Si1553CDL locked plant; integrated 20 Hz-20 kHz, 28R domain, V/V):
    midcode (idle): vfr .029, vee15 .015, padb .015, vg .004, roff .002, ref .002, ve1 .0018, vb1 .0009, ff .0005, cb2/vcc15 ~0
    static full scale (NSEL 64): ref 3.54, ff .55, ve1 .31, vb1 .16, vfr .049, vee15/padb .043, vg .004, roff .002
- With realised densities: idle 0.17 nV total (negligible vs 240.3 nV); full scale 21 nV static (~15 nV at a 0 dBFS
  sine, 20 nV of it VREF) -> ~240.8 nV, +0.04 dB.
- VREF spec TIGHTENED 55 -> 10 nV/rtHz (user 2026-11-30): at 55 n the multiplicative path adds ~138 nV at 0 dBFS.
  Realised ~5.7 nV/rtHz. Deck default EN["ref"] = 10 n: idle 240.3 nV = 128.29 dB0 (unchanged); static full scale with
  every rail at its spec limit 243.2 nV = 128.18 dB0 -> PASS.
- Open: full-scale figures are a static-code proxy; a transient tone-injection run (gen_cosim79 style) would measure the
  signal-present coupling directly.

### 2026-11-30 — Rail-noise review follow-up: C_SET and V_ROFF bead

- Reviewer comments on the rail-noise report: k is nV rms (20 Hz–20 kHz) out per nV/√Hz in (unit √Hz), not V/V; numbers unchanged.
- FB685/FB785 (V_ROFF bead): BLM18PG601SN1D (does not exist) → BLM18AG601SN1D (500 mA, 0.38 Ω max; ~68 mV at 178 mA, absorbed by R_off trim).
- C_SET on ±15 V POL LDOs (C687/C787 V_ROFF; C763/C773/C783, C963/C973/C983 for U909–U911 per channel): GRM21BR71E475KA73L (4.7 µF/25 V 0805, ~1.5 µF at 15 V) → CL32B106KBJNNNE (Samsung 10 µF/50 V X7R 1210, ~5.5 µF+ assumed effective; Murata GRM31CR71H106KA12L and 1206 10 µF/50 V parts not stocked at DigiKey). The same swap covers all 28 former GRM31CR71H106KA12L positions (LDO bank IN caps + C_SET). Regenerated; xcheck PASS; ERC 0 violations; bom.md table 265 items.
- ADI LTspice model C_SET sweep (16.2 V in, 15 V out, 20 Hz–20 kHz): LT3045 1.5 µF 0.48 µVrms → 5.5 µF 0.33 µVrms; LT3094 0.72 → 0.36 µVrms.
- Full plant (gen_noise100, Si1553CDL_N, PADMOS=1, MIS=0.001, DUTY=0.75), realized rail densities: idle 240.3 nV = 128.29 dB0 both; static full scale 241.3 nV = 128.25 dB0 both. VEE15 term at full scale 0.22 → 0.11 nV; C_SET change is below the deck's 0.1 nV resolution.

## R131b (2026-12-02): predistortion re-identified on the current circuit - D1 passes
- Finding: R131 THD runs with the September (125-plant) LUT/kernel mostly measured
  DPD-plant mismatch, not the analog stage. Static bow on the Si1553CDL plant is
  0.0617 ppm/cell^2 vs 0.0519 in the September table (~20% larger); the residual
  predicts HD2 ~-102 dBc, matching the misleading -100..-106 dBc readings.
- Fix: re-identified the static LUT on the current plant (4 independent chop runs
  54lut{,2,3,4}_t45p131, seeds 44-47; per-chop rms dev 0.55 ppm) -> cosim131lut_inl.npy.
  Memory kernel 125c3jw3 NOT re-identified (still September's).
- Gate 131g (-1 dBFS, bin 11 = 1.03 kHz, M 65536, stream as gate 126/130) scored on
  the first 35631 periods (54% of record; sensing floor -134.2 dBc; run stopped early
  with user approval - remaining data adds only ~1.3 dB floor):
  HD2 -124.7, HD3 -127.4, HD4 -132.3, HD5 -159.7, HD6 -123.8, HD7 -149.5, HD8 -131.4 dBc
  -> all PASS D1 (-115 dBc) by >= 8.8 dB; slimmest margin HD6.
  (Old plant gate 126: HD2 -128.5 HD3 -135.1.)
- Process note: two overlapping drivers launched duplicate copies of gate 131g
  (PIDs 12600/19464); duplicate 19464 killed after data-integrity check, survivor
  12600 later killed after partial-record score sufficed. All PIDs in logs/r131_pids.txt.
- Caveats: partial record; behavioral op-amp model (TI OPA161x+d5 anchor still pending);
  isothermal .temp 45. No bench validation.

## MC131g (2026-12-02): combined-mismatch Monte-Carlo THD — the realistic estimate
- Motivation: every prior THD figure was a point on ONE nominal plant with DPD
  identified on that same plant (circular fit). MC draws a board realization and
  measures calibration-tracking error + mismatch folding with the nominal-DPD
  stimulus = the split-plant condition.
- gen_rtl_variants.py mc-mode (SEED env): Rt 0.1%, QS ia/ib area com2%+dev2%
  (Is+Cjc together), Q4 area 2%, Rdrv 0.5%, Rr replica 0.1%, Vcb2m +=N(0,50mV),
  Rpad N(0,2R), R_f/R_off 0.1% (R_off normalized to shipped 124.75 first).
  Draws logged per-deck (*.draws.txt + header comment).
- 12 seeds + 131gb nominal baseline, 131g stream (re-identified LUT, -1 dBFS,
  1.03125 kHz) clipped M 8192 / BIN 1.375, ~26 min/run, 3 concurrent.
- Baseline check: 131gb HD2 -122.3 / HD6 -123.6 vs full-record 131g -124.7/-123.8
  -> M8192 clip costs ~1-2 dB, shape preserved.
- Worst-harmonic per draw (sorted): -108.3, -111.1, -114.7, -115.3, -115.3,
  -115.5, -115.9, -116.1, -117.4, -119.2, -121.4, -124.2
  median ~-115.7 dBc; vs -115 D1 gate: 8/12 pass, 4/12 fail (mc01,05,07,11).
- HD2 dominates: 10/12 runs' worst harmonic is HD2 (nominal's was HD6) —
  mismatch-driven even-order, as predicted pre-silicon.
- Vcb2m (p/m cascode Vth offset) is a visible tail driver: the three worst
  HD2 draws (mc05 -72mV -> -108.3, mc01 -91mV -> -111.1, mc07 -65mV -> -116.1)
  sit at the large-negative end; mc04 (+11mV) had the best HD2 (-138.9).
- Realistic read: worst-harmonic THD ~-108..-124 dBc across boards, centered
  ~-116 — right at the -115 gate, ~8 dB worse than the nominal point estimate.
  Levers if needed: Vcb2 p/m matching (or a trim), Rpad matching, DPD
  calibration-on-board (the LUT re-identification gain was ~20 dB on nominal).
- Caveats: 12 seeds (p90 is thin); sigmas are documented assumptions;
  behavioral op-amp; isothermal 45; jitter-free clocks; LUT only (kernel still
  September's). Tools: utils/run_mc131g.ps1, rtz_fft39 M8192 BIN1.375.

## TI anchor + self-cal + jitter sweep (2026-12-03) — the honest THD estimate
- TI OPA161x swap (patch_opa_ti.py): XA_ = TI subckt (OPA161x.LIB) replacing
  the behavioral ilim*tanh gain stage; ideal E_b buffer retained. Chops and
  gates solve ~5x faster than behavioral on these decks; OP needs pseudo-tran.
- STALE CAL: behavioral-LUT stimulus on TI plant (131gt) -> HD2 -94.0 dBc
  (vs -122.3 behavioral plant). The TI input pair's static bow differs
  (a2 0.037 vs 0.062 ppm/cell^2 from re-identified chops, per-chop dev 1.00 ppm).
- FRESH CAL: LUT re-identified ON the TI plant (4 chops 54lut*_t45p131t ->
  cosim131lutTI_inl.npy), gate 131gsct -> HD2 -107.7, HD3 -115.7, HD6 -116.0,
  HD4 -118.5. Recovers +13.7 dB but stalls ~14 dB short of the behavioral
  self-cal -122.3 and ~7 dB below the -115 gate.
  => On the most silicon-faithful model, achievable worst-harmonic THD ~-108
  dBc. NOT a noise-floor finding (240 nV stack untouched).
- JITTER sweep (131gj06/08/10, per-cell FF edge jitter sigma 0.6/0.8/1.0 ps,
  seed-74 draws scaled): HD2 -115.0/-114.5/-114.8 — sigma-INDEPENDENT ~-115
  floor, likely per-cell-gate-train structural artifact not jitter physics.
  131gj00 (sigma=0, same structure) launched as the control.
- Levers if -115 must hold on real silicon: memory-kernel re-identification
  (still September's, never re-ID'd), LUT basis expansion, more cell
  degeneration / different bias, op-amp swap, or re-rate the THD spec.
- KERNEL-TI (utils/run_kernel_ti.ps1, DONE 12-03 20:35): memory-kernel
    re-ID on the TI OPA161x plant per R114 protocol. Records tia..tif
    (BINs 37/37/17/11/5/27, seeds 311-316, static cosim131lutTI stimulus)
    + tit two-tone 51/53 (seed 317, 125c3jw3 stimulus); TI swap in place
    so VREC=ti discovery works. Fit volterra_id2 NUALL CUBIC RIDGE 1e8 ->
    cosimtic3j: hold-outs <=0.3 dB all six single-tone records, tit resid
    7.68 of 7.82 uV; inject_scan STATFIT=3 -> cosimtic3jw3. Gate 131gkt
    (TI LUT + TI kernel, M 8192): HD2 -113.7, HD3 -118.8, HD4 -122.8, HD5
    -129.3, HD6 -117.6, HD7 -142.7, HD8 -125.5 dBc. vs 131gsct (LUT only)
    HD2 -107.7: kernel buys +6.0 dB -> CONFIRMS dynamic/quadrature HD2 was
    real. Worst harmonic -113.7: ~1.3 dB under the -115 gate (vs -107.7).
    Residual likely TI-model pessimism or beyond-kernel plant term;
    bench decides. 131gj00 sigma=0 control: HD2 -114.7 == the j-deck
    floor -> CONFIRMED the flat ~-115 in 131gj06/08/10 is per-cell PWL
    edge quantization, not jitter physics; per-cell FF jitter THD
    contribution unmeasurable at this deck sensitivity.
- TB lock fix (tb_noise_waterfall): CELL_CLK_PERIOD now derived from the
    TB's own sample cadence ((SAMPLE_GAP+1)/1024*CLK_PERIOD = 49.148 MHz)
    so pace drain == volumed fill exactly. Locked rerun: 1 stall /
    131,125 frames (was 33,561). New realization settled quiet: P5
    quarter floors -145.9/-146.4/-147.3/-148.1 dBFS, zero 20-200 Hz
    (within documented orbit spread; -136.3 stays budgeted).
- TI-NOISE + THD+N (patch_noise_ti.py, 12-03): .noise decks n131_s{16,32,48,64}
    rebuilt identical env (PADMOS 1, MIS 0.1%, DUTY 0.75, EROFF 10nV) then
    TI-patched: flat e_n/i_n copier sources REMOVED (68.87R = 1.06nV/rtHz,
    1.63pA/rtHz) -> OPA161x real en/in + 1/f. s32t DONE 21:14: midcode
    integrated 206.9 nV vs behavioral 202.5 -> +2% (copier model was already
    right; flicker+loop delta small). s16/48/64 OP-fallback slow (level-2
    source stepping), pending. THD+N composite (131gkt harmonic sum -110.8
    dB0 + 206.9nV=-129.6dB0): -110.8 dB0 = 0.00029% -- DISTORTION-limited
    (noise 19 dB below). dCS Rossini APEX Stereophile-measured 0.00026%
    (-111.7dB @0dBFS) -> same class. Caveat: .noise is DC-OP small-signal,
    signal-modulated noise unmodeled; tran has no device noise so THD+N is
    a composite not a single sim.
    DONE ~22:00 all four: TI nV 207.8/206.9/207.7/210.3 vs behavioral
    203.4/202.5/203.3/205.9 -> uniform +2.2% every OP, same NSEL-64 rise.
    Composite unchanged: -110.8 dB0.
- IV-TOPOLOGY A/B (131gtrf / 131gtc10, 12-04): same TI plant + same 131gk
    stream, I/V perturbed two ways. R_f 270->150 (halved summing-node
    impedance): worst -115.3 (HD2 -115.3). E_b gain 1->10 (+20 dB loop
    gain, ideal composite): worst -115.2 (HD2 -115.2). Both buy only
    ~1.5 dB vs 131gkt -113.7 and CONVERGE on the same ~-115.2 floor ->
    residual HD2 is generated UPSTREAM of the I/V (cell/cascode/bus);
    the OPA1612+BUF634A TIA is NOT the binding constraint. Summing-node
    overdrive mechanism largely exonerated (x10 loop gain would have
    crushed it). Remaining levers: closed-loop/adaptive cal (works on
    total residue), cell-side analog (degeneration/tail), bench.
- KERNEL EXPANSION (12-03, for the record): volterra_id2 QL/CL/DL env'd;
    QL15/CL4=169 terms explains ~35% of tit two-tone resid (was ~2%),
    plateau at QL20; gate 131gk2t worst -114.5 (HD2 -115.1) vs -113.7 ->
    only +0.8dB worst, harmonic sum WORSE (-109.3 vs -110.8). Residual
    ~65% is non-Volterra structure. HW note: dpd_lag_rom.svh has 39
    slots/3-bit lags (max 6); hist supports lag 16; correction is diffuse
    (lag<=5 holds 48% of kernel power).

## Closed-loop calibration pass — 131gk3t (ceiling found)

Built the sim analogue of production adaptive cal: `dpd_errpass.py` extracts a gate record's in-band residual (poly+harmonics LS, LP'd, gain-normalized to code units); `dpd_volt ERRF=<tag>` subtracts it from the EF3 target **pre-shaper** so the anti-error carries full noise shaping. 131gk2t in-band error: 4.84e-4 codes rms.

**Result: worst harmonic -114.4 dBc vs -114.5 open-loop** — 0.1 dB. Injection verified working (HD5->-129, code-domain anti-HD2 at -91.5), but the plant regenerates error at ~-115 from the modified trajectory: **state-dependent, not correctable via code domain**.

### THD ceiling summary (TI plant, -1 dBFS, 1.03 kHz, M8192 gate)
| Mechanism | Worst |
|---|---|
| static LUT only (131gsct) | -107.7 |
| +39-term kernel (131gkt) | -113.7 |
| +169-term kernel (131gk2t) | -114.5 |
| I/V R_f 150 / +20dB loop gain | -115.3 / -115.2 |
| +closed-loop resid feedback (131gk3t) | **-114.4** |

-> **~-115 dBc is a cell-side, input-invariant sim floor.** THD+N ~= -110.8 dB0 = 0.00029% (dCS-class). Further margin requires cell-side analog (degeneration/tail/cascode) or bench evidence that the TI macromodel is itself the floor.

## Cell-probe campaign — mechanism localization for the -115 dBc floor (FROZEN)

Perturbation A/B series on the `131gk2t` deck (169-term kernel calibrated, worst -114.5 baseline), same code stream:

| Probe | Perturbation | Worst | Verdict |
|---|---|---|---|
| 131gpclin | flat Cgd (16.5p) | -114.5 | cascode Cgd nonlinearity EXONERATED |
| 131gpcjo0 | Cjo->0.1p | -115.0 | junction cap EXONERATED |
| 131gpdeg | +10R Re x128 steering devs | -114.5 | steering-pair curvature EXONERATED |
| 131gptl2 | Q4 tails -> ideal sinks | -107.0 | TAIL/c_s node IN SIGNAL PATH (8dB move) |
| 131gptail | Vref/Rt degeneration up | broke OP | invalid (saturated Q4) |
| 131gptlI | ideal sink, wrong polarity | -54 | invalid (probe bug) |
| 131gppad | Rpad 286->72 | OP shifted 4x | invalid probe; pad path sets bus OP |
| 131gpcs | c_s clamp: caps IC / Vsrc | convergence/rail | invalid x3 (node is OP-critical) |

Findings: every perturbation touching the tail/c_s region either moved HD2 >=8dB or broke the operating point; nothing else did. Idealizing the tail made HD2 *worse* (-107) — the real Q4's finite nonlinear impedance acts as an accidental partial corrector. The residual generator sits at the steering-pair/common-node interface; a real fix needs an active c_s clamp (emitter-follower/regulated tail), which is a topology change.

DECISION (user): park this architecture at its calibrated, documented numbers and run an exploratory pass on alternate cell architectures (switched-resistor hybrid, dCS-class). Current arch remains the live fallback. See docs/ARCH_BASELINE_131g.md.

## 2026-12-16 — Class-A CCS added + schematic synced to BUF634AIDRBR (xcheck PASS)

Rev B analog verification closed, then per-user-ruling the I/V was biased into class A
(design intent; class-AB measured distortion was already below the -225 dBc floor).
45.2 mA cascode sinks (BCP56-16 pair + 100R stoppers + 39.2R R_e, per IV_P/M leg) pull to
N15A; shared LM4040-2.5/-5.0 refs fed P15A->N15A (zero AGND return); Stage-2 24.8 mA
sinks on OUT_P/M are DNP footprints (71.5R).

Sims on the bias'd deck (ivtran.inc / CLASSA_CCS): .ac S1 43.65 MHz / +74.9 deg /
+24.6 dB (-0.6 deg vs baseline), S2 unchanged; .noise 1.7461 uVrms bit-identical;
.tran I(V_is1p/m) = +10.6..+80.0 mA strictly unilateral (never crosses 0);
P15A 2f rail ripple 9.46 -> 2.12 mA (4.5x, P/M cancellation); .four HD2 -245.6 / HD3 -226.0 dBc.

Schematic (gen_kicad -> iv.kicad_sch/iv_r.kicad_sch): BUF634AIDDAR -> **BUF634AIDRBR**
(new bfdac:TI_BUF634A_DRB_VSON-8_3x3mm_P0.65mm_EP1.5x1.75mm footprint, EP=N15A, 2x2 0.2 mm
vias; user ruling - 0.86 W S1 needs the pad). OPA1612AIDRGR DRG confirmed already locked.
CCS parts placed: Q230-233/Q242-245 (BCP56), R230-252, D230/D231 (LM4040), C230-233;
DNP flag on all Stage-2 sink parts. bom.md + layout-notes.md synced.

Pipeline: bfdac_revb_ac.cir gained the CCS as real Q/V/R/C elements (canonical deck);
ref_netlist RULES extended; kicad_xcheck pin_order extended for V/D elements.
**xcheck: 802 endpoints/channel in 313 nets, RESULT: PASS** (was 738/293 pre-CCS).

Part locks (user): BCP56-16,115; TNPW0603100RFEEA 100R; RQ73C2A39R2BTD 39.2R;
RQ73C1J71R5BTD 71.5R; LM4040AIM3-2.5/-5.0 (0.1%) for V_B_BOT/V_B_CAS. REF7025QFKHT
evaluated and struck (series ref needs V_B_CAS feed, $15 buys nothing - Vbe dominates).
BUF634AIDRBR stock flagged thin at DigiKey/Mouser - TI.com direct.

REF7050 chain STRUCK same pass: netlist audit showed REF5/REF5F had zero consumers
post-rescell - U901 + R901/C901/C902/C903 + R902/C904 + U902 OPA1656 + TP970/971
all removed from refs sheets and bom; REF5/REF5F out of SHARED_NETS. xcheck re-PASS.

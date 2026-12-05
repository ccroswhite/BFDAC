# BFDAC Noise Budget & Verification Plan

Consolidates the noise spec, the per-domain allocation, the measured/simulated
line items (with provenance), and the bench isolation ladder. Two reference
domains appear throughout — keep them straight:

- **XLR domain** — re 6.0 Vrms differential full-scale at the connector.
  Spec dBFS numbers and the senior bench plan live here.
- **Internal domain** — re 0.62 Vrms differential fund at −1 dBFS (the
  I/V-node signal level). The `noise_n1.py` / SPICE `.noise` nV stack lives
  here. Internal→XLR gain ≈ 8.6×; 245 nV internal ≈ 2.1 µV at the jack.

## 1. Spec (docs/SYSTEM_ARCHITECTURE.md §N/D/L)

| ID | Requirement | Equivalent |
|----|-------------|------------|
| N1 | ≥120 dB0 noise rejection | ≤6.0 µVrms integrated 20 Hz–20 kHz at 6 Vrms (42.4 nV/√Hz spot) |
| D2 | No spur above −120 dB0 — idle, element-selection, clock, supply products | spur hunt, not just integrated noise |
| L1 | Noise floor changes ≤1 dB from −60 dBFS to digital silence | needs idle/silence records |

Internal design target is tighter than spec: **245 nV internal = 128.1 dB0**
(≈2.1 µV XLR ≈ −129 dBFS), ~9 dB over N1.

## 2. Per-domain gate budget (ship gate: −123.3 dBFS / 4.1 µV XLR)

Corrected for the Round-30 retimer (SN74LVC1G74, not MC100EP52 — the LVPECL
part was vetoed for ~140 mW/cell and is the documented fallback only).

| Domain | Tap | Budget (20–20k) | Primary failure modes |
|--------|-----|-----------------|------------------------|
| D1 RTL digital | `paced_l→dem_cmd_l→cascode_l` @49.152 MHz | ≤−138 dBFS (<0.75 µV) | LEVEL≠6V (−9.54 dB!), `cell_shadow` frame slip, HBx2 ZOH, TPDF/EF3 limit cycles |
| D2 clock+retime | CCHD-957→LMK1C1108→LVC1G74 Q/Q̅ | ≤−130 dBFS (<1.9 µV) | `cell_clk→ff_clk` setup/hold, XO/fanout phase noise × ultrasonic SDM power, FF rail noise |
| D3 cascode+RTZ | 64× DMMT5551 diff I_out± | ≤−126 dBFS (<3.0 µV) | tail-source 1/f+thermal, unit-R mismatch folding (DEM/DPD off), RTZ charge-injection asymmetry |
| D4 I/V+diff V | XLR pins | ≤−130 dBFS (~1.4–1.9 µV) | R_f Johnson, I/V op-amp i_n·R_f + e_n noise-gain, rail PSRR |
| **RSS** | XLR | **≤−123.3 dBFS (4.1 µV)** | clears −120 by 3.3 dB |

**Current best estimate** (measured/predicted, not allocations): D1 0.92 µV
settled ⊕ D2 ~1.20 µV @0.6 ps FF ⊕ D3+D4 plant ~1.66–1.83 µV → **RSS ≈ 2.4 µV
≈ −128.0 dBFS (−127.0 dB0)** — ~8 dB under spec, ~2.4 dB under the −123.3
ship gate. Linearity side (post-2026-12-02 campaigns): D1 THD gate on the
re-identified plant passes with ≥8.8 dB margin (worst HD6 −123.8 dBc), and
the summing-junction RTZ residual is ≤3.6 mV at every code in both rate
families (~30 dB under OPA161x slew-onset) — see §3a. The remaining
bench-open numbers that can move this: per-FF additive jitter (D2 — **≤0.68
ps rms** for the 245 nV internal stack, **≤1.1 ps rms** for the 1.9 µV ship
gate) and the A3/A4 cascode+RTZ measured floor (D3).

### D2 pass criteria (split — do not conflate)

- **Common path** (XO + fanout to LMK leaf): integrated broadband jitter
  <150 fs rms. `pn_n2b.py` re-run post-LMK00304-removal: **85 fs width-jitter
  → 93.9 nV** (XO 81 ⊕ tree 28). PASS with margin.
- **Per-FF additive** (each of 128× LVC1G74, independent per cell → enters at
  0.155× common-path sensitivity = 171 nV/ps): **≤0.68 ps rms** holds the
  ratified 150 nV jitter line (`flicker_n6`/`iv_n5` stack) — 0.6 ps → 139 nV
  PASS, 0.8 ps → 166 nV exceeds it. bom item 213's "0.8 required" was derived
  against a looser criterion; the 0.6 ps "comfortable" figure stands.
  (`pn_n2b` self-gate corrected 100→150 nV 2026-11-24.) Still **the #1
  unmeasured number in the budget; bench-verify gate**. At 0.6 ps the D2
  total is ≈1.20 µV XLR vs the 1.9 µV gate; the constraint binds the 245 nV
  internal stack, not the domain gate.

## 3. Measured/simulated line items (provenance)

| Line item | Value | Source of truth |
|-----------|-------|-----------------|
| Code-domain quant+dither floor | 26 nV analytic; `noise_n1.py` measures in-band SNR at −1/−60 dBFS, multi-seed. Silence: constant midscale at ±0.5-LSB dither; **−147.2 dBFS at the RTL's ±1-LSB TPDF** (model, real captured dither) | `utils/noise_n1.py` + `ns_ef3_gen.py` (integer-exact vs `noise_shaper_ef3.sv`) |
| Full-plant `.noise` (28R domain) | plant+I/V+rails 193–213 nV; ⊕jitter 150 ⊕quant 26 = **246–261 nV = 128.1–127.6 dB0** | `utils/gen_noise100.py` (docs/schematic.html noise row) |
| Biggest plant lines | tails 144 static-ON (~125–130 at RTZ duty), OPA e_n 73, R_off 67, Qpad base shot 65 (→0 w/ MOSFET pad), THAT tails 55, steering 45, R_f 45, Rpad 43, Rg5 27 (→3 at 10 Ω) | same `.noise` gate |
| Clock tree common jitter | ≈87 fs (√(82²+20²+20²)) | bom.md §1.1 (post-LMK00304 removal) |
| Jitter→noise sensitivity | 171 nV/ps per-FF (0.155× common); RTZ formula → ~−130 dBFS @150 fs common (dump-rest; **~−136 dBFS w/ split-midscale rest** — §3a note) | bom.md gate 98; RTZ SNR_j ≈ −20log(√2πf_RTZ·σ·√(2·20k/f_RTZ)) |
| NS in-band SNDR | 136.0 dB (EF3, verified integer-exact) | `noise_shaper_ef3` + `ns_ef3_gen.py`, Round-30 entry progress.md |
| RTL D1 waterfall | P1–P4 −157/−157/−193/−157 dBFS; P5 dem_cmd **−136.3 settled** (−128.6 during post-reset wander); P6 popcount == 6·dem_cmd frame-exact | `tb_noise_waterfall` + `utils/noise_waterfall.py`, 131k-word capture @ −60 dBFS |
| HB3 chain SNDR | 163.7 dB (e2e, bit-identical across REVIEW-10/11) | `tb_e2e_sine` + `e2e_final_fft.py` |
| LDO cascade | TPS7A4501→LT3041 analytical stack | `utils/ldo_cascade_noise.py` + docs/LDO_CASCADE_NOISE.md |
| D2 clock path jitter line | common width-jitter 85 fs (XO 81 ⊕ tree 28) → **93.9 nV**; per-FF 0.6 ps → 102.5 nV → total ≈139 nV ≈ **1.20 µV XLR** vs 1.9 µV gate; 0.8 ps → 166 nV ≈ 1.42 µV | `utils/pn_n2b.py` (tree corrected post-LMK00304 removal 2026-09-28), N2 cosim sensitivity 1.1 µV/ps, FF ratio 0.155 (`jitter_n2c.py` gate 98) |
| D2 `cell_clk→ff_clk` timing | 128/128 endpoints met, WNS 7.56 / WHS 5.65 ns | `build/5m/post_route_timing_summary.rpt` (Nov-22 baseline; pnr_postr8 died in physopt — re-verify next route) |

### 3a. Cosim campaign results (2026-11-30 → 12-02; bfdac_cosim112_pi = d5 π-filter plant)

All transient cosim figures measured at **`col_p`** (the summing junction —
the node the OPA161x input-pair overdrive mechanism senses). `diffout` is
loop-bandwidth-filtered and cannot separate RTZ encodings; earlier
diffout-domain readings are superseded (`docs/RTZ_VRES_SWEEP.md` §7).

| Item | Result | Source |
|------|--------|--------|
| **RTZ OFF-window residual V_res(k)** | rest mode: **≤2.43 mV** (48k fam), **≤3.59 mV** (44.1k fam) across k=7–62; floor ~1.6–2.3 mV at k≈32 — vs ~107 mV input-pair slew-onset → **~30 dB margin at all codes** | `vres_vramp{,44}_rest.csv`, `utils/rtz_vres.py` |
| Rest vs dump-rest at midscale | 3.2 vs 6.3 mV (**~2×**, not 10×) — residual is **switch-edge charge-injection dominated** (~64 transitions/frame either encoding), not DC-cell-count dominated; rest removes the DC term, edge floor remains | `vres_silrest44` vs `vres_silctl44` |
| Per-frame parity equalization | even/odd split ≤0.09 mV — ±(τ_off−τ_on)/6Tc group-gain term self-cancels as designed; **no `dpd_engine` coefficient change needed** | same |
| Cross-family ratio | 44.1k ≈ 1.4× 48k — settle-limited (44.3 ns window develops more excursion than 40.7 ns), not an encoding failure | same |
| **D1 THD gate, re-identified plant** (r131g, −1 dBFS, 1.03 kHz, partial 54% record, floor −134.2) | HD2 −124.7, HD3 −127.4, HD4 −132.3, HD5 −159.7, **HD6 −123.8** (slimmest), HD7 −149.5, HD8 −131.4 dBc → **all PASS −115 by ≥8.8 dB** | `progress.md` R131b; LUT `cosim131lut_inl.npy` re-identified on Si1553CDL plant (Sept LUT was measuring DPD-plant mismatch, not analog) |
| **Mismatch sensitivity** (126s base, M 16384) | cb2m100 (100% C_cb mismatch): worst HD6 −125.6 ≈ baseline −127.8. padmis: worst **HD2 −123.3** (−5 dB vs base) → **both PASS by ≥8.3 dB** | `sweep_cb2m100.log` 12/1 22:46 |
| **Combined-mismatch Monte-Carlo** (mc131g, 12 draws @ M 8192, split-plant: nominal-DPD stimulus vs randomized plant) | worst-harmonic distribution **−108.3 … −124.2 dBc, median ≈ −115.7**; **8/12 pass −115**, HD2-dominated (10/12 draws) — ~8 dB worse than the nominal point figure. This is the **shared-golden-LUT, uncalibrated** bound: one fixed DPD table yields ~67% at −115 through random p/m asymmetry `dem_sort` cannot see. Production intent is **per-unit calibration** (`cal_coef_store` 2×512×24 banks, per-board/per-channel flash datasets, SYSTEM_ARCHITECTURE) — per-board cal (even a single k2/order-2 trim) pulls the 4 HD2 outliers back toward the r131g floor | `logs/mc131g.log`, `*.draws.txt`; `gen_rtl_variants.py` mc |
| **TI OPA161x anchor** (real input pair vs behavioral `tanh`, same plant/stimulus, `patch_opa_ti.py`) | stale-cal HD2 **−94.0** → fresh TI-plant LUT **−107.7** → **+ memory kernel `cosimtic3jw3` (re-ID'd on TI plant, 7 records, hold-outs ≤0.3 dB): gate `131gkt` HD2 −113.7, HD3 −118.8, HD6 −117.6 → worst −113.7, ~1.3 dB under gate**. TI static bow differs (a2 0.037 vs 0.062 ppm/cell²). **BUF634A-in-loop checked**: `patch_opa_ti` keeps the ideal `E_b` buffer between OPA161x `int` and `R_f` — op-amp output pin is unloaded, so the floor is NOT output-stage soft-knee. The kernel's +6.0 dB HD2 recovery confirms a real dynamic/quadrature component; the residual ~1 dB shortfall is either TI-model pessimism or a plant term the 39-term kernel can't reach (bench decides) | `logs/ti_selfcal.log`, `logs/kernel_ti.log`, `bfdac_cosim131gkt` |
| **I/V topology A/B** (same TI plant + 131gk stream; `131gtrf` R_f 270→150 halved excursion; `131gtc10` E_b ×10 = +20 dB loop gain composite) | worst −115.3 / −115.2 vs −113.7 baseline — **both buy only ~1.5 dB and converge on the same ~−115.2 floor** → residual HD2 is generated upstream of the I/V (cell/cascode/bus). **The OPA1612+BUF634A TIA is NOT the binding constraint; summing-node overdrive mechanism exonerated** — no FDA/composite/discrete front-end redesign would help | `bfdac_cosim131gtrf/gtc10` |
| **cell-probe campaign** (`131gpclin` flat Cgd; `131gpcjo0` Cjo->0; `131gpdeg` +10R steering Re; `131gptl2` ideal tail; `131gpcs` c_s clamps) | worst -114.5 / ideal-tail **-107.0** | Cgd, Cjo, steering-pair curvature **exonerated**; tail+c_s **in signal path** (8dB move; ideal made it worse = accidental partial corrector); residual generator = steering-pair/common-node interface; real fix = active c_s clamp = topology change. **Arch parked — see ARCH_BASELINE_131g.md** | `bfdac_cosim131gp*` |
| **Kernel basis expansion** (`volterra_id2` QL/CL/DL env'd; QL15/CL4 = 169 terms) | `tit` two-tone resid: 7.68→5.95 µV (explains ~35%, plateau at QL20) — long-memory structure exists; gate `131gk2t` worst **−114.5** (HD2 −115.1) vs −113.7 → only +0.8 dB, harmonic sum worse. **Remaining ~65% is non-Volterra structure** — kernel leverage exhausted. HW: `dpd_lag_rom.svh` = 39 slots, 3-bit lags (max 6); lag≤5 holds only 48% of fitted kernel power | `logs/kernel_ti.log`, `cosimtic3jq15c4*` |
| **TI .noise anchor + THD+N composite** (n131_s32t midcode; behavioral flat-e_n/i_n copiers → TI OPA161x real en/in + flicker, `patch_noise_ti.py`) | TI vs behavioral at NSEL 16/32/48/64: **207.8/206.9/207.7/210.3 nV** vs 203.4/202.5/203.3/205.9 — uniform **+2.2%** at every OP (the copier model was already right; flicker+loop delta is small, OP-dependence shape identical). **THD+N (131gkt harmonics ⊕ .noise floor): ≈ −110.8 dB0 = 0.00029 %** — distortion-limited (noise 19 dB below). Benchmark: dCS Rossini APEX measured 0.00026 % (−111.7 dB) at 0 dBFS — **same class**. Caveat: `.noise` is DC-OP small-signal; signal-modulated noise unmodeled | `bfdac_cosimn131_s*t`, `gen_noise100.py` |
| **Per-cell FF jitter → THD** (131gj00/06/08/10, σ=0/0.6/0.8/1.0 ps) | HD2 −114.7/−115.0/−114.5/−114.8 — **σ-independent floor CONFIRMED as deck-structure artifact**: σ=0 control shows the same ~−115 HD2, so the 128 per-cell PWL gate trains (edge quantization) cost ~7 dB HD2 regardless of jitter. Per-cell FF jitter's true THD contribution is unmeasurable at this deck sensitivity — needs a finer edge model or bench | `utils/gen_rtl_variants.py` j |
| **Rail-noise coupling** (1 µV/√Hz flat per rail; factors = nV rms out integrated 20 Hz–20 kHz per nV/√Hz rail noise — √Hz units) | idle: vfr .029, vee15 .015, padb .015, others ≤.004. Static FS (NSEL 64): ref 3.54, ff .55, ve1 .31, vb1 .16 | `utils/rail_read.py`, `progress.md` 11-30 |
| Rail noise at realized densities | idle 240.3 nV = 128.29 dB0; FS static with all rails at spec limit 243.2 nV = 128.18 dB0 → PASS. **VREF spec tightened 55→10 nV/√Hz** (multiplicative path ~138 nV at 0 dBFS otherwise); realized ~5.7 | `gen_noise100` + `noise_spec` runs |
| R_off pull-ups | **symmetric 124.75 Ω = 4×499** (RA73F1J499RBTD) — ctl-era 134/116 asymmetry only made sense under dump-rest's one-sided +12 mA sink; struck 2026-12-02, `1e2f19c` | `bom.md`, `hw/ref_netlist.json` |
| I/V HF π-filter (d5) | col_p resid 5.9 mV (was ~99 mV raw cell step), HD2 −91.2 pre-DPD; L_iso + 15R/1nF snubber folded into schematic | `OPA161X_MITIGATION_REPORT.md`, xcheck PASS |

**Split-midscale rest mode** (`rtz_rest_en`, reg 0x22[1], **shipped ON**,
commit `827c066`): OFF window steers a 32/32 alternating mask instead of all
cells to bus_m. Verified: strictly better than dump-rest at every measured
point, parity-equalized per-frame, resets to ON. Free hardware bonus not in
any sim: common-mode XO jitter at div0 cancels differentially (32↑/32↓) and
scales by |k−32|/k at div1/div7 — a ~6 dB full-scale XO-jitter improvement
the jitter-free SPICE clocks could not show (Case A confirmed: SN74LVC1G74
/PRE+/CLR tied to VCC_FF, pure D+CLK retimer, `gen_kicad.py:2055`).

## 4. Measurement methodology (shared)

- **Integration**: always integrate bin power 20 Hz–20 kHz (exclude
  fundamental+harmonics for DNR; exclude fundamental only for THD+N). FFT
  processing gain makes a −110 dB integrated floor *look like* −140 dB per
  bin — never quote spot bins.
- **Window**: coherent 128 ms capture — 6,291,456 `cell_clk` = 786,432
  pace_valid = 131,072×6 input samples, Δf = 7.8125 Hz, integer multiple of
  48k/768k/6.144M/49.152M → rectangular window, zero leakage. For shorter
  runs: Kaiser β=38, mainlobe exclusion K=12 bins (R37 methodology).
- **Setup gate (must-do)**: `SPI_W_LEVEL (0x02) = 3'b010` (6 Vrms,
  17'h10000) AND `SPI_W_VOLUME (0x01) = 24'hFFFFFF` *before* any capture.
  Reset default 3'b000 = 2 Vrms — silently −9.54 dB.
- **Silence record**: u=0 input, TPDF dither still active (L1 needs the
  −60 dBFS→silence comparison; DEM activity drops at silence).

## 5. RTL waterfall probes (one sim, six nodes)

| P | Signal (dac_dsp_core) | Rate / scaling | Expected | Failure points to |
|---|-----------------------|----------------|----------|--------------------|
| P1 | `interp_l` | 768 kHz, 2^41 | ~−146 dBFS | Stage-1A schema-4 merge bug |
| P2 | `vox_l` | 768 kHz, 2^41 | −146 dBFS | voicing bypass leak |
| P3 | `hb3_l` | 6.144 MHz, 2^47 | −146 dBFS | HBx2 phase/rounding |
| P4 | `paced_l` | 6.144 MHz, 28×2^42 | −145.5 dBFS | vol pipe drop/dup, LEVEL≠6V |
| P5 | `dem_cmd_l` | 6.144 MHz | −141..−144 dBFS | EF3 NTF, tpdf scaling, DPD sat |
| P6 | `sum_ones(cascode_l)` avg per pace frame | 49.152 MHz | == P5 | `cell_shadow`/`cell_mid` CDC frame slip |

P6 check is a **sequence correlation** (per-frame popcount == dem_cmd), not
just an SNR comparison — a frame slip shows as a deterministic mismatch.

### D1 waterfall measured result (131,072-word capture, −60 dBFS coherent tone)

| P | Measured | Verdict |
|---|----------|---------|
| P1–P4 | −157 / −157 / −193 / −157 dBFS, SNR 82.7 dB consistent | clean, no truncation growth |
| P5 `dem_cmd` | −128.6 dBFS with 20–200 Hz wander **during first ~130–260k samples after stream start**; −136.3 dBFS settled, no spur >−149.7, median bin −174 | see below |
| P6 | `pop[k+3] = 6·countones(dem_out[k])` frame-exact (count all 8 `pace_div` written at div==0) | CDC path exact |
| P5 `dem_cmd` **silence** | **−147.2 dBFS**, codes 29–35, zero 20–200 Hz content in all quarters | matches model u=0 to 0.1 dB |

**P5 pedestal — root-caused, not a defect.** Replaying `ns_ef3_gen` on the
RTL's *own captured* `(u_off_r, dith_a)` register streams reproduces the
pedestal exactly (in-band 5.31e-11 both) — same dynamical system, not an
arithmetic divergence. The wander is a post-reset attractor basin the EF3
relaxes out of within ~21–43 ms; across 786k continued model samples it
never returns (settled limit-cycle orbit, floor −136.3, 20–200 Hz energy
7.2e-13). It is **signal-dependent**: at u=0 the model and RTL both idle
clean at −147.2 dBFS from sample 0 — no basin entry without a tone.
Bit-level model↔RTL mismatch (~46% at ±1 during tone) is chaotic
error-feedback divergence — statistically identical. EF3 golden match
(`tb_ns_ef3` T1–T3) passes with `ns_ef3_golden.mem` in the sim dir.

**P6 stall frames are a TB clock artifact.** The TB's `cell_clk` ran at
62.5 MHz (`CLK_PERIOD×40/7`, inherited from `tb_e2e_sine`) so `pace_tick` =
7.8125 MHz drained the pace FIFO faster than `volumed_valid` fills it at
6.144 MHz → ~21 % of `pace_div` wraps had no `dem_valid`; the `cell_alive`
watchdog then drops and `cascode` legitimately zeroes (33,561 stall frames,
deterministic, identical at tone and silence). Real hardware runs
`cell_clk` = 49.152 MHz with fill/drain frequency-locked to the same XO —
no underrun. Caveat on the captured run: P6 verified FIFO ordering on
non-stall frames but did **not** exercise the production synchronous-ratio
`dsp_clk→cell_clk` `cell_shadow→cell_cap` auto-quadrant boundary (the
`pace_div == 7` straddle fix). **Fixed 2026-12-03**: `CELL_CLK_PERIOD` now
derives from the TB's own sample cadence (`(SAMPLE_GAP+1)/1024 ×
CLK_PERIOD` = 49.148 MHz) so pace drain == volumed fill exactly — locked
rerun: **1 stall / 131,125 frames (0 partial)** vs 33,561. This realization
also settled into a quiet EF3 orbit from the start (P5 quarter floors
−145.9/−146.4/−147.3/−148.1 dBFS, zero 20–200 Hz content) — inside the
documented orbit spread; −136.3 stays the budgeted conservative case. The
analyzer reports stalls/partials and verifies the dedup'd nonzero pops as
an in-order subsequence of `6·dem_out` (1 boundary break).

**Gate bookkeeping**: settled P5 = −136.3 dBFS ≈ 0.92 µV vs 0.75 µV
allocation — over by ~1.6 dB on the line item, but RSS impact is ~0.03 µV
against the −123.3 ship gate (D3 dominates). The −128.6 transient precedes
any real unmute (boot envelope covers it). **L1**: silence floor −147.2 vs
−60 dBFS settled −136.3 — idle is ~11 dB *quieter* than the tone orbit
(limit cycles only engage with signal), favorable direction.

**Orbit dependence caveat**: the settled in-band floor is chaotic — observed
−136.3 (RTL capture), −143.9 and −146.6 (model, other realizations) on
statistically identical input, a ~10 dB spread set by which limit-cycle
orbit the shaper lands in (input residue content kicks it between orbits;
the input's own 20–200 Hz content is −158 dBFS, 864× below the measured
pedestal — wander is output-created, not passthrough). A bench AP read at
−60 dBFS will land somewhere in that window; budget against **−136** as the
conservative case. D1 verdict: **pass** — no spur candidate, no defect;
allocation margin to be re-checked at bench A5.

Probes added: `nw_dither` (dither_l at EF3 pin — verified white ±1-LSB
TPDF), `nw_ef3in` (stage-A `u_off_r`/`dith_a`). Plusargs: `+SILENCE`,
`+SHORT` (N_CAP 8192).

## 6. Bench isolation ladder (back-to-front, XLR domain)

| Step | State | Active | Target | Over-target diagnosis |
|------|-------|--------|--------|-----------------------|
| A1 | ext_rst_n=0 / relay open | analyzer+cable | <0.6 µV | ground loop, analyzer range |
| A2 | cells off, relay closed | I/V+V stages only | 1.2–1.8 µV | R_f, op-amp e_n/i_n, LDO |
| A3 | **static DC midscale, RTZ held open** — `SPI_W_CELL_TEST_L=0x80` + `SPI_W_CELL_TEST_MODE(0x22)[0]=1` | +64 cells+tails at DC, zero switching | 1.8–2.8 µV | tail current-source noise, CM ref noise, emitter-degeneration shortfall |
| A4 | RTZ switching, fixed code — `CELL_TEST_L=0x80`, dc_hold=0 | +49.152 MHz RTZ on 32+/32− | 2.2–3.5 µV | clock jitter, base-drive charge-injection, I/V slew/EMI rectification |
| A5 | live DAC, −60 dBFS & 0 dBFS, toggle `SPI_W_DPD_EN` | full chain | ≤4.2 µV (−123.0 dBFS) | A4→A5 jump = SDM/DEM folding in I/V or cell mismatch |

A3↔A4↔A5 separation is the payoff: A3 = DC current noise, A4−A3 = RTZ
edge/jitter rectification, A5−A4 = SDM/DEM mismatch folding + I/V HF
current-step overload (the #1 RTZ-DAC killer — the d5 L_iso + snubber
π-filter now sits ahead of the input pair; sim residual ≤3.6 mV, §3a —
A4 measures whether hardware matches).

## 7. New RTL hook (this round)

`SPI_W_CELL_TEST_MODE (0x22)` bit[0] `cell_test_dc_hold`: ORs the RTZ gate
open while a cell test is applied (`dac_dsp_core` `rtz_gate_eff`), giving the
A3 static-DC state — previously impossible since the 6-of-8 gate is
hardwired in the cascode IOB. Inert unless `cell_test_active` (can't engage
mid-stream); clk_200m→cell_clk via 2-FF ASYNC_REG. Verified in
`tb_cell_measurement` (out_l held `baseline(0)` for 5 full frames).

## 8. Open items

1. **LVC1G74 additive jitter bench** — **≤0.68 ps rms/FF** for the internal
   245 nV stack, **≤1.1 ps rms/FF** for the 1.9 µV D2 ship gate; single most
   important unmeasured number (bom item 10). Breakout: LMK leaf edge →
   10+ FFs, histogram Q/Q̅ vs CLK.
2. **Silence capture (L1)** — code-domain done (−147.2 dBFS, §5); idle cosim
   records exist (`silrest`/`silctl`, both families, §3a) — the A5 bench
   silence record remains.
3. **D2 spur hunt** — idle-vector DEM spur scan; supply-spur injection:
   `ldo_cascade_noise.py` PSD modulating rail nodes in the `.noise` deck.
4. ~~**I/V HF summing-node filter**~~ — **DONE (d5 π-filter)**: L_iso +
   15R/1nF snubber absorbs the RTZ edge ahead of the input pair; col_p
   residual ≤3.6 mV at all codes (§3a). Folded into schematic, xcheck PASS.
   A4 bench measurement confirms on hardware.
5. **Mismatch folding** — partial: cb2m100/padmis sensitivity PASS ≥8.3 dB;
   combined-mismatch Monte-Carlo measured (mc131g: −108.3…−124.2 dBc, med
   −115.7, §3a). `131gj00` σ=0 control: **closed** — same ~−114.7 HD2 proves
   the flat floor is the per-cell gate-train structure, not jitter. Still
   open: a **−60 dBFS / silence mismatch-noise check** — mc131g tested
   −1 dBFS THD, not N1/L1 noise folding.
6. **Rail coupling, signal-present** — §3a rail table is a static-code
   proxy (NSEL); a transient tone-injection run (gen_cosim79 style)
   measures coupling under a real audio waveform.
7. **TI OPA161x + d5 anchor** — **DONE** (131gt/131gsct, §3a): model-fidelity
   caveat sized at −107.7 dBc worst with fresh static cal; OPA161x output
   stage verified unloaded (ideal `E_b` = BUF634A-in-loop topology).
   **Dynamic kernel re-fit DONE** (kernel_ti → `cosimtic3jw3` → gate
   `131gkt`): +6.0 dB HD2 recovery, worst −113.7 (~1.3 dB under gate).
   Open tail: bench correlation on real silicon.

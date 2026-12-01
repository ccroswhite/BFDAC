# BFDAC Co-Sim Finding: OPA161x Vendor Macromodel vs Behavioral I/V at Near-Full-Scale

**Date:** 2026-11-27 · **Status:** mechanism confirmed and mitigated — π-filter recovered HD2 by +35 dB (§6); the four-variant mitigation campaign (d3/d4/d5 + discriminator path) is in `docs/OPA161X_MITIGATION_REPORT.md`
**Scope:** one 16,384-period RTZ co-sim of the full analog plant (64 cells,
cascode, replica-FF, C_col, I/V) with the TI `OPA161x.LIB` macromodel
substituted for the behavioral op-amp. Companion to `docs/RTZ_COSIM_REPORT.md`.

---

## 1. Verdict box

| Metric | Ideal code | Behavioral I/V (`cosim125c`) | **OPA161x (`cosimopa125c`)** |
|---|---|---|---|
| Residual RMS (post-fit) | 0.00050 | 0.000488 | **0.00466 — 9.5×** |
| Per-harmonic sensing floor | −129.5 dBc | −129.7 dBc | −110.1 dBc |
| **HD2 (12.75 kHz, in-band)** | −87.7 dBc | −106.5 dBc | **−63.9 dBc** |
| **HD3 (19.1 kHz, in-band)** | −114.0 dBc | −107.1 dBc | **−78.2 dBc** |
| HD4 / HD5 (out-of-band) | −116.5 / −118.2 | −131.3 / −130.3 | **−72.5 / −69.6** |
| Fundamental amp | 24.9551 | 24.9948 | 24.9967 (gain match 0.17%) |

**The behavioral model adds nothing** on this vector — its harmonics sit at
or below the code's own floor. The vendor macromodel adds **≈+42 dB of
signal-dependent distortion**. Directionally this is exactly the mechanism
the team predicted: asymmetric slewing between the ~4-cell and ~60-cell
RTZ step amplitudes across the tone cycle surfaces first as **H2/H3** at
near-full-scale, not in the −60 dBFS idle-noise floor.

**The magnitude (−64 dBc HD2) is alarm-level, not marginal** — and §6
resolves it: the π-filter variant (`d3`) recovers HD2 to **−99.2 dBc**
by pulling the input-pair residual from ~99 mV to ~9 mV. The distortion
is physical (it responds correctly to the circuit fix); the remaining
open question is whether the TI model's *magnitude* is faithful at
6.144 MHz pulsed input — bench correlation (A3/A4) decides that.

---

## 2. Test setup

- **Deck:** `bfdac_cosimopa125c.cir` = `bfdac_cosim125c.cir` with the two
  behavioral op-amps (`ilim·tanh` transconductance + integrator + ideal
  follower) replaced by `X_iv_p`/`X_iv_m` instances of TI's `OPA161x`
  subckt on ±15 V rails. Feedback network unchanged
  (`R_off` 132.8/116 Ω from +15 V, `R_f` 270 Ω ∥ `C_f` 1.31 nF,
  `C_col` 12 nF, `R_ld` 300 Ω).
- **Stimulus:** existing `pwl125c/` sel vector — 16,384 periods
  (2.667 ms), model near-full-scale tone, code range 6–59 (±26.5 cells ≈
  −1.6 dBFS), coherent bin-17 tone = **6375 Hz**.
- **Solver:** `gmin=1e-10 abstol=1e-11 solver=alt vntol=1e-9 reltol=1e-6
  trtol=1 plotwinsize=0 numdgt=15 itl1=500 itl4=200 gshunt=1e-12`;
  `.tran maxstep = Ts/512`; `.temp 45`.
- **Start-up:** `.loadbias` + `uic` from a converged `.op` bias point
  (see §4 — the OP search is *impossible* for this deck through normal
  methods).
- **Scorer:** `utils/rtz_fft39.py opa125c` — LS quadrature fit, harmonics
  1–8 + DC + linear/quadratic drift on the boxcar-decimated stream,
  DISCARD=512 periods, referenced to ideal popcount of the same vector.
- **Control:** identical scorer on `bfdac_cosim125c.raw` (behavioral
  op-amp, same vector) — the only difference between the two runs is the
  op-amp model.

---

## 3. What the result means — and doesn't

### Established

- **The mechanism is real and signal-dependent.** The +42 dB delta lives
  only in the *analog* domain and only with the nonlinear op-amp —
  same cells, same cascode, same vector, same tolerances. The cascode,
  DEM, and cell array are exonerated (behavioral run is clean).
- **Consistent with the −60 dBFS story.** `rtlt`/`rtls`/`rtltlin` already
  showed the behavioral `tanh` slew limit producing a signal-independent
  +21 dB floor contribution (−135.6 → ≤−157 dBFS). This run shows the
  *distortion-domain* signature of the same class of mechanism at large
  signal — exactly where the team said to look.
- **Not rail clipping.** `V(diffout)` peaks at ±0.99 V ⇒
  `(out_m−out_p) ≈ ±9.5 V` — well inside ±15 V rails. Whatever produces
  the harmonics is subtler than output *voltage* saturation.
- **Initial hypothesis — output current limiting — was measured and
  demoted to secondary** (see §5): `I_out` peaks at +22/−38 mA (vs the
  lib's `V_V_ISCP=49.8`/`V_V_ISCN=−47` knees), and unloading `R_ld`
  300→2000 Ω left HD2 unchanged (−64.4 dBc). The ~30–35 mA soft-knee
  contributes at the extremes but is not the driver.
- **Dominant mechanism — input-pair overdrive** (§5): `col_p` loses
  regulation asymmetrically vs code (−31 mV at code 58, +5 mV at
  code 7), leaving ~30–100 mV RTZ residual across the bipolar input
  pair — a `tanh` limiter whose asymmetric overdrive depth produces the
  observed even-order-dominant signature (HD2 −63.9 vs HD3 −75.6). The
  behavioral `E_b` had no input-pair physics — the +42 dB delta is this
  mechanism.
- **Open schematic question (demoted in priority):** what does
  `R_ld_* out_* 0 300` represent in real hardware? It feeds the
  *secondary* output-stage term only.

### Not yet established

- **Physical accuracy of the magnitude.** TI's model contains deliberate
  harmonic-emulation blocks (`BLOCK_DC_H1/H2/H3_OPA161x`) fitted for
  audio-rate linear behavior, plus hysteretic overdrive clamps
  (`SW_OL`, `CL_SRC` with IPOS ≈ 2 A). Under 6.144 MHz pulses on the
  input pair, these may over-predict real silicon behavior — or the
  clamps may toggle mid-run and inject artifacts no real amplifier makes.
- **Whether the board rail is actually ±15 V.** Rails were chosen as
  "max headroom" for this deck — verify against the schematic before
  attributing headroom-related distortion.

---

## 4. Convergence engineering notes (reproducibility)

The vendor model could not find a DC operating point through *any* normal
path; this section is why, and what worked.

**Root cause.** At t=0 the RTZ gate sources (`pwa`, `pwb`) are LOW
(`PULSE` delay `t0=20.345 ns`), so all 64 steering pairs dump onto
`bus_minus`. The true t=0 DC state has both op-amps needing out-of-rail
outputs to balance ~83 mA vs ~165 mA — inside the model's overdrive
clamps, where the Jacobian is singular at `x_iv:cl_clamp`/`n37037`.
The behavioral `E_b` VCVS masked this forever — it has no rails and
happily "converged" to fake ±20 V states.

**What did NOT work:** direct Newton, gmin stepping (both levels),
source stepping (both methods/levels), `.nodeset`, `.ic` seeds,
`startup`, `uic` with partial seeding (singular at first step),
`solver=alt` alone.

**What works:** force the *gate on* at DC so the OP is the balanced
code-32 state:
1. `.op` deck with `DC 1` on the gate sources → converges via
   gmin-level-2 (~134–152 s) → `.savebias opa_bias.txt` dumps all ~395
   nodes *including subckt internals*.
2. `.tran` deck with `.loadbias opa_bias.txt` + `uic` → skips the OP
   solve entirely, starts transient at the converged point.
3. (Robust equivalent used in `demout_to_pwl.py`: PWL gate files whose
   `t=0` point is `1` followed by a 0.1 ps drop — `.op` sees gate-on,
   transient waveform unchanged.)

**Bias-point sanity check:** `V(col_p)=4.000013`, `V(out_m)=1.0001`,
`V(casb_p)=3.124` — matches the intended asymmetric offset.

**Mid-run collapse (fix applied):** timestep failure at t=277 µs
(deep-swing region, `v_fr` branch) under the original `itl1`/`abstol=1e-13`
knobs; resolved with `itl1=500 itl4=200 gshunt=1e-12 abstol=1e-11` —
completed 2.667 ms in 5.8 h wall (405 MB float64 `.raw`, 16.86 M points).

---

## 5. Diagnostic results — input-pair overdrive is the dominant term

Two 2048-period decks ran (`uic` + `.loadbias`, ~62 min each):

| | d1 (R_ld=300 Ω) | d2 (R_ld=2000 Ω) |
|---|---|---|
| HD2 (in-band) | −63.9 dBc | −64.4 dBc — **unchanged** |
| HD3 (in-band) | −75.6 dBc | −67.1 dBc — *8.5 dB worse* |
| resid rms | 0.82 | 1.09 |

Period-mean operating points from d1 (`V(out_*)`, `I(R_ld)+I(R_f)`,
`V(col)` vs `nsch` code):

| code | out_p | out_m | io_p | io_m | col_p−4V | col_m−4V |
|---|---|---|---|---|---|---|
| 7 | −3.16 | +4.41 | −37.0 mA | +16.2 mA | +5 mV | 0 mV |
| 32 | +0.65 | +0.53 | −10.2 | −11.1 | −6 | +7 |
| 58 | +4.38 | −3.33 | +16.1 | −38.3 | −31 | +16 |

**What the traces showed:**

1. **Output current limiting is real but secondary.** Peak currents at
   signal crests are +22 mA source / −38…−42 mA sink (the +44.7 mA
   excursion in the trace was `uic` warmup, periods 0–2 — the senior
   designer's +54 mA estimate didn't materialize because `out_p` never
   reaches +9 V; the signal swing is ~±4.7 V around ~+0.6 V, not ±4.8 V
   around +4.24/+1.0). The sink side does reach 81% of the −47 mA knee,
   and compression onset in the transfer curve (code >52, <13) tracks
   the ~30–35 mA region where TI stops rating THD — so the soft knee
   contributes at the extremes.
2. **It is not the dominant term.** d2 removed ~10 mA of the sink-side
   load current (out of the soft-knee region) and HD2 did not move.
   Per the original decision tree: the dominant distortion is upstream
   of the output stage.
3. **The input-pair residual is the smoking gun.** `col_p` droops
   asymmetrically vs code (−31 mV at code 58, +5 mV at code 7; `col_m`
   +16/0): the loop loses regulation hardest when `col_p`'s sink demand
   is highest, leaving ~30–100 mV of RTZ-scale residual across the
   bipolar input pair. A BJT pair is a `tanh` limiter — 100 mV of
   differential drive steers it ~50:1 — and the *asymmetry* of the
   overdrive (deeper on the high-code side) is exactly what produces
   dominant even-order. This is the asymmetric-slew/limited-loop-headroom
   mechanism predicted in the original mitigation analysis, now measured
   on the real macromodel.
4. **d2's HD3 worsening** tracks the output stage's class-AB bias
   shifting when the 300 Ω ground-referenced quiescent current was
   removed — secondary, but a flag that the `R_ld`-to-ground schematic
   question matters less than the input-side fix.

**Consequence for mitigation priority:** the §6 π-filter (`C_col` on the
cascode drain + `R_iso` + small `col_p` cap) targets exactly the
dominant mechanism — it low-passes the 6.144 MHz residual before it
reaches the input pair. It is now the highest-value deck change.
Load-current relief (lighter `R_ld`, matching `R_off` to center
`V(out_p)≈V(out_m)`) buys back the *secondary* output-stage term and
headroom, worth folding in but not sufficient alone.

### 5a. Why code 7 is quiet and code 58 slams both rails — the all-zero RTZ asymmetry

The sel gating (`Bq_i = 3.3·sel_i·pwa`, `Bqb_i = 3.3·(1−sel_i·pwb)`) puts
**all 64 tail currents on `bus_m` during every RTZ-off window**
(`pwb=0 → Bqb_i=3.3` for every cell). Consequence: the 6.144 MHz
step amplitude on *both* collector buses is proportional to the code k,
not k on one and 64−k on the other:

- `bus_p`: k cells (ON) ↔ 0 cells (OFF) → `ΔI_p ∝ k`
- `bus_m`: 64−k cells (ON) ↔ 64 cells (OFF) → `ΔI_m = k`

So at code 7 **both** rails see ~7-cell steps and stay quiet (measured
col errors +5/0 mV), while at code 58 both see ~58-cell steps and lose
regulation together (−31/+16 mV — opposite signs, adding to ~+47 mV
differentially).

*Scope caveat:* this is the **cell-side** step in the deck's ideal-rail
model — `v_roff`/`vcc15`/`vee15` are zero-impedance sources. On the real
board each rail terminates in its own LDO (transformer → rectifier →
bulk → pre-reg → per-rail final LDO), so the same `∝k` steps also
modulate the rail nodes through each final LDO's `Z_o(f)` — a second,
rail-borne coupling path not modeled here (and the reason the
double-regulated topology helps: the final LDO's output impedance sets
how much step becomes bounce). For a step-driven nonlinearity `e(k) ∝ k³` expanded
around `k = 32 + A·cos ωt` (A = 26.5), `HD2/HD3 = 192/A = +17.2 dB` —
matching the observed even-over-odd ordering (measured +11.7 dB at
2048 periods, +14.3 dB at 16384). Sagitta of the measured differential
col error ≈ 4 mV at the summing nodes, i.e. ~−60 to −64 dBc against the
9.5 V peak — consistent with the observed HD2.

### 5b. Why the behavioral model was blind — odd-symmetry cancellation

The RTZ pulse integrates into an asymmetric-slope triangle on `C_col`.
A triangle sweeps `−V_max…+V_max` with uniform voltage-time density, so
any purely **odd** memoryless nonlinearity `g(−v) = −g(v)` (the
behavioral `ilim·tanh` chain) integrates to exactly zero over every
period: `∫tanh(αv)dt ∝ ∫_{−V}^{+V} tanh(αv)dv ≡ 0`. Discrete harmonics
could only surface via aperiodic SDM content — hence the +21 dB
broadband floor with no HD2/H3 signature. The real model breaks odd
symmetry through asymmetric input-stage dynamics, multi-pole loop
phase, and the `SW_OL`/`CL_SRC` clamp structure.

**Correction on the input-pair limit (senior review):** OPA1612's
bipolar input pair is emitter-degenerated — linear range
`V_lin = SR/(2π·GBW) = 27 V/µs / (2π·40 MHz) ≈ 107 mV`, not the ~26 mV
of an undegenerated pair. The measured ~80–110 mVpp residual is thus
genuinely at real-silicon slew onset rather than deep 50:1 steering —
the mechanism is the same, the depth estimate is corrected.

### 5c. Why the loop can't servo the RTZ pulse — β collapse

`C_col = 12 nF` directly on the summing junction sets HF noise gain
`NG = 1 + C_col/C_f = 1 + 12/1.31 = 10.2 → f_u ≈ GBW/NG ≈ 3.9 MHz <
6.144 MHz`. The op-amp cannot respond *at* the RTZ frequency at all —
`C_col` absorbs the entire transient (hence the ~100 mV residual) and
the residual lands on the input pair. This is why splitting `C_col` is
not optional: `C_col2 = 2.2 nF` restores `NG ≈ 1.6 → f_u ≈ 15 MHz` while
the π attenuates the residual 16–20 dB below slew onset.

### 5d. Model-fidelity caveat — `BLOCK_DC_H*` knockout is not clean

`X_H1/H2/H3` in `OPA161x.LIB` are **CCCS current-routing stages**
(`H_H1 = I(VH_H1)×1000`, `H_H2 = ×1`, `H_H3 = ×−1`) wired into the
`CL_SRC`/`GR_SRC`/`CLAW` clamp paths — structural to the output-stage
current distribution, not the separate audio-band THD polynomials the
"HD block" name suggests. Zeroing them likely alters the output stage
itself rather than isolating "emulated" distortion; the knockout test
may still be run for information but its outcome is not a clean
artifact-vs-physical discriminator. Bench correlation (A3/A4) remains
the decider for the −64 dBc magnitude.

## 6. Mitigation — π-filter VERIFIED (d3); full campaign in OPA161X_MITIGATION_REPORT.md

`d3` = `C_col1 = 15 nF` at new cascode-drain nodes `cas_*` →
`R_iso = 15 Ω` → `col_*` with `C_col2 = 2.2 nF`; `v_vg` raised
4.0→5.2 V to preserve M6 saturation headroom across `R_iso`'s DC drop;
`R_off` rescaled 132.8→118.3 / 116.0→103.3 Ω (same 82.8/94.8 mA,
keeping `V(out_*)` centered). 2048 periods, `uic` + augmented bias,
35-min run.

| | d1 (raw `C_col=12n`) | **d3 (π-filter)** |
|---|---|---|
| `col_p` residual @ code 58 | ~99 mVpk, −31 mV mean | **9.1 mVpk, +1.2 mV mean (−20.7 dB)** |
| **HD2** | −63.9 dBc | **−99.2 dBc (+35.3)** |
| HD3 | −75.6 | **−98.0 (+22.4)** |
| HD4 / HD5 | −70.3 / −69.7 | −98.4 / −101.5 |
| resid rms | 0.82 | **0.076 (10.8× lower)** |

The residual at the input pair is now ~9 mVpk — an order of magnitude
below the ~107 mV slew-onset — and HD2 sits at the −100 dBc class the
design targets. Prediction vs measured: residual attenuation predicted
16–20 dB, measured 20.7 dB; HD2 predicted −96…−104 dBc, measured −99.2.

The distortion was therefore **physical** (it responds correctly to the
circuit fix — a macromodel artifact would not clean up this way), and
the mitigation path is confirmed before touching hardware: split the
`C_col`, raise `v_vg`, rescale `R_off`. The inductive `L_iso` variant
remains an option if raising `v_vg` is inconvenient on the board.

**DC headroom trap:** `R_iso` carries the full `R_off` DC current
(up to ~95 mA) — 15 Ω drops 1.4 V and pushes M6 toward triode
(`casb2−Vth = 3.27 V`). Two wirings:

- **d3 = resistive + raised `v_vg`:** `R_iso = 15 Ω`, `v_vg` 4.0→5.2 V,
  `R_off_p/m` rescaled 132.8→118.3 / 116.0→103.3 Ω (same 82.8/94.8 mA),
  keeping `V(cas) ≥ ~3.9 V` (0.6 V saturation margin) and `V(out_*)`
  centered ≈ +0.6 V.
- **Inductive alternative (schematic candidate):** `L_iso = 470 nH ∥
  R_damp = 18 Ω` (ceramic-core, e.g. 0805CS-471 — never ferrite):
  0 Ω DC drop (`v_vg` stays 4.0 V, `R_off` unchanged), ~14 Ω damping at
  6.144 MHz, ~0 Ω at 20 kHz (no Johnson-noise penalty).

**Digital-side option (log for consideration):** a fixed split-midscale
return code (`64'hAAAA_AAAA_AAAA_AAAA`, 32/32) during the RTZ-off window
instead of all-to-`bus_m` would halve the step amplitude on both buses
(`|k−32|` vs `k` cells: 58→26 at full scale, ~0 at idle), make the
t=0 bias naturally symmetric (`R_off_p == R_off_m`), and cancel
even-order p/m overdrive by differential symmetry — while the
shaper/`dpd_engine` absorbs the small `±(τ_off−τ_on)/(6Tc)` cell-group
gain offset. System-level change; listed for the design review.

## 7. Pipeline hardening applied (senior-designer review)

`utils/demout_to_pwl.py`: exact `TS=1/6_144_000` (+ deck `.param`
patch), `.tran` regex consumes whole line, emitted options now carry
`solver=alt numdgt=15`, `pwa.txt`/`pwb.txt` emitted per-TAG for
self-contained `pwl<TAG>/`. `utils/rtz_inl.py`: `Ts` updated to match.
`utils/rtz_fft39.py`: `opa125c` code-reference mapping added.

## 8. Artifacts

- Decks: `bfdac_cosimopa125c.cir` (vendor), `bfdac_cosim125c.cir`
  (behavioral control), `opa_optest2.cir` + `opa_bias.txt` (bias flow)
- Raw: `bfdac_cosimopa125c.raw` (405 MB, float64, 16.86 M pts)
- Gate PWLs: `pwl125c/pwa.txt`, `pwb.txt` (OP-visible preamble form)
- Scorer: `utils/rtz_fft39.py` · Vector ref: `cosim125c_code.npy`
- Runner: `Xilinx/Testbench/run_cosim.ps1`

## 9. Remaining gates (unchanged)

- Ship noise floor −123.3 dBFS: **PASS** (−135.3 dBFS, behavioral cosim)
- Retimer FF additive jitter (0.8 ps/FF): still the **#1 unmeasured
  number** — bench item
- This finding's magnitude: pending §5 diagnostic

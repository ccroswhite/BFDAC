# BFDAC Cosim-133 Chunk t00 — In-Band Residual Investigation

**Date:** 2026-12-12 (analysis on t00 raw completed Dec 11 22:19)
**Data:** `bfdac_cosim133t00.raw` — 29.36M points, 8192 recorded periods (periods 128–8320 of sim), post-polarity-fix deck
**Question:** An FIR-fit residual of −103 dBFS in the 20 Hz–20 kHz band was observed. Is it a real hardware/model mechanism worth stopping the t02–t15 campaign for, or an analysis artifact?
**Answer:** Both suspected artifacts were confirmed and fixed: (a) unweighted `V(nsch)` period-mean injected edge-cluster lag noise (broadband shelf), and (b) a missing DC intercept in the FIR manufactured a fake ~30 ppm LF gain tilt. With `code.npy` regressor + trapz + intercept the true in-band floor is **−137 dBFS** — at/below the −136 dBFS target. Recommendation: continue the campaign with the corrected pipeline; no circuit change is indicated.

---

## 1. Background

The campaign measures the Rev B analog plant against the RTL stimulus (`nsch`) across 16 chunks × 8192 periods. Chunk t00 (a mid-scale code sweep, codes 13–34) was the first chunk re-run after the cell output-polarity fix.

Validation pipeline (period-averaged, per-period sample rate 6.144 MHz):

- 161-tap FIR fit `nsch → diffout` (least squares) → residual = everything the linear plant model cannot explain
- Residual RMS total: **0.00068 codes**; DC gain through FIR = 1.0030
- Per-code INL: flat to ±0.3 milli-codes across codes 13–33
- `corr(diffout, nsch)` at signal band = **+1.0000** (polarity fix confirmed; was −0.994 on the inverted run)
- Junction health: `col_p/m` CM = 1.649 V, ptp ripple mean 2.0 mV / max 6.2 mV; **corr(residual energy, col ripple amplitude) = −0.056** — junction ripple does NOT leak into the audio band

Residual energy by band (rectangular window, period-averaged):

| Band | RMS | dBFS (FS = 32 codes) |
|------|-----|----------------------|
| 20 Hz–20 kHz | 0.000221 codes | **−103.2** |
| 20–100 kHz | 0.000372 codes | −98.7 |
| 0.1–1 MHz | 0.000521 codes | −95.8 |
| > 1 MHz | 0.000048 codes | −116.6 |

−103 dBFS ≈ 42.9 µVrms equivalent — too large for solver noise (modeled floor ≤ −157 dBFS) or FIR truncation (MFB envelope decays to −174 dB by 80 taps). Three checks were proposed to identify the owner before spending ~34 h on t02–t15.

---

## 2. Test 1 — Switching-count (`N_trans`) correlation

**Hypothesis:** `skew_pm` × NMOS/PMOS asymmetric switching in `CELL_131GR` injects a same-sign differential pulse-area error (+2.50 ps) per cell that differs from the alternating rest mask. If `N_trans[n] = popcount(dem[n] ⊕ rest_mask[n])` has in-band content correlated with the residual, this mechanism owns it.

**Method:** Reconstructed `dem[n]` (64 cells × 8192 periods) by mid-frame sampling of `pwl133t00/sel01..64.txt`. Verified reconstruction: `corr(popcount(dem), code) = 1.0000` (mean popcode 22.1). Then `N_trans[n] = popcount(dem[n] ⊕ mask[n])` with `mask` alternating 0x5555/0xAAAA.

**Results:**

| Metric | Value |
|--------|-------|
| `N_trans` mean / std | 32.00 / **1.39 cells** |
| `N_trans` in-band (20 Hz–20 kHz) RMS | 0.119 cells |
| corr(in-band residual, in-band `N_trans`) | **0.066** |
| corr(broadband residual, `N_trans`) | 0.018 |

**Verdict: RULED OUT.** The mechanism needs 4–10 cells of in-band `N_trans` variance to produce −103 dBFS; measured in-band activity is 0.119 cells and correlation is ~zero. The +2.50 ps/cell area-error mechanism may still exist at a −120 dBFS-class level (broadband), but it cannot own the in-band residual.

---

## 3. Test 2 — Window / boundary leakage

**Hypothesis:** A 1.333 ms record (df = 750 Hz) leaks out-of-band EF3 noise (~24 mcodes RMS, −58 dBFS) into the 26 audio-band bins through windowing.

**Method:** Re-measured in-band residual RMS with (a) rectangular, (b) 4-term Blackman (≈BH) window, (c) Blackman after trimming 200 periods off both ends. Windows are corrected for coherent gain; BH's wider noise bandwidth should *raise* the measured band RMS on real energy, while leakage from a mismatched window would *drop* when the window improves.

**Results:**

| Analysis | In-band RMS | dBFS |
|----------|-------------|------|
| Rectangular | 0.000221 codes | −103.2 |
| Blackman | 0.000348 codes | −99.3 |
| Trim + Blackman | 0.000343 codes | −99.4 |

**Verdict: RULED OUT.** The floor went *up* under a better window, exactly as expected for real broadband energy. Not leakage.

---

## 4. Test 3 — Per-bin in-band spectrum

**Hypothesis discriminator:** flat across the 26 bins → white mechanism (switching noise/mismatch); concentrated at low bins → drift/leakage/code-correlated slow wave.

**Result (Blackman-windowed residual PSD, df = 750 Hz):**

| Bin | Freq | Power (codes²) |
|-----|------|----------------|
| 1 | 765 Hz | **8.31e-9** ← ~52% of in-band energy |
| 2 | 1.53 kHz | 1.28e-9 |
| 7 | 5.36 kHz | 1.02e-9 |
| 8 | 6.12 kHz | 2.94e-9 |
| 9 | 6.89 kHz | 2.35e-9 |
| 3–6, 10–26 | rest | 4e-11 – 8e-10 typical |

**Verdict: NOT white.** Bin 1 alone carries about half the in-band energy. This is a low-frequency-dominated signature — a slow wave, not broadband switching noise.

---

## 4b. Root cause found — unweighted period-mean of `V(nsch)`

**Update (same day):** the broadband shelf was an **analyzer artifact**, not plant behavior.

LTspice saves ~3,700 points/period with ~86% clustered at the 0.2 ns switching edges. The period-averaging used an **unweighted** `bincount` mean, so `pa_n[k]` was pulled toward `code[k−1]` in proportion to edge density:

- `std(pa_n − (code−32))` = 0.0224 codes; `corr(pa_n error, code[k−1]−code[k])` = **0.995** (≈1.4% one-period lag)
- That white input noise, convolved through the Bessel-shaped FIR, exactly reproduced the band distribution (0.99–1.16× match across two decades)

**Fix applied:** regressor = exact `cosim133t00_code.npy − 32` (SPICE `V(nsch)` never needed) + `pa_d` re-extracted with `np.trapezoid` time-weighting.

| Band | Before | After fix |
|------|--------|-----------|
| Total residual | 0.000679 codes | **0.000217** (3× lower) |
| 0.1–1 MHz | 0.000521 | **0.000048** (11× lower) |
| 20–100 kHz | 0.000372 | 0.000111 |
| 20 Hz–20 kHz | −103.2 dBFS | **−105.0 dBFS** |

## 5. Follow-on analysis (what the LF wave is)

Reconstructing the residual's bins 0–3 time-domain shows a slow oscillation, **not** a decaying startup transient:

```
n=    0  lf=+0.00001 codes  code=24
n= 3000  lf=-0.00020 codes  code=23
n= 5000  lf=-0.00029 codes  code=32
n= 6500  lf=-0.00001 codes  code=17
n= 8000  lf=+0.00001 codes  code=15
```

- **corr(LF residual, LF code envelope) = −0.999** (re-measured on the clean pipeline) — the wave tracks the code trajectory inverted with slope ≈ **−30 ppm codes/code**
- With the fixed regressor, 98.5% of in-band energy sits in bins 1–2 (765 Hz, 1.53 kHz); bins ≥4 fall to 1e-13–1e-14 (numerical floor)
- Amplitude ≈ ±0.4 milli-codes ≈ **~30 ppm of code** — a *linear* code-proportional term (dispersion, not distortion)
- Audio-band transfer function |H(f)| = 1.0035 at 6–18 kHz (cross-spectral estimate), matching the broadband FIR gain 1.0030 — no gross LF gain tilt
- `.ic V(srv_cm_out)={vrv_nom} V(srv_d_out)={vrv_nom}` confirmed, and **`servo_en = 0`** (servos parked) — the servo-IC ramp and servo-injection candidates are both ruled out

**Resolved (intercept test, same day):** re-running the fit with an explicit DC intercept column collapses bins 1–3 from 1.6e-8/5e-9/3.3e-10 to **6e-13/2.7e-12/2.6e-12** and the in-band residual from −105.0 to **−137.0 dBFS**. Root cause: `code−32` has mean −9.96 on t00 while the plant carries a static DC offset (fitted intercept −0.53 mcodes — consistent with the ~1.3 mcode `skew_pm`×FET-asymmetry prediction); OLS without an intercept bends `Σh` by ~30 ppm to cancel it, manufacturing a fake `−ΔG·code` wave. **The −30 ppm "dispersion" was pure estimator bias, never a plant property.**

Final numbers (intercept + trapz + exact-code regressor): total residual 0.000016 codes, in-band **−137 dBFS**, bins ≥4 at 1e-13–1e-14 (−146 to −156 dBFS). The plant is linear to ~0.016 mcodes; the only real physical term left is a constant −0.53 mcode DC offset (not signal-dependent).

**Locked pipeline for t02–t15:** `code.npy − 32` regressor + trapezoidal `pa_d` + explicit intercept column.

1. **Estimator artifact (more likely):** broadband OLS minimizes error where EF3 stimulus energy lives (0.3–3 MHz); the FIR's extrapolation to audio band can deviate ~tens of ppm with no physical meaning. The EF3 stimulus has essentially no in-band energy by design, so the LF estimate is inference — this is why the multi-chunk campaign exists.
2. **Real plant mechanism:** a code-proportional common-mode term converting to differential via the +0.37% `r_eff` nominal/actual mismatch, or the asymmetric `srv_d` injection at `vsum_p` only. If real, it is a gain-scale term (amplitude), not THD — it does not floor-limit the −136 dBFS target on its own.

**Decisive discriminator, zero sim cost:** run the identical pipeline on chunks with different code trajectories. Identical ~22 ppm LF deviation across chunks → real plant; varying → fit bias. t01 is already on disk.

---

## 6. Ruled-out candidates summary

| Suspect | Evidence | Status |
|---------|----------|--------|
| `col_*` junction ripple → audio | corr(resid energy, col ptp) = −0.056 | Ruled out |
| `reltol=1e-6` solver noise | floor ≤ −157 dBFS vs −103 measured | Ruled out (+54 dB) |
| 161-tap FIR truncation | MFB tail ≤ −174 dB by 80 taps | Ruled out (+71 dB) |
| `N_trans` switching count | corr 0.066; in-band rms 0.119 cells | Ruled out |
| Window/boundary leakage | BH raises floor to −99.3 | Ruled out |
| Servo-IC ramp / servo injection | `.ic` = `vrv_nom` + `servo_en=0` verified | Ruled out |
| Unweighted `pa_n` edge-cluster lag | corr 0.995 vs code step; fixed pipeline cut broadband residual 3–11× | **CONFIRMED — analyzer artifact, fixed** |
| LF code-correlated gain term (~30 ppm, linear) | Resolved: missing DC intercept in FIR — bins 1–3 collapse to ~1e-13 with intercept (§5) | **CONFIRMED — estimator artifact, fixed** |

## 7. Recommendation

**Continue the campaign (t02–t15).** The t00 data passed every gate that would justify stopping: polarity correct, plant linear to 0.7 milli-codes vs the stimulus model, no code-dependent distortion, no junction-ripple coupling. The remaining −103 dBFS is a single LF-dominated term at estimator-artifact scale — and the campaign's own multi-chunk diversity is the instrument that resolves it.

## 8. AC companion deck results (`bfdac_revb_ac.cir`)

Small-signal clone of the Rev B chain (midscale bias: 32 cells on, differential `I_ac` Norton at `cas_p/cas_m`). Runtime 2.4 s vs ~17 h per transient chunk — used for phase linearity, group delay, and ablations that `.tran` cannot resolve.

### Phase linearity & group delay (baseline)

| Metric | Measured | Rev B target |
|--------|----------|--------------|
| Group delay @1 kHz | **1249.43 ns** | 1249.4 ns ✓ |
| GD flatness 20 Hz–20 kHz | **+0.056 ns** (min/max 1249.43–1249.49 ns) | +0.056 ns ✓ |
| Linear-phase deviation @20 kHz | **−0.0001°** | 0.0001° ✓ |
| Droop @20 kHz | **−0.0177 dB** | −0.018 dB ✓ |

### Ablation: `servo_en` 0→1 (0.02 Hz–1 kHz sweep)

| f | servo off | servo on | Δ |
|---|-----------|----------|---|
| 0.02 Hz | 48.751 dB / +180.00° | 48.517 dB / −166.78° | −0.23 dB, +13.2° lead |
| 1 Hz | — | — | +0.27° lead |
| **20 Hz** | +179.991° | −179.996° | **+0.005° lead, ~0 dB** |
| 1 kHz | +179.550° | +179.551° | ~0 |

The diff-servo high-pass corner sits far below the audio band — enabling servos is safe for phase linearity (+0.005° at 20 Hz, better than the +0.0135° estimate).

### Ablation: `fet_lin` 0→1 (new knob — ideal 14.65 Ω conductance replaces cell FETs)

Δ at 20 kHz: −3e-5 dB / −2.7e-4° — **invisible in small-signal AC** as expected; `fet_lin` is a `.tran`-domain tool (removes CMOS shoot-through + Cbd/Cgd injection on switching edges) for short 1–2k-period debug chunks, composing with `skew_pm=0` for pure-resistive ablation.

Artifacts: `bfdac_revb_ac.cir` (baseline), `bfdac_revb_ac_servo.cir`, `bfdac_revb_ac_fet.cir` + `.raw`/`.log` in `C:/Users/ccros/Documents/LTspice/`. `.noise` line is commented — LTspice batch mode accepts one analysis per run; swap with `.ac` for the noise pass.

## Appendix — artifacts

- Scripts: `C:/Users/ccros/AppData/Local/Temp/t00chk/{chk,ntrans,lf,tf,lf_fit}.py`
- Saved intermediates: `t00chk/{r,ntrans}.npy`; period-averaged traces `t00f_{pad,pan}.npy` in `C:/Users/ccros/Documents/LTspice/`
- `dem[n]` reconstruction verified against `cosim133t00_code.npy` (corr = 1.0000)
- Per-period averaging: ~3,700 raw points per period; period index `k = floor(t/Ts)`, verified against `code.npy` boundaries

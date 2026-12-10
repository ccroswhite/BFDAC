# Rescell HD2 Investigation — Mechanism Report
_Date: 2026-12-14. Companion files: `bfdac_cosim131grx_lin.cir` (the opa_lin=1 deck),
`rescell_score.py` (LP + exact-frequency LS scorer used for all numbers below)._

## TL;DR

The plant carries a **large common-mode even-order distortion (~−77.7 dBc HD2, identical on
both legs)** that leaks into `out_m − out_p` through p/m mismatch at ~**36.7 dB** cancellation
depth, leaving the measured **−114 to −115 dBc differential HD2**. The OPA1612 `tanh` input
pair is **exonerated** (opa_lin=1 left everything unchanged). The driver is upstream and shared:
prime suspect is the cell MOS output-stage conductance (triode/`Ron` curvature) driven by the
common summing-node pulse, or shared `vref_dac`/ferrite-island sag at 2f.

## Measurement chain (all on the same stimulus)

Stimulus: `pwl131gr0` capture, 1,031.25 Hz tone (bin 11 of 65,536 — **non-integer bin over any
shorter window**; integer-bin analysis manufactures spurious harmonics), fund = 24.955 codes =
exactly −1.0 dBFS. Analysis: zero-phase Kaiser-sinc LP (fc = 80/130 kHz, edge trim) + LS fit at
the exact frequency. `tb_noise_waterfall.sv` drove the capture with `.dpd_enable(1'b0)` — no
DPD in the stimulus.

## Runs

| Run | Length | Config | Key output |
|---|---|---|---|
| `bfdac_cosim131grx` | 16,384 per (2.67 ms) | nominal (`mc_en=1`, `skew_pm=20p`, `opa_lin=0`) | HD2 −115.0, HD3 −125.3, HD4 −132, in-band err −143.8 dBc |
| `bfdac_cosim131grx_inl` | 4,224 per | same, DC-stepped codes 0→64 | settled INL pk-pk 0.0003 codes |
| `bfdac_cosim131grx_lin` | 8,192 per (1.33 ms) | `opa_lin=1` + `out_p/m`, `col_p/m` saved | HD2 −114.4, HD3 −126.8 — **unchanged** |

## Evidence chain (what ruled out what)

1. **Ideal popcount reference is clean**: LP-filtered ideal harmonics −152…−162 dBc — no
   stimulus distortion. (Pre-filter is REQUIRED: unfiltered, the integer-quantized reference
   shows fake ~−105 floors.)
2. **HD2 is real & coherent**: −115.0 dBc, stable amplitude AND phase (±0.7°) across halves
   and both LP corners.
3. **Phase = in-phase** (HD2 −179.3°, HD3 +4.9°, HD4 +1.6°): amplitude-domain memoryless-class
   mechanism — NOT edge/timing. `skew_pm`, `C_oss`, `L_iso` dynamics exonerated.
4. **No per-period activity/slope correlation** (act r=0.004, |dcode| r=0.005, clean-act
   regressors null) — transition-count mechanisms ruled out.
5. **Settled-state INL**: pk-pk 0.0003 codes; smooth quadratic bow predicts −121.3 dBc at the
   **correct phase** (~half the amplitude of measured −115) — a real static contribution.
   Predicted from the `h1` hash draws: 0.0004 codes — mc_en verified propagating.
6. **`opa_lin=1` changed nothing** (−115.0 → −114.4, −125.3 → −126.8): `tanh` input pair is
   not the driver. (Caveat for record: `col_p` pulse residual ~7.8 mV pk-pk exists and is
   code-independent — the tanh *could* have contributed, but the linearized run says it doesn't.)

## The smoking gun — single-ended decomposition (lin run)

| Stream | HD2 (dBc vs diff-fund) | HD3 | Notes |
|---|---|---|---|
| out_p | −77.5 | −114.7 | phase +180° |
| out_m | −77.8 | −119.9 | phase ~0° |
| **V_sum** | **−77.7** | −117.0 | ≈ SE levels +6 dB → fully correlated |
| **V_diff** | **−114.4** | −126.8 | = SE HD2 − 36.7 dB cancellation |

- `V_sum` fundamental = 0.000 (p/m gain matched at f0 to the floor) — but HD2 survives at
  −77.7. The CM→diff conversion happens **only at the harmonic**: each leg's HD2 generator is
  common-mode-identical; the residual differential HD2 is set by ~1.4%-equivalent mismatch
  between the two legs' HD2 sources.
- HD3 legs split unevenly (−114.7 vs −119.9) — an odd-path p/m asymmetry rides alongside.

## Mechanism hypothesis (fits every observation)

A **shared nonlinearity acting identically on both legs** — cell push-pull stage voltage-
dependent `Ron` (P/N triode curvature) modulated by the common summing-node/col voltage, and/or
`vref_dac`/per-package ferrite-island sag at 2f — produces big common-mode even-order content;
the ~0.01% resistor / ~5% Ron / skew spreads then convert ~37 dB of it to differential.
Consistent with: in-phase HD2, static-bow contribution at correct phase, no activity
dependence, tanh-independence.

## Proposed next run (needs team sign-off)

**`mc_en=0` 8k variant** (~80 min): prediction — V_sum HD2 stays −77.7 but V_diff HD2
collapses toward floor if mismatch-conversion is the coupling path; if V_diff stays −114,
the mechanism is intrinsically differential. Optionally add `V(vdd_c)`/`V(vref_dac)` saves to
watch island sag at 2f/3f in the same run.

## Appendix — reproducing the numbers

```
python rescell_score.py bfdac_cosim131grx_lin.raw cosim131grx_code.npy 8192 130
```
`rescell_score.py` decimates `.save` traces to per-period averages (exact-boundary
integration), applies `lp_ls.lowpass`, and LS-fits DC+drift+H1..H8 at F0 = 11·Fs/65536.
All harmonic levels are vs the V_diff fundamental.

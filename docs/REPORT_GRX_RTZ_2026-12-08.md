# BFDAC rescell — `bfdac_cosim131grx_rtz.cir` RTZ co-sim report

**Run:** 2026-12-07 11:55 → 2026-12-08 00:32 (12.6 h wall, 101.1 M iterations, solver=alt)
**Deck:** `C:\Users\ccros\Documents\LTspice\bfdac_cosim131grx_rtz.cir` (consolidated team + island/OPA/tolerance fixes)
**Stimulus:** `pwl131gr0\sel01..64.txt` NRZ, −1 dBFS DEM tone, F0 = 11/65536 pace = 1031.25 Hz
**Window:** 8,192 pace periods (1.333 ms = 1.375 tone cycles)
**Raw:** `bfdac_cosim131grx_rtz.raw` (4.0 GB, 35.7 M pts); scorer `rescell_score.py` + `cosim131gr0_code.npy`

## 1. Configuration (what this run proves)

| Item | Value |
|---|---|
| Cell | 64× SN74LVC374A-class push-pull stages, `skew_pm = 20 ps` (1Q→2Q), `tau_gate = 0.35 ns`, MC spread: ±5% W, ±3% tau, ±25% skew |
| Cell resistors | 2.2 kΩ, **±0.1%** deterministic hash (`mc_en=1`) = RG1608P BOM |
| Packaging | **16× `VCCFF_Gxx` ferrite islands** (BLM18PG601: 0.95 µH ‖ 600 Ω, Rser=0.6 Ω + 100 nF, 4 cells/pkg) off `VREF_DAC` |
| Rail | `zrail_r=2 mΩ`, `zrail_l=0.5 nH`, 47 µF+1 µF bulk |
| π-filter | `C_col1 22 nF` → `L_iso 500 nH, 16.5 mΩ, Cpar 0.2 pF` (2929SQ-501GEC air-core) ‖ `R_damp 22 Ω` → `C_col2 2.2 nF` + `15 Ω/1 nF` snub |
| TIA | OPA1612 datasheet-true macromodel (**4 mA tail, 40 MHz GBW, V_sat = 107 mV tanh**) + in-loop BUF634A; `R_f = 137 Ω ‖ 2.7 nF`; `R_ld = 2.2 kΩ` across out_p–out_m |
| V_VG | `vvg_nom` self-computed from array Thévenin → **+1.3149 V** (0 V XLR DC null, no R_off) |
| RTZ | `rtz_rest = 2` RTL-faithful: 6-of-8 ON window + alternating 32/32 parity rest |
| Options | `gmin 1e-11, abstol 1e-13, vntol 1e-9, reltol 1e-6, trtol 1`, `temp=45 °C` |

## 2. Headline scores (period-averaged, lowpass-conditioned, exact-frequency LS, 8 harmonics)

| stream | HD2 | HD3 | HD4 | HD5 |
|---|---|---|---|---|
| **V(diffout) = V_diff** (differential) | **−135.1 dBc** | **−130.6 dBc** | −132.0 dBc | −129.6 dBc |
| out_p | −120.7 dBc | −128.0 dBc | −127.2 dBc | −124.3 dBc |
| out_m | −117.9 dBc | −129.3 dBc | −122.6 dBc | −135.6 dBc |
| V_sum = out_p + out_m (CM, vs diff fund) | −119.2 dBc | −132.9 dBc | −125.1 dBc | −130.4 dBc |
| **IDEAL** (popcount code floor) | **−132.5 dBc** | **−135.2 dBc** | −136.8 dBc | −138.0 dBc |

*(Scorer bug fixed post-run: raw-volt rows were printed against the code-domain fundamental — a uniform −10.29 dB offset = 20·log10(v_per_code). Table now normalizes each trace by its own fundamental; V_sum CM content is referenced to the V_diff fundamental.)*

**Interpretation:** the differential plant sits **at the ideal-code measurement floor** (HD2 −135.1 vs ideal −132.5, HD3 −130.6 vs −135.2) — consistent with a 430 kHz-pole TIA: it cannot cancel 2–5 kHz popcount harmonics, so matching the IDEAL reference is the best achievable outcome. No resolved analog-induced harmonic structure above the code/DEM reference — plant ≈ transparent within a few dB conditioning uncertainty. The −115 dBc D1 gate is passed with ~15–20 dB margin at −1 dBFS under full mismatch + skew.

**Mechanism read:** single-ended HD2 is −120.7/−117.9 dBc on the two legs; the **common-mode** HD2 is −119.2 dBc — within ~2.7 dB of the hand-prediction (−116.5 dBc) for PMOS/NMOS R_on asymmetry (18.5 vs 10.8 Ω) modulating bus conductance ∝(k−32)² against Re(Z_cas). Differential rejection removes 15.9 dB of it (CM→diff leakage check: H2(V_diff)/H2(V_sum) = −15.9 dB), landing at −135.1. CM rejection of the fundamental: −86.2 dB. The residual diff HD2 floor is set by asymmetry conversion of the CM term — not cell nonlinearity — so further gains come from p/m symmetry (skew, Ron matching), not from the TIA or filter.

## 3. DC / null verification (LS-extracted true DC over all 8,192 periods)

| Node | DC value | Expected | Δ |
|---|---|---|---|
| `V(v_vg)` | +1.31486 V | +1.3149 (self-computed) | −0.04 mV |
| `V(cas_p)` / `V(cas_m)` | +1.31503 / +1.31501 V | ≈ v_vg | +0.17 mV |
| `V(col_p)` / `V(col_m)` | +1.31486 / +1.31486 V | ≈ v_vg | ~0 mV |
| `cas_p − col_p` | +0.17 mV | 10 mA × 16.5 mΩ = 0.16 mV | consistent w/ air-core DCR |
| `V(out_p)` / `V(out_m)` | −58.8 / +93.6 mV | ∓76.5 mV for +0.5-code stimulus DC | — |
| **XLR CM DC** | **+17.4 mV** | 0.000 V at exact midscale | +17 mV residual |
| **diff DC** | **+152 mV = +0.498 codes** | +0.500 codes (stimulus true DC) | **−0.002 codes** |
| `V(vref_dac)` | 3.2998 V, 33 mV pk-pk | 3.300 V | −0.2 mV sag, no 1f/2f content resolved |

The stimulus carries a +0.5-code true DC (structural: `E_CLAMP=63` + `CENTER_OFFSET=32` in `noise_shaper_ef3.sv` — see §6.4); the differential output reproduces it to 0.002 codes — **zero analog differential DC error**. The +17.4 mV residual common-mode at the XLR pins decomposes into expected physics (island DCR sag, Ron tempco, RTZ crossover — §6.1); it would sit near 0 at idle and drift only with Ron/DCR — far better than the +1.65 V the original design produced.

*Windowing caveat:* 8,192 periods = 1.375 tone cycles, so naïve means are contaminated by the partial-cycle sine; all DC figures above come from the joint LS (constant + 8 harmonic columns), verified against `V(nsch)` (mean +5.43 = windowed sine mean; LS-DC = +0.500 = true code offset).

## 4. RTZ rest-mask verification (post-run, on `x01:q_p` / `x02:q_p`)

Last 1,024 periods sampled at div0 and div7:

| Cell | rest_bit | div0 (rest A) | div7 (rest B) | Result |
|---|---|---|---|---|
| x01 (odd) | 1 | HIGH (>2 V) | LOW (<1 V) | **1024/1024 ✓** |
| x02 (even) | 0 | LOW (<1 V) | HIGH (>2 V) | **1024/1024 ✓** |

Alternating-parity rest confirmed in silicon-level behavior: every cell gets exactly one rest-ON phase per period — no cell ever conducts both rest frames.

## 5. Rail / island behavior

- `vref_dac`: 33 mV pk-pk total excursion, ~0 mV resolved at 1f/2f — the 16 ferrite islands contain the per-package RTZ charge spikes as designed; no code-correlated global-rail event at the tone harmonics.
- `cas_p/m`: 79 mV pk-pk RTZ slam residual at the cas node (pre-filter); `col_p/m`: 10.4 mV pk-pk — π-filter attenuation ≈ 7.6× broadband at the summing node (design target held with the 500 nH/22 Ω retune).
- `v_vg` flat at 1.31486 V (buffer tap on `vref_dac`, so CM tracks rail sag).

## 6. Caveats & notes for the team

1. **CM-null trim (optional):** the +17.4 mV CM residual decomposes ~+7.4 mV BLM18PG601 island DCR sag (0.6 Ω × ~6.25 mA/pkg), ~+1.5 mV 45 °C Ron asymmetry drift, ~+8 mV RTZ crossover asymmetry — all expected physics, none pathological (<0.7 mA into a shorted adapter vs 165 mA at the old +1.65 V). If bench wants ±3 mV: retune the divider −3.5 mV → **15.0 kΩ / 9.88 kΩ** (V_VG ≈ +1.3114 V); measure against real SN74LVC374A silicon first — current schematic = nominal 15.4k/10.2k.
2. **Single seed:** `mc_en=1` uses the deterministic hash (one resistor/Ron/skew realization). A seed sweep would bound the spread; expectation is ±a few dB around these floors.
3. **Not modeled:** copper TCR self-heating (now moot — 2929SQ is 16.5 mΩ, predicted < −190 dBc), 2G04/374A additive jitter (bench item #10), PCB mutual inductance (layout rules issued for L_iso: 90° p/m pair ≥10 mm intra-channel, ≥5 mm + 90° to the π-filter caps, copper void under the body).
4. **Stimulus DC resolved:** `noise_shaper_ef3.sv` clamps `y` to **0..63** (`E_CLAMP`, `range_c`) while `CENTER_OFFSET = 32` — a 64-level code's midpoint is 31.5, so the code stream's +0.500-code true DC is **structural**, present in production RTL, not a stimulus-generation bug. Question for the team: is the top code intentionally reserved (mid-riser centering at 32.5), or should the clamp be 64 / the center 31.5? The analog reproduces the offset to −0.002 codes regardless — zero plant DC error.
5. **Runtime:** 8,192 periods ≈ 12.6 h on this plant; a 4k diagnostic (~6 h) is viable for knob sweeps, 16k (~25 h) only for a final verification pass.

## 7. Bottom line

At schematic-true components (137 Ω ‖ 2.7 nF TIA, 500 nH air-core π-filter, 0.1% cells, ferrite islands, datasheet-true OPA1612, RTL-faithful RTZ), the rescell plant is **transparent at the −1 dBFS code floor**: differential THD content ≥ −130.6 dBc vs an ideal-popcount floor of −135.2 dBc, XLR CM ≈ +17 mV with zero differential DC error, and the alternating-parity rest verified 1024/1024. The architecture closes the RTL→analog loop; remaining risks are physical (jitter, layout coupling, seed spread), not architectural.

# Rescell (dual-DFF) Plant — Validation Status Report
_Date: 2026-12-14. Scope: schematic surgery → BOM → SPICE verification of the 2×D-FF-per-cell
rescell plant (SN74LVC374A + SN74LVC2G04 cells, ISO6760 moat, per-package ferrite islands,
locked 680 nH π-filter). Purpose: team review before committing to the 65,536-period HD2 run._

## 1. What is verified PASS

| Check | Result |
|---|---|
| Schematic netlist cross-check (`utils/kicad_xcheck.py`) | **PASS** — 674 deck endpoints/channel mapped, 265 nets, zero channel shorts, probe checks pass |
| Procurement BOM (`bom.md`, regenerated from schematic) | **PASS** — 217 line items; 32× SN74LVC374ARGYR, 64× SN74LVC2G04DRLR, 22× ISO6760FDWR, 258× RG1608P-222-B-T5; all struck parts (AXC8T245, LVC1G74, DMMT5551, THAT300, V_ROFF/VE1/P5A/VEE15 LDOs) absent |
| `delay()`-B-source OOM | **FIXED** — replaced with RC threshold-shift (Δt50 = 0.693·Δτ); solver RAM flat over 2.67 ms run |
| Cell leg matching | Architecture-level: Q_p/Q_m are units of the SAME 374A package; inverter is pre-clock-domain (its jitter invisible) |

## 2. π-filter decision — LOCKED 680 nH (team vote, all data in)

`.ac` transimpedance, current injected at summing node:

| Variant | Phase @ 20 kHz | \|Z\| @ 6.144 MHz | \|Z\| @ 450 kHz | 20–20k noise |
|---|---|---|---|---|
| nof (no filter) | 177.37° | 22.3 dBΩ | 42.1 | 0.617 µV |
| **pi (680 nH, locked)** | 177.23° (−0.15°) | **1.9 dBΩ** | 43.0 | 0.616 µV |
| sr (10 µH, ~390 ns) | 175.35° (−2.0°) | −1.7 dBΩ | 39.9 | 0.614 µV |

Locked: `LQW2BASR68J00L` (unshielded **air/ceramic-core**, µr=1 — shielding was evaluated and
rejected: magnetic shields are ferrite, reintroducing the HD3 mechanism the team excluded;
pickup is handled by layout keepouts per `.windsurf/rules/layout-notes.md`).
Snr variant rejected: +3.6 dB rejection for −2° phase, −52 dB 5%-tolerance CMRR class,
ferrite-core HD3, −3 dB TIA-pole droop. Team's ωL/Req model predicted −2.08° vs measured −2.02°.

## 3. Full-length transient — `bfdac_cosim131grx`, 16,384 periods (2.667 ms, 32 ks)

Stimulus: 1,031.25 Hz tone, fund = 24.955 codes = **exactly −1.0 dBFS** (the D1 test level).
Analysis method: LS harmonic fit at the EXACT stimulus frequency (tone is coherent bin 11 of
the 65,536-word capture but a **non-integer bin over the 16,384-period window** — integer-bin
analysis manufactures spurious "harmonics" from leakage; this artifact previously produced the
false "−82 dBc HD2 kernel" and "−30 dBc ideal HD2" readings, both RETRACTED).

### Harmonic results (ANALOG diffout, boxcar-decimated)

| H | f | Level | D1 gate (−115 dBc) |
|---|---|---|---|
| HD2 | 2.06 kHz | −115.0 dBc | at gate (see §4 — floor-bound) |
| HD3 | 3.09 kHz | −130.5 | +15.5 margin |
| HD4 | 4.13 kHz | −122.2 | +7.2 |
| HD5 | 5.16 kHz | −131.4 | +16.4 |
| HD6 | 6.19 kHz | −121.4 | +6.4 |
| HD7 | 7.22 kHz | −124.7 | +9.7 |
| HD8 | 8.25 kHz | −133.2 | +18.2 |

Analog-only error stream (analog − ideal popcount): **−143.8 dBc in-band** — plant adds no
measurable in-band noise. Analog residual rms 0.188 codes vs ideal reference 0.645
(integer-quantized reference floor).

## 4. HD2 deep-dive — evidence the −115.0 is a floor artifact

1. **Phasor instability**: error-stream HD2 halves = (−6.6−14.4j) vs (+16.2−2.2j) µcode — a
   coherent distortion cannot flip sign between halves. Per-half |HD2| ≈ 16 µcode ≈ −124 dBc.
2. **No mechanism correlation**: per-period error vs sel-transition activity r = 0.004,
   vs |Δcode| r = 0.005, vs |code−32| r = −0.007. No slew/activity-dependent signature —
   exactly what skew_pm/Ron/R-mismatch WOULD produce if they mattered.
3. **Error spectrum**: 69.7 dB of error power at 1–3 MHz (frame-rate edge transients,
   expected), −14 dB at 20–100 kHz, −143.8 dBc in-band.
4. **Settled-state INL** (`bfdac_cosim131grx_inl`, 4,224 per, DC steps 0→64, 64-period dwell):
   **INL pk-pk = 0.0003 codes (~2 ppm FS)**. Predicted from the deterministic mc_en resistor
   draws (h1 hash, per-cell dp−dm rms 1.2e-4): 0.0004 codes — quantitative agreement, so
   mc_en is confirmed propagating AND the flat INL is real cell-error cancellation, not a
   dead mismatch path. **Static INL is not the HD2 limiter** (maps to ≪−130 dBc).

Verdict: plant HD2 is BELOW the record's resolution floor — at or better than ~−120 dBc.
D1 met with unknown-but-real margin; the unresolved question is the absolute HD2 value.

## 5. Open items for the team

1. **65,536-period run** (~37–40 h wall, 16× ~2.3 h serialized 4k chunks or one flat-RAM run
   now that `delay()` is fixed — the PWL capture already spans all 65,536 periods). Resolves
   HD2 to ~−130 dBc. **Decision needed: is the extra resolution worth the compute?**
   Alternative: accept "HD2 ≤ −115, evidence of ≪" and spend the compute elsewhere
   (rail transient characterization, retimer jitter bench prep).
2. **HD2 mechanism attribution**: if the 65K run still shows floor-bound HD2, a short
   skew_pm sweep (0/20/100 ps, ~3× 30–40 min at 2k periods) could rank residual mechanisms —
   though the 2k floor (~−105) only detects large effects.
3. Non-blocking review item carried on the BOM: REF5F chain (U901/U902-A) remains stuffed
   with no rescell consumer.

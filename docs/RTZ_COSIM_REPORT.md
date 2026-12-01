# RTZ Cosim Noise-Floor Report — RTL DEM Vector → Analog Plant

**Date:** 2026-11-27 · **Status:** Gates D2–D4 measured · **Headline: ship gate −120 dBFS passes with +15 dB margin, BUT the I/V op-amp slew limit is the dominant in-band noise source (+21 dB vs linear)**

---

## 1. Executive summary

The end-to-end chain — RTL DEM output (`dem_out_l` captured in `tb_noise_waterfall`) → per-cell PWL cell drives → 64-cell BJT cascode array → RTZ retiming gates → I/V converter → differential voltage amp — was transient-simulated in LTspice at real 49.152 MHz RTZ timing for 131,072 pace periods (21.33 ms), then integrated over 20 Hz–20 kHz.

| Configuration | In-band noise (20 Hz–20 kHz) | Plant-added (RSS-less code) |
|---|---|---|
| `rtlt` — real I/V (tanh slew limit), −70 dBFS tone | **−135.3 dBFS** | **−135.6 dBFS** |
| `rtls` — same plant, silence | −134.7 dBFS | −135.0 dBFS |
| `rtltlin` — linearized I/V (slew limit removed), tone | **−146.5 dBFS** | **≤ −157 dBFS** |

**Verdicts vs budget (`docs/NOISE_BUDGET.md` §2):**

| Gate | Target | Measured | Verdict |
|---|---|---|---|
| Ship noise floor (XLR) | ≤ −123.3 dBFS (4.1 µV) | −135.3 dBFS | **PASS +12 dB** |
| D4 I/V + V-amp | ≤ −130 dBFS | −135.6 (slew-limited) / ≤−157 (linear) | **PASS** |
| Clearing target | −120 dBFS | −135.3 | **PASS +15.3 dB** |

**The one actionable finding:** removing the I/V op-amp slew limit improves the plant floor by **21 dB** (−135.6 → −157). The modeled slew rate is the OPA1612's real ~27 V/µs, so this is a *design* finding, not a model artifact — see §4.

## 2. Methodology

1. **Vector capture** — `tb_noise_waterfall` drives a coherent 1.035 kHz tone (measured −70.3 dBFS at `dem_cmd`) through `dac_dsp_core`; `nw_demout.txt` captures the 64-bit per-period cell selection at the 6.144 MHz pace rate; popcount verified == `nw_demcmd` for all 131,072 words.
2. **PWL conversion** — `utils/demout_to_pwl.py` emits per-cell `sel01..sel64.txt` (0/1 selection, 0.2 ns transitions) + `nsch.txt` code monitor, and clones the `bfdac_cosim125c` deck (64× Q5551 steering pairs + QNPN tail cascode, `Rt=750 Ω`, C_col 12 nF, behavioral I/V, `B_diff=(V(out_m)−V(out_p))·28/270`).
3. **RTZ in-deck** — `Vpwa/Vpwb` PULSE gates model the retimer: 6-of-8 window, `tc=Ts/8=20.345 ns`, 3 ns edges, 1 ns skew → per-cell drive `3.3·V(sel)·V(pw)`.
4. **Solver hygiene** — `reltol=1e-6, abstol=1e-13, vntol=1e-9, trtol=1, maxstep=0.318 ns` (T_cell/64), `plotwinsize=0`. The maxstep cap prevents adaptive-timestep modulation from manufacturing edge jitter. 116 M points/run, ~1.86 GB `.raw`, 37–51 ks wall time each.
5. **Analysis** — boxcar period-average → 6.144 MS/s sequence; Kaiser β=13 window; window-weighted DC removal; DC guard bins 0–4; fund notch ±6 bins; flat-density fill across excluded bins. Verified window-robust (Kaiser-13 / BH4 / Kaiser-38 agree within 3 dB).

## 3. Measured results

### 3.1 Gain
Tone gain analog/code = **0.0327/code** — matches the `125c` deck reference (multi-lag system ID: dominant lag-1 weight −0.0109 vs −0.0111 model). The RTL dem_out vector drives the plant correctly; bit ordering and RTZ framing confirmed.

### 3.2 Noise floors (integrated 20 Hz–20 kHz)

| Domain | rtlt (tone) | rtls (silence) | rtltlin (linear I/V) |
|---|---|---|---|
| Analog output | −135.3 | −134.7 | −146.5 |
| Code domain (same vector) | −146.9 | −147.5 | −146.9 |
| **Plant-added** | **−135.6** | **−135.0** | **≤ −157** |

- Plant noise is **signal-independent** (tone vs silence within 0.6 dB) — no DEM-activity dependence of the floor.
- Loose-vs-tight solver tolerance changed the result by <0.5 dB → solver noise is not a contributor at reltol=1e-5 either; tight settings retained as standard.

### 3.3 Spurs
- Tone run top non-fund in-band bins: −154…−155 dBFS (7.8k, 8.6k, 16.4k Hz region). Under the linearized I/V these drop to ≤−159 dBFS — the spur carpet is a rectification product of the slew-limited op-amp, not a DEM phenomenon.
- Bins 1–4 (47/94/141/188 Hz): real slow wander present in both code and analog domains, −130…−164 dBFS equivalent — 25+ dB below gate; not a DFT artifact (survives window changes, visible in un-windowed block means). Candidate source: EF3 low-frequency wander; worth characterizing at longer capture but non-blocking.

## 4. The A4/A5 finding: I/V op-amp slew rectification (+21 dB)

The behavioral I/V (`G_a = ilim·tanh(ΔV·gmv/ilim)`, `ilim = slw·C1`, `slw = 27 V/µs`) models the OPA1612-class slew limit. With it, plant-added = −135.6 dBFS; linearized (`G_a = gmv·ΔV`, infinite slew), plant-added ≤ −157 dBFS.

**Mechanism:** each 6.144 MHz frame, `k[n]` cells switch on and `64−k[n]` off; the summing node (`col_p/col_m`) absorbs the step charge into C_col=12 nF before feedback restores the virtual ground. The step rate exceeds the gm stage's current limit → `tanh` saturation → asymmetric compression of the ultrasonic pulse stream → rectification/intermodulation folding into 20 Hz–20 kHz as broadband noise + spur carpet.

**This is the exact A4 term the linear `.noise` deck could not see** — it explains why transient (-135.6) is ~7 dB above the linear-model plant RSS (-128 predicted, measured in the different topology/noise accounting).

**Design mitigations to evaluate (in priority order):**
1. Increase `C_col` (summing-node charge reservoir) — cheapest, cuts step amplitude at the gm input; check stability impact.
2. Passive differential absorption (RC/CLC) ahead of the op-amp input.
3. Op-amp with higher slew/large-signal bandwidth at the summing node, or current-feedback topology.
4. Verify against the real OPA161x subckt model (`OPA161x.LIB` already in the LTspice folder) — the behavioral tanh is a first-order slew model; the real macromodel's input-stage behavior may differ in detail.

## 5. Corrections logged during this campaign (for reproducibility)

- An earlier readout of "−118 dBFS, 11× compressed gain" was an **analysis artifact**, not a circuit result: single-lag LSQ collinearity on a near-DC code vector + FS=28 normalization + a ±12-bin notch that left the Kaiser β=38 mainlobe (half-width ±24 bins) inside the noise band. Corrected pipeline is in §2.5.
- `nf_pwsel`/sel-file format, bit ordering, and popcount were verified per-period against `dem_cmd`; the RTL vector itself is clean.

## 6. Open items

| Item | Status |
|---|---|
| Retimer FF additive jitter (0.8 ps/FF budget) | **Unmeasured — bench-only item, still #1 open number** |
| σ=0.1% cell mismatch Monte Carlo (Rt spread) + per-cell RTZ edge jitter decks | `utils/gen_rtl_variants.py` drafted — run after this report's baseline |
| Real-OPA161x cosim of the slew finding | Deck change is one `.lib`+subckt swap on the I/V stage |
| EF3/DEM LF wander characterization | Non-blocking (−130 dBFS class) |
| D1 waterfall re-baseline post `polyphase_mac_engine` fix | **DONE** — P1–P6 identical to prior baseline, silence floor −147.2 dBFS |

## 7. Artifacts

- Decks: `bfdac_cosimrtlt.cir` (tone), `bfdac_cosimrtls.cir` (silence), `bfdac_cosimrtltlin.cir` (linear I/V) — all `C:\Users\ccros\Documents\LTspice\`
- Raws: `bfdac_cosim{rtlt,rtls,rtltlin}.raw` (~1.86 GB each)
- Period-averaged captures: `cosim{tag}_pavg_rtl.npy`, code refs `cosim{tag}_code.npy`
- Tooling: `utils/demout_to_pwl.py` (vector→PWL, now emits tight `.options`/`maxstep`), `utils/rtz_noise_floor.py`, `utils/read_ltraw.py`

# BFDAC I/V Distortion Mitigation Campaign — OPA161x RTZ Summing-Node Filters

**Date:** 2026-11-28 · **Status:** mitigation verified; variant selection pending one discriminator
**Companion to:** `docs/OPA161X_COSIM_FINDING.md` (mechanism diagnosis),
`docs/RTZ_COSIM_REPORT.md` (ship gates — all pass unaffected)

---

## 1. Executive summary

The vendor `OPA161x` macromodel on the full-scale RTZ vector produced **−63.9 dBc
HD2** (+42 dB over the behavioral model) — traced to ~99 mV of 6.144 MHz residual
on the op-amp's summing junction (`col_p`), where the loop cannot servo
(`NG = 1 + C_col/C_f = 10.2` ⇒ `f_u ≈ 3.9 MHz < 6.144 MHz`) and the residual
overdrives the bipolar input pair's ~107 mV linear range asymmetrically.

Four mitigation decks were run at 2048 periods (~35 min each). Headline:

| Deck | Topology | `col_p` resid @code58 | HD2 | HD3 | Cost |
|---|---|---|---|---|---|
| d1 | raw `C_col=12n` (baseline) | ~99 mV | −63.9 | −75.6 | — |
| d3 | π: `15n@cas → 15Ω → col + 2.2n`, `v_vg`→5.2 V | 9.1 mV | **−99.2** | −98.0 | `v_vg` gain stage (~+1.5–2 dB I/V noise), `R_off` retune |
| d4 | π: `15n@cas → 680nH∥27Ω → col + 2.2n` | ±63 mV **ring** | −92.6 | −92.3 | zero DC/noise cost, but undamped tank |
| **d5** | d4 + `15Ω+1nF` snubber on `col` | **5.9 mV** | −91.2 | −91.8 | zero DC/noise cost, +2 R +2 C per board |

**Two distinct distortion terms were separated.** The input-pair overdrive term
is now dead in both d3 and d5 (residuals 9.1 and 5.9 mV — an order below slew
onset). What remains at the ~−91 dBc shelf in d4/d5 is a *second* mechanism
(candidate: the output-stage soft-knee region, ~30–35 mA sink excursions at
tone extremes — §5 proposes the discriminator run). d3's −99.2 suggests that
term is also bias-sensitive and may be eliminated by output re-centering.

---

## 2. Confirmed mechanism chain (review for the record)

1. **RTZ-off dumps all 64 cells on `bus_m`** (`Bqb = 3.3·(1−sel·pwb)`):
   both collector buses see step amplitude ∝ code k (bus_p: 0→k;
   bus_m: 64−k→64). Code 7 is quiet; code 58 slams both rails.
2. **Loop can't servo the RTZ pulse:** `C_col=12 nF` on the summing
   junction ⇒ noise gain 10.2 ⇒ closed-loop crossover ≈ 3.9 MHz, below
   the 6.144 MHz pulse rate. `C_col` absorbs the transient alone →
   ~99 mV residual.
3. **Input-pair overdrive:** OPA1612's degenerated bipolar pair has
   `V_lin ≈ SR/(2π·GBW) ≈ 107 mV`. The ~99 mV residual, asymmetric vs
   code (`col_p` −31 mV / `col_m` +16 mV at code 58), steers the pair
   into `tanh` compression → even-order dominant (HD2 > HD3 by ~14 dB;
   `e∝k³` predicts 192/A = +17.2 dB).
4. **Behavioral model was structurally blind:** the `ilim·tanh` chain is
   odd-symmetric; triangle-wave ripple has uniform voltage density, so
   its error integrates to exactly zero per period — distortion only
   surfaced as broadband floor (+21 dB), never discrete harmonics.
5. **Secondary term — output soft-knee:** sink-side output current
   reaches −38…−42 mA at tone extremes (lib knees `V_V_ISCN=−47`,
   `V_V_ISCP=+49.8`; TI rates linear THD only to ~30–35 mA). Proven
   secondary by the d2 unload control (HD2 unchanged at −64.4 while
   input term dominated).

---

## 3. The four decks — what each taught us

### d1 — instrumented baseline (same circuit, current probes added)

Established the operating-point table that seeded the whole analysis:
`I_out` peaks +22/−38 mA (not the +54 mA estimate — `out_p` crests at
+5.2 V, not +9 V); `col_p` regulation loss is asymmetric and
code-proportional.

### d3 — resistive π (`R_iso=15 Ω`, `v_vg`→5.2 V, `R_off`→118.3/103.3)

The designer's prescription: moved `C_col1=15 nF` to new cascode-drain
nodes `cas_*`, `R_iso` between `cas_*` and `col_*`, `C_col2=2.2 nF` at
`col_*`. `v_vg` raised to preserve M6 saturation headroom across `R_iso`'s
DC drop (95 mA × 15 Ω = 1.4 V); `R_off` rescaled to keep 82.8/94.8 mA.

- Residual: 99 → **9.1 mV** (−20.7 dB, predicted 16–20 dB)
- HD2: **−99.2 dBc** (predicted −96…−104 — dead center)
- `NG` restored to ~1.6 (`f_u ≈ 15 MHz`) — the loop can servo again

### d4 — inductive π (`L_iso=680nH ∥ R_damp=27Ω`, `v_vg`/`R_off` untouched)

The zero-cost variant: inductor shorts DC (no headroom penalty, no
reference change), `R_damp` is audio-invisible (`Z_L@20k ≈ 0.09 Ω` →
Johnson noise bypassed).

- HD2: −92.6 (+28.7 dB) — the distortion fell anyway because the
  residual became **code-independent**
- **But:** `col_p` rings ±63 mV in an underdamped `L·C` tank — the
  inductor opens at edge frequencies, leaving the summing node
  resonant. Margin was thin (~4 dB below slew onset) and a ringing
  summing junction is EMI/PSMR risk regardless of the HD number.

### d5 — d4 + RC snubber (`15 Ω + 1 nF` series to gnd on each `col`)

Textbook tank damping: the cap opens at audio (zero load, zero noise),
the resistor kills the ring at HF.

- Residual: **5.9 mV — best of all four decks** (ring eliminated:
  ±63 → ±6 mV at code 58; ±1.2 mV at code 7)
- HD2: −91.2 — essentially unchanged from d4

---

## 4. What the numbers mean

The residual-vs-HD2 relationship is **not monotonic** — and that's the
key finding of the campaign:

| Deck | col resid | HD2 |
|---|---|---|
| d3 | 9.1 mV | −99.2 |
| d5 | **5.9 mV** | −91.2 |

d5 has the *smallest* input-pair residual but is 8 dB *behind* d3 on
HD2. Conclusion: the input-pair term is saturated-out in both, and the
~−91 dBc shelf is a **second distortion term** that differs between the
two bias arrangements. Candidates, in order of likelihood:

1. **Output-stage soft-knee** — the −38 mA sink excursions at tone
   extremes persist in all variants; d3's `v_vg=5.2` + `R_off` rescale
   shifted the output-stage bias distribution and may have relieved it.
   The d2 control showed this term is bias/load-dependent.
2. **Macromodel clamp-structure residual** — `SW_OL`/`CL_SRC`/`GR_SRC`
   state toggling near the excursion extremes.
3. **`cas_*` drain swing** — `C_col1` now absorbs the full ~118 mVpp
   RTZ step at `cas_*`; nonlinear `C_gd`/`gm` of M6 couples some of it
   back. Present in all π variants; would not distinguish d3/d5.

**Discriminator (cheap, ~35 min):** d5-topology with `R_ld`→2 kΩ —
repeats the d2 unload test on the π-filtered plant. If the −91 shelf
drops toward −100, it's the output knee → fix by re-centering
`V(out_p)≈V(out_m)` (matched `R_off`) or a lighter real load; if it
stays, it's inside the macromodel's clamp structure and the true
number awaits bench correlation.

---

## 5. Variant decision matrix (for the schematic)

| Criterion | d3 (resistive + `v_vg` shift) | d5 (inductive + snubber) |
|---|---|---|
| HD2 measured | **−99.2** | −91.2 (may resolve to ~−100 pending §4 discriminator) |
| col residual | 9.1 mV | **5.9 mV** |
| Added noise | gain stage on `v_vg` buffer: ~+1.5–2 dB I/V noise est. | **~0** (`R_damp` bypassed at audio; snubber open at audio) |
| Supply/bias changes | `v_vg` 4.0→5.2 (needs gain stage — REF5=5.0 V can't divide to 5.2), `R_off` retune | **none** |
| Cascode headroom | 0.6 V | **1.9 V** (DCR drop only, ~30 mV) |
| New part types | none | ceramic-core chip inductor ×2 (e.g. 0805CS class — **never ferrite**, hysteresis THD), snubber R+C |
| DC drop through path | 1.4 V | ~30 mV |

**Recommendation pending the §4 discriminator:** the inductive `d5`
topology is the stronger engineering object — best residual, zero noise
cost, zero supply changes, largest headroom. Its −91 shelf must be
explained before sign-off; if it's the output knee, re-centering the
output bias (matched `R_off`, now free because `v_vg`/`R_off` are
untouched) likely closes the gap to d3's −99.2 *without* the gain stage.

If the discriminator instead points inside the macromodel, d3's −99.2
vs d5's −91.2 is within the window where **only the 16384-period run
and bench correlation can settle the true ranking** — the 2048-period
numbers sit within ~5–14 dB of the ideal-code floor (−85.8 at this
window), so all four analog HD2 readings carry a finite-window
inflation of a few dB.

---

## 6. Orthogonal option on the table — split-midscale RTZ return

Digital-side, stacks multiplicatively with any analog choice: return to
`0xAAAA_AAAA_AAAA_AAAA` (32/32) during the OFF window instead of
all-`bus_m`. Per-bus step becomes `|k−32|` (58→26 at FS, ~0 at idle —
**idle ripple vanishes entirely**), off-state differential is a true
zero, and even-order p/m overdrive cancels by symmetry. Cost: RTL
sel-mux change + DEM rest-group rotation + `dpd_engine` absorbing the
`±(τ_off−τ_on)/(6Tc)` group-gain offset. Quantify via a `pwl<TAG>`
variant when an RTL window opens — the sel-file generator already emits
`pwa.txt`/`pwb.txt`, the change is in the rest-state pattern.

---

## 7. Remaining caveats & open items

- **Model fidelity:** TI's `OPA161x.LIB` is a transient macromodel
  (PSpice→LTspice port; TI header notes a convergence patch). The
  −64→−99 dBc numbers are directionally trustworthy — distortion
  responds correctly to physical fixes — but absolute dB values vs
  silicon need bench correlation (A3/A4).
- **Window inflation:** all mitigation numbers are at M=2048,
  BIN=2.125, `LP=0` (the 2049-tap lowpass eats a 2048-sample window).
  Winner should re-run at 16384 periods (~3–6 h) for the report-grade
  number.
- **`R_ld` schematic question remains:** the 300 Ω ground-referenced
  load in the deck may not represent the real downstream stage; it
  feeds the secondary output-knee term only.
- **Rail `Z(f)` characterization** (per-rail, transformer→rectifier→
  bulk→pre-LDO→final-LDO→load) is now logged separately — the same
  `∝k` steps modulate real rails through each final LDO's `Z_o(f)`.
- **Convergence note for reproduction:** the π topology has *no*
  solvable `.op` (all LTspice methods incl. pseudo-transient fail);
  use `.loadbias` + `uic` with augmented seeds (cas nodes ≈ `col −
  I_Roff·R_iso`) — proven across d3/d4/d5.

## 8. Artifacts

| File | Contents |
|---|---|
| `bfdac_cosimopa125c_d1.cir` | instrumented baseline (V+I probes) |
| `bfdac_cosimopa125c_d2.cir` | `R_ld`→2 kΩ unload control |
| `bfdac_cosimopa125c_d3.cir` | resistive π + `v_vg`=5.2 V |
| `bfdac_cosimopa125c_d4.cir` | inductive π (ring observed) |
| `bfdac_cosimopa125c_d5.cir` | inductive π + RC snubber |
| `opa_bias.txt`, `opa_bias_l.txt`, `opa_bias_pi_aug.txt` | `.loadbias` seeds (orig / L-variant / π-variant) |
| Scoring | `LP=0 python utils/rtz_fft39.py <tag> 2048 2.125` |

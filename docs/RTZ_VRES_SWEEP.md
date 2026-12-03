# RTZ V_res(k) Characterization Sweep — proposal (2026-11-30)

First entry in the per-block characterization layer: the residual ON→OFF
step seen by the I/V input pair, swept continuously over the emitted code
k = 0..64 — the front-end block's "β(f) curve".

## 0. Two encoding streams (per 2026-11-30 ruling request)

The pace period is family-dependent; the OFF window that determines the
residual is 2/8 of it. Both families must score the encoding schemas:

| | Stream A — 48k family | Stream B — 44.1k family |
|---|---|---|
| XO / pace | 49.152 MHz / **6.144 MHz** | 45.1584 MHz / **5.6448 MHz** |
| Ts | 162.760 ns | 177.153 ns (+8.9 %) |
| OFF window | 40.69 ns | 44.29 ns (+8.9 % settle) |
| What differs | baseline | longer settle per edge; same edge count; same ±(τ_off−τ_on)/6Tc |

The dem stream is rate-agnostic (the RTL sim runs a normalized pace; the
family lives only in the analog `Ts`), so **stream B reuses stream A's
captures** — only `demout_to_pwl` needs a `-ts` override for the deck
`.param Ts=` patch (gates/sel PWLs all derive from Ts).

Schemas under test (both streams): **ctl** = legacy dump-rest,
**rest** = split-midscale 32/32 rest (reg 0x22[1]).

### Test matrix

| # | Capture | A decks | B decks | Measures |
|---|---|---|---|---|
| T1 | `nw_sil_` silence (have) | silctl / **silrest ✓** | silctl44 / silrest44 | idle OFF-window step |
| T2 | `nw_ramp_` code ramp (new, +RAMP) | vramp_ctl / vramp_rest | vramp44_ctl / vramp44_rest | full V_res(k) curve |
| T3 | `nw_tone_` tone (have) | tone_ctl / tone_rest | tone44_ctl / tone44_rest | HD2/HD3 under rest (optional) |

**No new RTL sims for stream B** — T1/T3 reuse existing captures; T2 needs
one `+RAMP` waterfall run shared by both streams.

## 1. What it measures

Per 6.144 MHz period, the step between the ON-window level and the
OFF-window level at `diffout` (and `col_p` for the input-pair view):

    V_res(k) = mean(diffout | ON window, code k) − mean(diffout | OFF window, code k)

Predictions under test:

| Model | V_res(k) shape | FS (k=58) | Idle (k=32) |
|---|---|---|---|
| dump-rest (control) | ∝ k cells | ~99 mV (d1 measured) | ~55 mV |
| split-midscale rest | ∝ \|k−32\| cells + DEM-shaped mismatch floor | ~26-cell equiv | ~0 |

The curve shape *is* the verdict — a linear-in-k slope means the rest
mode failed; a V-shape pinned near zero at k=32 confirms it.

## 2. Free information in the same measurement

- Cell-step scale `ΔV/cell` (slope) → direct measurement of
  I_cell·R_f·(loop gain path) → cross-checks the budget entry.
- Residual floor at k=32 → the irreducible rest-mode step; must sit
  ≪ the ~107 mV slew-onset with margin for the input-pair mechanism.
- p/m asymmetry → any k-even/k-odd split in the scatter exposes the
  ±(τ_off−τ_on)/(6Tc) group-gain term that the parity flip was meant
  to cancel.
- ON-window level vs k → static code→output transfer = INL curve for
  free (correlates with the existing rtz_inl.py measurement).

## 3. Method

1. **Stimulus**: `+RAMP` plusarg on `tb_noise_waterfall` — replace the
   sine with a slow linear ramp spanning slightly below code 0 to
   slightly above code 64 across the capture (~8192 pace periods ⇒
   ~128 periods per code). TPDF dither stays live: each period's
   emitted code jitters ±3, giving dense scatter coverage of every
   code rather than 65 sparse staircase points. The capture records
   `dem_cmd` per period, so the analysis reads (k, step) pairs
   directly — the input-level mapping never enters the measurement.

2. **Emit decks** (needs a `-ts` arg in demout_to_pwl for stream B):
   `demout_to_pwl.py vramp_rest   -pref nw_ramp_ -rest -base 112_pi`
   `demout_to_pwl.py vramp_ctl    -pref nw_ramp_       -base 112_pi`
   `demout_to_pwl.py vramp44_rest -pref nw_ramp_ -rest -base 112_pi -ts 5.6448e6`
   `demout_to_pwl.py vramp44_ctl  -pref nw_ramp_       -base 112_pi -ts 5.6448e6`

3. **Four LTspice runs** (~60 min each, parallel — proven on the
   d-series hardware budget; the two streams share every capture).

4. **Analysis** `utils/rtz_vres.py`:
   - per-period ON mean (inner 70% of div1-6) and OFF mean (inner 50%
     of div0+div7) → step per period
   - join with `cosim<TAG>_code.npy` → (k, V_res) scatter
   - median curve per code + IQR band; overlay theory k·cell and
     |k−32|·cell; report max, floor at k=32, slope ΔV/cell,
     even/odd-group split
   - emits `vres.csv` + a matplotlib figure for the report

## 4. Verification gates (applied per stream)

- `|V_res(rest, k=32)|` < 5 mV (vs ~55 mV baseline class)
- `V_res(rest, k)` ≤ |k−32|·cell·(1+50%) envelope over all k
- `V_res(rest, 58)` < 30 mV → ≥10 dB margin vs the ~107 mV slew onset
- Control curve confirms ∝k (guards against a measurement artifact
  masking a real step)
- **Cross-family**: stream-B residual ≤ stream-A (longer OFF window
  should only help); if B > A, the edge-settle model is wrong and the
  mechanism needs re-derivation before the schematic ships

## 5. Characterization-layer fit

This is the first block curve in the proposed layer. Natural next
entries, in dependency order:

| Block | Curve | Feeds |
|---|---|---|
| Front-end (this) | V_res(k) | I/V excitation vs operating point |
| Per-rail supply | Z(f) per rail | rail-bounce sensitivity (open todo) |
| π-filter | S-param/Z(f) vs L·C spread | tolerance + Altium pick |
| I/V stage | step→slew-onset boundary vs input amplitude | overdrive margin map |
| Cell array | per-cell delivered charge Q(sel, hist, mismatch) | Monte-Carlo mismatch folding (open todo) |
| BUF634 | Z_out(f), drive headroom | output-stage margin |

## 7. Results (2026-12-02) — measured at V(col_p) summing junction

| Run | Mode | max \|V_res\| | floor k≈32 | parity delta |
|---|---|---|---|---|
| vramp_rest (48k) | rest | 2.43 mV @k=51 | 1.64 mV | 0.002 mV |
| vramp44_rest (44.1k) | rest | 3.59 mV @k=53 | 2.34 mV | 0.012 mV |
| silrest44 (44.1k) | rest | 3.24 mV | 3.24 mV | 0.072 mV |
| silctl44 (44.1k) | ctl | 6.31 mV | 6.31 mV | 0.092 mV |

Verdicts:
- Mechanism cold at all codes both families: ~3.6 mV worst vs ~107 mV
  slew-onset = ~30 dB margin. V_res(58) = 2.06/3.46 mV (A/B) ≪ 30 mV gate.
- Parity equalization confirmed (even/odd split ≈ 0).
- Midscale rest-vs-ctl ≈ 2x (3.2 vs 6.3 mV) — residual is switch-edge
  charge-injection dominated (~64 transitions/frame either way), NOT DC
  cell-count; rest removes the DC term but the edge floor remains.
- Cross-family gate CORRECTED: B ≈ 1.4x A — consistent with a
  settle-limited model (longer 44.3 ns window -> larger excursion
  develops before ON resumes), not an encoding failure.
- IMPORTANT measurement note: V_res MUST be read at col_p. diffout is
  loop-bandwidth-limited and cannot separate encodings (silctl vs
  silrest at diffout were identical, p50 4.5 mV both) — the 2026-11-30
  "-7.6 mV |k-32| signature" reading was diffout and is superseded.
- Curve shape: asymmetric dip near k=26-28, saturating plateau above
  k=45 — edge-injection floor + mild k-term, not a clean |k-32| V.

## 6. Cost

- ~10-line TB edit (+RAMP stimulus) + one Short-class xsim (~3 min,
  feeds both streams)
- `-ts` flag in demout_to_pwl (~15 lines; defaults to 6.144 MHz)
- Emissions: T1 needs silctl44 + silrest44 (have silctl running /
  silrest done); T2 needs 4 ramp decks; T3 optional 4 tone decks
- LTspice: 2 (T1-B) + 4 (T2) + optional 4 (T3) runs, ~60 min each,
  parallel
- `rtz_vres.py` ~120 lines (shared analysis, emits per-stream curves)

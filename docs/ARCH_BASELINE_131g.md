# ARCH_BASELINE_131g — parked architecture snapshot

Frozen reference for the current-cell architecture at its calibrated best.
Return point if alternate-architecture exploration does not produce a
compelling improvement.

## Final measured numbers (TI OPA161x plant, -1 dBFS 1.03 kHz, M8192 gate)

- Worst harmonic: **-114.4 dBc** (`131gk3t`, 169-term kernel + closed-loop
  residual feedback); static-LUT-only: -107.7 (`131gsct`)
- THD+N composite (harmonics + tran residue + .noise floor):
  **-110.8 dB0 = 0.00029%** — same class as dCS Vivaldi APEX measured 0.00026%
- Noise (TI .noise, NSEL16-64): 206.9-210.3 nV 20Hz-20k = -129.6..-129.5 dB0;
  XLR floor ~2.4 uV = -128.0 dBFS
- MC yield (shared golden LUT, uncalibrated): ~67% at -115

## Mechanism map — what generates the residual

CONFIRMED in signal path: Q4 tail / c_s common node (ideal-tail swap moved
HD2 8dB; all OP-breaking probes were c_s/tail). Residual is state-dependent,
input-invariant (closed-loop feedback bought 0.1dB), I/V-invariant (~1.5dB
under Rf-150 and +20dB loop gain), 65% not Volterra-expressible.

EXONERATED: cascode Cgd nonlinearity, Cjo, steering-pair Re curvature,
I/V topology, summing-node excursion.

UNTESTED: pad/bus shared-path modulation (Rpad probe broke OP), casb bias.

## Reproduction

- Plant: `patch_opa_ti` on `gen_cosim41` decks; gate deck = `131gk2t` recipe
- LUT: `cosim131lutTI`; kernel: `cosimtic3jq15c4w3` (169-term, QL15/CL4)
- Closed loop: `utils/dpd_errpass.py` + `dpd_volt ERRF=<tag>`
- Scoring: `utils/rtz_fft39.py <tag> 8192 1.375`

## Where the architecture stands

Shippable at dCS-class THD+N. To exceed it needs a cell-side change: active
c_s clamp (regulated tail / emitter-follower bias) or a different cell
architecture entirely. The hardware DPD ROM is bounded at 39 terms/lag<=6
(`dpd_lag_rom.svh`) — the 169-term kernel is sim-only until the ROM is
extended (hist already reaches lag 16).

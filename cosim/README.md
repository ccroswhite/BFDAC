# BFDAC Co-sim Campaign (Rev B) — LTspice decks, stimulus, analysis

Everything needed to run the remaining co-sim simulations on any machine
(local Windows + LTspice, or Linux EC2 + Wine). No absolute paths — decks
reference `pwl<TAG>/` dirs relative to the deck file's directory.

## Layout

```
decks/          .cir decks (26)
  bfdac_cosim133.cir        base/master deck (all knobs: fet_lin, skew_pm,
                            opa_lin, mc_en, servo_en; meas watchdogs)
  bfdac_cosim133t.cir       monolithic full-stream deck (131072 periods)
  bfdac_cosim133t00..t15.cir  chunked campaign decks (8192 rec + 128 warm)
  bfdac_abl_{base,skew0,fetlin,opalin,mc0}.cir  2048-period ablation set
  bfdac_revb_ac{,_servo,_fet}.cir              .ac companion decks
scripts/
  fit_residual.py   locked residual pipeline (intercept+FIR+trapz; VALIDATED
                    against t00: -0.533 mcodes / 1.0030 / -137.0 dBFS)
  gen_abl133.py     ablation deck generator (writes into decks/)
  run_fleet.sh      concurrency-limited batch runner
  ec2_setup.sh      Debian/Ubuntu provisioning (wine64 + python3 + numpy)
stimulus-src/     RTL capture streams consumed by utils/demout_to_pwl.py
  nw_demcmd/demout.txt      noise-waterfall stream, 131072 periods (t00-t15)
  n20k_demcmd/demout.txt    peak-excursion tone, 8192 periods (codes 5-60)
  nw_ramp_demcmd/demout.txt ramp sweep, 8192 periods (codes 7-62)
models/
  OPA161x.LIB       TI OPA161x vendor model (anchor-deck variant)
  buf634a_a.lib     TI BUF634A PSpice model (anchor-deck variant)
utils/ (repo root)  demout_to_pwl.py  stimulus generator (supports -out)
                    read_ltraw.py    .raw parser used by fit_residual.py
```

## Stimulus regeneration (seconds, replaces ~170 MB of pwl* dirs)

```bash
cd BFDAC
mkdir -p cosim/run && cp cosim/decks/*.cir cosim/run/   # base deck + sim copies
for n in $(seq 0 15); do
  python utils/demout_to_pwl.py 133t$(printf %02d $n) -base 133 \
      -tb cosim/stimulus-src -out cosim/run -skip $((n*8192)) -m 8192 -warm 128
done
# peak-excursion chunk (single deck, codes 5-60; -warm 128 keeps the t=0
# .ic collapse out of .raw via circular pre-roll + Tstart=20.83us):
python utils/demout_to_pwl.py 133n20k -pref n20k_ -base 133 \
    -tb cosim/stimulus-src -out cosim/run -warm 128
```

This emits `cosim/run/pwl133tNN/`, `cosim/run/cosim133tNN_code.npy`, and
regenerated `bfdac_cosim133tNN.cir` decks (equivalent to the staged ones).

## Running (Linux + Wine)

```bash
# one-time
bash cosim/scripts/ec2_setup.sh
# scp LTspice install dir over, e.g. /opt/ltspice/LTspice.exe
export LTSPICE="wine /opt/ltspice/LTspice.exe"

# correctness gate vs known Windows results BEFORE any big run:
cd cosim/run && $LTSPICE -b ../decks/bfdac_revb_ac.cir
#   expect GD 1249.43 ns flat, phase dev -0.0001 deg @20k, droop -0.0177 dB

# then the fleet (maxpar = vCPUs/2):
../scripts/run_fleet.sh . 8 ../decks/bfdac_cosim133t0{2..9}.cir \
                             ../decks/bfdac_cosim133t1{0..5}.cir
```

## Analysis

```bash
python cosim/scripts/fit_residual.py <run>/<name>.raw <run>/cosim133tNN_code.npy
# ablation decks use t00's code vector, first 2048 entries:
python cosim/scripts/fit_residual.py <run>/bfdac_abl_base.raw \
    <run>/cosim133t00_code.npy --nrec 2048
```

Reports per saved trace: DC intercept (mcodes), FIR gain, residual RMS,
in-band (20 Hz-20 kHz) residual + dBFS, bins 1-3; `out_cm` stats.

## Key .raw / solver facts

- `.raw` time axis is SHIFTED to 0 when `.tran Tstart>0` — all `.meas`
  FROM=/AT= already use the shifted axis.
- `numdgt=15` writes float64 traces; `solver=alt`, `trtol=1`.
- Do not edit any analog element in t02-t15 — observation-only probes keep
  diffout stitch-compatible with t00/t01 (see campaign notes in
  docs/COSIM133_T00_INBAND_RESIDUAL.md).
- LTspice batch mode: one analysis per run (`.ac` xor `.noise` xor `.tran`).

## Vendor-model anchor deck (TODO)

`models/` has the real TI parts. The vendor variant deck is not built yet —
pin-map wiring against the behavioral `OPA1612A`/`BUF634A` subckts is a
deliberate step, planned for one peak-excursion chunk (n20k, 4-8k periods).

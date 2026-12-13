# fit_residual.py — locked COSIM133 residual pipeline (COSIM133_T00_INBAND_RESIDUAL §5-7).
#
# Exact reproduction of the validated t00 analysis:
#   pa_d[k]   = np.trapezoid(v, t) / (t_last - t_first) over period bin floor(t/Ts)=k
#               — trapezoid normalized by the ACTUAL point span, not Ts; the
#               ~0.01% adaptive edge-cluster span error is code-correlated and
#               inflates the residual ~400x if Ts is used instead.
#   regressor = exact integer cosim*_code.npy - 32 (never analog V(nsch))
#   model     = 161-tap FIR (lags 0..160) + explicit DC intercept column;
#               valid rows k = 161..N-1 (wrapped lags discarded)
#   dBFS      = 20*log10(bandrms/32); bandrms = sqrt(2*sum|F[m]/N|^2), m = 20..20kHz
#   bins      = |rfft(r*blackman)|^2/N^2*2  (blackman-windowed bin power)
#
# Validated on t00: intercept -0.533 mcodes, FIR gain 1.0030, resid 1.6e-5 codes,
# in-band -137.0 dBFS, bins1-3 = 6e-13/2.7e-12/2.6e-12.
#
# Usage:
#   python fit_residual.py <raw> <code.npy> [<raw2> ...] [--nrec N] [--vars diffout,iv_diff]

import os
import sys
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "utils"))
from read_ltraw import read_raw          # noqa: E402

trapz = getattr(np, "trapezoid", None) or np.trapz

TS      = 1.0 / 6_144_000
FS      = 6_144_000
H       = 161                           # FIR taps (lags 0..160); rows start at k=H
BAND    = (20.0, 20_000.0)
SIG     = ("diffout", "iv_diff")        # FIR+intercept fit
CM      = ("out_cm",)                   # stats only


def period_mean_exact(t, v, nper, t0=0.0):
    """Exact (1/Ts) integral over [t0+k*Ts, t0+(k+1)*Ts] via piecewise-linear
    antiderivative evaluated at the grid boundaries. Replaces the floor(t/Ts)
    binning + per-bin trapz, whose un-interpolated boundary slivers jitter
    the integral centroid by ~50-65 ps and inject slope-proportional error
    (the n20k +9..16 dB extraction noise)."""
    keep = np.empty(len(t), dtype=bool)
    keep[0] = True
    keep[1:] = np.diff(t) > 0.0
    t = t[keep]
    v = v[keep]

    tg = t0 + np.arange(nper + 1, dtype=np.float64) * TS
    if t[0] > tg[0] + 1e-12 or t[-1] < tg[-1] - 1e-9:
        raise SystemExit(
            f"raw span [{t[0]:.9e}, {t[-1]:.9e}] does not cover [{tg[0]:.9e}, {tg[-1]:.9e}]")
    tg = np.clip(tg, t[0], t[-1])

    F = np.empty_like(t, dtype=np.float64)
    F[0] = 0.0
    F[1:] = np.cumsum(0.5 * (v[:-1] + v[1:]) * np.diff(t))

    j = np.clip(np.searchsorted(t, tg, side="right") - 1, 0, len(t) - 2)
    alpha = (tg - t[j]) / (t[j + 1] - t[j])
    vg = v[j] + (v[j + 1] - v[j]) * alpha
    Fg = F[j] + 0.5 * (v[j] + vg) * (tg - t[j])

    return np.diff(Fg) / TS


def period_mean_trapz(t, v, nper):
    """Exact t00 extraction: bin by floor(t/Ts), trapz / actual span."""
    k = np.clip((t / TS).astype(np.int64), 0, nper - 1)
    order = np.argsort(k, kind="stable")
    kk, tt, vv = k[order], t[order], v[order]
    starts = np.flatnonzero(np.diff(np.r_[-1, kk]))
    ends = np.r_[starts[1:], len(kk)]
    pa = np.zeros(nper)
    for i, (s, e) in enumerate(zip(starts, ends)):
        pa[i] = trapz(vv[s:e], tt[s:e]) / (tt[e - 1] - tt[s]) if e - s > 1 \
            else (vv[s] if e > s else np.nan)
    return pa


def bandrms(sig, lo=BAND[0], hi=BAND[1]):
    F = np.fft.rfft(sig)
    f = np.fft.rfftfreq(len(sig), 1.0 / FS)
    m = (f >= lo) & (f < hi)
    return np.sqrt(2 * np.sum(np.abs(F[m] / len(sig)) ** 2))


def bins13(r):
    psd = np.abs(np.fft.rfft(r * np.blackman(len(r)))) ** 2 / len(r) ** 2 * 2
    return psd[1], psd[2], psd[3]


def fit(x, y):
    X = np.stack([np.roll(x, i) for i in range(H)], axis=1)[H:]
    yv = y[H:]
    Xi = np.column_stack([X, np.ones(len(yv))])
    coef, *_ = np.linalg.lstsq(Xi, yv, rcond=None)
    r = yv - Xi @ coef
    return coef[:-1], coef[-1], r


def analyze(raw_path, code, nper, want):
    names, data = read_raw(raw_path)
    nper_data = int(round((data[0][-1] - data[0][0]) / TS))
    if nper > nper_data:
        raise SystemExit(
            f"{os.path.basename(raw_path)}: raw has {nper_data} recorded periods "
            f"but code vector/nper={nper} — pass --nrec {nper_data}")
    out = {}
    for v in want:
        key = f"V({v})"
        if key not in names:
            continue
        pa = period_mean_exact(data[0], data[names.index(key)], nper)
        if v in SIG:
            h, c, r = fit(code[:nper] - 32.0, pa)
            ib = bandrms(r)
            out[v] = dict(intercept=float(c), gain=float(np.sum(h)),
                          resid=float(r.std()), ib=float(ib),
                          ib_dbfs=float(20 * np.log10(ib / 32)),
                          b13=bins13(r))
        else:
            out[v] = dict(mean=float(np.mean(pa)), pp=float(np.ptp(pa)),
                          std=float(np.std(pa)))
    return out


def main():
    pos, skip = [], False
    for a in sys.argv[1:]:
        if skip:
            skip = False
            continue
        if a in ("--nrec", "--vars"):
            skip = True
            continue
        if not a.startswith("-"):
            pos.append(a)
    nrec = 0
    want = list(SIG) + list(CM)
    if "--nrec" in sys.argv:
        nrec = int(sys.argv[sys.argv.index("--nrec") + 1])
    if "--vars" in sys.argv:
        want = sys.argv[sys.argv.index("--vars") + 1].split(",")
    code = np.load(pos[1]).astype(float)
    for rawf in [pos[0]] + pos[2:]:
        n = nrec or len(code)
        print(f"== {os.path.basename(rawf)}  (N={n} rec periods)")
        for v, r in analyze(rawf, code, n, want).items():
            if "intercept" in r:
                print(f"  {v:8s} intercept {r['intercept']*1e3:+.4f} mcodes   "
                      f"FIR gain {r['gain']:.4f}   resid {r['resid']:.6f} codes   "
                      f"in-band {r['ib']:.6f} = {r['ib_dbfs']:.1f} dBFS")
                print(f"             bins1-3: {r['b13'][0]:.2e} {r['b13'][1]:.2e} "
                      f"{r['b13'][2]:.2e}")
            else:
                print(f"  {v:8s} mean {r['mean']:+.5f}  pp {r['pp']:.4f}  "
                      f"std {r['std']:.5f}")


if __name__ == "__main__":
    main()

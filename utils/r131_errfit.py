# R131: is the TI/d5 ~-91 dBc HD2 real distortion or the short-window NS-noise projection?
# Fits HD2..HD8 on (a) the ideal popcount, (b) the analog period-avg stream, and (c) the error
# analog/gain - ideal, all through the same short anti-leakage LP so 2048-period runs remain scoreable.
# python r131_errfit.py <M> <BIN> <taps> <tag> [tag...]
import os, sys
import numpy as np
from scipy.signal import fftconvolve

LT = r"C:\Users\ccros\Documents\LTspice"
FS = 6.144e6
M, BIN, TAPS = int(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
FC = float(os.environ.get("LPFC", 130e3))
DISCARD = 64
NH = 8


def lp(x):
    n = np.arange(TAPS) - (TAPS - 1) / 2
    h = 2 * FC / FS * np.sinc(2 * FC / FS * n) * np.kaiser(TAPS, 10.0)
    return fftconvolve(x, h / h.sum(), mode="same")


def fit(x, d0, d1):
    n = np.arange(d0, d1, dtype=float)
    u = (n - d0) / (d1 - d0)
    ph = 2 * np.pi * BIN * n / M
    cols = [np.ones_like(n), u, u * u]
    for h in range(1, NH + 1):
        cols += [np.cos(h * ph), np.sin(h * ph)]
    A = np.vstack(cols).T
    c, *_ = np.linalg.lstsq(A, x[d0:d1], rcond=None)
    r = x[d0:d1] - A @ c
    return np.hypot(c[3::2], c[4::2]), r.std()


for tag in sys.argv[4:]:
    codef = os.path.join(LT, f"cosim{tag}_code.npy")
    if not os.path.exists(codef):
        codef = os.path.join(LT, "cosim125c_code.npy")
    code = np.load(codef).astype(float)[:M]
    a = np.load(os.path.join(LT, f"cosim{tag}_pavg.npy"))[:M].astype(float)
    g, off = np.polyfit(code[DISCARD:], a[DISCARD:], 1)
    an = (a - off) / g
    d0, d1 = max(DISCARD, TAPS // 2), M - TAPS // 2
    ci, ca, ce = lp(code), lp(an), lp(an - code)
    fi, _ = fit(ci, d0, d1)
    fa, ra = fit(ca, d0, d1)
    fe, re = fit(ce, d0, d1)
    F = fa[0]
    flo = np.sqrt(2) * re / np.sqrt((d1 - d0) / 2) / F
    row = lambda v: " ".join(f"{20*np.log10(max(x, 1e-30)/F):7.1f}" for x in v[1:])
    print(f"{tag}  (n={d1-d0}, LP {FC/1e3:.0f} kHz/{TAPS} taps, error-fit floor {20*np.log10(flo):.1f} dBc)")
    print(f"   {'':8s}    HD2     HD3     HD4     HD5     HD6     HD7     HD8")
    print(f"   ideal    {row(fi)}")
    print(f"   analog   {row(fa)}")
    print(f"   error    {row(fe)}")

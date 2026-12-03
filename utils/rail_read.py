# rail_read.py (R131 run 6) - differential readout of a rail-tone injection gate.
# diff = pavg(<tag>) - pavg(<ref>) (same code stream, so stream/DEM/noise cancel exactly) is
# LS-fitted on: DC + ramp + exp-free drift (quadratic) and sin/cos at each injected tone f_t and
# at the sidebands f0 +/- f_t of the fundamental. Amplitudes in dB0 (re full-scale sine amplitude,
# from the ref record's fitted fundamental at -1 dBFS + 1 dB) and coupling in V/V
# (diffout V per rail V, tone line only).
#   python rail_read.py <tag> <ref> <M> <BIN> [DISCARD=512]
import os
import sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from read_ltraw import read_raw
from rtz_inl import period_avg, Ts

LT = r"C:\Users\ccros\Documents\LTspice"
TONES = (120.0, 1000.0, 15000.0)
A_RAIL = 1.41421356e-3
tag, ref = sys.argv[1], sys.argv[2]
M, BIN = int(sys.argv[3]), int(sys.argv[4])
DISCARD = int(sys.argv[5]) if len(sys.argv) > 5 else 512


def pavg(t_):
    p = rf"{LT}\cosim{t_}_pavg.npy"
    if os.path.exists(p):
        return np.load(p)[:M]
    names, data = read_raw(rf"{LT}\bfdac_cosim{t_}.raw")
    t, d = data[0], data[names.index("V(diffout)")]
    a = np.array([period_avg(t, d, k * Ts, (k + 1) * Ts) for k in range(M)])
    np.save(p, a)
    return a


r, x = pavg(ref), pavg(tag)
n = np.arange(DISCARD, M)
tt = n * Ts
f0 = BIN / (M * Ts)
w = 2 * np.pi * f0 * tt
fa = np.linalg.lstsq(np.column_stack([np.ones_like(tt), np.sin(w), np.cos(w)]), r[n], rcond=None)[0]
afund = np.hypot(fa[1], fa[2])
afs = afund * 10 ** (1 / 20)          # ref gate is -1 dBFS
d = x[n] - r[n]
fr = [(f"tone {f:g} Hz", f) for f in TONES] + [(f"f0-{f:g}", f0 - f) for f in TONES] + [(f"f0+{f:g}", f0 + f) for f in TONES]
cols = [np.ones_like(tt), tt / tt[-1], (tt / tt[-1]) ** 2]
for _, f in fr:
    cols += [np.sin(2 * np.pi * f * tt), np.cos(2 * np.pi * f * tt)]
c = np.linalg.lstsq(np.column_stack(cols), d, rcond=None)[0]
res = d - np.column_stack(cols) @ c
print(f"{tag} vs {ref}: f0 {f0:.2f} Hz, fund {afund*1e3:.3f} mV (FS {afs*1e3:.3f} mV), "
      f"residual rms {np.std(res)*1e9:.1f} nV")
for i, (lab, f) in enumerate(fr):
    a = np.hypot(c[3 + 2 * i], c[4 + 2 * i])
    extra = f"  coupling {a / A_RAIL:.3e} V/V" if lab.startswith("tone") else ""
    print(f"  {lab:>14} ({abs(f):8.2f} Hz): {a*1e9:9.2f} nV = {20*np.log10(a/afs + 1e-30):7.1f} dB0{extra}")

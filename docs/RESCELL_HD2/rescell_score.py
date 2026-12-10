# rescell_score.py — LP + exact-frequency LS harmonic scorer for the rescell decks.
# Usage: python rescell_score.py <rawfile> <code_npy> [M] [fc_khz]
# Scores V(diffout) (or out_m-out_p if present), out_p, out_m, V_diff, V_sum.
import sys, numpy as np
sys.path.insert(0, r"C:/Users/ccros/src/BFDAC/utils")
from read_ltraw import read_raw
from lp_ls import lowpass

Ts = 162.7604e-9
F0 = 11 / Ts / 65536          # 1031.25 Hz exact
NH = 8

rawf = sys.argv[1]
codef = sys.argv[2]
M = int(sys.argv[3]) if len(sys.argv) > 3 else 8192
FC = float(sys.argv[4]) * 1e3 if len(sys.argv) > 4 else 130e3

names, data = read_raw(rawf)
t = data[0]
sig = {n: data[i] for i, n in enumerate(names)}
print(f"{rawf}: {len(t)} pts, t_end={t[-1]*1e6:.1f} us, vars={names}")

from rtz_inl import period_avg
N = int(round(t[-1] / Ts))
print(f"decimating {N} periods ...")

def pavg_of(y):
    return np.array([period_avg(t, y, k * Ts, (k + 1) * Ts) for k in range(N)])

code = np.load(codef).astype(float)[:N]

streams = {}
if "V(diffout)" in sig:
    streams["diffout"] = pavg_of(sig["V(diffout)"])
if "V(out_p)" in sig and "V(out_m)" in sig:
    op, om = pavg_of(sig["V(out_p)"]), pavg_of(sig["V(out_m)"])
    streams.update(out_p=op, out_m=om,
                   V_diff=om - op, V_sum=om + op)

# shared gain reference: g_diff from the differential stream so all streams sit
# on an identical code scale and V_sum never divides by its own (near-zero) gain
base = "diffout" if "diffout" in streams else "V_diff"
g_diff = np.polyfit(code[512:], streams[base][512:], 1)[0]
GREF = {"diffout": g_diff, "V_diff": g_diff, "V_sum": g_diff,
        "out_p": g_diff / 2, "out_m": -g_diff / 2, "ideal": 1.0}

# gain normalize each analog stream against the shared reference
def norm_fit(x, label):
    g = GREF.get(label, g_diff)
    xf, edge = lowpass(x / g, fc=FC)
    i0, i1 = edge, len(xf) - edge
    y = xf[i0:i1]
    n = np.arange(len(y), dtype=float) + i0
    ph = 2 * np.pi * F0 * n * Ts
    cols = [np.ones_like(n), n / len(n)]
    for h in range(1, NH + 1):
        cols += [np.cos(h * ph), np.sin(h * ph)]
    A = np.vstack(cols).T
    c, *_ = np.linalg.lstsq(A, y, rcond=None)
    cc = c[2:2 + 2 * NH:2]; ss = c[3:2 + 2 * NH:2]
    amps = np.hypot(cc, ss)
    phases = np.degrees(np.arctan2(ss, cc))
    resid = y - A @ c
    return amps, phases, resid.std(), g

base = "diffout" if "diffout" in streams else "V_diff"
res = {k: norm_fit(v, k) for k, v in streams.items()}
fu = res[base][0][0]
t1 = res[base][1][0]
print(f"\nfund={fu:.4f} (gain {res[base][3]:.4f})  resid={res[base][2]:.3g}")
print(f"{'stream':8s} {'HD2':>14s} {'HD2ph':>7s} {'HD3':>14s} {'HD3ph':>7s} {'HD4':>14s} {'HD5':>14s}")
for k, (amps, phz, res_, g) in res.items():
    a = 20 * np.log10(amps / fu)
    rel = [((phz[h - 1] - h * t1) + 180) % 360 - 180 for h in (2, 3)]
    print(f"{k:8s} {a[1]:7.1f} dBc {rel[0]:+7.1f} {a[2]:7.1f} dBc {rel[1]:+7.1f} {a[3]:7.1f} dBc {a[4]:7.1f} dBc")

# same pipeline on ideal popcount reference
amps_i, phz_i, res_i, _ = norm_fit(code, "ideal")
ai = 20 * np.log10(amps_i / amps_i[0])
print(f"{'IDEAL':8s} {ai[1]:7.1f} dBc {'':>7s} {ai[2]:7.1f} dBc {'':>7s} {ai[3]:7.1f} dBc {ai[4]:7.1f} dBc")

if "V_sum" in res:
    a_d, a_s = res[base][0], res["V_sum"][0]
    print(f"\nCM->diff check: H1(V_sum)/H1(V_diff) = {20*np.log10(a_s[0]/a_d[0]):.1f} dB"
          f"   H2(V_diff)/H2(V_sum) = {20*np.log10(a_d[1]/a_s[1]):.1f} dB")

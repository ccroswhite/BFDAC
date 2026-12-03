# rtz_vres.py — V_res(k) ON->OFF residual-step characterization.
# Companion to docs/RTZ_VRES_SWEEP.md: reads a demout_to_pwl cosim .raw and
# its cosim<TAG>_code.npy, then per pace period computes
#
#   V_res(i) = mean(V | ON window of period i) - mean(V | OFF window of i)
#
# and joins with the emitted code k -> (k, V_res) scatter; median+IQR per
# code, theory overlays (k*cell control, |k-32|*cell rest), frame-parity
# split for the +/-(tau_off-tau_on)/6Tc group-gain term.
#
# Windows (ph = t/Ts mod 1, gate ON spans divs 1-6 ~= [0.125,0.875]):
#   ON : inner ph in [0.25, 0.75]
#   OFF: divs 7,0 straddle the boundary -> ph in [0.9375,1) U [0,0.0625),
#        credited to the period ending at that boundary.
#
# Usage: python utils/rtz_vres.py <TAG> [-ts Hz] [-sig V(col_p)|V(diffout)]
#   TAG  e.g. silrest, vramp44_ctl   (reads bfdac_cosim<TAG>.raw + npy)
import numpy as np
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from read_ltraw import read_raw

LT = r"C:\Users\ccros\Documents\LTspice"

args = sys.argv[1:]
TAG = args[0]
TS = 1.0 / 6_144_000
SIG = None
for i, a in enumerate(args):
    if a == "-ts":  TS = 1.0 / float(args[i + 1])
    if a == "-sig": SIG = args[i + 1]

names, data = read_raw(os.path.join(LT, f"bfdac_cosim{TAG}.raw"))
t = data[names.index("time")]
if SIG is None:
    # col_p = summing junction: the node the OFF-window encoding actually
    # excites (bandwidth-limited diffout hides it — see silctl A/B 2026-12-02)
    SIG = "V(col_p)" if "V(col_p)" in names else "V(diffout)"
v = data[names.index(SIG)]
cmd = np.load(os.path.join(LT, f"cosim{TAG}_code.npy"))

per = np.floor(t / TS).astype(np.int64)
ph = t / TS - per
M = min(int(per[-1]), cmd.size)          # last period's OFF window is cut off

def per_mean(mask, idx):
    m = mask & (idx >= 0) & (idx < M)
    s = np.bincount(idx[m], v[m], minlength=M)
    n = np.bincount(idx[m], minlength=M)
    return np.divide(s, n, out=np.full(M, np.nan), where=n > 0), n

on, _ = per_mean((ph >= 0.25) & (ph <= 0.75), per)
off_idx = np.where(ph >= 0.875, per, per - 1)          # div0 belongs to prior period
off, _ = per_mean((ph >= 0.9375) | (ph < 0.0625), off_idx)
vres = on - off
k = cmd[:M]

good = np.isfinite(vres) & (np.arange(M) > 0)          # period 0 has no OFF
rows = []
print(f"{TAG}: {M} periods ({good.sum()} scored), sig={SIG}, Ts={TS*1e9:.2f}ns")
print(f"{'code':>4} {'n':>5} {'median_mV':>10} {'q25':>8} {'q75':>8}")
for kk in range(k.min(), k.max() + 1):
    m = good & (k == kk)
    if m.sum() < 4:
        continue
    q = np.percentile(vres[m], [25, 50, 75]) * 1e3
    rows.append((kk, int(m.sum()), q[1], q[0], q[2]))
    print(f"{kk:>4} {m.sum():>5} {q[1]:>10.3f} {q[0]:>8.3f} {q[2]:>8.3f}")

rows = np.array(rows)
np.savetxt(os.path.join(LT, f"vres_{TAG}.csv"), rows,
           delimiter=",", header="code,n,median_mV,q25_mV,q75_mV", comments="",
           fmt=["%d", "%d", "%.4f", "%.4f", "%.4f"])

med = rows[:, 2]
mid = np.abs(rows[:, 0] - 32) <= 4
print(f"\n|V_res| max {np.abs(med).max():.3f} mV @k={rows[np.abs(med).argmax(),0]:.0f}"
      f" | floor near k=32: {np.abs(med[mid]).max():.3f} mV")
ev = good & (np.arange(M) % 2 == 0)
od = good & ~ev
print(f"parity split: even {np.nanmean(vres[ev])*1e3:+.3f} mV,"
      f" odd {np.nanmean(vres[od])*1e3:+.3f} mV"
      f" (delta {abs(np.nanmean(vres[ev])-np.nanmean(vres[od]))*1e3:.3f} mV)")
kf = np.isfinite(vres) & (np.arange(M) > 0)
slope = np.polyfit(k[kf], vres[kf] * 1e3, 1)[0]
print(f"slope {slope:+.3f} mV/code (control theory ~k*cell;"
      f" rest expects ~|k-32| V-shape)")
try:
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(k[good], vres[good] * 1e3, s=2, alpha=0.25, label="periods")
    ax.errorbar(rows[:, 0], med, yerr=[med - rows[:, 3], rows[:, 4] - med],
                fmt="o-", ms=3, lw=1, label="median/IQR")
    ax.axvline(32, color="gray", ls=":", lw=1)
    ax.set(xlabel="emitted code k", ylabel="V_res = ON - OFF [mV]",
           title=f"{TAG} ({'44.1k' if abs(TS-1/5.6448e6)<1e-12 else '48k'} family)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(LT, f"vres_{TAG}.png"), dpi=140)
    print(f"vres_{TAG}.csv / .png written to {LT}")
except ImportError:
    print(f"vres_{TAG}.csv written (matplotlib absent — no figure)")

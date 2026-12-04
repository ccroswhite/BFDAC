# dpd_errpass.py — closed-loop calibration pass: extract the in-band residual
# of a measured gate record and save it as LSB-domain feedback for dpd_volt's
# ERRF env. Same LS model as rtz_fft39 (poly + harmonics 1..NH), residual
# lowpassed to the audio band, converted to code units via the measured gain.
# Usage: python utils/dpd_errpass.py <TAG> [<M=8192>] [<BIN=1.375>] [<NH=8>]
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "analysis_archive"))
from lp_ls import lowpass
from ns_ef3_gen import LSB

LT = r"C:\Users\ccros\Documents\LTspice"
TAG = sys.argv[1]
M = int(sys.argv[2]) if len(sys.argv) > 2 else 8192
BIN = float(sys.argv[3]) if len(sys.argv) > 3 else 1.375
NH = int(sys.argv[4]) if len(sys.argv) > 4 else 8
DISCARD = 1536

code = np.load(rf"{LT}\cosim{TAG}_code.npy").astype(float)[:M]
a = np.load(rf"{LT}\cosim{TAG}_pavg.npy").astype(float)[:M]
assert len(code) == len(a) == M, (len(code), len(a), M)

gain = np.polyfit(code[DISCARD:], a[DISCARD:], 1)[0]
x = a / gain

# LP the signal first (same anti-leakage lowpass as the analyzer), then fit
xl, edge = lowpass(x)
d0, d1 = max(DISCARD, edge), len(xl) - edge
seg = xl[d0:d1]
n = np.arange(len(seg), dtype=float)
ph = 2 * np.pi * BIN * (n + d0) / M
cols = [np.ones_like(n), n / len(n), (n / len(n)) ** 2]
for h in range(1, NH + 1):
    cols.append(np.cos(h * ph))
    cols.append(np.sin(h * ph))
A = np.vstack(cols).T
coef, *_ = np.linalg.lstsq(A, seg, rcond=None)
resid = seg - A @ coef            # in-band error, code units, LP'd domain

# map back to full-length array: zero outside the fitted window
res_full = np.zeros(M)
res_full[d0:d1] = resid

# LSB-domain feedback for dpd_volt (u -= resid*LSB)
res_lsb = np.round(res_full * LSB).astype(np.int64)
outf = rf"{LT}\cosim{TAG}_resid_lsb.npy"
np.save(outf, res_lsb)
print(f"gain {gain:.5f}; resid rms {resid.std():.3g} code ({resid.std()/28*100:.3f}% FS); "
      f"edge [{d0}:{d1}] zeroed outside; saved {os.path.basename(outf)}")

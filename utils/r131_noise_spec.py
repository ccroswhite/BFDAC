# R131 run 1: output noise density vs frequency from the gen_noise100 .noise raws (n131_s<NSEL>).
# Writes logs/r131_noise_spec.csv (f, onoise per NSEL in nV/rtHz) and prints a decade summary.
# Note: raw onoise is static-ON (cell groups not DUTY-scaled); integrated DUTY-scaled totals are in r131_N.log.
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from read_ltraw import read_raw

LT = r"C:\Users\ccros\Documents\LTspice"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NSEL = [16, 32, 48, 64]
cols, f0 = [], None
for s in NSEL:
    names, data = read_raw(os.path.join(LT, f"bfdac_cosimn131_s{s}.raw"))
    f = np.real(data[0]); y = np.abs(data[names.index("v(onoise)")])
    if f0 is None:
        f0 = f
    cols.append(np.interp(f0, f, y) * 1e9)
np.savetxt(os.path.join(ROOT, "logs", "r131_noise_spec.csv"), np.column_stack([f0] + cols), delimiter=",",
           header="f_Hz," + ",".join(f"nsel{s}_nV_rtHz" for s in NSEL), comments="")
print("f_Hz      " + "  ".join(f"NSEL{s:>3}" for s in NSEL) + "   (nV/rtHz, static-ON)")
for fq in (20, 50, 100, 200, 500, 1e3, 2e3, 5e3, 1e4, 2e4):
    print(f"{fq:>7g}   " + "  ".join(f"{np.interp(fq, f0, c):7.3f}" for c in cols))
for s, c in zip(NSEL, cols):
    print(f"NSEL {s}: integrated static-ON {np.sqrt(np.trapezoid(c**2, f0)):.1f} nV")

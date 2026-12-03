# vdsat_read.py (R131 run 7) - cascode headroom at a Vth corner: min / 0.1 % quantile of
# VDS - VDSAT for M5 and M6 (both rails), VDSAT ~ VGS - Vto (square-law VDMOS), over the
# record after DISCARD periods. Needs a deck patched with SAVEBIAS=1 (patch_casmos.py).
#   python vdsat_read.py <tag> <Vto> [DISCARD=512]
import os
import sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from read_ltraw import read_raw
from rtz_inl import Ts

LT = r"C:\Users\ccros\Documents\LTspice"
tag, vto = sys.argv[1], float(sys.argv[2])
DISCARD = int(sys.argv[3]) if len(sys.argv) > 3 else 512
names, data = read_raw(rf"{LT}\bfdac_cosim{tag}.raw")
t = np.real(data[0])
k = t >= DISCARD * Ts
V = lambda n: np.real(data[names.index(f"V({n})")])[k]
for r, bus in (("p", "bus_plus"), ("m", "bus_minus")):
    drain6 = f"cas_{r}" if f"V(cas_{r})" in names else f"col_{r}"
    for dev, d, g, s in ((f"M6{r}", drain6, f"m6g_{r}", f"mid_{r}"), (f"M5{r}", f"mid_{r}", f"m5g_{r}", bus)):
        vds = V(d) - V(s)
        vov = V(g) - V(s) - vto
        m = vds - vov
        print(f"{tag} {dev}: VDS {vds.min():.3f}..{vds.max():.3f} V, VGS-Vto {vov.min():.3f}..{vov.max():.3f} V, "
              f"VDS-VDSAT min {m.min():.3f} V (0.1 % {np.quantile(m, 0.001):.3f} V)")

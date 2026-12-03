# patch_casmos.py - swap the cascode / MR / pad MOSFETs of a cosim deck from the
# obsolete Si1555DL_N to the Si1553CDL_N datasheet fit (same model as gen_noise100 CASMOS).
# Usage: python patch_casmos.py <tag>   (edits bfdac_cosim<tag>.cir in place)
#   env VTO=<V>     threshold corner (default 1.0; R131 corners 0.6 / 1.5)
#   env SAVEBIAS=1  also save the M5/M6 terminal nodes (min VDS - VDSAT readout)
import os
import re
import sys

LT = r"C:\Users\ccros\Documents\LTspice"
VTO = os.environ.get("VTO", "1.0")
MODEL = (f".model Si1553CDL_N VDMOS(Rg=7.2 Vto={VTO} Rd=100m Rs=100m Rb=150m Kp=1.6 Cgdmax=30p Cgdmin=3p "
         "Cgs=32p Cjo=8p Is=2p ksubthres=.1 Vds=20 Ron=325m Qg=.55n)")
NODES = ("V(col_p) V(col_m) V(cas_p) V(cas_m) V(m6g_p) V(m6g_m) V(mid_p) V(mid_m) "
         "V(m5g_p) V(m5g_m) V(bus_plus) V(bus_minus)")

tag = sys.argv[1]
cir = rf"{LT}\bfdac_cosim{tag}.cir"
src = open(cir).read()
src, n = re.subn(r"(?<!\.model )Si1555DL_N", "Si1553CDL_N", src)
src, k = re.subn(r"(\.model Si1555DL_N VDMOS\([^)]*\))", lambda m: m.group(1) + "\n" + MODEL, src, count=1)
assert n > 0 and k == 1, (n, k)
if os.environ.get("SAVEBIAS"):
    src, s = re.subn(r"^(\.save .*)$", lambda m: m.group(1) + " " + NODES, src, count=1, flags=re.M)
    assert s == 1
open(cir, "w").write(src)
print(f"{cir}: {n} MOSFET instances -> Si1553CDL_N (Vto {VTO})")

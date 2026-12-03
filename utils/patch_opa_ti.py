# patch_opa_ti.py — swap the behavioral OPA1612-class gain stage for the real
# TI OPA161x subckt (OPA161x.LIB), keeping the ideal E_b BUF634 follower.
# Isolates the model-fidelity caveat: same plant, same stimulus, real input
# pair / GBW / slew / PSRR instead of {ilim*tanh(...)}.
# Usage: python utils/patch_opa_ti.py <TAG>   (reads bfdac_cosim<TAG>.cir,
#        writes bfdac_cosim<TAG>t.cir)
import os
import re
import sys

LT = r"C:\Users\ccros\Documents\LTspice"
TAG = sys.argv[1]

src = open(os.path.join(LT, f"bfdac_cosim{TAG}.cir")).read()

# amp gain stage -> TI subckt; keeps E_b ideal buffer + feedback network
for pm in ("p", "m"):
    pat = (rf"^G_a_{pm}\s+0\s+int_{pm}\s+VALUE=\{{[^}}]+\}}\s*\n"
           rf"R_a_{pm}\s+int_{pm}\s+0\s+\{{r1\}}\s*\n"
           rf"C_a_{pm}\s+int_{pm}\s+0\s+\{{c1\}}\s*\n")
    rep = f"XA_{pm}  v_vg col_{pm} vcc15 vee15 int_{pm}  OPA161x\n"
    src, n = re.subn(pat, rep, src, flags=re.M)
    assert n == 1, (pm, n)

# normalize R_off to the shipped symmetric 124.75 while we're here
for pm in ("p", "m"):
    src, n = re.subn(rf"^R_off_{pm}\s+v_roff\s+col_{pm}\s+\S+$",
                     f"R_off_{pm}  v_roff  col_{pm}  124.75", src, flags=re.M)
    assert n == 1, ("roff", pm, n)

# include the TI lib once, next to the existing .lib line(s)
assert "OPA161x.LIB" not in src
src, n = re.subn(r"(?m)^\.lib THAT300series\.lib\s*$",
                 ".lib THAT300series.lib\n.lib OPA161x.LIB", src)
assert n == 1, ("lib", n)

out = f"{TAG}t"
open(os.path.join(LT, f"bfdac_cosim{out}.cir"), "w").write(src)
print(f"{out}: TI OPA161x anchor deck written (ideal buffer retained)")

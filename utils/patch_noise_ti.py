# patch_noise_ti.py — swap the gen_noise100 behavioral amp + flat e_n/i_n
# copier sources for the real TI OPA161x subckt (which carries its own
# frequency-dependent voltage/current noise incl. the 1/f corner). Keeps the
# ideal E_b BUF634 follower; removes the copiers so noise isn't double-counted.
# Usage: python utils/patch_noise_ti.py <TAG>   (reads bfdac_cosim<TAG>.cir,
#        writes bfdac_cosim<TAG>t.cir)
import os
import re
import sys

LT = r"C:\Users\ccros\Documents\LTspice"
TAG = sys.argv[1]

src = open(os.path.join(LT, f"bfdac_cosim{TAG}.cir")).read()

for pm in ("p", "m"):
    # drop the flat e_n/i_n copier sources (TI model carries real noise)
    for name in ("Rn_en", "E_en", "Rn_in", "G_in"):
        src, n = re.subn(rf"^{name}_{pm}\s+.*\n", "", src, flags=re.M)
        assert n == 1, (name, pm, n)
    # tanh gain stage -> TI subckt; +in straight to v_vg (copier node vgp gone)
    pat = (rf"^G_a_{pm}\s+0\s+int_{pm}\s+VALUE=\{{[^}}]+\}}\s*\n"
           rf"R_a_{pm}\s+int_{pm}\s+0\s+\{{r1\}}\s*\n"
           rf"C_a_{pm}\s+int_{pm}\s+0\s+\{{c1\}}\s*\n")
    rep = f"XA_{pm}  v_vg col_{pm} vcc15 vee15 int_{pm}  OPA161x\n"
    src, n = re.subn(pat, rep, src, flags=re.M)
    assert n == 1, (pm, n)

assert "OPA161x.LIB" not in src
src, n = re.subn(r"(?m)^\.lib THAT300series\.lib\s*$",
                 ".lib THAT300series.lib\n.lib OPA161x.LIB", src)
assert n == 1, ("lib", n)

out = f"{TAG}t"
open(os.path.join(LT, f"bfdac_cosim{out}.cir"), "w").write(src)
print(f"{out}: TI OPA161x noise deck written (copiers removed, real en/in)")

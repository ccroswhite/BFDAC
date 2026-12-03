# patch_opa_d5.py (R131) - swap the behavioral P5 I/V plant of a cosim deck for the TI OPA161x.LIB
# vendor model with the locked d5 summing-node pi filter (C_col1 15n @ cas -> 680n || 27R -> col,
# C_col2 2.2n + 15R/1n snubber @ col), copied verbatim from bfdac_cosimopa125c_d5.cir.
# Keeps the target deck's R_off trim values; adopts the d5 deck's TI-model numerics
# (.options, .loadbias opa_bias_l.txt, .tran max step + uic) at the target's stop time.
# Usage: python patch_opa_d5.py <tag>     env RLD=<ohms> (default 300) overrides R_ld_p/m.
import os
import re
import sys

LT = r"C:\Users\ccros\Documents\LTspice"
tag = sys.argv[1]
cir = rf"{LT}\bfdac_cosim{tag}.cir"
src = open(cir).read()
d5 = open(rf"{LT}\bfdac_cosimopa125c_d5.cir").read()

blk = re.search(r"^C_col_p cas_p 0 15n$.*?^R_ld_m out_m 0 300$", d5, re.S | re.M).group(0)
roff = dict(re.findall(r"^R_off_([pm])\s+v_roff\s+col_[pm]\s+(\S+)$", src, re.M))
assert set(roff) == {"p", "m"}, roff
for r, v in roff.items():
    blk = re.sub(rf"^(R_off_{r}\s+v_roff\s+col_{r}\s+)\S+$", rf"\g<1>{v}", blk, flags=re.M)
rld = os.environ.get("RLD", "300")
blk = re.sub(r"^(R_ld_[pm] out_[pm] 0) 300$", rf"\1 {rld}", blk, flags=re.M)

old = re.search(r"^C_col_p col_p 0 \S+$.*?^R_ld_m out_m 0 300$", src, re.S | re.M)
assert old, "behavioral P5 block not found"
src = src[:old.start()] + blk + src[old.end():]
src, k = re.subn(r"^(M6[pm]\s+)col_([pm])", r"\1cas_\2", src, flags=re.M)
assert re.search(r"^M6p\s+cas_p", src, re.M) and re.search(r"^M6m\s+cas_m", src, re.M), "M6 drain not on cas"

opts = re.search(r"^\.options.*$", d5, re.M).group(0)
src = re.sub(r"^\.options.*$", opts, src, count=1, flags=re.M)
stop = re.search(r"^\.tran\s+\S+\s+(\S+)", src, re.M).group(1)
src = re.sub(r"^\.tran.*$", f".loadbias C:/Users/ccros/Documents/LTspice/opa_bias_l.txt\n"
             f".tran 2n {stop} 0 0.317891406n uic", src, count=1, flags=re.M)
src = re.sub(r"^\.save.*$", re.search(r"^\.save.*$", d5, re.M).group(0), src, count=1, flags=re.M)
src = src.replace("P5 I/V plant [tia, C_col 12n]", f"OPA161x + d5 pi filter, R_ld {rld}", 1)
open(cir, "w").write(src)
print(f"{cir}: OPA161x + d5, R_off p/m {roff['p']}/{roff['m']}, R_ld {rld}, M6 drain->cas ({k}), stop {stop}")

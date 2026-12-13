# gen_abl133.py — generate short (2048-period) ablation decks for t00.
#
# Each deck = bfdac_cosim133.cir (base, post polarity-fix + fet_lin knob) with:
#   - sel PWL file refs repointed at the REAL t00 stimulus (pwl133t00\)
#   - .tran trimmed to 2176 periods total = 128 warm + 2048 recorded
#   - .save swapped to the 5-trace set (adds iv_diff + out_cm)
#   - .meas FROM/AT patched for LTspice's SHIFTED .raw time axis:
#     with Tstart>0 the saved time column starts at 0, not at Tstart
#   - exactly ONE ablation param flipped per deck, plus an unmodified
#     baseline control (bfdac_abl_base.cir)
#
# Attribution targets: the -0.53 mcode DC intercept and the ~-137 dBFS
# bins 2-3 residual measured on t00. NOTE: 2048 periods -> df = 3.25 kHz,
# which cannot resolve bins 2-3 (1.53/2.29 kHz); use N_REC=4096 for that.

import os
import re

COSIM   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LT      = os.path.join(COSIM, "decks")
BASE    = os.path.join(LT, "bfdac_cosim133.cir")
PWL_DIR = "pwl133t00"

TS      = 1.0 / 6_144_000
N_WARM  = 128
N_REC   = 2048                         # use 4096 if attributing 1.53/2.29 kHz bins 2-3
T_START = f"{N_WARM * TS * 1e6:.6f}u"           # 20.833333u
T_END   = f"{(N_WARM + N_REC) * TS * 1e6:.6f}u" # 354.166667u
T_SEAM  = f"{(N_REC * TS - 1e-9) * 1e6:.6f}u"   # 333.332333u on shifted .raw axis
MAXSTEP = f"{TS / 512 * 1e9:.9f}n"              # 0.317891439n

with open(BASE, "r") as f:
    src = f.read()

src, n_pwl = re.subn(r"pwl[^\\\"]+\\", PWL_DIR + r"\\", src)
assert n_pwl == 64, f"expected 64 PWL paths, replaced {n_pwl}"

src, n_tr = re.subn(r"^\.tran .*$",
                    f".tran 2n {T_END} {T_START} {MAXSTEP}", src, count=1, flags=re.M)
assert n_tr == 1, ".tran line not found"

src, n_sv = re.subn(r"^\.save .*$",
                    ".save V(diffout) V(col_p) V(col_m) V(iv_diff) V(out_cm) "
                    "V(v_vg) V(v_ref_v) V(vsum_p) V(vsum_m) V(vref_dac) "
                    "I(R_f_p) I(R_mfb_in_p) I(R_load) I(R_mfb_fb_p) I(R_bo_p)",
                    src, count=1, flags=re.M)
assert n_sv == 1, ".save line not found"

src, n_se = re.subn(r"(seam_end\s+FIND\s+\S+\s+AT=)\S+", rf"\g<1>{T_SEAM}",
                    src, count=1)
assert n_se == 1, "seam_end .meas anchor not found"

VARIANTS = {
    "bfdac_abl_base.cir":   None,
    "bfdac_abl_skew0.cir":  (".param skew_pm  = 20p", ".param skew_pm  = 0"),
    "bfdac_abl_fetlin.cir": (".param fet_lin  = 0",   ".param fet_lin  = 1"),
    "bfdac_abl_opalin.cir": (".param opa_lin  = 0",   ".param opa_lin  = 1"),
    "bfdac_abl_mc0.cir":    (".param mc_en    = 1",   ".param mc_en    = 0"),
}

for fn, patch in VARIANTS.items():
    txt = src
    if patch is not None:
        old, new = patch
        assert txt.count(old) == 1, f"expected 1 match for {old!r}, found {txt.count(old)}"
        txt = txt.replace(old, new, 1)
    out = os.path.join(LT, fn)
    with open(out, "w") as f:
        f.write(txt)
    print("wrote", out)

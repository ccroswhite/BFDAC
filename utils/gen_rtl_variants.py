# gen_rtl_variants.py — cosim variants on the RTL-DEM-vector plant (demout_to_pwl).
#
#   <TAG>j  per-cell FF additive jitter: the deck's two global RTZ pulses
#           (Vpwa/Vpwb) are replaced by per-cell PWL gate trains pwaNN/pwbNN
#           with independent gaussian edge jitter — the LVC1G74 D2 term.
#           sigma via env JITTER_PS (default 0.8 ps, the bom allocation).
#   <TAG>m  per-cell static mismatch: gaussian spread on the 64 Rt tail
#           resistors — thermometer element spread the DEM has to shape.
#           sigma via env MIS_PCT (default 0.1 = 0.1%).
#
# Both variants re-use <TAG>'s pwl<TAG>/sel* + nsch vectors but get their own
# pwl<TAG>v/ dir for the gate trains, and clip .tran to -m periods.
#
# Usage: python utils/gen_rtl_variants.py <TAG> <j|m> [-m N]
import numpy as np
import os
import re
import sys

LT = r"C:\Users\ccros\Documents\LTspice"
TS = 162.7604e-9
TC = TS / 8.0
T0 = TC
TWID = 6.0 * TC
TEDGE = 3e-9
SKEW = 1e-9
NCELL = 64

TAG = sys.argv[1]
KIND = sys.argv[2]
MLIM = 0
if "-m" in sys.argv:
    MLIM = int(sys.argv[sys.argv.index("-m") + 1])

src = open(os.path.join(LT, f"bfdac_cosim{TAG}.cir")).read()
# source deck keeps its own pwl dir for sel*/nsch; variants share it
if KIND == "j":
    SIG = float(os.environ.get("JITTER_PS", "0.8")) * 1e-12
    rng = np.random.default_rng(74)
    # periods needed = .tran end / TS (after optional -m clip)
    M = MLIM or int(round(float(re.search(r"\.tran \S+ (\S+)u 0", src).group(1)) * 1e-6 / TS))
    pd = os.path.join(LT, f"pwl{TAG}{KIND}")
    os.makedirs(pd, exist_ok=True)

    def pwl_train(toff, dr, df):
        lines = ["0 0"]
        for k in range(M):
            # independent rise/fall jitter; Q and Qb share edges (one FF)
            tr = k * TS + T0 + toff + dr[k]
            tf = k * TS + T0 + toff + TWID + df[k]
            lines.append(f"{tr*1e9:.6f}n 0")
            lines.append(f"{(tr+TEDGE)*1e9:.6f}n 1")
            lines.append(f"{tf*1e9:.6f}n 1")
            lines.append(f"{(tf+TEDGE)*1e9:.6f}n 0")
        lines.append(f"{(M*TS)*1e9:.6f}n 0")
        return "\n".join(lines) + "\n"

    extra = []
    for i in range(1, NCELL + 1):
        dr, df = rng.normal(0, SIG, M), rng.normal(0, SIG, M)
        open(os.path.join(pd, f"pwa{i:02d}.txt"), "w").write(pwl_train(0.0, dr, df))
        open(os.path.join(pd, f"pwb{i:02d}.txt"), "w").write(pwl_train(SKEW, dr, df))
        src, n = re.subn(rf"(V\(sel{i}\)\*V\(pw)([ab])\)", rf"\g<1>\g<2>{i})", src)
        assert n == 2, (i, n)
        extra.append(f'Vpwa{i} pwa{i} 0 PWL file="{pd}\\pwa{i:02d}.txt"')
        extra.append(f'Vpwb{i} pwb{i} 0 PWL file="{pd}\\pwb{i:02d}.txt"')
    # drop the now-unreferenced global pulses
    src = re.sub(r"^Vpwa pwa.*\n", "", src, flags=re.M)
    src = re.sub(r"^Vpwb pwb.*\n", "", src, flags=re.M)
    src = src.replace(".end\n", "\n".join(extra) + "\n.end\n")
    out = f"{TAG}{KIND}"
elif KIND == "m":
    MIS = float(os.environ.get("MIS_PCT", "0.1")) / 100.0
    rng = np.random.default_rng(0xBFDAC % (2**31))
    for i in range(1, NCELL + 1):
        pat = rf"^Rt{i} c{i}_e 0 750$"
        v = 750.0 * (1.0 + rng.normal(0, MIS))
        src, n = re.subn(pat, f"Rt{i} c{i}_e 0 {v:.4f}", src, flags=re.M)
        assert n == 1, (i, n)
    out = f"{TAG}{KIND}"
else:
    raise SystemExit(f"unknown kind {KIND}")

if MLIM:
    tend = MLIM * TS
    src = re.sub(r"^\.tran (\S+) \S+ 0",
                 lambda m: f".tran {m.group(1)} {tend*1e6:.6f}u 0",
                 src, count=1, flags=re.M)
open(os.path.join(LT, f"bfdac_cosim{out}.cir"), "w").write(src)
print(f"{out}: variant of {TAG} written" +
      (f" (sigma={SIG*1e12:.2f} ps/cell-edge)" if KIND == "j" else
       f" (Rt sigma={MIS*100:.2f}%)"))

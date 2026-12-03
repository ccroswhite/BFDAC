# gen_rtl_variants.py — cosim variants on the RTL-DEM-vector plant (demout_to_pwl).
#
#   <TAG>j  per-cell FF additive jitter: the deck's two global RTZ pulses
#           (Vpwa/Vpwb) are replaced by per-cell PWL gate trains pwaNN/pwbNN
#           with independent gaussian edge jitter — the LVC1G74 D2 term.
#           sigma via env JITTER_PS (default 0.8 ps, the bom allocation).
#   <TAG>m  per-cell static mismatch: gaussian spread on the 64 Rt tail
#           resistors — thermometer element spread the DEM has to shape.
#           sigma via env MIS_PCT (default 0.1 = 0.1%).
#   <TAG>mc combined analog Monte-Carlo draw (env SEED, default 1 -> tag
#           <TAG>mc<SEED>): one realistic board-realization draw across all
#           static mismatch surfaces at once —
#             Rt[i]        sigma 0.1 % (part tolerance)
#             QS ia/ib     area: cell-common 2 % + per-device 2 % (DMMT5551
#                          dual pair: Is and Cjc spread together)
#             Q4i          area 2 % (THAT matched-array tail NPN)
#             Ria/Rib 10 R sigma 0.5 % (base-drive series)
#             Rr1pi/mi     sigma 0.1 % (replica {rsum} resistors)
#             Vcb2m       += N(0,50 mV) p/m cascode Vth asymmetry
#                          (cb2m100 probed +100 mV)
#             Rpad_p/m     N(0,2 R) each (padmis probed +6 R)
#             R_f, R_off   sigma 0.1 % (part tolerance; R_off first
#                          normalized to the shipped symmetric 124.75)
#           The stimulus is unchanged — the DPD/cal vectors embedded in
#           <TAG>'s sel* PWLs were identified on the NOMINAL plant, so each
#           mc run measures calibration-tracking error + mismatch folding,
#           i.e. the realistic split-plant condition. Draw table is logged
#           to bfdac_cosim<out>.draws.txt and embedded as a header comment.
#
# All variants re-use <TAG>'s pwl<TAG>/sel* + nsch vectors (mc/j get their
# own pwl<TAG>{j,v}/ dir only where needed) and clip .tran to -m periods.
#
# Usage: python utils/gen_rtl_variants.py <TAG> <j|m|mc> [-m N]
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
    pd = os.path.join(LT, f"pwl{TAG}j{os.environ.get('VSUF', '')}")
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
    out = f"{TAG}j{os.environ.get('VSUF', '')}"
elif KIND == "m":
    MIS = float(os.environ.get("MIS_PCT", "0.1")) / 100.0
    rng = np.random.default_rng(0xBFDAC % (2**31))
    for i in range(1, NCELL + 1):
        pat = rf"^Rt{i} c{i}_e 0 750$"
        v = 750.0 * (1.0 + rng.normal(0, MIS))
        src, n = re.subn(pat, f"Rt{i} c{i}_e 0 {v:.4f}", src, flags=re.M)
        assert n == 1, (i, n)
    out = f"{TAG}{KIND}"
elif KIND == "mc":
    SEED = int(os.environ.get("SEED", "1"))
    rng = np.random.default_rng(SEED)
    log = [f"mc draw tag={TAG} seed={SEED}",
           "sigmas: Rt 0.1% | QS area com2%+dev2% | Q4 area 2% | Rdrv 0.5% | Rr 0.1%",
           "        Vcb2m +N(0,50mV) | Rpad N(0,2R) | R_f/R_off 0.1% (R_off normalized to 124.75)"]

    def sub1(pat, rep, what):
        global src
        src, n = re.subn(pat, rep, src, count=1, flags=re.M)
        assert n == 1, (what, pat)

    for i in range(1, NCELL + 1):
        v = 750.0 * (1.0 + rng.normal(0, 0.001))
        sub1(rf"^Rt{i} c{i}_e 0 750$", f"Rt{i} c{i}_e 0 {v:.4f}", f"Rt{i}")
        com = rng.normal(0, 0.02)
        for ab in ("a", "b"):
            aq = 1.0 + com + rng.normal(0, 0.02)
            sub1(rf"^QS{i}{ab} (bus_\w+\s+bs{i}\d c{i}_s) Q5551$",
                 rf"QS{i}{ab} \1 Q5551 {aq:.4f}", f"QS{i}{ab}")
        aq4 = 1.0 + rng.normal(0, 0.02)
        sub1(rf"^Q4{i} c{i}_s q4_base c{i}_e QNPN_THAT_NS$",
             rf"Q4{i} c{i}_s q4_base c{i}_e QNPN_THAT_NS {aq4:.4f}", f"Q4{i}")
        for ab, nb in (("a", "1"), ("b", "2")):
            rv = 10.0 * (1.0 + rng.normal(0, 0.005))
            sub1(rf"^R{i}{ab} bs{i}{nb}d bs{i}{nb} 10$",
                 rf"R{i}{ab} bs{i}{nb}d bs{i}{nb} {rv:.4f}", f"R{i}{ab}")
        for pm, qn in (("p", f"qb{i}"), ("m", f"q{i}")):
            rv = 10000.0 * (1.0 + rng.normal(0, 0.001))
            sub1(rf"^Rr1{pm}{i} {qn}\s+ns1{pm} \{{rsum\}}$",
                 rf"Rr1{pm}{i} {qn} ns1{pm} {rv:.2f}", f"Rr1{pm}{i}")

    dcb = rng.normal(0, 0.05)
    sub1(r"^Vcb2m casb2_m 0 DC 4\.37$", f"Vcb2m casb2_m 0 DC {4.37 + dcb:.5f}", "Vcb2m")
    log.append(f"Vcb2m += {dcb*1e3:+.2f} mV")
    for pm in ("p", "m"):
        rp = 286.0 + rng.normal(0, 2.0)
        sub1(rf"^Rpad_{pm} padb_e{pm} vee15 286$", f"Rpad_{pm} padb_e{pm} vee15 {rp:.3f}", f"Rpad_{pm}")
        log.append(f"Rpad_{pm} = {rp:.3f}")
    for nm, base in (("R_off_p", 124.75), ("R_off_m", 124.75), ("R_f_p", 270.0), ("R_f_m", 270.0)):
        node = "col_p" if nm.endswith("_p") else "col_m"
        head = "v_roff" if nm.startswith("R_off") else "out_" + nm[-1]
        v = base * (1.0 + rng.normal(0, 0.001))
        sub1(rf"^{nm}\s+{head}\s+{node}\s+\S+$", f"{nm}  {head}  {node}  {v:.4f}", nm)
        log.append(f"{nm} = {v:.4f}")
    out = f"{TAG}mc{SEED:02d}"
    hdr = "* ---- Monte-Carlo draw " + out + " (seed " + str(SEED) + ") ----\n" + \
          "\n".join("* " + s for s in log) + "\n* ----\n"
    src = hdr + src
    open(os.path.join(LT, f"bfdac_cosim{out}.draws.txt"), "w").write("\n".join(log) + "\n")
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
       f" (Rt sigma={MIS*100:.2f}%)" if KIND == "m" else
       f" (MC seed={SEED})"))

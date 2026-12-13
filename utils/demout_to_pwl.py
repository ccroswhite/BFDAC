# demout_to_pwl.py — feed the RTL's captured DEM cell-selection stream into the
# LTspice cosim plant, bypassing the model dem_sort entirely.
#
#   nw_demout.txt  (tb_noise_waterfall): %016x thermometer word per 6.144 MHz
#                  pace word — bit k = cell k on for that period.
#   nw_demcmd.txt  : %02x code (0..63) per pace word — for nsch + analyzer ref.
#
# Emits, in the LTspice dir:
#   pwl<TAG>/sel01..64.txt  per-cell PWL (0.2 ns edges, same shape as
#                           gen_cosim41.py's output so the plant decks drop in)
#   pwl<TAG>/nsch.txt       code-stream PWL (deck's Vnsch monitor)
#   cosim<TAG>_code.npy     code vector (rtz_fft39.py ideal-popcount reference)
#   bfdac_cosim<TAG>.cir    deck cloned from -base, pwl dir + .tran end patched
#
# Usage: python utils/demout_to_pwl.py <TAG> [-base 125c] [-pref nw_tone_] [-m N] [-skip N] [-warm N] [-tb dir] [-rest] [-ts Hz]
#   -warm N : pre-roll N periods before -skip for chunked runs — sel PWLs cover
#             [skip-N, skip+M), .tran gets Tstart = N*Ts so the recorded window
#             is still exactly M periods. Absorbs filter-memory seam transients
#             (MFB/servo/pi-filter state) so each chunk starts from warm state
#             instead of .ic values. code.npy trims to the recorded window.
#   -ts <Hz> : pace rate — 6144000 (48k family, default) or 5644800 (44.1k
#              family). Retimes every PWL + the deck .param Ts patch; the dem
#              stream itself is rate-agnostic (RTZ_VRES_SWEEP §0).
#   -rest : split-midscale RTZ rest (RTL reg 0x22[1], OPA161X_COSIM_FINDING §6).
#           Emits pwce/pwco (+ skewed pwceb/pwcob) OFF-window gates — cell n
#           rests on bus_p during frames where parity matches — and patches
#           the deck's Bq/Bqb expressions.
import numpy as np
import os
import re
import sys

LT = os.environ.get("COSIM_OUT", r"C:\Users\ccros\Documents\LTspice")
TB = r"C:\Users\ccros\src\BFDAC\Xilinx\Testbench"
TS = 1.0 / 6_144_000                  # pace period = 6.144 MHz (exact)
NCELL = 64

args = sys.argv[1:]
TAG = args[0]
BASE = "125c"
PREF = "nw_"
MLIM = 0
SKIP = 0
REST = False
WARM = 0
for i, a in enumerate(args):
    if a == "-base":   BASE = args[i + 1]
    if a == "-pref":   PREF = args[i + 1]
    if a == "-m":      MLIM = int(args[i + 1])
    if a == "-skip":   SKIP = int(args[i + 1])
    if a == "-warm":   WARM = int(args[i + 1])
    if a == "-tb":     TB = args[i + 1]
    if a == "-out":    LT = args[i + 1]
    if a == "-rest":   REST = True
    if a == "-ts":     TS = 1.0 / float(args[i + 1])

WARM_PAD = 0
if WARM:
    if SKIP >= WARM:
        SKIP -= WARM
    else:
        SKIP = 0
        WARM_PAD = WARM
    if MLIM:
        MLIM += WARM

dem = np.loadtxt(os.path.join(TB, f"{PREF}demout.txt"),
                 converters={0: lambda s: int(s, 16)}, dtype=np.uint64)
cmd = np.loadtxt(os.path.join(TB, f"{PREF}demcmd.txt"),
                 converters={0: lambda s: int(s, 16)}, dtype=np.int64)
if SKIP:
    dem, cmd = dem[SKIP:], cmd[SKIP:]
M = min(dem.size, cmd.size)
if MLIM:
    M = min(M, MLIM)
dem, cmd = dem[:M], cmd[:M]
if WARM_PAD:
    dem = np.concatenate([dem[:WARM_PAD], dem])
    cmd = np.concatenate([cmd[:WARM_PAD], cmd])
    M += WARM_PAD

# popcount check: dem_out ones must equal dem_cmd on every period
pc = np.array([np.uint64(v).item().bit_count() for v in dem], dtype=np.int64)
assert (pc == cmd).all(), f"demout/demcmd popcount mismatch at {np.nonzero(pc != cmd)[0][:8]}"
print(f"{PREF}demout: {M} periods, codes {cmd.min()}..{cmd.max()}, popcount==demcmd OK")

PWL = os.path.join(LT, f"pwl{TAG}")
os.makedirs(PWL, exist_ok=True)
tend = M * TS
for b in range(NCELL):
    s = (dem >> np.uint64(b)) & np.uint64(1)
    lines = [f"0 {int(s[0])}"]
    prev = s[0]
    for i in range(1, M):
        if s[i] != prev:
            t = i * TS
            lines.append(f"{t*1e9:.4f}n {int(prev)}")
            lines.append(f"{(t+0.2e-9)*1e9:.4f}n {int(s[i])}")
            prev = s[i]
    lines.append(f"{tend*1e9:.4f}n {int(prev)}")
    with open(os.path.join(PWL, f"sel{b+1:02d}.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")

lines = [f"0 {int(cmd[0])}"]
prev = cmd[0]
for i in range(1, M):
    if cmd[i] != prev:
        t = i * TS
        lines.append(f"{t*1e9:.4f}n {int(prev)}")
        lines.append(f"{(t+0.2e-9)*1e9:.4f}n {int(cmd[i])}")
        prev = cmd[i]
lines.append(f"{tend*1e9:.4f}n {int(prev)}")
with open(os.path.join(PWL, "nsch.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")

# RTZ gate sources as PWL files, matching the deck's .param gate timing
# (t0=tc=Ts/8, tedge=3n, twid=6*tc, skew=1n on pwb). Self-contained pwl<TAG>/
# means a base deck that references pwl<TAG>/pwa.txt stays valid for any M.
# The '0 1 / 0.0001n 0' preamble makes an OP solve see the gate ON (balanced
# buses) while the transient waveform is unchanged — the mechanism that got
# the vendor-OPA161x deck past its operating-point search.
def emit_gate(fname, td):
    tc, tedge, twid = TS/8, 3e-9, 6*TS/8
    L = ['0 1', '0.0001n 0']
    for i in range(M):
        b = i*TS + td
        for t, v in ((b+tc, 0), (b+tc+tedge, 1),
                     (b+tc+tedge+twid, 1), (b+tc+2*tedge+twid, 0)):
            L.append(f'{t*1e9:.4f}n {v}')
    with open(os.path.join(PWL, fname), 'w') as f:
        f.write('\n'.join(L) + '\n')
emit_gate('pwa.txt', 0.0)
emit_gate('pwb.txt', 1e-9)

# Split-midscale rest gates (complement of the ON gate, ANDed with frame
# parity). RTL detail: the IOB register delays the gate one cell_clk, so the
# output OFF window is phases 0,1 and rest_par toggles mid-window — phase 0
# carries mask(P), phase 1 mask(P'). Deck mapping: div7 of frame i carries
# lvl(i), div0 of frame i+1 carries lvl(i+1) (a 0.2 ns flip at the period
# boundary, same edge shape as the sel PWLs). pwce drives cells whose rest
# bit = i&1 (odd deck index n, bit b=n-1 even); pwco the complement class.
# *_b variants carry the pwb skew for the Qb switch.
def emit_offgate(fname, td, active_odd):
    tc, tedge, twid = TS/8, 3e-9, 6*TS/8
    lvl = lambda i: (i & 1) if active_odd else (1 - (i & 1))
    L = ['0 0', f'0.0001n {lvl(0)}']   # OP preamble: rest OFF (control bias)
    prev = lvl(0)
    for i in range(M):
        b = i*TS + td
        for t, v in ((b+tc, prev), (b+tc+tedge, 0),
                     (b+tc+tedge+twid, 0), (b+tc+2*tedge+twid, lvl(i))):
            if v != prev:
                L.append(f'{t*1e9:.4f}n {v}')
                prev = v
        nxt = lvl(i + 1)
        if nxt != prev:
            L.append(f'{(b+TS)*1e9:.4f}n {prev}')
            L.append(f'{(b+TS+0.2e-9)*1e9:.4f}n {nxt}')
            prev = nxt
    with open(os.path.join(PWL, fname), 'w') as f:
        f.write('\n'.join(L) + '\n')
if REST:
    emit_offgate('pwce.txt',  0.0,  True)
    emit_offgate('pwco.txt',  0.0,  False)
    emit_offgate('pwceb.txt', 1e-9, True)
    emit_offgate('pwcob.txt', 1e-9, False)

np.save(os.path.join(LT, f"cosim{TAG}_code.npy"), cmd[WARM:])

src = open(os.path.join(LT, f"bfdac_cosim{BASE}.cir")).read()
src = src.replace(f"pwl{BASE}", f"pwl{TAG}")
# Deck Ts must equal script TS exactly: the sel PWLs transition at i*TS and
# the deck's RTZ gate (pwa/pwb, PULSE at t0=tc=Ts/8) walks the same grid.
src, np_ = re.subn(r"(\.param\s+Ts=)\S+", f"\\g<1>{{1/{round(1.0 / TS)}}}",
                   src, count=1, flags=re.M)
assert np_ == 1, ".param Ts= not found in base deck"
# Consume the WHOLE .tran line: if the base deck ever gains a maxstep or
# flag token (e.g. "0.3178n uic"), a partial-line match would leave it
# dangling after our insertion and produce a malformed 5-argument .tran.
m = re.search(r"^\.tran \S+ \S+ \S+.*$", src, flags=re.M)
assert m, ".tran line not found"
# maxstep = Ts/512 exactly (0.317891440 ns): caps adaptive timestep so
# step-size modulation on the RTZ edges can't manufacture fake jitter/spurs
# below the -140 dB sensing target. An exact integer submultiple of Ts
# removes any beat between the step ceiling and the 6.144 MHz carrier.
# ~67M pts for 131072 periods.
src = re.sub(r"^\.tran \S+ \S+ \S+.*$",
             f".tran 2n {tend*1e6:.6f}u {WARM*TS*1e6:.6f}u {TS/512*1e9:.9f}n",
             src, count=1, flags=re.M)
# The input-pair mechanism lives at the summing junction (col_*): the error
# the OFF-window encoding drives is (commanded step - achieved feedback),
# which the bandwidth-limited diffout CANNOT show. Save col_p/col_m.
# V(nsch) dropped: exact integer cosim*_code.npy is the better regressor
# (unweighted period-mean of analog V(nsch) carries a code-step-correlated
# lag error from adaptive-timestep edge clustering). iv_diff/out_cm split
# Stage-1 vs Stage-2 + CM health for +1 trace over the old 4-trace set.
src = re.sub(r"^\.save .*$",
             ".save V(diffout) V(col_p) V(col_m) V(iv_diff) V(out_cm) "
             "V(v_vg) V(v_ref_v) V(vsum_p) V(vsum_m) V(vref_dac) "
             "I(R_f_p) I(R_mfb_in_p) I(R_load) I(R_mfb_fb_p) I(R_bo_p)",
             src, count=1, flags=re.M)
# -140 dB-grade solver tolerances (reltol 1e-6, abstol 1e-13, vntol 1e-9).
# numdgt=15 writes .raw traces as float64 — the default float32 mantissa
# quantizes each timepoint at ~2^-24 of full scale, which sits right on top
# of the <= -157 dBFS rtltlin plant-added floor. solver=alt keeps the
# 80-bit x87 matrix solver for stiff vendor-subckt decks.
src = re.sub(r"^\.options .*$",
             ".options gmin=1e-10 abstol=1e-13 solver=alt vntol=1e-9 "
             "reltol=1e-6 trtol=1 plotwinsize=0 numdgt=15",
             src, count=1, flags=re.M)

if REST:
    # OFF-window rest gate sources, next to Vpwa/Vpwb. Deck cell n is bit
    # b=n-1 of the sel word: odd n -> pwce class, even n -> pwco class.
    ins = (f'VpwcE pwc_e 0 PWL file="pwl{TAG}\\pwce.txt"\n'
           f'RpwcE pwc_e 0 1Meg\n'
           f'VpwcO pwc_o 0 PWL file="pwl{TAG}\\pwco.txt"\n'
           f'RpwcO pwc_o 0 1Meg\n'
           f'VpwcEB pwc_eb 0 PWL file="pwl{TAG}\\pwceb.txt"\n'
           f'RpwcEB pwc_eb 0 1Meg\n'
           f'VpwcOB pwc_ob 0 PWL file="pwl{TAG}\\pwcob.txt"\n'
           f'RpwcOB pwc_ob 0 1Meg\n')
    anchor = "R_pwb pwb 0 1Meg\n"
    assert src.count(anchor) == 1, "pwb pulldown anchor not found"
    src = src.replace(anchor, anchor + ins)
    for n in range(1, NCELL + 1):
        g  = "pwc_e"  if (n - 1) % 2 == 0 else "pwc_o"
        gb = "pwc_eb" if (n - 1) % 2 == 0 else "pwc_ob"
        old_q  = f"V={{3.3*V(sel{n})*V(pwa)}}"
        new_q  = f"V={{3.3*(V(sel{n})*V(pwa)+V({g}))}}"
        old_qb = f"V={{3.3*(1-V(sel{n})*V(pwb))}}"
        new_qb = f"V={{3.3*(1-V(sel{n})*V(pwb)-V({gb}))}}"
        assert src.count(old_q) == 1,  f"Bq{n} form not found"
        assert src.count(old_qb) == 1, f"Bqb{n} form not found"
        src = src.replace(old_q, new_q).replace(old_qb, new_qb)
    print(f"cosim{TAG}: split-midscale rest patch applied (128 B-expr, 4 gates)")

with open(os.path.join(LT, f"bfdac_cosim{TAG}.cir"), "w") as f:
    f.write(src)
print(f"cosim{TAG}: deck from {BASE}, {M} periods ({tend*1e3:.3f} ms), pwl{TAG}/ written")

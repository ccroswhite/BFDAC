# patch_rail.py (R131 run 6) - rail-tone injection on a cosim deck: one multisine of
# 120 Hz + 1 kHz + 15 kHz, each 1 mVrms, riding on the rail's DC value.
#   RAIL=vref  : V_ref 1.25 V cell-current reference (behind R_bias/C_q4, 7.2 Hz)
#   RAIL=ve1   : Ve1 7.2 V replica PNP emitter rail
#   RAIL=v33ff : FF output high level (3.3 V in every Bq/Bqb source)
#   RAIL=vee15 : V_n15r -15 V pad / cascode-padding rail
# Read with rail_read.py against an un-injected deck built from the same stream.
# Usage: RAIL=<rail> python patch_rail.py <tag>
import os
import re
import sys

LT = r"C:\Users\ccros\Documents\LTspice"
TONES = (120.0, 1000.0, 15000.0)
A = 1.41421356e-3            # 1 mVrms
tag, rail = sys.argv[1], os.environ["RAIL"]
cir = rf"{LT}\bfdac_cosim{tag}.cir"
src = open(cir).read()
ms = " + ".join(f"{A}*sin(2*pi*{f:g}*time)" for f in TONES)
DC = {"vref": (r"^V_ref\s+vref\s+0\s+DC 1\.25$", "B_ref vref 0 V={1.25 + %s}"),
      "ve1": (r"^Ve1\s+ve1 0 DC 7\.2$", "B_e1 ve1 0 V={7.2 + %s}"),
      "vee15": (r"^V_n15r\s+vee15\s+0\s+DC -15$", "B_n15r vee15 0 V={-15 + %s}")}
if rail in DC:
    pat, new = DC[rail]
    src, n = re.subn(pat, new % ms, src, count=1, flags=re.M)
    assert n == 1, rail
elif rail == "v33ff":
    src, n = re.subn(r"^(Bqb?\d+ \S+ 0 V=\{)3\.3\*", r"\1V(v33ff)*", src, flags=re.M)
    assert n == 128, n
    src = src.replace("\n.temp", f"\nB_v33ff v33ff 0 V={{3.3 + {ms}}}\n.temp", 1)
else:
    sys.exit(f"unknown RAIL {rail}")
src = src.replace("\n* BFDAC", "\n* BFDAC", 1)
src = re.sub(r"^(\* BFDAC CO-SIM v\S+)", rf"\1 [R131 rail tones on {rail}: 120/1k/15k Hz, 1 mVrms each]", src, count=1, flags=re.M)
open(cir, "w").write(src)
print(f"{cir}: {rail} multisine injected ({n} edits)")

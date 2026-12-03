# python raw_progress.py <tag> [...]: sim-time progress of a running LTspice batch job from its .raw tail.
import os, re, struct, sys

LT = r"C:\Users\ccros\Documents\LTspice"


def tstop(cir):
    for ln in open(cir, errors="ignore"):
        if ln.lower().startswith(".tran"):
            m = re.match(r"^([\d.]+(?:e-?\d+)?)([munpf]?)$", ln.split()[2], re.I)
            return float(m.group(1)) * {"": 1, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}[m.group(2).lower()]


for tag in sys.argv[1:]:
    raw = os.path.join(LT, f"bfdac_cosim{tag}.raw")
    data = open(raw, "rb").read()
    hdr_end = data.find("Binary:\n".encode("utf-16-le"))
    hdr = data[:hdr_end].decode("utf-16-le")
    nvar = int(re.search(r"No\. Variables:\s*(\d+)", hdr).group(1))
    rec = 8 * nvar if "double" in re.search(r"Flags:(.*)", hdr).group(1) else 8 + 4 * (nvar - 1)
    body = len(data) - hdr_end - len("Binary:\n".encode("utf-16-le"))
    npts = body // rec
    off = hdr_end + len("Binary:\n".encode("utf-16-le")) + (npts - 1) * rec
    t = abs(struct.unpack("<d", data[off:off + 8])[0])
    ts = tstop(os.path.join(LT, f"bfdac_cosim{tag}.cir"))
    print(f"{tag}: t={t*1e3:.3f} ms of {ts*1e3:.3f} ms = {100*t/ts:.1f}%  ({npts} pts)")

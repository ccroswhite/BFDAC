# rtz_noise_floor.py — integrated 20 Hz-20 kHz noise floor of a cosim .raw
# output, for the RTL-DEM-vector runs (demout_to_pwl.py).
#
# Method = noise_waterfall.py's: boxcar period-average V(diffout) to the
# 6.144 MHz pace rate (rtz_inl.period_avg), Kaiser beta=38, integrate band
# power excluding fundamental ±12 bins, report SNR re fundamental + absolute
# floor re FS. The deck's diffout is already code-scaled (28/Rf per cell,
# FS swing = 28 like dem_cmd), so lsb_fs = 28.
#
# Usage: python utils/rtz_noise_floor.py <TAG> [M] [DISCARD_PERIODS]
import numpy as np
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from read_ltraw import read_raw
from rtz_inl import period_avg, Ts

LT = r"C:\Users\ccros\Documents\LTspice"
K = 12
BETA = 38
F_LO, F_HI = 20.0, 20e3
FS_PACE = 1.0 / Ts          # 6.144 MHz

TAG = sys.argv[1]
M = int(sys.argv[2]) if len(sys.argv) > 2 else 0
DISCARD = int(sys.argv[3]) if len(sys.argv) > 3 else 512

names, data = read_raw(rf"{LT}\bfdac_cosim{TAG}.raw")
t, d = data[0], data[names.index("V(diffout)")]
m_max = int(t[-1] / Ts)
if M == 0 or M > m_max:
    M = m_max
print(f"raw: {len(t)} pts, t_end={t[-1]*1e3:.2f} ms -> {M} pace periods "
      f"(discard first {DISCARD})")

pav = rf"{LT}\cosim{TAG}_pavg_rtl.npy"
if os.path.exists(pav):
    a = np.load(pav)
else:
    a = np.array([period_avg(t, d, k * Ts, (k + 1) * Ts) for k in range(M)])
    np.save(pav, a)

x = a[DISCARD:] - a[DISCARD:].mean()
n = x.size
w = np.kaiser(n, BETA)
cg = (w ** 2).sum() / n
X = np.abs(np.fft.rfft(x * w)) ** 2 / (n / 2) / n / cg
f = np.fft.rfftfreq(n, 1 / FS_PACE)
band = (f >= F_LO) & (f <= F_HI)
bi = int(np.argmax(X * band))
mask = band.copy()
mask[max(bi - K, 0):bi + K + 1] = False
fund, noise = X[bi], X[mask].sum()
snr = 10 * np.log10(fund / noise) if noise > 0 else 999.0
floor = 10 * np.log10(noise / (28.0 ** 2 / 2)) if noise > 0 else -999.0
print(f"fund@{f[bi]:.1f} Hz ({20*np.log10(np.sqrt(2*fund)/28):+.1f} dBFS)  "
      f"SNR={snr:.1f} dB  floor={floor:.1f} dBFS")

# spur census: any in-band bin above -120 dB re fundamental
spur = 10 * np.log10(X[mask] / fund)
big = spur[spur > -120]
print(f"spurs >-120 dBc in band: {big.size}" +
      (f"  worst {spur.max():.1f} dBc @ {f[mask][spur.argmax()]:.0f} Hz"
       if big.size else ""))

# quarter-capture floors: does the floor wander across the vector?
q = x.size // 4
for i in range(4):
    s = x[i * q:(i + 1) * q] - x[i * q:(i + 1) * q].mean()
    wq = np.kaiser(q, BETA)
    Xq = np.abs(np.fft.rfft(s * wq)) ** 2 / (q / 2) / q / ((wq ** 2).sum() / q)
    fq = np.fft.rfftfreq(q, 1 / FS_PACE)
    bq = (fq >= F_LO) & (fq <= F_HI)
    biq = np.argmax(Xq * bq)
    mq = bq.copy(); mq[max(biq - K, 0):biq + K + 1] = False
    fl = 10 * np.log10(Xq[mq].sum() / (28.0 ** 2 / 2))
    print(f"  Q{i}: floor {fl:7.1f} dBFS")

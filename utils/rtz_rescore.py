# rtz_rescore.py — corrected 20 Hz-20 kHz integrated noise-floor rescore for the
# RTL-vector cosim runs (rtlt/rtls/rtltlin). Implements the methodology in
# docs/RTZ_COSIM_REPORT.md §2.5:
#
#   - period-average V(diffout) to the 6.144 MHz pace rate (boxcar), or reuse
#     the cached cosim<TAG>_pavg_rtl.npy
#   - Kaiser beta=13 window (~-100 dB sidelobes, +-4.5-bin mainlobe — enough for
#     a -70 dBFS tone; beta=38's +-24-bin mainlobe is the artifact that inflated
#     the first-pass floor to -118)
#   - window-WEIGHTED DC removal: x -= sum(w*x)/sum(w)  (an unweighted mean on a
#     non-integer-cycle window injects fake DC, which then blooms across bins
#     1..4 through the window's own mainlobe)
#   - DC guard: exclude bins 0..4 (DC's mainlobe skirt)
#   - fund notch: exclude fund +-6 bins; fund power = notch-region sum so the
#     windowed mainlobe energy is counted as tone, not noise
#   - flat-density fill: excluded bins are filled at the included-band median
#     density so the notch doesn't undercount integrated noise
#   - true FS normalization: analog FS amplitude = 32 * (measured tone gain),
#     code FS amplitude = 32 codes. Tone gain is measured per-run as
#     sqrt(fund_power_analog / fund_power_code) (0.0327 diffout-units/code).
#
# Usage: python utils/rtz_rescore.py [rtlt rtls rtltlin]
import numpy as np
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from rtz_inl import Ts

LT = r"C:\Users\ccros\Documents\LTspice"
DISCARD = 512            # warmup periods dropped at capture head
DC_GUARD = 4             # bins 0..4 excluded (DC mainlobe skirt)
FUND_NOTCH = 6           # bins excluded each side of the fund
K_BETA = 13


def windowed_band(x, tone):
    """Return (in-band noise power, fund power incl. mainlobe, X, f, band)."""
    n = len(x)
    w = np.kaiser(n, K_BETA)
    x = x - np.sum(w * x) / np.sum(w)          # window-weighted DC removal
    X = np.abs(np.fft.rfft(x * w)) ** 2 / (((w ** 2).sum() / n) * n * n / 2)
    f = np.fft.rfftfreq(n, Ts)
    band = (f >= 20.0) & (f <= 20e3)
    excl = np.zeros(n // 2 + 1, bool)
    excl[:DC_GUARD + 1] = True
    fund = 0.0
    if tone:
        bi = int(np.argmax(X * band))
        fund = X[max(bi - 4, 0):bi + 5].sum()  # count full windowed mainlobe
        excl[max(bi - FUND_NOTCH, 0):bi + FUND_NOTCH + 1] = True
    incl = band & ~excl
    fill = (band & excl).sum() * np.median(X[incl])
    return X[incl].sum() + fill, fund, X, f, band


def main(tags):
    gain = None
    rows = []
    for tag in tags:
        tone = not tag.endswith("s")
        a = np.load(rf"{LT}\cosim{tag}_pavg_rtl.npy")[DISCARD:]
        ctag = "rtlt" if tag == "rtltlin" else tag   # rtltlin reuses rtlt vector
        c = np.load(rf"{LT}\cosim{ctag}_code.npy")[DISCARD:DISCARD + len(a)].astype(float)
        na, fa, Xa, f, band = windowed_band(a, tone)
        nc, fc, _, _, _ = windowed_band(c, tone)
        if tone and gain is None:
            gain = np.sqrt(fa / fc)                  # diffout-units per code
        fsA = (32 * gain) ** 2 / 2
        fsC = 32 ** 2 / 2
        dBa = 10 * np.log10(na / fsA)
        dBc = 10 * np.log10(nc / fsC)
        plant = 10 * np.log10(na / fsA - nc / fsC)
        rows.append((tag, tone, dBa, dBc, plant))
        print(f"{tag:8s} tone={int(tone)}: analog {dBa:7.1f} | code {dBc:7.1f} | "
              f"plant-added {plant:7.1f} dBFS" +
              (f"   fundA {10*np.log10(fa/fsA):6.1f} fundC {10*np.log10(fc/fsC):6.1f}"
               if tone else ""))
    if gain is not None:
        print(f"\nmeasured tone gain: {gain:.4f} diffout/code "
              f"(FS amplitude = {32*gain:.3f} units)")


if __name__ == "__main__":
    main(sys.argv[1:] or ["rtlt", "rtls", "rtltlin"])

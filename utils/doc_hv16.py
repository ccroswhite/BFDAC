#!/usr/bin/env python3
"""Readable schematic of the Tub-1 +-18VAC -> +-16V prereg chain.

Topology verified against hw/kicad_tub1/_net.xml:
 - bridge: rail diodes AC->raw rail; return diodes ret-bus->AC leg
 - snubbers: series RC across each diode (AC leg ->C-> SNxxxx ->R-> rail)
 - +rail shunts to GND; -rail reservoirs to VBK16N bus, ladder/out caps to GND
 - DMP: node ->C-> DMP junction ->R-> GND  (series damper)
 - FB: VBK ->Rtop-> FB16x ->Rbot-> GND ; RT ->GND (+) / VBK16N (-)
 - LDO bank: IN=VRAW16x_F, OUT ->ballast-> P16A/N16A bus
 - per bank: SET bus ->C+R->GND ; ENUV divider VRAWx_F->R->ENUV->R->GND
             PGF node ->R->P16A pullup + R,C ->GND ; PG -> PG_ALL
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle, Circle
import numpy as np

fig, ax = plt.subplots(figsize=(26, 12))
ax.set_xlim(0, 258); ax.set_ylim(0, 142); ax.axis("off")
fig.patch.set_facecolor("white")

POS = "#b02020"; NEG = "#5b2fa8"; W = "#111111"; DIM = "#444444"
LW = 1.7
FS = 8; FSN = 9

def wire(x0, y0, x1, y1, c=W):
    ax.plot([x0, x1], [y0, y1], color=c, lw=LW, solid_capstyle="round")

def node(x, y, c=W):
    ax.add_patch(Circle((x, y), 0.6, fc=c, ec=c))

def ref(x, y, t, ha="center", fs=FS, c=DIM):
    ax.text(x, y, t, ha=ha, fontsize=fs, color=c, family="monospace")

def diode(x0, y0, x1, y1, ref_t, c=W, rlab=None):
    dx, dy = x1 - x0, y1 - y0
    L = np.hypot(dx, dy); ux, uy = dx / L, dy / L
    px, py = -uy, ux
    s = 1.35
    cx, cy = x0 + dx * 0.5, y0 + dy * 0.5
    tip = (cx + ux * s, cy + uy * s)
    b1 = (cx - ux * s + px * s, cy - uy * s + py * s)
    b2 = (cx - ux * s - px * s, cy - uy * s - py * s)
    wire(x0, y0, cx - ux * s, cy - uy * s, c)
    bx_, by_ = cx + ux * s * 1.5, cy + uy * s * 1.5
    ax.plot([bx_ + px * s, bx_ - px * s], [by_ + py * s, by_ - py * s],
            color=c, lw=LW + 1)
    ax.add_patch(Polygon([tip, b1, b2], closed=True, fc="white", ec=c,
                         lw=LW, zorder=5))
    wire(cx + ux * s * 1.5, cy + uy * s * 1.5, x1, y1, c)
    lx, ly = rlab if rlab else (cx - px * 3.0, cy - py * 3.0)
    ax.text(lx, ly, ref_t, fontsize=FS - 1, color=DIM, ha="center",
            family="monospace")

def cap(x, y0, y1, ref_t, pol=False, c=W, pos_top=True):
    ym = (y0 + y1) / 2
    wire(x, y0, x, ym - 1.5, c)
    ax.plot([x - 2.8, x + 2.8], [ym - 1.5, ym - 1.5], color=c, lw=LW + 1)
    ax.plot([x - 2.8, x + 2.8], [ym + 1.5, ym + 1.5], color=c, lw=LW + 1)
    wire(x, ym + 1.5, x, y1, c)
    if pol:
        py_ = ym - 2.6 if pos_top else ym + 3.4
        ax.text(x - 4.2, py_, "+", fontsize=10, color=c)
    ax.text(x + 3.4, ym, ref_t, fontsize=FS - 1, color=DIM, va="center",
            family="monospace")

def resv(x, y0, y1, ref_t, c=W, lab_side=1):
    ytop, ybot = max(y0, y1), min(y0, y1)
    wire(x, y0, x, ytop - 1.6, c)
    ax.add_patch(Rectangle((x - 1.5, ybot + 1.6), 3.0, ytop - ybot - 3.2,
                           fc="white", ec=c, lw=LW))
    wire(x, ybot + 1.6, x, y1, c)
    ax.text(x + 3.0 * lab_side, (y0 + y1) / 2, ref_t, fontsize=FS - 1,
            color=DIM, va="center", family="monospace")

def ind(x0, y, x1, ref_t, c=W):
    n = 4; span = x1 - x0 - 4
    wire(x0, y, x0 + 2, y, c)
    for i in range(n):
        cx0 = x0 + 2 + span * i / n
        r = span / (2 * n)
        th = np.linspace(0, np.pi, 30)
        ax.plot(cx0 + r + r * np.cos(th), y + r * np.sin(th), color=c, lw=LW)
    wire(x1 - 2, y, x1, y, c)
    ax.text((x0 + x1) / 2, y + 3.6, ref_t, ha="center", fontsize=FS,
            color=DIM, family="monospace")

def gnd(x, y, c=W):
    wire(x, y, x, y - 1.8, c)
    for i, s in enumerate((3.6, 2.4, 1.2)):
        ax.plot([x - s, x + s], [y - 1.8 - i * 1.3] * 2, color=c, lw=LW)

def icbox(x, y, wd, h, ref_t, name, pl, pr, c=W, pin_dy=6, pin_gap=4):
    """Pins at py = y+h-pin_dy-i*pin_gap, listed top-down."""
    ax.add_patch(Rectangle((x, y), wd, h, fc="white", ec=c, lw=LW + 0.5,
                           zorder=4))
    ax.text(x + wd / 2, y + h - 2.8, name, ha="center", fontsize=FS,
            weight="bold", color=c, zorder=5)
    ax.text(x + wd / 2, y + h - 5.8, ref_t, ha="center", fontsize=FS - 1,
            color=DIM, family="monospace", zorder=5)
    ys_l, ys_r = [], []
    for i, p in enumerate(pl):
        py = y + h - pin_dy - i * pin_gap
        wire(x - 3, py, x, py, c)
        ax.text(x + 0.8, py, p, fontsize=FS - 2, color=c, va="center", zorder=5)
        ys_l.append(py)
    for i, p in enumerate(pr):
        py = y + h - pin_dy - i * pin_gap
        wire(x + wd, py, x + wd + 3, py, c)
        ax.text(x + wd - 0.8, py, p, fontsize=FS - 2, color=c, va="center",
                ha="right", zorder=5)
        ys_r.append(py)
    return ys_l, ys_r

ax.text(129, 138, "Tub-1 pre-regulator:  J925  (2 x 18 VAC)  ->  bridge  ->  "
        "reservoir  ->  buck + filter ladder  ->  LDO bank  ->  +/-16 V",
        ha="center", fontsize=15, weight="bold", color=W)

def rail(yr, c, neg=False):
    """One rail chain. yr = raw-rail wire y."""
    wind = "B" if neg else "A"
    di = 4 if neg else 0
    ybot = yr - 20                      # reservoir cap bottom
    ret_y = yr - 34 if neg else None    # VBK16N return bus y
    sw_y = yr - 10                      # buck SW pin = chain level

    # ---- J925 ----
    icbox(4, yr - 22, 11, 26, "J925", "J925", [], ["1", "2", "3", "4"], DIM,
          pin_dy=9, pin_gap=5)
    if not neg:
        ref(9.5, yr + 5.8, "pins 1,2 = AC18A   3,4 = AC18B", fs=6.5)

    # ---- bridge diamond ----
    bx, by = 38, yr - 10
    tv, bv, lv, rv = (bx, by + 7), (bx, by - 7), (bx - 8, by), (bx + 8, by)
    dn = ["D7801", "D7802", "D7803", "D7804"] if not neg else \
         ["D7805", "D7806", "D7807", "D7808"]
    diode(*lv, *tv, dn[0], c, rlab=(bx - 12.5, by + 5))
    diode(*rv, *tv, dn[1], c, rlab=(bx + 12.5, by + 5))
    diode(*bv, *lv, dn[2], c, rlab=(bx - 12.5, by - 6.5))
    diode(*bv, *rv, dn[3], c, rlab=(bx + 12.5, by - 6.5))
    for vx_, vy_ in (tv, bv, lv, rv):
        node(vx_, vy_, c)
    py_l = yr - 12 if not neg else yr - 22   # leg _1 -> left vertex
    py_r = yr - 7 if not neg else yr - 17    # leg _2 -> right vertex
    wire(18, py_l, lv[0], by)
    ax.text(20, py_l - 3.4, f"AC18{wind}_1", fontsize=FSN - 1, color=DIM)
    wire(18, py_r, rv[0], by)
    ax.text(20, py_r + 1.6, f"AC18{wind}_2", fontsize=FSN - 1, color=DIM)
    ref(bx, by - 14.5, "series RC across each diode:\nC789%d-9%d + R789%d-9%d"
        % (1 + di, 4 + di, 1 + di, 4 + di), fs=6.5)
    # DC out
    wire(*tv, bx, yr, c); node(bx, yr, c)
    ax.text(bx + 1.5, yr + 2.2,
            ("VRAWN_HI (~-24V)" if neg else "VRAW16P (~+24V)"),
            fontsize=FSN, color=c, weight="bold")
    wire(bx, yr, 77, yr, c)
    if not neg:
        wire(*bv, bx, by - 11); gnd(bx, by - 11)
    else:
        wire(*bv, bx, ret_y); node(bx, ret_y, NEG)
        ax.text(46, ret_y + 2.0, "VBK16N  (- winding return / -buck out)",
                fontsize=FS - 1, color=NEG)

    # ---- reservoir + films + bleeder + buck-in caps ----
    cap(56, yr, ybot, ["C7801", "C7802"][neg], pol=True, c=c,
        pos_top=not neg)
    ref(56, ybot - 7.5, "10mF", fs=6.5)
    cap(63, yr, ybot, ["C7805/07", "C7806/08"][neg], c=c)
    resv(70, yr, ybot, ["R7801", "R7802"][neg], c)
    cap(75, yr, ybot, ["C7809-11", "C7824-26"][neg], c=c)
    for xx in (56, 63, 70, 75):
        if not neg:
            gnd(xx, ybot)
        else:
            wire(xx, ybot, xx, ret_y, NEG); node(xx, ret_y, NEG)

    # ---- buck ----
    un = "U7813" if not neg else "U7814"
    (yp_vin,), (yp_sw, yp_bst, yp_fb, yp_rt) = icbox(
        80, yr - 24, 15, 20, un, "LMR38010", ["VIN"],
        ["SW", "BST", "FB", "RT"], c, pin_dy=6, pin_gap=4)
    wire(77, yr, 77, yp_vin, c); node(77, yr, c)
    wire(98, yp_sw, 101, yp_sw, c); node(101, yp_sw, c)
    ax.text(99, yp_sw + 2.6, "SW16" + ("N" if neg else "P"),
            fontsize=FS - 1, color=DIM, ha="center")
    wire(98, yp_bst, 99.5, yp_bst, c)
    cap(99.5, yp_sw, yp_bst, ["C7812", "C7827"][neg], c=c)
    # RT: +rail to GND, -rail to VBK16N bus
    wire(98, yp_rt, 104, yp_rt, c)
    resv(104, yp_rt, yp_rt - 6, ["R7805", "R7810"][neg], c)
    if not neg:
        gnd(104, yp_rt - 6)
    else:
        wire(104, yp_rt - 6, 104, ret_y, NEG); node(104, ret_y, NEG)

    # ---- filter ladder ----
    x = 101
    stages = [
        ("L7801", "VBK16P (~+18V)", ["C7813-16"], None),
        ("L7803", "VF16P", ["C7818/19"], ("C7820", "R7808")),
        ("L7805", "VRAW16P_F", ["C7821/22/48"], ("C7823", "R7809")),
    ] if not neg else [
        ("L7802", "VBK16N (~-18V)", ["C7828-31"], None),
        ("L7804", "VF16N", ["C7833/34"], ("C7835", "R7813")),
        ("L7806", "VRAW16N_F", ["C7836/37/78"], ("C7838", "R7814")),
    ]
    for i, (lname, nname, shunts, dmp) in enumerate(stages):
        ind(x, sw_y, x + 14, lname, c)
        x += 14
        node(x, sw_y, c)
        ax.text(x + 4, sw_y + 5.2, nname, fontsize=FSN - 1, color=c,
                weight="bold")
        items = list(shunts) + ([dmp] if dmp else [])
        span = 5 + len(items) * 7
        wire(x, sw_y, x + span + 4, sw_y, c)
        for j, item in enumerate(items):
            xx = x + 5 + j * 7
            if isinstance(item, tuple):  # series RC damper -> GND
                cref, rref = item
                cap(xx, sw_y, sw_y - 4.5, cref, c=c)
                node(xx, sw_y - 4.5, c)
                resv(xx, sw_y - 4.5, sw_y - 10, rref, c)
                gnd(xx, sw_y - 10)
            else:
                cap(xx, sw_y, sw_y - 9, item, c=c)
                gnd(xx, sw_y - 9)
        if i == 0:  # FB divider hangs off the VBK node
            fbx = x
            resv(fbx, sw_y, sw_y - 8, ["R7806", "R7812"][neg], c)
            node(fbx, sw_y - 8, c)
            resv(fbx, sw_y - 8, sw_y - 14, ["R7807", "R7811"][neg], c)
            gnd(fbx, sw_y - 14)
            ax.text(fbx - 2.2, sw_y - 8, "FB16" + ("N" if neg else "P"),
                    fontsize=FS - 1, ha="right", va="center", color=DIM)
            wire(98, yp_fb, fbx, yp_fb, c)   # FB pin -> mid node (same y)
        x += span + 4
    vx = x
    node(vx, sw_y, c)

    # ---- LDO bank: 6 paralleled (3 drawn) ----
    un_ = "LT3045" if not neg else "LT3094"
    us = ["U7801", "U7803", "U7806"] if not neg else ["U7807", "U7809", "U7812"]
    br = ["R7821", "R7823", "R7826"] if not neg else ["R7851", "R7853", "R7856"]
    enuv, setn, pgfn = (["ENUV_P16A", "SET_P16A", "PGF_P16A"] if not neg
                        else ["ENUV_N16A", "SET_N16A", "PGF_N16A"])
    bx0 = vx + 6
    busx = bx0 + 33
    for i in range(3):
        byy = sw_y + 2 - i * 20
        (yp_in, yp_en, yp_set), (yp_out, yp_pgf, yp_pg) = icbox(
            bx0, byy, 13, 19, us[i], un_,
            ["IN", "EN", "SET"], ["OUT", "PGF", "PG"], c,
            pin_dy=4, pin_gap=4.5)
        wire(vx, sw_y, vx, yp_in, c)
        wire(vx, yp_in, bx0 - 3, yp_in, c)
        # net-label stubs on the shared pins
        for yy, lab in ((yp_en, enuv), (yp_set, setn)):
            ax.text(bx0 - 4.2, yy, lab, fontsize=FS - 2, ha="right",
                    va="center", color=DIM, family="monospace")
        for yy, lab in ((yp_pgf, pgfn), (yp_pg, "PG_ALL")):
            ax.text(bx0 + 16.4, yy, lab, fontsize=FS - 2, ha="left",
                    va="center", color=DIM, family="monospace")
        wire(bx0 + 16, yp_out, bx0 + 18, yp_out, c)
        ax.add_patch(Rectangle((bx0 + 18, yp_out - 1.4), 6, 2.8, fc="white",
                               ec=c, lw=LW))
        wire(bx0 + 24, yp_out, busx, yp_out, c)
        ax.text(bx0 + 21, yp_out + 2.6, br[i], fontsize=FS - 2, ha="center",
                color=DIM, family="monospace")
    ref(bx0 + 16, sw_y + 27, "x6 parallel: " +
        ("U7801-06" if not neg else "U7807-12"), fs=7.5)
    # output bus + out caps
    wire(busx, sw_y + 17, busx, sw_y - 20, c)
    node(busx, sw_y - 8, c)
    wire(busx, sw_y - 8, busx + 6, sw_y - 8, c)
    cap(busx + 6, sw_y - 8, sw_y - 20, ["C7841-46", "C7871-76"][neg],
        pol=True, c=c, pos_top=not neg)
    gnd(busx + 6, sw_y - 20)
    ax.text(busx + 1.5, sw_y - 24,
            ("P16A (+16V)" if not neg else "N16A (-16V)") +
            "  ->  J7703/J7704", fontsize=FSN, color=c, weight="bold")

    # ---- bank common networks callout ----
    cy = 62 if not neg else 4          # callout frame bottom
    cx = 122
    ax.add_patch(Rectangle((cx, cy), 78, 26, fc="none", ec=DIM, lw=0.8,
                           ls="--"))
    ax.text(cx + 39, cy + 22.5, "LDO bank common nets (all 6)",
            ha="center", fontsize=FS - 1, color=DIM)
    ny = cy + 17                       # net-node row
    # SET: node -> C || R -> GND
    ax.text(cx + 7, ny + 2.6, setn + " (SET pins)", fontsize=6.5,
            color=DIM, family="monospace")
    cap(cx + 5, ny, ny - 8, ["C7851", "C7881"][neg], c=c)
    resv(cx + 13, ny, ny - 8, ["R7831", "R7861"][neg], c)
    gnd(cx + 5, ny - 8); gnd(cx + 13, ny - 8)
    wire(cx + 2, ny, cx + 16, ny, c); node(cx + 5, ny, c); node(cx + 13, ny, c)
    # ENUV divider
    ax.text(cx + 29, ny + 2.6, enuv + " (EN pins)", fontsize=6.5,
            color=DIM, family="monospace")
    ax.text(cx + 23, ny + 1.2, "VRAW16" + ("N" if neg else "P") + "_F",
            fontsize=6.5, ha="right", color=c, family="monospace")
    resv(cx + 29, ny, ny - 5, ["R7834", "R7864"][neg], c)
    node(cx + 29, ny - 5, c)
    resv(cx + 29, ny - 5, ny - 10, ["R7835", "R7865"][neg], c)
    gnd(cx + 29, ny - 10)
    wire(cx + 23, ny, cx + 29, ny, c)
    # PGF filter: pullup to rail + R||C to GND
    ax.text(cx + 49, ny + 2.6, pgfn + " (PGF pins)", fontsize=6.5,
            color=DIM, family="monospace")
    ax.text(cx + 42, ny + 1.2, "P16A" if not neg else "N16A",
            fontsize=6.5, ha="right", color=c, family="monospace")
    resv(cx + 49, ny, ny - 5, ["R7832", "R7862"][neg], c)
    node(cx + 49, ny - 5, c)
    resv(cx + 49, ny - 5, ny - 10, ["R7833", "R7863"][neg], c)
    cap(cx + 56, ny - 5, ny - 10, ["C7852", "C7882"][neg], c=c)
    wire(cx + 49, ny - 5, cx + 56, ny - 5, c)
    gnd(cx + 49, ny - 10); gnd(cx + 56, ny - 10)
    wire(cx + 43, ny, cx + 49, ny, c)
    ax.text(cx + 62, ny + 2.6, "PG_ALL (PG pins)", fontsize=6.5,
            color=DIM, family="monospace")
    ax.text(cx + 62, ny - 3, "common open-drain\\n-> system monitor",
            fontsize=6.5, color=DIM, family="monospace")
    return ret_y

rail(118, POS, neg=False)
ret = rail(60, NEG, neg=True)
wire(38, ret, 118, ret, NEG)          # VBK16N bus across the sheet

ax.text(129, 2, "SNxxxx = series-RC snubber junction   |   DMP16x = damper "
        "junction (series RC)   |   FB16x = buck feedback tap   |   "
        "BAL_x = LDO ballast junction", ha="center", fontsize=9, color=DIM)

fig.tight_layout()
fig.savefig("hw/kicad_tub1/prereg_18v_schem.png", dpi=150, facecolor="white")
print("wrote hw/kicad_tub1/prereg_18v_schem.png")

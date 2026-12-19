#!/usr/bin/env python3
"""Render bfdac_tub1.kicad_pcb placement to a PNG floorplan view.

Reads the generated board, draws the Edge.Cuts outline (incl. T cutout),
each footprint's measured bbox colored by sheet/domain, and labels.
Usage: python utils/render_tub1.py [out.png]
"""
import os, re, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "hw", "kicad_tub1_hand", "tub1_hand.kicad_pcb")
OUT = os.path.join(HERE, "..", "hw", "kicad_tub1", "placement_hand.png")

COLORS = {"ACENTRY": "#d04040", "PREREG": "#3060c0", "AP": "#30a060",
          "MH": "#888888", "?": "#aaaaaa"}


def rects(fp):
    b = fp.get("bbox")
    return b


def main():
    x = open(PCB, encoding="utf-8").read()
    # edge cuts
    fig, ax = plt.subplots(figsize=(13, 15))
    ax.set_facecolor("#101418")
    for m in re.finditer(r'\(gr_line \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\)'
                         r'.*?"Edge.Cuts"', x, re.S):
        ax.plot([float(m.group(1)), float(m.group(3))],
                [float(m.group(2)), float(m.group(4))], color="#e8e8e8", lw=1.5)
    # footprints
    sys.path.insert(0, HERE)
    import importlib
    gen = importlib.import_module("gen_tub1_pcb")
    netx = open(os.path.join(HERE, "..", "hw", "kicad_tub1", "_net.xml"), encoding="utf-8").read()
    comps, _ = gen.parse_netlist(netx)
    pos = gen.sch_positions()
    blocks = re.split(r'\n  (?=\(footprint)', x)
    n = 0
    for b in blocks:
        fm = re.search(r'\(footprint "([^"]+)"', b)
        m = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', b)
        rm = re.search(r'"Reference" "([A-Za-z]+\d+)"', b)
        if not fm or not m or not rm:
            continue
        fp, px, py, rot = fm.group(1), float(m.group(1)), float(m.group(2)), float(m.group(3) or 0)
        ref = rm.group(1)
        lx, ly, hx, hy = gen._rot_rect(*gen.fp_bbox(fp), rot)
        sheet = pos.get(ref, ("?",))[0] if ref in comps else "MH"
        col = COLORS.get(sheet, "#aaaaaa")
        ax.add_patch(Rectangle((px + lx, py + ly), hx - lx, hy - ly,
                               fill=True, fc=col, ec="#00000000", alpha=0.75))
        if re.match(r'(J|U|T|F|L|RV|CX)\d', ref) or ref.startswith("MH"):
            ax.text(px, py, ref, color="#ffffff", fontsize=3.2, ha="center", va="center")
        n += 1
    ax.set_xlim(-10, 315)
    ax.set_ylim(395, -10)
    ax.set_aspect("equal")
    ax.set_title(f"Tub-1 placement ({n} footprints)  red=ACENTRY blue=PREREG green=AP")
    fig.savefig(sys.argv[1] if len(sys.argv) > 1 else OUT, dpi=140, bbox_inches="tight")
    print("wrote", sys.argv[1] if len(sys.argv) > 1 else OUT, n, "footprints")


if __name__ == "__main__":
    main()

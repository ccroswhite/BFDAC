"""Generate the KiCad schematic for the locked BFDAC analog channel from
hw/ref_netlist.json.

Output (hw/kicad/):
  bfdac_analog.kicad_pro   project
  bfdac_analog.kicad_sch   root: 64x CELL sheets + CORE + IV + REFS
  cell.kicad_sch           one current cell (drawn once, instanced 64x)
  core.kicad_sch           cascode / replica-ff / padding / bus / reference
  iv.kicad_sch             P5 TIA, both rails
  refs.kicad_sch           rail & reference table (realisation per bom 9)
  refmap.json              deck element -> KiCad ref/pins (for xcheck)

Wiring style: every pin gets a 2.54 mm stub and a label; shared nets are
global labels, per-cell interface nets are hierarchical pins.  This is a
netlist-correct capture meant for review + layout hand-off; cosmetic
re-arrangement is done in eeschema afterwards.
"""
import json, os, re, uuid, sys, datetime
from copy import deepcopy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, "hw", "ref_netlist.json")
OUT = os.path.join(ROOT, "hw", "kicad")
LIBDIR = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
LOCALLIB = "bfdac"          # project library hw/kicad/bfdac.kicad_sym (THAT300)
PROJECT = "bfdac_analog"
VERSION = "20250114"

# ---------------------------------------------------------------- s-expr
def vishay_mpn(mpn):
    """Vishay TNPW MPNs use an R/K/M value code (10K0), not the 4-digit EIA code (1002);
    TNPW0603 tops out at 332k, so larger 0603 values fall back to CRCW0603 1 % (user 2026-11-29)."""
    m = re.fullmatch(r"TNPW(\d{4})(\d{4})([BF])EEA", mpn)
    if not m:
        return mpn
    size, eia, tol = m.groups()
    ohms = int(eia[:3]) * 10 ** int(eia[3])
    div, sym = next((d, c) for d, c in ((1e6, "M"), (1e3, "K"), (1, "R")) if ohms >= d)
    whole, _, frac = ("%.4g" % (ohms / div)).partition(".")
    code = (whole + sym + frac + "000")[:4]
    if size == "0603" and ohms > 332e3:
        return "CRCW0603%sFKEA" % code
    return "TNPW%s%s%sEEA" % (size, code, tol)


def tokenize(s):
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"|\(|\)|[^\s()]+', s):
        yield m.group(0)

def parse(tokens):
    stack = [[]]
    for t in tokens:
        if t == "(":
            stack.append([])
        elif t == ")":
            n = stack.pop(); stack[-1].append(n)
        else:
            stack[-1].append(t)
    return stack[0]

def dump(node, ind=0):
    if isinstance(node, str):
        return node
    if all(isinstance(c, str) for c in node):
        return "(" + " ".join(node) + ")"
    out = "(" + " ".join(c for c in node if isinstance(c, str))
    kids = [c for c in node if not isinstance(c, str)]
    # keep leading atoms first, then children on new lines
    parts = []
    for c in node:
        if isinstance(c, str):
            continue
        parts.append("\n" + "\t" * (ind + 1) + dump(c, ind + 1))
    return out + "".join(parts) + "\n" + "\t" * ind + ")"

_libcache = {}
def lib(libname):
    if libname not in _libcache:
        d = OUT if libname == LOCALLIB else LIBDIR
        with open(os.path.join(d, libname + ".kicad_sym"), encoding="utf-8") as f:
            _libcache[libname] = parse(tokenize(f.read()))[0]
    return _libcache[libname]

# THAT300 SO-14 pinout (datasheet 600041 Rev 04 Fig. 1, confirmed 2026-09-28):
# 1 C1, 2 B1, 3 E1, 4 SUB, 5 E3, 6 B3, 7 C3, 8 C4, 9 B4, 10 E4, 11 SUB, 12 E2, 13 B2, 14 C2
THAT300_PINS = {1: ("1", "2", "3"), 2: ("14", "13", "12"), 3: ("7", "6", "5"), 4: ("8", "9", "10")}  # (C, B, E)
THAT300_SUB = ("4", "11")
# Si1555DL SOT-363 (Vishay 71079 top view): 1 S1, 2 G1, 3 D2, 4 S2, 5 G2, 6 D1; device 1 = N, 2 = P
SI1555_N = {"S": "1", "G": "2", "D": "6"}
SI1555_P = {"D": "3", "S": "4", "G": "5"}
# 2SA1036K SMT3 / SC-59 (Rohm, confirmed by user 2026-09-28): 1 E, 2 B, 3 C
SA1036_PINS = {"E": "1", "B": "2", "C": "3"}

def _unit_from_device(name, unit, devlibid, pinnums, suffix=""):
    """One unit body: graphics copied from a Device symbol, pins re-numbered.
    pinnums: {device pin name: package pin number}."""
    dev, pins = get_symbol(devlibid)
    devname = devlibid.split(":")[1]
    gfx = [c for c in dev if isinstance(c, list) and c[0] == "symbol" and c[1] == '"%s_0_1"' % devname][0]
    body = "".join("\n\t\t" + dump(c, 2) for c in gfx[2:])
    kinds = {"B": "input", "G": "input"}
    for p in pins:
        body += ('\n\t\t(pin %s line (at %g %g %d) (length 2.54) (name "%s" %s) (number "%s" %s))'
                 % (kinds.get(p["name"], "passive"), p["x"], p["y"], int(p["ang"]), p["name"] + suffix, FONT,
                    pinnums[p["name"]], FONT))
    return '\n\t(symbol "%s_%d_1"%s\n\t)' % (name, unit, body)

def _pin(kind, x, y, ang, name, num):
    return ('\n\t\t(pin %s line (at %g %g %d) (length 2.54) (name "%s" %s) (number "%s" %s))'
            % (kind, x, y, ang, name, FONT, num, FONT))

def _box_unit(name, unit, left, right, width=None):
    """Rectangle body with pins stacked on the left/right at 2.54 pitch.
    left/right: lists of (number, name, kind); kind = KiCad electrical type."""
    n = max(len(left), len(right), 1)
    h = snap(2.54 * (n + 1))
    w = width or 20.32
    body = ('\n\t\t(rectangle (start %g %g) (end %g %g) (stroke (width 0.254) (type default)) (fill (type background)))'
            % (-w / 2, h / 2, w / 2, -h / 2))
    for i, (num, nm, kind) in enumerate(left):
        body += _pin(kind, -w / 2 - 2.54, h / 2 - 2.54 * (i + 1), 0, nm, num)
    for i, (num, nm, kind) in enumerate(right):
        body += _pin(kind, w / 2 + 2.54, h / 2 - 2.54 * (i + 1), 180, nm, num)
    return '\n\t(symbol "%s_%d_1"%s\n\t)' % (name, unit, body)

# --- Alinx ACKU15S SoM carrier side: 4x Samtec ADM6-60-01.5-L-4-2-A-TR (240 pins each, 4 rows x 60)
# 2026-11-15: migrated from the 8-connector ACVU13P.  Pin tables come from the ACKU15S V1.0 manual;
# the port->connector map comes from acku15s_dac_top.xdc ';# <sig> <Jx>-<pin>' comments (authoritative).
ACKU15S_CSV = os.path.join(ROOT, "datasheets", "acku15s_pins.csv")
DAC_XDC = os.path.join(ROOT, "Xilinx", "acku15s_dac_top.xdc")

def som_connectors():
    """{connector: {pin: (signal, fpga_pin)}} from datasheets/acku15s_pins.csv (ACKU15S V1.0
    manual connector tables; each CSV row carries two pins: A/C columns in *_a, B/D in *_b)."""
    import csv
    J = {}
    for r in csv.DictReader(open(ACKU15S_CSV, encoding="utf-8-sig")):
        c = J.setdefault(r["conn"], {})
        for side in ("a", "b"):
            p = r["pin_" + side].strip()
            if p:
                c[p] = (r["sig_" + side].strip(), r["fpga_" + side].strip())
    return J

def xdc_port_map():
    """{rtl_port: (conn, jpin, bank_sig)} parsed from acku15s_dac_top.xdc - every connector-facing
    PACKAGE_PIN carries a ';# <bank_sig> <Jx>-<pin>' comment.  Fixed SoM pins (DDR4, QSPI1) have
    no J-pin comment and drop out automatically."""
    m = {}
    pat = re.compile(r"PACKAGE_PIN\s+\w+\s+\[get_ports\s+\{?([A-Za-z_0-9]+(?:\[\d+\])?)\}?\][^;]*;#\s*(\S+)\s+(J[1-4])-([A-D]\d+)")
    for line in open(DAC_XDC, encoding="utf-8"):
        mm = pat.search(line)
        if mm:
            m[mm.group(1)] = (mm.group(3), mm.group(4), mm.group(2))
    return m

def _is_gnd(sig):
    return sig.replace(" ", "") == "GND"

def _alinx_symbol(name, pins, used):
    """240-pin connector as 4 units (rows A..D).  `used` = {pin: netname-ish label};
    GND pins are passive, other unused pins are electrical type no_connect so
    ERC stays quiet while the footprint keeps all 240 pads."""
    units = ""
    for u, row in enumerate("ABCD"):
        col = []
        for k in range(1, 61):
            p = "%s%d" % (row, k)
            sig = pins[p][0]
            if p in used:
                col.append((p, used[p], "passive"))
            elif _is_gnd(sig):
                col.append((p, "GND", "passive"))
            else:
                col.append((p, sig.replace(" ", "") or "NC", "no_connect"))
        units += _box_unit(name, u + 1, col[:30], col[30:], width=45.72)
    return units

# RTL port -> carrier net label; the connector pin comes from the XDC ';#' comment (authoritative),
# so this table only names nets.  Ports deliberately left unmapped -> carrier no-connect:
#   mclk_n (single-ended mclk_p drive, pair reserved), relay_level[0:1] (driven 0, struck bom-7 level
#   relays), led_status (on-module LED1).
PORT_LABELS = {
    "spi_xmos_sclk": "SPI_XMOS_SCLK", "spi_xmos_cs_n": "SPI_XMOS_CS_N",
    "spi_xmos_mosi": "SPI_XMOS_MOSI", "spi_xmos_miso": "SPI_XMOS_MISO",
    "spi_ap_sclk": "SPI_AP_SCLK", "spi_ap_cs_n": "SPI_AP_CS_N",
    "spi_ap_mosi": "SPI_AP_MOSI", "spi_ap_miso": "SPI_AP_MISO", "spi_ap_irq_n": "SPI_AP_IRQ_N",
    "fpga_irq_n": "FPGA_IRQ_N", "ext_rst_n": "EXT_RST_N",
    "i2s_bclk": "I2S_BCLK", "i2s_lrclk": "I2S_LRCLK", "i2s_data": "I2S_DATA", "i2s_data2": "I2S_DATA2",
    "relay_line_mute": "RLY_LINE_MUTE", "pg_all": "PG_ALL",
    "test_select_n": "TEST_SELECT_N", "test_step_n": "TEST_STEP_N", "test_led": "TEST_LED",
    "led_debug[0]": "LED_DBG0", "led_debug[1]": "LED_DBG1",
    "led_debug[2]": "LED_DBG2", "led_debug[3]": "LED_DBG3",
    "clk_sel": "CLK_SEL", "mclk_p": "MCLK_FPGA",
}
JTAG_PINS = {"FPGA_TCK": "JTAG_TCK", "FPGA_TMS": "JTAG_TMS", "FPGA_TDI": "JTAG_TDI", "FPGA_TDO": "JTAG_TDO"}

def som_used():
    """(J, {connector: {pin: label}}) - every electrically live carrier pin on the four
    ACKU15S connectors.  Shared by the symbol library and the sheets so they agree."""
    J = som_connectors()
    xmap = xdc_port_map()
    # consistency: the XDC comment's bank signal must equal the manual CSV's signal at that pin
    for port, (c, pin, sig) in xmap.items():
        msig = J[c][pin][0].replace(" ", "")
        assert msig == sig, ("XDC/manual pinmap mismatch", port, c, pin, sig, msig)
    used = {c: {} for c in J}
    for port, (c, pin, sig) in xmap.items():
        m = re.match(r"cascode_([lr])\[(\d+)\]$", port)
        if m:    # both cascode buses on J4 (col-mirrored L/R on separate connector halves, 5b962b0)
            used[c][pin] = "DAT%s%02d" % ("R" if m.group(1) == "r" else "", int(m.group(2)) + 1)
            continue
        m = re.match(r"cf_(sck|cs_n|dq)(?:\[(\d+)\])?$", port)
        if m:
            if m.group(1) == "sck":
                used[c][pin] = "CF_CLK_J2"    # connector side of the series R -> CF_CLK flash bus
            elif m.group(1) == "cs_n":
                used[c][pin] = "CF_CS%s" % m.group(2)
            else:
                used[c][pin] = "CF_DQ%s" % m.group(2)
            continue
        if port in PORT_LABELS:
            used[c][pin] = PORT_LABELS[port]
        # else: constrained but intentionally carrier no-connect (see PORT_LABELS comment)
    # infrastructure pins by SoM signal name (manual CSV)
    for c in J:
        for p, (sig, f) in J[c].items():
            sig = sig.replace(" ", "")
            if sig.startswith("VCCIO_") or sig.startswith("VCCO_"):
                used[c][p] = sig     # ACKU15S: SoM bank-VCCO outputs -> carrier v18 rail (SoM takes +12 V only, user 2026-11-19)
            elif sig == "+12V":
                used[c][p] = "+12V"
            elif sig in JTAG_PINS:
                used[c][p] = JTAG_PINS[sig]
            elif sig == "VCCAUX_PG":
                used[c][p] = "SOM_PG"
            elif sig == "SELECTMAP_DONE":
                used[c][p] = "FPGA_DONE"   # config DONE -> OUT sheet unmute gate (bom 7)
            elif sig.startswith("BOOT_M"):
                used[c][p] = sig
            elif sig in ("FPGA_VP_IN", "FPGA_VN_IN"):
                used[c][p] = sig
    return J, used

def conn_nets(J, used, c, G, GND):
    """Per-pin nets for connector c: labels -> global nets, GND -> GND, rest no-connect (symbol etype)."""
    nets = {}
    for p, (s, f) in J[c].items():
        if p in used[c]:
            lab = used[c][p]
            if lab.startswith("CF_"):
                nets[p] = ("L", lab)
            elif lab.startswith("DAT"):
                nets[p] = G(lab + "_1V8")      # LVCMOS18 leg -> XLAT sheet (ISO6760 moat) -> DATnn at 3.3 V -> cell D
            elif lab.startswith("VCCIO_") or lab.startswith("VCCO_"):
                nets[p] = G("v18")          # ACKU15S: SoM-generated bank VCCOs supply carrier V18 (+12 V is the only carrier feed)
            elif lab == "+12V":
                nets[p] = G("v12som")
            elif lab in ("FPGA_VP_IN", "FPGA_VN_IN"):
                nets[p] = GND
            else:
                nets[p] = G(lab)
        elif _is_gnd(s):
            nets[p] = GND
    return nets

SOM_DESCR = {
    "J1": "banks 90/91 - control plane (dual SPI, I2S, IRQs, reset, relay, test, debug LEDs, clk_sel); MGT 227-231 unused",
    "J2": "bank 65 - coefficient-flash x1 SPI (cf_*), JTAG, SYSMON VP/VN (tied GND), VCCIO_64/65 (SoM-fed v18); MGT 224-226 unused",
    "J3": "power + config: +12 V feed (8 pins), SelectMAP (unused; DONE->FPGA_DONE), BOOT_M0..2 straps, VCCAUX_PG->SOM_PG, VCCIO_69/70/71 (SoM-fed v18); MGT 127-132 unused",
    "J4": "banks 69/70/71/93/94 - cascode_l/r -> DATnn/DATRnn (col-mirrored), mclk_p/n diff pair, VCCO_90_91_93_94 (SoM-fed v18), PMBus pins (no-connect)",
}

def _sym(name, units_body, footprint, datasheet, descr, ref="Q"):
    prop = lambda k, v, hide: '\n\t(property "%s" "%s" (at 0 0 0) %s%s)' % (k, v, "(hide yes) " if hide else "", FONT)
    return ('\n(symbol "%s" (pin_names (offset 0) (hide yes)) (exclude_from_sim no) (in_bom yes) (on_board yes)' % name
            + prop("Reference", ref, False) + prop("Value", name, False)
            + prop("Footprint", footprint, True) + prop("Datasheet", datasheet, True)
            + prop("Description", descr, True) + units_body + "\n\t(embedded_fonts no)\n)")

def _pcie_symbol(size):
    """PCIe card-edge socket symbol; units = each side split into <=42-pin two-column boxes
    (x16: A1-42, A43-82, B1-42, B43-82; x4: A1-32, B1-32).  Each unit halves its pins
    left/right so a 42-pin unit stays ~56 mm tall (fits the 60 mm unit pitch)."""
    n = PCIE_PINS[size]
    name = "PCIe_%s" % size
    units, unum = [], 0
    for side in "AB":
        for lo in range(1, n + 1, 42):
            hi = min(lo + 42, n + 1)
            col = [("%s%d" % (side, k), "%s%d" % (side, k), "passive") for k in range(lo, hi)]
            half = (len(col) + 1) // 2
            unum += 1
            units.append(_box_unit(name, unum, col[:half], col[half:], width=45.72))
    return _sym(name, "".join(units), FP["PCIE" + size.upper()],
                "datasheets/Amphenol_PCIe_Gen6_10165968.pdf",
                "PCIe %s card-edge socket, %d positions x 2 sides (pins A1..A%d / B1..B%d); Amphenol %s, Gen6 vertical SMT, 1.0mm pitch, 1.57mm card; pre-reg<->carrier board link, riser = user PCB (replaces SEAF-40/SEAR-40, 2026-11-16)" % (size, n, n, n, PCIE_MPN[size]),
                ref="J")

def _sodimm200_symbol_units():
    """Five 40-pin schematic units for the VAR-SOM SODIMM-200 edge socket;
    flat pin numbering 1..200 (unit 1 = pins 1-40, unit 5 = pins 161-200)."""
    base, pins = get_symbol("Connector_Generic:Conn_02x20_Odd_Even")
    graphics = next(c for c in base if isinstance(c, list) and c[0] == "symbol"
                    and c[1].strip('"') == "Conn_02x20_Odd_Even_1_1")
    graphics_only = [c for c in graphics[2:] if not (isinstance(c, list) and c and c[0] == "pin")]
    units = []
    for unit_idx in range(5):
        body = "".join("\n\t\t" + dump(c, 2) for c in graphics_only)
        for pin in pins:
            col = int(pin["num"])
            body += _pin("passive", pin["x"], pin["y"], int(pin["ang"]),
                         str(unit_idx * 40 + col), str(unit_idx * 40 + col))
        units.append('\n\t(symbol "%s_%d_1"%s\n\t)' % ("VARSOM_SODIMM200", unit_idx + 1, body))
    return "".join(units)

def _clone_symbol(newname, src_libid, footprint, datasheet, descr, ref="U"):
    """Clone a stock-lib symbol (all units' graphics + pins) under a project-local name,
    for parts absent from the KiCad libs (e.g. ADA4522-2ARZ cloned from OPA1656ID)."""
    base, pins = get_symbol(src_libid)
    units = []
    for sub in (c for c in base if isinstance(c, list) and c[0] == "symbol"):
        uid = int(sub[1].strip('"').rsplit("_", 2)[1])
        body = "".join("\n\t\t" + dump(c, 2) for c in sub[2:]
                       if not (isinstance(c, list) and c and c[0] == "pin"))
        for p in pins:
            if p["unit"] == uid:
                body += _pin(p["etype"], p["x"], p["y"], int(p["ang"]), p["name"], p["num"])
        units.append('\n\t(symbol "%s_%d_1"%s\n\t)' % (newname, uid, body))
    return _sym(newname, "".join(units), footprint, datasheet, descr, ref)

def _sodimm200_symbol():
    return _sym("VARSOM_SODIMM200", _sodimm200_symbol_units(), FP["SODIMM200"],
                "datasheets/VAR-SOM-AM62P_Datasheet.pdf",
                "Variscite VAR-SOM SODIMM-200 card-edge socket (right-angle, module lies parallel to carrier); pins 1..200 per VAR-SOM-AM62P datasheet pin-list tables; socket = TE 1612618-4 (RULED 2026-11-19)",
                ref="J")

def write_local_lib():
    """hw/kicad/bfdac.kicad_sym: package-true symbols not in the KiCad libs."""
    # THAT300: units 1-4 = Q1..Q4 (NPN), unit 5 = substrate pins
    that = "".join(_unit_from_device("THAT300", u, "Device:Q_NPN", dict(zip("CBE", THAT300_PINS[u])), str(u))
                   for u in THAT300_PINS)
    that += ('\n\t(symbol "THAT300_5_1"\n\t\t(rectangle (start -2.54 2.54) (end 2.54 -2.54) (stroke (width 0.254) (type default)) (fill (type background)))'
             + _pin("passive", -5.08, 0, 0, "SUB", THAT300_SUB[0]) + _pin("passive", 5.08, 0, 180, "SUB", THAT300_SUB[1]) + '\n\t)')
    # Si1555DL: unit 1 = N half, unit 2 = P half
    si = (_unit_from_device("Si1555DL", 1, "Device:Q_NMOS", SI1555_N)
          + _unit_from_device("Si1555DL", 2, "Device:Q_PMOS", SI1555_P))
    sa = _unit_from_device("2SA1036K", 1, "Device:Q_PNP", SA1036_PINS)
    # TI REF70 (SNAS781 rev G, Table 6-1, identical for FKH LCCC-8 and DGK VSSOP-8): 1 EN 2 VIN 3 GND 4 GND 5 GND 6 OUTS 7 OUTF 8 GND
    ref70 = _box_unit("REF7050", 1,
                      [("2", "VIN", "power_in"), ("1", "EN", "input"), ("3", "GND", "power_in"), ("4", "GND", "passive"),
                       ("5", "GND", "passive"), ("8", "GND", "passive")],
                      [("7", "OUTF", "power_out"), ("6", "OUTS", "input")])
    # LMK1C1108 TSSOP-16 (SNAS814A pin functions): 1 CLKIN 2 1G 3 Y0 4 GND 5 VDD 6 Y4 7 GND 8 Y6 9 Y7 10 VDD 11 Y5 12 GND 13 Y2 14 VDD 15 Y3 16 Y1
    lmk1c = _box_unit("LMK1C1108", 1,
                      [("1", "CLKIN", "input"), ("2", "1G", "input"), ("5", "VDD", "power_in"), ("10", "VDD", "power_in"),
                       ("14", "VDD", "power_in"), ("4", "GND", "power_in"), ("7", "GND", "power_in"), ("12", "GND", "power_in")],
                      [("3", "Y0", "output"), ("16", "Y1", "output"), ("13", "Y2", "output"), ("15", "Y3", "output"),
                       ("6", "Y4", "output"), ("11", "Y5", "output"), ("8", "Y6", "output"), ("9", "Y7", "output")])
    # Crystek CCHD-957 (9x14 mm, 4 pads): 1 E/D, 2 GND, 3 OUT, 4 Vcc  - VERIFIED datasheet Rev N p.2 (pad table); E/D open or >= 0.7 Vcc = active, <= 0.3 Vcc = High Z, -350 uA max pin-1 disable current
    xo = _box_unit("CCHD-957", 1, [("1", "E/D", "input"), ("2", "GND", "power_in")], [("3", "OUT", "output"), ("4", "Vcc", "power_in")])
    # Macronix MX66UM2G45GXRI00 / MX66UM1G45GXDI00, 24-ball BGA, 5x5 array:
    # pin map from Macronix MX66UM2G45G Rev. 1.0 p.6 and MX66UM1G45G Rev. 1.1 p.6.
    # Both densities share the same pin map. The bus operates in x1 SPI mode:
    # SIO0=SI, SIO1=SO; SIO2/3 remain pulled high on the shared carrier nets.
    mx66um = _box_unit("MX66UM2G45G", 1,
                       [("A4", "RESET#", "input"), ("B2", "SCLK", "input"),
                        ("B3", "GND", "power_in"), ("B4", "VCC", "power_in"),
                        ("C1", "VSSQ", "power_in"), ("C2", "CS#", "input"),
                        ("D1", "VCCQ", "power_in"), ("E4", "VCCQ", "passive"),
                        ("E5", "VSSQ", "passive"), ("A5", "ECS#", "open_collector"),
                        ("C3", "DQS", "output"), ("A2", "NC_A2", "no_connect")],
                       [("D3", "SIO0", "bidirectional"), ("D2", "SIO1", "bidirectional"),
                        ("C4", "SIO2", "bidirectional"), ("D4", "SIO3", "bidirectional"),
                        ("D5", "SIO4", "bidirectional"), ("E3", "SIO5", "bidirectional"),
                        ("E2", "SIO6", "bidirectional"), ("E1", "SIO7", "bidirectional"),
                        ("A3", "NC_A3", "no_connect"), ("B1", "DNU_B1", "no_connect"),
                        ("B5", "DNU_B5", "no_connect"), ("C5", "NC_C5", "no_connect")])
    # Alinx module connectors (carrier side): all eight, only the live pins are electrically connected
    J, used = som_used()
    jsyms = "".join(_sym("ACKU15S_%s" % c, _alinx_symbol("ACKU15S_%s" % c, J[c], used[c]), "", "https://www.samtec.com/products/adm6",
                         "Alinx ACKU15S module connector %s (carrier: Samtec ADM6-60-01.5-L-4-2-A-TR); %s" % (c, SOM_DESCR[c]), ref="J")
                    for c in sorted(J))
    # ADI/Maxim MAX22445 (W SOIC-16, 3 forward A->B + 1 reverse B->A): 1 VDDA 2 GNDA 3 IN1 4 IN2 5 IN3 6 OUT4 7 ENA 8 GNDA | 9 GNDB 10 ENB 11 IN4 12 OUT3 13 OUT2 14 OUT1 15 GNDB 16 VDDB
    # - VERIFIED 2026-10-10 against the datasheet pin-configuration figure (user) and the ADI KiCad symbol (datasheets/MAX22445FAWE_/KiCADv6); pin-for-pin the ISO7741 layout
    max22445 = _box_unit("MAX22445", 1,
                         [("1", "VDDA", "power_in"), ("3", "IN1", "input"), ("4", "IN2", "input"), ("5", "IN3", "input"),
                          ("6", "OUT4", "output"), ("7", "ENA", "input"), ("2", "GNDA", "power_in"), ("8", "GNDAB", "passive")],
                         [("16", "VDDB", "power_in"), ("14", "OUT1", "output"), ("13", "OUT2", "output"), ("12", "OUT3", "output"),
                          ("11", "IN4", "input"), ("10", "ENB", "input"), ("9", "GNDB", "power_in"), ("15", "GNDBB", "passive")])
    # ADI/Maxim MAX22444 (W SOIC-16, 4 forward A->B): 1 VDDA 2 GNDA 3 IN1 4 IN2 5 IN3 6 IN4 7 I.C. 8 GNDA | 9 GNDB 10 ENB 11 OUT4 12 OUT3 13 OUT2 14 OUT1 15 GNDB 16 VDDB
    # - VERIFIED 2026-10-10 (same figure). No ENA on this variant; pin 7 I.C. = "leave unconnected or connect to GNDA or VDDA" (pin description, user 2026-10-10) -> tied to GNDA
    max22444 = _box_unit("MAX22444", 1,
                         [("1", "VDDA", "power_in"), ("3", "IN1", "input"), ("4", "IN2", "input"), ("5", "IN3", "input"),
                          ("6", "IN4", "input"), ("7", "IC", "passive"), ("2", "GNDA", "power_in"), ("8", "GNDAB", "passive")],
                         [("16", "VDDB", "power_in"), ("14", "OUT1", "output"), ("13", "OUT2", "output"), ("12", "OUT3", "output"),
                          ("11", "OUT4", "output"), ("10", "ENB", "input"), ("9", "GNDB", "power_in"), ("15", "GNDBB", "passive")])
    # TI ISO1640 (SOIC-8 D, bidirectional I2C) - VERIFIED SLLSFC2D Table 5-1: 1 VCC1 2 SDA1 3 SCL1 4 GND1 | 5 GND2 6 SCL2 7 SDA2 8 VCC2.
    # ("ISO1610" does not exist - TI 404; ISO1640 is the part.)  VCC1 3.0-5.5 V, VCC2 2.25-5.5 V (sec 6.3) - no 1.8 V side.
    iso1640 = _box_unit("ISO1640", 1,
                        [("1", "VCC1", "power_in"), ("2", "SDA1", "bidirectional"), ("3", "SCL1", "bidirectional"), ("4", "GND1", "power_in")],
                        [("8", "VCC2", "power_in"), ("7", "SDA2", "bidirectional"), ("6", "SCL2", "bidirectional"), ("5", "GND2", "power_in")])
    # TI SN74AXC8T245 RHL/RGY VQFN-24 (3.5 x 5.5, 0.5 mm) - VERIFIED 2026-10-10 against the datasheet Figure 4-2 pin-configuration figure (user):
    # 1 VCCA 2 DIR1 3-10 A1..A8 11 DIR2 12 GND 13 GND 14-21 B8..B1 22 /OE 23 VCCB 24 VCCB 25 PAD (ground recommended).
    # NOTE: the TI/UL KiCad symbol in datasheets/CAXC8T245QWRGYRQ1 labels pin 23 "VCCA" - the figure and the pin-function table say VCCB; the figure wins.
    axc8 = _box_unit("SN74AXC8T245", 1,
                     [("1", "VCCA", "power_in"), ("2", "DIR1", "input"), ("11", "DIR2", "input")]
                     + [(str(2 + i), "A%d" % i, "bidirectional") for i in range(1, 9)]
                     + [("12", "GND", "power_in"), ("13", "GND", "passive"), ("25", "PAD", "passive")],
                     [("24", "VCCB", "power_in"), ("23", "VCCB", "passive"), ("22", "~{OE}", "input")]
                     + [(str(22 - i), "B%d" % i, "bidirectional") for i in range(1, 9)])
    # TI SN74LVC374A octal D-FF, RGY VQFN-20 - rescell retimer (2026-12-14):
    # units 1-8 = FF (D left, Q right); unit 9 = power/control (VCC 20, GND 10, /OE 1, CLK 11).
    # Pin map = standard '374 20-pin - ** VERIFY vs TI datasheet pin-configuration figure **
    _DP = ["3", "4", "7", "8", "13", "14", "17", "18"]
    _QP = ["2", "5", "6", "9", "12", "15", "16", "19"]
    lvc374a = "".join(_box_unit("SN74LVC374A", u + 1,
                                [(_DP[u], "D", "input")],
                                [(_QP[u], "Q", "output")])
                      for u in range(8))
    lvc374a += _box_unit("SN74LVC374A", 9,
                         [("1", "~{OE}", "input"), ("11", "CLK", "input")],
                         [("20", "VCC", "power_in"), ("10", "GND", "power_in")])
    # TI SN74LVC2G04 dual inverter, SOT-563 DRL - rescell FF2.D inverter (2 pkgs per 374A):
    # units 1-2 = inv (A/Y = 1/6, 3/4); unit 3 = power (VCC 5, GND 2) - ** VERIFY **
    lvc2g04 = (_box_unit("SN74LVC2G04", 1, [("1", "A", "input")], [("6", "Y", "output")])
               + _box_unit("SN74LVC2G04", 2, [("3", "A", "input")], [("4", "Y", "output")])
               + _box_unit("SN74LVC2G04", 3, [("2", "GND", "power_in")], [("5", "VCC", "power_in")]))
    # TI ISO6760FDWR 6/0 digital isolator, SOIC-16W DW - FPGA->analog data moat (rescell):
    # 1 VDD1, 2-7 IN1..IN6, 8 GND1, 9 GND2, 10-15 OUT1..OUT6, 16 VDD2 - ** VERIFY vs datasheet **
    iso6760 = _box_unit("ISO6760", 1,
                        [("1", "VDD1", "power_in"), ("8", "GND1", "power_in")]
                        + [(str(1 + i), "IN%d" % i, "input") for i in range(1, 7)],
                        [("16", "VDD2", "power_in"), ("9", "GND2", "power_in")]
                        + [(str(9 + i), "OUT%d" % i, "output") for i in range(1, 7)])
    # TI TMP117 (WSON-6 DRV): 1 SCL 2 GND 3 ALERT 4 ADD0 5 V+ 6 SDA  - VERIFIED SNOSD82D (thermal pad floating)
    tmp117 = _box_unit("TMP117", 1,
                       [("5", "V+", "power_in"), ("1", "SCL", "input"), ("6", "SDA", "bidirectional"), ("2", "GND", "power_in")],
                       [("4", "ADD0", "input"), ("3", "ALERT", "open_collector")])
    # ADI ADP7158 (LFCSP-10, CP-10-9) - VERIFIED datasheet Rev C Table 6 / Fig. pinout 2026-10-12:
    # 1/2 VOUT, 3 VOUT_SENSE, 4 BYP, 5 EN, 6 REF_SENSE, 7 REF, 8 VREG, 9/10 VIN, EPAD 11 = GND.
    adp7158 = _box_unit("ADP7158", 1,
                        [("9", "VIN", "power_in"), ("10", "VIN", "passive"), ("8", "VREG", "power_in"),
                         ("5", "EN", "input"), ("4", "BYP", "passive")],
                        [("1", "VOUT", "power_out"), ("2", "VOUT", "passive"), ("3", "VOUT_SENSE", "input"),
                         ("6", "REF_SENSE", "input"), ("7", "REF", "passive"), ("11", "EP", "power_in")])
    # TI TPS3890 supervisor (DSE WSON-6 1.5x1.5) - VERIFIED SBVS227 pin table 2026-10-12:
    # 1 SENSE 2 GND 3 MR 4 VDD 5 CT 6 RESET(open-drain).  Adjustable variant VITN/VITP = 1.15 V
    # (the "400 mV reference" in the 17(m) notes was wrong - SENSE divider re-scaled to suit).
    tps3890 = _box_unit("TPS3890", 1,
                        [("4", "VDD", "power_in"), ("3", "MR", "input"), ("5", "CT", "passive")],
                        [("1", "SENSE", "input"), ("6", "RESET", "open_collector"), ("2", "GND", "power_in")])
    # TI TLV743P fixed LDO (SOT-23-5 DBV) - datasheet SBVS310 pin functions: 1 IN 2 GND 3 EN 4 NC 5 OUT
    # (the "P" suffix = active output pulldown on disable, NOT power-good - no PG pin exists).
    tlv743 = _box_unit("TLV743P", 1,
                       [("1", "IN", "power_in"), ("3", "EN", "input"), ("2", "GND", "power_in")],
                       [("5", "OUT", "power_out"), ("4", "NC", "passive")])
    # TI TPS62850x sync buck (SOT583-8 DRL) - datasheet pin table (verified 2026-11-01):
    # 1 VIN 2 EN 3 MODE/SYNC 4 COMP/FSET 5 FB 6 PG(open-drain) 7 SW 8 GND
    tps6285 = _box_unit("TPS62850", 1,
                        [("1", "VIN", "power_in"), ("2", "EN", "input"), ("3", "MODE", "input"), ("4", "COMP", "passive")],
                        [("7", "SW", "output"), ("5", "FB", "input"), ("6", "PG", "open_collector"), ("8", "GND", "power_in")])
    # TI LMR38010 80 V / 1 A sync buck, HSOIC-8 DDA - SNVSC73B Table 6-1 (verified 2026-11-29):
    # 1 GND 2 EN 3 VIN 4 RT/SYNC 5 FB 6 PG(open-drain) 7 BOOT 8 SW, EP (pad 9) = thermal pad -> GND.
    lmr38010 = _box_unit("LMR38010", 1,
                         [("3", "VIN", "power_in"), ("2", "EN", "input"), ("4", "RT", "passive"), ("1", "GND", "power_in")],
                         [("8", "SW", "output"), ("7", "BOOT", "passive"), ("5", "FB", "input"), ("6", "PG", "open_collector"), ("9", "PAD", "passive")])
    # TI TPS7A4501 (KTT DDPAK/TO-263-5) - SBVS364 pin table: 1 SHDN 2 IN 3 GND 4 OUT 5 ADJ
    # (ADJ on the adjustable variant; fixed variants have SENSE on pin 5).  Tab = pin 3 = GND.
    tps4501 = _box_unit("TPS7A4501", 1,
                        [("2", "IN", "power_in"), ("1", "SHDN", "input"), ("3", "GND", "power_in")],
                        [("4", "OUT", "power_out"), ("5", "ADJ", "input")])
    # TI LM317 / LM337 symbol defs REMOVED 2026-11-19: the P16A/N16A pre-regs are 6x parallel
    # LT3045 / LT3094 (ruled 2026-11-03, U7801-U7812 on PREREG); nothing referenced these defs.
    # --- Tub-1 AC entry (bom 17p): transformers, CM choke, relays, voltage-select logic ---
    # R-core transformers, DUAL-PRIMARY (two independent 115 V windings, separate wire sets) +
    # electrostatic screen (SCN).  Select is series/parallel across UNIFIED banks (2026-11-03 ruling):
    # P1A = winding-1 start, P1B = winding-1 end; P2A = winding-2 start, P2B = winding-2 end.
    xfmr4 = _box_unit("XFMR_TP4S", 1,
                      [("1", "P1A", "passive"), ("2", "P1B", "passive"),
                       ("3", "P2A", "passive"), ("4", "P2B", "passive"),
                       ("5", "SCN", "passive")],
                      [("6", "S1", "passive"), ("7", "S2", "passive"),
                       ("8", "S3", "passive"), ("9", "S4", "passive")])
    xfmr8 = _box_unit("XFMR_TP8S", 1,
                      [("1", "P1A", "passive"), ("2", "P1B", "passive"),
                       ("3", "P2A", "passive"), ("4", "P2B", "passive"),
                       ("5", "SCN", "passive")],
                      [("6", "S1", "passive"), ("7", "S2", "passive"),
                       ("8", "S3", "passive"), ("9", "S4", "passive"),
                       ("10", "S5", "passive"), ("11", "S6", "passive"),
                       ("12", "S7", "passive"), ("13", "S8", "passive")])
    # SSR photovoltaic gate driver (VOM1271/TLP3906 class): LED_A/LED_K input side (SELV),
    # PV+/PV- floating DC output drives the back-to-back NMOS gates.
    ssrdrv = _box_unit("SSRDRV", 1,
                       [("1", "LED_A", "passive"), ("2", "LED_K", "passive")],
                       [("3", "PVP", "passive"), ("4", "PVM", "passive")])
    # MAX34460A PMBus 12-channel sequencer+monitor: only the pins this design uses are drawn.
    seq = _box_unit("MAX34460A", 1,
                    [("1", "VDD", "power_in"), ("2", "GND", "power_in"),
                     ("3", "GPI", "input"), ("4", "SDA", "bidirectional"),
                     ("5", "SCL", "bidirectional"), ("6", "ALERT", "output")],
                    [("7", "EN1", "output"), ("8", "EN2", "output"),
                     ("9", "EN3", "output"), ("10", "EN4", "output"),
                     ("11", "MON1", "input"), ("12", "MON2", "input"),
                     ("13", "MON3", "input"), ("14", "MON4", "input"),
                     ("15", "MON5", "input"), ("16", "MON6", "input"),
                     ("17", "MON7", "input"), ("18", "MON8", "input")])
    # Mean Well LRS-200-12 enclosed AC/DC SMPS (chassis screw terminals): universal
    # 90-264 VAC in -> +12 V / 17 A out.  All pins passive - harness nets only.
    psu = _box_unit("PSU_ACDC", 1,
                    [("1", "L", "passive"), ("2", "N", "passive"), ("3", "PE", "passive")],
                    [("4", "POSV", "passive"), ("5", "NEGV", "passive")])
    # Schaffner RN222 CM line choke - verified vs RN-series datasheet mech/pin fig:
    # winding A = pins 1-2 (line path), winding B = pins 3-4 (neutral path); dotted ends 1 & 3 (same column)
    cmc = _box_unit("CM_CHOKE", 1,
                    [("1", "L1", "passive"), ("3", "N1", "passive")],
                    [("2", "L2", "passive"), ("4", "N2", "passive")])
    # TI TPD4E05U06 quad ESD array, USON-10 DQA (1x2.5 mm, 0.5 mm pitch): 4 protected channels
    # (pins 1/2/4/5 = D1+/D1-/D2+/D2-), pins 3/8 = GND, pins 6/7/9/10 = NC flow-through
    # routing pads (datasheet: leave floating or GND - drawn as no_connect)
    tpd4e = _box_unit("TPD4E05U06", 1,
                      [("1", "D1+", "bidirectional"), ("2", "D1-", "bidirectional"),
                       ("4", "D2+", "bidirectional"), ("5", "D2-", "bidirectional")],
                      [("3", "GND", "power_in"), ("8", "GND", "power_in"),
                       ("6", "NC", "no_connect"), ("7", "NC", "no_connect"),
                       ("9", "NC", "no_connect"), ("10", "NC", "no_connect")], 12.7)
    # Abracon ARJM11C7-502-AB-ER2-T GbE MagJack (RULED 2026-11-20, user).  Pin map verified vs the vendor
    # KiCad symbol + datasheet 502 schematic (datasheets/ARJM11.pdf p16): P1/P2 = TD1+/-, P3/P4 = TD2+/-,
    # P5/P6 = PHY-side centre taps (internally bussed -> NC on the board), P7/P8 = TD3+/-, P9/P10 = TD4+/-,
    # P11/P12 = green LED A/K, P13/P14 = yellow LED A/K, MH3/MH4 = shield stakes -> CHASSIS_PE.
    # Bob-Smith (4x 75 R + 1 nF/2 kV) is INTEGRATED on the cable side per the 502 schematic - no external parts.
    arjm = _box_unit("ARJM11C7_502", 1,
                     [("P1", "TD1+", "bidirectional"), ("P2", "TD1-", "bidirectional"),
                      ("P3", "TD2+", "bidirectional"), ("P4", "TD2-", "bidirectional"),
                      ("P5", "CT1", "passive"), ("P6", "CT2", "passive"),
                      ("P7", "TD3+", "bidirectional"), ("P8", "TD3-", "bidirectional")],
                     [("P9", "TD4+", "bidirectional"), ("P10", "TD4-", "bidirectional"),
                      ("P11", "A_GRN", "passive"), ("P12", "K_GRN", "passive"),
                      ("P13", "A_YEL", "passive"), ("P14", "K_YEL", "passive"),
                      ("MH3", "SH", "passive"), ("MH4", "SH", "passive")])
    # TI TLV431AIDBZR SOT-23-3: DBZ pin map 1 = REF, 2 = CATHODE, 3 = ANODE (TI SLVS139 pin functions)
    tlv = _box_unit("TLV431", 1, [("3", "A", "power_in"), ("1", "REF", "input")], [("2", "K", "passive")])
    # TI TLC555C SOIC-8: 1 GND 2 TRIG 3 OUT 4 RESET 5 CTRL 6 THR 7 DIS 8 VCC
    t555 = _box_unit("TLC555", 1,
                     [("8", "VCC", "power_in"), ("4", "RESET", "input"),
                      ("5", "CTRL", "passive"), ("1", "GND", "power_in")],
                     [("3", "OUT", "output"), ("7", "DIS", "passive"),
                      ("2", "TRIG", "input"), ("6", "THR", "input")])
    # TI LM393A SOIC-8: 1 OUTA 2 INA- 3 INA+ 4 GND 5 INB+ 6 INB- 7 OUTB 8 VCC
    lm393 = _box_unit("LM393", 1,
                      [("8", "VCC", "power_in"), ("4", "GND", "power_in"),
                       ("2", "INA-", "input"), ("3", "INA+", "input")],
                      [("1", "OUTA", "open_collector"), ("7", "OUTB", "open_collector"),
                       ("6", "INB-", "input"), ("5", "INB+", "input")])
    # XMOS XU316-1024-QF60 (60-pin QFN + VDD paddles 61-64 + VSS EP 65). Pin map VERIFIED against the
    # XU316-1024-QF60A datasheet package figure (rev 26, wayback 2026-01-14; digits confirmed against the
    # XVF3610/XM-014904 pin table, same silicon+package). QF60B shares die/package/pinout; only the IO
    # rail voltage differs (VDDIOL/T/R 3.3 V on B vs 1.8 V on A; VDDIOB18 is 1.8 V on both).
    # Unit 1 = tile-0 GPIO incl. the QSPI/boot group (X0D00..X0D11), unit 2 = tile-1 GPIO,
    # unit 3 = clock/USB/JTAG/reset + all power.
    xu = (_box_unit("XU316_QF60", 1,
                    [("6", "X0D00", "bidirectional"), ("3", "X0D01", "bidirectional"),
                     ("59", "X0D04", "bidirectional"), ("1", "X0D05", "bidirectional"),
                     ("60", "X0D06", "bidirectional"), ("2", "X0D07", "bidirectional"),
                     ("5", "X0D10", "bidirectional"), ("7", "X0D11", "bidirectional")],
                    [("40", "X0D29", "bidirectional"), ("54", "X0D30", "bidirectional"),
                     ("55", "X0D31", "bidirectional"), ("56", "X0D32", "bidirectional"),
                     ("58", "X0D33", "bidirectional"), ("41", "X0D35", "bidirectional"),
                     ("43", "X0D36", "bidirectional"), ("44", "X0D37", "bidirectional"),
                     ("45", "X0D38", "bidirectional"), ("47", "X0D39", "bidirectional"),
                     ("46", "X0D40", "bidirectional"), ("50", "X0D41", "bidirectional"),
                     ("48", "X0D42", "bidirectional"), ("51", "X0D43", "bidirectional")], width=25.4)
          + _box_unit("XU316_QF60", 2,
                    [("9", "X1D00", "bidirectional"), ("10", "X1D01", "bidirectional"),
                     ("11", "X1D09", "bidirectional"), ("13", "X1D10", "bidirectional"),
                     ("14", "X1D11", "bidirectional"), ("32", "X1D13", "bidirectional")],
                    [("33", "X1D16", "bidirectional"), ("35", "X1D17", "bidirectional"),
                     ("36", "X1D18", "bidirectional"), ("37", "X1D19", "bidirectional"),
                     ("39", "X1D22", "bidirectional"), ("53", "X1D34", "bidirectional")], width=25.4)
          + _box_unit("XU316_QF60", 3,
                    [("16", "XIN", "input"), ("15", "XOUT", "output"), ("21", "RST_N", "input"),
                     ("18", "TDI", "input"), ("20", "TDO", "output"), ("23", "TMS", "input"),
                     ("24", "TCK", "input"), ("29", "USB_DP", "bidirectional"),
                     ("28", "USB_DM", "bidirectional"), ("25", "NC", "no_connect")],
                    [("4", "VDD", "power_in"), ("12", "VDD", "power_in"), ("19", "VDD", "power_in"),
                     ("27", "VDD", "power_in"), ("34", "VDD", "power_in"), ("42", "VDD", "power_in"),
                     ("49", "VDD", "power_in"), ("57", "VDD", "power_in"), ("61", "VDD", "power_in"),
                     ("62", "VDD", "power_in"), ("63", "VDD", "power_in"), ("64", "VDD", "power_in"),
                     ("8", "VDDIOL", "power_in"), ("52", "VDDIOT", "power_in"), ("38", "VDDIOR", "power_in"),
                     ("17", "VDDIOB18", "power_in"), ("26", "VDDIOB18", "power_in"),
                     ("22", "PLL_AVDD", "power_in"), ("30", "USB_VDD33", "power_in"),
                     ("31", "USB_VDD18", "power_in"), ("65", "VSS", "power_in")], width=25.4))
    # TI TS3USB30E DGS VSSOP-10 (SCDS255G Table 4-1 + truth table, verified 2026-11-20):
    # 1 S, 2 D1+, 3 D2+, 4 D+, 5 GND, 6 D-, 7 D2-, 8 D1-, 9 OE, 10 VCC.
    # OE high = disconnect; OE low: S=0 -> D1, S=1 -> D2.
    usbmux = _box_unit("TS3USB30E", 1,
                       [("4", "D+", "bidirectional"), ("6", "D-", "bidirectional"),
                        ("1", "S", "input"), ("9", "OE_N", "input")],
                       [("2", "D1+", "bidirectional"), ("8", "D1-", "bidirectional"),
                        ("3", "D2+", "bidirectional"), ("7", "D2-", "bidirectional"),
                        ("10", "VCC", "power_in"), ("5", "GND", "power_in")])
    # TI ISOUSB211 USB 2.0 HS (480 Mbps) galvanic isolator, SSOP-28 DP, internal LDOs on both sides -
    # pin map VERIFIED SLLSFC5D Table 4-1 2026-11-01. Side 1 = upstream (cable): VBUS1/VCC1 take USB VBUS
    # (4.25-5.5 V) -> internal LDOs make V3P3V1/V1P8V1 (bypass only). Side 2 = downstream (device/XMOS):
    # 3.3 V on VBUS2+V3P3V2+VCC2 -> internal LDO makes V1P8V2. EQ pins = equalization straps (GND = default).
    # CDPENZx = charging-port advertise enables (tie high = off). VxOK = opposite-side powered flags.
    isousb = _box_unit("ISOUSB211", 1,
                       [("1", "VBUS1", "power_in"), ("2", "V3P3V1", "passive"), ("3", "GND1", "power_in"),
                        ("4", "V1P8V1", "passive"), ("5", "VCC1", "power_in"), ("6", "V2OK", "output"),
                        ("7", "UD-", "bidirectional"), ("8", "UD+", "bidirectional"),
                        ("9", "EQ10", "input"), ("10", "EQ11", "input"), ("11", "V1P8V1", "passive"),
                        ("12", "GND1", "power_in"), ("13", "CDPENZ1", "input"), ("14", "NC", "no_connect")],
                       [("15", "NC", "no_connect"), ("16", "CDPENZ2", "input"), ("17", "GND2", "power_in"),
                        ("18", "V1P8V2", "passive"), ("19", "EQ21", "input"), ("20", "EQ20", "input"),
                        ("21", "DD+", "bidirectional"), ("22", "DD-", "bidirectional"), ("23", "V1OK", "output"),
                        ("24", "VCC2", "power_in"), ("25", "V1P8V2", "passive"), ("26", "GND2", "power_in"),
                        ("27", "V3P3V2", "passive"), ("28", "VBUS2", "power_in")], width=25.4)
    # ST USBLC6-2SC6 USB-HS rail-clamp ESD array, SOT-23-6: 1/6 = IO1 pair, 3/4 = IO2 pair, 5 VBUS, 2 GND
    usblc6 = _box_unit("USBLC6", 1,
                       [("1", "IO1A", "passive"), ("3", "IO2A", "passive"), ("5", "VBUS", "passive")],
                       [("6", "IO1B", "passive"), ("4", "IO2B", "passive"), ("2", "GND", "power_in")])
    # Generic SPI/QSPI NOR flash, std SOIC-8 pinout: 1 CS# 2 SO/SIO1 3 WP#/SIO2 4 VSS 5 SI/SIO0 6 SCK 7 HOLD#/SIO3 8 VCC
    qspi = _box_unit("QSPI_FLASH", 1,
                     [("1", "CS_N", "input"), ("6", "SCK", "input"), ("5", "SI", "bidirectional")],
                     [("2", "SO", "bidirectional"), ("3", "WP_N", "bidirectional"), ("7", "HOLD_N", "bidirectional"),
                      ("8", "VCC", "power_in"), ("4", "VSS", "power_in")])
    # TI UCD90120A (RGC VQFN-64 + EP) - pin map VERIFIED SLVSAN9C Table "Pin Functions" 2026-10-12.
    # Unit 1 = everything wired (13 MON, PMBus, straps, supplies, JTAG); unit 2 = unused GPIO/PWM/NC pins
    # (placed once as a stub so every package pin is accounted for).  MON1-9 are 0-2.5 V; MON10-13 are
    # 0.2-2.5 V, so negative-rail sense networks go on MON7/8/9.  Pin 58 = V33FB (3.3 V supply feedback).
    NC = "no_connect"
    ucd_l = ([(str(i), "MON%d" % i, "input") for i in range(1, 7)]
             + [("59", "MON7", "input"), ("62", "MON8", "input"), ("63", "MON9", "input"),
                ("50", "MON10", "input"), ("52", "MON11", "input"), ("54", "MON12", "input"), ("56", "MON13", "input")]
             + [("9", "RESET", "input"), ("10", "TRCK", "input")]
             + [("49", "AVSS1", "power_in"), ("48", "AVSS2", "power_in"), ("64", "AVSS3", "power_in"),
                ("8", "DVSS1", "power_in"), ("26", "DVSS2", "power_in"), ("43", "DVSS3", "power_in"), ("65", "EP", "power_in")])
    ucd_r = ([("15", "PMBUS_CLK", "bidirectional"), ("16", "PMBUS_DATA", "bidirectional"),
              ("27", "PMBALERT", "open_collector"), ("28", "PMBUS_CNTRL", "input"),
              ("61", "PMBUS_ADDR0", "input"), ("60", "PMBUS_ADDR1", "input")]
             + [("7", "V33DIO1", "power_in"), ("44", "V33DIO2", "power_in"), ("45", "V33D", "power_in"),
                ("46", "V33A", "power_in"), ("47", "BPCAP", "passive"), ("58", "V33FB", "passive")]
             + [("40", "TRST", "input"), ("36", "TCK", NC), ("37", "TDO", NC), ("38", "TDI", "input"), ("39", "TMS", "input")])
    ucd2 = ([(str(p), n, NC) for p, n in
             ((11, "GPIO1"), (12, "GPIO2"), (13, "GPIO3"), (14, "GPIO4"), (17, "FPWM1/GPIO5"), (18, "FPWM2/GPIO6"),
              (19, "FPWM3/GPIO7"), (20, "FPWM4/GPIO8"), (21, "FPWM5/GPIO9"), (22, "FPWM6/GPIO10"),
              (23, "FPWM7/GPIO11"), (24, "FPWM8/GPIO12"), (25, "GPIO13"), (29, "GPIO14"), (30, "GPIO15"))]
             + [(str(p), n, NC) for p, n in ((51, "NC1"), (53, "NC2"), (55, "NC3"), (57, "NC4"))])
    ucd2r = [(str(p), n, NC) for p, n in
             ((31, "PWM1/GPI1"), (32, "PWM2/GPI2"), (33, "GPIO16"), (34, "GPIO17"), (35, "GPIO18"),
              (41, "PWM4/GPI4"), (42, "PWM3/GPI3"))]
    ucd = _box_unit("UCD90120A", 1, ucd_l, ucd_r, width=25.4) + _box_unit("UCD90120A", 2, ucd2, ucd2r, width=25.4)
    out = ('(kicad_symbol_lib (version %s) (generator "gen_kicad") (generator_version "9.0")' % VERSION
           + jsyms
           + _pcie_symbol("x16")
           + _pcie_symbol("x4")
           + _sodimm200_symbol()
           + _sym("MAX22445", max22445, FP["ADI_WSOIC16"], "https://www.analog.com/media/en/technical-documentation/data-sheets/max22444-max22446.pdf",
                  "ADI MAX22445 quad digital isolator 3/1, 200 Mbps (50 Mbps characterised at VDD 1.8 V), 1.71-5.5 V per side, W SOIC-16 (bom 21, ruled 2026-10-09); pin map verified 2026-10-10", ref="U")
           + _sym("MAX22444", max22444, FP["ADI_WSOIC16"], "https://www.analog.com/media/en/technical-documentation/data-sheets/max22444-max22446.pdf",
                  "ADI MAX22444 quad digital isolator 4/0, 1.71-5.5 V per side, W SOIC-16 (bom 21: AP reset -> FPGA + 3 spare); pin map verified 2026-10-10", ref="U")
           + _sym("SN74AXC8T245", axc8, FP["TI_RGY24"], "https://www.ti.com/lit/ds/symlink/sn74axc8t245.pdf",
                  "TI SN74AXC8T245 octal 0.65-3.6 V dual-supply translator, VQFN-24 RHL (3.5x5.5, 0.5 mm, EP) - user ruling 2026-10-10 (VQFN over TSSOP); DIR1/DIR2 high = A->B; pin map verified against datasheet Fig. 4-2 2026-10-10 ** STRUCK 2026-12-14: rescell moat replaces all 16 with ISO6760 isolators **", ref="U")
           + _sym("SN74LVC374A", lvc374a, FP["TI_RGY20"], "https://www.ti.com/lit/ds/symlink/sn74lvc374a.pdf",
                  "TI SN74LVC374A octal D-FF, VQFN-20 RGY - rescell retimer (user ruling 2026-12-14: 2 FF/cell, 4 cells/pkg, constant-conductance per pkg); units 1-8 = FF D/Q, unit 9 = VCC/GND//OE/CLK; pin map = standard '374 20-pin ** VERIFY **", ref="U")
           + _sym("SN74LVC2G04", lvc2g04, FP["SOT563"], "https://www.ti.com/lit/ds/symlink/sn74lvc2g04.pdf",
                  "TI SN74LVC2G04DRLR dual inverter, SOT-563 - rescell FF2.D inverter, 2 pkgs per 374A (user ruling 2026-12-14); units 1-2 = A/Y, unit 3 = power ** VERIFY **", ref="U")
           + _sym("ISO6760", iso6760, FP["SOIC16W"], "https://www.ti.com/lit/ds/symlink/iso6760.pdf",
                  "TI ISO6760FDWR 6/0 digital isolator ~50 Mbps, SOIC-16W DW - FPGA->analog data moat: 64 sel + UNMUTE_EN + spare per channel, 11 pkgs/ch (user ruling 2026-12-14); VDD1 on GND_FPGA island, VDD2 on V33FF; pin map ** VERIFY **", ref="U")
           + _sym("ISO1640", iso1640, FP["SOIC8"], "https://www.ti.com/lit/ds/symlink/iso1640.pdf",
                  "TI ISO1640 bidirectional I2C isolator, SOIC-8 D (bom 20); pin map verified SLLSFC2D 2026-10-08. Supply: side 1 3.0-5.5 V, side 2 2.25-5.5 V (NOT 1.8 V capable)", ref="U")
           + _sym("TMP117", tmp117, FP["WSON6"], "https://www.ti.com/lit/ds/symlink/tmp117.pdf",
                  "TI TMP117 +-0.1 C I2C temperature sensor, WSON-6 (bom 20); ADD0 strap selects 0x48..0x4B; pin map verified SNOSD82D 2026-10-08; thermal pad NOT connected internally - leave unsoldered on rigid PCB for best accuracy (datasheet)", ref="U")
           + _sym("LMK1C1108", lmk1c, FP["TSSOP16"], "https://www.ti.com/lit/ds/symlink/lmk1c1108.pdf",
                  "TI 1:8 LVCMOS clock fanout, 20 fs additive, TSSOP-16", ref="U")
           + _sym("CCHD-957", xo, FP["CCHD957"], "https://www.crystek.com/crystal/spec-sheets/clock/CCHD-957.pdf",
                  "Crystek CCHD-957 ultra-low phase noise HCMOS XO, 9x14 mm, 3.3 V +-0.3, 15 mA typ, 15 pF load, floor -169 dBc/Hz typ; pin map + footprint verified Rev N 2026-10-08", ref="Y")
           + _sym("MX66UM2G45G", mx66um, FP["MACBGA24"],
                  "https://www.macronix.com/Lists/Datasheet/Attachments/8709/MX66UM2G45G,%201.8V,%202Gb,%20v1.0.pdf",
                  "Macronix MX66UM2G45GXRI00 2 Gb 1.8 V x1 SPI / x8 Octa-I/O NOR; x1 4-byte READ/PP/64-KB erase opcodes 13h/12h/DCh; 24-ball 6x8-mm BGA, shared land pattern with 1-Gb MX66UM1G45GXDI00; four on one x1 bus = 8 Gb", ref="U")
           + _sym("THAT300", that, FP["SOIC14"], "https://thatcorp.com/datashts/THAT_300-Series_Datasheet.pdf",
                  "THAT 300 quad matched NPN array, SO-14; units 1-4 = Q1..Q4, unit 5 = substrate pins 4/11")
           + _sym("Si1555DL", si, FP["SOT363"], "https://www.vishay.com/docs/71079/si1555dl.pdf",
                  "Vishay complementary N+P MOSFET pair, SOT-363; unit 1 = N half (S1 G1 D1 = 1 2 6), unit 2 = P half (D2 S2 G2 = 3 4 5)")
           + _sym("2SA1036K", sa, FP["SC59"], "https://fscdn.rohm.com/en/products/databook/datasheet/discrete/transistor/bipolar/2sa1036kt146q-e.pdf",
                  "Rohm PNP -32 V 0.5 A, SMT3/SC-59: 1 E, 2 B, 3 C")
           + _sym("REF7050", ref70, FP["LCC8"], "https://www.ti.com/lit/ds/symlink/ref70.pdf",
                  "TI REF7050 5.000 V precision reference, LCCC-8 (FKH) / VSSOP-8 (DGK) same pinout: 1 EN 2 VIN 3/4/5/8 GND 6 OUTS 7 OUTF", ref="U")
           + _sym("ADP7158", adp7158, FP["ADI_LFCSP10"], "https://www.analog.com/media/en/technical-documentation/data-sheets/adp7158.pdf",
                  "ADI ADP7158 2 A ultralow-noise RF LDO, LFCSP-10 (CP-10-9); pin map verified Rev C 2026-10-12; VREG/EN to VIN, REF_SENSE to REF, BYP/REF 1 uF each (bom 17(l), V33FF rail)", ref="U")
           + _sym("TLV743P", tlv743, FP["SOT23_5"], "https://www.ti.com/lit/ds/symlink/tlv743p.pdf",
                  "TI TLV743P 300 mA fixed LDO, SOT-23-5 DBV: 1 IN 2 GND 3 EN 4 NC 5 OUT (P = active pulldown, no PG)", ref="U")
           + _sym("TPS62850", tps6285, FP["SOT583_8"], "https://www.ti.com/lit/ds/symlink/tps628502.pdf",
                  "TI TPS62850x 1/2/3 A peak-current-mode sync buck, SOT583-8: 1 VIN 2 EN 3 MODE/SYNC 4 COMP/FSET 5 FB 6 PG 7 SW 8 GND", ref="U")
           + _sym("LMR38010", lmr38010, FP["DDA8EP"], "https://www.ti.com/lit/ds/symlink/lmr38010.pdf",
                  "TI LMR38010 4.2-80 V / 1 A synchronous buck, HSOIC-8 DDA: 1 GND 2 EN 3 VIN 4 RT/SYNC 5 FB 6 PG 7 BOOT 8 SW, EP = GND (SNVSC73B)", ref="U")
           + _sym("TPS3890", tps3890, FP["TI_DSE6"], "https://www.ti.com/lit/ds/symlink/tps3890.pdf",
                  "TI TPS389001 adjustable supervisor, DSE WSON-6 1.5x1.5; VITN 1.15 V on SENSE; RESET open-drain; pin map verified SBVS227 2026-10-12 ** VERIFY EP/footprint **", ref="U")
           + _sym("TPS7A4501", tps4501, FP["TO263_5"], "https://www.ti.com/lit/ds/symlink/tps7a45.pdf",
                  "TI TPS7A4501 1.5 A adjustable LDO, DDPAK/TO-263-5 (KTT); SBVS364 pin table 1 SHDN 2 IN 3 GND 4 OUT 5 ADJ, tab = pin 3 = GND; V4P3 Tub-1 pre-reg (bom 17n)", ref="U")
           # LM317T/LM337T symbols removed 2026-11-19 - superseded by the LT3045/LT3094 banks (see above)
           + _sym("UCD90120A", ucd, FP["TI_RGC64"], "https://www.ti.com/lit/ds/symlink/ucd90120a.pdf",
                  "TI UCD90120A 13-input PMBus rail monitor + sequencer, VQFN-64 RGC 9x9; telemetry only (NOT mute path) - bom 17(m2)/(m3); pin map verified SLVSAN9C 2026-10-12 ** VERIFY footprint EP dims **", ref="U")
           + _sym("XFMR_TP4S", xfmr4, FP["XFMR2"], "",
                  "R-core transformer, TAPPED primary 0/115/230 V + electrostatic screen + dual secondaries; Alibaba R-core - dims/pinout/lead gauge VERIFY at receipt (bom 17p)", ref="T")
           + _sym("XFMR_TP8S", xfmr8, FP["XFMR4"], "",
                  "R-core transformer, DUAL-PRIMARY 2x115 V independent windings + screen + quad secondaries (wired as two paralleled pairs); Alibaba R-core - VERIFY at receipt (bom 17p)", ref="T")
           + _sym("SSRDRV", ssrdrv, FP["SOT23"], "",
                  "photovoltaic isolated MOSFET gate driver for the SSR switch cell (VOM1271/TLP3906 class)  ** PROPOSED - verify output current + MPN **", ref="U")
           + _sym("MAX34460A", seq, FP["TI_RGC64"], "",
                  "PMBus 12-channel sequencer + monitor (or UCD90120A alternate)  ** PROPOSED - pin map not yet verified **", ref="U")
           + _sym("PSU_ACDC", psu, "", "https://www.meanwell.com/Upload/PDF/LRS-200/LRS-200-SPEC.PDF",
                  "Mean Well LRS-200-12 enclosed AC/DC SMPS, 200 W / +12 V / 17 A, universal 90-264 VAC input, chassis-mount screw terminals - V12SOM source (bom 17d)", ref="PS")
           + _sym("CM_CHOKE", cmc, FP["CMC4"], "",
                  "Schaffner RN222-2-02-6M8 CM line choke, 2 A / 6.8 mH, THT vertical potted; winding A pins 1-2 (line), winding B pins 3-4 (neutral); USER-LOCKED 2026-10-27 (bom 17p)", ref="L")
           + _sym("TLV431", tlv, FP["SOT23"], "https://www.ti.com/lit/ds/symlink/tlv431.pdf",
                  "TI TLV431A 1.24 V shunt reference, SOT-23-3, min cathode current 100 uA; DBZ pinout 1=REF 2=K 3=A (TI datasheet)", ref="U")
           + _sym("TLC555", t555, FP["SOIC8"], "https://www.ti.com/lit/ds/symlink/tlc555.pdf",
                  "TI TLC555C CMOS timer, SOIC-8 (2-15 V: runs on the unregulated select rail); arm delay ~1.65 s (bom 17p)", ref="U")
           + _sym("LM393", lm393, FP["SOIC8"], "https://www.ti.com/lit/ds/symlink/lm393.pdf",
                  "TI LM393A dual comparator, SOIC-8, 2-36 V single supply; select sense + spare (bom 17p)", ref="U")
           + _sym("XU316_QF60", xu, FP["XU316"], "https://www.xmos.com/download/XU316-1024-QF60B-xcore.ai-Datasheet.pdf",
                  "XMOS XU316-1024-QF60B xcore.ai 16-core USB audio bridge (UAC2 + I2S + SPI + I2C); QFN-60 7x7 mm + 4 VDD paddles + VSS EP, custom footprint; 3.3 V IO (B variant) - pin map verified vs QF60A datasheet pkg figure rev 26 (same package, IO rail differs)", ref="U")
           + _sym("ISOUSB211", isousb, FP["SSOP28"], "https://www.ti.com/lit/ds/symlink/isousb211.pdf",
                  "TI ISOUSB211 USB 2.0 HS (480 Mbps) galvanic isolator w/ internal LDOs, SSOP-28 DP - external-interface moat; pin map verified SLLSFC5D Table 4-1 2026-11-01", ref="U")
           + _sym("USBLC6", usblc6, FP["SOT23_6"], "https://www.st.com/resource/en/datasheet/usblc6-2.pdf",
                  "ST USBLC6-2SC6 USB-HS ESD rail-clamp array, SOT-23-6 (PROPOSED - user cross-check)", ref="D")
           + _sym("TS3USB30E", usbmux, FP["MSOP10"], "https://www.ti.com/lit/ds/symlink/ts3usb30e.pdf",
                  "TI TS3USB30E USB 2.0 HS (480 Mbps) 1:2 mux/demux w/ ESD, VSSOP-10 DGS: D+/D- common -> XMOS device, D1 = J852 path via U852, D2 = SoM USB0 host; OE_N tied low = always enabled, S=0 -> D1; pinout SCDS255G Table 4-1 verified 2026-11-20", ref="U")
           + _sym("TPD4E05U06", tpd4e, FP["DQA10"], "https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf",
                  "TI TPD4E05U06 4-ch 0.5 pF ESD clamp, USON-10 DQA 1x2.5 mm (RULED 2026-11-19, user; 2x on GbE MDI); pin map verified datasheet table 4-2: 1/2/4/5 = protected channels, 3/8 = GND, 6/7/9/10 = NC", ref="U")
           + _sym("ARJM11C7_502", arjm, FP["ARJM11"], "datasheets/ARJM11.pdf",
                  "Abracon ARJM11C7-502-AB-ER2-T 1000Base-T MagJack RJ45, tab-down EMI fingers, green+yellow LEDs, integrated Bob-Smith (RULED 2026-11-20, user); pin map = vendor CAD symbol + ds 502 schematic: P1-10 PHY TD/CT (CTs NC), P11-14 LED A/K, MH3/MH4 shield", ref="J")
           + _sym("QSPI_FLASH", qspi, FP["SOIC8W"], "",
                  "3 V SPI/QSPI NOR flash, SOIC-8 208mil (RULED IS25LP016D-JBLE; std JEDEC package, std pinout); XMOS boot via SFDP", ref="U")
           + _clone_symbol("ADA4522-2ARZ", "Amplifier_Operational:OPA1656ID", FP["SOIC8"],
                           "https://www.analog.com/media/en/technical-documentation/data-sheets/ada4522-1_4522-2_4522-4.pdf",
                           "ADI ADA4522-2ARZ dual 55 V zero-drift CMOS op-amp, 5 uV max Vos / 22 nV-C max drift, 50 pA Ib, SOIC-8 - IV sheet split-axis servo U616 (replaces OPA2192IDR - 26 wk lead 2026-12; chopper ripple killed by 0.16 Hz servo loop, ~-113 dB integrator + injection-RC filtering; pin-compatible). Graphics/pins cloned from OPA1656ID (same standard SOIC-8 dual pinout)", ref="U")
           + "\n)\n")
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, LOCALLIB + ".kicad_sym"), "w", encoding="utf-8") as f:
        f.write(out)
    with open(os.path.join(OUT, "sym-lib-table"), "w", encoding="utf-8") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.kicad_sym")(options "")(descr "BFDAC project symbols"))\n)\n'
                % (LOCALLIB, LOCALLIB))
    _libcache.pop(LOCALLIB, None)

def _sexpr_end(text, start):
    depth = 0
    quoted = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if quoted:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    raise ValueError("unterminated KiCad S-expression")

def write_pcie_symbol_only():
    """Insert/update only the PCIe connector symbols, preserving other local library edits."""
    path = os.path.join(OUT, LOCALLIB + ".kicad_sym")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    for name, symbol in (("PCIe_x16", _pcie_symbol("x16")),
                         ("PCIe_x4", _pcie_symbol("x4")),
                         ("VARSOM_SODIMM200", _sodimm200_symbol())):
        marker = '(symbol "%s"' % name
        start = text.find(marker)
        if start >= 0:
            end = _sexpr_end(text, start)
            text = text[:start] + symbol.lstrip() + text[end:]
        else:
            end = text.rfind(")")
            if end < 0:
                raise ValueError("invalid project symbol library")
            text = text[:end] + symbol + "\n" + text[end:]
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    _libcache.pop(LOCALLIB, None)

def write_local_footprints():
    """hw/kicad/bfdac.pretty + fp-lib-table.  ADM6-60-01.5-L-4-2-A from the Samtec print
    'RECOMMENDED PCB LAYOUT FOR ADM6-XXX-XX.X-XXX-X-X-X' Rev A (ECN-358211, 6/5/2019, datasheets/samtec_adm6_footprint.pdf):
    rows A..D, 0.635 pitch, 60 positions, pin 1 at +x; row pitch 0.96 A-B and C-D, 1.58 B-C (3.50 total);
    pad dia 0.356 +-0.05; TABLE 1 -60: A (envelope) 42.82, B (pin span) 37.465, C (alignment NPTH span) 40.27;
    NPTH dia 0.95 +-0.05: pin-60 end (left, -x) 1.27 toward row A, pin-1 end (right, +x) ON the centreline
    (print re-read 2026-10-08; matches the Alinx AXVU13G carrier .brd footprint exactly - earlier +-1.27 diagonal was a misread);
    body 5.00 wide, 1.00 x 45 deg chamfers on two corners; stencil 0.102 thick, 1:1 apertures."""
    n, pitch = 60, 0.635
    A, B, C = 42.82, 37.465, 40.27
    rows = {"A": -1.75, "B": -0.79, "C": 0.79, "D": 1.75}
    pad = 0.356
    L = ['(footprint "Samtec_ADM6-60-01.5-L-4-2-A" (version 20240108) (generator "gen_kicad") (generator_version "1") (layer "F.Cu")',
         '  (descr "Samtec AcceleRate HD ADM6-60-01.5-L-4-2-A, 4x60 0.635 mm, solder-ball terminal, 1.5 mm lead style, alignment pins; Samtec footprint print Rev A")',
         '  (tags "Samtec ADM6 AcceleRate HD mezzanine 0.635")',
         '  (attr smd)',
         '  (property "Reference" "REF**" (at 0 -3.6 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Value" "ADM6-60-01.5-L-4-2-A" (at 0 3.6 0) (layer "F.Fab") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Datasheet" "https://www.samtec.com/products/adm6" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Description" "" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U()]
    hx, hy = A / 2, 2.5
    ch = 1.0
    # body outline (fab) with the two keying chamfers: pin-1 corner (top-right, row A side) and bottom-left
    outline = [(hx - ch, -hy), (hx, -hy + ch), (hx, hy), (-hx + ch, hy), (-hx, hy - ch), (-hx, -hy), (hx - ch, -hy)]
    for (x0, y0), (x1, y1) in zip(outline, outline[1:]):
        L.append('  (fp_line (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.1) (type default)) (layer "F.Fab") (uuid "%s"))' % (x0, y0, x1, y1, U()))
    # silkscreen: outline 0.1 outside the body, pin-1 marker beyond the A01 pad
    sx, sy = hx + 0.1, hy + 0.1
    silk = [(sx - ch, -sy), (sx, -sy + ch), (sx, sy), (-sx + ch, sy), (-sx, sy - ch), (-sx, -sy), (sx - ch, -sy)]
    for (x0, y0), (x1, y1) in zip(silk, silk[1:]):
        L.append('  (fp_line (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.12) (type default)) (layer "F.SilkS") (uuid "%s"))' % (x0, y0, x1, y1, U()))
    L.append('  (fp_circle (center %.3f %.3f) (end %.3f %.3f) (stroke (width 0.12) (type default)) (fill solid) (layer "F.SilkS") (uuid "%s"))'
             % (B / 2 + 1.0, rows["A"] - 0.9, B / 2 + 1.0 + 0.15, rows["A"] - 0.9, U()))
    # courtyard = envelope + 0.25 (note 2: other components keep out of the envelope)
    cx, cy = hx + 0.25, hy + 0.25
    L.append('  (fp_rect (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % (-cx, -cy, cx, cy, U()))
    L.append('  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))' % U())
    for r, y in rows.items():
        for i in range(n):
            x = B / 2 - i * pitch
            L.append('  (pad "%s%d" smd circle (at %.4f %.3f) (size %.3f %.3f) (layers "F.Cu" "F.Paste" "F.Mask") (solder_mask_margin 0.05) (uuid "%s"))'
                     % (r, i + 1, x, y, pad, pad, U()))
    for x, y in ((-C / 2, -1.27), (C / 2, 0.0)):
        L.append('  (pad "" np_thru_hole circle (at %.3f %.3f) (size 0.95 0.95) (drill 0.95) (layers "*.Cu" "*.Mask") (uuid "%s"))' % (x, y, U()))
    L.append(')')
    d = os.path.join(OUT, LOCALLIB + ".pretty")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "Samtec_ADM6-60-01.5-L-4-2-A.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    # Crystek CCHD-957, 9x14 mm SMD XO - datasheet Rev N 25-Aug-2026 p.2 (datasheets/CCHD-957.pdf), SUGGESTED PAD LAYOUT:
    # pads 0.050 x 0.090 in (1.27 x 2.28 mm), centres 0.200 in (5.08) apart in x and 0.280 in (7.11) in y;
    # body 0.560 x 0.360 in (14.2 x 9.14), 0.210 in (5.3) tall; pad 1 = E/D at the dot corner (top view bottom-left),
    # numbering CCW: 1 E/D, 2 GND, 3 OUT, 4 Vcc (bottom view 1 top-left, 2 top-right, 3 bottom-right, 4 bottom-left).
    bx, by = 14.2 / 2, 9.14 / 2
    px, py, pw, ph = 5.08 / 2, 7.11 / 2, 1.27, 2.28
    X = ['(footprint "Crystek_CCHD-957" (version 20240108) (generator "gen_kicad") (generator_version "1") (layer "F.Cu")',
         '  (descr "Crystek CCHD-957 9x14 mm SMD oscillator, 4 pads 1.27x2.28 on 5.08x7.11 mm; datasheet Rev N suggested pad layout")',
         '  (tags "Crystek CCHD-957 oscillator XO 9x14")',
         '  (attr smd)',
         '  (property "Reference" "REF**" (at 0 -5.6 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Value" "CCHD-957" (at 0 5.6 0) (layer "F.Fab") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Datasheet" "https://www.crystek.com/crystal/spec-sheets/clock/CCHD-957.pdf" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Description" "" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (fp_rect (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % (-bx, -by, bx, by, U()),
         '  (fp_circle (center %.3f %.3f) (end %.3f %.3f) (stroke (width 0.1) (type default)) (fill solid) (layer "F.Fab") (uuid "%s"))' % (-bx + 1.2, by - 1.2, -bx + 1.5, by - 1.2, U()),
         '  (fp_rect (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.12) (type default)) (fill none) (layer "F.SilkS") (uuid "%s"))' % (-bx - 0.15, -by - 0.15, bx + 0.15, by + 0.15, U()),
         '  (fp_circle (center %.3f %.3f) (end %.3f %.3f) (stroke (width 0.12) (type default)) (fill solid) (layer "F.SilkS") (uuid "%s"))' % (-bx - 0.8, by + 0.4, -bx - 0.65, by + 0.4, U()),
         '  (fp_rect (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % (-bx - 0.25, -by - 0.25, bx + 0.25, by + 0.25, U()),
         '  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))' % U()]
    for num, (x, y) in enumerate(((-px, py), (px, py), (px, -py), (-px, -py)), 1):
        X.append('  (pad "%d" smd roundrect (at %.3f %.3f) (size %.2f %.2f) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2) (uuid "%s"))' % (num, x, y, pw, ph, U()))
    X.append(')')
    with open(os.path.join(d, "Crystek_CCHD-957.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(X) + "\n")
    # Micron MT25Q package code 12: 24-ball T-PBGA, 5x5 grid, 1.0 mm pitch, 6 x 8 mm body, A1 absent (Fig. 6 of
    # mt25q-qlkt-U02-CBB-S-IT Rev C): 24x ball dia 0.4 post-reflow on dia 0.40 SMD pads; grid centred (4 CTR both ways).
    # Top view: A1 top-left, columns 1..5 left to right (x = -2..+2), rows A..E top to bottom (y = -2..+2).
    bx, by = 3.0, 4.0
    M = ['(footprint "Micron_T-PBGA-24_6x8mm_Layout5x5_P1.0mm" (version 20240108) (generator "gen_kicad") (generator_version "1") (layer "F.Cu")',
         '  (descr "Micron 24-ball T-PBGA, 5x5 grid 1.0 mm pitch, 6x8 mm body, A1 absent (MT25Q package code 12); dia 0.40 SMD pads per datasheet")',
         '  (tags "BGA 24 5x5 1.0 Micron MT25Q T-PBGA")',
         '  (attr smd)',
         '  (property "Reference" "REF**" (at 0 -5.0 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Value" "MT25QU02G" (at 0 5.0 0) (layer "F.Fab") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Datasheet" "https://www.micron.com/products/nor-flash/serial-nor-flash/part-catalog/mt25qu02gcbb8e12-0sit" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Description" "" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U()]
    fab = [(-bx + 1.0, -by), (bx, -by), (bx, by), (-bx, by), (-bx, -by + 1.0), (-bx + 1.0, -by)]
    for (x0, y0), (x1, y1) in zip(fab, fab[1:]):
        M.append('  (fp_line (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.1) (type default)) (layer "F.Fab") (uuid "%s"))' % (x0, y0, x1, y1, U()))
    s = 0.15
    for (x0, y0), (x1, y1) in (((-bx - s, by + s), (bx + s, by + s)), ((bx + s, -by - s), (bx + s, by + s)), ((-bx - s, -by - s), (bx + s, -by - s)), ((-bx - s, -by - s), (-bx - s, by + s))):
        M.append('  (fp_line (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.12) (type default)) (layer "F.SilkS") (uuid "%s"))' % (x0, y0, x1, y1, U()))
    M.append('  (fp_circle (center %.3f %.3f) (end %.3f %.3f) (stroke (width 0.12) (type default)) (fill solid) (layer "F.SilkS") (uuid "%s"))' % (-bx - 0.6, -by - 0.6, -bx - 0.45, -by - 0.6, U()))
    M.append('  (fp_rect (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % (-bx - 0.25, -by - 0.25, bx + 0.25, by + 0.25, U()))
    M.append('  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U())
    for ri, r in enumerate("ABCDE"):
        for c in range(1, 6):
            if r == "A" and c == 1:
                continue
            M.append('  (pad "%s%d" smd circle (at %.1f %.1f) (size 0.4 0.4) (layers "F.Cu" "F.Paste" "F.Mask") (solder_mask_margin 0.05) (uuid "%s"))' % (r, c, c - 3.0, ri - 2.0, U()))
    M.append(')')
    with open(os.path.join(d, "Micron_T-PBGA-24_6x8mm_Layout5x5_P1.0mm.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(M) + "\n")
    # Macronix MX66UM 1-Gb and 2-Gb variants share the same 24-ball 6x8 mm,
    # 5x5/1.0-mm land pattern (the package heights differ by 0.1 mm).
    mac_name = "Macronix_MX66UM_CSPBGA-24_6x8mm_5x5_P1.0mm"
    mac_url = "https://www.macronix.com/Lists/Datasheet/Attachments/8709/MX66UM2G45G,%201.8V,%202Gb,%20v1.0.pdf"
    MX = []
    for line in M:
        line = (line.replace("Micron_T-PBGA-24_6x8mm_Layout5x5_P1.0mm", mac_name)
                .replace("Micron 24-ball T-PBGA, 5x5 grid 1.0 mm pitch, 6x8 mm body, A1 absent (MT25Q package code 12); dia 0.40 SMD pads per datasheet",
                         "Macronix MX66UM CSPBGA-24, 5x5 grid 1.0 mm pitch, 6x8 mm body, A1 absent; dia 0.40 mm balls")
                .replace("BGA 24 5x5 1.0 Micron MT25Q T-PBGA", "BGA 24 5x5 1.0 Macronix MX66UM CSPBGA")
                .replace('"MT25QU02G"', '"MX66UM2G45G"')
                .replace("https://www.micron.com/products/nor-flash/serial-nor-flash/part-catalog/mt25qu02gcbb8e12-0sit", mac_url))
        line = re.sub(r'\(uuid "[^"]+"\)', lambda _: '(uuid "%s")' % U(), line)
        MX.append(line)
    with open(os.path.join(d, mac_name + ".kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(MX) + "\n")
    # Neutrik NC3MD-H (D-series horizontal PCB XLR, male) - Neutrik drawing S1-NC3MD-H (datasheets/NC3MD-H-B/nc3md-h-3.pdf, read 2026-10-10):
    # PCB layout, component side, panel at the top: pins 2 / 3 / 1 in a row at x = -4 / 0 / +4, G 5.0 behind pin 3, all 4 holes O1.2;
    # locating peg O2.3 5.0 in front of pin 3; pin row 22.5 behind the panel rear face (= flange front); flange 2.3 thick, 26 wide,
    # 31 tall centred 12.5 above the PCB -> the flange reaches 3 mm BELOW the board, so the board edge must stop behind the flange
    # (>= 20.2 in front of the pin row; drawn at 19.7 on User.1); body 21.7 behind the flange; nose 2.7 in front of the flange.
    N = ['(footprint "Neutrik_NC3MD-H" (version 20240108) (generator "gen_kicad") (generator_version "1") (layer "F.Cu")',
         '  (descr "Neutrik NC3MD-H / NC3MD-H-B 3-pole male XLR receptacle, D-size metal shell, horizontal PCB mount; pins 1/2/3/G O1.2 at 4 mm, O2.3 locating peg; Neutrik drawing S1-NC3MD-H")',
         '  (tags "Neutrik XLR NC3MD-H D-series horizontal")',
         '  (attr through_hole)',
         '  (property "Reference" "REF**" (at 0 8.5 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Value" "NC3MD-H-B" (at 0 -10 0) (layer "F.Fab") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Datasheet" "https://www.neutrik.com/en/product/nc3md-h-b" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (property "Description" "" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         # body behind the flange (26 wide = flange width, 21.7 long) + flange + nose on Fab; silk only behind the board edge
         '  (fp_rect (start -13 -20.2) (end 13 1.5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % U(),
         '  (fp_rect (start -13 -22.5) (end 13 -20.2) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % U(),
         '  (fp_rect (start -10 -25.2) (end 10 -22.5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % U(),
         '  (fp_text user "panel rear face / flange front" (at 0 -23.6 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))' % U(),
         '  (fp_line (start -13 -19.7) (end 13 -19.7) (stroke (width 0.15) (type dash)) (layer "User.1") (uuid "%s"))' % U(),
         '  (fp_text user "board edge max (flange 3 mm below PCB)" (at 0 -18.6 0) (layer "User.1") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))' % U(),
         '  (fp_rect (start -13.15 -19.7) (end 13.15 1.65) (stroke (width 0.12) (type default)) (fill none) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_rect (start -13.25 -25.45) (end 13.25 6.5) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % U(),
         '  (fp_text user "${REFERENCE}" (at 0 -8 0) (layer "F.Fab") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U()]
    for nm, x, y in (("1", 4.0, 0.0), ("2", -4.0, 0.0), ("3", 0.0, 0.0), ("G", 0.0, 5.0)):
        N.append('  (pad "%s" thru_hole circle (at %.1f %.1f) (size 2.0 2.0) (drill 1.2) (layers "*.Cu" "*.Mask") (uuid "%s"))' % (nm, x, y, U()))
    N.append('  (pad "" np_thru_hole circle (at 0 -5) (size 2.3 2.3) (drill 2.3) (layers "*.Cu" "*.Mask") (uuid "%s"))' % U())
    N.append(')')
    with open(os.path.join(d, "Neutrik_NC3MD-H.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(N) + "\n")
    # TI SN74LVC1G74 DQE0008A X2SON-8, from datasheet Rev. G land-pattern
    # example (8 pads, 0.50 x 0.175 mm, 0.35 mm row pitch, 0.90 mm column pitch).
    D = ['(footprint "TI_DQE_X2SON-8_1.4x1.0mm_P0.35mm" (version 20240108) (generator "gen_kicad") (generator_version "1") (layer "F.Cu")',
         '  (descr "TI SN74LVC1G74 DQE0008A X2SON-8, 1.4x1.0 mm; TI datasheet Rev G recommended land pattern")',
         '  (tags "TI SN74LVC1G74 DQE X2SON-8 0.35mm")',
         '  (attr smd)',
         '  (property "Reference" "REF**" (at 0 -1.1 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 0.7 0.7) (thickness 0.11))))' % U(),
         '  (property "Value" "SN74LVC1G74DQER" (at 0 1.1 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.65 0.65) (thickness 0.1))))' % U(),
         '  (property "Datasheet" "https://www.ti.com/lit/ds/symlink/sn74lvc1g74.pdf" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U(),
         '  (property "Description" "TI DQE0008A recommended copper land pattern; pin map per datasheet Figure 5-2" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U(),
         '  (fp_rect (start -0.525 -0.725) (end 0.525 0.725) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % U(),
         '  (fp_circle (center -0.78 -0.80) (end -0.73 -0.80) (stroke (width 0.1) (type default)) (fill solid) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_rect (start -0.95 -0.875) (end 0.95 0.875) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % U(),
         '  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U()]
    dqe_pads = (
        ("1", -0.45, -0.525), ("2", -0.45, -0.175),
        ("3", -0.45,  0.175), ("4", -0.45,  0.525),
        ("5",  0.45,  0.525), ("6",  0.45,  0.175),
        ("7",  0.45, -0.175), ("8",  0.45, -0.525))
    for num, x, y in dqe_pads:
        D.append('  (pad "%s" smd roundrect (at %.3f %.3f) (size 0.500 0.175) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.28) (solder_mask_margin 0.05) (uuid "%s"))'
                 % (num, x, y, U()))
    D.append(')')
    with open(os.path.join(d, "TI_DQE_X2SON-8_1.4x1.0mm_P0.35mm.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(D) + "\n")
    # TI OPA1612 DRG0008A WSON-8. Pinout is the same as the OPA1612 SOIC-8;
    # pad 4 and the exposed thermal pad are both V-. TI land pattern: 8 x
    # 0.70 x 0.25 mm lands, 0.50 mm pitch, 2.70 mm row spacing, 1.20 x 2.00 mm EP.
    O = ['(footprint "TI_OPA1612_DRG_WSON-8_3x3mm_P0.5mm_EP1.2x2.0mm" (version 20240108) (generator "gen_kicad") (generator_version "1") (layer "F.Cu")',
         '  (descr "TI OPA1612 DRG0008A WSON-8, 3x3 mm; datasheet land pattern; exposed pad tied to V- (pad 4)")',
         '  (tags "TI OPA1612 DRG WSON-8 0.5mm PowerPAD")',
         '  (attr smd)',
         '  (duplicate_pad_numbers_are_jumpers no)',
         '  (property "Reference" "REF**" (at 0 -2.1 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))' % U(),
         '  (property "Value" "OPA1612AIDRGR" (at 0 2.1 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.7 0.7) (thickness 0.1))))' % U(),
         '  (property "Datasheet" "https://www.ti.com/lit/ds/symlink/opa1612.pdf" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U(),
         '  (property "Description" "TI DRG0008A land pattern; thermal pad and optional vias map to V- (pad 4)" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U(),
         '  (fp_rect (start -1.55 -1.55) (end 1.55 1.55) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % U(),
         '  (fp_circle (center -1.68 -1.68) (end -1.63 -1.68) (stroke (width 0.1) (type default)) (fill solid) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_rect (start -1.8 -1.8) (end 1.8 1.8) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % U(),
         '  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U()]
    opa_pads = (
        ("1", -1.35, -0.75), ("2", -1.35, -0.25),
        ("3", -1.35,  0.25), ("4", -1.35,  0.75),
        ("5",  1.35,  0.75), ("6",  1.35,  0.25),
        ("7",  1.35, -0.25), ("8",  1.35, -0.75))
    for num, x, y in opa_pads:
        O.append('  (pad "%s" smd roundrect (at %.3f %.3f) (size 0.700 0.250) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2) (solder_mask_margin 0.05) (uuid "%s"))'
                 % (num, x, y, U()))
    O.append('  (pad "4" smd rect (at 0 0) (size 1.200 2.000) (property pad_prop_heatsink) (layers "F.Cu" "F.Mask") (zone_connect 2) (uuid "%s"))' % U())
    # Four optional 0.20 mm vias follow TI's DRG land-pattern example.
    for x, y in ((0, -0.75), (-0.35, 0), (0.35, 0), (0, 0.75)):
        O.append('  (pad "4" thru_hole circle (at %.3f %.3f) (size 0.400 0.400) (drill 0.200) (property pad_prop_heatsink) (layers "*.Cu" "*.Mask") (remove_unused_layers no) (zone_connect 2) (uuid "%s"))'
                 % (x, y, U()))
    # The datasheet's stencil example specifies 84% paste coverage for the EP.
    for x in (-0.32, 0.32):
        for y in (-0.50, 0.50):
            x0, x1, y0, y1 = x - 0.28, x + 0.28, y - 0.45, y + 0.45
            O.append('  (fp_poly (pts (xy %.3f %.3f) (xy %.3f %.3f) (xy %.3f %.3f) (xy %.3f %.3f)) (layer "F.Paste") (uuid "%s"))'
                     % (x0, y0, x1, y0, x1, y1, x0, y1, U()))
    O.append(')')
    with open(os.path.join(d, "TI_OPA1612_DRG_WSON-8_3x3mm_P0.5mm_EP1.2x2.0mm.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(O) + "\n")
    # TI BUF634A DDA0008B HSOIC-8. Thermal pad is V-; footprint uses pad 4
    # for the EP so the current 8-pin schematic symbol carries the V- net.
    B = ['(footprint "TI_BUF634A_DDA_HSOIC-8_P1.27mm_EP2.95x4.9mm" (version 20240108) (generator "gen_kicad") (generator_version "1") (layer "F.Cu")',
         '  (descr "TI BUF634A DDA0008B HSOIC-8 PowerPAD; TI land pattern; exposed pad tied to V- (pad 4)")',
         '  (tags "TI BUF634A DDA0008B HSOIC-8 PowerPAD")',
         '  (attr smd)',
         '  (duplicate_pad_numbers_are_jumpers no)',
         '  (property "Reference" "REF**" (at 0 -3.2 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 0.9 0.9) (thickness 0.13))))' % U(),
         '  (property "Value" "BUF634AIDDAR" (at 0 3.2 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))' % U(),
         '  (property "Datasheet" "https://www.ti.com/lit/ds/symlink/buf634a.pdf" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U(),
         '  (property "Description" "TI DDA0008B land pattern; pad 4 duplicate maps the PowerPAD and thermal vias to V- per TI Figure 11-1" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U(),
         '  (fp_rect (start -1.95 -2.45) (end 1.95 2.45) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % U(),
         '  (fp_rect (start -3.75 -2.70) (end 3.75 2.70) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % U(),
         '  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.7 0.7) (thickness 0.1))))' % U()]
    buf_pads = (
        ("1", -2.70, -1.905), ("2", -2.70, -0.635),
        ("3", -2.70,  0.635), ("4", -2.70,  1.905),
        ("5",  2.70,  1.905), ("6",  2.70,  0.635),
        ("7",  2.70, -0.635), ("8",  2.70, -1.905))
    for num, x, y in buf_pads:
        B.append('  (pad "%s" smd rect (at %.3f %.3f) (size 1.550 0.600) (layers "F.Cu" "F.Mask" "F.Paste") (uuid "%s"))'
                 % (num, x, y, U()))
    B.append('  (pad "4" smd rect (at 0 0) (size 2.950 4.900) (property pad_prop_heatsink) (layers "F.Cu") (zone_connect 2) (uuid "%s"))' % U())
    B.append('  (pad "" smd rect (at 0 0) (size 2.710 3.400) (layers "F.Mask") (uuid "%s"))' % U())
    B.append('  (pad "" smd rect (at 0 0) (size 2.710 3.400) (layers "F.Paste") (uuid "%s"))' % U())
    # The TI Figure 11-1 staggered 13-via array; all duplicate pad 4 (V-).
    buf_thermal_vias = (
        (-0.889, -1.524), (0.000, -1.524), (0.889, -1.524),
        (-0.635, -0.762), (0.635, -0.762),
        (-0.889,  0.000), (0.000,  0.000), (0.889,  0.000),
        (-0.635,  0.762), (0.635,  0.762),
        (-0.889,  1.524), (0.000,  1.524), (0.889,  1.524))
    for x, y in buf_thermal_vias:
        B.append('  (pad "4" thru_hole circle (at %.3f %.3f) (size 0.660 0.660) (drill 0.254) (property pad_prop_heatsink) (layers "*.Cu" "*.Mask") (remove_unused_layers no) (zone_connect 2) (uuid "%s"))'
                 % (x, y, U()))
    B.append(')')
    with open(os.path.join(d, "TI_BUF634A_DDA_HSOIC-8_P1.27mm_EP2.95x4.9mm.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(B) + "\n")
    # --- Tub-1 AC entry THT footprints (bom 17p); simple generated land patterns, VERIFY vs parts ---
    def _tht_fp(name, descr, pads, bw, bh, drill=1.3, pw=2.8):
        """Generic THT footprint: pads = [(num,x,y)], body bw x bh, round pads pw mm / drill mm."""
        L = ['(footprint "%s" (version 20240108) (generator "gen_kicad") (generator_version "9.0")' % name,
             '  (layer "F.Cu")', '  (descr "%s")' % descr, '  (attr through_hole)',
             '  (property "Reference" "REF**" (at 0 %.2f 0) (layer "F.SilkS") %s)' % (-bh / 2 - 1.5, FONT),
             '  (property "Value" "%s" (at 0 %.2f 0) (layer "F.Fab") %s)' % (name, bh / 2 + 1.5, FONT),
             '  (fp_rect (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))'
             % (-bw / 2, -bh / 2, bw / 2, bh / 2),
             '  (fp_rect (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))'
             % (-bw / 2 - 0.3, -bh / 2 - 0.3, bw / 2 + 0.3, bh / 2 + 0.3),
             '  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") %s)' % FONT]
        for num, x, y in pads:
            L.append('  (pad "%s" thru_hole circle (at %.2f %.2f) (size %.2f %.2f) (drill %.2f) (layers "*.Cu" "*.Mask") (uuid "%s"))'
                     % (num, x, y, pw, pw, drill, U()))
        L.append(')')
        with open(os.path.join(d, name + ".kicad_mod"), "w", encoding="utf-8") as f:
            f.write("\n".join(L) + "\n")
    # EPCOS SIOV-S14 / Littelfuse TMOV14 disc: D14 body, 7.5 mm lead pitch (VERIFY vs part)
    _tht_fp("Varistor_Disc_D14.0mm_P7.5mm", "14 mm disc varistor (SIOV-S14 / TMOV14 class), 7.5 mm lead pitch",
            [("1", -3.75, 0), ("2", 3.75, 0)], 16.0, 18.0, drill=1.0)
    # Bourns IsoMOV IsoM5 hybrid MOV+GDT: 14 mm-class body, 10 mm lead pitch, O1.0 mm leads
    _tht_fp("Varistor_IsoM5_D14_P10.0mm", "Bourns IsoM5 MOV+GDT hybrid protector, 14 mm-class, 10 mm lead pitch",
            [("1", -5.0, 0), ("2", 5.0, 0)], 17.0, 20.0, drill=1.3)
    # Schaffner RN222 CM choke - verified vs datasheet mech: pin grid 15 x 12.5 mm (A x B),
    # body 18 x 31 mm footprint, ~29.6 mm tall, O0.8 mm pins; winding A pins 1-2, winding B pins 3-4
    _tht_fp("Common_Mode_Choke_Schaffner_RN222", "Schaffner RN222 CM line choke, 15x12.5mm pin grid, 18x31mm body",
            [("3", -7.5, -6.25), ("4", 7.5, -6.25), ("1", -7.5, 6.25), ("2", 7.5, 6.25)], 18.0, 31.0, drill=1.1, pw=2.5)
    # Coilcraft 2929SQ-501GEC air-core spring inductor (L_iso, pi-filter 500 nH): body 14.05 x 7.49 x 7.24 mm,
    # pads 2.29 x 8.26 mm on 12.8 mm centers (Coilcraft Doc 720-2). UNSHIELDED - layout rules in descr.
    _sq = ['(footprint "Coilcraft_2929SQ-501_14x7.5mm" (version 20240108) (generator "gen_kicad") (generator_version "1")',
           '  (layer "F.Cu")',
           '  (descr "Coilcraft 2929SQ-501GEC square air-core spring inductor, 500 nH 2%, DCR 16.5 mOhm, Irms 4.3 A, SRF 490 MHz; body 14.05x7.49x7.24 mm, pads 2.29x8.26 mm on 12.8 mm centers (Doc 720-2). UNSHIELDED AIR CORE - keep >=10 mm from other inductors, mount the p/m coil pair (L91/L92 or L151/L152) 90 deg orthogonal and >= 10 mm apart WITHIN each mono channel (L<->R separation is guaranteed by the dual-mono block layout); clear of PSU magnetics and clock loops; void copper pours/planes under the coil body; keep C_col1/C_col2 filter caps >= 5 mm from the coil ends AND oriented 90 deg to the coil axis to avoid field coupling.")',
           '  (tags "Coilcraft 2929SQ air core inductor 500nH")',
           '  (attr smd)',
           '  (property "Reference" "REF**" (at 0 -5.6 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
           '  (property "Value" "2929SQ-501GEC" (at 0 5.6 0) (layer "F.Fab") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
           '  (property "Datasheet" "https://www.coilcraft.com/getmedia/a4eed406-a97e-4630-9d8e-771bb470867f/1515sq.pdf" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
           '  (property "Description" "" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
           '  (fp_rect (start -7.025 -3.745) (end 7.025 3.745) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % U(),
           '  (fp_rect (start -7.150 -3.900) (end 7.150 3.900) (stroke (width 0.12) (type default)) (fill none) (layer "F.SilkS") (uuid "%s"))' % U(),
           '  (fp_circle (center -8.000 4.150) (end -7.850 4.150) (stroke (width 0.12) (type default)) (fill solid) (layer "F.SilkS") (uuid "%s"))' % U(),
           '  (fp_rect (start -8.100 -4.300) (end 8.100 4.300) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % U(),
           '  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))' % U()]
    for num, x in (("1", -6.400), ("2", 6.400)):
        _sq.append('  (pad "%s" smd roundrect (at %.3f 0) (size 2.29 8.26) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.1) (uuid "%s"))'
                   % (num, x, U()))
    _sq.append(')')
    with open(os.path.join(d, "Coilcraft_2929SQ-501_14x7.5mm.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(_sq) + "\n")
    # Ohmite TWW ceramic-housed radial wirewound (R900 soft-start), datasheet twm-tww-series.pdf:
    # 10 W = 12.5 x 9 mm body, 50 mm tall, 20 AWG round leads at 5 mm (leads NOT centred on the body);
    # 15/20 W = 20 x 13 mm body, flat 0.5/0.4 mm leads at 7.5 +-1 mm, centred. Slotted pads span both
    # pitches (x = 2.5..3.75 mm each side) so the 10 W or a 15/20 W part fits; courtyard = 20 x 13 mm.
    _tw = ['(footprint "R_Ohmite_TWW_P5.0-7.5mm" (version 20240108) (generator "gen_kicad") (generator_version "9.0")',
           '  (layer "F.Cu")', '  (descr "Ohmite TWW 10-20 W vertical ceramic power resistor; slotted pads fit 5.0 mm (10 W) and 7.5 mm (15/20 W) lead pitch")',
           '  (attr through_hole)',
           '  (property "Reference" "REF**" (at 0 -8 0) (layer "F.SilkS") %s)' % FONT,
           '  (property "Value" "R_Ohmite_TWW_P5.0-7.5mm" (at 0 8 0) (layer "F.Fab") %s)' % FONT,
           '  (fp_rect (start -10 -6.5) (end 10 6.5) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))',
           '  (fp_rect (start -10.3 -6.8) (end 10.3 6.8) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))',
           '  (fp_rect (start -10.12 -6.62) (end 10.12 6.62) (stroke (width 0.12) (type default)) (fill none) (layer "F.SilkS"))',
           '  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") %s)' % FONT]
    for num, x in (("1", -3.125), ("2", 3.125)):
        _tw.append('  (pad "%s" thru_hole oval (at %.3f 0) (size 3.65 2.4) (drill oval 2.45 1.2) (layers "*.Cu" "*.Mask") (uuid "%s"))'
                   % (num, x, U()))
    _tw.append(')')
    with open(os.path.join(d, "R_Ohmite_TWW_P5.0-7.5mm.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(_tw) + "\n")
    # Vishay SMPC (TO-277A) diode, renumbered for Device:D (pad 1 = K tab, both anode leads = pad 2);
    # stock Package_TO_SOT_SMD:TO-277A numbers the tab 3, which would put K on the wrong net
    _sm = ['(footprint "D_Vishay_SMPC_TO-277A_K1A2" (version 20240108) (generator "gen_kicad") (generator_version "9.0")',
           '  (layer "F.Cu")',
           '  (descr "Vishay SMPC / TO-277A diode, pads renumbered for Device:D: 1 = cathode tab, 2 = both anode leads; lands per KiCad TO-277A, https://www.vishay.com/docs/95570/to-277asmpc.pdf")',
           '  (attr smd)',
           '  (property "Reference" "REF**" (at 0 -4.5 0) (layer "F.SilkS") %s)' % FONT,
           '  (property "Value" "D_Vishay_SMPC_TO-277A_K1A2" (at 0 4.5 0) (layer "F.Fab") %s)' % FONT,
           '  (fp_rect (start -2.15 -3.05) (end 2.15 3.05) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))',
           '  (fp_rect (start -2.65 -3.65) (end 2.65 3.65) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))',
           '  (fp_line (start -2.26 -3.16) (end -2.26 -1.6) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
           '  (fp_line (start 2.26 -3.16) (end 2.26 -1.6) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
           '  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") %s)' % FONT,
           '  (pad "1" smd rect (at 0 1.04) (size 4.8 4.72) (layers "F.Cu" "F.Mask") (uuid "%s"))' % U()]
    for x in (-1.04, 1.04):
        _sm.append('  (pad "2" smd roundrect (at %.2f -2.765) (size 1.4 1.27) (layers "F.Cu" "F.Mask" "F.Paste") '
                   '(roundrect_rratio 0.25) (uuid "%s"))' % (x, U()))
    for x in (-1.7, 0, 1.7):
        for y in (-0.65, 1.04, 2.7):
            _sm.append('  (pad "" smd roundrect (at %.2f %.2f) (size 1.25 1.2) (layers "F.Paste") '
                       '(roundrect_rratio 0.25) (uuid "%s"))' % (x, y, U()))
    _sm.append(')')
    with open(os.path.join(d, "D_Vishay_SMPC_TO-277A_K1A2.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(_sm) + "\n")
    # Molex 87832-1420 Milli-Grid 2x7 2.00 mm SMT shrouded header, land pattern per Molex SD-87832-0001 sheet 8:
    # pads 1.00 x 2.75 at 2.00 pitch, rows 1.50 apart (centres +-2.125), NPTH peg holes D1.00 on the centre line at +-E/2 = +-5.00
    _mx = ['(footprint "Molex_87832-1420_2x07_P2.00mm_Vertical_SMD" (version 20240108) (generator "gen_kicad") (generator_version "9.0")',
           '  (layer "F.Cu")',
           '  (descr "Molex Milli-Grid 87832-1420 2x07 2.00 mm vertical SMT shrouded header with PCB pegs, recommended PCB layout per SD-87832-0001 sheet 8")',
           '  (attr smd)',
           '  (property "Reference" "REF**" (at 0 -9.5 0) (layer "F.SilkS") %s)' % FONT,
           '  (property "Value" "Molex_87832-1420" (at 0 9.5 0) (layer "F.Fab") %s)' % FONT,
           '  (fp_rect (start -2.65 -8.325) (end 2.65 8.325) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))',
           '  (fp_rect (start -4.85 -8.65) (end 4.85 8.65) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))',
           '  (fp_line (start -2.76 -8.44) (end 2.76 -8.44) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
           '  (fp_line (start 2.76 8.44) (end -2.76 8.44) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
           '  (fp_line (start -4.6 -7.3) (end -4.6 -6.7) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
           '  (fp_text user "${REFERENCE}" (at 0 0 90) (layer "F.Fab") %s)' % FONT]
    for n in range(1, 15):
        _mx.append('  (pad "%d" smd rect (at %.3f %.2f) (size 2.75 1.0) (layers "F.Cu" "F.Mask" "F.Paste") (uuid "%s"))'
                   % (n, -2.125 if n % 2 else 2.125, -6.0 + 2.0 * ((n - 1) // 2), U()))
    for y in (-5.0, 5.0):
        _mx.append('  (pad "" np_thru_hole circle (at 0 %.1f) (size 1.0 1.0) (drill 1.0) (layers "*.Cu" "*.Mask") (uuid "%s"))' % (y, U()))
    _mx.append(')')
    with open(os.path.join(d, "Molex_87832-1420_2x07_P2.00mm_Vertical_SMD.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(chr(10).join(_mx) + chr(10))
    # R-core transformer THT placeholders - REDRAW from the vendor pinout sheet when the parts arrive (bom 17p)
    _tht_fp("XFMR_Rcore_TP4S_TBD", "PLACEHOLDER: R-core tapped-primary (0/115/230V+SCN) + dual-sec transformer - redraw at part receipt",
            [("1", -20, -15), ("2", -20, -5), ("3", -20, 5), ("4", -20, 15),
             ("5", 20, -15), ("6", 20, -5), ("7", 20, 5), ("8", 20, 15)], 50.0, 45.0, drill=1.5, pw=3.5)
    _tht_fp("XFMR_Rcore_TP8S_TBD", "PLACEHOLDER: R-core tapped-primary + quad-sec transformer - redraw at part receipt",
            [("1", -20, -20), ("2", -20, -10), ("3", -20, 0), ("4", -20, 10),
             ("5", 20, -28.75), ("6", 20, -21.25), ("7", 20, -13.75), ("8", 20, -6.25),
             ("9", 20, 1.25), ("10", 20, 8.75), ("11", 20, 16.25), ("12", 20, 23.75)], 55.0, 60.0, drill=1.5, pw=3.5)
    # Wurth WE-CNSW-0805 4-pad SMT common-mode choke (744232090 USB data-line scrub, L851 on AP).
    # Official "Recommended Land Pattern" from the WE-CNSW datasheet (datasheets/WE-CNSW_0805_datasheet_744231181.pdf;
    # same package/land across the 0805 family incl. 744232090): 4 pads 0.9 x 0.4 mm, inner X gap 0.8 mm,
    # outer Y span 1.2 mm -> pad centres (+-0.85, +-0.4). Body 2.0 x 1.2 mm.
    W = ['(footprint "Wurth_WE-CNSW-0805_CM-Choke" (version 20240108) (generator "gen_kicad") (generator_version "1") (layer "F.Cu")',
         '  (descr "Wurth WE-CNSW-0805 SMT common-mode line filter (744232090 etc); official datasheet Recommended Land Pattern")',
         '  (tags "Wurth WE-CNSW 0805 common mode choke USB")',
         '  (attr smd)',
         '  (property "Reference" "REF**" (at 0 -1.5 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 0.7 0.7) (thickness 0.11))))' % U(),
         '  (property "Value" "WE-CNSW-0805" (at 0 1.5 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.65 0.65) (thickness 0.1))))' % U(),
         '  (property "Datasheet" "https://www.we-online.com/components/products/datasheet/744232090.pdf" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U(),
         '  (property "Description" "Wurth WE-CNSW 0805 recommended land: 4 x 0.9x0.4 mm pads at (+-0.85, +-0.4); pins 1/4 left col, 2/3 right col" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U(),
         '  (fp_rect (start -1.000 -0.600) (end 1.000 0.600) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % U(),
         '  (fp_circle (center -1.30 -0.75) (end -1.25 -0.75) (stroke (width 0.1) (type default)) (fill solid) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_rect (start -1.450 -0.950) (end 1.450 0.950) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % U(),
         '  (fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.6 0.6) (thickness 0.1))))' % U()]
    for num, x, y in (("1", -0.85, -0.40), ("2", 0.85, -0.40), ("3", 0.85, 0.40), ("4", -0.85, 0.40)):
        W.append('  (pad "%s" smd roundrect (at %.3f %.3f) (size 0.900 0.400) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20) (uuid "%s"))'
                 % (num, x, y, U()))
    W.append(')')
    with open(os.path.join(d, "Wurth_WE-CNSW-0805_CM-Choke.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(W) + "\n")
    # Abracon ARJM11C7-502-AB-ER2-T GbE MagJack (J856, RULED 2026-11-20, user).  Pad geometry transcribed
    # verbatim from the vendor KiCad model (datasheets/LIB_ARJM11C7-502-AB-ER2-T/ARJM11C7-502-AB-ER2-T/
    # KiCad/ARJM11C7502ABER2T.kicad_mod - legacy `(module` format, re-emitted natively): 10 signal pins
    # (0.9 drill, 1.4 pads) on the 2.54-row/1.27-stagger grid, 4 LED pins (1.02 drill, 1.53 pads) inboard
    # of the shield stakes, MH3/MH4 = plated shield stakes (1.6 drill -> CHASSIS_PE), MH1/MH2 = 3.25 NPTH
    # locating posts.  Jack opening faces -y (front edge at y=-4.15); body outline -13.69..2.26 x, -4.15..17.1 y.
    J = ['(footprint "Abracon_ARJM11C7-502" (version 20240108) (generator "gen_kicad") (generator_version "1") (layer "F.Cu")',
         '  (descr "Abracon ARJM11C7-502-AB-ER2-T 1000Base-T MagJack RJ45 + LEDs (green/yellow), tab-down, EMI fingers; vendor land pattern (SnapEDA/Abracon CAD)")',
         '  (tags "Abracon ARJM11 MagJack RJ45 Ethernet 1000Base-T")',
         '  (attr through_hole)',
         '  (property "Reference" "REF**" (at -5.72 -6.2 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 1.27 1.27) (thickness 0.254))))' % U(),
         '  (property "Value" "ARJM11C7-502" (at -5.72 19.2 0) (layer "F.Fab") (uuid "%s") (effects (font (size 1.27 1.27) (thickness 0.254))))' % U(),
         '  (property "Datasheet" "datasheets/ARJM11.pdf" (at 0 0 0) (layer "F.Fab") hide (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))' % U(),
         '  (fp_rect (start -13.69 -4.15) (end 2.26 17.10) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab") (uuid "%s"))' % U(),
         '  (fp_rect (start -15.768 -5.15) (end 4.337 18.15) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % U(),
         '  (fp_line (start -13.69 1.85) (end -13.69 -4.15) (stroke (width 0.2) (type solid)) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_line (start -13.69 -4.15) (end 2.26 -4.15) (stroke (width 0.2) (type solid)) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_line (start 2.26 -4.15) (end 2.26 1.85) (stroke (width 0.2) (type solid)) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_line (start -13.69 4.85) (end -13.69 17.15) (stroke (width 0.2) (type solid)) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_line (start -13.69 17.15) (end 2.26 17.15) (stroke (width 0.2) (type solid)) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_line (start 2.26 17.15) (end 2.26 4.85) (stroke (width 0.2) (type solid)) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_circle (center 3.15 0) (end 3.30 0) (stroke (width 0.1) (type solid)) (fill none) (layer "F.SilkS") (uuid "%s"))' % U(),
         '  (fp_text user "${REFERENCE}" (at -5.72 6.5 0) (layer "F.Fab") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))' % U()]
    sig_pads = [("P1", 0.0, 0.0), ("P2", -1.27, -2.54), ("P3", -2.54, 0.0), ("P4", -3.81, -2.54),
                ("P5", -5.08, 0.0), ("P6", -6.35, -2.54), ("P7", -7.62, 0.0), ("P8", -8.89, -2.54),
                ("P9", -10.16, 0.0), ("P10", -11.43, -2.54)]
    led_pads = [("P11", -12.50, 8.89), ("P12", -12.50, 10.92), ("P13", 1.07, 8.89), ("P14", 1.07, 10.92)]
    for i, (num, x, y) in enumerate(sig_pads):
        shape = "rect" if i == 0 else "circle"
        J.append('  (pad "%s" thru_hole %s (at %.3f %.3f) (size 1.400 1.400) (drill 0.9) (layers "*.Cu" "*.Mask") (uuid "%s"))'
                 % (num, shape, x, y, U()))
    for num, x, y in led_pads:
        J.append('  (pad "%s" thru_hole circle (at %.3f %.3f) (size 1.530 1.530) (drill 1.02) (layers "*.Cu" "*.Mask") (uuid "%s"))'
                 % (num, x, y, U()))
    for num, x, y in (("MH1", 0.0, 6.35), ("MH2", -11.43, 6.35)):
        J.append('  (pad "%s" np_thru_hole circle (at %.3f %.3f) (size 3.25 3.25) (drill 3.25) (layers "*.Cu" "*.Mask") (uuid "%s"))'
                 % (num, x, y, U()))
    for num, x, y in (("MH3", 2.035, 3.3), ("MH4", -13.465, 3.3)):
        J.append('  (pad "%s" thru_hole circle (at %.3f %.3f) (size 2.400 2.400) (drill 1.6) (layers "*.Cu" "*.Mask") (uuid "%s"))'
                 % (num, x, y, U()))
    J.append(')')
    with open(os.path.join(d, "Abracon_ARJM11C7-502.kicad_mod"), "w", encoding="utf-8") as f:
        f.write("\n".join(J) + "\n")
    # vendor-supplied footprints (user downloads under datasheets/<part>/KiCADv6/footprints.pretty), copied verbatim
    for src, dst in VENDOR_FOOTPRINTS:
        with open(os.path.join(ROOT, "datasheets", src), encoding="utf-8") as f:
            txt = f.read()
        txt = re.sub(r'^\(footprint "[^"]*"', '(footprint "%s"' % dst, txt, count=1)   # library name = file name
        with open(os.path.join(d, dst + ".kicad_mod"), "w", encoding="utf-8") as f:
            f.write(txt)
    with open(os.path.join(OUT, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.pretty")(options "")(descr "BFDAC project footprints"))\n)\n'
                % (LOCALLIB, LOCALLIB))

# (source under datasheets/, footprint name in bfdac.pretty) - official vendor land patterns, user ruling 2026-10-10
VENDOR_FOOTPRINTS = [
    (r"MAX22445FAWE_\KiCADv6\footprints.pretty\21-0042B_16_MXM.kicad_mod", "ADI_21-0042B_16_WSOIC"),       # MAX22444/22445 W SOIC-16 (ADI pkg 21-0042B)
    (r"ADP7158ACPZ_3_3_R7\KiCADv6\footprints.pretty\CP-10-9_ADI.kicad_mod", "ADI_CP-10-9_LFCSP-10"),      # ADP7158 LFCSP-10 3x3 EP (ADI pkg CP-10-9)
    (r"CAXC8T245QWRGYRQ1\KiCADv6\footprints.pretty\VQFN25_RGY_TEX.kicad_mod", "TI_RGY_VQFN-24_3.5x5.5mm_P0.5mm_EP"),   # SN74AXC8T245 RHL/RGY VQFN-24 (nominal density; -L/-M variants left in datasheets/), pad 25 = EP
    (r"TPD4E05U06QDQARQ1\KiCADv6\footprints.pretty\DQA0010A.kicad_mod", "TI_DQA0010A_USON-10"),                      # TPD4E05U06 USON-10 DQA 1x2.5 mm (TI land pattern example; DQA0010B interchangeable per TI E2E)
]

# ACKU15S SoM connector placement on the carrier - POSITIONS TBD.  The old ACVU13P pattern
# does not apply; the ACKU15S is an 80 x 80 mm module with J1..J4 and its connector XY datum is
# BLOCKING pending the Alinx ACKU15S DXF/STEP or a baseboard reference (see todo).
SOM_CONNECTORS = {  # ref: (dx, dy_up, rot_deg)  -- PLACEHOLDER square, NOT verified
    "J1": (-30.0, +20.0, -90),
    "J2": (-30.0, -20.0, -90),
    "J3": (+30.0, -20.0, +90),
    "J4": (+30.0, +20.0, +90),
}
# SoM board = 80 x 80 mm (ACKU15S V1.0 manual); mount-hole pattern unknown pending DXF/STEP.
SOM_SIZE = 80.0
SOM_MOUNT_HOLES = []
SOM_SEED_CENTRE = (150.0, 150.0)   # KiCad sheet position of the SoM centre in the seed board

def write_som_seed_board():
    """hw/kicad/som_seed.kicad_pcb: J1..J4 at PLACEHOLDER positions (connector XY datum TBD) with
    the ADM6 footprint, plus an 80 x 80 outline on User.Comments.  Never overwrites a real layout."""
    fp = open(os.path.join(OUT, LOCALLIB + ".pretty", "Samtec_ADM6-60-01.5-L-4-2-A.kicad_mod"), encoding="utf-8").read().strip()
    assert fp.startswith('(footprint "Samtec_ADM6-60-01.5-L-4-2-A"') and fp.endswith(")")
    body = fp[len('(footprint "Samtec_ADM6-60-01.5-L-4-2-A"'):-1]
    body = body.replace('(layer "F.Cu")', '', 1)
    cx0, cy0 = SOM_SEED_CENTRE
    L = ['(kicad_pcb (version 20241229) (generator "gen_kicad") (generator_version "10.0")',
         '  (general (thickness 1.6) (legacy_teardrops no))', '  (paper "A3")',
         '  (layers (0 "F.Cu" signal) (2 "B.Cu" signal) (9 "F.Adhes" user "F.Adhesive") (11 "B.Adhes" user "B.Adhesive")'
         ' (13 "F.Paste" user) (15 "B.Paste" user) (5 "F.SilkS" user "F.Silkscreen") (7 "B.SilkS" user "B.Silkscreen")'
         ' (1 "F.Mask" user) (3 "B.Mask" user) (17 "Dwgs.User" user "User.Drawings") (19 "Cmts.User" user "User.Comments")'
         ' (21 "Eco1.User" user "User.Eco1") (23 "Eco2.User" user "User.Eco2") (25 "Edge.Cuts" user) (27 "Margin" user)'
         ' (31 "F.CrtYd" user "F.Courtyard") (29 "B.CrtYd" user "B.Courtyard") (35 "F.Fab" user) (33 "B.Fab" user))',
         '  (setup (pad_to_mask_clearance 0))', '  (net 0 "")']
    for ref, (dx, dy, rot) in SOM_CONNECTORS.items():
        x, y = cx0 + dx, cy0 - dy
        b = "\n".join(
            line.rstrip()
            for line in body.replace('(property "Reference" "REF**"', '(property "Reference" "%s"' % ref, 1).splitlines()
        )
        L.append('  (footprint "%s:Samtec_ADM6-60-01.5-L-4-2-A" (layer "F.Cu") (uuid "%s") (at %.3f %.3f %d)%s)' % (LOCALLIB, U(), x, y, rot, b))
    h = SOM_SIZE / 2
    L.append('  (gr_rect (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.15) (type dash)) (fill none) (layer "Cmts.User") (uuid "%s"))'
             % (cx0 - h, cy0 - h, cx0 + h, cy0 + h, U()))
    for mx, my, drill, ring, what in SOM_MOUNT_HOLES:
        for dia in (drill, ring):
            L.append('  (gr_circle (center %.3f %.3f) (end %.3f %.3f) (stroke (width 0.15) (type default)) (fill none) (layer "Cmts.User") (uuid "%s"))'
                     % (cx0 + mx, cy0 - my, cx0 + mx + dia / 2, cy0 - my, U()))
        L.append('  (gr_text "%s %.1f/%.2f" (at %.3f %.3f 0) (layer "Cmts.User") (uuid "%s") (effects (font (size 1 1) (thickness 0.15))))'
                 % (what, drill, ring, cx0 + mx, cy0 - my + 4.5, U()))
    L.append('  (gr_text "ACKU15S SoM: 80 x 80 outline; J1..J4 = PLACEHOLDER POSITIONS - connector XY datum TBD pending Alinx ACKU15S DXF/STEP; mount holes unknown"'
             ' (at %.3f %.3f 0) (layer "Cmts.User") (uuid "%s") (effects (font (size 1.5 1.5) (thickness 0.2))))' % (cx0, cy0, U()))
    L.append(')')
    with open(os.path.join(OUT, "som_seed.kicad_pcb"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")

# Coefficient flash bus on J2 bank 65 (bom 18b; conn pins via the XDC port map, s11b).  9 carrier IOs:
# SCK, DQ0..3, CS#0..3.  RESET# (internal pull-up) strapped to v18; DQ3 = HOLD# is the pulled-up data line.
CFLASH_POPULATED = 4   # 4 x 2 Gb; per-chip 64-KiB record boundaries limit 10M-tap images to 88 records

def _find_sym(tree, name):
    for c in tree:
        if isinstance(c, list) and c and c[0] == "symbol" and c[1] == '"%s"' % name:
            return c
    raise KeyError(name)

def _prop(sym, key):
    for c in sym:
        if isinstance(c, list) and c[0] == "property" and c[1] == '"%s"' % key:
            return c
    return None

def get_symbol(libid):
    """Return (lib_symbols entry, pins) with `extends` resolved."""
    libname, name = libid.split(":")
    sym = deepcopy(_find_sym(lib(libname), name))
    ext = [c for c in sym if isinstance(c, list) and c[0] == "extends"]
    if ext:
        parent = ext[0][1].strip('"')
        psym = deepcopy(_find_sym(lib(libname), parent))
        # child properties override parent's
        for c in sym:
            if isinstance(c, list) and c[0] == "property":
                pp = _prop(psym, c[1].strip('"'))
                if pp is not None:
                    psym[psym.index(pp)] = c
                else:
                    psym.append(c)
        for c in psym:
            if isinstance(c, list) and c[0] == "symbol":
                c[1] = '"' + c[1].strip('"').replace(parent, name, 1) + '"'
        sym = psym
    sym[1] = '"%s"' % libid
    pins = []
    for c in sym:
        if isinstance(c, list) and c[0] == "symbol":
            unit = int(c[1].strip('"').rsplit("_", 2)[1])
            for p in c:
                if isinstance(p, list) and p[0] == "pin":
                    at = [q for q in p if isinstance(q, list) and q[0] == "at"][0]
                    nm = [q for q in p if isinstance(q, list) and q[0] == "name"][0][1].strip('"')
                    num = [q for q in p if isinstance(q, list) and q[0] == "number"][0][1].strip('"')
                    pins.append(dict(unit=unit, name=nm, num=num, etype=p[1],
                                     x=float(at[1]), y=float(at[2]), ang=float(at[3])))
    return sym, pins

# ---------------------------------------------------------------- sheet
def U():
    return str(uuid.uuid4())

# --- Pre-reg <-> carrier board-to-board links: PCIe card-edge sockets + user riser PCBs.
# 2026-11-16 (user ruling): the Samtec SEAR-40 riser/interposer is not purchasable, so the
# three SEAF-40 sites become standard PCIe edge sockets; the riser is a user-made PCB with
# card-edge gold fingers at both ends plugging vertically into sockets on the two boards.
#   Conn1/J506 <-> J7705 = PCIe x16 (164 contacts: sides A1-A82 / B1-B82)
#   Conn2/J603 <-> J7703 = PCIe x4  (64 contacts:  sides A1-A32 / B1-B32)
#   Conn3/J604 <-> J7704 = PCIe x4  (same)
PCIE_PINS = {"x4": 32, "x16": 82}          # contact positions per side
PCIE_UNITS = {"x4": 2, "x16": 4}           # schematic units (each side split at 42 pins)
PCIE_FP = {"x4": "PCIe_x4_Amphenol_10165968", "x16": "PCIe_x16_Amphenol_10165968"}
PCIE_MPN = {"x4": "10165968-111T300LF", "x16": "10165968-113Y000LF"}   # Amphenol PCIe Gen6 vertical SMT card-edge

def pcie_conn1_map():
    """Conn1/J506 (+ pre-reg mate J7705) PCIe x16 pin -> net name.
    Side A (A1..A82) = carrier power: V12SOM bank, GND returns, V33_IF_IN + guard.
    Side B (B1..B82) = AP domain: the signal row (odd = signal, even = GND_AP, same order
    as the old SEAF row-A map), VAP_IO, and the GND_AP return field."""
    nets = {}
    row_b = [
        "XMOS_SPI_SCLK", "GND_AP", "XMOS_SPI_CS_N", "GND_AP",
        "XMOS_SPI_MOSI", "GND_AP", "XMOS_SPI_MISO", "GND_AP",
        "AP_I2S_BCLK", "GND_AP", "AP_I2S_LRCLK", "GND_AP",
        "AP_I2S_DATA", "GND_AP", "AP_IRQ_N", "GND_AP",
        "AP_RST_N", "GND_AP", "AP_SDA", "GND_AP",
        "AP_SCL", "GND_AP", "SOM_PG", "GND_AP",
        "VAP_IO", "GND_AP", "GND_AP", "GND_AP",   # B27 spare (was AP_I2S_DATA2, removed 2026-11-15)
        "AP_SPI_SCLK", "GND_AP", "AP_SPI_CS_N", "GND_AP",
        "AP_SPI_MOSI", "GND_AP", "AP_SPI_MISO", "GND_AP",
        "AP_SPI_IRQ_N", "GND_AP", "GND_AP", "GND_AP",
    ]
    for col, net in enumerate(row_b, start=1):
        nets["B%d" % col] = net
    for col in range(41, 45):
        nets["B%d" % col] = "GND_AP"
    for col in range(45, 49):
        nets["B%d" % col] = "VAP_IO"          # 4 contacts, AP-side supply (was 5 on SEAF)
    for col in range(49, 83):
        nets["B%d" % col] = "GND_AP"
    for col in range(1, 21):
        nets["A%d" % col] = "V12SOM"          # 20 contacts ~22 A at 1.1 A/finger vs ~15 A plan
    for col in range(21, 57):
        nets["A%d" % col] = "GND"             # V12SOM return + shield beside every pin
    for col in range(57, 61):
        nets["A%d" % col] = "V33_IF_IN"       # carrier-side LDO input - NOT the AP rail
    for col in range(61, 83):
        nets["A%d" % col] = "GND"
    assert len(nets) == 2 * PCIE_PINS["x16"]
    return nets

def pcie_conn23(*branches):
    """Conn2/J603 + Conn3/J604 PCIe x4 pin -> net name.
    Side B = shared rails P16A/N16A/V8P3 (6 pins each) + GND returns.
    Side A = the V4P3 branch rails (6 pins each, independent TPS7A4501 outputs - never tied)
    + GND; unused branch slots fill with GND."""
    nets = {}
    col = 1
    for rail in ("P16A", "N16A", "V8P3"):
        for _ in range(6):
            nets["B%d" % col] = rail
            col += 1
        for _ in range(4):
            nets["B%d" % col] = "GND"
            col += 1
    while col <= 32:
        nets["B%d" % col] = "GND"
        col += 1
    col = 1
    for rail in branches:
        for _ in range(6):
            nets["A%d" % col] = rail
            col += 1
        for _ in range(4):
            nets["A%d" % col] = "GND"
            col += 1
    while col <= 32:
        nets["A%d" % col] = "GND"
        col += 1
    return nets

FONT = "(effects (font (size 1.27 1.27)))"
STUB = 2.54

# Nets that are one-per-board: never get the _L/_R channel suffix.
# DUAL-MONO POL (user ruling 2026-10-12, bom 17(m3)): the POL rails are PER-CHANNEL - P15A / N15A / VEE15 /
# V_ROFF / V33FF / VE1 / P5A are absent here so they get _L / _R (V33CLK is a single stereo rail - shared).
# Shared = the pre-regulator inputs (P16A/N16A/V8P3 + the five independent V4P3 branches from the power
# tube - bom 17o: V4P3_LA/LB/LC exit Conn2/J603 north, V4P3_RA/RB exit Conn3/J604 south; the branch nets are
# NEVER tied together, they are separate TPS7A4501 outputs), digital/SoM rails, PG_ALL (wired-AND across
# all 16 monitor devices) and the REF5 ladder.
SHARED_NETS = {"GND", "V18", "V33D", "V33_IF_IN", "V12SOM", "V33RLY", "VAP_IO", "GND_AP", "REF5", "REF5F",
               "P16A", "N16A", "V8P3", "V4P3_LA", "V4P3_LB", "V4P3_LC", "V4P3_RA", "V4P3_RB",
               "V33CLK", "PG_ALL"}

def chan_ref(r, ch):
    """Reference designator for channel `ch`.  L keeps the deck-era numbering; R is offset so the two channels
    never collide: cells 1xxx -> 2xxx, refs 9xx -> 7xx, tail quads Q3xx -> Q4xx, core/IV 1..59 -> 61..119."""
    if ch != "R":
        return r
    m = re.fullmatch(r"([A-Z]+)(\d+)", r)
    if not m:
        return r
    n = int(m.group(2))
    n = n + 1000 if n >= 1000 else n - 200 if n >= 900 else n + 100 if n >= 300 else n + 60
    return "%s%d" % (m.group(1), n)

def snap(v):
    return round(v / 1.27) * 1.27

class Sheet:
    def __init__(self, fname, title, paper="A3"):
        self.fname, self.title, self.paper = fname, title, paper
        self.uuid = U()
        self.libsyms = {}
        self.items = []
        self.refmap = {}
        self.pins_used = set()
        self.chan = None
        self.onboard = "yes"   # "no" on the prereg sheet: separate Tub-1 PCB, excluded from this board's netlist

    def xref(self, r):
        return chan_ref(r, self.chan) if self.chan else r

    # --- primitives
    def wire(self, x1, y1, x2, y2):
        self.items.append('(wire (pts (xy %.3f %.3f) (xy %.3f %.3f)) (stroke (width 0) (type default)) (uuid "%s"))'
                          % (x1, y1, x2, y2, U()))

    def text(self, s, x, y, size=1.27):
        self.items.append('(text "%s" (exclude_from_sim no) (at %.3f %.3f 0) (effects (font (size %.2f %.2f)) (justify left bottom)) (uuid "%s"))'
                          % (s.replace('"', "'").replace("\n", "\\n"), x, y, size, size, U()))

    def label(self, name, x, y, ang, kind):
        just = {0: "left", 90: "left", 180: "right", 270: "right"}[ang]
        if kind == "L":
            self.items.append('(label "%s" (at %.3f %.3f %d) (fields_autoplaced yes) (effects (font (size 1.27 1.27)) (justify %s bottom)) (uuid "%s"))'
                              % (name, x, y, ang, just, U()))
        elif kind == "G":
            if self.chan and name.upper() not in SHARED_NETS:
                name = "%s_%s" % (name, self.chan)
            self.items.append('(global_label "%s" (shape passive) (at %.3f %.3f %d) (fields_autoplaced yes) (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s") '
                              '(property "Intersheetrefs" "${INTERSHEET_REFS}" (at %.3f %.3f 0) (hide yes) (effects (font (size 1.27 1.27)) (justify %s))))'
                              % (name, x, y, ang, just, U(), x, y, just))
        elif kind == "H":
            self.items.append('(hierarchical_label "%s" (shape passive) (at %.3f %.3f %d) (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s"))'
                              % (name, x, y, ang, just, U()))

    def power(self, libid, value, x, y, ref):
        x, y = snap(x), snap(y)
        sym, pins = get_symbol(libid)
        self.libsyms[libid] = sym
        refs = ["%s%04d" % (ref, self.npwr()) for _ in self.inst_paths]
        self.items.append(
            '(symbol (lib_id "%s") (at %.3f %.3f 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "%s") '
            '(property "Reference" "%s" (at %.3f %.3f 0) (hide yes) %s) '
            '(property "Value" "%s" (at %.3f %.3f 0) %s) '
            '(property "Footprint" "" (at %.3f %.3f 0) (hide yes) %s) '
            '(property "Datasheet" "" (at %.3f %.3f 0) (hide yes) %s) '
            '(property "Description" "" (at %.3f %.3f 0) (hide yes) %s) '
            '(pin "1" (uuid "%s")) (instances (project "%s" %s)))'
            % (libid, x, y, U(), refs[0], x, y + 3, FONT, value, x, y + 5, FONT, x, y, FONT, x, y, FONT, x, y, FONT,
               U(), PROJECT, " ".join('(path "%s" (reference "%s") (unit 1))' % (p, r)
                                       for p, r in zip(self.inst_paths, refs))))

    # --- component with per-pin nets
    def place(self, libid, ref, value, x, y, nets, unit=1, deckname=None, footprint="", descr="",
              mpn="", pinmap=None, dnp=False, allow_unmapped=False, in_bom=True):
        """nets: {pin_name: (kind, netname)}; kind L/G/H/GND/NC.  ref (and unit)
        may be lists of per-instance values (one per self.inst_paths entry).
        pinmap: {deck pin letter: package pin number} recorded in refmap so
        kicad_xcheck can match real-package pin numbers to the deck C/B/E."""
        mpn = vishay_mpn(mpn)
        x, y = snap(x), snap(y)
        sym, pins = get_symbol(libid)
        self.libsyms[libid] = sym
        refs = ref if isinstance(ref, list) else [ref] * len(self.inst_paths)
        refs = [self.xref(r) for r in refs]
        units = unit if isinstance(unit, list) else [unit] * len(self.inst_paths)
        unit = units[0]
        inst = " ".join('(path "%s" (reference "%s") (unit %d))' % (p, r, u)
                        for p, r, u in zip(self.inst_paths, refs, units))
        if libid.startswith("bfdac:"):
            pin_instances = [p for p in pins if p["unit"] in (0, unit)]
        else:
            pin_instances = pins
        pinuu = " ".join('(pin "%s" (uuid "%s"))' % (p["num"], U()) for p in pin_instances)
        self.items.append(
            '(symbol (lib_id "%s") (at %.3f %.3f 0) (unit %d) (exclude_from_sim no) (in_bom %s) (on_board %s) (dnp %s) (uuid "%s") '
            '(property "Reference" "%s" (at %.3f %.3f 0) (effects (font (size 1.27 1.27)) (justify left))) '
            '(property "Value" "%s" (at %.3f %.3f 0) (effects (font (size 1.27 1.27)) (justify left))) '
            '(property "Footprint" "%s" (at %.3f %.3f 0) (hide yes) %s) '
            '(property "Datasheet" "" (at %.3f %.3f 0) (hide yes) %s) '
            '(property "Description" "%s" (at %.3f %.3f 0) (hide yes) %s) '
            '(property "MPN" "%s" (at %.3f %.3f 0) (hide yes) %s) '
            '%s (instances (project "%s" %s)))'
            % (libid, x, y, unit, "yes" if in_bom else "no", self.onboard, "yes" if dnp else "no", U(), refs[0], x + 3.0, y - 1.3, value, x + 3.0, y + 1.3,
               footprint, x, y, FONT, x, y, FONT, descr, x, y, FONT, mpn, x, y, FONT, pinuu, PROJECT, inst))
        pinnets = {}
        for p in pins:
            if p["unit"] not in (0, unit):
                continue
            px, py = x + p["x"], y - p["y"]
            key = p["name"] if p["name"] in nets else p["num"]
            if key not in nets:
                if allow_unmapped or p.get("etype") == "no_connect":
                    self.items.append('(no_connect (at %.3f %.3f) (uuid "%s"))' % (px, py, U()))
                    continue
                raise KeyError("%s pin %s/%s has no net" % (libid, p["name"], p["num"]))
            kind, net = nets[key]
            if kind == "NC":
                self.items.append('(no_connect (at %.3f %.3f) (uuid "%s"))' % (px, py, U()))
                continue
            dx, dy = {0: (-1, 0), 90: (0, 1), 180: (1, 0), 270: (0, -1)}[int(p["ang"]) % 360]
            ex, ey = px + dx * STUB, py + dy * STUB
            self.wire(px, py, ex, ey)
            lab_ang = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[(dx, dy)]
            if kind == "GND":
                if (dx, dy) == (0, 1):
                    self.power("power:GND", "GND", ex, ey, "#PWR"); net = "GND"
                else:
                    self.label("GND", ex, ey, lab_ang, "G"); net = "GND"
            else:
                self.label(net, ex, ey, lab_ang, kind)
            pinnets[p["num"]] = net
        if deckname:
            if pinmap:
                # deck letter -> net, plus the letter -> package pin number map
                # (a list = one map per instance, e.g. units of a shared quad)
                pm0 = pinmap[0] if isinstance(pinmap, list) else pinmap
                self.refmap[deckname] = dict(refs=refs, pins={k: pinnets[v] for k, v in pm0.items()},
                                             pinmap=pinmap)
            else:
                self.refmap[deckname] = dict(refs=refs, pins=pinnets)
        return pinnets

    _npwr = 0
    def npwr(self):
        Sheet._npwr += 1
        return Sheet._npwr

    def subsheet(self, name, fname, x, y, w, h, pins, sheet_uuid, page, on_board="yes"):
        """pins: [(name, side 'L'/'R', row, netkind, netname)]"""
        x, y, w, h = snap(x), snap(y), snap(w), snap(h)
        pl = []
        for nm, side, row, kind, net in pins:
            py = y + 2.54 * (row + 1)
            if side == "L":
                px, ang, ex = x, 180, x - STUB
                lab_ang = 180
            else:
                px, ang, ex = x + w, 0, x + w + STUB
                lab_ang = 0
            pl.append('(pin "%s" passive (at %.3f %.3f %d) (uuid "%s") (effects (font (size 1.27 1.27)) (justify %s)))'
                      % (nm, px, py, ang, U(), "right" if side == "L" else "left"))
            self.wire(px, py, ex, py)
            self.label(net, ex, py, lab_ang, kind)
        self.items.append(
            '(sheet (at %.3f %.3f) (size %.3f %.3f) (exclude_from_sim no) (in_bom yes) (on_board %s) (dnp no) (fields_autoplaced yes) '
            '(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) (uuid "%s") '
            '(property "Sheetname" "%s" (at %.3f %.3f 0) (effects (font (size 1.27 1.27)) (justify left bottom))) '
            '(property "Sheetfile" "%s" (at %.3f %.3f 0) (hide yes) (effects (font (size 1.27 1.27)) (justify left top))) '
            '%s (instances (project "%s" (path "%s" (page "%s")))))'
            % (x, y, w, h, on_board, sheet_uuid, name, x, y - 0.6, fname, x, y + h + 0.6, " ".join(pl), PROJECT, self.inst_path, page))

    def write(self, root=False):
        hdr = ['(kicad_sch (version %s) (generator "eeschema") (generator_version "9.0") (uuid "%s") (paper "%s")'
               % (VERSION, self.uuid, self.paper),
               '(title_block (title "%s") (date "%s") (rev "A1") (company "BFDAC") (comment 1 "Rev B dual-stage plant; generated by utils/gen_kicad.py"))'
               % (self.title, datetime.date.today().isoformat())]
        libs = "(lib_symbols\n" + "\n".join(dump(s, 1) for s in self.libsyms.values()) + "\n)"
        body = "\n".join(self.items)
        tail = ['(sheet_instances (path "/" (page "1")))' if root else "",
                "(embedded_fonts no)", ")"]
        with open(os.path.join(OUT, self.fname), "w", encoding="utf-8") as f:
            f.write("\n".join(hdr + [libs, body] + tail))

# ---------------------------------------------------------------- netlists
def val(v, params):
    v = v.strip()
    m = re.fullmatch(r"\{(\w+)\}", v)
    if m:
        v = params[m.group(1)]
    try:
        x = float(v)
        if x >= 1000: return "%gk" % (x / 1e3)
        if x < 1e-3: return ("%gn" % (x * 1e9)) if x >= 1e-9 else "%gp" % (x * 1e12)
        return "%g" % x
    except ValueError:
        return v

# ---------------------------------------------------------------- parts (CELL sheet pass, 2026-09-28)
FP = dict(R0402="Resistor_SMD:R_0402_1005Metric", R0603="Resistor_SMD:R_0603_1608Metric",
          C0402="Capacitor_SMD:C_0402_1005Metric", L0603="Inductor_SMD:L_0603_1608Metric",
          L0805="Inductor_SMD:L_0805_2012Metric", SQ2929="bfdac:Coilcraft_2929SQ-501_14x7.5mm",
          SOT23_6="Package_TO_SOT_SMD:SOT-23-6", SOT23_5="Package_TO_SOT_SMD:SOT-23-5", SOT363="Package_TO_SOT_SMD:SOT-363_SC-70-6",
          VSSOP8="Package_SO:VSSOP-8_2.3x2mm_P0.5mm",
          DQE8="bfdac:TI_DQE_X2SON-8_1.4x1.0mm_P0.35mm",
          OPA_DRG8="bfdac:TI_OPA1612_DRG_WSON-8_3x3mm_P0.5mm_EP1.2x2.0mm",
          BUF_DDA8="bfdac:TI_BUF634A_DDA_HSOIC-8_P1.27mm_EP2.95x4.9mm",
          SOIC14="Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
          SC59="Package_TO_SOT_SMD:SC-59", C0603="Capacitor_SMD:C_0603_1608Metric", C0805="Capacitor_SMD:C_0805_2012Metric",
          R2010="Resistor_SMD:R_2010_5025Metric", CP63="Capacitor_THT:CP_Radial_D6.3mm_P2.50mm",
          CP8="Capacitor_THT:CP_Radial_D8.0mm_P3.50mm", R1206="Resistor_SMD:R_1206_3216Metric", R0805="Resistor_SMD:R_0805_2012Metric",
          R2512="Resistor_SMD:R_2512_6332Metric", C1206="Capacitor_SMD:C_1206_3216Metric",
          SOIC8="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", SOIC8W="Package_SO:SOIC-8_5.3x5.3mm_P1.27mm",
          RPWR="Resistor_THT:R_Axial_Power_L25.0mm_W6.4mm_P30.48mm",
          SOIC4="Package_SO:SOIC-4_4.55x3.7mm_P2.54mm",
          SOP4V="Package_SO:SOP-4_3.8x4.1mm_P2.54mm",
          FUSER="Fuse:Fuse_Littelfuse_372_D8.50mm",
          TSSOP16="Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
          WQFN32="Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm",
          MSOP12EP="Package_SO:MSOP-12-1EP_3x4.039mm_P0.65mm_EP1.651x2.845mm_ThermalVias",
          MSOP10="Package_SO:MSOP-10_3x3mm_P0.5mm",
          SOT223="Package_TO_SOT_SMD:SOT-223", SOD123="Diode_SMD:D_SOD-123",
          RARR0612="Resistor_SMD:R_Array_Convex_4x0612", LCC8="Package_LCC:Analog_LCC-8_5x5mm_P1.27mm",
          CP5="Capacitor_THT:CP_Radial_D5.0mm_P2.50mm", FILM5="Capacitor_THT:C_Rect_L7.2mm_W7.2mm_P5.00mm_FKS2_FKP2_MKS2_MKP2",
          FILM5S="Capacitor_THT:C_Rect_L7.2mm_W2.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2", FILMR82="Capacitor_THT:C_Rect_L7.2mm_W5.0mm_P5.00mm",
          CCHD957="bfdac:Crystek_CCHD-957", TPBGA24="bfdac:Micron_T-PBGA-24_6x8mm_Layout5x5_P1.0mm",
          MACBGA24="bfdac:Macronix_MX66UM_CSPBGA-24_6x8mm_5x5_P1.0mm",
          ADI_WSOIC16="bfdac:ADI_21-0042B_16_WSOIC", ADI_LFCSP10="bfdac:ADI_CP-10-9_LFCSP-10",
          TI_RGY24="bfdac:TI_RGY_VQFN-24_3.5x5.5mm_P0.5mm_EP",
          SOIC16W="Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm", SOIC16="Package_SO:SOIC-16_3.9x9.9mm_P1.27mm", WSON6="Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",
          TI_DSE6="Package_SON:WSON-6_1.5x1.5mm_P0.5mm",
          TI_RGC64="Package_DFN_QFN:Texas_RGC0064B_VQFN-64-1EP_9x9mm_P0.5mm_EP4.25x4.25mm",
          HDR1x3="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
          HDR1x4="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
          SOT23="Package_TO_SOT_SMD:SOT-23", LED0603="LED_SMD:LED_0603_1608Metric", C1210="Capacitor_SMD:C_1210_3225Metric",
          CPOLY8="Capacitor_SMD:CP_Elec_8x10.5", CPOLY_MW="Capacitor_SMD:CP_Elec_10x10.5", CPOLY_EB="Capacitor_SMD:CP_Elec_6.3x5.7", CPOLY_KE="Capacitor_SMD:CP_Elec_8x6.7", HDR2x10="Connector_PinHeader_2.54mm:PinHeader_2x10_P2.54mm_Vertical",
          HDR2x7_2MM="bfdac:Molex_87832-1420_2x07_P2.00mm_Vertical_SMD",
          MINIFIT4="Connector_Molex:Molex_Mini-Fit_Jr_5566-04A2_2x02_P4.20mm_Vertical",
          MINIFIT6="Connector_Molex:Molex_Mini-Fit_Jr_5566-06A2_2x03_P4.20mm_Vertical",
          MINIFIT8="Connector_Molex:Molex_Mini-Fit_Jr_5566-08A2_2x04_P4.20mm_Vertical",
          MINIFIT24="Connector_Molex:Molex_Mini-Fit_Jr_5566-24A2_2x12_P4.20mm_Vertical",
          PCIEX16="bfdac:" + PCIE_FP["x16"],
          PCIEX4="bfdac:" + PCIE_FP["x4"],
          TO263_5="Package_TO_SOT_SMD:TO-263-5_TabPin3",
          TO220AC="Package_TO_SOT_THT:TO-220-2_Vertical",
          TO220_3="Package_TO_SOT_THT:TO-220-3_Vertical",
          CP18="Capacitor_THT:CP_Radial_D18.0mm_P7.50mm",
          CP30SI="Capacitor_THT:CP_Radial_D30.0mm_P10.00mm_SnapIn",
          
          G6K2FY="Relay_SMD:Relay_DPDT_Omron_G6K-2F-Y",
          MOV14="bfdac:Varistor_Disc_D14.0mm_P7.5mm", ISO5="bfdac:Varistor_IsoM5_D14_P10.0mm",
          CMC4="bfdac:Common_Mode_Choke_Schaffner_RN222",
          XFMR2="bfdac:XFMR_Rcore_TP4S_TBD", XFMR4="bfdac:XFMR_Rcore_TP8S_TBD",
          MIN3="Connector_Phoenix_MSTB:PhoenixContact_MSTBV_2,5_3-GF-5,08_1x03_P5.08mm_Vertical_ThreadedFlange_MountHole",
          MIN3H="Connector_Phoenix_MSTB:PhoenixContact_MSTB_2,5_3-GF-5,08_1x03_P5.08mm_Horizontal_ThreadedFlange_MountHole",
          MIN4="Connector_Phoenix_MSTB:PhoenixContact_MSTBV_2,5_4-GF-5,08_1x04_P5.08mm_Vertical_ThreadedFlange_MountHole",
          MIN4H="Connector_Phoenix_MSTB:PhoenixContact_MSTB_2,5_4-GF-5,08_1x04_P5.08mm_Horizontal_ThreadedFlange_MountHole",
          MIN5="Connector_Phoenix_MSTB:PhoenixContact_MSTBV_2,5_5-GF-5,08_1x05_P5.08mm_Vertical_ThreadedFlange_MountHole",
          MIN5H="Connector_Phoenix_MSTB:PhoenixContact_MSTB_2,5_5-GF-5,08_1x05_P5.08mm_Horizontal_ThreadedFlange_MountHole",
          G5LE="Relay_THT:Relay_SPDT_Omron-G5LE-1", G2RL="Relay_THT:Relay_DPDT_Omron_G2RL-2",
          X2CAP="Capacitor_THT:C_Rect_L18.0mm_W5.0mm_P15.00mm_FKS3_FKP3", Y2CAP="Capacitor_THT:C_Rect_L13.0mm_W4.0mm_P10.00mm_FKS3_FKP3_MKS4",
          RAXPWR="Resistor_THT:R_Axial_Power_L25.0mm_W9.0mm_P30.48mm",
          XU316="bfdac:XMOS_QF60_7x7_P0.4", SSOP28="Package_SO:SSOP-28_5.3x10.2mm_P0.65mm",
          XTAL3225="bfdac:Epson_TSX-3225_09Z-AC3",
          HDR1x8="Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical",
          HDR2x10_127="Connector_PinHeader_1.27mm:PinHeader_2x10_P1.27mm_Vertical_SMD",
          SODIMM200="bfdac:TE_1612618-4_SODIMM-200_9.2H",
          SMA="Diode_SMD:D_SMA", SOD323="Diode_SMD:D_SOD-323", CP16="Capacitor_THT:CP_Radial_D16.0mm_P7.50mm",
          SMB="Diode_SMD:D_SMB",
          USBC="Connector_USB:USB_C_Receptacle_GCT_USB4085",
          SOT583_8="Package_TO_SOT_SMD:SOT-583-8",
          DQA10="bfdac:TI_DQA0010A_USON-10",
          TI_RGY20="Package_DFN_QFN:Texas_RGY_R-PVQFN-N20_EP2.05x3.05mm",
          SOT563="Package_TO_SOT_SMD:SOT-563",
          ARJM11="bfdac:Abracon_ARJM11C7-502",
          LXAL4020="Inductor_SMD:L_Coilcraft_XAL4020-XXX",
          DDA8EP="Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.71x3.4mm_ThermalVias",
          LSRR1260="Inductor_SMD:L_Bourns_SRR1260",
          CP10="Capacitor_THT:CP_Radial_D10.0mm_P5.00mm")
def _ohms(s):
    """'59.0' / '4.99k' / '1M' -> ohms (Value-field notation used on the refs sheet)."""
    s = s.strip().lower()
    mult = 1e6 if s.endswith("m") else 1e3 if s.endswith("k") else 1.0
    return float(s.rstrip("mk")) * mult

def precision_r(value, code):
    """0603 precision position (bom 'RG1608P 0.1 %' class) -> best tolerance available per value (user ruling 2026-10-08
    23:44, Susumu vs Vishay): Susumu RG1608N-W 0.05 % / 10 ppm for 47 R..274k (datasheet range of the W grade),
    Vishay TNPW0603 B 0.1 % / 25 ppm below 47 R (Susumu only offers 0.1 % / 50 ppm there), Susumu RG1608P-B
    TE RP73/RN73 0.1 % above 274k (442k/475k/499k only).  `code` = 4-char value code (same format for both vendors: 10R0, 1000, 4991)."""
    r = _ohms(value)
    if r < 47:
        return "TNPW0603%sBEEA" % code, "Vishay TNPW e3 0.1 % 25 ppm (Susumu W grade starts at 47 R)"
    if r <= 274e3:
        return "RG1608N-%s-W-T1" % code, "Susumu RG1608N 0.05 % 10 ppm"
    # RG1608 W/B grade ends at 274k (475k is the RG2012 limit); no 0.05 % part exists at these values (user 2026-11-30)
    te = {332e3: ("RP73D1J332KBTDF", "TE RP73 0.1 % 15 ppm 0.1 W"),
          442e3: ("RP73D1J442KBTDF", "TE RP73 0.1 % 15 ppm 0.1 W"),
          475e3: ("RN73C1J475KBTD", "TE RN73 0.1 % 1/16 W"),
          499e3: ("RN73C1J499KBTD", "TE RN73 0.1 % 1/16 W")}
    return te[r]

# PACKAGE POLICY (user 2026-10-08 23:51): 0603 is the default; 0402 ONLY out of necessity.  The only 0402 positions are the
# per-cell parts below (128 cells x 7 passives: array area + the FF-pin decoupling / base-stopper loop length).  Revisit
# once the cell layout is drawn - if the pitch is set by the SOIC-14 / DQE X2SON-8 anyway, rs/rp can grow to 0603 for free.
CELL_PARTS = {   # key: (value, footprint, MPN, description) -- RESCCELL pivot 2026-12-14:
    # 2x D-FF per cell (FF2 D via inverter, ~30 ps p/m leg matching), sel -> FF1.D, sel -> INV -> FF2.D;
    # Q_p -> R -> cas_p, Q_m -> R -> cas_m. THAT300/DMMT5551/Si1553CDL/base network all struck.
    "ff8":  ("SN74LVC374A", FP["TI_RGY20"], "SN74LVC374ARGYR", "octal D-FF, 4 cells/pkg (cell n: FFs 2j+1/2j+2, j=(n-1)%4), VQFN-20 RGY (same family as the old AXC8T245 RHL); OE->GND, VCC = pkg ferrite island on CORE; pin map = standard '374 20-pin (VERIFY vs TI datasheet Figure)"),
    "inv2": ("SN74LVC2G04", FP["SOT563"], "SN74LVC2G04DRLR", "dual inverter, 2 cells/pkg (inverts sel -> FF2.D); SOT-563 DRL placed at the 374A D-pin edge; VCC = V33FF_x (2026-12-15: moved off host FF pkg island - sel-correlated switching must not ride V_REF_DAC); pin map = standard LVC2G04 (VERIFY)"),
    "rcell": ("2.2k", FP["R0805"], "ERA-6APB222V", "cell resistor, Panasonic ERA-6A 0.1 % 15 ppm 0805 0.125 W (user ruling 2026-12-16: all 2.2k standardized on this part incl R_ld; 15 ppm meets the rescell-validated TCR budget - the prior RG1608P-B was actually 25 ppm per Susumu decode; 0805 chosen so RG2012L 0.01 %/2 ppm or metal foil is a drop-in upgrade post-bring-up)"),
    "fb":   ("600R@100MHz", FP["L0603"], "BLM18PG601SN1D", "per-PACKAGE V_REF_DAC->VCC_FF ferrite island: 1 per 374A pkg feeding the pkg + its 2x 2G04 (bom: 16/ch)"),
    "cff":  ("100n", FP["C0603"], "GRM188R71C104KA01D", "per-PACKAGE decoupling at the FF/INV VCC island (0603: array pitch now set by RGY-20, no 0402 necessity)"),
}
CORE_PARTS = {  # CORE sheet pass 2026-09-28 (bom 3)
    "nmos": ("Si1553CDL", FP["SOT363"], "Si1553CDL-T1-GE3", "Vishay complementary pair (SC-70-6, same pinout as the obsolete Si1555DL; user 2026-11-30), N half used; P half (unit B) tied to GND"),
    "rg":   ("100", FP["R0603"], "TNPW0603100RFEEA", "cascode gate stopper Rg5/Rg6, thin film 1 % (bom 3)"),
    "qr":   ("2SA1036K", FP["SC59"], "2SA1036KT146Q", "replica-ff PNP V-I (bom 3 QR)"),
    "re":   ("35.7", FP["R0603"], "TNPW060335R7BEEA", "replica emitter degeneration; deck 35.3 -> E96 35.7 (+1.1 %). Vishay TNPW0603 0.1 % 25 ppm: the Susumu W (0.05 %) grade starts at 47 R so RG1608N-35R7-W does not exist  ** OPTION: 2 x 71.5 R RG1608N-71R5-W in parallel = 35.75 keeps 0.05 % **"),
    "rsh":  ("156", FP["R0603"], "RG1608N-1560-W-T1", "replica node shunt Rsh, deck 156.25 -> 156 E96 (bom 3), Susumu RG1608N 0.05 % 10 ppm (was 0.1 %)"),
    "csh":  ("50p", FP["C0603"], "GRM1885C1H500JA01D", "replica node C, C0G 50 V 5 %"),
    "rpad": ("1.13k", FP["R1206"], "RQ73C2B1K13BTD", "padding source resistor: 4 x 1.13k in parallel = 282.5 (deck 286; PADB servo sets the 50 mA), 12.5 mA / 0.18 W each = 36 % of the TE RQ73 1206 0.5 W rating; precision thin film 0.1 % 10 ppm (RULED user 2026-10-09, DigiKey-verified 0.5 W) - thin film required for excess noise at 14 V DC"),
    "cpadb": ("100u", FP["CPOLY_KE"], "A768KE107M1VLAS036", "padb bypass, KEMET A768 aluminium polymer 100 uF 35 V 20 % 36 mR, 8x6.7 SMD - one MPN for all 20 x 100 uF (user 2026-11-29)"),
    "cbus": ("47n", FP["C1206"], "GCM31M5C1H473FA16L", "bus capacitor, Murata GCM 47 nF 1 % C0G 50 V 1206 AEC-Q200 (bom 3 C_bus; GRM3195C1H473JA01D suffix invalid, user 2026-11-30)"),
    "rbleed": ("910", FP["R0603"], "TNPW0603910RFEEA", "bus bleed 1.9 mA, thin film 1 %"),
    "rbias": ("100", FP["R0603"], "TNPW0603100RFEEA", "q4_base feed from 1.25 V ref (bom 2 Rb)"),
    "cq4":  ("220u", FP["CPOLY_MW"], "A786MW227M1HLAS011", "q4_base bypass (bom 2 C_q4; was UKL1C221MPD, EOL) - 1.25 V = 2.5 % of rating so leakage x 100 R is negligible; KEMET A786 hybrid polymer 220 uF 50 V 20 % 11 mR, 10 x 16.5 mm SMD can (MW, land 10.3 x 10.3 = KiCad 10x10.5 pads; mind the 16.5 mm height) - one MPN for C6/C66/C801/C802/C7820/C7823/C7835/C7838 (user 2026-11-30)"),
}
FPGA_PARTS = {  # FPGA interface + clock tree sheet, 2026-09-28 (bom 1.1 / 1.3)
    "j":     ("ADM6-60", "bfdac:Samtec_ADM6-60-01.5-L-4-2-A", "ADM6-60-01.5-L-4-2-A-TR", "Samtec AcceleRate HD 4x60 0.635 mm terminal for the Alinx ACKU15S module; footprint from the Samtec print Rev A (datasheets/samtec_adm6_footprint.pdf)"),
    "xo":    ("49.152 MHz", FP["CCHD957"], "CCHD-957-25-49.152", "Crystek CCHD-957 XO, 48k family (2nd source NDK NZ2520SDA 49.152); pinout + footprint verified Rev N 2026-10-08  ** was: REVIEW pinout **"),
    "xo2":   ("45.1584 MHz", FP["CCHD957"], "CCHD-957-25-45.1584", "Crystek CCHD-957 XO, 44.1k family; pinout + footprint verified Rev N 2026-10-08"),
    "inv":   ("SN74LVC1G04", FP["SOT23_5"], "SN74LVC1G04DBVR", "clk_sel inverter: Y301 E/D = !clk_sel, Y302 E/D = clk_sel (mux at the XO enables, bom item 15 option 2)"),
    "buf":   ("SN74LVC1G125", FP["SOT23_5"], "SN74LVC1G125DBVR", "FPGA mclk copy off the XO net (jitter irrelevant: FF retimes); 3.3 -> 1.8 V divider into B94_L6_P (J4-B4 / F11, mclk_p) as LVCMOS18"),
    "fan":   ("LMK1C1108", FP["TSSOP16"], "LMK1C1108PWR", "1:8 LVCMOS fanout; U302 root -> U304..U311 leaves -> 64 FF clocks (bom 1.1)"),
    "rser":  ("33", FP["R0603"], "CRCW060333R0FKEA", "series termination at every clock driver pin (bom 1.1 R3xx)"),
    "rdivs": ("100", FP["R0603"], "CRCW0603100RFKEA", "mclk divider series (3.3 V x 120/220 = 1.8 V, ~55 R source)"),
    "rdivp": ("120", FP["R0603"], "CRCW0603120RFKEA", "mclk divider shunt"),
    "rpu":   ("10k", FP["R0603"], "CRCW060310K0FKEA", "logic pull-up / pull-down (1G, clk_sel default low = Y301 48k family)"),
    "cdec":  ("100n", FP["C0603"], "GRM188R71C104KA01D", "clock-buffer supply decoupling, one per VDD/Vcco pin"),
    "cbulk": ("10u", FP["C0805"], "GRM21BR61A106KE19L", "clock rail bulk, X5R 10 V"),
    "flash": ("MX66UM2G45G", FP["MACBGA24"], "MX66UM2G45GXRI00", "Macronix 2 Gb 1.8 V serial NOR coefficient store (x1 SPI / x8 OPI); 4 devices, 4 CS = 8 Gb nominal; x1 FAST READ4B 0Ch at 100 MHz with 8 dummy clocks; same 24-ball land pattern and command family as the 1-Gb MX66UM1G45GXDI00; exact Macronix pin map wired per datasheet"),
    "rpu18": ("10k", FP["R0603"], "CRCW060310K0FKEA", "flash CS# pull-up to V18 (deselected while the FPGA configures)"),
    "cdec18": ("100n", FP["C0603"], "GRM188R71C104KA01D", "Macronix VCC or VCCQ decoupling, one per supply-pin group (two per device)"),
    "iso6760": ("ISO6760", FP["SOIC16W"], "ISO6760FDWR", "6/0 digital isolator ~50 Mbps, SOIC-16W DW, F variant = fail-safe LOW outputs; 11 per channel (64 sel + UNMUTE_EN + spare): VDD1/GND1 on the GND_FPGA island + V18 (SoM), VDD2/GND2 on analog GND + V33FF_x (rescell moat, ruled 2026-12-14 - replaces 16 x SN74AXC8T245; translates 1.8 V <-> 3.3 V natively); pin map VERIFY vs TI datasheet"),
    "cxa":    ("100n", FP["C0603"], "GRM188R71C104KA01D", "ISO6760 VDD1 decoupling to GND_FPGA, one per device"),
    "cxb":    ("100n", FP["C0603"], "GRM188R71C104KA01D", "ISO6760 VDD2 decoupling to analog GND, one per device"),
    "fbx":    ("120R@100MHz", FP["L0603"], "BLM18PG121SN1D", "per-octal V33FF island bead (bom 1.2 U440-U455 rule; value from the item-11 SSN deck, same part as the per-FF bead until then)"),
}
SOM_PARTS = {  # SoM carrier sheet: J3 power/config connector, 12 V feed, JTAG, boot straps
    "j":      ("ADM6-60", "bfdac:Samtec_ADM6-60-01.5-L-4-2-A", "ADM6-60-01.5-L-4-2-A-TR", "Samtec AcceleRate HD 4x60 0.635 mm terminal, 1.5 mm lead style, alignment pins; mates ADF6-60-03.5 on the SoM (5 mm stack); footprint from the Samtec print Rev A (datasheets/samtec_adm6_footprint.pdf)"),
    "jpwr":   ("12V IN", FP["MINIFIT6"], "39-28-1063", "Molex Mini-Fit Jr 6-way vertical header: SoM +12 V feed from the 12 V switcher (3 x 12 V + 3 x GND, 9 A/contact class; SoM planning figure 15 A at 12 V, user 2026-10-10 - 2x2 was at its limit). V12SOM is SoM-only: nothing else on this board uses 12 V  ** VERIFY MPN / mating housing 39-01-2060 **"),
    "cpoly":  ("220u", FP["CPOLY_MW"], "A786MW227M1HLAS011", "SoM 12 V bulk at the connectors (was 25SVPF220M, no listing); KEMET A786 hybrid polymer 220 uF 50 V 20 % 11 mR, 10 x 16.5 mm SMD can (MW, land 10.3 x 10.3 = KiCad 10x10.5 pads; mind the 16.5 mm height) - one MPN for C6/C66/C801/C802/C7820/C7823/C7835/C7838 (user 2026-11-30)"),
    "c10u25": ("10u", FP["C1206"], "GRM31CR71E106KA12L", "SoM 12 V ceramic, X7R 25 V"),
    "jtag":   ("JTAG", FP["HDR2x7_2MM"], "87832-5622", "Molex Milli-Grid 87832 2x7 2.00 mm shrouded keyed header, vertical SMT with PCB pegs, pick-and-place cap, tape and reel (same header as 87832-1420; machine assembly, user 2026-11-30) (SMD per user 2026-11-30: no THT unless unavoidable); land pattern per Molex SD-87832-0001 sheet 8; Xilinx 14-pin JTAG cable pinout (1/3/5/7/9/11/13 GND, 2 VREF, 4 TMS, 6 TCK, 8 TDO, 10 TDI); the only FPGA JTAG access - the SoM has no JTAG header (user 2026-11-30); J-Link via SEGGER Xilinx Adapter"),
    "rstrap": ("4.7k", FP["R0603"], "CRCW06034K70FKEA", "BOOT_M[2:0] mode strap, DNP by default - the SoM straps its own boot mode; populate only if the ACKU15S manual says the carrier must  ** VERIFY **"),
}
CTRL_PARTS = {  # control-plane sheet 2026-10-07 (bom 20 / 21): AP isolation barrier, temp sensors, LEDs
    "isoC":   ("MAX22445C", FP["ADI_WSOIC16"], "MAX22445CAWE+", "3/1 digital isolator, default-HIGH outputs: U501 XMOS SPI (SCLK/CS_N/MOSI XMOS->FPGA, MISO back) - CS_N reads deselected while the AP side is unpowered. Side A = AP (VAP_IO), side B = FPGA (V18, 1.71 V capable) (bom 21, ruled 2026-10-09)"),
    "isoF":   ("MAX22445F", FP["ADI_WSOIC16"], "MAX22445FAWE+", "3/1 digital isolator, default-LOW outputs: U502 I2S, sides swapped for FPGA-as-master - side A = FPGA (V18): BCLK/LRCLK/FPGA_IRQ_N -> AP; side B = AP (VAP_IO): SDATA -> FPGA. SDATA = silence with the AP off (bom 21, ruled 2026-10-09)"),
    "isoC2":  ("MAX22445C", FP["ADI_WSOIC16"], "MAX22445CAWE+", "3/1 digital isolator, default-HIGH outputs: U509 host-AP SPI (SCLK/CS_N/MOSI AP->FPGA, MISO back) - second FPGA SPI slave port (2026-11-14 dual-SPI: AP has direct register access; CS_N deselected with AP off). Side A = AP (VAP_IO), side B = FPGA (V18)"),
    "isoF2":  ("MAX22445F", FP["ADI_WSOIC16"], "MAX22445FAWE+", "3/1 digital isolator, default-LOW outputs, sides swapped: U513 AP IRQ - side A = FPGA (V18): SPI_AP_IRQ_N -> AP; side B = AP (VAP_IO). IRQ_N reads asserted while the FPGA domain is down (same convention as U502); IN2/IN3/IN4 spare (tied), OUT2/OUT3/OUT4 NC"),
    "iso1":   ("MAX22444C", FP["ADI_WSOIC16"], "MAX22444CAWE+", "4/0 digital isolator, default-HIGH: U503 AP_RST_N -> EXT_RST_N (released with an open header), ch2 = AP_I2S_DATA2 -> I2S_DATA2 (AP McASP0 second I2S source, restored 2026-11-20), IN3/IN4 spare tied GNDA / OUT3/OUT4 NC; pin 7 I.C. to GNDA (datasheet: open / GNDA / VDDA allowed) (bom 21, ruled 2026-10-09)"),
    "isoi2c": ("ISO1640", FP["SOIC8"], "ISO1640BDR", "bidirectional I2C isolator: TMP117 sensor bus (side 1, V33D, 3.0-5.5 V) <-> AP (side 2, VAP_IO, 2.25-5.5 V) (bom 20, ruled 2026-10-05; ISO1610 was a non-existent MPN, corrected 2026-10-08). VAP_IO MUST be >= 2.25 V - a 1.8 V AP needs a different isolator or a level shifter"),
    "tmp":    ("TMP117", FP["WSON6"], "TMP117AIDRVR", "+-0.1 C sensor; 4 on one bus via ADD0 (GND 0x48, V+ 0x49, SDA 0x4A, SCL 0x4B); placement per bom 20"),
    "jap":    ("AP DIG + PWR", FP["PCIEX16"], "10165968-113Y000LF", "Amphenol PCIe x16 Gen6 vertical SMT card-edge socket, 164 pos (2x82) @1.0mm, 1.57mm card, 11.25mm above board, solder-retention hold-downs. Conn1/J506<->J7705 AP digital + power link; riser = user PCB with card-edge fingers both ends (SEAF-40/SEAR-40 struck 2026-11-16 - SEAR not purchasable). Side A = carrier power (V12SOM x20, GND, V33_IF_IN), side B = AP domain (signals, VAP_IO, GND_AP) per docs/PCIE_PIN_ASSIGNMENTS.md. Land = PCIe_x16_Amphenol_10165968 (SnapEDA-verified Amphenol drawing). West edge closest to FPGA, B.Cu."),
    "npn":    ("MMBT3904", FP["SOT23"], "MMBT3904LT1G", "LED sink driver from a 1.8 V FPGA IO (LVCMOS18 cannot drive a 2 V LED directly)"),
    "led":    ("GREEN", FP["LED0603"], "APT1608SGC", "Kingbright 0603 green LED, ~2 mA"),
    "rled":   ("470", FP["R0603"], "CRCW0603470RFKEA", "LED current set from V33D (~2 mA)"),
    "rbase":  ("4.7k", FP["R0603"], "CRCW06034K70FKEA", "LED driver base resistor (1.8 V IO -> ~230 uA)"),
    "rpu2k2": ("2.2k", FP["R0603"], "CRCW06032K20FKEA", "I2C pull-up (both barrier sides)"),
    "rpu10k": ("10k", FP["R0603"], "CRCW060310K0FKEA", "AP_RST_N pull-up: open header = run"),
    "c100n":  ("100n", FP["C0603"], "GRM188R71C104KA01D", "isolator / sensor decoupling, one per supply pin"),
}
AP_PARTS = {  # AP/base-board sheet 2026-11-01 (bom 23): XMOS + isolated USB front end.  ALL PROPOSED pending user cross-check.
    "xu316":  ("XU316-1024-QF60B", FP["XU316"], "XU316-1024-QF60B-C32",
               "xcore.ai USB audio bridge: UAC2 async + I2S slave TX + SPI master (FPGA map) + SPI slave (host link) + I2C; CONFIRMED 2026-11-01 - B variant (3.3 V IO) to match the VAP_IO=3.3 V AP domain; QFN-60 w/ VDD paddles + VSS EP on bfdac custom footprint"),
    "isousb": ("ISOUSB211", FP["SSOP28"], "ISOUSB211DPR",
               "USB-HS galvanic isolator = the external-interface moat: side 1 (cable) on VBUS (internal LDOs generate its 3V3/1V8), side 2 on VAP_IO -> XMOS USB PHY; 480 Mbps covers UAC2 384k. TI SLLSFC5D"),
    "tvs":    ("USBLC6-2SC6", FP["SOT23_6"], "USBLC6-2SC6",
               "ESD rail-clamp at the connector, cable-side of the moat - dumps transients into USB_GND/chassis before they reach the isolator"),
    "tvsvbus": ("SMBJ5.0A", FP["SMB"], "SMBJ5.0A",
               "VBUS surge/ESD clamp at J852, cable-side island (USB_VBUS -> USB_GND).  5 V standoff (VBUS max 5.25),"
               " Vbr 6.4-7.0, Vclamp 9.2 @ 65.3 A, 600 W 10/1000us.  Protects ISOUSB211 VBUS1 (abs max ~6-7 V) fast edge;"
               " C851/C852 absorb the residue.  JEDEC DO-214AA (SMB) - no vendor fp needed; drop-in alternates same land:"
               " ST SMBJ5.0A-TR (~37k DigiKey), Bourns/Eaton/YAGEO SMBJ5.0A, Diodes SMAJ5.0A-13-F (SMA body - smaller pad),"
               " Nexperia PTVS5V0S1UR,115 (SOD-123W - different pad).  Sustained overvolt NOT covered (keyed USB-C, UFP - no PD"
               " negotiation -> 5 V only; a dead host regulator is pathological).  No series diode - drop would break the"
               " 4.25 V VBUS1 min at 4.75 V VBUS."),
    "cmc2":   ("90R@100MHz", "bfdac:Wurth_WE-CNSW-0805_CM-Choke", "744232090",
               "Wurth; USER-SELECTED 2026-11-17; alt Murata DLW21HN900SQ2 - common-mode scrub on D+/D- between the TVS and the ISOUSB211 (data-line coupled inductor, SMD 2-line; WE-CNSW-0805, 90R@100MHz, 370 mA, 0.3R DCR)"),
    "usbmux": ("TS3USB30E", FP["MSOP10"], "TS3USB30EDGSR",
               "USB-HS 1:2 analog mux: XMOS device port <- {D1 = external J852 path via U852 | D2 = SoM USB0 host};"
               " exists ONLY for AP->XMOS DFU - normal audio input select is the FPGA i2s_data/i2s_data2 src_sel"
               " (2026-11-20 ruling).  OE tied low = always enabled; R860 pull-down = S low -> D1 external path at boot."),
    "usbc":   ("USB-C 16P", FP["USBC"], "USB4085-GF-A",
               "GCT; RULED 2026-11-01 user; alternates HRO TYPE-C-31-M-12 (JLC) / Wurth 632723300011 / Amphenol 12401610E4-2A - USB 2.0-only USB-C receptacle at the AP-board edge, presented through a MILLED face pocket (chassis wall"
               " 5-8 mm, user ruling 2026-11-01 - no panel-mount part needed).  FULL THROUGH-HOLE part (user durability"
               " ruling): shell stakes AND all 16 signal pins are THT - max cable-torque retention vs hybrid SMD-pin"
               " parts; ~1-2mm lead stubs acceptable at USB-HS edge rates.  CC1/CC2 = 5.1k Rd pull-downs to USB_GND"
               " (advertises UFP/device, 5 V default - no PD); A6/B6 D+ and A7/B7 D- strapped by shared symbol pins;"
               " SuperSpeed TX/RX + SBU pins NC (XMOS PHY is USB 2.0 HS only - 480 Mbps, ~20x UAC2 384k need)."
               "  Shell bonds to chassis PE at the entry point - NOT to USB_GND or GND_AP"),
    "ccpd":   ("5.1k", FP["R0603"], "CRCW06035K10FKEA",
               "USB-C CC1/CC2 Rd pull-downs to USB_GND (UFP/device advertise; housekeeping grade per part-selection rule)"),
    "qspi":   ("16Mb QSPI", FP["SOIC8W"], "IS25LP016D-JBLE",
               "ISSI; RULED 2026-11-01 user - XMOS QSPI boot flash @ 3.3 V (boot pins on VDDIOL on QF60B); SOIC-8 208mil. Alternates same package:"
               " MX25V1635FM2I, W25Q32JVSSIQ; 150mil-only parts (JNLE, GD25Q16CTIGR, AT25SF161B-SSHB) do NOT fit."
               " XMOS libquadflash self-configures via SFDP - any SFDP QSPI NOR works; 16 Mbit covers UAC2 image + DFU spare"),
    "xtal":   ("24MHz", FP["XTAL3225"], "TSX-3225 24.0000MF15X-AC3",
               "Epson; RULED 2026-11-19 user - Epson TSX-3225 24 MHz +/-10 ppm, CL = 9 pF, ESR 40 R max, fundamental, 4-SMD 3225 (09Z-AC3 footprint, nominal variant); XMOS checklist satisfied (CL ~9 pF, ESR <= 60 R)"),
    "r1m":    ("1M", FP["R0603"], "CRCW06031M00FKEA", "crystal feedback resistor (datasheet: Rf = 1 M)"),
    "clx":    ("10p", FP["C0603"], "C0603C100J5GACTU", "XIN/XOUT load caps: CL = 9 pF crystal -> C = 2 x (9 - Cstray) ~= 10 pF at Cstray ~4 pF; VERIFY vs measured board stray at layout"),
    "l600":   ("600R@100MHz", FP["L0603"], "BLM18AG601SN1D",
               "Murata; RULED 2026-11-27 user (old BLM18PG601SN1D does not exist) - 600 R @ 100 MHz, DCR 0.38 R max, 500 mA - PLL_AVDD filter bead, 600 R @ 100 MHz, DCR < 1 R per the XMOS schematic checklist"),
    "c10u":   ("10u", FP["C0805"], "C0805C106K8RACAUTO", "KEMET 10 uF 10 V X7R 10 % 0805 AEC-Q200 (RULED 2026-11-27 user: Kemet caps) - >= 10 uF bulk decoupling per supply, XMOS checklist"),
    "rpu4k7": ("4.7k", FP["R0603"], "CRCW06034K70FKEA", "QSPI CS_N / BOOTSEL strap / RST_N pull-up"),
    "xsys2":  ("XSYS2", FP["HDR2x10_127"], "FTSH-110-01-F-DV-K-TR",
               "XMOS xSYS2 debug receptacle (XTAG4 20-pin 0.05in IDC ribbon, keyed shroud) - JTAG-only subset per XU316 ds App F.2: pin 1 VREF_JTAG = VAP18 (1.8 V JTAG group), 2 TMS, 4 TCK, 6 TDO, 8 TDI, 10 RST_N, 3/5/7/9 GND_AP; pins 11-20 (VREF_LINK + xLINK on X1D16-19) NC - X1D16 is committed to USB_ATTACH and XMOS rates the link advanced-debug-only. xflash over XTAG4 programs U853 through JTAG (ds sec 12).  ** VERIFY MPN + land pattern **"),
    "somskt": ("SODIMM-200", FP["SODIMM200"], "1612618-4",
               "TE; RULED 2026-11-19 user; DDR2-keyed RA SODIMM-200, 9.2 mm stack, -55..85C, solder-peg + locking ejectors - VAR-SOM-AM62P host SoM carrier socket, right-angle SODIMM-200 (module lies parallel to board, 9.2 mm stack). Land pattern per ENG_CD_1612618_E4 sht 2 - pad geometry proven (same land as TE 1473149/1565917 family); solder-peg/locating holes VERIFY vs STEP before fab. Pin map = VAR-SOM-AM62P datasheet pin-list tables; VERIFY-marked pins pending Variscite pin-list confirmation."),
    "magjack":("ARJM11C7-502", FP["ARJM11"], "ARJM11C7-502-AB-ER2-T",
               "Abracon; RULED 2026-11-20 user - Abracon ARJM11 1000Base-T MagJack for the SoM's onboard PHY MDI - integrated magnetics"
               " (the galvanic barrier) + Bob-Smith termination (4x 75 R + 1 nF/2 kV on cable side,"
               " no external parts) + green/yellow LEDs; tab-down pkg w/ EMI fingers; land pattern ="
               " vendor CAD (datasheets/LIB_ARJM11C7-502-AB-ER2-T/), footprint bfdac:Abracon_ARJM11C7-502"),
    # "host20" removed 2026-11-19: dead entry, never placed - AP host link is drawn via J855 SODIMM socket.
    "hdr3":   ("HDR-1x3", FP["HDR1x3"], "TSW-103-07-G-S", "Samtec TSW 1x3 2.54 mm vertical header - J857 SoM UART0 console (RX/TX/GND_AP); debug/bring-up only, DNP-able"),
    "hdr1x4": ("HDR-1x4", FP["HDR1x4"], "TSW-104-07-G-S", "Samtec TSW 1x4 2.54 mm vertical header - J858 USB0 service (D+/D-/GND_AP, pin 4 NC); debug/bring-up only, DNP-able"),
    "r470":   ("470R", FP["R0603"], "CRCW0603470RFKEA", "GbE MagJack LED series resistor (VERIFY value vs SoM LED drive; housekeeping class = CRCW 1 %, same as rled)"),
    "tvsmdi": ("TPD4E05U06", FP["DQA10"], "TPD4E05U06DQAR",
               "TI; RULED 2026-11-19 user - TI quad 0.5 pF ESD clamp, USON-10 DQA 1x2.5 mm; 2 devices cover the 8 PHY-side GbE MDI lines; low capacitance for 1G signalling"),
    "pwr4":   ("+3V3-DC", FP["MIN4H"], "1776524",
               "Phoenix Contact; RULED 2026-11-20 user - Phoenix MSTB 2,5/4-GF-5,08 HORIZONTAL header, 4-pos 5.08 mm, threaded flange,"
               " 12 A / 320 V - RS-50-3.3 DC output landing in the AP section (J854): pins 1-2 = +3.3 V -> VAP_IO,"
               " pins 3-4 = -V return -> GND_AP; mate = MSTB 2,5/4-STF-5,08 screw-clamp plug; USER-RULED 2026-11-01"),
    # --- XMOS power tree (XMOS-prescribed discrete sequencing, user ruling 2026-11-01) ---
    "ldo18":  ("TLV743P-1.8", FP["SOT23_5"], "TLV74318PDBVR",
               "TI; RULED 2026-11-01 user - VAP18 LDO: VAP_IO -> 1.8 V fixed, 300 mA class on a ~55 mA max rail (USB_VDD18 36 mA max HS +"
               " VDDIOB18 ~20 mA), 1.4 % accuracy, 50 dB PSRR - adequate-tier per user ruling (no uV-noise LDO"
               " needed behind two moats).  EN tied to VAP_IO = always-on, self-sequences off the entry rail."
               " 5-pin: 1 IN 2 GND 3 EN 4 NC 5 OUT - NO PG pin (P = active pulldown); rail validity is proven"
               " by U856 watching VAP18 directly, per the supervisor-watches-rail doctrine"),
    "buck09": ("TPS628502", FP["SOT583_8"], "TPS628502DRLR",
               "TI; RULED 2026-11-01 user - VAP09 0.9 V core buck: 2 A peak-current-mode sync buck, ~25 mOhm FETs -> ~90-92 % at 3.3->0.9 V/1 A"
               " (XU316 ds S14.6: I(VDD) max 1.11 A @ 800 MHz).  1 VIN 2 EN 3 MODE/SYNC 4 COMP/FSET 5 FB 6 PG 7 SW"
               " 8 GND.  MODE->VIN = forced PWM (no PFM burst smear on the island); COMP/FSET->GND via R861 ="
               " internal 2.25 MHz comp/freq; EN gated by U856 RESET = IO-before-core ordering; PG open-drain"
               " -> XMOS_RST_N wired-AND = last-rail-up releases reset"),
    "svs18":  ("TPS389001", FP["TI_DSE6"], "TPS389001DSET",
               "VAP18 supervisor = the whole sequencer (XMOS-prescribed discrete chain; UCD90120A rejected as"
               " overkill: $15 13-rail PMBus monitor for a 3-rail/1-pin sequence).  SENSE watches VAP18 via"
               " 39.2k/90.9k -> ~1.65 V trip (VDDIOB18 min 1.62 V).  VDD = VAP_IO (alive while VAP18 collapses),"
               " MR->VDD, CT->C882 (verified eq.1: 10 nF ~ 11 ms deassert delay).  RESET open-drain -> AP09_EN:"
               " the core buck cannot start until the 1.8 V IO bank is proven valid"),
    "lbuck":  ("1u", FP["LXAL4020"], "XAL4020-102MEC",
               "Coilcraft; verified stocked - VAP09 buck inductor: 1 uH +/-20% shielded moulded, Coilcraft XAL4020-102, DCR 13.3/14.6 mOhm"
               " typ/max (conduction loss ~15 mW at 1 A), Isat 8.7 A, Irms 9.6 A @ 40C rise - oversized for"
               " 1.1 A max; alt: XGL4020-102 (45% lower DCR) or any 2-4 A shielded 1 uH"),
    "rfbt":   ("49.9k", FP["R0603"], "RG1608N-4992-W-T1", "VAP09 FB divider top (sets a voltage -> Susumu 0.05 % ruling)"),
    "rfbb":   ("100k", FP["R0603"], "RG1608N-1003-W-T1", "VAP09 FB divider bottom: 0.6 V ref x (1+49.9/100) = 0.8994 V"),
    "rsvst":  ("39.2k", FP["R0603"], "RG1608N-3922-W-T1", "U856 SENSE divider top from VAP18 (measures a voltage -> 0.05 %)"),
    "rsvsb":  ("90.9k", FP["R0603"], "RG1608N-9092-W-T1", "U856 SENSE divider bottom: 1.15 V VITN -> ~1.65 V trip"),
    "rpen":   ("10k", FP["R0603"], "CRCW060310K0FKEA", "AP09_EN pull-up to VAP_IO (U856 RESET is open-drain); housekeeping"),
    "rcomp":  ("0R", FP["R0603"], "CRCW06030000Z0EA", "COMP/FSET -> GND via 0R = internal 2.25 MHz comp/frequency"
               " (0-2.5k = internal setting per datasheet table); placeholder lets the frequency be re-strapped later"),
    "cff":    ("10p", FP["C0603"], "GRM1885C1H100JA01D", "VAP09 FB feed-forward cap across R_t, C0G 50 V"
               " (VERIFIED: TPS62850x ds recommended-settings table lists 10 pF for EVERY output-voltage row)"),
    "cct":    ("10n", FP["C0603"], "GRM188R71C103KA01D", "U856 CT deassert-delay cap (VERIFIED SBVS227 eq.1:"
               " tPD(r) = CCT x 1.23 V / 1.15 uA = ~1.07 ms/nF -> 10 nF ~ 11 ms): staggers the buck start"
               " ~11 ms after VAP18 is proven, well inside XMOS's 50 ms ramp window"),
    "c1uap":  ("1u", FP["C0603"], "GRM188R61E105KA12D", "TLV743P IN/OUT ceramics (min 1 uF stable), X5R 25 V"),
}
OUT_PARTS = {  # output-routing sheet 2026-10-07 (bom 7): K4 mute only - level is digital, K1/K2 struck
    "k4":    ("G6K-2F-Y DC3", FP["G6K2FY"], "G6K-2F-Y DC3", "K4 line mute, Omron G6K-2F-Y 2 Form C single-side stable, 3 V coil 91 R / 33.0 mA / ~100 mW held (en-g6k p.3, verified 2026-10-10; must operate 80 % max, release 10 % min, 150 % max) on the dedicated 3.3 V V33RLY rail (U603): 3.3 V - ULN V_sat ~0.3 V = 3.0 V = 100 % rated (DC12 on V12SOM struck 2026-10-10: 12 V is SoM-only), bifurcated crossbar Ag/Au-alloy contacts, P-level 10 uA @ 10 mV, SMD; pins (KiCad Relay:G6K-2 graphics = user's GN reading): coil 1(+)/8, COM 3/6, NC 2/7, NO 4/5; NC = XLR pin to GND, NO = I/V output, coil off = muted (bom 7, 2026-10-08). Ambient limit 70 C - rear-panel edge placement, verify with the TMP117 ambient sensor"),
    "uln":   ("ULN2003V12", FP["SOIC16"], "ULN2003V12DR", "7-ch low-side relay driver, 3.3/5 V CMOS-compatible inputs (UNMUTE_EN_A is 3.3 V post-moat), integrated flyback to COM = V33RLY; ch 1/2 = K601/K602, unused inputs to GND; SOIC-16 D (ULN2003A pinout)"),
    "ldorly": ("TPS7A2033", FP["SOT23_5"], "TPS7A2033PDBVR", "dedicated relay-coil LDO: 3.3 V fixed, 300 mA, SOT-23-5, from the 4.3 V pre-reg V4P3 (1.0 V headroom; V_DO 140 mV max at 300 mA), load 2 x 33 mA coils + flyback. EN = UNMUTE_EN_A (V_EN(HI) 0.9 V max vs 1.65 V min from U602; 500k internal pull-down = rail absent until DONE AND PG_ALL AND GPIO - second hardware mute path independent of U601; t_start 0.75-1.15 ms). Keeps coil steps / flyback off V33D (TMP117, ISO1640). TI SBVS338H, datasheets/TI_TPS7A20.pdf, 2026-10-10"),
    "c1u":   ("1u", FP["C0603"], "GRM188R61E105KA12D", "U603 IN / OUT capacitors (TPS7A20 min 1 uF ceramic), X5R 25 V 0603"),
    "and3":  ("SN74LVC1G11", FP["SOT23_6"], "SN74LVC1G11DBVR", "unmute gate at V18/GND_FPGA: RLY_LINE_MUTE (FPGA GPIO) AND FPGA_DONE (J3 C52) AND PG_ALL (wired-AND rail power-good, POWER sheet) -> UNMUTE_EN -> ISO6760 moat crossing -> UNMUTE_EN_A (bom 7, 17(m); rescell 2026-12-14)"),
    "rbo":   ("24.9", FP["R0603"], "TNPW060324R9BEEA", "output build-out outside the TIA loop (cable C / short isolation + C_rf pole), Vishay TNPW0603 0.1 % 25 ppm; -0.36 dB into 600 R, matched per leg (bom 7); 10 -> 24.9 R per 2026-12-08 team review, forms ~29.1 MHz RF pole with C_rf (220 pF)"),
    "crf":   ("220p", FP["C0603"], "GRM1885C2A221FA01D", "XLR RF shunt AFTER K601/K602 on XLR_HOT/COLD - REV B: 220 pF C0G 100 V (~29 MHz pole with 24.9 R build-out, EMI ingress drain at the connector, not the Stage-2 node)"),
    "rpu":   ("10k", FP["R0603"], "CRCW060310K0FKEA", "spare 10k pull-up (was the PG_A15 placeholder; the real PG_ALL pull-up R1701 lives on the POWER sheet)"),
    "c100n": ("100n", FP["C0603"], "GRM188R71C104KA01D", "gate decoupling"),
    "xlr":   ("NC3MD-H-B", "bfdac:Neutrik_NC3MD-H", "NC3MD-H-B", "Neutrik NC3MD-H-B 3-pole male XLR receptacle, D-size zinc die-cast shell, BLACK (KTL), gold contacts, horizontal PCB mount, latch lock - LOCKED 2026-10-10 (user: no plastic, black; board perpendicular to the rear panel = horizontal). 1 shield, 2 hot, 3 cold, G shell. Footprint from Neutrik drawing S1-NC3MD-H (datasheets/NC3MD-H-B)"),
}
IV_PARTS = {  # IV sheet pass 2026-09-28 (bom 4)
    "opamp": ("OPA1612", FP["OPA_DRG8"], "OPA1612AIDRGR", "TIA front amp + MFB stage-2 amp; DRG WSON-8 with thermal pad tied to V-; units A+B PARALLELED at both positions (NPAR=2 always-on, user ruling): e_n 1.1 -> 0.78 nV/rtHz, outputs joined via 10R ballasts (bom 4)"),
    "roab":  ("10", FP["R0603"], "RNCF0603AKT10R0", "op-amp output ballast for paralleled OPA1612 halves (NPAR=2, TIA + MFB): forces equal drive of the shared OA_x node, ~50 uA worst-case circulation at 500 uV dVos; signal-side only sees BUF634 input bias. Stackpole RNCF 0.05 % / 10 ppm 0603 0.1 W - tighter match than the 0.1 % TNPW it replaces at lower cost (user ruling 2026-12-16); same line also serves R105/106 bias-buffer isolation"),
    "buf":   ("BUF634A", FP["BUF_DDA8"], "BUF634AIDDAR", "output buffer inside the TIA loop; DDA HSOIC-8 PowerPAD and 13-via array tied to V-; BW pin to V- (max bandwidth) (bom 4)"),
    "rld":   ("2.2k", FP["R0805"], "ERA-6APB222V", "R_ld 2.2k across OUT_P/M (rescell 2026-12-14 defined 6 Vrms FS load; dead-key resolved 2026-12-16, user ruling - placed on IV sheet pre-build-out): Panasonic ERA-6A 0.1 % 15 ppm 0805, standardized with the cell resistors; dissipation 17 mW @ 0 dBFS, 44 mW sustained max-code (~35 % of 0.125 W rating); drop-in upgrade path to RG2012L 0.01 %/2 ppm or foil for production"),
    "ccol":  ("22n", FP["C0805"], "GRM2165C1H223JA01D", "C_col1: RTZ slam absorber RELOCATED to the cascode drain node cas_p/m (pi-filter 2026-11-28, OPA161X_MITIGATION_REPORT; 15n -> 22n with the 500 nH 2929SQ retune 2026-12-15) - shunts the RTZ step before the summing node, C0G 50 V 0805"),
    "liso":  ("500n", FP["SQ2929"], "2929SQ-501GEC", "L_iso: Coilcraft 2929SQ-501GEC TRUE AIR-CORE spring inductor (no core - zero hysteresis/thermal-THD) 500 nH 2 %, DCR 16.5 mR max (vs 2.2 R on the old 0805 LQW2BAS - kills the copper-TCR 20 Hz HD3, the ~6 mV DCR diff offset, and the -0.5 dB FS droop), Irated 4.3 A, SRF 490 MHz, 7.5 x 7.5 mm (user ruling 2026-12-15). LAYOUT: unshielded air-core - mount the p/m pair 90 deg orthogonal and >= 10 mm apart within each mono channel (L<->R free via dual-mono separation), clear of PSU magnetics / clock loops, >= 5 mm to the C_col1/C_col2 caps, caps oriented 90 deg to the coil axis"),
    "rdamp": ("22", FP["R0603"], "TNPW060322R0FEEA", "R_damp parallel to L_iso: damps the cas*col tank at 6.144 MHz (|Z| ~ 16 R at 500 nH; 27 -> 22 R with the 2929SQ retune 2026-12-15); carries AC only (L shorts it at DC), thin film 1 % 25 ppm (grade-blind damper)"),
    "ccol2": ("2.2n", FP["C0603"], "GRM1885C1H222JA01D", "C_col2 at the summing node col_p/m (pi-filter 2026-11-28): restores HF noise gain NG ~ 1.6 (f_u ~ 15 MHz) + second pole of the pi filter, C0G 50 V 0603"),
    "rsnub": ("15", FP["R0603"], "TNPW060315R0FEEA", "snubber R on col_p/m: 15 R + 1 nF series branch to GND damps the residual HF tank (d5-verified: col ripple 63 -> 5.9 mV); open at audio (1 nF blocks DC/LF) -> zero noise contribution"),
    "csnub": ("1n", FP["C0603"], "GRM1885C1H102JA01D", "snubber C on col_p/m: 1 nF C0G series leg of the RC damper; blocks DC/audio so the 15 R damper is audio-invisible"),
    "cdec":  ("100n", FP["C0603"], "GRM188R71H104KA93D", "op-amp / buffer supply decoupling, X7R 50 V (kicad-only)"),
    # --- V_ROFF POL LDO: STRUCK 2026-12-14 (rescell pivot - no R_off strings, no +15F POL on IV)
    "rp01":  ("", FP["R0603"], "%s", "precision 0603 via precision_r() (LDO SET/PGFB = best-grade ruling, user 2026-10-24)"),
    "c1n":   ("1n", FP["C0603"], "GRM1885C1H102JA01D", "PGFB node HF cap, C0G 50 V"),
    "c4u7":  ("4.7u", FP["C0805"], "GRM21BR71E475KA73L", "LT3045 C_SET, X7R 25 V"),
    "cset50": ("10u", FP["C1210"], "CL32B106KBJNNNE", "Samsung 10 uF 50 V X7R 1210 - LT3045/LT3094 C_SET on the +/-15 V POL LDOs: ~5 uF+ effective at 15 V bias (25 V 0805 4.7u keeps only ~1.5 uF)"),
    "cldo":  ("10u", FP["C1206"], "GRM31CR71E106KA12L", "LT3045 IN/OUT ceramic, X7R 25 V"),
    "c100u": ("100u", FP["CPOLY_KE"], "A768KE107M1VLAS036", "V_ROFF rail bulk, KEMET A768 aluminium polymer 100 uF 35 V 20 % 36 mR, 8x6.7 SMD (user 2026-11-29; no 10 % part at 35 V)"),
    "fbv":   ("600R@100MHz", FP["L0603"], "BLM18AG601SN1D", "Murata 600 R @ 100 MHz, DCR 0.38 R max, 500 mA (BLM18PG601SN1D does not exist) - POL output ferrite leg"),
    "tp1k":  ("1.00k", FP["R0603"], "TNPW06031K00FEEA", "1k probe-isolation stub: reduces loading, does not eliminate it; 10 pF gives an approximately 16 MHz pole. Use a low-capacitance active probe for settling tests; never terminate in 50 ohms"),
    # --- REV B (bfdac_analog_iv_v_revB.kicad_sch): dual-stage I/V + MFB V-stage + split-axis servos
    "rff":   ("137", FP["R1206"], "RG3216N-1370-W-T1", "Stage-1 R_f REV B: 137 R Susumu RG3216N 0.05 % 10 ppm 1206 1/4 W (doc original; ~67 mW avg @ 0 dBFS = hottest R on board). BRING-UP thin film (user ruling): production spin swaps to VPG Bulk Metal Foil Y4023137R000T9R SAME VALUE - transfer function identical"),
    "c39n":  ("3.9n", FP["C0603"], "GCM1885C2A392GE02D", "REV B: C_f Stage-1 (Bessel pole-1 297.9 kHz with 137 R), C0G 100 V +/-2% GCM (automotive grade, stocked vs NRND GRM 1% SKU - user ruling; GE02D = 7in T&R orderable suffix)"),
    "c2n7":  ("2.7n", FP["C0603"], "GRM1885C1H272GA01D", "REV B: C301/C302 MFB shunt at A_P/A_M - rescaled 3.9n -> 2.7n with the 560/210 foil-native MFB (f0 342.6 kHz, Q 0.701), C0G 50 V +/-2% (MPN VERIFY)"),
    "c560p": ("560p", FP["C0603"], "GRM1885C1H561GA01D", "REV B: MFB main feedback C303/C304 OUT->VSUM - 560p + 120p HF lead = 680p effective C_fb (the HF lead is in parallel below the BUF634A bandwidth; doc's 820p+180p = 1000p did the same accounting), f0 342.5 kHz Q 0.697 with 560/210/560 + 2.7n, C0G 50 V +/-2% (MPN VERIFY)"),
    "c120p": ("120p", FP["C0603"], "GRM1885C1H121GA01D", "REV B: MFB local HF lead C305/C306 OPA-out->VSUM, bypasses BUF634A above ~15 MHz - rescaled 180p -> 120p with the 560/210 foil-native MFB, C0G 50 V +/-2% (MPN VERIFY)"),
    "c220p": ("220p", FP["C0603"], "GRM1885C2A221FA01D", "REV B Block 4: XLR RF shunt C401/C402 220 pF C0G 100 V"),
    "cfilm": ("1u",   FP["FILMR82"], "R82DC4100DQ60J", "REV B integrator/bias caps C103/C501/C502/C503, KEMET R82 metallized PET film 63 V (low-DA - film per dielectric discipline, same part class as REF5F filter)"),
    "servo": ("ADA4522-2", FP["SOIC8"], "ADA4522-2ARZ", "U616 split-axis DC servo: ADA4522-2 zero-drift dual, 5 uV max V_os, 22 nV/C max drift, 50 pA I_B, 55 V span (replaces OPA2192IDR - TI 26 wk lead; pin-compatible SOIC-8; chopper ~700 kHz attenuated ~-113 dB by integrator + injection RC) - A = CM loop into VREF_V_MID via 200k, B = diff loop into VSUM_P via 100k, SOIC-8"),
    "rmfb":  ("560", FP["R1206"], "ERA-8APB561V", "MFB R_in/R_fb REV B foil-native 560 R: BRING-UP thin film Panasonic ERA-8A 0.1 % 15 ppm 1206 1/4 W (~17 mW avg = 7 % duty). Production spin swaps to VPG Bulk Metal Foil SAME VALUE (user ruling) - rescaled 332 -> 560 for the E24-cap Bessel fit"),
    "rmfbs": ("210", FP["R0805"], "RN73C2A210RBTDF", "MFB R_s A->VSUM REV B foil-native 210 R: thin film TE RN73 0.1 % 10 ppm 0805 PERMANENT (node A is virtual-gnd at audio - ~uW dissipation, foil never needed). Rescaled 165 -> 210"),
}

REFS_PARTS = {  # refs sheet pass 2026-10-06 (bom 9): REF7050 -> RC -> FET buffer -> dividers -> OPA1612 buffers / servos
    "ref":    ("REF7050", FP["LCC8"], "REF7050QFKHT", "TI REF7050 5.000 V, 2 ppm/C, 0.23 ppm p-p; LCCC-8 hermetic (LT-drift spec'd), ONE PER BOARD (R channel REF5 from this part); U-slot tongue, see bom 9"),
    "rin":    ("10", FP["R0603"], "TNPW060310R0FEEA", "REF7050 VIN feed from P15A (with C 10u = 1.6 kHz)"),
    "crefin": ("10u", FP["C1206"], "GRM31CR71E106KA12L", "REF7050 VIN bulk, X7R 25 V"),
    "c100n":  ("100n", FP["C0603"], "GRM188R71H104KA93D", "decoupling, X7R 50 V"),
    "crefo":  ("10u", FP["C1206"], "GRM31CR71E106KA12L", "REF7050 OUTF cap (1-100 uF per datasheet), X7R 25 V"),
    "rrc":    ("49.9k", FP["R0603"], "RG1608N-4992-W-T1", "reference RC filter R, Susumu RG1608N 0.05 % 10 ppm; 49.9k + 1 uF PET film = 3.2 Hz (was 4.99k + 10 uF); FET buffer follows: 10 pA I_b x 49.9k = 0.5 uV"),
    "crc":    ("1u", FP["FILMR82"], "R82DC4100DQ60J", "reference RC filter C, KEMET R82 1 uF 5 % 63 V PET film, 7.2x5.0 mm P5 (IR >= 5000 s; chosen over SMD PET chip whose IR spec is >= 400 s) (RULED 2026-11-28 user: option A, 49.9k + 1 uF)"),
    "fetamp": ("OPA1656", FP["SOIC8"], "OPA1656ID", "FET-input dual: A = REF5F buffer (I_b 10 pA vs 4.99k), B = CASB2 servo (bom 9 ruling 2026-10-01, gate 2026-10-02)"),
    "fetamp2": ("OPA1656", FP["SOIC8"], "OPA1656ID", "FET-input dual: PADB current servo (A = Rpad drop diff-amp, B = integrator) - bom 9 derived req. 4"),
    "opamp":  ("OPA1612", FP["OPA_DRG8"], "OPA1612AIDRGR", "1.1 nV/rtHz dual: reference buffers / servo error amps; DRG WSON-8 thermal pad tied to V- (bom 9)"),
    "ldo":    ("LT3045", FP["MSOP12EP"], "LT3045EMSE#PBF", "500 mA ultra-low-noise LDO; SET = 100 uA x R_SET or driven (VE1); EN/UV->IN, ILIM->GND, PGFB divider MANDATORY (below +0.30 V the SET current jumps to 2 mA - PGFB->GND pegs the output at the rail!), PG open-collector -> PG_ALL"),
    "ldo_n":  ("LT3094", FP["MSOP12EP"], "LT3094EMSE#PBF", "-500 mA negative ultralow-noise LDO; SET = 100 uA x R_SET to GND gives -Vout; PGFB trips at -0.30 V so the SAME OUT->PGFB->GND divider as the positive parts works (442k/10k = -13.6 V trip on -15 V); EN/UV->IN, ILIM->GND, VIOC->GND (unused), PG -> PG_ALL"),
    "rp01":   ("", FP["R0603"], "%s", "precision 0603, MPN chosen per value by precision_r() (Susumu RG1608N 0.05 % / Vishay TNPW 0.1 % / Susumu RG1608P 0.1 %)"),
    "r59":    ("59.0", FP["R0805"], "RQ73C2A59RBTD", "VB1 emitter R 59.0, TE RQ73 0805 0.1 % 10 ppm 0.2 W (user 2026-11-29: RG1608N-59R0-W-T1 unavailable, no ETA)"),
    "acas":   ("", FP["RARR0612"], "ACASA%sU%sP5AT", "Vishay ACAS 0612 AT matched array, grade U (abs 0.1 % / 10 ppm/K, ratio 0.05 %, tracking 5 ppm/K, 47 R-100 k), P5 = 5000 reel (P1 is 0606 only); code = R1=R4 value, grade, R2=R3 value with R1 <= R2 (Vishay rule), so the larger divider leg sits on R2/R3; divider pair on R1+R2, R3/R4 NC (ordering code per Vishay doc 28770, fixed 2026-11-30)"),
    "rser":   ("10", FP["R0603"], "TNPW060310R0FEEA", "buffer output series R (cap-load isolation)"),
    "cout":   ("47u", FP["CPOLY_EB"], "A768EB476M1VLAE042", "reference node bulk (V_VG/VREF/VB1, OPA1612 via 10 R), KEMET A768 aluminium polymer 47 uF 16 V 20 % 42 mR, 6.3x5.7 SMD (user 2026-11-29; UKL1E470MDD obsolete)"),
    "c100u35": ("100u", FP["CPOLY_KE"], "A768KE107M1VLAS036", "P15A/N15A/VEE15 POL output bulk, KEMET A768 aluminium polymer 100 uF 35 V 20 % 36 mR, 8x6.7 SMD (user 2026-11-29)"),
    "c1u":    ("1u", FP["C1206"], "C1206C105J5RECAUTO", "KEMET 1 uF 5 % 50 V X7R 1206 AEC-Q200 - reference-buffer output HF bypass (parallel with the 47 uF polymer behind 10 R; fixed DC, so X7R bias loss/piezo are swamped by the 47 uF); replaces GRM31C5C1E105JA01L C0G (no stock, no ETA; user 2026-11-30)"),
    "c100u":  ("100u", FP["CPOLY_KE"], "A768KE107M1VLAS036", "node bulk, KEMET A768 aluminium polymer 100 uF 35 V 20 % 36 mR, 8x6.7 SMD - one MPN for all 20 x 100 uF (user 2026-11-29)"),
    "cfilm1u": ("1u", FP["FILMR82"], "R82DC4100DQ60J", "servo integrator C, KEMET R82 1 uF 5 % 63 V PET film, 7.2x5.0 mm P5 (IR >= 5000 s; chosen over SMD PET chip whose IR spec is >= 400 s)"),
    "c1n":    ("1n", FP["C0603"], "GRM1885C1H102JA01D", "CASB2 sense mid-node C, C0G 50 V"),
    "c4u7":   ("4.7u", FP["C0805"], "GRM21BR71E475KA73L", "LT3045 SET cap (+3V3A rail only), X7R 25 V"),
    "cset50": ("10u", FP["C1210"], "CL32B106KBJNNNE", "Samsung 10 uF 50 V X7R 1210 - LT3045/LT3094 C_SET on the +/-15 V POL LDOs: ~5 uF+ effective at 15 V bias (25 V 0805 4.7u keeps only ~1.5 uF)"),
    "cldo":   ("10u", FP["C1206"], "GRM31CR71E106KA12L", "LT3045 IN/OUT ceramic, X7R 25 V"),
    "npn223": ("BCP56-16", FP["SOT223"], "BCP56-16,115", "NPN 80 V 1 A SOT-223: VFR sink pass (1.4 V x 150 mA = 0.21 W - the one real power node on this sheet)"),
    "npn23":  ("BC817-40", FP["SOT23_5"].replace("SOT-23-5", "SOT-23"), "BC817-40,215", "NPN 45 V 500 mA SOT-23: VCM upper follower (3.3 V rail, I_q ~41 mA -> 0.08 W)"),
    "pnp23":  ("BC807-40", FP["SOT23_5"].replace("SOT-23-5", "SOT-23"), "BC807-40,215", "PNP 45 V 500 mA SOT-23: VCM lower follower (I_q + 24 mA load -> 0.08 W)"),
    "bc847":  ("BC847B", FP["SOT23_5"].replace("SOT-23-5", "SOT-23"), "BC847B,215", "V_be multiplier for the VCM class-A pair (thermally coupled to Q903/Q904)"),
    "bat54":  ("BAT54", FP["SOT23_5"].replace("SOT-23-5", "SOT-23"), "BAT54,215", "VFR error-amp output clamp: Q901 base >= -0.4 V (V_EBO 5 V) and PI anti-windup during start-up (refs_loop vfr tran2)"),
    "qcomp":  ("2SA1036K", FP["SC59"], "2SA1036KT146Q", "QR1 V_eb compensator, diode-connected, same type/lot as Q7/Q8, placed touching them (bom 17(k)(d))"),
    "z6v2":   ("BZT52C6V2", FP["SOD123"], "BZT52C6V2-7-F", "CASB2 servo output clamp (start-up gate protection)"),
    "z2v7":   ("BZT52C2V7", FP["SOD123"], "BZT52C2V7-7-F", "PADB servo output clamp: I_pad(max) = (2.7 - Vgs + 15)/286 ~ 57 mA"),
    "r1pct":  ("", FP["R0603"], "TNPW0603%sFEEA", "Vishay TNPW e3 thin film 1 % 25 ppm (value in Value field; 4-char Vishay code in the MPN)"),
}
PWR_PARTS = {  # POWER sheet pass 2026-10-12 (bom 17(l)-17(m3)): dual-mono POL regulators + PG_ALL wired-AND
    "lt3045":  ("LT3045", FP["MSOP12EP"], "LT3045EMSE#PBF", "500 mA ultralow-noise LDO; SET = 100 uA x R_SET to GND (150k = 15.0 V, 33.2k = 3.32 V; RG1608N 0.05 %) or driven by VE1_SET (REFS sheet). EN/UV->IN, ILIM->GND, PGFB divider per rail + 1 nF (bom 17(m): 887k/20k for +15 V, 412k/20k VE1, 180k/20k for 3.3 V class), PG open-collector -> PG_ALL, OUTS Kelvin to the output cap"),
    "lt3094":  ("LT3094", FP["MSOP12EP"], "LT3094EMSE#PBF", "-500 mA negative ultralow-noise LDO: SET = 100 uA x R_SET to GND gives -Vout (150k = -15 V); EN/UV->IN, ILIM->GND, VIOC->GND (unused), PGFB divider OUT->PGFB->GND + 1 nF (** VERIFY negative-rail PGFB polarity/threshold vs SLVSxxx **), PG -> PG_ALL"),
    "adp7158": ("ADP7158-3.3", FP["ADI_LFCSP10"], "ADP7158ACPZ-3.3-R7", "2 A 1.7 nV/rtHz LDO for V33FF (CP-10-9 LFCSP): VREG + EN -> VIN (autostart), REF_SENSE->REF, BYP/REF/VREG 1 uF, VIN 10 uF, VOUT 10 uF ceramic, EP->GND. Pin map verified Rev C 2026-10-12"),
    "tps3890": ("TPS389001", FP["TI_DSE6"], "TPS389001DSET", "V33FF supervisor, adjustable VITN = 1.15 V: 162k/100k divider = ~3.01 V trip; VDD = V4P3 (stays alive when V33FF collapses), MR->VDD, CT open (assert immediate, deassert ~25 us), RESET open-drain -> PG_ALL. Pin map verified SBVS227 2026-10-12"),
    "ldo33d":  ("TPS7A2033", FP["SOT23_5"], "TPS7A2033PDBVR", "board digital 3.3 V rail V33D from V4P3 (~120 mA: 4x TMP117 + ISO1640 side 1 + 2x UCD90120A @ 50 mA + LEDs); EN->IN always-on"),
    "ucd":     ("UCD90120A", FP["TI_RGC64"], "UCD90120ARGCR", "13-input PMBus rail monitor, VQFN-64 RGC; TELEMETRY ONLY - not in the mute path (17(m2)/(m3)); AP pushes config over the sensor I2C bus at boot; 2 on the board (UCD_L / UCD_R). Pin map verified SLVSAN9C 2026-10-12 ** VERIFY: footprint EP, BPCAP value, V33FB/CNTRL/TRCK strapping **"),
    "pwrc":    ("PRE-REG", FP["PCIEX4"], "10165968-111T300LF", "Amphenol PCIe x4 Gen6 vertical SMT card-edge socket, 64 pos (2x32) @1.0mm, 1.57mm card, solder-retention hold-downs. Conn2/J603<->J7703 (north) + Conn3/J604<->J7704 (south) pre-reg rail links; riser = user PCB. Side B = P16A/N16A/V8P3 + GND, side A = V4P3 branch rails + GND per docs/PCIE_PIN_ASSIGNMENTS.md. Land = PCIe_x4_Amphenol_10165968 (verified vs Amphenol customer drawing 10165968 rev A: pad/SH/key/hold-down + DIM K=23.15 locating-hole position). B.Cu."),
    "hdr4":    ("PMBUS", FP["HDR1x4"], "TSW-104-07-G-S", "UCD PMBus service header (USB-TO-GPIO2 4-wire subset: SDA/SCL/GND/3V3), on the SENS bus - DNP, bring-up/debug only"),
    "rcset":   ("4.7u", FP["C0805"], "GRM21BR71E475KA73L", "LT3045/LT3094 C_SET, X7R 25 V 0805"),
    "cldo10":  ("10u", FP["C1206"], "GRM31CR71E106KA12L", "LDO IN/OUT ceramic, X7R 25 V 1206"),
    "rbal":    ("20mR", FP["R0603"], "WSL0603R0200FEA", "LT3045/LT3094 parallel ballast ~20 mR per OUT for current sharing (dissipation negligible at ~85 mA/die): Vishay WSL Power Metal Strip 0603, 20 mR 1 %, low-TCR metal element (the earlier 'ERJ-3GEY0R20V-class' pointer was wrong - that MPN is 200 mR thick film); thick-film alt = ERJ-3BSJR02V 5 %; VERIFY at ordering"),
    "cpgfb":   ("1n", FP["C0603"], "GRM1885C1H102JA01D", "PGFB / MON node HF cap, C0G 50 V"),
    "c1u":     ("1u", FP["C0603"], "GRM188R61E105KA12D", "ADP7158 BYP/REF/VREG caps (min 1 uF), X5R 25 V 0603"),
    "cbpcap":  ("100n", FP["C0603"], "GRM188R71C104KA01D", "UCD BPCAP internal-1.8 V bypass + VDD/sense HF, X7R 25 V ** VERIFY BPCAP value **"),
    "c100n50": ("100n", FP["C0603"], "GRM188R71H104KA93D", "LDO IN HF bypass on raw rails peaking >16 V, X7R 50 V 0603 (>=50 % margin over peak)"),
    "rhv2512": ("", FP["R2512"], "CRCW2512%sFKEG", "mains-domain feed resistor, Vishay Dale CRCW2512 1 % 1 W / 200 V working (MPN code e.g. 24K9)"),
    "rhv1206": ("", FP["R1206"], "CRCW1206%sFKEA", "mains-domain divider resistor, Vishay Dale CRCW1206 1 % 0.25 W / 200 V working (MPN code e.g. 330K)"),
    "invsel":  ("SN74LVC1G04", FP["SOT23_5"], "SN74LVC1G04DBVR", "SEL_ARM inverter: TLC555 OUT -> push-pull SEL_ARM edge for the U816 clock (LVC clock input needs <10 ns/V; same MPN as U301)"),
    "ffsel":   ("SN74LVC1G74", FP["DQE8"], "SN74LVC1G74DQER", "mains-select decision latch: D = low-line proof, CLK = arm edge, /CLR = power-on reset (same MPN as the cell FFs)"),
    "rmon":    ("", FP["R0603"], "TNPW0603%sFEEA", "UCD MON divider, TNPW 1 % 25 ppm (Value = resistance, MPN = 4-char code)"),
    "rp01":    ("", FP["R0603"], "%s", "precision 0603 via precision_r() (LDO SET/PGFB = best-grade ruling, user 2026-10-24)"),
    "raddr":   ("", FP["R0603"], "TNPW0603%sFEEA", "UCD PMBUS_ADDR0/1 analog strap resistor to GND - value per SLVSAN9C PMBus Address Detection table  ** VERIFY **"),
    "rrst":    ("10k", FP["R0603"], "CRCW060310K0FKEA", "UCD RESET pull-up (+ 1 nF to GND) / TRST / TDI / TMS / PMBALERT straps per SLVSAN9C"),
    "bat54":   ("BAT54", FP["SOT23_5"].replace("SOT-23-5", "SOT-23"), "BAT54,215", "MON negative-sense clamp: K to MON node, A to GND - protects the UCD MON pin if the negative rail is up while V33D is down  ** VERIFY needed vs ESD path **"),
    "tps4501": ("TPS7A4501", FP["TO263_5"], "TPS7A4501KTTR", "V4P3 first-stage LDO (bom 17n): 1.5 A adjustable, derated <=1 A per branch; FB 25.5k/10.0k on 1.21 V ref = 4.296 V; 10 nF ADJ->GND noise bypass; >=10 uF ceramic IN and OUT; SHDN tied to IN (TI: unused SHDN -> VIN; the 0.9-2 V ON / 0.25-0.75 V OFF threshold spread is too wide for a divider UVLO, RULED 2026-11-28); IN caps on the regulator side of the pi R; tab = GND"),
    "pvdrv":   ("VOM1271", FP["SOP4V"], "VOM1271T", "Vishay VOM1271 photovoltaic MOSFET driver, SOP-4 - 8.4 V open-circuit / 15 uA short-circuit @10 mA LED, integrated fast turn-off (24 us), 3750 Vrms  ** RULED 2026-11-03 user ** - isolated gate drive for the SSR cells; external 220k bleeder kept as optional backup"),
    "mosfet650": ("STP65N045M9", FP["TO220_3"], "STP65N045M9", "ST MDmesh M9 650 V superjunction NMOS, 45 mR / 26 A, TO-220  ** RULED 2026-11-03 user ** - back-to-back pair per SSR switch block (common-source); tab = drain = mains, needs fenced mounting or insulator"),
    "opto":    ("ISOM8110", FP["SOIC4"], "ISOM8110DFGR", "TI ISOM8110 optocoupler-emulator, capacitive isolation barrier - NO LED/phototransistor aging, ~1.6 V LED-emulating input, open-collector out, SOIC-4  ** RULED 2026-11-03 user ** - mains window-sense isolation; pin map = 4-pin opto convention (AN/CAT/EM/COL)"),
    "seq":     ("SEQ", FP["TI_RGC64"], "MAX34460A or UCD90120A  ** PROPOSED **", "PMBus 12-ch sequencer + monitor: 4 EN -> SSR LED drives, 8 MON <- prereg rails, I2C to AP, NVM cfg; pin map NOT yet verified"),
    "z5v6":    ("5.6V", FP["SOD123"], "BZT52C5V6-7-F", "hot-side 5.6 V shunt rail for the window-sense detector"),
    "mov275sw": ("S14K275", FP["MOV14"], "B72214S0271K101", "TDK/EPCOS S14K275 - 275 VAC / 4.5 kA disc MOV across each SSR switch block - transformer kickback clamp  ** RULED 2026-11-03 user **"),
    "csnubx":  ("100n", FP["X2CAP"], "B32922C3104K000", "100 nF/305 VAC X2 film snubber cap across each SSR block  ** RULED 2026-11-03 user **"),
    "rsnubx":  ("47", FP["R2512"], "CRS2512-FX-47R0ELF", "47 R SSR snubber R, Bourns CRS2512 1 % 2 W anti-surge thick film, 300 V working / 600 V overload (cap discharge at SSR close sees up to ~325 V mains peak; general-purpose 2512 = 200 V only) - limits the cap discharge spike at switch-on + damps turn-off ring; non-wirewound (inductance fights HF damping); replaces axial PR01 (user 2026-11-30); tune at bench vs measured transformer leakage"),
    "xfconn5": ("CON5", FP["MIN5H"], "1776537", "Phoenix Contact; RULED 2026-11-20 user - Phoenix MSTB 2,5/5-GF-5,08 HORIZONTAL header, 5-pos 5.08 mm, threaded flange, 12 A / 320 V - primary harness landing (P1A/P1B/P2A/P2B/SCN), plug direction parallel to board for edge exit; mate = MSTB 2,5/5-STF-5,08 screw-clamp plug (0.2-2.5 mm2); horizontal 5-pos sibling of the RULED 4-pos vertical 1777099"),
    "d18br":   ("V10P10", "bfdac:D_Vishay_SMPC_TO-277A_K1A2", "V10P10-M3/86A", "Vishay TMBS 100 V/10 A trench Schottky, SMPC (TO-277A) SMD; VF 0.625 typ / 0.68 max @10 A 25 C, IFSM 180 A (10 ms); tab = K, both leads = A - every power-rail bridge leg: 6 VAC V4P3 (D7701-D7708), 9 VAC V8P3 (D7901-D7904), 18 VAC (D7801-D7808); worst leg peak ~39 V -> 100 V gives >=2.5x margin; VF 0.51 V typ @5 A, about the replaced STPS10L60D, so the 6 V low-line trough loses only ~0.1-0.3 V. RULED 2026-11-29 user: silicon Schottky on all power-rail bridges, no SiC, one SMD part for all power bridges (ngspice: SiC showed no EMI/noise benefit over Si Schottky with the per-diode RC snubbers; replaces generic MBR10100)"),
    "buck16":  ("LMR38010F", FP["DDA8EP"], "LMR38010FDDAR", "TI LMR38010F 4.2-80 V (85 V abs) / 1 A sync buck, FPWM + no spread spectrum (F variant, SNVSC73B Device Comparison) - +-16 V pre-reg first stage (RULED 2026-11-29 user: buck -> LC -> LT3045/LT3094 bank -> final LDOs). VREF 1.0 V; fixed 400 kHz via RT (sync-capable 300-2100 kHz; RT stays in parallel = free-run fallback); 0.5 A class-A load = 50 % of rating"),
    "lbuck16": ("47u", FP["LSRR1260"], "SRR1260-470M", "Bourns SRR1260-470M 47 uH 20 % shielded, RDC 86 mR, Irms 2.6 A, Isat 2.5 A (> 1.3 A LMR38010 HS current limit) - buck inductor: ripple ~0.26 A @ 24 V in / ~0.51 A @ 39 V in at 400 kHz"),
    "lflt16":  ("10u", FP["LSRR1260"], "SRR1260-100M", "Bourns SRR1260-100M 10 uH 20 % shielded, RDC 20 mR, Isat 5.5 A - post-buck LC filter, 2 stages of 10 uH / 2x10 uF X7R (~11 kHz corner, ~62 dB per stage at 400 kHz); same footprint as the buck inductor"),
    "cin100":  ("2.2u", FP["C1210"], "C1210C225K1RACTU", "KEMET 2.2 uF 100 V X7R 1210 - LMR38010 VIN bypass (raw input up to ~39 V before the OV trip -> >2.5x margin)"),
    "cdamp":   ("220u", FP["CPOLY_MW"], "A786MW227M1HLAS011", "LC-filter damping leg in series with 1 R (R-C damper: Cd = 11x the 20 uF stage C, R ~ Z0 = sqrt(10u/20u) = 0.7 R; the 1 R sets the damping, 11 mR ESR adds ~1 %; was UKL1H101MPD 100 uF, EOL); KEMET A786 hybrid polymer 220 uF 50 V 20 % 11 mR, 10 x 16.5 mm SMD can (MW, land 10.3 x 10.3 = KiCad 10x10.5 pads; mind the 16.5 mm height) - one MPN for C6/C66/C801/C802/C7820/C7823/C7835/C7838 (user 2026-11-30)"),
    "rdamp":   ("1", FP["R0603"], "CRCW06031R00FKEA", "Vishay CRCW0603 1 R 1 % - LC-filter damping resistor in series with the 100 uF damping cap (ripple current only, mW)"),
    "rrt":     ("64.9k", FP["R0603"], "TNPW060364K9FEEA", "LMR38010 RT: 64.9k -> 400 kHz (SNVSC73B Table 8-1), Vishay TNPW 1 %"),
    "csync":   ("1n", FP["C0603"], "GRM1885C1H102JA01D", "DNP - LMR38010 RT/SYNC AC-coupling cap for an optional external sync clock (SNVSC73B Fig. 8-5); fit only with a sync source on the SYNC pad"),
    # lm317/lm337 entries removed 2026-11-19: dead leftovers from before the 2026-11-03 ruling;
    # P16A = 6x LT3045 (U7801-06), N16A = 6x LT3094 (U7807-12) via "lt3045"/"lt3094"/"rbal" keys.
    "cres18": ("10000u", FP["CP30SI"], "ALC70A103CF063", "KEMET ALC70 10,000 uF 63 V 30x52 snap-in, 13,000 h @ 85 C, 6.85 A @ 100 Hz; one reservoir part for every raw rail (RULED 2026-11-28 user: 63 V for >=50 % margin over peak, standardize on ALC70A103CF063); +-VRAW16, 2 per rail (~33.4 V worst peak: 18 VAC x1.414 x1.148 high line x1.15 no-load - 0.2 V)"),
    "cres9": ("10000u", FP["CP30SI"], "ALC70A103CF063", "KEMET ALC70 10,000 uF 63 V 30x52 snap-in, 13,000 h @ 85 C, 6.85 A @ 100 Hz; one reservoir part for every raw rail (RULED 2026-11-28 user: standardize on ALC70A103CF063); VRAW9, 2 caps (~17.1 V worst peak)"),
    "cldo50":  ("10u", FP["C1210"], "CL32B106KBJNNNE", "Samsung 10 uF/50 V X7R 1210 (GRM31CR71H106KA12L unavailable) - LT3045/LT3094 bank IN cap on the filtered raw nodes (24 V raw exceeds the 25 V cldo10 rating; datasheet min 4.7 uF on IN)"),
    "rbleed":  ("", FP["R2010"], "TNPW2010%sFEEA", "bleeder / minimum-load resistor, TNPW2010 1 % 0.5 W (Value = resistance, MPN = 4-char code)"),
    "rbl1k":   ("1k", FP["R1206"], "RNCP1206FTD1K00", "VRAW6 bleeder 1k (0.11 W at 10.7 V peak), Vishay Dale RNCP 1206 1 % 0.5 W 100 ppm - non-precision path (user 2026-11-29)"),
    "rpi":     ("", FP["R2512"], "%s", "pi-filter series R between reservoir and LDO input bank, 2512 SMD (RULED 2026-11-27 user: 2512 for thermal headroom - generous copper pours, keep <=~55 % load): 0R47 = Stackpole CSRN2512FKR470 1 % 2 W, 4R7 = TE 35224R7JT 5 % 3 W thick film (MPN passed per value) - RC with reservoir in / LDO-cap out, thermal sharing + added 100 Hz rejection; tune at bench"),
    "fuse_t":  ("T-fuse", FP["FUSER"], "3721%s0411", "Littelfuse 372 TR5 time-lag 250 VAC radial, short-lead bulk (MPN = 3721 + amp code + 0411: T1A 100, T1.6A 160, T4A 400) - secondary-winding series fuse, one per AC leg - fault containment per transformer winding; slow-blow for cap-charge inrush (the 372 series is the T-rated TR5 - the earlier '373/Wickmann 372 class' note was wrong: 373 is FAST-acting)"),
    "cres10m": ("10000u", FP["CP30SI"], "ALC70A103CF063", "KEMET ALC70 10,000 uF 63 V 30x52 snap-in, 13,000 h @ 85 C, 6.85 A @ 100 Hz; one reservoir part for every raw rail (RULED 2026-11-28 user: standardize on ALC70A103CF063, 4 per VRAW6 rail); VRAW6, 4 per 6 VAC transformer = 40 mF (~10.8 V worst peak) (bom 17n)"),
    "cfilm1u": ("1u", FP["C1206"], "C1206C105K5RACTU", "KEMET 1 uF 50 V X7R 1206 across each reservoir bank (bridge commutation / HF bypass)"),
    "c10n":    ("10n", FP["C0603"], "GRM1885C1H103JA01D", "TPS7A4501 ADJ noise-bypass cap, C0G 50 V"),
    "tp1k":    ("1.00k", FP["R0603"], "TNPW06031K00FEEA", "1k probe-isolation stub: reduces loading, does not eliminate it; 10 pF gives an approximately 16 MHz pole. Use a low-capacitance active probe for settling tests; never terminate in 50 ohms"),
    # --- ACENTRY (bom 17p): mains entry + protection + auto voltage select + soft-start.  All on_board=no ---
    "iec":     ("DD12-PEM", "", "DD12.4121.111", "Schurter DD12 power-entry module: C14 inlet + 4 A standard filter (2x1.5 mH CM choke, 100 nF X2, 2x2.2 nF Y2, 1M bleed) + 2-pole fuseholder + 2-pole rocker switch, screw-on A portrait, 6.3 mm QC tabs - USER-LOCKED 2026-10-27 (needs 4301.1401 2-pole drawer + RC320 rear cover + 2x T2A fuse)"),
    "fuse20":  ("FUSE-T2A", "", "0001.2509", "Schurter SPT 5x20 time-lag fuse T2A/250V, 2 pcs fitted in the DD12 2-pole drawer (sized for 115 V operation ~1.3 A draw) - chassis part, no PCB footprint"),
    "min14":   ("MAINS-IN", FP["MIN3H"], "1776511", "Phoenix Contact; RULED 2026-11-20 user - Phoenix MSTB 2,5/3-GF-5,08 HORIZONTAL header, 3-pos 5.08 mm, threaded flange; mate = MSTB 2,5/3-STF-5,08 plug (screw-clamp 0.2-2.5 mm2 = 14-24 AWG, 12 A/250 V); PEM end = insulated FASTON-250 receptacle; horizontal sibling of 1777086 (USER-RULED 2026-10-27, superseded 2026-11-20)"),
    "mov275":  ("TMOV-275", FP["MOV14"], "TMOV14RP275E", "Littelfuse TMOV14RP275E thermally-protected MOV, 275 VAC / 430 V var / 6 kA, 2-lead (internal thermal disconnect, no monitor lead); L-N differential surge clamp - USER-RULED 2026-10-27"),
    "movpe":   ("IsoM5-275", FP["ISO5"], "ISOM5-275-B-L2", "Bourns IsoM5-275 IsoMOV hybrid MOV+GDT, 275 VAC MCOV / 10 kA / <10 uA leakage / ~30 pF; L-PE and N-PE common-mode surge clamp - GDT blocks MOV leakage+aging on the PE legs, fuse-clearing end-of-life; USER-RULED 2026-10-27"),
    "cmc":     ("CM-CHOKE", FP["CMC4"], "RN222-2-02-6M8", "Schaffner RN222-2-02-6M8 CM line choke 2 A / 6.8 mH, ~140 VA @ 115 V ~1.3 A worst-case; USER-LOCKED 2026-10-27 (alt: RN212-2-02-1M8)"),
    "cx2":     ("100n-X2", FP["X2CAP"], "B32922C3104K000", "EPCOS MKP-X2 100 nF / 305 VAC, p15 mm, across the line"),
    "rss":     ("22R-10W", "bfdac:R_Ohmite_TWW_P5.0-7.5mm", "TWW10J22RE", "Ohmite TWW10 ceramic-housed vertical 22 R / 10 W wirewound, 12.5x9x50 mm, 20 AWG leads 5 mm pitch (slotted pads also take 15/20 W at 7.5 mm), 10x rated power for 5 s overload (user 2026-11-29) - soft-start series R"),
    "k5le":    ("G5LE-14-DC5", FP["G5LE"], "G5LE-14-DC5", "Omron SPDT 10 A/250 VAC power relay, 5 V coil ~400 mW: soft-start bypass; pinout per datasheet: COM=1, coil=2/5, NO=3, NC=4 - USER-LOCKED 2026-10-27"),
    "k2rl":    ("G2RL-24-DC5", FP["G2RL"], "G2RL-24-DC5", "Omron DPDT 8 A/250 VAC power relay, 5 V coil ~400 mW: ONE relay does the whole 115/230 primary select; IEC pins A1/A2 coil, 11/12/14 + 21/22/24 = COM/NC/NO - USER-LOCKED 2026-10-27"),
    "recon":   ("68", FP["R1206"], "TNPW120668R0FEEA", "coil economizer series R (R||C pick-kick: at 5 V aux the C kick picks the coil; at ~11 V post-select the coil settles ~rated 5 V)"),
    "s1j":     ("S1J", FP["SMA"], "S1J-13-F", "Diodes Inc 1 A/600 V SMA rectifier: aux bridge legs + coil flyback clamps"),
    "d4148":   ("1N4148W", FP["SOD323"], "1N4148WS-7-F", "select-latch clamp diode, SOD-323"),
    "lm393":   ("LM393A", FP["SOIC8"], "LM393ADR", "voltage-select comparator, wide single supply"),
    "t555":    ("TLC555", FP["SOIC8"], "TLC555CDR", "arm-delay timer ~1.65 s (R 1.5M x C 1u), CMOS 2-15 V"),
    "tlv431":  ("TLV431A", FP["SOT23"], "TLV431AIDBZR", "1.24 V shunt reference for the select threshold; DBZ pinout 1=REF 2=K 3=A"),
    "ao34":    ("AO3400A", FP["SOT23"], "AO3400A", "NMOS low-side coil driver 30 V/5.7 A"),
    "q7":      ("2N7002", FP["SOT23"], "2N7002", "arm-gate FET (holds the select gate low until the 555 times out)"),
    "npn3904": ("MMBT3904", FP["SOT23"], "MMBT3904LT1G", "555-output inverter for the armed node (drives the SS-relay gate)"),
    "xfmr6":   ("XFMR-6VAC", FP["XFMR2"], "PURCHASED OUTSIDE BOM: RN20-2x6V2.5A-TAP", "R-core RN-20 30 VA: 2x6 VAC / 2.5 A secondaries (paralleled per channel), tapped 0/115/230 V primary + SCN screen -> PE - Alibaba R-core; dims/lead gauge/dots VERIFY at receipt"),
    "xfmr9":   ("XFMR-9VAC", FP["XFMR2"], "PURCHASED OUTSIDE BOM: RN10-2x9V0.83A-TAP", "R-core RN-10 15 VA: 2x9 VAC / 0.83 A - S1-S2 = V8P3 feed, S3-S4 = dedicated VSEL_AUX winding - same"),
    "xfmr18":  ("XFMR-18V", FP["XFMR2"], "PURCHASED OUTSIDE BOM: RN-2x18V1.0A-TAP", "R-core 2x18 VAC / 1.0 A (RULED 2026-11-29 user; bench 21.59 VAC no-load @ 121.34 V mains): S1-S2 = coil A -> +16 V bridge, S3-S4 = coil B -> floating -16 V bridge/buck; no centre tap - tapped 0/115/230 V primary + SCN -> PE"),
    "xfconn": ("XF-CONN", FP["MIN4H"], "1776524", "Phoenix Contact; RULED 2026-11-20 user - Phoenix MSTB 2,5/4-GF-5,08 HORIZONTAL header, 4-pos 5.08 mm, threaded flange, 12 A / 320 V - transformer leads, plug parallel to board for edge exit; mate = MSTB 2,5/4-STF-5,08 screw-clamp plug (0.2-2.5 mm2); horizontal sibling of 1777099 (USER-RULED 2026-10-30, superseded by horizontal 2026-11-20)"),
    "smps":   ("PSU-12V", "", "LRS-200-12", "Mean Well LRS-200-12 enclosed AC/DC SMPS, 200 W / +12 V / 17 A, universal 90-264 VAC input (own inrush limiting, no tap-select needed), chassis-mount screw terminals in tub - feeds V12SOM SoM-only rail (bom 17d); USER-RULED 2026-10-30"),
    "smps33": ("PSU-3V3", "", "RS-50-3.3", "Mean Well RS-50-3.3 enclosed AC/DC SMPS, 33 W / +3.3 V / 10 A (50 W-frame; 33 W at 3.3 V, user 2026-11-30), universal 88-264 VAC input (own inrush limiting), chassis-mount screw terminals in tub - dedicated brick for the ENTIRE AP island + the mains-select/staging relay coils (13 x G5LE ~400 mW each = ~5 W worst case at 115 V): +V pins = VAP_IO direct (no VAP5), -V pins = GND_AP return; its I/O isolation floats the GND_AP domain (bom 23); USER-RULED 2026-11-01, bumped RS-25->RS-50 for relay-coil headroom 2026-11-03"),
    "smpsconn": ("XF-CONN", FP["MIN3H"], "1776511", "Phoenix Contact; RULED 2026-11-20 user - Phoenix MSTB 2,5/3-GF-5,08 HORIZONTAL header, 3-pos 5.08 mm, threaded flange - SMPS mains feed (J930) and V12SOM DC harness (J931/32, 3 paralleled 12 A pins per pole); mate = MSTB 2,5/3-STF-5,08; horizontal sibling of 1777086 (USER-RULED 2026-10-30, superseded 2026-11-20)"),
    "csnub":   ("100n", FP["C1206"], "GRM31C5C2A104JA01L", "Murata 100 nF 5 % 100 V C0G 1206 - bridge-diode RC snubber cap (series 22 R across each leg; damps leakage-L / Cj ringing at turn-off; ~39 V worst reverse; replaces non-existent GRM1885C2A104JA01D, user 2026-11-30)"),
    "cbyp100": ("100n", FP["C0805"], "C0805F104K1RACAUTO", "KEMET 100 nF 10 % 100 V X7R 0805 open-mode AEC-Q200 - LMR38010 VIN HF bypass, place at the VIN pin (VIN <= ~39 V; user 2026-11-30)"),
    "rsnub":   ("22", FP["R0603"], "TNPW060322R0FEEA", "bridge-diode RC snubber resistor, 22 R 1%"),
    "c1ut":    ("1u", FP["C0805"], "GRM21BR71C105KA01L", "TLC555 timing cap, X7R 16 V"),
}

# Test-point strategy (progress.md TP mandate + user ruling): (a) analog/high-speed nodes = small SMD pad on the
# shortest stub, never a TH pin in the signal path; (b) clock / cell-drive nodes tapped through a 1k series R;
# (c) rails / references / control = THT hook pads freely; (d) a GND pad sits next to every TP bank.
# All TPs are bare copper (no MPN, in_bom no); the footprint's Reference sits on F.SilkS so every pad is silk-labelled.
TP_FPS = {"pad": "TestPoint:TestPoint_Pad_D2.0mm",
          "tht": "TestPoint:TestPoint_THTPad_2.0x2.0mm_Drill1.0mm"}
TP_DESCR = {"pad": "test point, 2.0 mm round SMD pad (scope-probe size), bare copper, refdes on silk - short-stub probe point (TP rule a/b)",
            "tht": "test point, 2.0 mm THT hook pad, bare copper, refdes on silk - low-Z / DC / control / GND (TP rule c/d)"}

def tp(sh, ref, x, y, dest, kind="tht", value="TP"):
    """One Connector:TestPoint (single pin '1'); place() emits the stub + label / power flag."""
    sh.place("Connector:TestPoint", ref, value, x, y, {"1": dest},
             footprint=TP_FPS[kind], descr=TP_DESCR[kind], in_bom=False)

def tp_stub(sh, ref, rref, x, y, dest, tpnet, ip_):
    """Rule (b) probe: signal net -> 1k series R -> 2.0 mm pad on a local TP_ net (pad is never on the signal path)."""
    k, v = ip_("tp1k")
    sh.place("Device:R", rref, v, x, y, {"1": dest, "2": ("L", tpnet)}, **k)
    tp(sh, ref, x + 22, y, ("L", tpnet), kind="pad")

def build_channel(ch, cell, core, iv, refs, d):
    """One analog channel (ch = "L" / "R"): CELL template, CORE, IV, REFS sheets.  Channel-local global nets get
    a _L/_R suffix (Sheet.chan); SHARED_NETS (rails, REF5/REF5F) do not.  The rails PWR_FLAG table and the REF7050
    chain are one-per-board and drawn on the L sheet only."""
    P = d["params"]
    ncell = d["n_cells"]
    G = lambda n: ("G", n.upper())
    GND = ("GND", "GND")
    H = lambda n: ("H", n)

    # ---------------- cell sheet (deck template, hardware only)
    def cref(prefix, k):
        return ["%s%d" % (prefix, 1000 + 10 * (n + 1) + k) for n in range(ncell)]
    cell.text("One of 64 identical RESCCELL current cells (pivot 2026-12-14, team-approved): sel -> FF1.D (octal 374A unit),"
              " sel -> SN74LVC2G04 inverter -> FF2.D - both FFs are units of the SAME 374A package (4 cells/pkg), so the"
              " clock-to-Q legs match to ~30 ps and the inverter jitter is pre-clock-domain (invisible at the output).", 20, 17)
    cell.text("Q_p -> Rp 2.2k (ERA-6APB222V) -> cas_p; Q_m -> Rm -> cas_m. D arrives POST-MOAT from the XLAT sheet"
              " (ISO6760 isolators; AXC8T245 + base-drive network + BJT cascode all struck). FF/INV power + pkg CLK pin"
              " are on the CORE sheet (per-pkg ferrite island off V_REF_DAC; pkg clock = MCLK{g+1}).", 20, 21)
    def cp(key):
        v, fp, mpn, ds = CELL_PARTS[key]
        return dict(footprint=fp, mpn=mpn, descr=ds), v
    # --- retimer: cell n uses 374A pkg U3((n-1)//4+1) FF units 2j+1 (Q_p) / 2j+2 (Q_m), j = (n-1)%4;
    #     inverter = 2G04 pkg U4((n-1)//2+1) unit (n-1)%2+1.  Shared-package pattern as the old THAT300 tails.
    k, v = cp("ff8")
    ff_refs = ["U13%02d" % (n // 4 + 1) for n in range(ncell)]   # U1301..U1316 (R -> U23xx); 1xxx cell range avoids FPGA-sheet U3xx collisions
    ffp_units = [2 * (n % 4) + 1 for n in range(ncell)]
    ffm_units = [2 * (n % 4) + 2 for n in range(ncell)]
    _dp = ["3", "4", "7", "8", "13", "14", "17", "18"]
    _qp = ["2", "5", "6", "9", "12", "15", "16", "19"]
    cell.place("%s:SN74LVC374A" % LOCALLIB, ff_refs, v, 60, 60,
               {"D": H("D"), "Q": ("L", "QP")}, unit=ffp_units, deckname="FFpN",
               pinmap=[{"D": _dp[u - 1], "Q": _qp[u - 1]} for u in ffp_units], **k)
    cell.place("%s:SN74LVC374A" % LOCALLIB, ff_refs, v, 140, 60,
               {"D": ("L", "DIN"), "Q": ("L", "QM")}, unit=ffm_units, deckname="FFmN",
               pinmap=[{"D": _dp[u - 1], "Q": _qp[u - 1]} for u in ffm_units], **k)
    k, v = cp("inv2")
    inv_refs = ["U14%02d" % (n // 2 + 1) for n in range(ncell)]   # U1401..U1432 (R -> U24xx)
    inv_units = [n % 2 + 1 for n in range(ncell)]
    _inva = {"1": "1", "2": "3"}; _invy = {"1": "6", "2": "4"}
    cell.place("%s:SN74LVC2G04" % LOCALLIB, inv_refs, v, 40, 90,
               {"A": H("D"), "Y": ("L", "DIN")}, unit=inv_units, deckname="INVN",
               pinmap=[{"A": _inva[str(u)], "Y": _invy[str(u)]} for u in inv_units], **k)
    # --- cell resistors: Q_p -> Rp -> cas_p, Q_m -> Rm -> cas_m
    k, v = cp("rcell")
    cell.place("Device:R", cref("R", 1), v, 60, 110, {"1": ("L", "QP"), "2": G("cas_p")}, deckname="RpN", **k)
    cell.place("Device:R", cref("R", 2), v, 140, 110, {"1": ("L", "QM"), "2": G("cas_m")}, deckname="RmN", **k)

    # ---------------- core sheet  (RESCELL 2026-12-14: cascode/replica/padding/bus/reference all struck;
    #   this sheet now hosts the shared-package support for the cell array: per-374A-pkg power unit,
    #   ferrite island + decap off V_REF_DAC, the two 2G04 inverter power units, and the pkg group clock)
    core.text("CELL-ARRAY SUPPORT (rescell 2026-12-14): each 374A pkg (cells 4g+1..4g+4) gets a ferrite island"
              " VCC_FF_g off V_REF_DAC powering the pkg's 8 FFs ONLY (the 2x SN74LVC2G04 inverters run off V33FF_x - keeps sel-correlated switching off the reference). Pkg CLK ="
              " MCLK{g+1} (leaf-struck tree: root + 2 leaves = 16 lines/ch). OE -> GND.", 20, 17)
    core.text("Struck blocks (old cascode plant): Si1555DL M5/M6, QR 2SA1036K, Rsh/Csh/Re, Mpad/Rpad/Cpadb,"
              " C_bus/R_bleed, R_bias/C_q4, THAT300 substrates. The d5 pi-filter lives on IV (unchanged).", 20, 21)
    def kp(key):
        v, fp, mpn, ds = CELL_PARTS[key] if key in CELL_PARTS else CORE_PARTS[key]
        return dict(footprint=fp, mpn=mpn, descr=ds), v
    # per-package islands: 374A power unit (unit 9) + 2x 2G04 power units (unit 3) + FB + C
    for g in range(ncell // 4):
        x, y = 40 + 140 * (g % 4), 60 + 60 * (g // 4)
        isle = ("L", "VCCFF_G%02d" % (g + 1))
        k, v = cp("ff8")
        core.place("%s:SN74LVC374A" % LOCALLIB, "U13%02d" % (g + 1), v, x, y,
                   {"VCC": isle, "GND": GND, "~{OE}": GND, "CLK": G("MCLK%02d" % (g + 1))},
                   unit=9, **k)
        k, v = cp("inv2")
        # 2026-12-15 schematic review fix: pre-clock 2G04 inverters switch signal-dependently
        # -> power them off V33FF_x (post-moat ISO6760 B-side rail), NOT the precision
        # VCCFF_Gxx ferrite island (keeps data-correlated spikes off V_REF_DAC).
        core.place("%s:SN74LVC2G04" % LOCALLIB, "U14%02d" % (2 * g + 1), v, x - 20, y + 20,
                   {"VCC": G("V33FF"), "GND": GND}, unit=3, **k)
        core.place("%s:SN74LVC2G04" % LOCALLIB, "U14%02d" % (2 * g + 2), v, x + 20, y + 20,
                   {"VCC": G("V33FF"), "GND": GND}, unit=3, **k)
        k, v = cp("fb")
        core.place("Device:FerriteBead", "FB13%02d" % (g + 1), v, x - 40, y,
                   {"1": G("vref_dac"), "2": isle}, **k)
        k, v = cp("cff")
        core.place("Device:C", "C13%02d" % (g + 1), v, x - 40, y + 20,
                   {"1": isle, "2": GND}, **k)

    # ---------------- I/V + V sheet (REV B: bfdac_analog_iv_v_revB.kicad_sch, user spec)
    #   Fully differential dual-stage: Block1 pi-filter -> Block2 composite TIA (137 foil / 3.9n,
    #   Bessel pole-1 297.9 kHz) -> Block3 MFB V-stage (2nd-order Bessel 344 kHz Q=0.698, unity
    #   inverting, strips +1.65 V CM) -> Block4 relay/XLR (OUT sheet). Block5 ratiometric bias
    #   (V_VG = VREF_DAC/2 = +1.650 V; V_REF_V = V_VG/2 = +0.825 V). Block6 U616 ADA4522-2 split-axis
    #   servos.
    iv.text("REV B (bfdac_analog_iv_v_revB): fully differential dual-stage I/V + V. Block1 pi-filter 22n|500n 2929SQ||22R|2.2n|15R+1n (values locked 2026-12-15);"
            " Block2 TIA: OPA1612 pkg/leg (A+B paralleled NPAR=2 via 10R ballasts) + BUF634A BW->N15A, R_f 137 R thin-film bring-up (production: Bulk Metal Foil same value), C_f 3.9n C0G (297.9 kHz Bessel pole-1) -> IV_P/M"
            " (+1.65 V CM, +-4.285 Vpk SE). Block3 MFB: 560 in / 210 series / 560 fb, 2.7n shunt, 560p+120p split fb = 680p eff (f0 342.5 kHz, Q 0.697, unity inverting - strips +1.65 V CM,"
            " -98 dB @ 6.144 MHz) -> OUT_P/M. Block4 (OUT sheet): 24.9R + K4 DPDT + XLR, 220 pF shunts.", 20, 17)
    iv.text("Block5 bias: U101 OPA1612 - A: VREF_DAC/2 -> V_VG (fp 3.2 Hz), B: V_VG/2 -> V_REF_V (C103 film, fp 31.8 Hz, servo-trimmed). Block6 U616 ADA4522-2 split-axis servos:"
            " A = CM integrator (R616/617 100k from OUT_P/M, C616 1u film) -> R618 200k into VREF_V_MID (fc 0.159 Hz, PM 89.7, +-675 mV); B = symmetric diff integrator"
            " (R619/620 332k, C617/618 1u film) -> R621 100k into VSUM_P, R622 100k VSUM_M->V_REF_V RF match (f_hp 0.00317 Hz, +-89 mV). Sense taps pre-relay = closed while muted."
            " R105/R106 10 R buffer isolation (outnet pattern; doc lists none - added for the 4.7 uF output caps, verify vs dropin deck).", 20, 21)
    def ip(key, value=None, code=None):
        v, fp, mpn, ds = IV_PARTS[key]
        if key == "rp01":
            mpn, _grade = precision_r(value, code)
        elif "%s" in mpn and (code or value):
            mpn = mpn % (code or value)
        if value is not None:
            v = value
        return dict(footprint=fp, mpn=mpn, descr=ds), v
    for side, y, n in (("p", 60, 1), ("m", 130, 2)):
        S = side.upper()
        # --- Block 1: RTZ pi-filter (values LOCKED 2026-12-15: 22n at cas_, 500n 2929SQ air-core || 22R,
        #     2.2n at col_, 15R+1nF snubber). Doc refdes: C111/112, L101/102, R111/112, C113/114, C115/116, R113/114.
        k, v = ip("ccol")
        iv.place("Device:C", "C%d" % (n + 150), v, 25, y, {"1": G("cas_" + side), "2": GND}, deckname="C_col_" + side, **k)
        k, v = ip("liso")
        iv.place("Device:L", "L%d" % (n + 100), v, 36, y, {"1": G("cas_" + side), "2": G("col_" + side)}, deckname="L_iso_" + side, **k)
        k, v = ip("rdamp")
        iv.place("Device:R", "R%d" % (n + 110), v, 36, y + 16, {"1": G("cas_" + side), "2": G("col_" + side)}, deckname="R_damp_" + side, **k)
        k, v = ip("ccol2")
        iv.place("Device:C", "C%d" % (n + 152), v, 48, y, {"1": G("col_" + side), "2": GND}, deckname="C_col2_" + side, **k)
        k, v = ip("csnub")
        iv.place("Device:C", "C%d" % (n + 154), v, 48, y + 16, {"1": G("col_" + side), "2": ("L", "CSNB_" + S)}, deckname="C_snub_" + side, **k)
        k, v = ip("rsnub")
        iv.place("Device:R", "R%d" % (n + 112), v, 60, y + 16, {"1": ("L", "CSNB_" + S), "2": GND}, deckname="R_snub_" + side, **k)
        # --- Block 2: Stage-1 composite TIA -> IV_P/IV_M (doc: R201/202 137 foil, C201/202 3.9n,
        #     U201/202 OPA1612 A+B paralleled (NPAR=2 always-on, user ruling) via R203-206 10R ballasts
        #     -> OA_P/M, U203/204 BUF634A in loop).
        k, v = ip("rff")
        iv.place("Device:R", "R%d" % (n + 200), v, 120, y - 10, {"1": ("L", "IV_" + S), "2": G("col_" + side)}, deckname="R_f_" + side, **k)
        k, v = ip("c39n")
        iv.place("Device:C", "C%d" % (n + 200), v, 140, y - 10, {"1": ("L", "IV_" + S), "2": G("col_" + side)}, deckname="C_f_" + side, **k)
        k, v = ip("opamp")
        iv.place("Amplifier_Operational:OPA1612AxD", "U%d" % (n + 200), v, 100, y + 10,
                 {"-": G("col_" + side), "+": G("v_vg"), "1": ("L", "OAA_" + S)}, unit=1, **k)
        iv.place("Amplifier_Operational:OPA1612AxD", "U%d" % (n + 200), v, 100, y + 35,
                 {"V+": G("p15a"), "V-": G("n15a")}, unit=3, **k)
        iv.place("Amplifier_Operational:OPA1612AxD", "U%d" % (n + 200), v, 60, y + 35,
                 {"-": G("col_" + side), "+": G("v_vg"), "7": ("L", "OAB_" + S)}, unit=2, **k)
        k, v = ip("roab")
        iv.place("Device:R", "R%d" % (n + 202), v, 130, y + 10,
                 {"1": ("L", "OAA_" + S), "2": ("L", "OA_" + S)}, deckname="R_oab_a_" + side, **k)
        iv.place("Device:R", "R%d" % (n + 204), v, 85, y + 35,
                 {"1": ("L", "OAB_" + S), "2": ("L", "OA_" + S)}, deckname="R_oab_b_" + side, **k)
        k, v = ip("buf")
        iv.place("Amplifier_Buffer:BUF634AxD", "U%d" % (n + 202), v, 160, y + 10,
                 {"V_{IN}": ("L", "OA_" + S), "6": ("L", "IV_" + S), "V+": G("p15a"), "V-": G("n15a"), "BW": G("n15a"),
                  "NC": ("NC", "")}, **k)
        # --- Block 3: Stage-2 MFB 2nd-order Bessel (foil-native rescale, user ruling: R301/302 560 in IV->A,
        #     C301/302 2.7n A->GND, R303/304 210 A->VSUM, R305/306 560 OUT->A (MFB fb R), C303/304 560p OUT->VSUM,
        #     C305/306 120p OAV->VSUM HF lead, U301/302 A+B paralleled (NPAR=2) via R380-383 ballasts
        #     -> OAV_P/M, U303/304 BUF634A) -> OUT_P/M, f0 342.6 kHz Q 0.701 (doc 344 kHz / 0.698). Gain -1.0.
        k, v = ip("rmfb")
        iv.place("Device:R", "R%d" % (n + 390), v, 185, y, {"1": ("L", "IV_" + S), "2": ("L", "A_" + S)}, deckname="R_mfb_in_" + side, **k)
        k, v = ip("c2n7")
        iv.place("Device:C", "C%d" % (n + 390), v, 200, y + 10, {"1": ("L", "A_" + S), "2": GND}, deckname="C_mfb_sh_" + side, **k)
        k, v = ip("rmfbs")
        iv.place("Device:R", "R%d" % (n + 392), v, 215, y, {"1": ("L", "A_" + S), "2": ("L", "VSUM_" + S)}, deckname="R_mfb_s_" + side, **k)
        k, v = ip("rmfb")
        iv.place("Device:R", "R%d" % (n + 394), v, 215, y - 20, {"1": G("out_" + side), "2": ("L", "A_" + S)}, deckname="R_mfb_fb_" + side, **k)
        k, v = ip("c560p")
        iv.place("Device:C", "C%d" % (n + 392), v, 235, y - 12, {"1": G("out_" + side), "2": ("L", "VSUM_" + S)}, deckname="C_mfb_fb_" + side, **k)
        k, v = ip("c120p")
        iv.place("Device:C", "C%d" % (n + 394), v, 255, y - 12, {"1": ("L", "OAV_" + S), "2": ("L", "VSUM_" + S)}, deckname="C_mfb_hf_" + side, **k)
        k, v = ip("opamp")
        iv.place("Amplifier_Operational:OPA1612AxD", "U%d" % (n + 390), v, 245, y + 10,
                 {"-": ("L", "VSUM_" + S), "+": G("v_ref_v"), "1": ("L", "OVA_" + S)}, unit=1, **k)
        iv.place("Amplifier_Operational:OPA1612AxD", "U%d" % (n + 390), v, 245, y + 35,
                 {"V+": G("p15a"), "V-": G("n15a")}, unit=3, **k)
        iv.place("Amplifier_Operational:OPA1612AxD", "U%d" % (n + 390), v, 205, y + 35,
                 {"-": ("L", "VSUM_" + S), "+": G("v_ref_v"), "7": ("L", "OVB_" + S)}, unit=2, **k)
        k, v = ip("roab")
        iv.place("Device:R", "R%d" % (n + 379), v, 270, y + 10,
                 {"1": ("L", "OVA_" + S), "2": ("L", "OAV_" + S)}, deckname="R_mfb_oab_a_" + side, **k)
        iv.place("Device:R", "R%d" % (n + 381), v, 225, y + 35,
                 {"1": ("L", "OVB_" + S), "2": ("L", "OAV_" + S)}, deckname="R_mfb_oab_b_" + side, **k)
        k, v = ip("buf")
        iv.place("Amplifier_Buffer:BUF634AxD", "U%d" % (n + 392), v, 295, y + 10,
                 {"V_{IN}": ("L", "OAV_" + S), "6": G("out_" + side), "V+": G("p15a"), "V-": G("n15a"), "BW": G("n15a"),
                  "NC": ("NC", "")}, **k)
        # --- Block 7: 10 uF X7R rail->GND per rail (2x P15A + 2x N15A per side = one pair per BUF634A;
        #     rail-to-rail struck per review: 30 VDC bias halves X7R derating + couples rail noise).
        #     >= 17 mm vertical pitch - vertical caps span +-6.35 mm, 10 mm pitch shorted stubs (review Blocker 2).
        k10, v10 = ip("cset50")
        k10["descr"] = "10 uF 50 V X7R 1210 rail->GND bulk decoupling at the OPA1612/BUF634A groups (4x P15A + 4x N15A per channel; ~5 uF+ effective at 15 V bias)"
        k, v = ip("cdec")
        for j in range(4):
            cx = 320 + 16 * j
            iv.place("Device:C", "C%d" % (666 + (n - 1) * 4 + j), v10, cx, y + 18,
                     {"1": G("p15a" if j < 2 else "n15a"), "2": GND}, **k10)
            iv.place("Device:C", "C%d" % (n * 10 + 48 + j * 2), v, cx, y + 36, {"1": G("p15a"), "2": GND}, **k)
            iv.place("Device:C", "C%d" % (n * 10 + 49 + j * 2), v, cx, y + 54, {"1": G("n15a"), "2": GND}, **k)

    # --- Block 5: ratiometric bias (doc: R101-104 10k 0.05 %, C101 10u, C102/C104 4.7u, C103 1u film, U101 OPA1612).
    #     A: VREF_DAC/2 -> V_VG = +1.650 V (Stage-1 +pins);  B: V_VG/2 -> V_REF_V = +0.825 V (Stage-2 +pins).
    k, v = ip("rp01", "10k", "1002")
    iv.place("Device:R", "R101", v, 20, 200, {"1": G("vref_dac"), "2": ("L", "VVG_SET")}, deckname="R_vg1", **k)
    iv.place("Device:R", "R102", v, 20, 215, {"1": ("L", "VVG_SET"), "2": GND}, deckname="R_vg2", **k)
    iv.place("Device:R", "R103", v, 20, 245, {"1": G("v_vg"), "2": ("L", "VREF_V_MID")}, deckname="R_rv1", **k)
    iv.place("Device:R", "R104", v, 20, 260, {"1": ("L", "VREF_V_MID"), "2": GND}, deckname="R_rv2", **k)
    k, v = ip("roab")
    iv.place("Device:R", "R105", v, 60, 200, {"1": ("L", "VVG_BUF"), "2": G("v_vg")}, deckname="R_vg_out", **k)
    iv.place("Device:R", "R106", v, 60, 245, {"1": ("L", "VREF_V_BUF"), "2": G("v_ref_v")}, deckname="R_rv_out", **k)
    k, v = ip("cldo")
    iv.place("Device:C", "C101", v, 32, 215, {"1": ("L", "VVG_SET"), "2": GND}, deckname="C_vg_flt", **k)
    k, v = ip("cfilm")
    iv.place("Device:C", "C103", v, 32, 260, {"1": ("L", "VREF_V_MID"), "2": GND}, deckname="C_rv_flt", **k)
    k, v = ip("c4u7")
    iv.place("Device:C", "C102", v, 72, 215, {"1": G("v_vg"), "2": GND}, deckname="C_vg_out", **k)
    iv.place("Device:C", "C104", v, 72, 260, {"1": G("v_ref_v"), "2": GND}, deckname="C_rv_out", **k)
    k, v = ip("opamp")
    k["descr"] = "ratiometric bias buffers: A = V_VG buffer (VREF_DAC/2 -> +1.650 V), B = V_REF_V buffer (V_VG/2 -> +0.825 V); independent halves, DRG WSON-8 thermal pad tied to V- (bom 4)"
    iv.place("Amplifier_Operational:OPA1612AxD", "U101", v, 45, 200,
             {"-": ("L", "VVG_BUF"), "+": ("L", "VVG_SET"), "1": ("L", "VVG_BUF")}, unit=1, **k)
    iv.place("Amplifier_Operational:OPA1612AxD", "U101", v, 45, 245,
             {"-": ("L", "VREF_V_BUF"), "+": ("L", "VREF_V_MID"), "7": ("L", "VREF_V_BUF")}, unit=2, **k)
    iv.place("Amplifier_Operational:OPA1612AxD", "U101", v, 45, 225,
             {"V+": G("p15a"), "V-": G("n15a")}, unit=3, **k)

    # --- Block 6: U616 ADA4522-2 split-axis servos (>=14 mm X & >=15 mm Y clearance everywhere) ---
    #     A (unit1): CM integrator R616/617 100k OUT_P/M -> SRV_CM, C616 1u film fb; inject R618 200k -> VREF_V_MID.
    #     B (unit2): symmetric diff integrator R619 332k OUT_P->(+) + C617 1u->GND; R620 332k OUT_M->(-) + C618 1u->out;
    #        inject R621 100k -> VSUM_P; R622 100k VSUM_M -> V_REF_V (RF impedance match).
    #     (doc refdes U501/R501-507/C501-503 -> 6xx here: the CTRL sheet owns the 5xx block)
    k, v = ip("rp01", "100k", "1003")
    iv.place("Device:R", "R616", v, 95, 200, {"1": G("out_p"), "2": ("L", "SRV_CM")}, deckname="R_srv_p", **k)
    iv.place("Device:R", "R617", v, 95, 218, {"1": G("out_m"), "2": ("L", "SRV_CM")}, deckname="R_srv_m", **k)
    k, v = ip("cfilm")
    iv.place("Device:C", "C616", v, 115, 200, {"1": ("L", "SRV_CM_OUT"), "2": ("L", "SRV_CM")}, deckname="C_srv_cm", **k)
    k, v = ip("rp01", "200k", "2003")
    iv.place("Device:R", "R618", v, 115, 218, {"1": ("L", "SRV_CM_OUT"), "2": ("L", "VREF_V_MID")}, deckname="R_srv_inj", **k)
    k, v = ip("rp01", "332k", "3323")
    iv.place("Device:R", "R619", v, 170, 200, {"1": G("out_p"), "2": ("L", "SRV_DP")}, deckname="R_sdv_p", **k)
    iv.place("Device:R", "R620", v, 170, 218, {"1": G("out_m"), "2": ("L", "SRV_DM")}, deckname="R_sdv_m", **k)
    k, v = ip("cfilm")
    iv.place("Device:C", "C617", v, 190, 200, {"1": ("L", "SRV_DP"), "2": GND}, deckname="C_sdv_p", **k)
    iv.place("Device:C", "C618", v, 190, 218, {"1": ("L", "SRV_D_OUT"), "2": ("L", "SRV_DM")}, deckname="C_sdv_m", **k)
    k, v = ip("rp01", "100k", "1003")
    iv.place("Device:R", "R621", v, 245, 200, {"1": ("L", "SRV_D_OUT"), "2": ("L", "VSUM_P")}, deckname="R_sdv_inj", **k)
    iv.place("Device:R", "R622", v, 245, 218, {"1": ("L", "VSUM_M"), "2": G("v_ref_v")}, deckname="R_sdv_bal", **k)
    k, v = ip("servo")
    iv.place(LOCALLIB + ":ADA4522-2ARZ", "U616", v, 140, 205,
             {"-": ("L", "SRV_CM"), "+": GND, "1": ("L", "SRV_CM_OUT")}, unit=1, **k)
    iv.place(LOCALLIB + ":ADA4522-2ARZ", "U616", v, 215, 205,
             {"-": ("L", "SRV_DM"), "+": ("L", "SRV_DP"), "7": ("L", "SRV_D_OUT")}, unit=2, **k)
    iv.place(LOCALLIB + ":ADA4522-2ARZ", "U616", v, 170, 250,
             {"V+": G("p15a"), "V-": G("n15a")}, unit=3, **k)
    k, v = ip("cdec")
    iv.place("Device:C", "C105", v, 80, 230, {"1": G("p15a"), "2": GND}, **k)
    iv.place("Device:C", "C106", v, 80, 248, {"1": G("n15a"), "2": GND}, **k)
    iv.place("Device:C", "C697", v, 265, 230, {"1": G("p15a"), "2": GND}, **k)
    iv.place("Device:C", "C698", v, 265, 248, {"1": G("n15a"), "2": GND}, **k)

    # --- R_ld 2.2k defined-load across OUT_P/M (rescell dead-key resolved, user ruling 2026-12-16:
    #     RG2012L 0.01 %/2 ppm 0805; 6 Vrms FS -> 17 mW, sustained max-code -> 44 mW = ~35 % rating)
    k, v = ip("rld")
    iv.place("Device:R", "R690", v, 300, 290, {"1": G("out_p"), "2": G("out_m")}, deckname="R_ld", **k)

    # --- I/V test points (progress.md TP mandate): rails/references on THT hook pads, OUT_P/M on 1.0 mm SMD pads,
    # summing nodes COL_P/COL_M through 1k isolation stubs (rule b).  GND pads beside the bank.
    iv.text("PER-CELL TEST: COL_P/COL_M taps on EACH channel are through 1k (reduced, not zero loading). Use low-C active probes;"
            " no 50-ohm termination. Measure cell weight from baseline/test delta at OUT_P/M pre-relay; summing taps check compliance/settling."
            " Place each tap's GND pad beside its probe pad on PCB; keep node-side stubs short.", 250, 24)
    # --- I/V test points (moved clear of U393/U394 & Block 7 decoupling onto x=395..450) ---
    for i, (net, kind) in enumerate((("vref_dac", "tht"), ("p16a", "tht"), ("n15a", "tht"), ("p15a", "tht"),
                                    ("v_vg", "tht"), ("v_ref_v", "tht"), ("out_p", "pad"), ("out_m", "pad"))):
        tp(iv, "TP98%d" % i, 415, 40 + 26 * i, G(net), kind=kind)
    tp_stub(iv, "TP988", "R688", 395, 40 + 26 * 8, G("col_p"), "TP_COLP", ip)
    tp_stub(iv, "TP989", "R689", 395, 40 + 26 * 9, G("col_m"), "TP_COLM", ip)
    tp(iv, "TP994", 445, 40 + 26 * 8, GND, kind="pad", value="COLP_GND")
    tp(iv, "TP995", 445, 40 + 26 * 9, GND, kind="pad", value="COLM_GND")
    tp(iv, "TP996", 415, 40 + 26 * 10, GND)
    tp(iv, "TP997", 445, 40 + 26 * 10, GND)

    # --- Servo + stage-interior test points (user-approved 2026-12-11): the U616 servo loop
    #     had zero probe access - integrator outputs (rail/drift check), input pins
    #     (chopper-spur bench measurement), TIA output and stage-2 pre-buffer nodes
    #     (stage isolation), VSUM junctions via 1k stubs (rule b, same as COL taps).
    #     CAS_P/CAS_M deliberately omitted: the pi-filter cap pads serve as probe taps.
    tp(iv, "TP955", 475, 40, ("L", "SRV_D_OUT"), kind="tht")
    tp(iv, "TP956", 475, 66, ("L", "SRV_CM_OUT"), kind="tht")
    tp(iv, "TP957", 475, 92, ("L", "SRV_DP"), kind="pad")
    tp(iv, "TP958", 475, 118, ("L", "SRV_DM"), kind="pad")
    tp(iv, "TP959", 475, 144, ("L", "SRV_CM"), kind="pad")
    tp(iv, "TP960", 475, 170, ("L", "VREF_V_MID"), kind="tht")
    tp(iv, "TP961", 475, 196, ("L", "OA_P"), kind="pad")
    tp(iv, "TP962", 475, 222, ("L", "OA_M"), kind="pad")
    tp(iv, "TP963", 475, 248, ("L", "OAV_P"), kind="pad")
    tp(iv, "TP964", 475, 274, ("L", "OAV_M"), kind="pad")
    tp_stub(iv, "TP965", "R691", 475, 300, ("L", "VSUM_P"), "TP_VSUMP", ip)
    tp_stub(iv, "TP966", "R692", 475, 326, ("L", "VSUM_M"), "TP_VSUMM", ip)

    # ---------------- refs sheet: rail inputs (PWR_FLAG table) + realised references / biases (bom 9, 2026-10-06)
    refs.text("RAILS: DUAL-MONO POL (user rulings 2026-10-12, bom 17(m3)) - every POL LDO sits on the sheet it powers; only the pre-reg entry is on"
              " the POWER sheet. This sheet carries the %s-channel housekeeping LDOs: P15A_%s (U909), N15A_%s (U910), V_REF_DAC_%s (U912, +3.3 V cell-FF/INV rail)."
              " STRUCK 2026-12-14 (rescell): VEE15 (U911), VE1 (U906), P5A (U908), V_ROFF (was on IV). V33CLK on CLKR; V33FF on XLAT; V33D on CTRL; V33RLY on OUT."
              % (ch, ch, ch, ch), 20, 17)
    refs.text("REFERENCE (REV B): V_VG = VREF_DAC/2 = +1.650 V and V_REF_V = V_VG/2 = +0.825 V are generated on the IV_V sheet (Block 5, U101) -"
              " global nets V_VG_%s / V_REF_V_%s are sourced there; this sheet keeps only the TP. REF5F chain (U901/U902-A, one per board) stays"
              " stuffed - review item: no rescell consumer." % (ch, ch), 20, 21)
    refs.text("STRUCK with the cascode plant: CASB2 servo (was U902-B), VREF (U903-B), VFR servo (U904-A/Q901), VCM class-A (U904-B/Q903-905),"
              " VE1 set amp (U905-A) + VB1 compensator (U905-B/Q902), PADB servo (U907). VEE15/VE1/P5A/V_ROFF rails and their LDOs are gone too.", 20, 25)
    # PWR_FLAG table (L sheet only, shared nets): flags for rails driven by connectors/LDOs elsewhere so
    # ERC sees an intentional source.  Per-channel POL nets (P15A_L etc.) are LDO-driven -> no flag needed.
    rails = [] if ch != "L" else [
             # V8P3 is driven directly by U7901's power_out pin on PREREG -> no flag.  P16A/N16A are fed by
             # the U7801-U7812 banks THROUGH the ~20 mR ballast Rs (passive), so ERC needs a flag here.
             ("P16A", "+16.2 V pre-reg from the power tube -> +15 V-class LT3045/LT3094 POLs; in at J603/J604 stackers (U7801-U7806 6x LT3045 on PREREG via ballast Rs)", False),
             ("N16A", "-16.2 V pre-reg -> -15 V-class LT3094 POLs (N15A, VEE15); in at J603/J604 stackers (U7807-U7812 6x LT3094 on PREREG via ballast Rs)", False),
             ("V8P3", "+8.3 V pre-reg -> VE1 LT3045s (per channel); in at J603/J604 stackers (driven: U7901 TPS7A4501 on PREREG)", True),
             # V4P3_LA/LB/RA/RB are driven by the TPS7A4501s on the PREREG sheet (power_out pins in-project):
             # PWR_FLAGs here would be ERC power_out conflicts - no flag entries (bom 17n).
             ("GND", "analog ground reference", False),
             ("V18", "1.8 V translator A-side + PG_ALL pull-up, supplied by the SoM (VCCIO_64/65, VCCIO_69/70/71, VCCO_90_91_93_94 outputs) - not generated on this board", False),
             # V33D/V33CLK/V33FF/V33RLY have on-board LDO drivers now (U512/U340/U460/U603): a PWR_FLAG on
             # those nets is an ERC pin_to_pin error (power_out vs power_out) - they must NOT be flagged.
             ("V12SOM", "+12 V SoM feed, SoM-only (switcher, 15 A planning figure) - Conn1/J506 PCIe x16 20-contact bank on side A with GND returns; see docs/PCIE_PIN_ASSIGNMENTS.md", False),
             ("VAP_IO", "AP-island 3.3 V: PS901 RS-50-3.3 SMPS -> J854 on the AP sheet (flagged there) - powers XMOS + AP + AP-side isolators", True),
             ("GND_AP", "AP-side ground (isolated domain)", False)]
    for i, (nm_, desc, driven) in enumerate(rails):
        x, y = (snap(30), snap(45 + 10 * i)) if i < 7 else (snap(330), snap(45 + 10 * (i - 7)))
        if not driven:
            refs.power("power:PWR_FLAG", "PWR_FLAG", x, y, "#FLG")
            refs.wire(x, y, x, y + 2.54)
            refs.label(nm_, x, y + 2.54, 0, "G")
        else:
            refs.text(nm_, x, y + 2.54)
        refs.text(desc, x + 15, y + 3)

    def rp(key, value=None, code=None):
        v, fp, mpn, ds = REFS_PARTS[key]
        if key == "rp01":
            mpn, grade = precision_r(value, code)
            ds = "%s - %s" % (ds, grade)
        elif key == "acas":
            mpn = mpn % tuple(sorted(code, key=lambda c: int(c[:3]) * 10 ** int(c[3])))
        elif code is not None:
            mpn = mpn % code if isinstance(code, str) else mpn % tuple(code)
        return dict(footprint=fp, mpn=mpn, descr=ds), (value if value is not None else v)
    def acas_pins(arr, hi, mid, lo):
        """ACAS divider pins: R1 <= R2 per the ordering code, so the larger leg goes on R2."""
        top, bot = (int(c[:3]) * 10 ** int(c[3]) for c in arr)
        t, b = ("R2", "R1") if top > bot else ("R1", "R2")
        return {t + ".1": hi, t + ".2": mid, b + ".1": mid, b + ".2": lo,
                "R3.1": ("NC", ""), "R3.2": ("NC", ""), "R4.1": ("NC", ""), "R4.2": ("NC", "")}
    def dual(ref, x, y, key, a, b, rails=("p15a", "n15a")):
        """Place a dual op-amp: a/b = (-, +, out) nets for units 1/2, unit 3 = supplies + 100n each."""
        k, v = rp(key)
        refs.place("Amplifier_Operational:%s" % ("OPA1656ID" if key.startswith("fet") else "OPA1612AxD"), ref, v, x, y,
                   {"-": a[0], "+": a[1], "1": a[2]}, unit=1, **k)
        refs.place("Amplifier_Operational:%s" % ("OPA1656ID" if key.startswith("fet") else "OPA1612AxD"), ref, v, x, y + 25,
                   {"-": b[0], "+": b[1], "7": b[2]}, unit=2, **k)
        refs.place("Amplifier_Operational:%s" % ("OPA1656ID" if key.startswith("fet") else "OPA1612AxD"), ref, v, x + 25, y + 12,
                   {"V+": G(rails[0]), "V-": G(rails[1])}, unit=3, **k)
        k, v = rp("c100n")
        n = int(ref[1:])
        refs.place("Device:C", "C%d" % (n * 10 + 1), v, x + 40, y + 5, {"1": G(rails[0]), "2": GND}, **k)
        refs.place("Device:C", "C%d" % (n * 10 + 2), v, x + 40, y + 20, {"1": G(rails[1]), "2": GND}, **k)
    def divider(refno, x, y, top, bot, node, arr=None, src="ref5f"):
        """REF5F -> top -> node -> bot -> GND.  arr = (R1code, R2code) -> one ACAS array (R1/R2 used, R3/R4 NC)."""
        if arr:
            k, v = rp("acas", "%s/%s" % (top, bot), arr)
            refs.place("Device:R_Pack04", "RN%d" % refno, v, x, y, acas_pins(arr, G(src), ("L", node), GND), **k)
        else:
            k, v = rp("rp01", top, RG(top))
            refs.place("Device:R", "R%d" % refno, v, x, y, {"1": G(src), "2": ("L", node)}, **k)
            k, v = rp("rp01", bot, RG(bot))
            refs.place("Device:R", "R%d" % (refno + 1), v, x, y + 12, {"1": ("L", node), "2": GND}, **k)
    def outnet(refno, x, y, src, dest):
        """buffer output -> 10 R -> dest (global) with 47u UKL + 1u C0G."""
        k, v = rp("rser")
        refs.place("Device:R", "R%d" % refno, v, x, y, {"1": ("L", src), "2": G(dest)}, **k)
        k, v = rp("cout")
        refs.place("Device:C_Polarized", "C%d" % refno, v, x + 12, y + 8, {"1": G(dest), "2": GND}, **k)
        k, v = rp("c1u")
        refs.place("Device:C", "C%d" % (refno + 1), v, x + 22, y + 8, {"1": G(dest), "2": GND}, **k)

    # --- U901 REF7050 + filter + FET buffer (REF5 -> REF5RC -> REF5F): ONE PER BOARD, drawn on the L sheet (derived req. 6)
    if ch == "L":
        k, v = rp("ref")
        refs.place("%s:REF7050" % LOCALLIB, "U901", v, 60, 150,
                   {"VIN": ("L", "REF_VIN"), "EN": ("L", "REF_VIN"), "GND": GND, "OUTF": G("ref5"), "OUTS": G("ref5")}, **k)
        k, v = rp("rin");    refs.place("Device:R", "R901", v, 30, 140, {"1": G("p15a"), "2": ("L", "REF_VIN")}, **k)
        fx, fy = snap(80), snap(130)
        refs.power("power:PWR_FLAG", "PWR_FLAG", fx, fy, "#FLG"); refs.wire(fx, fy, fx, fy + 2.54); refs.label("REF_VIN", fx, fy + 2.54, 0, "L")
        k, v = rp("crefin"); refs.place("Device:C", "C901", v, 40, 165, {"1": ("L", "REF_VIN"), "2": GND}, **k)
        k, v = rp("c100n");  refs.place("Device:C", "C902", v, 50, 165, {"1": ("L", "REF_VIN"), "2": GND}, **k)
        k, v = rp("crefo");  refs.place("Device:C", "C903", v, 90, 165, {"1": G("ref5"), "2": GND}, **k)
        k, v = rp("rrc");    refs.place("Device:R", "R902", v, 105, 150, {"1": G("ref5"), "2": ("L", "REF5RC")}, **k)
        k, v = rp("crc");    refs.place("Device:C", "C904", v, 115, 165, {"1": ("L", "REF5RC"), "2": GND}, **k)
        # U902: A = REF5F buffer (kept stuffed - review: no rescell consumer); B = spare follower to GND (CASB2 servo struck)
        dual("U902", 140, 150, "fetamp", (G("ref5f"), ("L", "REF5RC"), G("ref5f")),
             (("L", "SPARE_B"), GND, ("L", "SPARE_B")))
    else:
        refs.text("R channel: REF5F comes from the L REFS sheet (U901 REF7050 + U902A buffer, one per board - derived req. 6); rails PWR_FLAG table is there too."
                  " Both halves of this package are spare followers to GND (rescell: no REF5F consumer here).", 20, 140)
        dual("U902", 140, 150, "fetamp", (("L", "SPARE_A"), GND, ("L", "SPARE_A")),
             (("L", "SPARE_B"), GND, ("L", "SPARE_B")))
    # --- REV B: V_VG/V_REF_V bias chain STRUCK here - moved to the IV_V sheet Block 5 (U101:
    #     VREF_DAC/2 -> V_VG = +1.650 V, V_VG/2 -> V_REF_V = +0.825 V) where U616 ADA4522-2 split-axis
    #     servos close the DC loops.  The +1.315 V open-loop shift is replaced by servo authority.
    #     U903 package removed (was the V_VG buffer; its VREF/spare halves died with the cascode plant).
    refs.text("REV B: V_VG/V_REF_V bias moved to the IV_V sheet (Block 5, U101). U903 struck.", 20, 245)


    # ---------------- per-channel POL regulators (dual-mono pass 2026-10-12, bom 17(l)/17(m3); user ruling:
    # every LDO lives on the sheet it powers - REFS hosts the channel housekeeping rails).
    # PGFB divider is MANDATORY on the LT30xx: below ~0.3 V PGFB the part runs the 2 mA fast-startup SET
    # current and the output pegs at the rail - the old PGFB->GND strapping was broken.  LT3045 trips PGFB at
    # +0.30 V vs GND, LT3094 at -0.30 V vs GND, so the SAME OUT->PGFB->GND divider works for both polarities:
    # 442k/10k -> +-13.6 V trip on the +-15 V rails, 205k/10k -> -90 % of +7.2 V, 90.9k/10k -> 92 % of +3.3 V.
    # PG is open-collector: all PG pins wire-AND onto the shared PG_ALL global (pull-up on the POWER sheet).
    # RESCELL 2026-12-14: U906 VE1, U908 P5A, U911 VEE15 all STRUCK (their loads - VCM stage, Rpad, PADB, VE1 - died
    # with the cascode plant).  Added U912 V_REF_DAC = +3.3 V cell-FF/inverter rail (~150 mA est) from V8P3.
    pols = [("U909", "ldo",   "p16a", "p15a",  "150k", "1503", "442k", "4423", "P15A = +15 V op-amp rail, ~110 mA idle / ~155 mA avg (~210 mA pk @ 0 dBFS, rev B)"),
            ("U910", "ldo_n", "n16a", "n15a",  "150k", "1503", "442k", "4423", "N15A = -15 V op-amp rail, ~110 mA idle / ~155 mA avg (~210 mA pk @ 0 dBFS, rev B)"),
            ("U912", "ldo",   "v8p3", "vref_dac", "33.2k","3322", "90.9k","9092", "V_REF_DAC = +3.3 V cell-FF/INV rail (rescell), ~150 mA")]
    refs.text("PER-CHANNEL POL LDOs (dual-mono 17(m3)): LT3045 positive / LT3094 negative. EN/UV->IN (autostart), ILIM->GND (max limit),"
              " VIOC->GND (LT3094, upstream tracking unused). PGFB: OUT->Rtop->PGFB->10k->GND + 1 nF (+-0.30 V trip = ~90 % of rail). PG open-collector"
              " -> PG_ALL. SET: 100 uA x R_SET (+4.7 uF).", 20, 385)
    for i, (ref, pk, inn, outn, rset, rscode, rpgt, rpgtc, desc) in enumerate(pols):
        x, y, neg = 60 + 105 * i, 400, pk == "ldo_n"
        nb = 940 + 10 * i                        # numeric refdes base: C940.., R950..
        pgf, setn = ("L", "PGF_" + ref), ("L", "SET_" + ref)
        k, v = rp(pk)
        nets = {"IN": G(inn), "EN/UV": G(inn), "PG": G("pg_all"), "PGFB": pgf, "SET": setn,
                "ILIM": GND, "GND": GND, "OUTS": G(outn), "OUT": G(outn)}
        if neg:
            nets["VIOC"] = GND
        refs.place("Regulator_Linear:LT3045xMSE" if not neg else "Regulator_Linear:LT3094xMSE", ref, v, x, y, nets, **k)
        k, v = rp("cldo")
        refs.place("Device:C", "C%d" % nb, v, x - 30, y - 10, {"1": G(inn), "2": GND}, **k)          # C_IN 10u
        refs.place("Device:C", "C%d" % (nb + 1), v, x + 28, y - 12, {"1": G(outn), "2": GND}, **k)   # C_OUT 10u
        # 100u electrolytic on the output; on the NEGATIVE rails the + terminal goes to GND
        k, v = rp("c100u35" if outn in ("p15a", "n15a", "vee15") else "c100u")
        refs.place("Device:C_Polarized", "C%d" % (nb + 2), v, x + 38, y - 12,
                   {"1": GND, "2": G(outn)} if neg else {"1": G(outn), "2": GND}, **k)
        if rset:                                                                                    # SET: 100 uA x R_SET + 4.7u
            k, v = rp("rp01", rset, rscode); refs.place("Device:R", "R%d" % (950 + 10 * i), v, x - 30, y + 4, {"1": setn, "2": GND}, **k)
            k, v = rp("cset50" if outn in ("p15a", "n15a", "vee15") else "c4u7"); refs.place("Device:C", "C%d" % (nb + 3), v, x - 30, y + 22, {"1": setn, "2": GND}, **k)
        else:                                                                                       # VE1: SET driven by U905A, 100n HF only
            k, v = rp("c100n");          refs.place("Device:C", "C%d" % (nb + 3), v, x - 30, y + 22, {"1": setn, "2": GND}, **k)
        k, v = rp("rp01", rpgt, rpgtc);  refs.place("Device:R", "R%d" % (951 + 10 * i), v, x + 28, y + 6, {"1": G(outn), "2": pgf}, **k)
        k, v = rp("rp01", "10k", "1002"); refs.place("Device:R", "R%d" % (952 + 10 * i), v, x + 28, y + 16, {"1": pgf, "2": GND}, **k)
        k, v = rp("c1n");                refs.place("Device:C", "C%d" % (nb + 4), v, x + 40, y + 10, {"1": pgf, "2": GND}, **k)
        refs.text("%s %s" % (ref, desc % ch if "%s" in desc else desc), x - 30, y + 30)

    # --- REFS test points (progress.md TP mandate): every rail + every reference/bias node on THT hook pads
    # (low-Z DC - rule c), GND pads beside the bank (rule d).  REF5/REF5F exist once per board - L sheet only.
    refs.text("TEST POINTS (TP rules c/d): every POL rail and every reference node on hook pads; GND pads at"
              " the end of each row.  V_VG is buffered/stiff - a 10 Meg probe is safe.", 20, 448)
    rp_nets = ["p15a", "n15a", "vref_dac", "v8p3", "v_vg"]
    for i, net in enumerate(rp_nets):
        tp(refs, "TP%d" % (950 + i), 40 + 30 * (i % 9), 470 + 30 * (i // 9), G(net))
    tp(refs, "TP967", 310, 500, GND)
    tp(refs, "TP968", 340, 500, GND)
    if ch == "L":
        tp(refs, "TP970", 40, 530, G("ref5"))
        tp(refs, "TP971", 70, 530, G("ref5f"))
        tp(refs, "TP972", 100, 530, GND)


def main():
    d = json.load(open(REF))
    P = d["params"]
    os.makedirs(OUT, exist_ok=True)
    pinout_only = "--pcie-pinout-only" in sys.argv
    if pinout_only:
        write_pcie_symbol_only()
    else:
        write_local_lib()
        write_local_footprints()
        write_som_seed_board()
    root = Sheet("%s.kicad_sch" % PROJECT, "BFDAC analog board - root (L + R channels)", "A1")
    root.inst_path = "/" + root.uuid
    root.inst_paths = [root.inst_path]
    ncell = d["n_cells"]
    # two identical analog channels: L keeps the original sheet files / designators, R gets _r files, offset designators
    chan = {}
    for ch in ("L", "R"):
        sfx = "" if ch == "L" else "_r"
        cell_uuids = [U() for _ in range(ncell)]
        cell = Sheet("cell%s.kicad_sch" % sfx, "Current cell (x64) - %s channel" % ch, "A4")
        cell.inst_paths = ["%s/%s" % (root.inst_path, u) for u in cell_uuids]
        cell.inst_path = None
        core = Sheet("core%s.kicad_sch" % sfx, "Core %s: cascode / replica-ff / padding / bus / tail reference" % ch, "A3")
        iv = Sheet("iv%s.kicad_sch" % sfx, "IV_V %s - REV B dual-stage I/V + MFB V-stage" % ch, "A2")
        refs = Sheet("refs%s.kicad_sch" % sfx, "Rails and references - %s channel" % ch + ("" if ch == "L" else " (REF5F / rails from the L sheet)"), "A1")
        for s, nm in ((cell, "CELL"), (core, "CORE"), (iv, "IV"), (refs, "REFS")):
            s.chan = ch
            s.name = "%s_%s" % (nm, ch)
        chan[ch] = dict(cell=cell, core=core, iv=iv, refs=refs, cell_uuids=cell_uuids)
    fpga = Sheet("fpga.kicad_sch", "FPGA interface and clock tree", "A1")
    clkr = Sheet("clkr.kicad_sch", "R-channel clock tree: U303 root + 2 leaves -> MCLKR01..16", "A1")
    som = Sheet("som.kicad_sch", "SoM carrier: J3 power/config, 12 V feed, JTAG, boot straps", "A1")
    ctrl = Sheet("ctrl.kicad_sch", "Control plane: AP isolation barrier, temperature sensors, LEDs, rail telemetry", "A1")
    out = Sheet("out.kicad_sch", "Output routing: K4 mute relays, unmute gate, XLR (both channels)", "A3")
    xlat = Sheet("xlat.kicad_sch", "Moat: 22 x ISO6760FDWR isolators (11/ch), DATnn_1V8 -> DATnn on the GND_FPGA | analog barrier (3.3 V)", "A2")
    xlat.name = "XLAT"
    power = Sheet("power.kicad_sch", "Power entry: pre-reg harness Conn2/Conn3, V33FF supervisor, PG_ALL wired-AND", "A1")
    power.name = "POWER"
    bringup = Sheet("bringup.kicad_sch", "Bring-up: manual tests and supply presence indicators", "A2")
    bringup.name = "BRINGUP"
    prereg = Sheet("prereg.kicad_sch", "Tub 1 pre-regulator board (SEPARATE PCB, on_board=no): 6 VAC bridge/reservoir + 4 x TPS7A4501 @ 4.3 V", "A1")
    prereg.name = "PREREG"
    prereg.onboard = "no"
    ac = Sheet("acentry.kicad_sch", "Tub 1 AC entry (SEPARATE PCB, on_board=no): DD12 PEM feed/MOV/CM-choke + auto 115/230 VAC select + soft-start bypass + transformer primaries", "A1")
    ac.name = "ACENTRY"
    ac.onboard = "no"
    ap = Sheet("ap.kicad_sch", "Application-processor board (SEPARATE PCB, on_board=no): XMOS XU316-QF60B UAC2 bridge + isolated USB front end + host-SoM link", "A2")
    ap.name = "AP"
    ap.onboard = "no"
    subsheets = [chan["L"]["core"], chan["L"]["iv"], chan["L"]["refs"], chan["R"]["core"], chan["R"]["iv"], chan["R"]["refs"],
                 fpga, clkr, som, ctrl, out, xlat, power, bringup, prereg, ac, ap]
    sub_uuid = {}
    for s in subsheets:
        sub_uuid[s.fname] = U()
        s.inst_path = "%s/%s" % (root.inst_path, sub_uuid[s.fname])
        s.inst_paths = [s.inst_path]
    if pinout_only:
        for s in (som, ctrl, power, chan["L"]["refs"]):
            existing = open(os.path.join(OUT, s.fname), encoding="utf-8").read()
            path_match = re.search(r'\(instances \(project "%s" \(path "([^"]+)"' % PROJECT, existing)
            if not path_match:
                raise RuntimeError("Cannot preserve existing sheet path for " + s.fname)
            s.inst_path = path_match.group(1)
            s.inst_paths = [s.inst_path]
    for ch in ("L", "R"):
        c = chan[ch]
        build_channel(ch, c["cell"], c["core"], c["iv"], c["refs"], d)

    G = lambda n: ("G", n.upper())
    GND = ("GND", "GND")
    H = lambda n: ("H", n)

    # ---------------- FPGA interface + clock tree sheet
    def fp_(key):
        v, fp, mpn, ds = FPGA_PARTS[key]
        return dict(footprint=fp, mpn=mpn, descr=ds), v
    def pw_(key, value=None, code=None):
        """PWR_PARTS access for the board-level LDOs/supervisors placed on the sheets they serve
        (dual-mono ruling 2026-10-12: POL regulators live with their loads, not on the power sheet)."""
        v, fp, mpn, ds = PWR_PARTS[key]
        if key == "rp01":
            mpn, _grade = precision_r(value, code)
        elif "%s" in mpn:
            mpn = mpn % (code or value)
        if value:
            v = value
        return dict(footprint=fp, mpn=mpn, descr=ds), v
    LIB = lambda n: "%s:%s" % (LOCALLIB, n)
    def place_pcie(sheet, ref, value, nets, size, x, y, row_pitch, **kwargs):
        for u in range(1, PCIE_UNITS[size] + 1):
            sheet.place(LIB("PCIe_" + size), ref, value, x, y + row_pitch * (u - 1),
                        nets, unit=u, allow_unmapped=True, **kwargs)
    def gconn(m):
        return {p: (GND if n == "GND" else G(n)) for p, n in m.items()}
    fpga.text("FPGA interface (bom 1.3): Alinx ACKU15S module (XCKU15P), carrier connectors J1/J2/J4 here + J3 on the SOM sheet (4x Samtec ADM6-60)."
              " J4 = both cascode buses (col-mirrored L/R halves) -> DAT01..64/DATR01..64 + mclk_p/n diff pair (B94_L6) + PMBus (NC). J1 = control plane (banks 90/91)."
              " J2 = coefficient flash + JTAG + SYSMON + bank 65. Pin map = datasheets/acku15s_pins.csv + acku15s_dac_top.xdc ';#' comments (authoritative)."
              " Unused connector pins are no-connect type; all GND pins tied. ACKU15S takes only the +12 V carrier feed (user 2026-11-19): the SoM generates its bank VCCOs onboard and"
              " SUPPLIES them - VCCO_90_91_93_94 (J4), VCCIO_64/65 (J2), VCCIO_69/70/71 (J3) -> carrier V18 for the translator/isolator A-sides + PG_ALL pull-up."
              " No carrier 1.8 V regulator (same arrangement as VCCIO_65_EX on the ACVU13P). VERIFY: are all VCCIO pins one onboard rail, or separate bank groups?", 20, 17)
    fpga.text("Clock tree (bom 1.1, item 15 option 2): no mux chip. Y301 (49.152) / Y302 (45.1584) CCHD-957 enabled one at a time via E/D (clk_sel -> Y302, !clk_sel -> Y301 through U301 LVC1G04;"
              " clk_sel pulled low = 48k family default), outputs joined through 33 R each on the XOCLK net -> root U302 (this channel; R channel root U303 on the R sheet, same net) -> 8 leaves"
              " U304..U305 -> 16 FF clocks MCLK01..16, 33 R at every driver pin. FPGA mclk = U312 LVC1G125 copy of XOCLK -> 100/120 divider -> J4-B4 (B94_L6_P / F11, mclk_p) as LVCMOS18 single-ended"
              " (FPGA XDC: IBUF, not IBUFDS - TODO). CCHD-957 verified (Rev N, 2026-10-08): E/D <= 0.3 Vcc -> output High Z (tri-state/standby, 200 ns disable, 1.5 mA), open/>= 0.7 Vcc -> active; pinout 1 E/D 2 GND 3 OUT 4 Vcc; footprint bfdac:Crystek_CCHD-957.", 20, 22)
    # --- connectors (J4 = cascode_l/r + mclk diff pair; J1 = control plane; J2 = cf flash + JTAG + SYSMON)
    k, v = fp_("j")
    J, used = som_used()
    for u in range(4):
        fpga.place(LIB("ACKU15S_J4"), "J4", v, 60 + 90 * u, 100, conn_nets(J, used, "J4", G, G("gnd_fpga")), unit=u + 1, **k)
        fpga.place(LIB("ACKU15S_J1"), "J1", v, 440 + 90 * u, 100, conn_nets(J, used, "J1", G, GND), unit=u + 1, **k)
        fpga.place(LIB("ACKU15S_J2"), "J2", v, 820 + 90 * u, 100, conn_nets(J, used, "J2", G, GND), unit=u + 1, **k)
    fpga.text("J1 control-plane pins (banks 90/91, xdc s4-7/10/5b) -> CTRL sheet: SPI_XMOS_SCLK/CS_N/MOSI/MISO (XMOS bus via U501) + SPI_AP_SCLK/CS_N/MOSI/MISO/IRQ_N (host-AP bus via U509/U513, dual-SPI 2026-11-14), FPGA_IRQ_N, EXT_RST_N, I2S_BCLK/LRCLK/DATA + I2S_DATA2 (dual source 2026-11-20: XMOS + AP McASP0, FPGA src-select),"
              " RLY_LINE_MUTE (-> OUT sheet unmute gate), PG_ALL, LED_DBG0..3, TEST_SELECT_N/STEP_N/LED, CLK_SEL (J1-A1).  No-connect by ruling: mclk_n (J4 pair reserved), relay_level[0:1] (driven 0 - struck bom-7 level relays), led_status (on-module LED1)."
              " DAT01..64/DATR01..64 = both cell buses on J4 banks 69/70/71/93/94 (col-mirrored so each channel's drive leaves the SoM on its own half of the analog-edge connector) -> XLAT moat (ISO6760) -> the 64 L/R CELL sheets (root). MCLK_FPGA on J4-B4/B94_L6_P. JTAG_* from J2 -> SOM sheet header.", 20, 27)
    # --- oscillators, enable mux, FPGA copy
    kr_, vr_ = fp_("rser")
    kc_, vc_ = fp_("cdec")
    for key, ref, y, cin, en in (("xo", "Y301", 330, "0", "CLK_SEL_N"), ("xo2", "Y302", 365, "1", "CLK_SEL")):
        k, v = fp_(key)
        fpga.place(LIB("CCHD-957"), ref, v, 60, y, {"E/D": G(en), "GND": GND, "OUT": ("L", "XO%s" % cin), "Vcc": G("v33clk")}, **k)
        fpga.place("Device:R", "R30%s" % (int(cin) + 1), vr_, 85, y, {"1": ("L", "XO%s" % cin), "2": G("xoclk")}, **kr_)
        fpga.place("Device:C", "C30%s" % (int(cin) + 1), vc_, 25, y, {"1": G("v33clk"), "2": GND}, **kc_)
    k, v = fp_("inv")
    fpga.place("74xGxx:74LVC1G04", "U301", v, 60, 300, {"2": G("clk_sel"), "4": G("clk_sel_n"), "GND": GND, "VCC": G("v33clk")}, **k)
    k, v = fp_("rpu")
    fpga.place("Device:R", "R303", v, 25, 300, {"1": G("clk_sel"), "2": GND}, **k)
    fpga.place("Device:C", "C303", vc_, 85, 300, {"1": G("v33clk"), "2": GND}, **kc_)
    k, v = fp_("buf")
    fpga.place("74xGxx:74LVC1G125", "U312", v, 130, 300, {"1": GND, "2": G("xoclk"), "4": ("L", "FPGACLK_3V3"), "GND": GND, "VCC": G("v33clk")}, **k)
    k, v = fp_("rdivs")
    fpga.place("Device:R", "R304", v, 155, 300, {"1": ("L", "FPGACLK_3V3"), "2": G("mclk_fpga")}, **k)
    k, v = fp_("rdivp")
    fpga.place("Device:R", "R305", v, 170, 310, {"1": G("mclk_fpga"), "2": GND}, **k)
    fpga.place("Device:C", "C304", vc_, 130, 320, {"1": G("v33clk"), "2": GND}, **kc_)
    k, v = fp_("cbulk")
    fpga.place("Device:C", "C320", v, 200, 420, {"1": G("v33clk"), "2": GND}, **k)
    # --- fanout tree: one root + 8 leaves per channel.  L: U302 / U304..U311 on this sheet; R: U303 / U330..U337 on CLKR.
    kf, vf = fp_("fan")
    kr, vr = fp_("rser")
    kp, vp = fp_("rpu")
    kc, vc = fp_("cdec")
    fanpins = lambda cin, outs: dict([("CLKIN", cin), ("1G", ("L", "OE")), ("VDD", G("v33clk")), ("GND", GND)] +
                                     [("Y%d" % i, o) for i, o in enumerate(outs)])
    def fanout(sh, root_ref, r_in, r_oe, leaf_refs, leaf_rs, ser0, cap0, mclk, x=0, y=0, nleaf=8):
        """XOCLK -> r_in 33 R -> root -> nleaf x (33 R -> leaf -> 8 x 33 R -> mclk%02d).  Refs: root_ref, leaf_refs[nleaf],
        r_in/r_oe, leaf_rs[nleaf] (leaf input series), ser0.. (8*nleaf output series), cap0.. (3 per device).
        RESCELL 2026-12-14: nleaf = 2 (16 pkg clocks per channel - struck leaves U306..U311 / U332..U337 + dead 33 R)."""
        sh.place("Device:R", r_in, vr, x + 215, y + 350, {"1": G("xoclk"), "2": ("L", "ROOT_IN")}, **kr)
        sh.place("Device:R", r_oe, vp, x + 235, y + 300, {"1": G("v33clk"), "2": ("L", "OE")}, **kp)
        sh.place(LIB("LMK1C1108"), root_ref, vf, x + 260, y + 350, fanpins(("L", "ROOT_IN"), [("L", "LEAF%d" % i) for i in range(8)]), **kf)
        for i in range(3):
            sh.place("Device:C", "C%d" % (cap0 + i), vc, x + 250 + 12 * i, y + 390, {"1": G("v33clk"), "2": GND}, **kc)
        for lf in range(nleaf):
            x0, y0 = x + 380 + (lf % 4) * 108, y + 330 + (lf // 4) * 90
            sh.place("Device:R", leaf_rs[lf], vr, x0 - 30, y0, {"1": ("L", "LEAF%d" % lf), "2": ("L", "LEAF%dR" % lf)}, **kr)
            sh.place(LIB("LMK1C1108"), leaf_refs[lf], vf, x0, y0,
                     fanpins(("L", "LEAF%dR" % lf), [("L", "L%dY%d" % (lf, i)) for i in range(8)]), **kf)
            for i in range(8):
                n = lf * 8 + i
                sh.place("Device:R", "R%d" % (ser0 + n), vr, x0 + 32 + 7.62 * i, y0,
                         {"1": ("L", "L%dY%d" % (lf, i)), "2": G("%s%02d" % (mclk, n + 1))}, **kr)
            for i in range(3):
                sh.place("Device:C", "C%d" % (cap0 + 3 + 3 * lf + i), vc, x0 - 30 + 12 * i, y0 + 35, {"1": G("v33clk"), "2": GND}, **kc)
    fanout(fpga, "U302", "R306", "R307", ["U3%02d" % (lf + 4) for lf in range(2)], ["R31%d" % lf for lf in range(2)], 400, 321, "MCLK", nleaf=2)
    fpga.text("R channel: XOCLK -> R350 33 R -> U303 root -> U330..U331 -> MCLKR01..16 on the CLKR sheet (rescell: 2 leaves, same V33CLK).", 200, 320)
    clkr.text("R-channel clock tree (bom 1.1): identical to the L tree on the FPGA sheet. XOCLK (global, from Y301/Y302 via 33 R each) -> R350 33 R -> U303 LMK1C1108 root"
              " -> 2 x 33 R -> U330..U331 leaves -> 16 x 33 R -> MCLKR01..16 (R CELL sheets, one per 374A pkg - rescell 2026-12-14). OE pull-up R351; 100n per VDD pin; V33CLK rail.", 20, 17)
    fanout(clkr, "U303", "R350", "R351", ["U3%02d" % (30 + lf) for lf in range(2)], ["R36%d" % lf for lf in range(2)], 600, 370, "MCLKR", x=-150, y=-250, nleaf=2)
    # --- V33CLK POL LDO on the CLKR sheet (dual-mono 17(m3): the LDO lives with the clock tree it feeds;
    # the tree is physically one fanout set, so V33CLK is a single board rail).  LT3045 from V4P3:
    # SET = 100 uA x 33.2k = +3.32 V; PGFB 90.9k/10k + 1 nF (mandatory - below 0.30 V PGFB the SET current
    # jumps 100 uA -> 2 mA); PG open-collector -> PG_ALL; EN/UV->IN, ILIM->GND.
    clkr.text("V33CLK LDO (U340): LT3045 from V4P3_LA (bom 17n branch allocation: clock tree rides the quiet LA branch),"
              " ~500 mA stereo clock tree + XOs; PG -> PG_ALL (wired-AND on the POWER sheet).", 20, 555)
    k, v = pw_("lt3045")
    clkr.place("Regulator_Linear:LT3045xMSE", "U340", v, 90, 480,
               {"IN": G("v4p3_la"), "EN/UV": G("v4p3_la"), "PG": G("pg_all"), "PGFB": ("L", "PGF_U340"),
                "SET": ("L", "SET_U340"), "ILIM": GND, "GND": GND, "OUTS": G("v33clk"), "OUT": G("v33clk")}, **k)
    k, v = pw_("cldo10")
    clkr.place("Device:C", "C840", v, 60, 470, {"1": G("v4p3_la"), "2": GND}, **k)
    clkr.place("Device:C", "C841", v, 118, 468, {"1": G("v33clk"), "2": GND}, **k)
    clkr.place("Device:C", "C842", v, 130, 468, {"1": G("v33clk"), "2": GND}, **k)
    k, v = pw_("rp01", "33.2k", "3322"); clkr.place("Device:R", "R840", v, 60, 484, {"1": ("L", "SET_U340"), "2": GND}, **k)
    k, v = pw_("rcset");               clkr.place("Device:C", "C843", v, 60, 502, {"1": ("L", "SET_U340"), "2": GND}, **k)
    k, v = pw_("rp01", "90.9k", "9092"); clkr.place("Device:R", "R841", v, 118, 486, {"1": G("v33clk"), "2": ("L", "PGF_U340")}, **k)
    k, v = pw_("rp01", "10k", "1002");   clkr.place("Device:R", "R842", v, 118, 496, {"1": ("L", "PGF_U340"), "2": GND}, **k)
    k, v = pw_("cpgfb");               clkr.place("Device:C", "C844", v, 130, 490, {"1": ("L", "PGF_U340"), "2": GND}, **k)

    # --- CLKR test points: V33CLK/V4P3 on hook pads; XOCLK + representative MCLKR leaf outputs through 1k
    # isolation stubs (rule b - fanout matching is in the 33 R series + trace length, the probe must not add a leg).
    clkr.text("TEST POINTS (rule b): XOCLK / MCLKR leaves tapped through 1k -> 1.0 mm pad; rails on hook pads; GND beside.", 200, 555)
    tp(clkr, "TP340", 60, 575, G("v33clk"))
    tp(clkr, "TP341", 90, 575, G("v4p3_la"))
    tp_stub(clkr, "TP342", "R845", 130, 575, G("xoclk"), "TP_XOCLK", pw_)
    tp_stub(clkr, "TP343", "R846", 180, 575, G("mclkr01"), "TP_MCLKR01", pw_)
    tp_stub(clkr, "TP344", "R847", 230, 575, G("mclkr16"), "TP_MCLKR16", pw_)
    tp(clkr, "TP345", 280, 575, GND)
    tp(clkr, "TP346", 310, 575, GND)

    # --- coefficient flash: four Macronix 2-Gb sites on one x1-SPI bus, J2 bank 65
    fpga.text("Coefficient flash (bom 18b): %d x MX66UM2G45GXRI00 2 Gb 1.8 V x1 SPI NOR populated (U320-U323 = 8 Gb; 1-Gb same-land-pattern alternative is four chips / reduced library), "
              "x1 FAST READ4B 0Ch at 100 MHz with 8 dummy clocks; 2-Gb mode = 88 filters at 10M taps, 18-bit mirrored; "
              "1-Gb mode = 44 complete filters under 128-MiB per-device sector boundaries. One bus: CF_CLK, CF_DQ0..3 shared, four chip selects CF_CS0..3. "
              "J2 bank 65 (V18): SCK A13, CS0 A14, CS1 A16, CS2 A17, CS3 A19, DQ0 A20, DQ1 A22, DQ2 A23, DQ3 A25 - matches acku15s_dac_top.xdc s11b. "
              "x1 at 100 MHz target, forwarded SCK on user IO (not STARTUPE3). 10k pull-ups on each CS# and on unused x8 SIO2/SIO3; RESET# strapped to V18. "
              "Layout: place next to J2 A13-A25 on the carrier top side (NOT under the SoM); all CF_* <= 75 mm pad-to-ball, "
              "CLK/DQ daisy-chained U320->U323 with <= 10 mm stubs, 33R series on CF_CLK at the connector. Macronix 24-ball 5x5 ball map + land pattern verified against the 1-Gb/2-Gb datasheets." % CFLASH_POPULATED, 20, 470)
    kq, vq = fp_("flash")
    kp18, vp18 = fp_("rpu18")
    kc18, vc18 = fp_("cdec18")
    kr33, vr33 = fp_("rser")
    for i in range(4):
        x0 = 80 + 90 * i
        dnp = i >= CFLASH_POPULATED
        fpga.place(LIB("MX66UM2G45G"), "U32%d" % i, vq, x0, 510,
                   {"CS#": ("L", "CF_CS%d" % i), "SCLK": ("L", "CF_CLK"), "RESET#": G("v18"),
                    "VCC": G("v18"), "VCCQ": G("v18"), "GND": GND, "VSSQ": GND,
                    "SIO0": ("L", "CF_DQ0"), "SIO1": ("L", "CF_DQ1"),
                    "SIO2": ("L", "CF_DQ2"), "SIO3": ("L", "CF_DQ3"),
                    "SIO4": ("NC", ""), "SIO5": ("NC", ""), "SIO6": ("NC", ""), "SIO7": ("NC", ""),
                    "ECS#": ("NC", ""), "DQS": ("NC", "")}, dnp=dnp, **kq)
        fpga.place("Device:R", "R32%d" % i, vp18, x0 - 30, 495, {"1": G("v18"), "2": ("L", "CF_CS%d" % i)}, **kp18)
        fpga.place("Device:C", "C36%d" % i, vc18, x0 + 30, 530, {"1": G("v18"), "2": GND}, dnp=dnp, **kc18)
        fpga.place("Device:C", "C36%d" % (4 + i), vc18, x0 + 30, 545, {"1": G("v18"), "2": GND}, dnp=dnp, **kc18)
    # Shared-bus pull-ups (unused x8 SIO2/SIO3 in the selected x1 mode) and CLK series resistor.
    fpga.place("Device:R", "R324", vp18, 50, 530, {"1": G("v18"), "2": ("L", "CF_DQ2")}, **kp18)
    fpga.place("Device:R", "R325", vp18, 50, 545, {"1": G("v18"), "2": ("L", "CF_DQ3")}, **kp18)
    fpga.place("Device:R", "R326", vr33, 50, 560, {"1": ("L", "CF_CLK_J2"), "2": ("L", "CF_CLK")}, **kr33)

    # --- FPGA test points: MCLK_FPGA + representative L-tree MCLK leaves through 1k stubs (rule b);
    # CLK_SEL + GND on hook pads.  Column sits in the free x>795 strip at the right edge.
    fpga.text("TEST POINTS (rule b): MCLK_FPGA / MCLK leaves through 1k -> 1.0 mm pad; CLK_SEL + GND on hook pads.", 620, 580)
    tp_stub(fpga, "TP300", "R327", 1200, 60, G("mclk_fpga"), "TP_MCLK_FPGA", pw_)
    tp_stub(fpga, "TP301", "R328", 1200, 90, G("mclk01"), "TP_MCLK01", pw_)
    tp_stub(fpga, "TP302", "R329", 1200, 120, G("mclk16"), "TP_MCLK16", pw_)
    tp(fpga, "TP303", 1230, 150, G("clk_sel"))
    tp(fpga, "TP304", 1230, 180, GND)

    # ---------------- SoM carrier sheet: remaining connectors, 12 V feed, JTAG, boot straps
    def sp_(key):
        v, fp, mpn, ds = SOM_PARTS[key]
        return dict(footprint=fp, mpn=mpn, descr=ds), v
    som.text("Alinx ACKU15S SoM carrier (bom item 16): four Samtec ADM6-60-01.5-L-4-2-A-TR (240-pin, 4 x 60, 0.635 mm) - J1/J2/J4 on the FPGA sheet, J3 (power + config) here."
             " J3 = +12 V feed (8 pins) + SelectMAP (unused; DONE -> FPGA_DONE) + BOOT_M0..2 straps + VCCAUX_PG -> SOM_PG + VCCIO_69/70/71 -> carrier v18 (SoM output). All MGT quads no-connect; GND tied."
             " SoM is 80 x 80 mm; connector X/Y datum is the layout blocker (Alinx ACKU15S DXF/STEP needed - placeholder square in som_seed.kicad_pcb).", 20, 17)
    k, v = sp_("j")
    for u in range(4):
        som.place(LIB("ACKU15S_J3"), "J3", v, 60 + 90 * u, 110, conn_nets(J, used, "J3", G, GND), unit=u + 1, **k)
    # +12 V feed: planned on Conn1/J506 PCIe x16 side-A contacts; bulk + ceramic at J3.
    som.text("+12 V SoM feed (bom 17(d): 12 V switcher + heavy filter -> SoM only; planning figure 15 A / 180 W, user 2026-10-10)."
             " Board-to-board entry is Conn1/J506 PCIe x16 side A: 20 V12SOM contacts (A1-A20) with GND returns (A21-A56, A61-A82); separate J507/J508 terminals are removed."
             " SoM takeoff = J3 x8 contacts (A1/A2/B1/B2/C1/C2/D1/D2): ~20 A at the ADM6 rating vs ~5-8 A for a KU15P-class load - 8 pins suffice."
             " 2 x 220 uF polymer + 4 x 10 uF X7R kept here at J3"
             " (the SoM connector end of the feed).", 20, 455)
    k, v = sp_("cpoly")
    for i in range(2):
        som.place("Device:C_Polarized", "C80%d" % (1 + i), v, 90 + 12 * i, 480, {"1": G("v12som"), "2": GND}, **k)
    k, v = sp_("c10u25")
    for i in range(4):
        som.place("Device:C", "C80%d" % (3 + i), v, 120 + 12 * i, 480, {"1": G("v12som"), "2": GND}, **k)
    # JTAG header (Xilinx 14-pin 2 mm): odd pins GND, 2 VREF (bank-0 VCCO = 1.8 V on the SoM), 4 TMS 6 TCK 8 TDO 10 TDI, 12/14 NC
    som.text("JTAG: FPGA_TCK/TMS/TDI/TDO from J2 C2/C1/B1/B2 to a Xilinx 14-pin 2 mm SMT header (Molex 87832-5622). VREF = V18 (SoM-fed 1.8 V)."
             " The SoM has NO JTAG header (user 2026-11-30): J802 is the only FPGA JTAG access; J851 (XTAG4/xSYS2) is the XMOS one.", 200, 455)
    k, v = sp_("jtag")
    som.place("Connector_Generic:Conn_02x07_Odd_Even", "J802", v, 230, 485,
              {"Pin_1": GND, "Pin_3": GND, "Pin_5": GND, "Pin_7": GND, "Pin_9": GND, "Pin_11": GND, "Pin_13": GND,
               "Pin_2": G("v18"), "Pin_4": G("JTAG_TMS"), "Pin_6": G("JTAG_TCK"), "Pin_8": G("JTAG_TDO"), "Pin_10": G("JTAG_TDI"),
               "Pin_12": ("NC", ""), "Pin_14": ("NC", "")}, **k)
    # BOOT_M[2:0] straps, DNP: master SPI = 001 (M0 high, M1/M2 low)
    som.text("BOOT_M[2:0] (J3 D52/D53/D55): DNP 4.7k straps for master-SPI 001 (M0 -> V18, M1/M2 -> GND). The SoM boots its own QSPI; populate only if the manual requires carrier straps  ** VERIFY **", 330, 455)
    k, v = sp_("rstrap")
    som.place("Device:R", "R801", v, 350, 480, {"1": G("BOOT_M0"), "2": G("v18")}, dnp=True, **k)
    som.place("Device:R", "R802", v, 365, 480, {"1": G("BOOT_M1"), "2": GND}, dnp=True, **k)
    som.place("Device:R", "R803", v, 380, 480, {"1": G("BOOT_M2"), "2": GND}, dnp=True, **k)
    som.text("SOM_PG (J3 A5, VCCAUX_PG): module power-good -> CTRL sheet LED / AP status. All PWR_FLAGs live in the rails table on the REFS sheet (V18, V12SOM, V33D, ...).", 330, 500)

    # --- SoM test points (rule c): rails / DONE / JTAG / boot straps on hook pads, GND beside.  JTAG also has
    # J802, but pads let a scope hit the lines without a cable.
    som.text("TEST POINTS (rule c): V12SOM / V18 / FPGA_DONE / JTAG / BOOT_M on hook pads; GND at the end.", 40, 520)
    for i, net in enumerate(["v12som", "v18", "fpga_done", "jtag_tck", "jtag_tms", "jtag_tdi", "jtag_tdo",
                             "boot_m0", "boot_m1", "boot_m2"]):
        tp(som, "TP%d" % (801 + i), 40 + 32 * i, 540, G(net))
    tp(som, "TP811", 40 + 32 * 10, 540, GND)
    tp(som, "TP812", 40 + 32 * 11, 540, GND)

    # ---------------- control-plane sheet: AP isolation barrier (bom 21), temperature sensors (bom 20), LEDs
    def cp_(key):
        v, fp, mpn, ds = CTRL_PARTS[key]
        return dict(footprint=fp, mpn=mpn, descr=ds), v
    ctrl.text("Isolation barrier (user rulings 2026-10-05 / 2026-10-07; dual-SPI 2026-11-14): the application processor (AP) is its own ground domain (GND_AP, VAP_IO). Everything that crosses to the"
              " FPGA/analog side goes through isolators: U501 MAX22445C = XMOS control SPI (XMOS_SPI_* -> SPI_XMOS_*), U502 MAX22445F = I2S with the FPGA as master (BCLK/LRCLK FPGA->AP + FPGA_IRQ_N, SDATA AP->FPGA; sides swapped),"
              " U503 MAX22444C = AP reset -> EXT_RST_N + ch2 AP_I2S_DATA2 -> I2S_DATA2 (AP McASP0 second I2S source, 2026-11-20; +2 spare fwd), U504 ISO1640 = I2C to the four TMP117 (sensor bus on the FPGA/analog side, V33D = ISO1640 side 1; AP = side 2, VAP_IO >= 2.25 V)."
              " U509 MAX22445C = host-AP SPI (AP_SPI_* -> SPI_AP_*): second independent SPI slave port - the AP SoM has direct FPGA register access alongside the XMOS (per-port write ACL in RTL; XMOS = audio-path subset). U513 MAX22445F = SPI_AP_IRQ_N FPGA->AP (sides swapped like U502)."
              " FPGA side of the MAX2244x = V18 (1.71 V capable; ISO77xx were not - 2026-10-09)."
              " Conn1/J506 is the PCIe x16 card-edge site (user riser PCB, 2026-11-16): west edge, closest to FPGA, main-board bottom. VAP_IO/GND_AP serve the AP and AP-side isolator supplies; V33_IF_IN/GND feed the separate carrier-side 1.8 V LDO. Conn1 side A carries 20 V12SOM contacts + GND returns; side B is the AP domain. J507/J508 are removed. SOM_PG is included but still needs an isolation-path review. SPI: 10 MHz standard-timed guaranteed, 50 MHz with AP RX sample delay (bom 21).", 20, 17)
    ctrl.text("Conn1 power allocation (PCIe x16 side A): 20 x V12SOM (A1-A20) plus GND returns A21-A56/A61-A82; 4 x V33_IF_IN (A57-A60) inside the GND return field. V33_IF_IN is distinct from VAP_IO/GND_AP. Local 1.8 V LDO MPN/output wiring remains to be added.", 20, 31)
    ctrl.text("TMP117 placement (bom 20, 4 so far): U505 L cascode/replica array, U506 R cascode/replica array, U507 R_off/Rpad heat zone, U508 clock XO area. V33D = digital 3.3 V (power sheet, PWR_FLAG here)."
              " ALERT pins unused. Pull-ups 2.2k each side of the ISO1640.", 20, 24)
    # Conn1/J506: PCIe x16, four symbol units (A1-42, A43-82, B1-42, B43-82).
    # Side A = carrier power (V12SOM A1-A20 + GND + V33_IF_IN A57-A60); side B = AP domain.
    k, v = cp_("jap")
    place_pcie(ctrl, "J506", v, gconn(pcie_conn1_map()), "x16", 40, 60, 60, **k)
    k, v = cp_("rpu10k"); ctrl.place("Device:R", "R626", v, 75, 130, {"1": G("VAP_IO"), "2": G("AP_RST_N")}, **k)
    # isolators: side 1 (AP) on the left, side 2 (FPGA) on the right
    k, v = cp_("isoC")
    ctrl.place(LIB("MAX22445"), "U625", v, 130, 70,
               {"VDDA": G("VAP_IO"), "GNDA": G("GND_AP"), "GNDAB": G("GND_AP"), "ENA": G("VAP_IO"),
                "IN1": G("XMOS_SPI_SCLK"), "IN2": G("XMOS_SPI_CS_N"), "IN3": G("XMOS_SPI_MOSI"), "OUT4": G("XMOS_SPI_MISO"),
                "VDDB": G("v18"), "GNDB": GND, "GNDBB": GND, "ENB": G("v18"),
                "OUT1": G("SPI_XMOS_SCLK"), "OUT2": G("SPI_XMOS_CS_N"), "OUT3": G("SPI_XMOS_MOSI"), "IN4": G("SPI_XMOS_MISO")}, **k)
    # U502: side A (left, pins 1-8) is the FPGA side here - the three forward channels carry the I2S clocks + IRQ to the AP
    k, v = cp_("isoF")
    ctrl.place(LIB("MAX22445"), "U502", v, 130, 110,
               {"VDDA": G("v18"), "GNDA": GND, "GNDAB": GND, "ENA": G("v18"),
                "IN1": G("I2S_BCLK"), "IN2": G("I2S_LRCLK"), "IN3": G("FPGA_IRQ_N"), "OUT4": G("I2S_DATA"),
                "VDDB": G("VAP_IO"), "GNDB": G("GND_AP"), "GNDBB": G("GND_AP"), "ENB": G("VAP_IO"),
                "OUT1": G("AP_I2S_BCLK"), "OUT2": G("AP_I2S_LRCLK"), "OUT3": G("AP_IRQ_N"), "IN4": G("AP_I2S_DATA")}, **k)
    k, v = cp_("iso1")
    ctrl.place(LIB("MAX22444"), "U503", v, 130, 145,
               {"VDDA": G("VAP_IO"), "GNDA": G("GND_AP"), "GNDAB": G("GND_AP"), "IC": G("GND_AP"),
                "IN1": G("AP_RST_N"), "IN2": G("AP_I2S_DATA2"), "IN3": G("GND_AP"), "IN4": G("GND_AP"),
                "VDDB": G("v18"), "GNDB": GND, "GNDBB": GND, "ENB": G("v18"),
                "OUT1": G("EXT_RST_N"), "OUT2": G("I2S_DATA2"), "OUT3": ("NC", ""), "OUT4": ("NC", "")}, **k)
    k, v = cp_("isoi2c")
    ctrl.place(LIB("ISO1640"), "U504", v, 130, 175,
               {"VCC1": G("V33D"), "GND1": GND, "SDA1": G("SENS_SDA"), "SCL1": G("SENS_SCL"),
                "VCC2": G("VAP_IO"), "GND2": G("GND_AP"), "SDA2": G("AP_SDA"), "SCL2": G("AP_SCL")}, **k)
    # U509: host-AP SPI slave port (2026-11-14 dual-SPI) - same orientation as U501
    k, v = cp_("isoC2")
    ctrl.place(LIB("MAX22445"), "U509", v, 130, 215,
               {"VDDA": G("VAP_IO"), "GNDA": G("GND_AP"), "GNDAB": G("GND_AP"), "ENA": G("VAP_IO"),
                "IN1": G("AP_SPI_SCLK"), "IN2": G("AP_SPI_CS_N"), "IN3": G("AP_SPI_MOSI"), "OUT4": G("AP_SPI_MISO"),
                "VDDB": G("v18"), "GNDB": GND, "GNDBB": GND, "ENB": G("v18"),
                "OUT1": G("SPI_AP_SCLK"), "OUT2": G("SPI_AP_CS_N"), "OUT3": G("SPI_AP_MOSI"), "IN4": G("SPI_AP_MISO")}, **k)
    # U513: AP IRQ, sides swapped like U502 (side A = FPGA); IRQ is the only FPGA->AP AP-bus signal
    k, v = cp_("isoF2")
    ctrl.place(LIB("MAX22445"), "U513", v, 130, 250,
               {"VDDA": G("v18"), "GNDA": GND, "GNDAB": GND, "ENA": G("v18"),
                "IN1": G("SPI_AP_IRQ_N"), "IN2": GND, "IN3": GND, "OUT4": ("NC", ""),
                "VDDB": G("VAP_IO"), "GNDB": G("GND_AP"), "GNDBB": G("GND_AP"), "ENB": G("VAP_IO"),
                "OUT1": G("AP_SPI_IRQ_N"), "OUT2": ("NC", ""), "OUT3": ("NC", ""), "IN4": G("GND_AP")}, **k)
    k, v = cp_("rpu2k2")
    ctrl.place("Device:R", "R627", v, 95, 200, {"1": G("VAP_IO"), "2": G("AP_SDA")}, **k)
    ctrl.place("Device:R", "R623", v, 110, 200, {"1": G("VAP_IO"), "2": G("AP_SCL")}, **k)
    ctrl.place("Device:R", "R624", v, 150, 200, {"1": G("V33D"), "2": G("SENS_SDA")}, **k)
    ctrl.place("Device:R", "R625", v, 165, 200, {"1": G("V33D"), "2": G("SENS_SCL")}, **k)
    # decoupling: one 100n per isolator supply pin (side 1 to GND_AP, side 2 to GND)
    k, v = cp_("c100n")
    for i, y in enumerate((70, 110, 145, 175)):
        ctrl.place("Device:C", "C50%d" % (1 + 2 * i), v, 75, y, {"1": G("VAP_IO"), "2": G("GND_AP")}, **k)
        ctrl.place("Device:C", "C50%d" % (2 + 2 * i), v, 190, y, {"1": G("V33D" if y == 175 else "v18"), "2": GND}, **k)
    # U509/U513 decoupling (U509: A=VAP_IO/B=v18; U513: A=v18/B=VAP_IO - sides swapped)
    ctrl.place("Device:C", "C513", v, 75, 215, {"1": G("VAP_IO"), "2": G("GND_AP")}, **k)
    ctrl.place("Device:C", "C514", v, 190, 215, {"1": G("v18"), "2": GND}, **k)
    ctrl.place("Device:C", "C515", v, 190, 250, {"1": G("VAP_IO"), "2": G("GND_AP")}, **k)
    ctrl.place("Device:C", "C516", v, 75, 250, {"1": G("v18"), "2": GND}, **k)
    # temperature sensors on the isolated bus: ADD0 strap = address
    k, v = cp_("tmp")
    kc, vc = cp_("c100n")
    for i, add in enumerate((GND, G("V33D"), G("SENS_SDA"), G("SENS_SCL"))):
        x0 = 230 + 45 * i
        ctrl.place(LIB("TMP117"), "U50%d" % (5 + i), v, x0, 175,
                   {"V+": G("V33D"), "GND": GND, "SCL": G("SENS_SCL"), "SDA": G("SENS_SDA"), "ADD0": add, "ALERT": ("NC", "")}, **k)
        ctrl.place("Device:C", "C5%02d" % (9 + i), vc, x0 - 15, 190, {"1": G("V33D"), "2": GND}, **kc)
    # LEDs: 1.8 V IO -> 4.7k -> MMBT3904 -> LED -> 470 -> V33D; LED_DBG[3:0] = clk_locked / ddr4_calib / i2s_err / force_zero, plus SOM_PG
    ctrl.text("LEDs: led_debug[3:0] (xdc s10: 3 clk_locked, 2 ddr4_calib, 1 i2s_err, 0 force_zero) + SOM_PG; MMBT3904 sink from the 1.8 V IO. led_status (BC33) is on the module.", 230, 60)
    kq, vq = cp_("npn"); kd, vd = cp_("led"); kr, vr = cp_("rled"); kb, vb = cp_("rbase")
    for i, src in enumerate(("LED_DBG0", "LED_DBG1", "LED_DBG2", "LED_DBG3", "SOM_PG")):
        x0 = 240 + 30 * i
        ctrl.place("Device:R", "R51%d" % i, vb, x0 - 12, 95, {"1": G(src), "2": ("L", "QB%d" % i)}, **kb)
        ctrl.place("Transistor_BJT:MMBT3904", "Q50%d" % (1 + i), vq, x0, 95, {"B": ("L", "QB%d" % i), "E": GND, "C": ("L", "LK%d" % i)}, **kq)
        ctrl.place("Device:LED", "D50%d" % (1 + i), vd, x0, 80, {"K": ("L", "LK%d" % i), "A": ("L", "LA%d" % i)}, **kd)
        ctrl.place("Device:R", "R52%d" % i, vr, x0, 68, {"1": G("V33D"), "2": ("L", "LA%d" % i)}, **kr)
    ctrl.text("RLY_LINE_MUTE (J1-A13 / E4) terminates on the OUT sheet (bom 7): U602 AND gate (V18 / GND_FPGA domain) with FPGA_DONE and PG_ALL -> UNMUTE_EN -> XLAT moat ISO6760 -> UNMUTE_EN_A (analog) -> U601 ULN2003V12 inputs AND U603 TPS7A2033 EN (V33RLY coil rail). relay_level[1:0] struck (digital level); pins reused for SPI_AP_IRQ_N/PG_ALL. relay_hp_mute/hp_rails removed 2026-11-14 (no headphone stage).", 230, 130)

    # ---------------- V33D board rail + dual UCD90120A rail telemetry (bom 17(m2)/(m3); two devices with
    # distinct resistor-strapped PMBus addresses, user ruling 2026-10-12).  TELEMETRY ONLY: the UCDs are not
    # in the mute path - PG_ALL (POWER sheet) is the hardware rail-good.  The AP pushes each device's rail
    # table over this same sensor bus at boot (Fusion export -> PMBus write list -> STORE_DEFAULT_ALL).
    ctrl.text("V33D = U512 TPS7A2033 from V4P3_LB (always on; bom 17n: housekeeping branch, also feeds P5A_R):"
              " TMP117 x4 + ISO1640 side 1 + UCD90120A x2 + LEDs, ~120 mA.", 20, 235)
    k, v = pw_("ldo33d")
    ctrl.place("Regulator_Linear:TPS7A20xxxDBV", "U512", v, 60, 250,
               {"IN": G("v4p3_lb"), "GND": GND, "EN": G("v4p3_lb"), "NC": ("NC", ""), "OUT": G("v33d")}, **k)
    k, v = pw_("c1u")
    ctrl.place("Device:C", "C518", v, 38, 262, {"1": G("v4p3_lb"), "2": GND}, **k)
    ctrl.place("Device:C", "C519", v, 82, 262, {"1": G("v33d"), "2": GND}, **k)
    ctrl.text("RAIL TELEMETRY (bom 17(m2)/(m3)): U510 (UCD_L) watches the L-channel POL rails + V33CLK/V33FF/V33RLY + the four pre-regs;"
              " U511 (UCD_R) watches the R-channel rails + V33D/V18/V12SOM + the same four pre-regs (cross-check). 26 of 26 MON inputs used -"
              " every rail on the board. MON window 0-2.5 V: positive rails divided to GND (100k/10k for 12-16.5 V, 49.9k/10k for 7-9 V, 20k/20k for"
              " 3.3-4.3 V and V18); NEGATIVE rails (N15A/VEE15/N16A) via 100k to rail + 10k pull-UP to V33D -> Vmon = 1.50-1.64 V at the -15/-16.2 V"
              " setpoints, monotone to 0 V, with a BAT54 clamp so a live negative rail cannot drag MON below ~-0.35 V while V33D is down."
              " Bus = SENS_SDA/SENS_SCL behind U504 ISO1640 with the TMP117s (400 kHz, 2.2 k pull-ups unchanged). Alerts = AP polling"
              " (SMBALERT# not routed; PMBALERT pulled up and left unread).  PMBUS_CNTRL -> GND.", 20, 275)
    ctrl.text("ADDRESSES (resistor straps on PMBUS_ADDR0/1, analog pins per SLVSAN9C): UCD_L 10k/10k to GND, UCD_R 10k/20k - DISTINCT, and both"
              " strapped away from the 126/JTAG default.  ** VERIFY chosen values against the TI address-detection table and record the resulting"
              " PMBus addresses here **.  Straps: RESET = 10k pull-up + 1 nF; TRST 10k to GND; TDI/TMS/TRCK/PMBALERT 10k straps; BPCAP 100 nF."
              " V33FB -> V33D (3.3 V feedback sense) ** VERIFY V33FB/CNTRL/TRCK strapping **. J505 = DNP bring-up header (3V3/SCL/SDA/GND).", 20, 290)
    MONC = {"100k": "1003", "10k": "1002", "49.9k": "4992", "20k": "2002"}
    ucd_mons = {
        # RESCELL 2026-12-14: v_roff/ve1/p5a/vee15 struck; vref_dac_x added.  10/13 pins used per UCD now.
        "U510": [("vref_dac_l", "49.9k", "10k", 0), ("p15a_l", "100k", "10k", 0),
                  ("v33clk", "20k", "20k", 0), ("v33ff_l", "20k", "20k", 0),
                  ("n15a_l", "100k", "10k", 1), ("v33rly", "20k", "20k", 0),
                  ("p16a", "100k", "10k", 0), ("n16a", "100k", "10k", 1), ("v8p3", "49.9k", "10k", 0),
                  ("v4p3_la", "20k", "20k", 0)],
        "U511": [("vref_dac_r", "49.9k", "10k", 0), ("p15a_r", "100k", "10k", 0),
                  ("v33d", "20k", "20k", 0), ("v18", "20k", "20k", 0),
                  ("n15a_r", "100k", "10k", 1), ("v12som", "100k", "10k", 0),
                  ("p16a", "100k", "10k", 0), ("n16a", "100k", "10k", 1), ("v33ff_r", "20k", "20k", 0),
                  ("v4p3_ra", "20k", "20k", 0)]}
    for ui, uref in enumerate(("U510", "U511")):
        sfx = "LR"[ui]
        ux, uy = (300, 330) if ui == 0 else (620, 330)
        rb, cb, db = 526 + 34 * ui, 520 + 100 * ui, 510 + 100 * ui
        nets = {"PMBUS_CLK": G("sens_scl"), "PMBUS_DATA": G("sens_sda"), "PMBALERT": ("L", "ALRT_%s" % sfx),
                "PMBUS_CNTRL": GND, "PMBUS_ADDR0": ("L", "ADR0_%s" % sfx), "PMBUS_ADDR1": ("L", "ADR1_%s" % sfx),
                "V33DIO1": G("v33d"), "V33DIO2": G("v33d"), "V33D": G("v33d"), "V33A": G("v33d"),
                "V33FB": G("v33d"), "BPCAP": ("L", "BPC_%s" % sfx), "RESET": ("L", "URST_%s" % sfx),
                "TRCK": ("L", "TRCK_%s" % sfx), "TRST": ("L", "TRST_%s" % sfx),
                "TDI": ("L", "JTDI_%s" % sfx), "TMS": ("L", "JTMS_%s" % sfx),
                "AVSS1": GND, "AVSS2": GND, "AVSS3": GND, "DVSS1": GND, "DVSS2": GND, "DVSS3": GND, "EP": GND}
        for i in range(13):
            nets["MON%d" % (i + 1)] = ("L", "MON_%s%d" % (sfx, i + 1))
        k, v = pw_("ucd")
        ctrl.place(LIB("UCD90120A"), uref, v, ux, uy, nets, **k)
        ctrl.place(LIB("UCD90120A"), uref, v, ux + 95, uy, {}, unit=2, **k)   # unit 2: unused GPIO/PWM/NC bank (all no_connect)
        # supply decoupling + BPCAP + straps (>= 15 mm vertical pitch everywhere on this column:
        # a vertical passive's stubs reach 6.35 mm past its pins, so tighter stacking shorts adjacent nodes)
        k, v = pw_("cbpcap")
        for j in range(4):
            ctrl.place("Device:C", "C%d" % (cb + 40 + j), v, ux + 52, 250 + 15 * j, {"1": G("v33d"), "2": GND}, **k)
        ctrl.place("Device:C", "C%d" % (cb + 44), v, ux + 52, 315, {"1": ("L", "BPC_%s" % sfx), "2": GND}, **k)
        k10, v10 = pw_("rrst")
        ctrl.place("Device:R", "R%d" % (rb + 26), v10, ux + 40, 290, {"1": G("v33d"), "2": ("L", "URST_%s" % sfx)}, **k10)   # RESET pull-up
        k, v = pw_("cpgfb")
        ctrl.place("Device:C", "C%d" % (cb + 45), v, ux + 67, 290, {"1": ("L", "URST_%s" % sfx), "2": GND}, **k)             # RESET 1 nF
        ctrl.place("Device:R", "R%d" % (rb + 27), v10, ux + 40, 305, {"1": ("L", "TRST_%s" % sfx), "2": GND}, **k10)         # TRST pull-down
        ctrl.place("Device:R", "R%d" % (rb + 28), v10, ux + 40, 320, {"1": ("L", "TRCK_%s" % sfx), "2": GND}, **k10)         # TRCK pull-down
        ctrl.place("Device:R", "R%d" % (rb + 29), v10, ux + 40, 335, {"1": G("v33d"), "2": ("L", "JTDI_%s" % sfx)}, **k10)   # TDI pull-up
        ctrl.place("Device:R", "R%d" % (rb + 30), v10, ux + 40, 350, {"1": G("v33d"), "2": ("L", "JTMS_%s" % sfx)}, **k10)   # TMS pull-up
        ctrl.place("Device:R", "R%d" % (rb + 31), v10, ux + 40, 365, {"1": G("v33d"), "2": ("L", "ALRT_%s" % sfx)}, **k10)   # PMBALERT pull-up (unread)
        # address straps: resistor to GND per pin (analog detection); L = 10k/10k, R = 10k/20k -> distinct addresses
        a0v, a1v = ("10k", "10k") if ui == 0 else ("10k", "20k")
        k, v = pw_("raddr", a0v, MONC[a0v]); ctrl.place("Device:R", "R%d" % (rb + 32), v, ux + 40, 380, {"1": ("L", "ADR0_%s" % sfx), "2": GND}, **k)
        k, v = pw_("raddr", a1v, MONC[a1v]); ctrl.place("Device:R", "R%d" % (rb + 33), v, ux + 52, 380, {"1": ("L", "ADR1_%s" % sfx), "2": GND}, **k)
        # MON divider networks: pos = rail-Ra-node-Rb-GND; neg = rail-Ra-node + node-Rb-V33D + BAT54 clamp
        for mi, (rail, ra, rbl, neg) in enumerate(ucd_mons[uref]):
            node = ("L", "MON_%s%d" % (sfx, mi + 1))
            y = 390 + 14 * mi
            xa = ux - 90
            k, v = pw_("rp01", ra, MONC[ra])
            ctrl.place("Device:R", "R%d" % (rb + 2 * mi), v, xa, y, {"1": G(rail), "2": node}, **k)
            k, v = pw_("rp01", rbl, MONC[rbl])
            ctrl.place("Device:R", "R%d" % (rb + 2 * mi + 1), v, xa + 14, y, {"1": node, "2": G("v33d") if neg else GND}, **k)
            k, v = pw_("cpgfb")
            ctrl.place("Device:C", "C%d" % (cb + mi), v, xa + 28, y, {"1": node, "2": GND}, **k)
            if neg:
                k, v = pw_("bat54")
                ctrl.place("Device:D_Schottky", "D%d" % (db + mi), v, xa + 40, y, {"K": node, "A": GND}, **k)
            ctrl.text("MON%d <- %s" % (mi + 1, rail.upper()), xa - 30, y + 2, 1.0)
    # DNP PMBus service header on the sensor bus (USB-TO-GPIO2 4-wire subset; bring-up / Fusion tuning only)
    k, v = pw_("hdr4")
    ctrl.place("Connector_Generic:Conn_01x04", "J505", v, 60, 300,
               {"Pin_1": G("v33d"), "Pin_2": G("sens_scl"), "Pin_3": G("sens_sda"), "Pin_4": GND}, dnp=True, **k)

    # --- CTRL test points (rule c): control-plane handshakes on hook pads in the free x>730 strip - SPI / sensor
    # I2C / reset / IRQ / debug LEDs / I2S clocks, plus V33D / V12SOM.  GND pads at the bottom (rule d).
    ctrl.text("TEST POINTS (rule c): SPI / SENS / RST / IRQ / LED / I2S handshakes on hook pads; GND at the bottom.", 700, 24)
    for i, net in enumerate(["v33d", "v12som", "sens_scl", "sens_sda", "spi_xmos_sclk", "spi_xmos_cs_n",
                             "spi_xmos_mosi", "spi_xmos_miso", "ext_rst_n", "fpga_irq_n", "led_dbg0",
                             "i2s_bclk", "i2s_data"]):
        tp(ctrl, "TP%d" % (510 + i), 770, 40 + 26 * i, G(net))
    tp(ctrl, "TP523", 770, 40 + 26 * 13, GND)
    tp(ctrl, "TP524", 770, 40 + 26 * 14, GND)
    # AP-domain rails also land on THIS board (J506 -> isolator side-As): VAP_IO + a GND_AP probe
    # return belong to the rail-TP mandate; the AP board itself carries the full VAP18/VAP09 bank.
    tp(ctrl, "TP525", 770, 40 + 26 * 15, G("VAP_IO"))
    tp(ctrl, "TP526", 770, 40 + 26 * 16, G("GND_AP"))
    # host-AP SPI handshake (U509/U513 FPGA side) - dual-SPI 2026-11-14
    for i, net in enumerate(["spi_ap_sclk", "spi_ap_cs_n", "spi_ap_mosi", "spi_ap_miso", "spi_ap_irq_n"]):
        tp(ctrl, "TP%d" % (527 + i), 770, 40 + 26 * (17 + i), G(net))

    # ---------------- AP/base-board sheet (SEPARATE PCB, on_board=no): XMOS XU316-1024-QF60B UAC2 bridge
    # + isolated USB front end + host-SoM link placeholder (bom 23).  XMOS part CONFIRMED 2026-11-01;
    # every other MPN on this sheet is PROPOSED pending user supply-chain cross-check.
    # Ref block: 850-899 (project-unique).  Passive stacking: >= 15 mm vertical pitch (stub overlap rule).
    def ap_(key):
        v, fp, mpn, ds = AP_PARTS[key]
        return dict(footprint=fp, mpn=mpn, descr=ds), v
    GNDAP = G("GND_AP")
    ap.text("AP / BASE BOARD (SEPARATE PCB).  U851 = XMOS XU316-1024-QF60B xcore.ai USB audio bridge (CONFIRMED): UAC2 async"
            " USB + I2S slave TX (FPGA is the clock master) + SPI master to the FPGA register map + SPI slave to the host"
            ".  Sensor I2C moved to the SoM's I2C0 (2026-11-21 ruling: AP owns the island bus).  B variant = 3.3 V IO banks, matching the AP domain; VDDIOB18 stays 1.8 V.", 20, 15)
    ap.text("MOAT MODEL (user ruling 2026-11-01) - two barriers, three ground domains:  external world (USB_GND) -> J852 ->"
            " D851 TVS -> L851 CM choke -> U852 ISOUSB211 (moat 1, cable side powered by VBUS via internal LDOs) -> XMOS in"
            " GND_AP -> carrier isolators U501-504 (moat 2) -> FPGA/analog GND.  USB_GND NEVER meets GND_AP; the connector"
            " shell bonds to chassis PE at the panel, not to any board net.", 20, 22)
    ap.text("POWER (tree DRAWN, XMOS-prescribed discrete sequencing - user ruling 2026-11-01): VAP_IO = 3.3 V"
            " straight from the RS-50-3.3 brick via J854 (no VAP5) -> U854 TLV74318 LDO -> VAP18 (~55 mA max:"
            " USB_VDD18 + VDDIOB18) AND -> U855 TPS628502 buck -> VAP09 (0.9 V core, 1.11 A max).  U856 TPS389001"
            " SENSEs VAP18 (~1.65 V trip) and gates the buck EN = IO-before-core ordering; U855 PG open-drain"
            " wire-ANDs XMOS_RST_N (R854 pull-up + C861 delay) = reset releases only when the LAST rail is up."
            " One $0.70 supervisor + a divider replaces a $15 13-rail sequencer.  PLL_AVDD is a 0.9 V domain -"
            " off VAP09 via L852/C862/C863 (was mis-assigned to VAP18 in early notes).", 20, 29)
    ap.text("XU316 GPIO allocation (proposed; firmware owns final port assignment):  FPGA SPI master: X0D32/33/35/36 ="
            " SCLK/CS_N/MOSI/MISO (net group XMOS_SPI_* -> carrier U501 -> SPI_XMOS_*; 2026-11-14 rename, was AP_SPI_*)."
            "  I2S slave TX: X0D37/38 BCLK/LRCLK in, X0D40 SDATA out.  X0D41/42 spare (sensor I2C moved to SoM I2C0)."
            " AP_IRQ_N (FPGA->AP) = X0D43.  Host link (SPI slave, host is master): X0D00/29/39/11 = CS_N/SCLK/MISO/MOSI,"
            " X0D30 = doorbell IRQ -> host.  USB attach detect = X1D16.  Future S/PDIF input lands on X1D22.", 20, 36)
    # --- USB connector + ESD + CM choke + ISOUSB211 moat (all upstream of the isolator live in USB_GND)
    ap.text("USB front end: J852 USB-C (CC1/CC2 5.1k Rd, shell->CHASSIS_PE, milled-pocket presentation)"
            " -> D852 VBUS TVS + D851 TVS -> L851 CM choke -> U852 ISOUSB211 -> U857 TS3USB30E mux port D1 -> U851 USB PHY"
            " pins (D2 = SoM USB0 host - DFU access only; audio input select is the FPGA I2S src_sel, not this mux; S=USB_MUX_SEL low = D1)."
            " VBUS1/VCC1 = cable"
            " VBUS (internal LDOs generate V3P3V1/V1P8V1; bypass caps only).  Side 2 = VAP_IO domain (VBUS2+V3P3V2+VCC2 to"
            " VAP_IO; internal LDO generates V1P8V2).  EQ straps to ground = default equalization; CDPENZx high = charging"
            " port advertising OFF.  V2OK (side-2-powered flag) is unused.", 20, 45)
    k, v = ap_("usbc")
    ap.place("Connector:USB_C_Receptacle", "J852", v, 60, 75,
             {"VBUS": G("USB_VBUS"), "GND": G("USB_GND"), "D+": G("USB_DP_EXT"), "D-": G("USB_DM_EXT"),
              "CC1": ("L", "CC1"), "CC2": ("L", "CC2"),
              "SBU1": ("NC", ""), "SBU2": ("NC", ""),
              "TX1+": ("NC", ""), "TX1-": ("NC", ""), "TX2+": ("NC", ""), "TX2-": ("NC", ""),
              "RX1+": ("NC", ""), "RX1-": ("NC", ""), "RX2+": ("NC", ""), "RX2-": ("NC", ""),
              "SHIELD": G("CHASSIS_PE")}, **k)
    k, v = ap_("ccpd")
    ap.place("Device:R", "R855", v, 60, 135, {"1": ("L", "CC1"), "2": G("USB_GND")}, **k)
    ap.place("Device:R", "R856", v, 75, 135, {"1": ("L", "CC2"), "2": G("USB_GND")}, **k)
    k, v = ap_("tvsvbus")
    ap.place("Device:D_TVS", "D852", v, 60, 115, {"A1": G("USB_VBUS"), "A2": G("USB_GND")}, **k)
    k, v = ap_("tvs")
    ap.place(LIB("USBLC6"), "D851", v, 95, 75,
             {"IO1A": G("USB_DP_EXT"), "IO1B": G("USB_DP_EXT"), "IO2A": G("USB_DM_EXT"), "IO2B": G("USB_DM_EXT"),
              "VBUS": G("USB_VBUS"), "GND": G("USB_GND")}, **k)
    k, v = ap_("cmc2")
    ap.place(LIB("CM_CHOKE"), "L851", v, 122, 75,
             {"L1": G("USB_DP_EXT"), "N1": G("USB_DM_EXT"), "L2": G("USB_DP_ISO"), "N2": G("USB_DM_ISO")}, **k)
    k, v = ap_("isousb")
    ap.place(LIB("ISOUSB211"), "U852", v, 168, 70,
             {"VBUS1": G("USB_VBUS"), "VCC1": G("USB_VBUS"), "V3P3V1": ("L", "V3P3V1"), "V1P8V1": ("L", "V1P8V1"),
              "GND1": G("USB_GND"), "V2OK": ("NC", ""), "UD-": G("USB_DM_ISO"), "UD+": G("USB_DP_ISO"),
              "EQ10": G("USB_GND"), "EQ11": G("USB_GND"), "CDPENZ1": ("L", "V3P3V1"), "NC": ("NC", ""),
              "VBUS2": G("VAP_IO"), "VCC2": G("VAP_IO"), "V3P3V2": G("VAP_IO"), "V1P8V2": ("L", "V1P8V2"),
              "GND2": GNDAP, "V1OK": ("L", "USB_ATTACH"), "DD+": ("L", "USB_PC_DP"), "DD-": ("L", "USB_PC_DM"),
              "EQ20": GNDAP, "EQ21": GNDAP, "CDPENZ2": G("VAP_IO")}, **k)
    # VBUS + internal-LDO rail bypass (datasheet: bypass cap on each generated rail) - spread horizontally, never stack
    k, v = ap_("c10u")
    ap.place("Device:C", "C851", v, 60, 100, {"1": G("USB_VBUS"), "2": G("USB_GND")}, **k)
    k, v = cp_("c100n")
    ap.place("Device:C", "C852", v, 75, 100, {"1": G("USB_VBUS"), "2": G("USB_GND")}, **k)
    k, v = pw_("c1u")
    for i, (net, g) in enumerate((("V3P3V1", "USB_GND"), ("V1P8V1", "USB_GND"), ("V1P8V2", "GND_AP"))):
        ap.place("Device:C", "C85%d" % (3 + i), v, 140 + 15 * i, 100, {"1": ("L", net), "2": G(g)}, **k)
    k, v = cp_("c100n")
    for i in range(2):
        ap.place("Device:C", "C85%d" % (6 + i), v, 195 + 15 * i, 100, {"1": G("VAP_IO"), "2": GNDAP}, **k)
    # --- U857 TS3USB30E USB-HS mux (2026-11-20): XMOS USB device port <- {D1 = J852 path
    #     via U852 | D2 = SoM USB0 host}.  Exists ONLY for AP->XMOS DFU - normal audio input
    #     select is FPGA-side i2s_data/i2s_data2 src_sel.  OE tied low = always enabled;
    #     R860 pull-down holds S low -> D1 external path at boot until the AP drives SEL.
    k, v = ap_("usbmux")
    ap.place(LIB("TS3USB30E"), "U857", v, 210, 40,
             {"D+": ("L", "XMOS_USB_DP"), "D-": ("L", "XMOS_USB_DM"),
              "D1+": ("L", "USB_PC_DP"), "D1-": ("L", "USB_PC_DM"),
              "D2+": ("L", "USB_SOM0_DP"), "D2-": ("L", "USB_SOM0_DM"),
              "S": G("USB_MUX_SEL"), "OE_N": GNDAP,
              "VCC": G("VAP_IO"), "GND": GNDAP}, **k)
    k, v = ap_("rpu4k7")
    ap.place("Device:R", "R860", v, 190, 40, {"1": G("USB_MUX_SEL"), "2": GNDAP}, **k)
    k, v = cp_("c100n")
    ap.place("Device:C", "C883", v, 195, 55, {"1": G("VAP_IO"), "2": GNDAP}, **k)
    # --- U851 XU316-QF60B, three units
    k, v = ap_("xu316")
    ap.place(LIB("XU316_QF60"), "U851", v, 250, 65,
             {"XIN": ("L", "XIN"), "XOUT": ("L", "XOUT"), "RST_N": ("L", "XMOS_RST_N"),
              "TDI": ("L", "XMOS_TDI"), "TDO": ("L", "XMOS_TDO"), "TMS": ("L", "XMOS_TMS"), "TCK": ("L", "XMOS_TCK"),
              "USB_DP": ("L", "XMOS_USB_DP"), "USB_DM": ("L", "XMOS_USB_DM"), "NC": ("NC", ""),
              "VDD": G("VAP09"), "VDDIOL": G("VAP_IO"), "VDDIOT": G("VAP_IO"), "VDDIOR": G("VAP_IO"),
              "VDDIOB18": G("VAP18"), "PLL_AVDD": ("L", "PLL_AVDD"),
              "USB_VDD33": G("VAP_IO"), "USB_VDD18": G("VAP18"), "VSS": GNDAP}, unit=3, **k)
    ap.place(LIB("XU316_QF60"), "U851", v, 250, 125,
             {"X0D00": ("L", "HOST_CS_N"), "X0D01": ("L", "QSPI_CS_N"), "X0D04": ("L", "QSPI_D0"),
              "X0D05": ("L", "QSPI_D1"), "X0D06": ("L", "QSPI_D2"), "X0D07": ("L", "QSPI_D3"),
              "X0D10": ("L", "QSPI_CLK"), "X0D11": ("L", "HOST_MOSI"),
              "X0D29": ("L", "HOST_SCLK"), "X0D30": ("L", "HOST_IRQ_N"), "X0D31": ("L", "XMOS_DFU_EN"),
              "X0D32": G("XMOS_SPI_SCLK"), "X0D33": G("XMOS_SPI_CS_N"), "X0D35": G("XMOS_SPI_MOSI"),
              "X0D36": G("XMOS_SPI_MISO"), "X0D37": G("AP_I2S_BCLK"), "X0D38": G("AP_I2S_LRCLK"),
              "X0D39": ("L", "HOST_MISO"), "X0D40": G("AP_I2S_DATA"),
              "X0D41": ("NC", ""), "X0D42": ("NC", ""),                 # freed 2026-11-21: sensor I2C -> SoM I2C0 (J855 87/88)
              "X0D43": G("AP_IRQ_N")}, unit=1, **k)
    ap.place(LIB("XU316_QF60"), "U851", v, 250, 180,
             {"X1D00": ("NC", ""), "X1D01": ("NC", ""), "X1D09": ("NC", ""), "X1D10": ("NC", ""),
              "X1D11": ("NC", ""), "X1D13": ("NC", ""), "X1D16": ("L", "USB_ATTACH"), "X1D17": ("NC", ""),
              "X1D18": ("NC", ""), "X1D19": ("NC", ""), "X1D22": ("NC", ""), "X1D34": ("NC", "")}, unit=2, **k)
    # --- QSPI boot flash (3 V - boot pins on VDDIOL = 3.3 V on QF60B) + straps
    k, v = ap_("qspi")
    ap.place(LIB("QSPI_FLASH"), "U853", v, 330, 100,
             {"CS_N": ("L", "QSPI_CS_N"), "SCK": ("L", "QSPI_CLK"), "SI": ("L", "QSPI_D0"), "SO": ("L", "QSPI_D1"),
              "WP_N": ("L", "QSPI_D2"), "HOLD_N": ("L", "QSPI_D3"), "VCC": G("VAP_IO"), "VSS": GNDAP}, **k)
    k, v = ap_("rpu4k7")
    ap.place("Device:R", "R851", v, 300, 100, {"1": G("VAP_IO"), "2": ("L", "QSPI_CS_N")}, **k)
    ap.place("Device:R", "R852", v, 300, 120, {"1": ("L", "QSPI_D1"), "2": GNDAP}, **k)
    k, v = cp_("c100n")
    ap.place("Device:C", "C858", v, 355, 100, {"1": G("VAP_IO"), "2": GNDAP}, **k)
    ap.text("QSPI: boot pins live on VDDIOL (3.3 V on QF60B).  R851 = CS_N pull-up; R852 = 4.7k BOOTSEL pull-down on"
            " D1 = QSPI-master boot (pull high instead -> SPI-slave boot mode, used for factory programming).", 300, 85)
    ap.text("U853 = IS25LP016D-JBLE, 2 MiB: JEDEC ID (9Fh) = 9D 60 15 (** VERIFY Table 8.5 on first silicon **);"
            " 256 B page, 4 kB uniform sectors.  XMOS map: loader+factory @0, CRC-versioned upgrade images,"
            " data partition tail (xflash --boot-partition-size).  Host reaches the flash THROUGH the XMOS"
            " (SPI-slave cmd -> libquadflash) or USB DFU - the QSPI bus is not shared.", 300, 80)
    # --- 24 MHz reference crystal + reset + JTAG (IOB domain = 1.8 V)
    k, v = ap_("xtal")
    ap.place("Device:Crystal_GND24", "Y851", v, 330, 140,
             {"1": ("L", "XIN"), "3": ("L", "XOUT"), "2": GNDAP, "4": GNDAP}, **k)
    k, v = ap_("r1m")
    ap.place("Device:R", "R853", v, 305, 140, {"1": ("L", "XIN"), "2": ("L", "XOUT")}, **k)
    k, v = ap_("clx")
    ap.place("Device:C", "C859", v, 305, 155, {"1": ("L", "XIN"), "2": GNDAP}, **k)
    ap.place("Device:C", "C860", v, 355, 155, {"1": ("L", "XOUT"), "2": GNDAP}, **k)
    k, v = ap_("rpu4k7")
    ap.place("Device:R", "R854", v, 305, 175, {"1": G("VAP18"), "2": ("L", "XMOS_RST_N")}, **k)
    # DFU gate default = DISARMED: X0D31 floats until the AP (J855.69) is alive + pinmuxed;
    # 4.7k PD wins over the AM62P pad's internal PU (~20 k) -> ~0.6 V < VIL, DFU stays off
    # until AP software deliberately drives it high (2026-11-18 DFU-is-AP-only ruling).
    ap.place("Device:R", "R864", v, 320, 195, {"1": ("L", "XMOS_DFU_EN"), "2": GNDAP}, **k)
    k, v = cp_("c100n")
    ap.place("Device:C", "C861", v, 330, 155, {"1": ("L", "XMOS_RST_N"), "2": GNDAP}, **k)
    k, v = ap_("xsys2")
    ap.place("Connector_Generic:Conn_02x10_Odd_Even", "J851", v, 390, 165,
             {"1": G("VAP18"), "2": ("L", "XMOS_TMS"), "3": GNDAP, "4": ("L", "XMOS_TCK"),
              "5": GNDAP, "6": ("L", "XMOS_TDO"), "7": GNDAP, "8": ("L", "XMOS_TDI"),
              "9": GNDAP, "10": ("L", "XMOS_RST_N"),
              "11": ("NC", ""), "12": ("NC", ""), "13": ("NC", ""), "14": ("NC", ""),
              "15": ("NC", ""), "16": ("NC", ""), "17": ("NC", ""), "18": ("NC", ""),
              "19": ("NC", ""), "20": ("NC", "")}, **k)
    ap.text("J851 = xSYS2 debug connector for the XTAG4 adapter (XMOS-prescribed, JTAG-only subset per XU316 ds App"
            " F.2): JTAG pins are dedicated IOB-domain pads (TMS 23 / TCK 24 / TDO 20 / TDI 18 / RST_N 21, 1.8 V),"
            " pin 1 = VAP18 as VREF_JTAG so the XTAG4 level-shifters ride our rail. Pins 11-20 (VREF_LINK + the"
            " xLINK on X1D16-19) stay NC - X1D16 is USB_ATTACH and XMOS rates the link advanced-debug-only."
            " xrun/xgdb debug over this port; xflash writes U853 through JTAG (ds sec 12).", 20, 345)
    # --- PLL_AVDD filter (XMOS checklist: ferrite 600 R @ 100 MHz + 10 uF, keep off the noisy supplies)
    k, v = ap_("l600")
    ap.place("Device:L", "L852", v, 330, 190, {"1": G("VAP09"), "2": ("L", "PLL_AVDD")}, **k)
    k, v = ap_("c10u")
    ap.place("Device:C", "C862", v, 315, 205, {"1": ("L", "PLL_AVDD"), "2": GNDAP}, **k)
    k, v = cp_("c100n")
    ap.place("Device:C", "C863", v, 345, 205, {"1": ("L", "PLL_AVDD"), "2": GNDAP}, **k)
    # filtered PLL net needs its own flag: L852 breaks the power-output path from VAP09's flag
    fxx, fyy = snap(390), snap(200)
    ap.power("power:PWR_FLAG", "PWR_FLAG", fxx, fyy, "#FLG")
    ap.wire(fxx, fyy, fxx, fyy + 2.54)
    ap.label("PLL_AVDD", fxx, fyy + 2.54, 0, "L")
    # --- host SoM = VAR-SOM-AM62P on SODIMM-200 socket J855 (5 units x 40 pins, flat 1..200).
    #     Pin map from VAR-SOM-AM62P datasheet pin-list tables (datasheets/VAR-SOM-AM62P_pinlist.txt).
    def sodimm_map():
        """J855 pin# -> net.  VERIFY = pin-list cross-check pending (assembly-option pins)."""
        m = {}
        for p in (32, 34, 36, 103, 105, 107, 109, 111):   # VCC_SOM (+36 VDDSHV6-in: 3.3 V covers both)
            m[p] = G("VAP_IO")
        for p in (2, 7, 8, 13, 14, 19, 27, 28, 37, 47, 59, 66, 67, 76, 78, 89, 95, 101,
                  112, 118, 126, 132, 138, 139, 144, 149, 158, 159, 169, 172, 178, 179, 185, 195):
            m[p] = GNDAP                                   # 195 = AGND (codec unused; VERIFY)
        m[49] = ("L", "HOST_PG")                           # SOM_PGOOD output - sequences carrier 3.3V
        m[98] = ("L", "SOM_RST_N")                         # SYS_NRSTIN_3V3 input - reset source TBD
        # GbE MDI (EC: PHY on module) - pair assignment VERIFY vs pin-list
        for p, n in ((3,"ETH0_MDI_A_P"),(5,"ETH0_MDI_A_M"),(9,"ETH0_MDI_B_P"),(11,"ETH0_MDI_B_M"),
                     (4,"ETH0_MDI_C_P"),(6,"ETH0_MDI_C_M"),(10,"ETH0_MDI_D_P"),(12,"ETH0_MDI_D_M")):
            m[p] = ("L", n)
        m[15] = ("L", "ETH0_LED_ACT"); m[16] = ("L", "ETH0_LED_LINK")
        # private link (host = SPI master) - MCSPI1 IOSet_1
        m[75] = ("L", "HOST_SCLK"); m[70] = ("L", "HOST_MOSI")
        m[77] = ("L", "HOST_MISO"); m[79] = ("L", "HOST_CS_N")
        m[63] = ("L", "HOST_IRQ_N")                        # VERIFIED: pin 63 = MMC1_DAT1 -> GPIO1_44 (Table 2); VDDSHV5 domain - XMOS holds unasserted until SYS_NRSTIN_3V3+1ms
        m[65] = G("AP_RST_N")                              # VERIFIED: pin 65 = MMC1_DAT3 -> GPIO1_42 (Table 2); host drives OD
        # FPGA SPI master (2026-11-14 dual-SPI: AP gets its own FPGA register port via carrier U509/U513;
        # nets AP_SPI_* -> SPI_AP_* on the FPGA side).  Proposed = MCSPI2 on McASP0/MMC1-region balls -
        # VERIFY vs Variscite pin-list: assembly options + TI D0/D1 direction convention.
        m[43] = G("AP_SPI_SCLK")                           # SPI2_CLK IOSet_2 (MCASP0_ACLKR ball G20, no-ALP) - moved off pin 80 (MMC1_SDCD = VDDSHV5 domain + SD-boot strap constraint) 2026-11-18 vs datasheet Table 70
        m[45] = G("AP_SPI_MOSI")                           # SPI2_D0 IOSet_2 (MCASP0_AXR3 ball D25, no-ALP) - VERIFIED Table 70
        m[41] = G("AP_SPI_MISO")                           # SPI2_D1 IOSet_2 (MCASP0_AXR2 ball E25, no-ALP) - VERIFIED Table 70
        m[39] = G("AP_SPI_CS_N")                           # SPI2_CS0 IOSet_2 (MCASP0_AFSR ball G23) - VERIFIED Table 70
        m[61] = G("AP_SPI_IRQ_N")                          # pin 61 = MMC1_DAT2 -> GPIO1_43 (was mislabeled GPIO1_46, that is pin 60) - VERIFIED Table 2; VDDSHV5-domain GPIO: needs pin 22 NC + bank at 3.3V + XMOS must not drive during SoM boot
        # I2S slave-TX on shared FPGA clocks - McASP0 (restored 2026-11-20: AP = second I2S
        # source; FPGA selects XMOS-vs-AP stream in fabric, i2s_data vs i2s_data2).
        m[117] = G("AP_I2S_BCLK")                          # MCASP0_ACLKX
        m[72]  = G("AP_I2S_LRCLK")                         # MCASP0_AFSX (no-ALP pin - VERIFY)
        m[17]  = G("AP_I2S_DATA2")                         # MCASP0_AXR1 (no-ALP, free) slave-TX data -> carrier U503 ch2 -> FPGA i2s_data2 (J1-A6/B2)
        m[69]  = ("L", "XMOS_DFU_EN")                          # MCASP0_AXR0 ball F23 -> GPIO0_86 (VERIFY num); AP drives high to arm XMOS DFU (2026-11-18 ruling: DFU is AP-only, gated on this GPIO)
        m[68]  = G("USB_MUX_SEL")                          # SPI0_CS1/GPIO1_16 -> U857 TS3USB30E S pin: low = J852 external path (R860 pd default), high = SoM USB0 host (DFU)
        m[83]  = ("L", "SOM_UART_RX"); m[85] = ("L", "SOM_UART_TX")   # console
        # Sensor bus (TMP117 x4 + UCD PMBus monitors behind U504 ISO1640) - AP owns
        # the island I2C (user rethink 2026-11-21, was XMOS X0D41/42).  I2C0 is the
        # SoM's dedicated controller -> Linux i2c-dev, no XMOS firmware.
        m[87]  = G("AP_SDA")                               # I2C0_SDA (ball A24) - no strap role, clean
        m[88]  = G("AP_SCL")                               # I2C0_SCL (ball B25) = BOOTMODE06, 10K PU on SOM;
                                                           # R503 pulls same direction, no active driver in the
                                                           # SYS_NRSTIN_3V3+1ms window -> strap stays at SOM default 1
        # USB0 = SoM HOST port -> U857 TS3USB30E port D2 -> XMOS device.  The mux exists ONLY
        # for AP->XMOS DFU (2026-11-20 ruling: audio is the direct McASP0 I2S path, not USB).
        # D1 = J852 external path = default.  Board-level host link = no real 5 V VBUS:
        # No 5 V on this link (RULED 2026-11-27 user): USB0_VBUS/DRVVBUS are NC; the AP Linux USB0
        # driver/device tree must be forced to ignore VBUS presence (host mode, VBUS assumed valid).
        m[114] = ("L", "USB_SOM0_DM"); m[116] = ("L", "USB_SOM0_DP")  # -> U857 D2-/D2+
        m[94]  = ("NC", "")                                  # USB0_DRVVBUS: host VBUS-enable out - unused, no VBUS switch
        m[106] = ("NC", "")                                  # USB0_VBUS: sense input - NC, driver ignores VBUS (see note)
        m[82] = ("NC", ""); m[104] = ("NC", "")
        m[108] = ("NC", ""); m[110] = ("NC", "")                       # USB1 stays unexposed
        return m
    k, v = ap_("somskt")
    nets = sodimm_map()
    for unit in range(5):
        unit_nets = {str(unit * 40 + i): nets[unit * 40 + i]
                     for i in range(1, 41) if (unit * 40 + i) in nets}
        ap.place(LIB("VARSOM_SODIMM200"), "J855", v, 500 + 95 * unit, 150,
                 unit_nets, unit=unit + 1, allow_unmapped=True, **k)
    # --- GbE jack: PHY lives on the module, carrier = MagJack only.  The jack magnetics ARE the
    #     galvanic barrier (~1.5-2.25 kVrms) - cable side floats, shield bonds to chassis PE at the
    #     panel (same rule as the USB shell; moat model).  ESD = low-cap TVS on the 8 PHY-side MDI lines.
    k, v = ap_("magjack")
    ap.place(LIB("ARJM11C7_502"), "J856", v, 500, 260,
             {"P1": ("L", "ETH0_MDI_A_P"), "P2": ("L", "ETH0_MDI_A_M"),
              "P3": ("L", "ETH0_MDI_B_P"), "P4": ("L", "ETH0_MDI_B_M"),
              "P7": ("L", "ETH0_MDI_C_P"), "P8": ("L", "ETH0_MDI_C_M"),
              "P9": ("L", "ETH0_MDI_D_P"), "P10": ("L", "ETH0_MDI_D_M"),
              "P5": ("NC", ""), "P6": ("NC", ""),   # PHY-side CTs, internally bussed (502 schematic) -> float
              "P11": ("L", "ETH0_LED_A1"), "P12": ("L", "ETH0_LED_LINK"),   # green = LINK (VERIFY vs SoM LED map)
              "P13": ("L", "ETH0_LED_A2"), "P14": ("L", "ETH0_LED_ACT"),    # yellow = ACT
              "MH3": G("CHASSIS_PE"), "MH4": G("CHASSIS_PE")}, **k)
    # --- LED series resistors
    k, v = ap_("r470")
    ap.place("Device:R", "R870", v, 480, 290, {"1": ("L", "ETH0_LED_A1"), "2": G("VAP_IO")}, **k)
    ap.place("Device:R", "R871", v, 520, 290, {"1": ("L", "ETH0_LED_A2"), "2": G("VAP_IO")}, **k)
    # --- MDI-side ESD: 2x TPD4E05U06 quad low-cap TVS (0.5 pF/line, RULED 2026-11-19);
    #     D860 protects pairs A+B, D861 pairs C+D; each channel clamps one MDI line -> GND_AP
    k, v = ap_("tvsmdi")
    for i, nets4 in enumerate((("ETH0_MDI_A_P", "ETH0_MDI_A_M", "ETH0_MDI_B_P", "ETH0_MDI_B_M"),
                              ("ETH0_MDI_C_P", "ETH0_MDI_C_M", "ETH0_MDI_D_P", "ETH0_MDI_D_M"))):
        ap.place(LIB("TPD4E05U06"), "D8%d" % (60 + i), v, 545 + 25 * i, 260,
                 {"D1+": ("L", nets4[0]), "D1-": ("L", nets4[1]),
                  "D2+": ("L", nets4[2]), "D2-": ("L", nets4[3]),
                  "GND": GNDAP}, **k)
    ap.text("Ethernet isolation = MagJack transformer (cable side floats); SH stakes -> CHASSIS_PE at the panel."
            " J856 = Abracon ARJM11C7-502-AB-ER2-T (RULED 2026-11-20): Bob-Smith termination INTEGRATED"
            " (4x 75 R pair CTs -> 1 nF/2 kV -> shield, per ds 502 schematic) - no external network."
            " PHY-side CT pins P5/P6 float (internally bussed).  D860/D861 = 2x TPD4E05U06 quad ESD"
            " (0.5 pF/line) on PHY-side MDI.  LEDs: green = LINK, yellow = ACT; R870/R871 = anode series"
            " Rs to VAP_IO (VERIFY 470 R vs SoM LED drive + LED colour map).", 500, 380)
    ap.text("J855 = VAR-SOM-AM62P host SoM on SODIMM-200 (RA socket, module flat on board).  Module carries"
            " LPDDR4+eMMC+PMIC+GbE PHY - carrier is sockets/connectors only.  Private link = MCSPI1 (host"
            " master) -> XMOS slave; HOST_IRQ_N = XMOS doorbell.  FPGA link = MCSPI2 (host master) -> FPGA"
            " AP-SPI slave via carrier isolators U509/U513 (2026-11-14 dual-SPI; AP_SPI_* nets, SPI2 IOSet"
            " VERIFY pending pin-list cross-check); AP_SPI_IRQ_N = FPGA status IRQ -> host GPIO.  I2S:"
            " McASP0 slave-TX = second FPGA I2S source (restored 2026-11-20; shared BCLK/LRCLK on pins 117/72, AXR1 data"
            " pin 17 -> carrier U503 ch2 -> FPGA i2s_data2; FPGA fabric selects XMOS vs AP stream).  UART0 = console.  USB0 = host to"
            " XMOS via U857 TS3USB30E mux port D2 - DFU access only (2026-11-20 ruling; S=USB_MUX_SEL, R860 pd -> D1 default)."
            "  Ethernet-only ruling 2026-11-03 - no radio"
            " antenna needed.  VERIFY: MDI pair assignment, McASP0_AFSX pin (72 = no-ALP option), IRQ/RST"
            " GPIO picks, USB VBUS NC = USB off.", 500, 300)
    ap.text("SOM_RST_N (pin 98) = SoM cold-reset input - reset source TBD (supervisor chain / button)."
            " HOST_PG (pin 49) = SOM_PGOOD output, sequences carrier 3.3 V peripherals.", 500, 320)
    # --- SoM endpoints: console header + USB service header + probe TPs (clears dangling-label warnings)
    k, v = ap_("hdr3")
    ap.place("Connector_Generic:Conn_01x03", "J857", v, 640, 340,
             {"1": ("L", "SOM_UART_RX"), "2": ("L", "SOM_UART_TX"), "3": GNDAP}, **k)
    k, v = ap_("hdr1x4")
    ap.place("Connector_Generic:Conn_01x04", "J858", v, 640, 360,
             {"1": ("L", "USB_SOM0_DP"), "2": ("L", "USB_SOM0_DM"), "3": GNDAP, "4": ("NC", "")}, **k)
    ap.text("J857 = SoM UART0 console (RX/TX/GND_AP, 3V3 levels - factory/debug).  J858 = USB0 service"
            " header (D+/D-/GND_AP - NOT a product port; single-USB-face ruling: J852/XMOS only).", 640, 380)
    for ref, x, net in (("TP861", 660, "HOST_PG"), ("TP862", 670, "SOM_RST_N"), ("TP863", 680, "HOST_IRQ_N")):
        tp(ap, ref, x, 340, ("L", net))
    # --- XMOS decoupling (representative; layout: one 100 n per supply pin/paddle, 10 u bulk per rail) - horizontal
    # rows at >= 20 mm pitch so vertical pin stubs can never overlap the row above/below.
    k, v = cp_("c100n")
    for i in range(4):
        ap.place("Device:C", "C86%d" % (4 + i), v, 300 + 15 * i, 230, {"1": G("VAP09"), "2": GNDAP}, **k)
    for i in range(3):
        ap.place("Device:C", "C%d" % (868 + i), v, 300 + 15 * i, 250, {"1": G("VAP_IO"), "2": GNDAP}, **k)
    for i in range(2):
        ap.place("Device:C", "C8%02d" % (71 + i), v, 300 + 15 * i, 270, {"1": G("VAP18"), "2": GNDAP}, **k)
    k, v = ap_("c10u")
    for i, rail in enumerate(("VAP09", "VAP_IO", "VAP18")):
        ap.place("Device:C", "C8%02d" % (73 + i), v, 300 + 15 * i, 290, {"1": G(rail), "2": GNDAP}, **k)
    ap.text("XMOS decoupling per the datasheet checklist: 100 n per VDD pin (x12 incl. the four VDD paddles) + per IO-bank"
            " pin, >= 10 u bulk on each rail, all grounded straight to the paddle-side plane.  Caps shown here are"
            " representative; final count is set at layout.", 300, 300)
    # --- power entry: J854 = RS-50-3.3 DC output landing (bom 23, RULED 2026-11-01, bumped to RS-50 for relay-coil headroom 2026-11-03).  The brick feeds
    #     3.3 V straight in - VAP_IO IS the entry rail; there is no VAP5.  POLARITY IS CRITICAL:
    #     pins 1-2 = +3.3 V (VAP_IO), pins 3-4 = -V return (GND_AP), mirroring the brick's paired TB pins.
    k, v = ap_("pwr4")
    ap.place("Connector_Generic:Conn_01x04", "J854", v, 130, 230,
             {"1": G("VAP_IO"), "2": G("VAP_IO"), "3": GNDAP, "4": GNDAP}, **k)
    ap.text("J854 = island power entry, Phoenix MSTBV 2,5/4-GF-5,08 + MSTB screw plug (mate for the"
            " RS-50-3.3's paired output terminals):  ** POLARITY **  pins 1-2 = +3.3 V (VAP_IO),"
            " pins 3-4 = -V return (GND_AP).  2 x 12 A pins/pole vs 6 A brick rating.", 130, 255)
    # --- XMOS power tree (bom 23, user ruling 2026-11-01: XMOS-prescribed discrete sequencing, NO PMIC):
    #     VAP_IO -> U854 LDO -> VAP18 -> U856 SVS SENSE ~1.65 V trip -> AP09_EN -> U855 buck -> VAP09 -> PG -> RST_N.
    ap.text("XMOS POWER TREE: U854 TLV74318 (EN->VAP_IO always-on) -> VAP18.  U856 TPS389001 watches VAP18"
            " (R857/R858 divider = ~1.65 V trip vs 1.62 V rail min; VDD=VAP_IO, MR->VDD, CT->C882) and releases"
            " AP09_EN (open-drain + R859 pull-up) -> U855 TPS628502 EN: the 0.9 V core buck cannot start until the"
            " 1.8 V IO bank is proven.  U855: MODE->VIN forced-PWM, R861 = COMP/FSET 0R (internal 2.25 MHz),"
            " R862/R863 FB divider 49.9k/100k -> 0.899 V + C881 Cff, L853 1 uH, C879/880 = 2 x 10 u out."
            " U855 PG (open-drain) wire-ANDs XMOS_RST_N with R854/C861 - last-rail-up releases reset,"
            " XMOS ds Fig-27 order: VDDIO -> VDDIOB18 -> VDD -> RST_N.", 420, 345)
    k, v = ap_("ldo18")
    ap.place(LIB("TLV743P"), "U854", v, 450, 380,
             {"IN": G("VAP_IO"), "EN": G("VAP_IO"), "GND": GNDAP, "OUT": G("VAP18"), "NC": ("NC", "")}, **k)
    k, v = ap_("c1uap")
    ap.place("Device:C", "C876", v, 425, 400, {"1": G("VAP_IO"), "2": GNDAP}, **k)
    ap.place("Device:C", "C877", v, 470, 400, {"1": G("VAP18"), "2": GNDAP}, **k)
    k, v = ap_("svs18")
    ap.place(LIB("TPS3890"), "U856", v, 510, 380,
             {"VDD": G("VAP_IO"), "MR": G("VAP_IO"), "CT": ("L", "SVS_CT"),
              "SENSE": ("L", "VAP18_SENSE"), "RESET": ("L", "AP09_EN"), "GND": GNDAP}, **k)
    k, v = ap_("rsvst")
    ap.place("Device:R", "R857", v, 495, 400, {"1": G("VAP18"), "2": ("L", "VAP18_SENSE")}, **k)
    k, v = ap_("rsvsb")
    ap.place("Device:R", "R858", v, 510, 400, {"1": ("L", "VAP18_SENSE"), "2": GNDAP}, **k)
    k, v = ap_("rpen")
    ap.place("Device:R", "R859", v, 525, 400, {"1": G("VAP_IO"), "2": ("L", "AP09_EN")}, **k)
    k, v = ap_("buck09")
    ap.place(LIB("TPS62850"), "U855", v, 570, 380,
             {"VIN": G("VAP_IO"), "EN": ("L", "AP09_EN"), "MODE": G("VAP_IO"), "COMP": ("L", "BUCK_COMP"),
              "SW": ("L", "BUCK_SW"), "FB": ("L", "VAP09_FB"), "PG": ("L", "XMOS_RST_N"), "GND": GNDAP}, **k)
    k, v = ap_("rcomp")
    ap.place("Device:R", "R861", v, 545, 400, {"1": ("L", "BUCK_COMP"), "2": GNDAP}, **k)
    k, v = ap_("lbuck")
    ap.place("Device:L", "L853", v, 615, 380, {"1": ("L", "BUCK_SW"), "2": G("VAP09")}, **k)
    k, v = ap_("rfbt")
    ap.place("Device:R", "R862", v, 635, 400, {"1": G("VAP09"), "2": ("L", "VAP09_FB")}, **k)
    k, v = ap_("rfbb")
    ap.place("Device:R", "R863", v, 650, 400, {"1": ("L", "VAP09_FB"), "2": GNDAP}, **k)
    k, v = ap_("cff")
    ap.place("Device:C", "C881", v, 665, 400, {"1": G("VAP09"), "2": ("L", "VAP09_FB")}, **k)
    k, v = ap_("c10u")
    ap.place("Device:C", "C878", v, 575, 400, {"1": G("VAP_IO"), "2": GNDAP}, **k)
    ap.place("Device:C", "C879", v, 640, 415, {"1": G("VAP09"), "2": GNDAP}, **k)
    ap.place("Device:C", "C880", v, 655, 415, {"1": G("VAP09"), "2": GNDAP}, **k)
    k, v = ap_("cct")
    ap.place("Device:C", "C882", v, 490, 415, {"1": ("L", "SVS_CT"), "2": GNDAP}, **k)
    # --- rail flags for the AP-only nets that no power-output pin drives (VAP18 is driven by U854.OUT;
    # VAP09 arrives through passive L853).  VAP_IO's ONLY flag lives here = its real source, the
    # PS901 RS-50-3.3 brick landing on J854 (GND_AP keeps its carrier-sheet flag).
    for i, rail in enumerate(("VAP09", "USB_VBUS", "USB_GND", "VAP_IO")):
        fx, fy = snap(40), snap(250 + 10 * i)
        ap.power("power:PWR_FLAG", "PWR_FLAG", fx, fy, "#FLG")
        ap.wire(fx, fy, fx, fy + 2.54)
        ap.label(rail, fx, fy + 2.54, 0, "G")
    # --- test points (TP rules c/d): every AP rail on hook pads + the two sequencing nodes (they are
    #     the whole point of the tree - free pads, high bring-up value); GND_AP pads are the probe
    #     returns - never clip a scope ground to GND inside this domain.
    tp(ap, "TP850", 90, 230, G("VAP_IO"))
    tp(ap, "TP851", 90, 250, G("CHASSIS_PE"))
    tp(ap, "TP852", 90, 270, G("VAP18"))
    tp(ap, "TP853", 90, 290, G("VAP09"))
    tp(ap, "TP854", 90, 310, ("L", "PLL_AVDD"))
    tp(ap, "TP855", 170, 230, G("USB_VBUS"))
    tp(ap, "TP856", 170, 250, ("L", "AP09_EN"))
    tp(ap, "TP857", 170, 270, ("L", "XMOS_RST_N"))
    tp(ap, "TP858", 170, 290, G("GND_AP"))
    tp(ap, "TP859", 170, 310, G("USB_GND"))
    tp(ap, "TP860", 170, 330, G("GND_AP"))
    ap.text("DEFERRED: host SoM + radios, AP-board interconnect toward the pre-reg board (J506's PCIe x16 mate is J7705"
            " on PREREG - row-A nets above already match its pad names; physical path TBD pending the AP processor"
            " pick), S/PDIF front end (isolation transformer or TOSLINK -> X1D22, pin currently NC'd),"
            " XMOS I2C GPIO expander if pin budget grows.", 20, 320)

    # ---------------- output-routing sheet (bom 7, RULED 2026-10-07): K4 mute only; level select is digital (K1/K2 struck)
    def op_(key):
        v, fp, mpn, ds = OUT_PARTS[key]
        return dict(footprint=fp, mpn=mpn, descr=ds), v
    out.text("OUTPUT ROUTING (bom 7, user rulings 2026-10-07): electromechanical relays, no MEMS (ADGM3144 rejected: +-10 V stand-off vs 48 V phantom, 150 V HBM at the XLR, open-only = cannot ground the muted output)."
             " Level select 2/4/6 Vrms is DIGITAL (LEVEL register caps VOLUME; SNR 132.8 / 129.3 / 123.3 dB0 sim) - K1/K2 and the R0 tap string are struck: with the V-stage gone (ruling 2) an analog"
             " tap would be a load-dependent divider (-1.7 dB at 600 R) or a switched R_f that moves the 0 V output DC and adds up to +3.1 W held. REV B: the MFB V-stage returns, level select stays DIGITAL (per rev B spec).", 20, 17)
    out.text("K4 = Omron G6K-2F-Y DC3 (2 Form C, single-side stable, 3 V / 33 mA / 100 mW held per channel; DC12 -> DC3 2026-10-10, 12 V is SoM-only): COM = XLR pin, NO = Stage-2 output via 24.9 R, NC = GND. Coil OFF = XLR grounded and amp disconnected -"
             " muted with no power, no FPGA, no pulse; OUT_P/M sit at 0.000 V DC (REV B: MFB strips the +1.65 V CM and the U501 servos keep both axes nulled, sense taps pre-relay) so unmute is thump-free. Unmute requires RLY_LINE_MUTE (GPIO) AND FPGA_DONE (J3 C52 SELECTMAP_DONE,"
             " 1.8 V bank 0) AND PG_ALL (wired-AND power-good: every LDO PG + TPS3890, pull-up to V18 on the POWER sheet - bom 17(m)). U602 SN74LVC1G11 at V18 (1.65-5.5 V part)"
             " -> U601 ULN2003V12 (flyback COM = V33RLY; one package serves both channels, inputs 3-7 grounded). Coils on V33RLY = U603 TPS7A2033 from the 4.3 V pre-reg, EN = UNMUTE_EN_A (post-moat):"
             " the coil rail does not exist until DONE AND PG_ALL AND GPIO (second mute path, survives a shorted U601 output) and its 33 mA steps / flyback never touch V33D (bom 7, 17(e)).", 20, 24)
    out.text("XLR J601/J602 = Neutrik NC3MD-H-B (LOCKED 2026-10-10: D-size black metal shell, gold, horizontal PCB; footprint bfdac:Neutrik_NC3MD-H from the Neutrik drawing - flange reaches 3 mm below the board, board edge >= 20.2 mm in front of the pin row)"
             " Pin 1 = shield, G = shell (both GND here; chassis-vs-signal ground split is a layout/grounding-plan decision - the metal shell bonds to the chassis through the panel screws), 2 = hot (OUT_P), 3 = cold (OUT_M)."
             " G6K-2 pin roles (coil 1(+)/8, COM 3/6, NC 2/7, NO 4/5) read from the KiCad Relay:G6K-2 symbol graphics and matched by the user's GN-relay reading; footprint Relay_SMD:Relay_DPDT_Omron_G6K-2F-Y. 70 C ambient limit: place at the rear-panel edge, away from the I/V heat zone.", 20, 31)
    kk, vk = op_("k4"); kr, vr = op_("rbo"); kx, vx = op_("xlr")
    for i, ch in enumerate(("L", "R")):
        y = 70 + 70 * i
        out.text("%s channel" % ch, 30, y - 12)
        out.place("Device:R", "R%d" % (670 + 2 * i), vr, 50, y - 5, {"1": G("OUT_P_%s" % ch), "2": ("L", "OBP_%s" % ch)}, **kr)
        out.place("Device:R", "R%d" % (671 + 2 * i), vr, 50, y + 10, {"1": G("OUT_M_%s" % ch), "2": ("L", "OBM_%s" % ch)}, **kr)
        out.place("Relay:G6K-2", "K60%d" % (1 + i), vk, 100, y,
                  {"1": G("v33rly"), "8": ("L", "KC_%s" % ch),
                   "3": ("L", "XLR_HOT_%s" % ch), "4": ("L", "OBP_%s" % ch), "2": GND,
                   "6": ("L", "XLR_COLD_%s" % ch), "5": ("L", "OBM_%s" % ch), "7": GND}, **kk)
        out.place("Connector_Audio:XLR3_Ground", "J60%d" % (1 + i), vx, 160, y,
                  {"1": GND, "2": ("L", "XLR_HOT_%s" % ch), "3": ("L", "XLR_COLD_%s" % ch), "G": GND}, **kx)
        krf, vrf = op_("crf")
        out.place("Device:C", "C%d" % (604 + 2 * i), vrf, 135, y - 8, {"1": ("L", "XLR_HOT_%s" % ch), "2": GND}, **krf)
        out.place("Device:C", "C%d" % (605 + 2 * i), vrf, 135, y + 13, {"1": ("L", "XLR_COLD_%s" % ch), "2": GND}, **krf)
    # unmute gate + coil driver (shared by both channels)
    k, v = op_("and3")
    out.place("74xGxx:74LVC1G11", "U602", v, 60, 230, {"1": G("RLY_LINE_MUTE"), "3": G("FPGA_DONE"), "6": G("PG_ALL"), "4": G("unmute_en"), "VCC": G("v18"), "GND": G("gnd_fpga")}, **k)
    k, v = op_("c100n"); out.place("Device:C", "C631", v, 85, 245, {"1": G("v18"), "2": G("gnd_fpga")}, **k)
    k, v = op_("uln")
    out.place("Transistor_Array:ULN2003A", "U601", v, 130, 230,
              {"I1": G("unmute_en_a"), "I2": G("unmute_en_a"), "I3": GND, "I4": GND, "I5": GND, "I6": GND, "I7": GND,
               "GND": GND, "COM": G("v33rly"), "O1": ("L", "KC_L"), "O2": ("L", "KC_R"),
               "O3": ("NC", ""), "O4": ("NC", ""), "O5": ("NC", ""), "O6": ("NC", ""), "O7": ("NC", "")}, **k)
    # dedicated relay-coil LDO: V4P3_RB -> 3.3 V V33RLY (bom 17n: coil steps + flyback on their own pre-reg
    # branch, away from the clock/FF branches), enabled by the same UNMUTE_EN that drives U601
    k, v = op_("ldorly")
    out.place("Regulator_Linear:TPS7A20xxxDBV", "U603", v, 200, 230,
              {"IN": G("v4p3_rb"), "GND": GND, "EN": G("unmute_en_a"), "NC": ("NC", ""), "OUT": G("v33rly")}, **k)
    k, v = op_("c1u")
    out.place("Device:C", "C632", v, 180, 245, {"1": G("v4p3_rb"), "2": GND}, **k)
    out.place("Device:C", "C633", v, 220, 245, {"1": G("v33rly"), "2": GND}, **k)
    out.text("PG_ALL: open-drain wired-AND rail power-good (13 x LDO PG + TPS3890 on V33FF, 10k pull-up to V18 on the POWER sheet) - high = every rail in"
             " regulation. Hardware path, firmware-independent: the UCD90120A telemetry parts are NOT in this chain (bom 17(m)/(m2)).", 20, 265)

    # --- OUT test points: unmute-chain handshakes on hook pads; OUT_P/M (the analog output at the relay
    # contact) on 1.0 mm SMD pads (rule a - low-Z driven node, shortest stub); GND pads below.
    out.text("TEST POINTS (rules a/c/d): unmute chain on hook pads, OUT_P/M analog outputs on 1.0 mm pads, GND below.", 250, 24)
    for i, (net, kind) in enumerate((("v33rly", "tht"), ("v4p3_rb", "tht"), ("rly_line_mute", "tht"),
                                     ("fpga_done", "tht"), ("pg_all", "tht"),
                                     ("out_p_l", "pad"), ("out_m_l", "pad"), ("out_p_r", "pad"), ("out_m_r", "pad"))):
        tp(out, "TP60%d" % i, 275, 40 + 24 * i, G(net), kind=kind)
    tp(out, "TP609", 275, 40 + 24 * 9, G("unmute_en_a"))
    tp(out, "TP610", 275, 40 + 24 * 10, GND)
    tp(out, "TP611", 315, 40 + 24 * 10, GND)

    # ---------------- MOAT sheet (rescell 2026-12-14): 16 x SN74AXC8T245 STRUCK -> 11 x ISO6760FDWR per channel.
    #   FPGA LVCMOS18 data from J4 (DATnn_1V8) crosses the isolation barrier -> DATnn (3.3 V, cell 374A D).
    #   Primary side sits on the NEW GND_FPGA island (J4's ground pins partition there); VDD1 = V18 (SoM
    #   VCCIO), VDD2 = V33FF_L / V33FF_R (per-channel ADP7158 - keeps iso transition current off V_REF_DAC).
    #   ISO6760F = fail-safe LOW: unpowered -> muted for UNMUTE_EN, harmless idle-low for the cell selects.
    #   Pkgs 0..9 carry sel 6g+1..6g+6; pkg 10 carries sel 61..64 + UNMUTE_EN (L crosses to UNMUTE_EN_A;
    #   R's crossing is wired but NC) + 1 spare.
    xlat.text("ISO6760FDWR x22 (rescell moat, user ruling 2026-12-14): J4 LVCMOS18 -> isolation barrier -> 3.3 V DATnn -> cell 374A D."
              " Side 1 on GND_FPGA island + V18 (SoM); side 2 on analog GND + V33FF_x. 100n decoupling each side per pkg."
              " Layout: isolators span the GND_FPGA/analog-GND moat gap; keep a solid keep-out under the barrier, inputs grouped"
              " to J4 like the old translator rule.", 20, 17)
    kx, vx = fp_("iso6760")
    kca, vca = fp_("cxa")
    kcb, vcb = fp_("cxb")
    for gi, (dat, u0, v33) in enumerate((("DAT", 400, "v33ff_l"), ("DATR", 440, "v33ff_r"))):
        xlat.text("%s channel: %snn_1V8 -> %snn, U%d..U%d (11 pkgs: 60 sel in pkgs 0-9, pkg 10 = sel 61-64 + UNMUTE_EN + spare)"
                  % ("LR"[gi], dat, dat, u0, u0 + 10), 20 + gi * 290, 28)
        for g in range(11):
            x, y = 60 + gi * 290 + (g % 3) * 140, 60 + (g // 3) * 95
            nets = {"VDD1": G("v18"), "GND1": G("gnd_fpga"), "VDD2": G(v33), "GND2": GND}
            sigs = (["%s%02d" % (dat, 6 * g + i) for i in range(1, 7)] if g < 10
                    else ["%s%02d" % (dat, i) for i in range(61, 65)] + ["UNMUTE", ""])
            for cnum, s in enumerate(sigs, 1):
                if s == "":
                    nets["IN%d" % cnum] = G("gnd_fpga"); nets["OUT%d" % cnum] = ("NC", "")
                elif s == "UNMUTE":
                    nets["IN%d" % cnum] = G("unmute_en")
                    nets["OUT%d" % cnum] = G("unmute_en_a") if gi == 0 else ("NC", "")
                else:
                    nets["IN%d" % cnum] = G(s + "_1V8"); nets["OUT%d" % cnum] = G(s)
            xlat.place(LIB("ISO6760"), "U%d" % (u0 + g), vx, x, y, nets, **kx)
            xlat.place("Device:C", "C%d" % (u0 + g), vca, x - 40, y + 20, {"1": G("v18"), "2": G("gnd_fpga")}, **kca)
            xlat.place("Device:C", "C%d" % (u0 + g + 20), vcb, x + 40, y + 20, {"1": G(v33), "2": GND}, **kcb)
    # GND_FPGA island flag (island driven by the J4 connector ground pins, partitioned there per the moat ruling)
    fx, fy = snap(430), snap(40)
    xlat.power("power:PWR_FLAG", "PWR_FLAG", fx, fy, "#FLG")
    xlat.wire(fx, fy, fx, fy + 2.54)
    xlat.label("GND_FPGA", fx, fy + 2.54, 0, "G")

    # --- V33FF POL LDO on the XLAT sheet (dual-mono 17(m3): the LDO lives with its heaviest load - the 16
    # translator B-sides + per-cell FF islands via FB).  ADP7158ACPZ-3.3 (2 A, 1.7 nV/rtHz) from V4P3;
    # fixed part: VREG+EN to IN (autostart), REF_SENSE->REF, BYP/REF/VREG 1 uF each, IN/OUT 10 uF, EP = GND.
    # No PG pin on the ADP7158 -> the rail is covered by TPS3890 U1701 on the POWER sheet (bom 17(m)).
    xlat.text("V33FF LDOs (U460 = V33FF_R / U461 = V33FF_L - dual-mono split 2026-10-12, user): ADP7158ACPZ-3.3 each,"
              " ~0.5 A per bank (the single ~1 A rail sat AT the TPS7A4501 derated ceiling - the FF islands and translator"
              " B-sides are now per-channel like every other analog domain). U460 from V4P3_RA, U461 from V4P3_LC (new"
              " third left branch, bom 17o). REF_SENSE->REF (fixed-output config); BYP/REF/VREG 1 uF; EP->GND."
              " Rail-good = TPS3890 U1701 (R) / U1702 (L) on the POWER sheet.", 20, 395)
    for ui, (uref, bnet, outnet) in enumerate(((460, "v4p3_ra", "v33ff_r"), (461, "v4p3_lc", "v33ff_l"))):
        y0 = 425 + 75 * ui
        k, v = pw_("adp7158")
        xlat.place(LIB("ADP7158"), "U%d" % uref, v, 120, y0,
                   {"VIN": G(bnet), "VREG": G(bnet), "EN": G(bnet), "BYP": ("L", "BYP_U%d" % uref),
                    "REF": ("L", "REF_U%d" % uref), "REF_SENSE": ("L", "REF_U%d" % uref), "VOUT": G(outnet),
                    "VOUT_SENSE": G(outnet), "EP": GND}, **k)
        k, v = pw_("c1u")
        xlat.place("Device:C", "C%d" % (480 + 5 * ui), v, 95, y0 + 10, {"1": ("L", "BYP_U%d" % uref), "2": GND}, **k)
        xlat.place("Device:C", "C%d" % (481 + 5 * ui), v, 95, y0 + 20, {"1": ("L", "REF_U%d" % uref), "2": GND}, **k)
        xlat.place("Device:C", "C%d" % (482 + 5 * ui), v, 105, y0 + 20, {"1": G(bnet), "2": GND}, **k)   # VREG bypass
        k, v = pw_("cldo10")
        xlat.place("Device:C", "C%d" % (483 + 5 * ui), v, 140, y0 + 10, {"1": G(bnet), "2": GND}, **k)   # VIN 10u
        xlat.place("Device:C", "C%d" % (484 + 5 * ui), v, 155, y0 + 10, {"1": G(outnet), "2": GND}, **k)  # VOUT 10u
    xlat.text("LAYOUT (mandatory): U461 sits at the NORTH board edge beside the J603 power-entry zone feeding the LEFT"
              " FF island array; U460 sits at the SOUTH edge beside J604 for the RIGHT bank. V4P3_LC/RA run connector ->"
              " VIN short and fat (no meander); each V33FF_x distributes ONLY to its own channel's cell beads + VXB islands"
              " - never cross the board centerline. VOUT_SENSE Kelvin-taps the island midpoint of ITS bank; EP solid to"
              " local GND pour. Keep the two banks' copper isolated (no shared V33FF pour across channels).", 20, 585)

    # --- XLAT test points: representative cell-drive lines (3.3 V B-side, post-translator) through 1k
    # isolation stubs (rule b); rails on hook pads.  Column in the free x>550 strip.
    xlat.text("TEST POINTS (rule b): DAT/DATR cell-drive lines through 1k -> 1.0 mm pad; rails + GND on hook pads.", 545, 40)
    tp(xlat, "TP460", 575, 60, G("v33ff_r"))
    tp(xlat, "TP471", 575, 72, G("v33ff_l"))
    tp(xlat, "TP461", 575, 84, G("v18"))
    tp(xlat, "TP462", 575, 108, G("v4p3_ra"))
    for i, (net, rref) in enumerate((("dat01", "R470"), ("dat32", "R471"), ("dat64", "R472"),
                                     ("datr01", "R473"), ("datr32", "R474"), ("datr64", "R475"))):
        tp_stub(xlat, "TP46%d" % (3 + i), rref, 560, 132 + 24 * i, G(net), "TP_" + net.upper(), pw_)
    tp(xlat, "TP469", 575, 132 + 24 * 6, GND)
    tp(xlat, "TP470", 575, 132 + 24 * 7, GND)

    # ---------------- POWER sheet (2026-10-12): pre-reg harness entry + rail supervisors + PG_ALL only.
    # User ruling: POL LDOs live on the sheets they feed - nothing here consumes a POL rail.
    power.text("PRE-REG ENTRY (bom 17(d)/(l)/(n), option B + per-branch V4P3 2026-10-xx): pre-reg rails enter on two PCIe x4 card-edge"
               " sites - J603 north-center carries the L-branches, J604 south-center the R-branches. Shared rails (one source, two"
               " destinations): P16A (+16.2 V -> +15 V-class POLs), N16A (-16.2 V -> N15A), V8P3 (+8.3 V -> V_REF_DAC, rescell 2026-12-14). V4P3 is FIVE"
               " INDEPENDENT TPS7A4501 outputs on the PREREG sheet, never tied together: V4P3_LA -> V33CLK + P5A_L, V4P3_LB -> V33D + P5A_R,"
               " V4P3_LC -> V33FF_L (FF bank split per channel 2026-10-12), V4P3_RA -> V33FF_R, V4P3_RB -> V33RLY (bom 17o).", 20, 17)
    k, v = pw_("pwrc")
    place_pcie(power, "J603", v, gconn(pcie_conn23("v4p3_la", "v4p3_lb", "v4p3_lc")), "x4", 450, 300, 53, **k)
    place_pcie(power, "J604", v, gconn(pcie_conn23("v4p3_ra", "v4p3_rb")), "x4", 650, 300, 53, **k)
    power.text("Conn1/J506 = west, closest to FPGA (PCIe x16); Conn2/J603 = north-center (PCIe x4); Conn3/J604 = south-center (PCIe x4). All three card-edge sites are on the main-board bottom."
               " The risers are user-made PCBs with card-edge fingers at both ends (SEAR interposers struck 2026-11-16 - not purchasable). Each pre-reg rail sits beside its own GND return; 10 uF"
               " local bulk per rail per connector - the heavy bulk/filtering lives on the pre-reg board. PWR_FLAGs are in the rails table on REFS_L.", 20, 118)
    power.text("Conn1 only (PCIe x16): V12SOM uses 20 side-A contacts with GND returns; V33_IF_IN uses four (A57-A60) inside the return field and feeds the local 1.8 V LDO; it is not VAP_IO/GND_AP.", 20, 136)
    k, v = pw_("cldo10")
    for i, rail in enumerate(("p16a", "n16a", "v8p3", "v4p3_la", "v4p3_lb", "v4p3_lc", "v4p3_ra", "v4p3_rb")):
        power.place("Device:C", "C17%d" % (0 + i), v, 100 + 12 * i, 95, {"1": G(rail), "2": GND}, **k)
        power.place("Device:C", "C172%d" % i, v, 200 + 12 * i, 95, {"1": G(rail), "2": GND}, **k)
    power.text("PG_ALL = wired-AND of every POL power-good, HARDWARE ONLY (bom 17(m)): 6 x LT3045 + 2 x LT3094 + V33CLK LT3045 PG pins"
               " (open-collector) + U1701/U1702 TPS3890 RESETs (one per V33FF bank); pull-up R1701 10k to V18 (SoM rail - sets the 1.8 V logic level for U602 and the FPGA IO)."
               " High = all analog + clock rails in regulation -> OUT sheet U602 unmute gate (with RLY_LINE_MUTE + FPGA_DONE) and FPGA J1-B7/N29 (PG_ALL)"
               " for the soak/unmute sequencer. The UCD90120A monitors on CTRL are TELEMETRY ONLY - a blank UCD cannot unmute or hold the output.", 20, 150)
    # no PWR_FLAG on PG_ALL: it is an open-collector wired-AND, not a power rail - a flag (power_out)
    # would be an ERC pin_to_pin error against the 14 LDO PG pins.  R1701 is the (passive) pull-up.
    k, v = pw_("rrst")
    power.place("Device:R", "R1701", v, 60, 190, {"1": G("v18"), "2": G("pg_all")}, **k)
    # TPS389001 supervisor on each V33FF bank (the POL rails with no PG pin - the two ADP7158s).
    # Adjustable variant: VITN 1.15 V on SENSE -> 162k/100k divider trips at ~3.01 V (~91 % of 3.3 V).
    # VDD = that bank's own V4P3 branch so the supervisor stays alive through a V33FF_x collapse;
    # MR->VDD (no manual reset), CT open (min ~25 us).  Both RESETs join the PG_ALL wired-AND.
    for si, (uref, bnet, srail) in enumerate(((1701, "v4p3_ra", "v33ff_r"), (1702, "v4p3_lc", "v33ff_l"))):
        sns, xr = "SNS_V33FF_%s" % srail[-1].upper(), 70 * si
        k, v = pw_("tps3890")
        power.place(LIB("TPS3890"), "U%d" % uref, v, 160 + xr, 195,
                    {"VDD": G(bnet), "GND": GND, "MR": G(bnet), "CT": ("NC", ""),
                     "SENSE": ("L", sns), "RESET": G("pg_all")}, **k)
        k, v = pw_("rp01", "162k", "1623")
        power.place("Device:R", "R%d" % (1702 + 10 * si), v, 135 + xr, 185, {"1": G(srail), "2": ("L", sns)}, **k)
        k, v = pw_("rp01", "100k", "1003")
        power.place("Device:R", "R%d" % (1703 + 10 * si), v, 135 + xr, 200, {"1": ("L", sns), "2": GND}, **k)
        k, v = pw_("cpgfb")
        power.place("Device:C", "C%d" % (1710 + 2 * si), v, 148 + xr, 195, {"1": ("L", sns), "2": GND}, **k)
        k, v = pw_("cbpcap")
        power.place("Device:C", "C%d" % (1711 + 2 * si), v, 190 + xr, 210, {"1": G(bnet), "2": GND}, **k)
    power.text("U1701/U1702 TPS389001: SENSE divider 162k/100k = 3.01 V trip on V33FF_R / V33FF_L (VITN 1.15 V, SBVS227 - the 400 mV"
               " figure in the 17(m) notes was wrong). Both RESETs join the PG_ALL wired-AND.", 130, 225)

    # --- POWER test points (rule c/d): the five pre-reg branches + PG_ALL + both V33FF sense nodes + V18 on
    # hook pads; two GND pads for short-spring probe grounds.
    power.text("TEST POINTS (rules c/d): pre-reg rails / PG_ALL / SNS_V33FF_x on hook pads; GND at the end.", 40, 232)
    for i, net in enumerate(["p16a", "n16a", "v8p3", "v4p3_la", "v4p3_lb", "v4p3_lc", "v4p3_ra", "v4p3_rb", "v18", "pg_all"]):
        tp(power, "TP17%02d" % i, 40 + 32 * i, 255, G(net))
    tp(power, "TP1710", 40 + 32 * 10, 255, ("L", "SNS_V33FF_R"))
    tp(power, "TP1711", 40 + 32 * 11, 255, ("L", "SNS_V33FF_L"))
    tp(power, "TP1712", 40 + 32 * 12, 255, GND)
    tp(power, "TP1713", 40 + 32 * 13, 255, GND)

    bringup.text("MANUAL TESTS: SW9000 SELECT = 1/2/3 presses in a fixed 3-second window; SW9001 STEP holds each condition until pressed."
                 " TEST_ACTIVE flashes 1/2/3 Hz while CELL / DC / 1-20kHz is active. Extra STEP after final R condition completes; SELECT hold 2s cancels."
                 " XLR stays muted. GPIOs use SoM V18; indicator current comes only from V12SOM, not analog rails.", 20, 18)
    bringup.text("Rail LEDs: rough presence only, nominal ~500uA using Vf~1.8V. No precision references or bias nodes loaded."
                 " Mount each indicator near its named supply/entry; GND_AP stays isolated. Series current resistor can be removed for diagnostic comparison."
                 " V18 indication is buffered from V12SOM because 1.8V cannot guarantee red-LED headroom; brightness is not a voltage limit check."
                 " VAP18/VAP09 carry no LEDs (user ruling) - probe them on the AP-sheet TP bank instead.", 20, 115)
    rfoot = FP["R0603"]
    led_kw = dict(footprint=FP["LED0603"], mpn="APT1608LSECK/J3-PRV",
                  descr="Kingbright low-current red 0603; nominal 500uA bring-up indicator (locked). Datasheet light output specified at 2mA; verify visibility at 500uA on first article.")
    for i, net in enumerate(("TEST_SELECT_N", "TEST_STEP_N")):
        x = 55 + 100 * i
        raw = ("L", "BUTTON%d" % i)
        bringup.place("Switch:SW_Push", "SW%d" % (9000 + i), "SELECT" if i == 0 else "STEP", x, 65,
                      {"1": raw, "2": GND}, footprint="Button_Switch_SMD:SW_Push_1P1T_NO_Vertical_Wuerth_434133025816", mpn="434133025816")
        k, v = pw_("rmon", "10k", "1002")
        bringup.place("Device:R", "R%d" % (9100 + 2 * i), v, x - 20, 45, {"1": G("V18"), "2": raw}, **k)
        k, v = pw_("rmon", "1k", "1001")
        bringup.place("Device:R", "R%d" % (9101 + 2 * i), v, x + 25, 65, {"1": raw, "2": G(net)}, **k)
    led_rails = [("P16A", "28.7k", "2872", False), ("N16A", "28.7k", "2872", True),
                 ("V8P3", "13k", "1302", False), ("V4P3_LA", "4.99k", "4991", False),
                 ("V4P3_LB", "4.99k", "4991", False), ("V4P3_LC", "4.99k", "4991", False),
                 ("V4P3_RA", "4.99k", "4991", False),
                 ("V4P3_RB", "4.99k", "4991", False),
                 ("V12SOM", "20.5k", "2052", False), ("V33CLK", "3.01k", "3011", False),
                 ("V33FF_L", "3.01k", "3011", False), ("V33FF_R", "3.01k", "3011", False),
                 ("V33D", "3.01k", "3011", False),
                 ("VREF_DAC_L", "3.01k", "3011", False), ("P15A_L", "26.7k", "2672", False),
                 ("N15A_L", "26.7k", "2672", True),
                 ("V33RLY", "3.01k", "3011", False), ("VAP_IO", "3.01k", "3011", False),
                 ("VREF_DAC_R", "3.01k", "3011", False), ("P15A_R", "26.7k", "2672", False),
                 ("N15A_R", "26.7k", "2672", True)]
    for i, (rail, value, code, negative) in enumerate(led_rails):
        x, y = 45 + (i % 8) * 65, 155 + (i // 8) * 75
        ret = G("GND_AP") if rail == "VAP_IO" else GND
        led_node = ("L", "LED_%s" % rail)
        k, v = pw_("rmon", value, code)
        bringup.place("Device:R", "R%d" % (9000 + i), v, x, y, {"1": G(rail), "2": led_node}, **k)
        bringup.place("Device:LED", "D%d" % (9000 + i), rail, x, y + 23,
                      {"A": ret if negative else led_node, "K": led_node if negative else ret}, **led_kw)
    for i, (source, title, x, y) in enumerate((("V18", "V18_PRESENT", 450, 65), ("TEST_LED", "TEST_ACTIVE", 325, 65))):
        base, cathode, anode = (("L", "%s_%s" % (title, n)) for n in ("B", "K", "A"))
        k, v = pw_("rmon", "10k", "1002")
        bringup.place("Device:R", "R%d" % (9110 + 3 * i), v, x - 25, y, {"1": G(source), "2": base}, **k)
        k, v = pw_("rmon", "1M", "1004")
        bringup.place("Device:R", "R%d" % (9111 + 3 * i), v, x - 25, y + 22, {"1": base, "2": GND}, **k)
        k, v = cp_("npn")
        bringup.place("Transistor_BJT:MMBT3904", "Q%d" % (9000 + i), v, x, y, {"B": base, "E": GND, "C": cathode}, **k)
        k, v = pw_("rmon", "20k", "2002")
        bringup.place("Device:R", "R%d" % (9112 + 3 * i), v, x + 25, y - 22, {"1": G("V12SOM"), "2": anode}, **k)
        bringup.place("Device:LED", "D%d" % (9000 + len(led_rails) + i), title, x, y - 22, {"A": anode, "K": cathode}, **led_kw)

    # ---------------- PREREG sheet (bom 17n): Tub 1 low-voltage front end.  This is a SEPARATE PCB in the
    # power tub - every symbol on this sheet is emitted with on_board=no so it documents the build but never
    # enters the main-board netlist/PCB.  Per channel: 6 VAC / 20 VA chassis transformer (off-board, terminal
    # block J70x) -> 4 x V10P10 Schottky bridge -> 4 x 10,000 uF/63 V reservoir + film + bleeder -> two
    # independent TPS7A4501 branches @ 4.3 V (<=1 A each derated) -> PCIe x4 mate to J603/J604.
    prereg.text("TUB 1 PRE-REGULATOR BOARD (bom 17o) - SEPARATE PCB: all symbols here are on_board=no. One 6 VAC / 20 VA"
                " R-core transformer per channel - THT, SOLDERED ON THIS BOARD (ACENTRY sheet); secondaries land directly on"
                " the bridge diodes (AC6_x1/AC6_x2 globals). Branches are"
                " NEVER paralleled: each TPS7A4501 output is an independent rail. V4P3_LA->V33CLK+P5A_L, V4P3_LB->V33D+P5A_R,"
                " V4P3_LC->V33FF_L (U705, FF dual-mono split), V4P3_RA->V33FF_R, V4P3_RB->V33RLY. J703 mates main-board J603"
                " (Conn2 north), J704 mates J604 (Conn3 south) through the user-made PCIe riser PCBs.", 20, 17)
    prereg.text("Reservoir sizing (per transformer, 2 A DC worst): 4 x 10,000 uF/63 V KEMET ALC70 = 40 mF; ~0.6 V pp ripple at"
                " 50 Hz/-10% line -> trough ~6.1 V at the caps vs the 4.8 V floor (4.3 V out + 0.5 V TPS7A4501 dropout budget). P16A/N16A/V8P3"
                " stages are DRAWN below (bottom strip, 2026-10-28; universal input since 2026-10-30). Mains fuse/switch/inlet"
                " filter live in the chassis DD12 PEM (see ACENTRY); PE bond at the module.", 20, 24)
    def preg_(key, value=None, code=None):
        return pw_(key, value, code)
    # channel block: (x offset, transformer ref, diode refs, cap refs, bleeder, ldo defs, ac nets, raw net)
    # Refdes: Tub-1 uses the 77xx block (the R-channel chan_ref offset lands plain 7xx on refs_r - collision fix 2026-10-26)
    for bi, (bx, jref, dbase, cbase, rref, ldo, ac1, ac2, raw) in enumerate((
            (40,  "J7701", 7701, 7701, 7701, ((7701, "v4p3_la"), (7702, "v4p3_lb"), (7705, "v4p3_lc")), "AC6_L1", "AC6_L2", "VRAW6_L"),
            (290, "J7702", 7705, 7711, 7702, ((7703, "v4p3_ra"), (7704, "v4p3_rb")), "AC6_R1", "AC6_R2", "VRAW6_R"))):
        k, v = preg_("d18br")
        prereg.place("Device:D_Schottky", "D%d" % (dbase + 0), v, bx + 35, 55, {"A": ("G", ac1), "K": ("L", raw)}, **k)
        prereg.place("Device:D_Schottky", "D%d" % (dbase + 1), v, bx + 50, 55, {"A": ("G", ac2), "K": ("L", raw)}, **k)
        prereg.place("Device:D_Schottky", "D%d" % (dbase + 2), v, bx + 65, 55, {"A": GND, "K": ("G", ac1)}, **k)
        prereg.place("Device:D_Schottky", "D%d" % (dbase + 3), v, bx + 80, 55, {"A": GND, "K": ("G", ac2)}, **k)
        # Per-diode RC snubber (bom 17p, Hagerman damping of the commutation snap): 100 n C0G + 22 R
        # series across each diode.  Snub junctions are sheet-local SNn nets.
        sb = 7771 + 10 * bi
        for si, (a_net, k_net) in enumerate(((ac1, raw), (ac2, raw), ("GND", ac1), ("GND", ac2))):
            k, v = preg_("csnub")
            prereg.place("Device:C", "C%d" % (sb + si), v, bx + 35 + 15 * si, 70,
                         {"1": ("G", a_net) if a_net != "GND" else GND, "2": ("L", "SN%d" % (sb + si))}, **k)
            k, v = preg_("rsnub")
            prereg.place("Device:R", "R%d" % (sb + si), v, bx + 35 + 15 * si, 82,
                         {"1": ("L", "SN%d" % (sb + si)), "2": GND if k_net == "GND" else (("G", k_net) if k_net.startswith("AC") else ("L", k_net))}, **k)
        fx, fy = snap(bx + 15), snap(90)
        prereg.power("power:PWR_FLAG", "PWR_FLAG", fx, fy, "#FLG")
        prereg.wire(fx, fy, fx, fy + 2.54)
        prereg.label(raw, fx, fy + 2.54, 0, "L")
        k, v = preg_("cres10m")
        for i in range(4):
            prereg.place("Device:C", "C%d" % (cbase + i), v, bx + 40 + 10 * i, 95, {"1": ("L", raw), "2": GND}, **k)
        k, v = preg_("cfilm1u")
        prereg.place("Device:C", "C%d" % (cbase + 4), v, bx + 85, 95, {"1": ("L", raw), "2": GND}, **k)
        k, v = preg_("cbpcap")
        prereg.place("Device:C", "C%d" % (cbase + 5), v, bx + 100, 95, {"1": ("L", raw), "2": GND}, **k)
        k, v = preg_("rbl1k")
        prereg.place("Device:R", "R%d" % rref, v, bx + 115, 95, {"1": ("L", raw), "2": GND}, **k)
        # pi stage: small series R -> filtered LDO feed (thermal sharing + ~15 dB @100 Hz).
        # VRAW6 headroom is thin (~3.2 V) so the R stays small - tune at bench.
        k, v = preg_("rpi", "0.47", "CSRN2512FKR470")
        prereg.place("Device:R", "R%d" % (rref + 10), v, bx + 130, 95,
                     {"1": ("L", raw), "2": ("L", raw + "_F")}, **k)
        # the filtered feed is reached only through the passive pi R -> its own flag (source = R-core chain)
        fx, fy = snap(bx + 15), snap(100)
        prereg.power("power:PWR_FLAG", "PWR_FLAG", fx, fy, "#FLG")
        prereg.wire(fx, fy, fx, fy + 2.54)
        prereg.label(raw + "_F", fx, fy + 2.54, 0, "L")
        for li, (uref, outnet) in enumerate(ldo):
            uy = 140 + 62 * li
            adj = "ADJ_U%d" % uref
            cb = 7720 + 10 * (uref - 7701)   # U7701->C7721.., U7702->C7731.., U7703->C7741.., U7704->C7751..
            rb = 7720 + 10 * li + 5 * bi
            k, v = preg_("tps4501")
            prereg.place(LIB("TPS7A4501"), "U%d" % uref, v, bx + 45, uy,
                         {"IN": ("L", raw + "_F"), "SHDN": ("L", raw + "_F"), "GND": GND,
                          "OUT": G(outnet), "ADJ": ("L", adj)}, **k)
            # SHDN tied to IN: TI's 0.9-2 V ON / 0.25-0.75 V OFF spread makes a divider UVLO
            # meaningless.  IN caps sit on the filtered (regulator) side of the pi R.
            k, v = preg_("cldo10")
            prereg.place("Device:C", "C%d" % (cb + 1), v, bx + 25, uy - 8, {"1": ("L", raw + "_F"), "2": GND}, **k)
            prereg.place("Device:C", "C%d" % (cb + 3), v, bx + 75, uy - 8, {"1": G(outnet), "2": GND}, **k)
            prereg.place("Device:C", "C%d" % (cb + 4), v, bx + 90, uy - 8, {"1": G(outnet), "2": GND}, **k)
            k, v = preg_("cbpcap")
            prereg.place("Device:C", "C%d" % (cb + 2), v, bx + 25, uy + 8, {"1": ("L", raw + "_F"), "2": GND}, **k)
            prereg.place("Device:C", "C%d" % (cb + 5), v, bx + 105, uy - 8, {"1": G(outnet), "2": GND}, **k)
            k, v = preg_("rp01", "25.5k", "2552")
            prereg.place("Device:R", "R%d" % (rb + 1), v, bx + 60, uy - 15, {"1": G(outnet), "2": ("L", adj)}, **k)
            k, v = preg_("rp01", "10k", "1002")
            prereg.place("Device:R", "R%d" % (rb + 2), v, bx + 60, uy + 15, {"1": ("L", adj), "2": GND}, **k)
            k, v = preg_("c10n")
            prereg.place("Device:C", "C%d" % (cb + 6), v, bx + 75, uy + 15, {"1": ("L", adj), "2": GND}, **k)
    # --- shared rails (REVISED 2026-11-29 user: buck pre-reg) + T903 9 VAC -> +8.3 V.  Both feed BOTH PCIe mates.
    #     T902 = 2x18 VAC / 1.0 A, one coil per rail, each into its OWN full bridge (no centre tap):
    #       coil A -> D7801-04 -> VRAW16P (GND-referenced) -> U7813 LMR38010F -> VBK16P = +17.16 V
    #       coil B -> D7805-08 -> FLOATING bank VRAWN_HI over VBK16N -> U7814 LMR38010F whose OUTPUT is
    #         tied to system GND, so its own GND pin = VBK16N = -17.16 V (same part, same layout).
    #     -> 2-stage LC (10 uH / 2x10 uF X7R + 1 R/100 uF damper) -> VRAW16x_F -> 6x LT3045 / 6x LT3094.
    #     Bench 2026-11-29: 21.59 VAC no-load @ 121.34 V mains -> 32.7 V raw peak @ 132 V line (~39 V before
    #     the aux OV trip opens the SSRs) - inside the 80 V buck rating (the old direct-LDO feed was not).
    prereg.text("SHARED-RAIL STAGES (REVISED 2026-11-29 user: buck pre-reg; universal input via the SSR tap selector): T902 2x18 VAC / 1.0 A,"
                " one coil per rail, each into its own bridge (no centre tap). Coil A -> D7801-D7804 -> VRAW16P (2x10 mF/63 V) -> U7813"
                " LMR38010F @ 400 kHz -> VBK16P +17.16 V. Coil B -> D7805-D7808 -> FLOATING bank VRAWN_HI/VBK16N -> U7814 LMR38010F with"
                " its OUTPUT tied to GND, so its GND pin = VBK16N = -17.16 V. Raw worst no-load peak 32.7 V (bench-scaled; ~39 V before the"
                " OV trip) vs the 80 V buck rating. Each buck -> 2-stage LC (SRR1260-100M + 2x10 uF X7R + 1 R/100 uF damper, ~62 dB/stage"
                " @ 400 kHz) -> VRAW16x_F -> 6x parallel LT3045 = P16A +16.2 V / 6x parallel LT3094 = N16A -16.2 V (~1 V headroom = PSRR"
                " spec point; shared SET 600 uA x 27.0k, ~20 mR ballast per OUT, PGFB 475k/10k -> PG_ALL, EN/UV 120k/10k ~16.0 V)."
                " Free-run 400 kHz (RT 64.9k); DNP C on RT/SYNC + SYNC pad = optional clock sync later. T903 9 VAC -> bridge -> ~12 V raw"
                " -> U7901 TPS7A4501 = V8P3 8.35 V (59k/10k on 1.21 V).", 20, 300)
    ax, ay = 40, 340
    def n16(name):
        if name == "GND":
            return GND
        return G(name) if name.startswith("AC") else ("L", name)
    # two full bridges (one per coil), per-diode Hagerman RC snubbers
    for di, (an, kn) in enumerate((("AC18A_1", "VRAW16P"), ("AC18A_2", "VRAW16P"),
                                   ("GND", "AC18A_1"), ("GND", "AC18A_2"),
                                   ("AC18B_1", "VRAWN_HI"), ("AC18B_2", "VRAWN_HI"),
                                   ("VBK16N", "AC18B_1"), ("VBK16N", "AC18B_2"))):
        k, v = preg_("d18br")
        prereg.place("Device:D_Schottky", "D%d" % (7801 + di), v, ax + 35 + 15 * di, ay + 30,
                     {"A": n16(an), "K": n16(kn)}, **k)
        sn = "SN%d" % (7891 + di)
        k, v = preg_("csnub")
        prereg.place("Device:C", "C%d" % (7891 + di), v, ax + 35 + 15 * di, ay + 45,
                     {"1": n16(an), "2": ("L", sn)}, **k)
        k, v = preg_("rsnub")
        prereg.place("Device:R", "R%d" % (7891 + di), v, ax + 35 + 15 * di, ay + 57,
                     {"1": ("L", sn), "2": n16(kn)}, **k)
    for i, raw in enumerate(("VRAW16P", "VRAWN_HI", "VBK16N", "VRAW16P_F", "VRAW16N_F")):
        fx, fy = snap(ax + 15), snap(ay + 36 + 10 * i)
        prereg.power("power:PWR_FLAG", "PWR_FLAG", fx, fy, "#FLG")
        prereg.wire(fx, fy, fx, fy + 2.54)
        prereg.label(raw, fx, fy + 2.54, 0, "L")
    # cap row at ay+75 (not +70): the 8-diode snubber row now reaches x=180 and its labels sat on the cap row's
    # reservoirs: + bank to GND, - bank FLOATING (VRAWN_HI over VBK16N)
    BKN = ("L", "VBK16N")
    k, v = preg_("cres18")
    for i, (ref, hi, lo) in enumerate((("C7801", "VRAW16P", GND), ("C7802", "VRAW16P", GND),
                                       ("C7803", "VRAWN_HI", BKN), ("C7804", "VRAWN_HI", BKN))):
        prereg.place("Device:C", ref, v, ax + 40 + 15 * i, ay + 75, {"1": ("L", hi), "2": lo}, **k)
    k, v = preg_("cfilm1u")
    for i, (ref, hi, lo) in enumerate((("C7805", "VRAW16P", GND), ("C7806", "VRAWN_HI", BKN))):
        prereg.place("Device:C", ref, v, ax + 105 + 15 * i, ay + 75, {"1": ("L", hi), "2": lo}, **k)
    # HF bypass on the raw banks: 50 V part (the old cbpcap here was a 16 V 0603 on a 33 V node)
    k, v = preg_("c100n50")
    for i, (ref, hi, lo) in enumerate((("C7807", "VRAW16P", GND), ("C7808", "VRAWN_HI", BKN))):
        prereg.place("Device:C", ref, v, ax + 140 + 15 * i, ay + 75, {"1": ("L", hi), "2": lo}, **k)
    # bleeders: 4.99k = 6.6 mA / 0.22 W at the 33 V peak (44 % of the 0.5 W TNPW2010; was 1k = 1.1 W)
    k, v = preg_("rbleed", "4.99k", "4K99")
    for i, (ref, hi, lo) in enumerate((("R7801", "VRAW16P", GND), ("R7802", "VRAWN_HI", BKN))):
        prereg.place("Device:R", ref, v, ax + 175 + 15 * i, ay + 75, {"1": ("L", hi), "2": lo}, **k)
    # LDO-bank input cap on each filtered feed (datasheet min 4.7 uF on IN)
    k, v = preg_("cldo50")
    for i, (ref, net) in enumerate((("C7848", "VRAW16P_F"), ("C7878", "VRAW16N_F"))):
        prereg.place("Device:C", ref, v, ax + 235 + 15 * i, ay + 75,
                     {"1": ("L", net), "2": GND}, **k)

    def buck16(neg, x0):
        """LMR38010F buck + 2-stage LC.  neg: floating buck - IC GND = VBK16N, OUTPUT = system GND."""
        sx = "N" if neg else "P"
        u, lb, lf1, lf2 = (7814, 7802, 7804, 7806) if neg else (7813, 7801, 7803, 7805)
        cb, rb, tpr = (7824, 7810, 7730) if neg else (7809, 7805, 7729)
        vin = ("L", "VRAWN_HI") if neg else ("L", "VRAW16P")
        bg = BKN if neg else GND
        vout = GND if neg else ("L", "VBK16P")
        hot = BKN if neg else ("L", "VBK16P")
        rt, fb, bst, sw, syn = [("L", "%s16%s" % (n, sx)) for n in ("RT", "FB", "BST", "SW", "SYNC")]
        vf, out = ("L", "VF16" + sx), ("L", "VRAW16%s_F" % sx)
        k, v = preg_("buck16")
        prereg.place(LIB("LMR38010"), "U%d" % u, v, x0 + 40, 555,
                     {"VIN": vin, "EN": vin, "GND": bg, "PAD": bg, "RT": rt, "FB": fb,
                      "PG": ("NC", ""), "BOOT": bst, "SW": sw}, **k)
        def damper(cref, rref, node, dmp):
            # electrolytic + toward the more positive node: + rail = node->C->R->GND, - rail = GND->R->C->node
            cn = {"1": dmp, "2": node} if neg else {"1": node, "2": dmp}
            return [("cdamp", "C%d" % cref, cn, "Device:C_Polarized", None, None),
                    ("rdamp", "R%d" % rref, {"1": dmp, "2": GND}, "Device:R", None, None)]
        row = [("cin100", "C%d" % cb, {"1": vin, "2": bg}, "Device:C", None, None),
               ("cin100", "C%d" % (cb + 1), {"1": vin, "2": bg}, "Device:C", None, None),
               ("cbyp100", "C%d" % (cb + 2), {"1": vin, "2": bg}, "Device:C", None, None),
               ("c100n50", "C%d" % (cb + 3), {"1": bst, "2": sw}, "Device:C", None, None),
               ("rrt", "R%d" % rb, {"1": rt, "2": bg}, "Device:R", None, None),
               ("lbuck16", "L%d" % lb, {"1": sw, "2": vout}, "Device:L", None, None)]
        row += [("cldo50", "C%d" % (cb + 4 + j), {"1": vout, "2": bg}, "Device:C", None, None) for j in range(4)]
        row += [("rp01", "R%d" % (rb + 1), {"1": vout, "2": fb}, "Device:R", "100k", "1003"),
                ("rp01", "R%d" % (rb + 2), {"1": fb, "2": bg}, "Device:R", "6.19k", "6191"),
                ("csync", "C%d" % (cb + 8), {"1": rt, "2": syn}, "Device:C", None, None),
                ("lflt16", "L%d" % lf1, {"1": hot, "2": vf}, "Device:L", None, None),
                ("cldo50", "C%d" % (cb + 9), {"1": vf, "2": GND}, "Device:C", None, None),
                ("cldo50", "C%d" % (cb + 10), {"1": vf, "2": GND}, "Device:C", None, None)]
        row += damper(cb + 11, rb + 3, vf, ("L", "DMP16%s1" % sx))
        row += [("lflt16", "L%d" % lf2, {"1": vf, "2": out}, "Device:L", None, None),
                ("cldo50", "C%d" % (cb + 12), {"1": out, "2": GND}, "Device:C", None, None),
                ("cldo50", "C%d" % (cb + 13), {"1": out, "2": GND}, "Device:C", None, None)]
        row += damper(cb + 14, rb + 4, out, ("L", "DMP16%s2" % sx))
        for j, (key, ref, nets, sym, val, code) in enumerate(row):
            k, v = preg_(key, val, code)
            prereg.place(sym, ref, v, x0 + 15 * j, 578, nets, dnp=(key == "csync"), **k)
        tp(prereg, "TP%d" % tpr, x0 + 15 * len(row), 578, syn, kind="pad")
        prereg.text("U%d %s; FB 100k/6.19k on 1.0 V = 17.16 V; RT 64.9k = 400 kHz; EN -> VIN; PG unused; C%d DNP = sync option"
                    % (u, "-16 V FLOATING buck: IC GND = VBK16N (-17.16 V), OUTPUT -> system GND" if neg else
                       "+16 V buck: VRAW16P -> VBK16P (+17.16 V)", cb + 8), x0, 540, size=1.2)
    buck16(False, 40)
    buck16(True, 430)
    # regulators: 6x parallel LT3045 -> P16A (+16.2 V); 6x parallel LT3094 -> N16A (-16.2 V).
    # RULED 2026-11-03 (user): replaces LM317/LM337 - class-A I/V+V loads draw ~0.4-0.5 A CONTINUOUS,
    # so ~3.9 W is spread across 6 dies (~0.65 W each, ~26 C rise, ~39 C junction margin @60 C amb).
    # Parallel topology per ADI datasheet: all SET pins share ONE SET node; the single R_SET scales by
    # N (Vout = N*100uA x R_SET -> 16.2 V / 600 uA = 27.0k), ~20 mR ballast on each OUT for sharing,
    # all OUTS sense the common output node, one shared PGFB divider, all PGs wire-AND -> PG_ALL.
    for ni, (rbase, ob, sym, pk, inn, outn, neg, ypos, setnet) in enumerate((
            (7801, 7801, "Regulator_Linear:LT3045xMSE", "lt3045", "VRAW16P_F", "P16A", False, 105, "SET_P16A"),
            (7807, 7831, "Regulator_Linear:LT3094xMSE", "lt3094", "VRAW16N_F", "N16A", True,  175, "SET_N16A"))):
        # pitch 28 (was 25): die i's OUT-side label lands at ux+12.7 and die i+1's IN-side label
        # snapped to ux+25-12.7 = the SAME point -> different-named labels coincided and merged
        # VRAW16x_F into BAL_*/P16A (IN shorted to OUT through the ballast chain).  28 mm keeps
        # every left/right label anchor on distinct snapped points.
        for i in range(6):
            ux = ax + 30 + 28 * i
            k, v = preg_(pk)
            nets = {"IN": ("L", inn), "EN/UV": ("L", "ENUV_%s" % outn), "PG": G("pg_all"),
                    "PGFB": ("L", "PGF_%s" % outn), "SET": ("L", setnet),
                    "ILIM": GND, "GND": GND, "OUTS": G(outn.lower()),
                    "OUT": ("L", "BAL_%s%d" % (outn, i))}
            if neg:
                nets["VIOC"] = GND
            prereg.place(sym, "U%d" % (rbase + i), v, ux, ay + ypos, nets, **k)
            k, v = preg_("rbal")
            # ux+17 (was +15): a vertical Device:R stub at ux+15 snapped onto die i+1's IN label
            # anchor (ux+15.3) and merged VRAW16x_F into the ballast node on the N16A bank.
            prereg.place("Device:R", "R%d" % (ob + 20 + i), v, ux + 17, ay + ypos,
                         {"1": ("L", "BAL_%s%d" % (outn, i)), "2": G(outn.lower())}, **k)
            k, v = preg_("cldo10")
            prereg.place("Device:C", "C%d" % (ob + 40 + i), v, ux, ay + ypos - 12,
                         {"1": G(outn.lower()), "2": GND}, **k)
        # input-UVLO via EN/UV (threshold ~1.23 V): shared divider 120k/10k trips at ~16.0 V on the
        # ~17.1 V filtered buck feed (2026-11-29; was 130k = 17.2 V on the old ~24 V raw feed).
        k, v = preg_("rp01", "120k", "1203")
        prereg.place("Device:R", "R%d" % (ob + 33), v, ax + 240, ay + ypos,
                     {"1": ("L", inn), "2": ("L", "ENUV_%s" % outn)}, **k)
        k, v = preg_("rp01", "10k", "1002")
        prereg.place("Device:R", "R%d" % (ob + 34), v, ax + 240, ay + ypos + 12,
                     {"1": ("L", "ENUV_%s" % outn), "2": GND}, **k)
        # shared SET node: one R_SET + 4.7uF (N x 100 uA flows through it)
        k, v = preg_("rp01", "27.0k", "2702")
        prereg.place("Device:R", "R%d" % (ob + 30), v, ax + 195, ay + ypos,
                     {"1": ("L", setnet), "2": GND}, **k)
        k, v = preg_("rcset")
        prereg.place("Device:C", "C%d" % (ob + 50), v, ax + 195, ay + ypos + 15,
                     {"1": ("L", setnet), "2": GND}, **k)
        # shared PGFB divider: OUT->475k->PGF->10k->GND + 1 nF (+-0.30 V trip ~ 90% of 16.2 V)
        k, v = preg_("rp01", "475k", "4753")
        prereg.place("Device:R", "R%d" % (ob + 31), v, ax + 210, ay + ypos,
                     {"1": G(outn.lower()), "2": ("L", "PGF_%s" % outn)}, **k)
        k, v = preg_("rp01", "10k", "1002")
        prereg.place("Device:R", "R%d" % (ob + 32), v, ax + 210, ay + ypos + 12,
                     {"1": ("L", "PGF_%s" % outn), "2": GND}, **k)
        k, v = preg_("cpgfb")
        prereg.place("Device:C", "C%d" % (ob + 51), v, ax + 225, ay + ypos + 12,
                     {"1": ("L", "PGF_%s" % outn), "2": GND}, **k)
    # --- T903 9 VAC -> V8P3 +8.35 V (single rail feeding both channels' V_REF_DAC LDOs, rescell)
    bx9 = 320
    for di, (an, kn) in enumerate((("AC9_1", "VRAW9"), ("AC9_2", "VRAW9"),
                                   ("GND", "AC9_1"), ("GND", "AC9_2"))):
        k, v = preg_("d18br")
        prereg.place("Device:D_Schottky", "D%d" % (7901 + di), v, bx9 + 35 + 15 * di, ay + 30,
                     {"A": GND if an == "GND" else G(an),
                      "K": ("L", kn) if kn == "VRAW9" else G(kn)}, **k)
        sn = "SN%d" % (7941 + di)
        a_sp = GND if an == "GND" else G(an)
        k_sp = ("L", kn) if kn == "VRAW9" else G(kn)
        k, v = preg_("csnub")
        prereg.place("Device:C", "C%d" % (7941 + di), v, bx9 + 35 + 15 * di, ay + 45,
                     {"1": a_sp, "2": ("L", sn)}, **k)
        k, v = preg_("rsnub")
        prereg.place("Device:R", "R%d" % (7941 + di), v, bx9 + 35 + 15 * di, ay + 57,
                     {"1": ("L", sn), "2": k_sp}, **k)
    fx, fy = snap(bx9 + 15), snap(ay + 36)
    prereg.power("power:PWR_FLAG", "PWR_FLAG", fx, fy, "#FLG")
    prereg.wire(fx, fy, fx, fy + 2.54)
    prereg.label("VRAW9", fx, fy + 2.54, 0, "L")
    fx, fy = snap(bx9 + 15), snap(ay + 46)
    prereg.power("power:PWR_FLAG", "PWR_FLAG", fx, fy, "#FLG")
    prereg.wire(fx, fy, fx, fy + 2.54)
    prereg.label("VRAW9_F", fx, fy + 2.54, 0, "L")
    k, v = preg_("cres9")
    for i in range(2):
        prereg.place("Device:C", "C%d" % (7901 + i), v, bx9 + 40 + 15 * i, ay + 70,
                     {"1": ("L", "VRAW9"), "2": GND}, **k)
    k, v = preg_("cfilm1u")
    prereg.place("Device:C", "C7903", v, bx9 + 75, ay + 70, {"1": ("L", "VRAW9"), "2": GND}, **k)
    k, v = preg_("cbpcap")
    prereg.place("Device:C", "C7904", v, bx9 + 90, ay + 70, {"1": ("L", "VRAW9"), "2": GND}, **k)
    k, v = preg_("rbleed", "2.4k", "2401")
    prereg.place("Device:R", "R7901", v, bx9 + 110, ay + 70, {"1": ("L", "VRAW9"), "2": GND}, **k)
    # pi stage: ~4.7R series R -> filtered feed for U7901 (~1 V drop, thermal sharing)
    k, v = preg_("rpi", "4.7", "35224R7JT")
    prereg.place("Device:R", "R7902", v, bx9 + 125, ay + 70,
                 {"1": ("L", "VRAW9"), "2": ("L", "VRAW9_F")}, **k)
    k, v = preg_("tps4501")
    prereg.place(LIB("TPS7A4501"), "U7901", v, bx9 + 45, ay + 105,
                 {"IN": ("L", "VRAW9_F"), "SHDN": ("L", "VRAW9_F"), "GND": GND,
                  "OUT": G("v8p3"), "ADJ": ("L", "ADJ_U7901")}, **k)
    for ref, key, val, code, n1, n2, x, y in (
            ("C7905", "cldo50", None, None, "VRAW9_F", None, 20, 97),
            ("C7906", "c100n50", None, None, "VRAW9_F", None, 20, 113),
            ("C7907", "cldo10", None, None, "V8P3", None, 75, 97),
            ("C7908", "cbpcap", None, None, "V8P3", None, 90, 120),
            ("R7907", "rp01", "59k", "5902", "V8P3", "ADJ_U7901", 60, 90),
            ("R7903", "rp01", "10k", "1002", "ADJ_U7901", "GND", 60, 120),
            ("C7909", "c10n", None, None, "ADJ_U7901", None, 75, 120),
            ("R7904", "rbleed", "1k", "1001", "V8P3", None, 90, 105)):
        k, v = preg_(key, val, code)
        p1 = G(n1.lower()) if n1 in ("V8P3",) else ("L", n1)
        p2 = GND if n2 in (None, "GND") else ("L", n2)
        prereg.place("Device:C" if ref[0] == "C" else "Device:R", ref, v, bx9 + x, ay + y,
                     {"1": p1, "2": p2}, **k)

    k, v = pw_("pwrc")
    place_pcie(prereg, "J7703", v, gconn(pcie_conn23("v4p3_la", "v4p3_lb", "v4p3_lc")), "x4", 560, 60, 53, **k)
    place_pcie(prereg, "J7704", v, gconn(pcie_conn23("v4p3_ra", "v4p3_rb")), "x4", 760, 60, 53, **k)
    k, v = cp_("jap")
    place_pcie(prereg, "J7705", v, gconn(pcie_conn1_map()), "x16", 960, 60, 53, **k)
    prereg.text("J7703/J7704 = pre-reg-board PCIe x4 mates (user-made riser PCBs plug these to main-board J603/J604)."
                " Pin map mirrors the main board: side B = shared rails P16A B1-B6, N16A B11-B16, V8P3 B21-B26 + GND;"
                " side A = branch rails 6 pins each + GND returns (LA/LB/LC on A1-A6/A11-A16/A21-A26, LC slot GND on J7704).", 560, 40)
    prereg.text("J7705 = pre-reg-board PCIe x16 mate to Conn1/J506 (2026-11-16 ruling: all three links run through"
                " user-made riser PCBs with card-edge fingers - the Samtec SEAR interposers were not purchasable)."
                " Pin mirror of docs/PCIE_PIN_ASSIGNMENTS.md: side A = carrier power (V12SOM x20 SOURCED on this assembly"
                " - LRS-200-12 -> J931/J932 harness on the acentry section; V33_IF_IN source TBD here); side B = AP"
                " domain signals, SOM_PG, VAP_IO/GND_AP - pass-through for now (AP processor interconnect undecided).", 960, 40)

    # --- prereg test points (TP rules c/d): every rail on this board gets a hook pad - all five
    #     reservoir raw nodes, all eight regulator outputs, and the transformer secondaries (AC pads
    #     support the dot/phasing check at transformer receipt).  GND pads beside the bank.
    prereg.text("TEST POINTS: reservoirs / AC secondaries / all eight regulator outputs on hook pads; GND below.", 560, 160)
    for i, dest in enumerate((("L", "VRAW6_L"), ("L", "VRAW6_R"), ("L", "VRAW16P"), ("L", "VRAWN_HI"), ("L", "VRAW9"),
                              G("AC6_L1"), G("AC6_L2"), G("AC6_R1"), G("AC6_R2"),
                              G("AC18A_1"), G("AC18B_1"), G("AC9_1"), G("AC9_2"),
                              G("p16a"), G("n16a"), G("v8p3"), G("v4p3_la"), G("v4p3_lb"),
                              G("v4p3_lc"), G("v4p3_ra"), G("v4p3_rb"))):
        tp(prereg, "TP%d" % (7700 + i), 560 + 30 * (i % 7), 180 + 30 * (i // 7), dest)
    tp(prereg, "TP7721", 560, 270, GND)
    tp(prereg, "TP7722", 590, 270, GND)
    # 2026-11-29 buck pre-reg: second coil leads, buck outputs, filtered LDO-bank feeds
    for i, dest in enumerate((G("AC18A_2"), G("AC18B_2"), ("L", "VBK16P"), ("L", "VBK16N"),
                              ("L", "VRAW16P_F"), ("L", "VRAW16N_F"))):
        tp(prereg, "TP%d" % (7723 + i), 620 + 30 * (i % 4), 270 + 30 * (i // 4), dest)

    # ---------------- ACENTRY sheet (bom 17p): mains entry, protection, auto 115/230 VAC select,
    # soft-start bypass.  Tub-1 (prereg) PCB, on_board=no.  Sequence (sense-before-select):
    #   power-on -> all SSRs open, U816 reset to SEL_SER -> hot-side window opto proves 85-140 Vac ->
    #   ~3 s TLC555 SEL_ARM edge latches the decision in U816 -> SEL_ARM_D (+10 ms) enables the SSR LED
    #   returns: S3 (series, 230 V default) or S1+S2 (parallel, 115 V) -> S4 bypasses R900 last.
    #   T903 aux-winding OV trip drops every SSR (latched) if the wrong wiring ever reaches the secondaries.
    def ac_(k_, v_=None, c_=None):
        return pw_(k_, v_, c_)
    def G_(n):
        return ("G", n)
    def L_(n):
        return ("L", n)
    ac.text("TUB 1 AC ENTRY / AUTO VOLTAGE SELECT (bom 17p) - on the prereg PCB.  Sense-before-select:"
            " tapped 115/230 V primaries switched by MOSFET SSRs: S3 = series (230 V, default/safe),"
            " S1+S2 = parallel (115 V, only on positive proof).  Hot-side window detector (85-140 Vac,"
            " average-responding) -> ISOM8110 -> LM393 -> one-shot latch U816; T903 aux-winding OV trip"
            " (19 V) latches every SSR off if wrong wiring ever reaches the secondaries.", 25, 20, size=1.5)
    ac.text("SEQUENCE: mains on -> all SSRs open, U816 reset (SEL_SER) -> ~3 s TLC555 SEL_ARM delay -> U816"
            " latches the window decision -> SEL_ARM_D (+10 ms) enables the SSR returns (Q925) -> S3 or S1+S2"
            " close, reservoirs charge through R900 -> ~0.3-0.7 s later BYPSG closes S4 across R900."
            "  Selection is pure hardware (no AP GPIO): it runs from PS901/VAP_IO, independent of AP boot."
            "  BOOT NOTE: AP (PS901) and FPGA SoM (V12SOM/PS900) are SMPS-fed and start at once; every"
            " transformer-fed rail (analog, V4P3 -> V33D: UCD90120A x2, TMP117, ISO1640 side 1) is DOWN for"
            " ~3.5 s after mains-on and stays down if the OV trip latches - AP firmware must wait for PG_ALL"
            " before sensor-bus/UCD access (unmute is already hardware-gated by PG_ALL).", 25, 27, size=1.2)
    ac.text("LAYOUT NOTES: all mains-domain parts live in a fenced AC zone at the board edge by the chassis"
            " DD12 power-entry module (inlet/fuse/switch/filter are chassis-side, QC-tab feed to J900);"
            " >=6 mm creepage/clearance primary-to-SELV and L-to-N, milled slot under the S1-S4 SSR"
            " FETs between the mains poles; MOVs + CM choke tight to the board's mains input; PE bond to"
            " the chassis screw next to the module; NO analog or digital copper inside the AC zone; transformers"
            " in a row along the AC-zone boundary with primaries facing it; aux/select logic is SELV - keep it"
            " on the secondary side of the creepage boundary.", 25, 33, size=1.2)

    # --- mains chain: DD12 power-entry module (C14 + fuse + 2-pole switch + EMI filter, all chassis-side)
    #     -> MOVs -> CM choke -> X2/Y2 -> series R -> primaries.
    # J900's drawn pins are the PEM LOAD-SIDE output tabs (L'/N'/PE', 6.3 mm quick-connect): the inlet,
    # fuse(s), rocker switch, and Cx/CM-choke/Cy filter all live inside the module (bom 17p).
    # DD12 internal order: inlet -> fuse(s) -> 2-pole switch -> Cx+R bleed -> CM choke -> Cy -> output.
    k, v = ac_("iec")
    ac.place("Connector_Generic:Conn_01x03", "J900", v, 30, 60,
             {"1": G_("AC_L_IN"), "2": G_("AC_N_IN"), "3": G_("AC_PE")}, **k)
    # J910 = the board-side landing for the 14 AWG wire harness from the PEM tabs (same nets as
    # J900 - the wires ARE the net). Phoenix MSTBV 2,5/3-GF-5,08 flanged header + MSTB plug.
    k, v = ac_("min14")
    ac.place("Connector_Generic:Conn_01x03", "J910", v, 55, 60,
             {"1": G_("AC_L_IN"), "2": G_("AC_N_IN"), "3": G_("AC_PE")}, **k)
    ac.text("Mains wire entry J910: Phoenix MSTBV 2,5/3-GF-5,08 flanged header (bolt-through mount"
            " holes carry the mechanical load) + MSTB 2,5/3-STF-5,08 screw-clamp plug, wire entry"
            " up to 2.5 mm2 = 14 AWG, 12 A/250 V rated; PEM end = insulated FASTON-250 receptacle"
            " on the DD12 output tabs.", 55, 68, size=1.2)
    # Layout rule for this sheet: vertical 2-pin discretes on >=17 mm pitch (pin 3.81 + stub 2.54
    # each side = 12.7 mm reach), horizontal diodes >=20 mm pitch, box symbols >=45 mm - anything
    # tighter lands two stub endpoints on the same grid point and silently merges nets.
    # Surge clamps (user ruling 2026-10-27): L-N = TMOV thermal-disconnect MOV;
    # L-PE / N-PE = IsoMOV hybrid MOV+GDT (zero PE leakage, no MOV aging on earth legs).
    for i, (p1, p2, pk) in enumerate((("AC_L_IN", "AC_N_IN", "mov275"),
                                      ("AC_L_IN", "AC_PE", "movpe"),
                                      ("AC_N_IN", "AC_PE", "movpe"))):
        k, v = ac_(pk)
        ac.place("Device:Varistor", "RV90%d" % (i + 1), v, 100, 42 + 18 * i, {"1": G_(p1), "2": G_(p2)}, **k)
    k, v = ac_("cmc")
    ac.place("bfdac:CM_CHOKE", "L900", v, 125, 60,
             {"L1": G_("AC_L_IN"), "N1": G_("AC_N_IN"), "L2": ("L", "AC_L_FILT"), "N2": ("L", "AC_N_FILT")}, **k)
    k, v = ac_("cx2")
    ac.place("Device:C", "CX901", v, 148, 48, {"1": ("L", "AC_L_FILT"), "2": ("L", "AC_N_FILT")}, **k)
    k, v = ac_("rss")
    ac.place("Device:R", "R900", v, 168, 60, {"1": ("L", "AC_L_FILT"), "2": ("L", "AC_L_SS")}, **k)
    # --- SSR switch cell (RULED 2026-11-03, user): 2x back-to-back 650 V NMOS (common-source)
    #     + photovoltaic gate driver + MOV + RC snubber + 220k gate bleeder.  ~10 mA LED drive,
    #     no coils, ~40 mA total hold on VAP_IO.  ssr() emits one cell: FET drains = the switch
    #     terminals n1/n2, sources tied (SSRC_x), PV+ -> gates, PV- -> sources.
    ssr_n = [0]
    def ssr(x, y, n1, n2, led, gate, src):
        i = ssr_n[0]; ssr_n[0] += 1
        q = 950 + 2 * i; d = 950 + i; rv = 910 + i; rb = 9500 + 10 * i
        k, v = ac_("mosfet650")
        ac.place("Device:Q_NMOS", "Q%d" % q, v, x, y, {"D": ("L", n1), "G": ("L", gate), "S": ("L", src)}, **k)
        ac.place("Device:Q_NMOS", "Q%d" % (q + 1), v, x + 20, y, {"D": ("L", n2), "G": ("L", gate), "S": ("L", src)}, **k)
        k, v = ac_("pvdrv")
        ac.place("bfdac:SSRDRV", "U%d" % d, v, x + 10, y + 18,
                 {"LED_A": ("L", led), "LED_K": ("L", led.replace("LED", "DRV")), "PVP": ("L", gate), "PVM": ("L", src)}, **k)
        k, v = ac_("mov275sw")
        ac.place("Device:Varistor", "RV%d" % rv, v, x - 10, y + 8, {"1": ("L", n1), "2": ("L", n2)}, **k)
        # RC snubber across the switch (RULED 2026-11-03): 100nF X2 + 47R non-wirewound.
        # DNP (RULED 2026-11-27 user): MOSFET SSR has no triac dv/dt issue, MOV clamps the kick and the RC
        # leaks ~7 mA into the "off" primary; footprints kept, fit only if bench shows turn-off ringing.
        k, v = ac_("csnubx")
        ac.place("Device:C", "C%d" % (9580 + i), v, x - 10, y + 22, {"1": ("L", n1), "2": ("L", "SNB_%d" % i)}, dnp=True, **k)
        k, v = ac_("rsnubx")
        ac.place("Device:R", "R%d" % (9560 + i), v, x - 10, y + 34, {"1": ("L", "SNB_%d" % i), "2": ("L", n2)}, dnp=True, **k)
        k, v = ac_("rmon", "220k", "2203")
        ac.place("Device:R", "R%d" % rb, v, x + 10, y - 12, {"1": ("L", gate), "2": ("L", src)}, **k)
        # LED drive ~10.8 mA from 3.3 V (VOM1271 output is specified at 10 mA)
        k, v = ac_("rmon", "180", "1800")
        ac.place("Device:R", "R%d" % (rb + 5), v, x + 10, y + 30, {"1": ("L", led), "2": G_("VAP_IO")}, **k)
    # Select SSRs (unified-bank series/parallel): S1+S2 = 115 V parallel legs, S3 = 230 V join.
    # INTERLOCK: SEL_PAR and SEL_SER must NEVER overlap - cross-conduction = L-N short.  They are
    # the Q and /Q of one latch (U816) that changes state only once, gated on by SEL_ARM_D 10 ms later.
    ssr(190, 55, "SEL_B", "AC_N_FILT", "LED_S1", "G_S1", "S_S1")
    ssr(190, 115, "SEL_A", "AC_L_SS", "LED_S2", "G_S2", "S_S2")
    ssr(190, 175, "SEL_A", "SEL_B", "LED_S3", "G_S3", "S_S3")
    # S4 = soft-start bypass across R900 (asserts last after ~300 ms charge)
    ssr(230, 60, "AC_L_FILT", "AC_L_SS", "LED_S4", "G_S4", "S_S4")
    # NMOS sink buffers (one per LED; S1+S2 gates share SEL_PAR): logic -> gate, drain -> LED_K.
    # 1M pull-DOWN on every gate: undefined logic = SSR off = safe (2026-11-03).
    for i, (gnet, dnet) in enumerate((("SEL_PAR", "DRV_S1"), ("SEL_PAR", "DRV_S2"),
                                     ("SEL_SER", "DRV_S3"), ("BYPSG", "DRV_S4"))):
        k, v = ac_("ao34")
        ac.place("Device:Q_NMOS", "Q%d" % (920 + i), v, 250 + 20 * i, 185,
                 {"G": ("L", gnet), "D": ("L", dnet), "S": ("L", "SSR_RTN")}, **k)
        # pull-DOWN on select gates only - BYPSG is driven by the SEL_ARM_D -> R832/C815 delay
        if gnet != "BYPSG":
            k, v = ac_("rmon", "1M", "1004")
            ac.place("Device:R", "R%d" % (9550 + i), v, 250 + 20 * i, 198,
                     {"1": ("L", gnet), "2": G_("GND_AP")}, **k)

    # --- transformers (Alibaba R-cores, LOCKED 2026-10-28): tapped 0/115/230 V primaries +
    #     electrostatic screen -> PE.  Chassis-mounted; leads land on the J92x Phoenix
    #     connectors - winding paralleling is done in board
    #     copper at the connector landing (every winding gets its own connector pins).
    #     Primaries: S3 joins them in series (230 V, default); S1+S2 put them in parallel (115 V).
    FRATING = {"xfmr6": "T4A", "xfmr18": "T1A", "xfmr9": "T1.6A"}   # slow-blow per winding
    FUSE372_CODE = {"T1A": "100", "T1.6A": "160", "T4A": "400"}      # Littelfuse 372 amp codes
    for i, (pkey, trefr, sym, sec, jpri, jsec) in enumerate((
            # RN-20, 2x6 VAC/2.5 A secondaries wired in parallel (dot ends together - VERIFY at receipt)
            ("xfmr6", "T900", "TP4S", ("AC6_L1", "AC6_L2", "AC6_L1", "AC6_L2"), "J920", "J921"),
            ("xfmr6", "T901", "TP4S", ("AC6_R1", "AC6_R2", "AC6_R1", "AC6_R2"), "J922", "J923"),
            # 2x18 VAC / 1.0 A (RULED 2026-11-29 user): one coil per rail, each to its own bridge on
            # PREREG - S1-S2 = coil A (+16 V), S3-S4 = coil B (floating -16 V buck).  No centre tap.
            ("xfmr18", "T902", "TP4S", ("AC18A_1", "AC18A_2", "AC18B_1", "AC18B_2"), "J924", "J925"),
            # RN-10, 2x9 VAC/0.83 A: winding 1 = V8P3 bridge feed, winding 2 = dedicated aux
            ("xfmr9", "T903", "TP4S", ("AC9_1", "AC9_2", "AC9A_1", "AC9A_2"), "J926", "J927"))):
        tx = 270 + 75 * i
        k, v = ac_(pkey)
        nets = {"P1A": ("L", "AC_L_SS"), "P1B": ("L", "SEL_B"), "P2A": ("L", "SEL_A"),
                "P2B": ("L", "AC_N_FILT"), "SCN": G_("AC_PE")}
        nets.update({"S%d" % (n + 1): (GND if sn == "GND" else G_(sn))
                     for n, sn in enumerate(sec)})
        ac.place("bfdac:XFMR_%s" % sym, trefr, v, tx, 115, nets, **k)
        k, v = ac_("xfconn5")
        ac.place("Connector_Generic:Conn_01x05", jpri, v, tx - 28, 115,
                 {"1": ("L", "AC_L_SS"), "2": ("L", "SEL_B"), "3": ("L", "SEL_A"),
                  "4": ("L", "AC_N_FILT"), "5": G_("AC_PE")}, **k)
        for c, jr in enumerate(jsec if isinstance(jsec, tuple) else (jsec,)):
            # fuses (RULED 2026-11-03): one slow-blow per winding on the first AC leg of each
            # winding pair, inline between the harness landing and the bridge feed.
            conns = {}
            for n, sn in enumerate(sec[4 * c: 4 * c + 4]):
                pin = n + 1
                pair_first = sec[4 * c + 2 * (n // 2)]
                is_fuse_pin = sn != "GND" and (n % 2 == 0 or pair_first == "GND")
                conns[str(pin)] = ("L", "FSEC_%s_S%d" % (trefr, 4 * c + pin)) if is_fuse_pin else (GND if sn == "GND" else G_(sn))
            k, v = ac_("xfconn")
            ac.place("Connector_Generic:Conn_01x04", jr, v, tx + 28, 115 + 25 * c, conns, **k)
            fi = 0
            frat = FRATING[pkey]
            k, v = ac_("fuse_t", frat, FUSE372_CODE[frat])
            for n, pin in enumerate(conns):
                if conns[pin][0] == "L":
                    dst = sec[4 * c + n]
                    ac.place("Device:Fuse", "F%d" % (951 + i * 8 + c * 4 + fi), v, tx + 55 + 15 * fi, 115 + 25 * c,
                             {"1": conns[pin], "2": G_(dst)}, **k)
                    fi += 1
    ac.text("Transformer harness: J920/22/24/26 = primary leads (0 V / 115 V tap / 230 V end / SCN->PE)"
            " on 5-pos Phoenix MSTB 2,5/5-GF-5,08 HORIZONTAL headers (1776537 RULED, edge-exit plugs)"
            " + MSTB 2,5/5-STF-5,08 plugs;"
            " J921/23 + J925 + J927 = secondary leads on 4-pos MSTB 2,5/4-GF-5,08 HORIZONTAL"
            " headers (1776524, 12 A / 320 V) + MSTB 2,5/4-STF-5,08 screw-clamp plugs (0.2-2.5 mm2 ="
            " 14-24 AWG, ample for every secondary incl. the paralleled 6 V windings)."
            "  NOTE: the idle tap bus stays live - TAP230 carries ~230 V even on 115 V mains and"
            " TAP115 sits at ~115 V on 230 V mains; both are mains-domain for spacing.", 270, 140, size=1.2)

    # --- V12SOM source (bom 17d, UN-PARKED 2026-10-30, user): PS900 = Mean Well LRS-200-12
    #     chassis SMPS (universal 90-264 VAC, own inrush limiting) - mains feed taps the
    #     filtered mains UPSTREAM of R900 and the S1-S4 SSRs, i.e. in parallel with the linear side.
    #     DC out lands on two 3-pos headers paralleled per pole (3 x 12 A each way vs 15 A
    #     planning figure) placed next to the tub-side 12 V mezzanine exit.
    k, v = ac_("smps")
    ac.place("bfdac:PSU_ACDC", "PS900", v, 320, 235,
             {"L": ("L", "AC_L_FILT"), "N": ("L", "AC_N_FILT"), "PE": G_("AC_PE"),
              "POSV": G_("V12SOM"), "NEGV": GND}, **k)
    k, v = ac_("smpsconn", "SMPS-MAINS")
    ac.place("Connector_Generic:Conn_01x03", "J930", v, 285, 235,
             {"1": G_("AC_L_IN"), "2": G_("AC_N_IN"), "3": G_("AC_PE")}, **k)
    k, v = ac_("smpsconn", "+12V")
    ac.place("Connector_Generic:Conn_01x03", "J931", v, 360, 235,
             {"1": G_("V12SOM"), "2": G_("V12SOM"), "3": G_("V12SOM")}, **k)
    k, v = ac_("smpsconn", "12V-")
    ac.place("Connector_Generic:Conn_01x03", "J932", v, 385, 235,
             {"1": GND, "2": GND, "3": GND}, **k)
    ac.text("PS900 = Mean Well LRS-200-12 (bom 17d): universal-input SMPS - J930 mains feed taps"
            " AC_L_IN/AC_N_IN/AC_PE UPSTREAM of L900/CX901, so the CM choke + X2 sit BETWEEN the"
            " SMPS and the transformer feed (EMI isolation, still MOV-protected; own inrush"
            " limiting, works on either line, no tap-select).  DC: J931 '+12V' = 3 x V12SOM -> J506"
            " V12SOM bank (A1-A20); J932 '12V-' = 3 x GND -> J506 side-A GND returns"
            " (36 A/pole header capacity vs ~15 A planning figure).  The mezzanine target is"
            " Conn1/J506 (west edge, closest to the SoM) - its 20-contact V12SOM bank + GND"
            " returns are already allocated; the tub-side mate is still to be drawn"
            " (docs/PCIE_PIN_ASSIGNMENTS.md).", 270, 248, size=1.2)
    ac.text("LAYOUT: the L900+X2 barrier only blocks the COPPER path - the J930 L/N harness"
            " carries SMPS conducted HF and must not run parallel to the J92x secondary"
            " bundles (capacitive/inductive pick-up would bypass the barrier onto SELV leads)."
            " Twist J930 L/N, route clear of secondaries, cross at 90 deg if unavoidable."
            " Twist the J931(+)/J932(-) pair together for minimum loop area to the mezzanine"
            " exit; bond the LRS-200 cage to chassis and give it distance from the R-cores.", 270, 256, size=1.2)

    # --- AP-island source (bom 23, RULED 2026-11-01, user): PS901 = Mean Well RS-50-3.3 chassis
    #     SMPS - dedicated 3.3 V / 6 A brick for the ENTIRE AP island (XMOS + host SoM + radios +
    #     Ethernet, ~2-5 A planning figure).  Its I/O isolation is what floats the GND_AP domain.
    #     Mains feed J933 taps AC_L_IN/AC_N_IN/AC_PE upstream of L900/CX901, same as J930.
    #     DC output lands on J854 (4-pos Phoenix) in the AP section of this board.
    k, v = ac_("smps33")
    ac.place("bfdac:PSU_ACDC", "PS901", v, 320, 295,
             {"L": G_("AC_L_IN"), "N": G_("AC_N_IN"), "PE": G_("AC_PE"),
              "POSV": G_("VAP_IO"), "NEGV": G_("GND_AP")}, **k)
    k, v = ac_("smpsconn", "SMPS-MAINS")
    ac.place("Connector_Generic:Conn_01x03", "J933", v, 285, 295,
             {"1": G_("AC_L_IN"), "2": G_("AC_N_IN"), "3": G_("AC_PE")}, **k)
    ac.text("PS901 = Mean Well RS-50-3.3 (bom 23): dedicated 3.3 V / ~10 A brick for the ENTIRE AP"
            " island (XMOS + host SoM + radios + Ethernet ~2-5 A vs 6 A rating).  J933 mains feed"
            " taps AC_L_IN/AC_N_IN/AC_PE upstream of L900/CX901, same treatment as J930 (own inrush"
            " limiting, universal 88-264 VAC input).  DC out: 2 x +3.3 V + 2 x -V screw terminals ->"
            " twisted harness -> J854 4-pos Phoenix in the AP section - ** POLARITY ** J854 pins 1-2"
            " = +3.3 V (VAP_IO), pins 3-4 = -V return (GND_AP).  The brick's I/O isolation is what"
            " floats GND_AP - bond the cage to chassis, keep it clear of the R-cores.", 270, 308, size=1.2)

    # --- MAINS WINDOW-SENSE (RULED 2026-11-03, repaired 2026-11-29): positive detection of 85-140 Vac.
    #     Hot side: bridge -> HV R-strings -> 5.6V zener rail -> 2x TLV431 window -> opto LED.
    #     U_lo trips >85 Vac (lets LED conduct); U_hi trips >140 Vac (shunts the LED).
    #     Opto ON = "115V positively proven" -> SEL_PAR; dark = SEL_SER (230V safe).
    #     Everything hot-side is in the AC zone; only the opto crosses to GND_AP.
    k, v = ac_("s1j")
    for i, (an, kn) in enumerate((("AC_L_FILT", "HVP"), ("AC_N_FILT", "HVP"), ("AC_N_FILT", "HVN"), ("AC_L_FILT", "HVN"))):
        ac.place("Device:D", "D%d" % (810 + i), v, 355 + 20 * i, 165,
                 {"A": ("L", kn) if kn == "HVN" else ("L", an), "K": ("L", kn) if kn == "HVP" else ("L", an)}, **k)
    ac.text("Window-sense hot side (fenced AC zone)", 355, 155, size=1.2)
    for i, n in enumerate(("HVP", "HVN")):
        fx, fy = snap(430), snap(158 + 12 * i)
        ac.power("power:PWR_FLAG", "PWR_FLAG", fx, fy, "#FLG")
        ac.wire(fx, fy, fx, fy + 2.54)
        ac.label(n, fx, fy + 2.54, 0, "L")
    # ZRAIL feed: 3 x 24.9k CRCW2512 in series (75k, ~0.93 W total at 264 Vac, <=125 V pk per part)
    k, v = ac_("rhv2512", "24.9k", "24K9")
    for ref, n1, n2, x, y in (("R810", "HVP", "ZR1", 445, 158), ("R825", "ZR1", "ZR2", 360, 335),
                              ("R826", "ZR2", "ZRAIL", 380, 335)):
        ac.place("Device:R", ref, v, x, y, {"1": ("L", n1), "2": ("L", n2)}, **k)
    k, v = ac_("z5v6")
    ac.place("Device:D_Zener", "D815", v, 460, 158, {"A": ("L", "HVN"), "K": ("L", "ZRAIL")}, **k)
    k, v = ac_("cldo10")
    ac.place("Device:C", "C810", v, 475, 158, {"1": ("L", "ZRAIL"), "2": ("L", "HVN")}, **k)
    # sense divider: HVP -> 3x330k (1206, 200 V each) -> SENSE -> 45.3k || (10k+15.4k) -> HVN.
    # C811 10 uF (tau ~160 ms) makes SENSE AVERAGE-responding (0.9 x Vrms): r = 16.27k/1006k.
    for i in range(3):
        k, v = ac_("rhv1206", "330k", "330K")
        ac.place("Device:R", "R%d" % (811 + i), v, 445 + 15 * i, 175, {"1": ("L", "HVP" if i == 0 else "SN%d" % i), "2": ("L", "SN%d" % (i + 1) if i < 2 else "SENSE")}, **k)
    k, v = ac_("rmon", "45.3k", "4532")
    ac.place("Device:R", "R814", v, 490, 175, {"1": ("L", "SENSE"), "2": ("L", "HVN")}, **k)
    k, v = ac_("cldo10")
    ac.place("Device:C", "C811", v, 505, 175, {"1": ("L", "SENSE"), "2": ("L", "HVN")}, **k)
    # window: U_lo (U812) REF = SENSE: >85 Vac -> sinks LO_N -> opto LED conducts.  U_hi (U813)
    # REF = HI_R: >140 Vac -> shunts LEDA to ~1.24 V (below LED Vf + U812 Vka) -> LED off.
    # (A TLV431 cathode cannot pull below Vref, so U813 must NOT clamp U812's REF.)
    k, v = ac_("tlv431")
    ac.place("bfdac:TLV431", "U812", v, 520, 190, {"K": ("L", "LO_N"), "REF": ("L", "LO_R"), "A": ("L", "HVN")}, **k)
    ac.place("bfdac:TLV431", "U813", v, 552, 190, {"K": ("L", "LEDA"), "REF": ("L", "HI_R"), "A": ("L", "HVN")}, **k)
    # taps: LO_R = SENSE via 3.3k -> 1.24/(0.01617 x 0.9) = 85 Vac; HI_R = SENSE x 15.4/25.4 -> 140 Vac
    k, v = ac_("rmon", "3.3k", "3301")
    ac.place("Device:R", "R822", v, 520, 188, {"1": ("L", "SENSE"), "2": ("L", "LO_R")}, **k)
    k, v = ac_("rmon", "10k", "1002")
    ac.place("Device:R", "R823", v, 545, 188, {"1": ("L", "SENSE"), "2": ("L", "HI_R")}, **k)
    k, v = ac_("rmon", "15.4k", "1542")
    ac.place("Device:R", "R824", v, 560, 188, {"1": ("L", "HI_R"), "2": ("L", "HVN")}, **k)
    # LED series R: ZRAIL -> R820 -> LED_A (pin1); pin2 -> LO_N -> U812 K
    k, v = ac_("rmon", "1k", "1001")
    ac.place("Device:R", "R820", v, 520, 165, {"1": ("L", "ZRAIL"), "2": ("L", "LEDA")}, **k)
    k, v = ac_("opto")
    ac.place("Isolator:PC817", "U814", v, 545, 168, {"1": ("L", "LEDA"), "2": ("L", "LO_N"),
             "3": G_("GND_AP"), "4": ("L", "LOWLINE")}, **k)
    # 10k: opto needs only ~0.3 mA (CTR >= 55 % at IF 0.5 mA) to pull LOWLINE below THRES
    k, v = ac_("rmon", "10k", "1002")
    ac.place("Device:R", "R821", v, 570, 168, {"1": G_("VAP_IO"), "2": ("L", "LOWLINE")}, **k)
    # SELV side (RULED 2026-11-29 user: repaired opto selector + aux OV trip):
    #   U810A: LOWLINE (opto ON = low) < THRES -> LL_DET released high = 115 V proven (100k hysteresis).
    #   U816 LVC1G74 latches LL_DET ONCE on the SEL_ARM edge (~3 s): Q = SEL_PAR (115 V), /Q = SEL_SER
    #   (230 V, the default - also the power-on-reset state via POR_N).  No re-selection after that.
    #   All SSR LED sinks return through Q925 (gate SEL_ARM_D = SEL_ARM + 10 ms): nothing switches before the
    #   latch has settled, and pulling SEL_ARM_D low drops every SSR at once.
    #   U810B: aux-winding OV trip - T903 winding 2 -> D818-D821 -> VAUX; > ~19 V (wrong wiring) ->
    #   OV_TRIP high -> Q926 kills SEL_ARM_D; D822/R837 feedback latches it until VAP_IO is cycled.
    #   OV_TRIP's pull-up comes from SEL_ARM, so a power-up glitch on U810B cannot set the latch.
    k, v = ac_("lm393")
    ac.place("bfdac:LM393", "U810", v, 590, 190,
             {"VCC": G_("VAP_IO"), "GND": G_("GND_AP"), "INA+": ("L", "THRES"), "INA-": ("L", "LOWLINE"),
              "OUTA": ("L", "LL_DET"), "INB+": ("L", "OV_SNS"), "INB-": ("L", "THRES2"), "OUTB": ("L", "OV_TRIP")}, **k)
    for key, ref, val, code, n1, n2, x, y in (
            ("c1u", "C812", None, None, "LOWLINE", "GND_AP", 450, 335),
            ("rmon", "R827", "10k", "1002", "VAP_IO", "LL_DET", 470, 335),
            ("rmon", "R828", "100k", "1003", "LL_DET", "THRES", 490, 335),
            ("rmon", "R829", "100k", "1003", "VAP_IO", "POR_N", 510, 335),
            ("c1u", "C813", None, None, "POR_N", "GND_AP", 530, 335),
            ("rmon", "R831", "10k", "1002", "SEL_ARM", "SEL_ARM_D", 380, 375),
            ("c1u", "C814", None, None, "SEL_ARM_D", "GND_AP", 400, 375),
            ("rmon", "R832", "470k", "4703", "SEL_ARM_D", "BYPSG", 420, 375),
            ("c1u", "C815", None, None, "BYPSG", "GND_AP", 440, 375),
            ("cldo50", "C818", None, None, "VAUX", "GND_AP", 590, 375),
            ("rbleed", "R833", "10k", "1002", "VAUX", "GND_AP", 610, 375),
            ("rmon", "R834", "105k", "1053", "VAUX", "OV_SNS", 630, 375),
            ("rmon", "R835", "10k", "1002", "OV_SNS", "GND_AP", 650, 375),
            ("rmon", "R836", "1k", "1001", "SEL_ARM", "OV_TRIP", 670, 375),   # pulled up from SEL_ARM: no false latch during power-up
            ("rmon", "R837", "1k", "1001", "OVL", "OV_SNS", 720, 375)):
        k, v = ac_(key, val, code)
        sym = "Device:C" if key.startswith("c") else "Device:R"
        nets = {"1": G_(n1) if n1 in ("VAP_IO", "GND_AP") else ("L", n1),
                "2": G_(n2) if n2 in ("VAP_IO", "GND_AP") else ("L", n2)}
        ac.place(sym, ref, v, x, y, nets, **k)
    k, v = ac_("d4148")
    for ref, an, kn, x, y in (("D816", ("L", "POR_N"), G_("VAP_IO"), 555, 335),
                              ("D817", ("L", "BYPSG"), ("L", "SEL_ARM_D"), 465, 375),
                              ("D822", ("L", "OV_TRIP"), ("L", "OVL"), 695, 375)):
        ac.place("Device:D", ref, v, x, y, {"A": an, "K": kn}, **k)
    k, v = ac_("s1j")
    for ref, an, kn, x in (("D818", G_("AC9A_1"), ("L", "VAUX"), 490), ("D819", G_("AC9A_2"), ("L", "VAUX"), 515),
                           ("D820", G_("GND_AP"), G_("AC9A_1"), 540), ("D821", G_("GND_AP"), G_("AC9A_2"), 565)):
        ac.place("Device:D", ref, v, x, 375, {"A": an, "K": kn}, **k)
    k, v = ac_("ffsel")
    ac.place("74xGxx:74AUC1G74", "U816", v, 600, 345,
             {"D": ("L", "LL_DET"), "C": ("L", "SEL_ARM"), "Q": ("L", "SEL_PAR"), "~{Q}": ("L", "SEL_SER"),
              "~{PRE}": G_("VAP_IO"), "~{CLR}": ("L", "POR_N"), "VCC": G_("VAP_IO"), "GND": G_("GND_AP")}, **k)
    k, v = ac_("ao34")
    ac.place("Device:Q_NMOS", "Q925", v, 360, 375,
             {"G": ("L", "SEL_ARM_D"), "D": ("L", "SSR_RTN"), "S": G_("GND_AP")}, **k)
    ac.place("Device:Q_NMOS", "Q926", v, 740, 375,
             {"G": ("L", "OV_TRIP"), "D": ("L", "SEL_ARM_D"), "S": G_("GND_AP")}, **k)
    ac.text("SELECT LOGIC (RULED 2026-11-29): 85-140 Vac average-responding window -> opto -> U810A (hyst) ->"
            " U816 latches once at SEL_ARM (~3 s, U815): Q = SEL_PAR (S1+S2, 115 V parallel), /Q = SEL_SER (S3, 230 V"
            " series = default/POR state).  Q925 (SEL_ARM_D = SEL_ARM + 10 ms) gates every SSR LED return; S4 bypass"
            " follows ~0.3-0.7 s later via R832/C815.  OV trip: T903 aux winding -> VAUX (16.7 V max correct wiring,"
            " >=22 V wrong) -> 105k/10k vs 1.65 V = 19 V trip -> Q926 pulls SEL_ARM_D low -> ALL SSRs off, latched until"
            " VAP_IO is cycled.  Sim 2026-11-29: window 85.5/140.5 Vac nominal (~82-88 / 135-145 with 1 %"
            " parts); ISOM8110 IF 0.97-1.56 mA avg in-window (IFT 0.5 mA max), LOWLINE 0.02 V at CTR 55 %."
            "  ** BENCH: measure VAUX at 132 V/115 V tap no-load; trim R834 so trip = ~1.1 x that (rails reach"
            " ~trip/VAUX_nom x nominal before the SSRs open) **", 360, 395, size=1.2)
    k, v = ac_("rmon", "10k", "1002")
    ac.place("Device:R", "R816", v, 580, 178, {"1": G_("VAP_IO"), "2": ("L", "THRES")}, **k)
    ac.place("Device:R", "R817", v, 580, 192, {"1": ("L", "THRES"), "2": G_("GND_AP")}, **k)
    ac.place("Device:R", "R818", v, 580, 208, {"1": G_("VAP_IO"), "2": ("L", "THRES2")}, **k)
    ac.place("Device:R", "R819", v, 580, 221, {"1": ("L", "THRES2"), "2": G_("GND_AP")}, **k)
    # --- BYPS delay (RULED 2026-11-03: discrete, no PMIC): TLC555 delay-OFF on VAP_IO -
    #     OUT high for ~1.1RC ~300 ms after power-up, then low.  Q924 inverts so the S4
    #     LED asserts only after the delay: OUT high -> Q924 on -> BYPSG held low -> S4
    #     off; timeout -> OUT low -> BYPSG pulls up -> Q923 sinks -> S4 on.
    k, v = ac_("t555")
    ac.place("bfdac:TLC555", "U815", v, 650, 190,
             {"VCC": G_("VAP_IO"), "RESET": G_("VAP_IO"), "GND": G_("GND_AP"), "CTRL": ("L", "CTRLC"),
              "TRIG": ("L", "TMR"), "THR": ("L", "TMR"), "OUT": ("L", "T555_OUT"), "DIS": ("NC", "")}, **k)
    k, v = ac_("c10n")
    ac.place("Device:C", "C816", v, 665, 205, {"1": ("L", "CTRLC"), "2": G_("GND_AP")}, **k)
    k, v = ac_("rmon", "2.7M", "2704")
    ac.place("Device:R", "R9580", v, 665, 178, {"1": G_("VAP_IO"), "2": ("L", "TMR")}, **k)  # 2.7M x 1u = ~3 s arm
    k, v = ac_("c1ut")
    ac.place("Device:C", "C817", v, 680, 178, {"1": ("L", "TMR"), "2": G_("GND_AP")}, **k)
    # D823 resets the timing cap on power-down so a quick power cycle still gets the full delay
    k, v = ac_("d4148")
    ac.place("Device:D", "D823", v, 415, 335, {"A": ("L", "TMR"), "K": G_("VAP_IO")}, **k)
    # inverter: 555 OUT (high during the delay) -> U817 -> SEL_ARM low, then a fast rising edge
    k, v = ac_("invsel")
    ac.place("74xGxx:74LVC1G04", "U817", v, 700, 190,
             {"2": ("L", "T555_OUT"), "4": ("L", "SEL_ARM"), "GND": G_("GND_AP"), "VCC": G_("VAP_IO")}, **k)
    ac.text("SEL_ARM: 555 delay-OFF ~3 s (2.7M x 1u) lets ZRAIL/SENSE settle -> U817 raises SEL_ARM -> U816 latches"
            " the window decision -> SEL_ARM_D enables the SSR returns -> BYPSG closes S4 last.", 620, 225, size=1.2)

    # ---------------- root
    root.text("BFDAC analog board, RESCELL plant (pivot 2026-12-14). Two identical channels: 64 cells each, cell = sel -> 374A D-FF pair"
              " (Q_m leg via same-package 2G04 inverter) -> 2x 2.2k ERA-6A -> cas_p/m -> P5 TIA. 4 cells per 374A pkg (16 pkgs/ch),"
              " pkg clock MCLK{g+1} global on CORE. L: DATnn (J4 -> XLAT moat ISO6760) / MCLKnn (FPGA sheet, U302 tree, 16 lines)."
              " R: DATRnn / MCLKRnn (CLKR, U303 tree). Channel-local nets carry _L/_R; rails, REF5/REF5F, GND shared; GND_FPGA is"
              " the FPGA-side moat island. R designators = L + offset (cells 2xxx, refs 7xx, core/IV +60).", 20, 20)
    page = 2
    for ch, xoff, dat, mclk in (("L", 20, "DAT", "MCLK"), ("R", 440, "DATR", "MCLKR")):
        c = chan[ch]
        root.text("%s CHANNEL cells 01..64 (%s%s; pkg clocks %s%s on CORE)" % (ch, dat, "nn", mclk, "nn"), xoff, 28)
        for n in range(ncell):
            col, row = n % 8, n // 8
            x, y = xoff + col * 50, 32 + row * 30
            root.subsheet("CELL%s%02d" % (ch, n + 1), c["cell"].fname, x, y, 30, 15,
                          [("D", "L", 0, "G", "%s%02d" % (dat, n + 1))],
                          c["cell_uuids"][n], str(page)); page += 1
    for i, s in enumerate(subsheets):
        root.subsheet(getattr(s, "name", None) or s.title.split(":")[0].split(" - ")[0].upper(), s.fname, 20 + (i % 6) * 90, 290 + (i // 6) * 40, 60, 20, [], sub_uuid[s.fname], str(page), on_board=s.onboard); page += 1

    sheets = [som, ctrl, power, chan["L"]["refs"]] if pinout_only else (
        [root] + [chan[ch][k] for ch in ("L", "R") for k in ("cell", "core", "iv", "refs")]
        + [fpga, clkr, som, ctrl, out, xlat, power, bringup, prereg, ac, ap])
    for s in sheets:
        s.write(root=(s is root))
    if pinout_only:
        print("wrote PCIe pin-map and affected rail-note sheets only; preserved other generated project files")
        return
    with open(os.path.join(OUT, "%s.kicad_pro" % PROJECT), "w") as f:
        json.dump({"meta": {"filename": "%s.kicad_pro" % PROJECT, "version": 1},
                   "schematic": {"drawing": {"default_font": "KiCad Font"}}, "sheets": [], "text_variables": {}}, f, indent=1)
    refmap = {"n_cells": ncell}
    for ch in ("L", "R"):
        sfx = "" if ch == "L" else "_r"
        refmap["cell" + sfx] = chan[ch]["cell"].refmap
        refmap["global" + sfx] = {}
        for k in ("core", "iv"):
            refmap["global" + sfx].update(chan[ch][k].refmap)
    json.dump(refmap, open(os.path.join(OUT, "refmap.json"), "w"), indent=1)
    print("wrote", OUT, "cells", ncell, "x2 channels; cell elems", len(refmap["cell"]), "global elems", len(refmap["global"]))

if __name__ == "__main__":
    main()

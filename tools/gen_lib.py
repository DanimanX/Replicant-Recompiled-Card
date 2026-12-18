#!/usr/bin/env python3
"""
Replicant Recompiled Card - KiCad library generator.

Pin data comes from the manufacturer datasheets (see docs/VALIDATION.md):
  * Micron MT53E1G32D2 (LPDDR4/LPDDR4X) data sheet Rev F, ball assignment Fig. 6 + package dimensions
  * Rockchip RK3566 Datasheet Rev 1.0, sect. 2.3-2.6 (FCCSP565L, ball table in hardware/rk3566/rk3566_balls.csv)

  * Rockchip RK817 Datasheet Rev 1.01, sect. 2.3/2.5 (QFN-68 7x7, 0.35 mm)

Outputs (in hardware/rr_card/):
  rr.kicad_sym                       symbols  MT53E1G32D2 (LPDDR4X), RK3566 (multi-unit), RK817, POCKET_EDGE_32
  rr.pretty/*.kicad_mod              footprints TFBGA-200, FCCSP-565, QFN-68
Usage: python3 tools/gen_lib.py
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "hardware" / "rr_card"
FP = OUT / "rr.pretty"
FP.mkdir(parents=True, exist_ok=True)

TXT = '(effects (font (size 1.27 1.27)))'


def q(s):
    return '"' + s.replace('"', '\\"') + '"'


# ------------------------------------------------------------------ symbols
def symbol(name, ref, value, footprint, datasheet, desc, left, right, top=(), bottom=(), w=None):
    """left/right/top/bottom: lists of (number, name, etype). Pins are 2.54 mm pitch."""
    pitch = 2.54
    n = max(len(left), len(right))
    h = (n + 1) * pitch
    wmin = 20.32
    w = w or max(wmin, (max(len(top), len(bottom)) + 1) * pitch)
    hw = (round(w / 2 / 2.54)) * 2.54
    hh = (round(h / 2 / 2.54) + 1) * 2.54
    s = []
    s.append(f'\t(symbol {q(name)}\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)')
    for k, v, y in (("Reference", ref, hh + 2.54), ("Value", value, -hh - 2.54),
                    ("Footprint", footprint, 0), ("Datasheet", datasheet, 0), ("Description", desc, 0)):
        hide = "" if k in ("Reference", "Value") else "\n\t\t\t\t(hide yes)"
        s.append(f'\t\t(property {q(k)} {q(v)}\n\t\t\t(at 0 {y:.2f} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t){hide}\n\t\t\t)\n\t\t)')
    s.append(f'\t\t(symbol {q(name + "_0_1")}\n\t\t\t(rectangle\n\t\t\t\t(start {-hw:.2f} {hh:.2f})\n\t\t\t\t(end {hw:.2f} {-hh:.2f})\n'
             f'\t\t\t\t(stroke\n\t\t\t\t\t(width 0.254)\n\t\t\t\t\t(type default)\n\t\t\t\t)\n\t\t\t\t(fill\n\t\t\t\t\t(type background)\n\t\t\t\t)\n\t\t\t)\n\t\t)')
    pins = []

    def add(side, items):
        for i, (num, pname, et) in enumerate(items):
            if side in ("L", "R"):
                y = hh - pitch * (i + 1)
                x, a = (-hw - 2.54, 0) if side == "L" else (hw + 2.54, 180)
                pins.append((x, y, a, num, pname, et))
            else:
                span = pitch * (len(items) - 1)
                x = -span / 2 + pitch * i
                y, a = (hh + 2.54, 270) if side == "T" else (-hh - 2.54, 90)
                pins.append((x, y, a, num, pname, et))
    add("L", left); add("R", right); add("T", top); add("B", bottom)
    body = []
    for x, y, a, num, pname, et in pins:
        body.append(f'\t\t\t(pin {et} line\n\t\t\t\t(at {x:.2f} {y:.2f} {a})\n\t\t\t\t(length 2.54)\n'
                    f'\t\t\t\t(name {q(pname)}\n\t\t\t\t\t{TXT}\n\t\t\t\t)\n\t\t\t\t(number {q(num)}\n\t\t\t\t\t{TXT}\n\t\t\t\t)\n\t\t\t)')
    s.append(f'\t\t(symbol {q(name + "_1_1")}\n' + "\n".join(body) + '\n\t\t)')
    s.append('\t\t(embedded_fonts no)\n\t)')
    return "\n".join(s)


# ---- CXMT CXDB4CBAM-MK-A (alt: CXDB4ABAM-MK) LPDDR4X, 200-ball, x32 (2 channels x16, 1-rank) -----
# Ball map used: standard 200-ball dual-channel x32 map as printed in the Micron MT53E1G32D2 data sheet (Fig. 6).
# Ball table: hardware/memory/mt53e1g32d2_balls.csv (tools/extract_lpddr4_balls.py, data sheet Rev F 12/2020 Fig. 6).
LP_ROWS = "A B C D E F G H J K N P R T U V W Y AA AB".split()   # 20 populated rows (L, M have no balls)
LP_ROWPOS = "A B C D E F G H J K L M N P R T U V W Y AA AB".split()  # 22 grid rows at 0.65 mm
LP_COLS = [1, 2, 3, 4, 5, 8, 9, 10, 11, 12]                        # columns 6, 7 are empty; 0.8 mm pitch


def lp_balls():
    with open(OUT.parent / "memory" / "mt53e1g32d2_balls.csv") as f:
        return [(r["ball"], r["name"]) for r in csv.DictReader(f)]


def lp_type(n):
    if n in ("VDD1", "VDD2", "VDDQ", "VSS"):
        return "power_in"
    if n in ("NC", "DNU"):
        return "no_connect"
    if n == "ZQ0":
        return "passive"
    if re.match(r"(DQ\d|DQS|DMI)", n):
        return "bidirectional"
    return "input"


def lp_symbol():
    balls = lp_balls()
    key = lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p[1])]
    sig = lambda ch: sorted([(b, n, lp_type(n), []) for b, n in balls if n.endswith("_" + ch)], key=key)
    top = [(b, n, lp_type(n), []) for b, n in balls if n in ("RESET_n", "ZQ0")]
    pw = sorted([(b, n, lp_type(n), []) for b, n in balls if n in ("VDD1", "VDD2", "VDDQ", "VSS", "DNU", "NC")], key=key)
    q4 = (len(pw) + 3) // 4
    units = [("Channel A / Channel B signals", sig("A"), sig("B"), top, ()),
             ("POWER / GROUND / DNU / NC", pw[:q4], pw[q4:2 * q4], pw[2 * q4:3 * q4], pw[3 * q4:])]
    return multi_symbol("CXDB4CBAM-MK-A", "U", "CXDB4CBAM-MK-A", "rr:TFBGA-200_10x14.5mm_Layout10x20_P0.8x0.65mm",
                        "https://www.lcsc.com/product-detail/C20598565.html",
                        "CXMT 2GB (16Gb) LPDDR4X CXDB4CBAM-MK-A (alt: CXDB4ABAM-MK), 512Mx32 (2x16-bit channels, 1-rank), 200-ball FBGA 10x14.5 mm; ball map = standard JEDEC 200-ball x32 (Micron MT53E1G32D2 Fig. 6)", units)


# ---- RK3566 (Rockchip datasheet Rev 1.0; ball table extracted by tools/extract_rk3566_balls.py) ----
import csv, re

RK_ROWS_OUT = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH AJ AK AL AM AN AP AR".split()  # 35
RK_ROWS_IN = "A B C D E F G H J K L M N P R T U V".split()                                                  # 18


def rk_balls():
    with open(OUT.parent / "rk3566" / "rk3566_balls.csv") as f:
        return [(r["ball"], r["name"]) for r in csv.DictReader(f)]


def rk_classify(name):
    if re.search(r"GPIO\d_[A-D]\d_[udz]", name):
        return "gpio"
    if re.match(r"(VSS|AVSS|TVSS|DDR_AVSS|PMUPLL_AVSS|SYSPLL_AVSS)", name):
        return "gnd"
    if re.match(r"(DDR_|DDR4_|DDR3_|LPDDR)", name):
        return "ddr"
    if re.search(r"(AVDD|VDD|VCC|VCCIO|PMUIO|VDDQ)", name) and not re.search(r"(CLK|_D\d|GPIO)", name):
        return "pwr"
    return "other"


def rk_pin(ball, name):
    """-> (number, display name, electrical type, [alternate names])"""
    cat = rk_classify(name)
    toks = [t for t in name.split("/") if t and t != "-"]
    if cat == "gpio":
        g = [t for t in toks if re.fullmatch(r"GPIO\d_[A-D]\d_[udz]", t)][0]
        alts = [t for t in toks if t != g]
        return ball, g[:-2], "bidirectional", alts
    if cat == "ddr":
        d3 = [t for t in toks if t.startswith("LPDDR4_")] or [t for t in toks if t.startswith("DDR3_")]
        base = d3[0] if d3 else toks[0]
        alts = [t for t in toks if t != base and not re.fullmatch(r"AC\d+", t)]
        et = "bidirectional" if re.search(r"(DQ\d|DQS)", base) else "passive" if base in ("DDR_RZQ", "DDR_VREFOUT") else "output"
        return ball, base, et, alts
    if cat in ("gnd", "pwr"):
        return ball, name, "power_in", []
    et = "passive"
    if name == "XIN24M" or name == "nPOR_u":
        et = "input"
    elif name == "XOUT24M":
        et = "output"
    return ball, toks[0], et, toks[1:]


def multi_symbol(name, ref, value, footprint, datasheet, desc, units):
    """units: list of (unit_name, left, right, top, bottom); each pin = (num, name, etype, alternates)."""
    s = [f'\t(symbol {q(name)}\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)']
    for k, v in (("Reference", ref), ("Value", value), ("Footprint", footprint), ("Datasheet", datasheet), ("Description", desc)):
        hide = "" if k in ("Reference", "Value") else "\n\t\t\t\t(hide yes)"
        s.append(f'\t\t(property {q(k)} {q(v)}\n\t\t\t(at 0 0 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t){hide}\n\t\t\t)\n\t\t)')
    for ui, (uname, left, right, top, bottom) in enumerate(units, 1):
        pitch = 2.54
        n = max(len(left), len(right), 1)
        hh = (n + 1) * pitch / 2
        hh = round(hh / 2.54) * 2.54 + 2.54
        lab = lambda items: max([len(p[1]) for p in items] + [4])
        wl, wr = lab(left) * 1.0 + 3, lab(right) * 1.0 + 3
        wt = max(len(top), len(bottom), 1) * pitch + 2.54
        hw = 7.62 + max(round((wl + wr + 4) / 2 / 2.54) * 2.54, round(wt / 2 / 2.54) * 2.54, 10.16)
        body = [f'\t\t(symbol {q(name + f"_{ui}_1")}',
                f'\t\t\t(rectangle\n\t\t\t\t(start {-hw:.2f} {hh:.2f})\n\t\t\t\t(end {hw:.2f} {-hh:.2f})\n\t\t\t\t(stroke\n\t\t\t\t\t(width 0.254)\n\t\t\t\t\t(type default)\n\t\t\t\t)\n\t\t\t\t(fill\n\t\t\t\t\t(type background)\n\t\t\t\t)\n\t\t\t)',
                f'\t\t\t(text {q(uname)}\n\t\t\t\t(at 0 {hh - 1.27:.2f} 0)\n\t\t\t\t(effects\n\t\t\t\t\t(font\n\t\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t\t\t(bold yes)\n\t\t\t\t\t)\n\t\t\t\t)\n\t\t\t)']

        def emit(items, side):
            for i, (num, pname, et, alts) in enumerate(items):
                if side in "LR":
                    y = hh - 2.54 * (i + 1) - 0.0
                    x, a = (-hw - 2.54, 0) if side == "L" else (hw + 2.54, 180)
                else:
                    span = 2.54 * (len(items) - 1)
                    x = -span / 2 + 2.54 * i
                    y, a = (hh + 2.54, 270) if side == "T" else (-hh - 2.54, 90)
                altx = "".join(f'\n\t\t\t\t(alternate {q(t)} bidirectional line)' for t in alts)
                body.append(f'\t\t\t(pin {et} line\n\t\t\t\t(at {x:.2f} {y:.2f} {a})\n\t\t\t\t(length 2.54)\n'
                            f'\t\t\t\t(name {q(pname)}\n\t\t\t\t\t{TXT}\n\t\t\t\t)\n\t\t\t\t(number {q(num)}\n\t\t\t\t\t{TXT}\n\t\t\t\t){altx}\n\t\t\t)')
        emit(left, "L"); emit(right, "R"); emit(top, "T"); emit(bottom, "B")
        body.append('\t\t)')
        s.append("\n".join(body))
    s.append('\t\t(embedded_fonts no)\n\t)')
    return "\n".join(s)


def rk_symbol():
    pins = [rk_pin(b, n) for b, n in rk_balls()]
    cats = {}
    for (b, n), p in zip(rk_balls(), pins):
        cats.setdefault(rk_classify(n), []).append(p)

    def key(p):
        m = re.match(r"([A-Za-z_]*?)(\d+)(.*)", p[1])
        return (p[1].rstrip("0123456789_"), [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p[1])])

    def split2(items):
        h = (len(items) + 1) // 2
        return items[:h], items[h:]
    units = []
    ddr = sorted(cats["ddr"], key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p[1])])
    units.append(("DDR PHY (LPDDR4X: LPDDR4_* names)",) + split2(ddr) + ((), ()))
    for bank in range(5):
        g = sorted([p for p in cats["gpio"] if p[1].startswith(f"GPIO{bank}_")], key=lambda p: p[1])
        units.append((f"GPIO{bank}",) + split2(g) + ((), ()))
    oth = sorted(cats["other"], key=lambda p: p[1])
    units.append(("MIPI / HDMI / eDP / USB / PCIe / SARADC / clock / reset",) + split2(oth) + ((), ()))
    pw = sorted(cats["pwr"], key=lambda p: p[1])
    q4 = (len(pw) + 3) // 4
    units.append(("POWER", pw[:q4], pw[q4:2 * q4], pw[2 * q4:3 * q4], pw[3 * q4:]))
    gn = sorted(cats["gnd"], key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p[1])])
    q4 = (len(gn) + 3) // 4
    units.append(("GROUND", gn[:q4], gn[q4:2 * q4], gn[2 * q4:3 * q4], gn[3 * q4:]))
    return multi_symbol("RK3566", "U", "RK3566", "rr:FCCSP-565_15.5x14.4mm_P0.4-0.65mm",
                        "https://files.pine64.org/doc/quartz64/Rockchip%20RK3566%20Datasheet%20V1.0-20201210.pdf",
                        "Rockchip RK3566 quad A55 SoC, FCCSP565L 15.5x14.4 mm (datasheet Rev 1.0)", units)


# ---- RK817 PMIC (Rockchip datasheet Rev 1.01, table 2.5) -------------------
RK817 = {
    1: ("SCL", "input"), 2: ("SDA", "bidirectional"), 3: ("LDO7", "power_out"), 4: ("VCC7", "power_in"),
    5: ("LDO8", "power_out"), 6: ("LDO9", "power_out"), 7: ("INT", "open_collector"), 8: ("FB2", "input"),
    9: ("SW2", "passive"), 10: ("VCC2", "power_in"), 11: ("VCC1", "power_in"), 12: ("SW1", "passive"),
    13: ("FB1", "input"), 14: ("LRCLK", "bidirectional"), 15: ("BCLK", "bidirectional"), 16: ("MCLK", "input"),
    17: ("SDI", "input"), 18: ("SDO/PDMDATA", "output"), 19: ("PDMCLK", "output"), 20: ("LDO3", "power_out"),
    21: ("LDO2", "power_out"), 22: ("VCC5", "power_in"), 23: ("LDO1", "power_out"), 24: ("VCC3", "power_in"),
    25: ("SW3", "passive"), 26: ("VBUCK3", "power_in"), 27: ("FB3", "input"), 28: ("LDO4", "power_out"),
    29: ("LDO5", "power_out"), 30: ("VCC6", "power_in"), 31: ("LDO6", "power_out"), 32: ("SPKP_OUT", "output"),
    33: ("VCC_SPK_HP", "power_in"), 34: ("SPKN_OUT", "output"), 35: ("VCC_CPVSS", "passive"), 36: ("CPN", "passive"),
    37: ("CPP", "passive"), 38: ("VCC_CPVDD", "passive"), 39: ("HPL_OUT", "output"), 40: ("HP_SNS", "input"),
    41: ("HPR_OUT", "output"), 42: ("MICIN", "input"), 43: ("MICIP", "input"), 44: ("VCC_1P8A", "power_out"),
    45: ("VCC_RTC", "power_in"), 46: ("VREF", "passive"), 47: ("GNDREF", "power_in"), 48: ("VCC_1P8D", "power_out"),
    49: ("SLEEP", "input"), 50: ("XIN", "input"), 51: ("XOUT", "output"), 52: ("PWRON", "input"),
    53: ("SW5", "passive"), 54: ("MIDU/BOOST", "passive"), 55: ("USB/OTG", "power_in"),
    # SYS is a single output with two parallel package contacts (RK817 rev 2.1, §2.6).
    56: ("BAT", "power_in"), 57: ("BAT", "power_in"), 58: ("SYS", "power_out"), 59: ("SYS", "passive"),
    60: ("GATE/GPIO", "output"), 61: ("TS/GPIO", "input"), 62: ("SNSP", "input"), 63: ("SNSN", "input"),
    64: ("FB4", "input"), 65: ("SW4", "passive"), 66: ("VCC4", "power_in"), 67: ("RESETB", "output"),
    68: ("CLK32K", "open_collector"), 69: ("GND", "power_in"),   # 69 = exposed pad
}
assert len(RK817) == 69


def rk817_symbol():
    def grp(nums):
        return [(str(n), RK817[n][0], RK817[n][1]) for n in nums]
    left = grp([55, 54, 53, 56, 57, 58, 59, 60, 61, 62, 63, 52, 49, 67, 68, 1, 2, 7])
    left += grp([50, 51, 45, 46, 47])
    right = grp([11, 12, 13, 10, 9, 8, 24, 25, 26, 27, 66, 65, 64, 22, 23, 21, 20, 28, 29, 30, 31, 4, 3, 5, 6])
    bottom = grp([14, 15, 16, 17, 18, 19, 48, 44, 69])
    top = grp([33, 32, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43])
    return symbol("RK817-5", "U", "RK817-5", "rr:QFN-68-1EP_7x7mm_P0.35mm_EP5.49x5.49mm",
                  "https://www.rockchip.fr/RK817%20datasheet%20V1.01.pdf",
                  "Rockchip RK817 PMIC: 3.5A charger, fuel gauge, 4 BUCK + BOOST, 9 LDO, codec, RTC (datasheet Rev 1.01)",
                  left, right, top=top, bottom=bottom)


def write_qfn68():
    name = "QFN-68-1EP_7x7mm_P0.35mm_EP5.49x5.49mm"
    D, e, L, EP = 7.0, 0.35, 0.4, 5.49
    s = fp_header(name, "Rockchip RK817 QFN-68 7x7 mm, 0.35 mm pitch, EP 5.49x5.49 (datasheet Rev 1.01 sect. 2.3)", "QFN 68 RK817")
    pl, pw = 0.85, 0.2
    off = D / 2 - L / 2 + 0.05
    n, num = 17, 1
    # Shorter corner pads preserve clearance between adjacent rows.
    lengths = [0.8] + [pl] * (n - 2) + [0.8]
    for i in range(n):          # left, top -> bottom (pin 1 top-left)
        y = -(n - 1) / 2 * e + i * e
        s += pad_smd(num, -off, y, lengths[i], pw, "roundrect", "\t\t(roundrect_rratio 0.25)\n") + "\n"; num += 1
    for i in range(n):          # bottom, left -> right
        x = -(n - 1) / 2 * e + i * e
        s += pad_smd(num, x, off, pw, lengths[i], "roundrect", "\t\t(roundrect_rratio 0.25)\n") + "\n"; num += 1
    for i in range(n):          # right, bottom -> top
        y = (n - 1) / 2 * e - i * e
        s += pad_smd(num, off, y, lengths[i], pw, "roundrect", "\t\t(roundrect_rratio 0.25)\n") + "\n"; num += 1
    for i in range(n):          # top, right -> left
        x = (n - 1) / 2 * e - i * e
        s += pad_smd(num, x, -off, pw, lengths[i], "roundrect", "\t\t(roundrect_rratio 0.25)\n") + "\n"; num += 1
    assert num == 69
    s += pad_smd(69, 0, 0, EP, EP, "rect") + "\n"
    s += rect("F.SilkS", -D / 2, -D / 2, D / 2, D / 2, 0.12) + "\n"
    s += rect("F.CrtYd", -D / 2 - 0.6, -D / 2 - 0.6, D / 2 + 0.6, D / 2 + 0.6, 0.05) + "\n"
    s += rect("F.Fab", -D / 2, -D / 2, D / 2, D / 2, 0.1) + "\n"
    s += '\t(fp_circle\n\t\t(center -3.9 -3.9)\n\t\t(end -3.75 -3.9)\n\t\t(stroke\n\t\t\t(width 0.12)\n\t\t\t(type default)\n\t\t)\n\t\t(fill yes)\n\t\t(layer "F.SilkS")\n\t)\n'
    (FP / (name + ".kicad_mod")).write_text(s + ")\n")


# ---- Pocket cartridge edge (32 fingers) ------------------------------------
def edge_symbol():
    names = ["VCC", "BUS_CLK", "BUS_DIR", "VSYNC", "SOFT_RST_N"] + \
            [f"BANK1_{i}" for i in range(8)] + [f"BANK2_{i}" for i in range(8)] + \
            [f"BANK3_{i}" for i in range(8)] + ["READY", "CART_VALID", "GND"]
    assert len(names) == 32
    pins = []
    for i, n in enumerate(names):
        et = "power_out" if n == "VCC" else "power_in" if n == "GND" else "bidirectional"
        pins.append((str(i + 1), n, et))
    return symbol("POCKET_EDGE_32", "J", "POCKET_EDGE_32", "rr:Pocket_Cart_Edge_32P_P1.5mm",
                  "https://www.analogue.co/developer/docs/external-hardware",
                  "Analogue Pocket cartridge edge connector, 32 fingers (pin map per Replicant Analog Card Rev C)",
                  pins[:16], pins[16:])


def wifi_symbol():
    return symbol("BL-R8188EU1", "U", "BL-R8188EU1-ETV", "rr:BL-R8188EU1",
                  "https://item.taobao.com/item.htm?id=731987138778", "USB Wi-Fi, external coax",
                  [("1", "VDD33", "power_in"), ("2", "D-", "bidirectional"),
                   ("3", "D+", "bidirectional"), ("4", "GND", "power_in")],
                  [("5", "GND", "power_in"), ("6", "ANT", "passive")])


def write_wifi():
    # Component view. Extended RF and ground lands for direct coax soldering.
    name = "BL-R8188EU1"
    s = fp_header(name, "RTL8188ETV 12.3 x 13 mm, hand solder", "USB WiFi")
    for n, y in enumerate((1.2, 4, 7.5, 10), 1):
        s += pad_smd(n, -6.35, y - 6.5, 2.3, 1.5, "rect")
    for n, y in ((5, 4.3), (6, 2.2)):
        s += pad_smd(n, 6.45, y, 2.5, 1.5, "rect")
    s += rect("F.Fab", -6.15, -6.5, 6.15, 6.5, 0.1)
    s += rect("F.CrtYd", -7.75, -6.75, 7.95, 6.75, 0.05)
    s += '\n\t(model "${KIPRJMOD}/3dmodels/BL-R8188EU1.wrl" (scale (xyz 0.3937 0.3937 0.3937)))\n'
    (FP / (name + ".kicad_mod")).write_text(s.replace(' "F.Paste"', '') + ")\n")


def write_sym():
    body = "\n".join([lp_symbol(), rk_symbol(), rk817_symbol(), edge_symbol(), wifi_symbol()])
    txt = ('(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "rr_gen_lib")\n\t(generator_version "1.0")\n'
           + body + "\n)\n")
    (OUT / "rr.kicad_sym").write_text(txt)


# --------------------------------------------------------------- footprints
def pad_smd(num, x, y, w, h, shape="circle", extra=""):
    return (f'\t(pad {q(str(num))} smd {shape}\n\t\t(at {x:.3f} {y:.3f})\n\t\t(size {w:.3f} {h:.3f})\n'
            f'\t\t(layers "F.Cu" "F.Paste" "F.Mask")\n{extra}\t)')


def fp_header(name, desc, tags):
    return (f'(footprint {q(name)}\n\t(version 20241229)\n\t(generator "rr_gen_lib")\n\t(generator_version "1.0")\n'
            f'\t(layer "F.Cu")\n\t(descr {q(desc)})\n\t(tags {q(tags)})\n\t(attr smd)\n'
            f'\t(property "Reference" "REF**"\n\t\t(at 0 -0.0 0)\n\t\t(layer "F.SilkS")\n\t\t(effects (font (size 1 1) (thickness 0.15)))\n\t)\n'
            f'\t(property "Value" {q(name)}\n\t\t(at 0 0 0)\n\t\t(layer "F.Fab")\n\t\t(effects (font (size 1 1) (thickness 0.15)))\n\t)\n')


def rect(layer, x0, y0, x1, y1, width):
    return (f'\t(fp_rect\n\t\t(start {x0:.3f} {y0:.3f})\n\t\t(end {x1:.3f} {y1:.3f})\n'
            f'\t\t(stroke\n\t\t\t(width {width})\n\t\t\t(type default)\n\t\t)\n\t\t(fill no)\n\t\t(layer {q(layer)})\n\t)')


def write_lpddr():
    name = "TFBGA-200_10x14.5mm_Layout10x20_P0.8x0.65mm"
    W, H = 10.0, 14.5
    s = fp_header(name, "200-ball TFBGA 10x14.5 mm, 0.8 mm (columns) x 0.65 mm (rows) pitch, ball 0.40 mm (Micron MT53E1G32D2 data sheet Package Dimensions)", "BGA 200 LPDDR4 LPDDR4X")
    for ball, _ in lp_balls():
        m = re.fullmatch(r"([A-Z]+)(\d+)", ball)
        r, c = LP_ROWPOS.index(m.group(1)), int(m.group(2)) - 1
        x = -4.4 + c * 0.8          # 12 columns, 11 x 0.8 = 8.8 mm span
        y = -6.825 + r * 0.65       # 22 rows, 21 x 0.65 = 13.65 mm span
        s += pad_smd(ball, x, y, 0.35, 0.35) + "\n"
    s += rect("F.SilkS", -W / 2, -H / 2, W / 2, H / 2, 0.12) + "\n"
    s += rect("F.CrtYd", -W / 2 - 0.25, -H / 2 - 0.25, W / 2 + 0.25, H / 2 + 0.25, 0.05) + "\n"
    s += rect("F.Fab", -W / 2, -H / 2, W / 2, H / 2, 0.1) + "\n"
    s += '\t(fp_circle\n\t\t(center -4.8 -7.0)\n\t\t(end -4.6 -7.0)\n\t\t(stroke\n\t\t\t(width 0.12)\n\t\t\t(type default)\n\t\t)\n\t\t(fill yes)\n\t\t(layer "F.SilkS")\n\t)\n'
    (FP / (name + ".kicad_mod")).write_text(s + ")\n")


def write_fccsp():
    name = "FCCSP-565_15.5x14.4mm_P0.4-0.65mm"
    # Datasheet Rev 1.0 Fig 2-3: outer ring 0.4 mm grid (38 x 35, 222 balls), inner array 0.65 mm (20 x 18, 343 balls),
    # inner array centred in the outer grid (1.575/1.675 REF dimensions). A1 = top-left (top view).
    W, H = 15.5, 14.4
    s = fp_header(name, "Rockchip RK3566 FCCSP565L 15.5x14.4 mm, ball 0.25 mm, outer ring 0.4 mm / inner array 0.65 mm pitch (datasheet Rev 1.0 sect. 2.3)", "BGA 565 FCCSP RK3566")
    pads = []
    for ball, _ in rk_balls():
        if ball[0] == "1":
            m = re.fullmatch(r"1([A-Z]+)(\d+)", ball)
            j, i = RK_ROWS_IN.index(m.group(1)), int(m.group(2)) - 1
            x, y, d = -6.175 + i * 0.65, -5.525 + j * 0.65, 0.30
        else:
            m = re.fullmatch(r"([A-Z]+)(\d+)", ball)
            j, i = RK_ROWS_OUT.index(m.group(1)), int(m.group(2)) - 1
            x, y, d = -7.4 + i * 0.4, -6.8 + j * 0.4, 0.20
        pads.append((ball, x, y, d))
    # sanity: no two pads closer than 0.38 mm centre-to-centre
    for a in range(len(pads)):
        for b in range(a + 1, len(pads)):
            dist = ((pads[a][1] - pads[b][1]) ** 2 + (pads[a][2] - pads[b][2]) ** 2) ** 0.5
            assert dist > 0.38, (pads[a][0], pads[b][0], dist)
    for ball, x, y, d in pads:
        s += pad_smd(ball, x, y, d, d) + "\n"
    s += rect("F.SilkS", -W / 2, -H / 2, W / 2, H / 2, 0.12) + "\n"
    s += rect("F.CrtYd", -W / 2 - 0.3, -H / 2 - 0.3, W / 2 + 0.3, H / 2 + 0.3, 0.05) + "\n"
    s += rect("F.Fab", -W / 2, -H / 2, W / 2, H / 2, 0.1) + "\n"
    s += '\t(fp_circle\n\t\t(center -8.1 -7.5)\n\t\t(end -7.9 -7.5)\n\t\t(stroke\n\t\t\t(width 0.12)\n\t\t\t(type default)\n\t\t)\n\t\t(fill yes)\n\t\t(layer "F.SilkS")\n\t)\n'
    (FP / (name + ".kicad_mod")).write_text(s + ")\n")


if __name__ == "__main__":
    write_sym()
    write_wifi()
    write_lpddr()
    write_fccsp()
    write_qfn68()
    print("wrote", OUT)

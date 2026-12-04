#!/usr/bin/env python3
"""
Replicant Recompiled Card - KiCad library generator.

Pin data comes from the manufacturer datasheets (see docs/VALIDATION.md):
  * Samsung K4B4G1646E Rev 1.1, section 3 (96-ball FBGA, x16)
  * X-Powers AXP717 V1.0, table 4-1 (QFN-52) + section 8.1 (6x6, 0.4 mm)

Outputs (in hardware/rr_card/):
  rr.kicad_sym                       symbols  K4B4G1646E, AXP717, POCKET_EDGE_32
  rr.pretty/*.kicad_mod              footprints BGA-96, QFN-52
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


# ---- K4B4G1646E-BYMA (Samsung datasheet Rev 1.1, p.6) ---------------------
ROWS = "ABCDEFGHJKLMNPRT"
COLS = [1, 2, 3, 7, 8, 9]
DDR_GRID = {
    "A": "VDDQ DQU5 DQU7 DQU4 VDDQ VSS",
    "B": "VSSQ VDD VSS DQSU# DQU6 VSSQ",
    "C": "VDDQ DQU3 DQU1 DQSU DQU2 VDDQ",
    "D": "VSSQ VDDQ DMU DQU0 VSSQ VDD",
    "E": "VSS VSSQ DQL0 DML VSSQ VDDQ",
    "F": "VDDQ DQL2 DQSL DQL1 DQL3 VSSQ",
    "G": "VSSQ DQL6 DQSL# VDD VSS VSSQ",
    "H": "VREFDQ VDDQ DQL4 DQL7 DQL5 VDDQ",
    "J": "NC VSS RAS# CK VSS NC",
    "K": "ODT VDD CAS# CK# VDD CKE",
    "L": "NC CS# WE# A10/AP ZQ NC",
    "M": "VSS BA0 BA2 NC VREFCA VSS",
    "N": "VDD A3 A0 A12/BC# BA1 VDD",
    "P": "VSS A5 A2 A1 A4 VSS",
    "R": "VDD A7 A9 A11 A6 VDD",
    "T": "VSS RESET# A13 A14 A8 VSS",
}
DDR = {}  # ball -> name
for r, names in DDR_GRID.items():
    nm = names.split()
    assert len(nm) == 6, r
    for c, n in zip(COLS, nm):
        DDR[f"{r}{c}"] = n
assert len(DDR) == 96


def ddr_type(n):
    if n in ("VDD", "VDDQ", "VSS", "VSSQ", "VREFCA", "VREFDQ"):
        return "power_in"
    if n == "NC":
        return "no_connect"
    if n == "ZQ":
        return "passive"
    if n.startswith(("DQ", "DQS")) and not n.startswith("DM"):
        return "bidirectional"
    return "input"


def ddr_symbol():
    byname = {}
    for ball, n in DDR.items():
        byname.setdefault(n, []).append(ball)

    def ps(names):
        out = []
        for n in names:
            for b in sorted(byname[n]):
                out.append((b, n, ddr_type(n)))
        return out
    ca = ["A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "A10/AP", "A11", "A12/BC#", "A13", "A14",
          "BA0", "BA1", "BA2", "CK", "CK#", "CKE", "CS#", "RAS#", "CAS#", "WE#", "ODT", "RESET#"]
    dq = [f"DQL{i}" for i in range(8)] + ["DQSL", "DQSL#", "DML"] + [f"DQU{i}" for i in range(8)] + ["DQSU", "DQSU#", "DMU"]
    left = ps(ca)
    right = ps(dq)
    # power on the bottom, grouped; ZQ/VREF on top
    pw = []
    for n in ("VDD", "VDDQ", "VSS", "VSSQ"):
        pw += ps([n])
    top = ps(["VREFCA", "VREFDQ", "ZQ"])
    nc = ps(["NC"])
    return symbol("K4B4G1646E-BYMA", "U", "K4B4G1646E-BYMA", "rr:BGA-96_7.5x13.3mm_Layout6x16_P0.8mm",
                  "https://semiconductor.samsung.com/dram/ddr/ddr3/",
                  "Samsung 4Gb E-die DDR3L SDRAM, x16, 1.35V, 96-FBGA (datasheet Rev 1.1)",
                  left, right, top=top, bottom=pw + nc, w=40.64 if len(pw + nc) > 14 else None)


# ---- AXP717 (X-Powers datasheet V1.0 table 4-1) -----------------------------
AXP_PINS = {
    1: ("PWROK", "output"), 2: ("DM", "bidirectional"), 3: ("DP", "bidirectional"), 4: ("CC1", "bidirectional"),
    5: ("CC2", "bidirectional"), 6: ("PWRON", "input"), 7: ("VREF", "passive"), 8: ("GND", "power_in"),
    9: ("VIN1", "power_in"), 10: ("LX1", "passive"), 11: ("LX1", "passive"), 12: ("FB1", "input"),
    13: ("ALDO1", "power_out"), 14: ("ALDO2", "power_out"), 15: ("ALDOIN", "power_in"), 16: ("ALDO3", "power_out"),
    17: ("ALDO4", "power_out"), 18: ("BLDO1", "power_out"), 19: ("BLDO2", "power_out"), 20: ("BLDOIN", "power_in"),
    21: ("BLDO3", "power_out"), 22: ("BLDO4", "power_out"), 23: ("CLDO1", "power_out"), 24: ("CLDO2", "power_out"),
    25: ("CLDOIN", "power_in"), 26: ("CLDO3/GPO0", "power_out"), 27: ("CLDO4/GPO1", "power_out"),
    28: ("CPUSLDO", "power_out"), 29: ("FB3", "input"), 30: ("LX3", "passive"), 31: ("VIN3", "power_in"),
    32: ("VIN2", "power_in"), 33: ("LX2", "passive"), 34: ("FB2", "input"), 35: ("VRTC", "power_out"),
    36: ("BACKUP", "power_in"), 37: ("IRQ", "open_collector"), 38: ("CHGLED", "output"), 39: ("TS", "input"),
    40: ("DCDCEN", "output"), 41: ("BAT", "power_in"), 42: ("BAT", "power_in"), 43: ("VSYS", "power_out"),
    44: ("VSYS", "power_out"), 45: ("SW", "passive"), 46: ("SW", "passive"), 47: ("VMID", "power_out"),
    48: ("VMID", "power_out"), 49: ("VBUS", "power_in"), 50: ("VBUS", "power_in"), 51: ("SDA", "bidirectional"),
    52: ("SCK", "input"), 53: ("GND", "power_in"),   # 53 = exposed pad
}
assert len(AXP_PINS) == 53


def axp_symbol():
    def grp(nums):
        return [(str(n), AXP_PINS[n][0], AXP_PINS[n][1]) for n in nums]
    left = grp([49, 50, 41, 42, 43, 44, 45, 46, 47, 48, 2, 3, 4, 5, 39, 51, 52, 37, 38, 6, 1, 40])
    right = grp([9, 10, 11, 12, 32, 33, 34, 31, 30, 29, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28])
    top = grp([36, 35, 7])
    bottom = grp([8, 53])
    return symbol("AXP717", "U", "AXP717", "rr:QFN-52-1EP_6x6mm_P0.4mm_EP4.5x4.5mm",
                  "https://dl.100ask.net/Hardware/MPU/R818-DshanPI-ROSx/AXP717_Datasheet_V1.0_en.pdf",
                  "X-Powers PMIC: 3A charger, 4 DCDC, 14 LDO, TWSI/RSB, QFN-52 6x6 (datasheet V1.0)",
                  left, right, top=top, bottom=bottom)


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


def write_sym():
    body = "\n".join([ddr_symbol(), axp_symbol(), edge_symbol()])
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


def write_bga():
    name = "BGA-96_7.5x13.3mm_Layout6x16_P0.8mm"
    W, H = 7.5, 13.3
    s = fp_header(name, "Samsung 96FBGA 7.5x13.3 mm, 0.8 mm pitch, balls 0.37 mm (K4B4G1646E datasheet Rev 1.1 sect. 3.2)", "BGA 96 FBGA DDR3")
    # pin A1 top-left; columns 1..9 along X, rows A..T along Y (view from top)
    for ri, r in enumerate(ROWS):
        for c in COLS:
            x = -3.2 + (c - 1) * 0.8
            y = -6.0 + ri * 0.8
            s += pad_smd(f"{r}{c}", x, y, 0.35, 0.35) + "\n"
    s += rect("F.SilkS", -W / 2, -H / 2, W / 2, H / 2, 0.12) + "\n"
    s += rect("F.CrtYd", -W / 2 - 0.25, -H / 2 - 0.25, W / 2 + 0.25, H / 2 + 0.25, 0.05) + "\n"
    s += rect("F.Fab", -W / 2, -H / 2, W / 2, H / 2, 0.1) + "\n"
    s += '\t(fp_circle\n\t\t(center -3.7 -6.5)\n\t\t(end -3.5 -6.5)\n\t\t(stroke\n\t\t\t(width 0.12)\n\t\t\t(type default)\n\t\t)\n\t\t(fill yes)\n\t\t(layer "F.SilkS")\n\t)\n'
    (FP / (name + ".kicad_mod")).write_text(s + ")\n")


def write_qfn():
    name = "QFN-52-1EP_6x6mm_P0.4mm_EP4.5x4.5mm"
    D, e, b, L, EP = 6.0, 0.4, 0.2, 0.4, 4.5
    s = fp_header(name, "X-Powers AXP717 QFN-52 6x6 mm, 0.4 mm pitch, EP 4.5x4.5 (datasheet V1.0 sect. 8.1)", "QFN 52 AXP717")
    pl, pw = 0.85, 0.22       # pad length/width (extends outside the body, IPC style)
    off = D / 2 - L / 2 + 0.05  # pad centre distance from centre
    n = 13
    num = 1
    # left side: top -> bottom
    for i in range(n):
        y = -(n - 1) / 2 * e + i * e
        s += pad_smd(num, -off, y, pl, pw, "roundrect", "\t\t(roundrect_rratio 0.25)\n") + "\n"; num += 1
    # bottom: left -> right
    for i in range(n):
        x = -(n - 1) / 2 * e + i * e
        s += pad_smd(num, x, off, pw, pl, "roundrect", "\t\t(roundrect_rratio 0.25)\n") + "\n"; num += 1
    # right: bottom -> top
    for i in range(n):
        y = (n - 1) / 2 * e - i * e
        s += pad_smd(num, off, y, pl, pw, "roundrect", "\t\t(roundrect_rratio 0.25)\n") + "\n"; num += 1
    # top: right -> left
    for i in range(n):
        x = (n - 1) / 2 * e - i * e
        s += pad_smd(num, x, -off, pw, pl, "roundrect", "\t\t(roundrect_rratio 0.25)\n") + "\n"; num += 1
    assert num == 53
    s += pad_smd(53, 0, 0, EP, EP, "rect") + "\n"
    s += rect("F.SilkS", -D / 2, -D / 2, D / 2, D / 2, 0.12) + "\n"
    s += rect("F.CrtYd", -D / 2 - 0.6, -D / 2 - 0.6, D / 2 + 0.6, D / 2 + 0.6, 0.05) + "\n"
    s += rect("F.Fab", -D / 2, -D / 2, D / 2, D / 2, 0.1) + "\n"
    s += '\t(fp_circle\n\t\t(center -3.6 -3.6)\n\t\t(end -3.45 -3.6)\n\t\t(stroke\n\t\t\t(width 0.12)\n\t\t\t(type default)\n\t\t)\n\t\t(fill yes)\n\t\t(layer "F.SilkS")\n\t)\n'
    (FP / (name + ".kicad_mod")).write_text(s + ")\n")


if __name__ == "__main__":
    write_sym()
    write_bga()
    write_qfn()
    print("wrote", OUT)

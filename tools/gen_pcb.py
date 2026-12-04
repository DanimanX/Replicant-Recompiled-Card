#!/usr/bin/env python3
"""Build rr_card.kicad_pcb from the schematic netlist: outline, footprints, nets, PLACEMENT ONLY (no routing).
Run with KiCad's python:  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/gen_pcb.py"""
import subprocess, sys, os, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import sch, pcbnew
import wx
_app = wx.App()

HW = Path(__file__).resolve().parent.parent / "hardware" / "rr_card"
NET = HW / "rr.net"
subprocess.run(["kicad-cli", "sch", "export", "netlist", str(HW / "rr_card.kicad_sch"), "-o", str(NET)], check=True, capture_output=True)
root = sch.parse(NET.read_text())[0]
comps = {}
for c in sch.find(sch.find(root, "components")[0], "comp"):
    ref = sch.find(c, "ref")[0][1]
    fp = sch.find(c, "footprint")
    if ref.startswith("#") or not fp or not fp[0][1]:
        continue
    comps[ref] = (fp[0][1], sch.find(c, "value")[0][1])
nets = {}
for n in sch.find(sch.find(root, "nets")[0], "net"):
    name = sch.find(n, "name")[0][1]
    for nd in sch.find(n, "node"):
        nets.setdefault(sch.find(nd, "ref")[0][1], {})[sch.find(nd, "pin")[0][1]] = name

SD, FD = sch.STOCK.parent / "symbols", sch.STOCK.parent / "footprints"
board = pcbnew.BOARD()
mm = pcbnew.FromMM
W, H = 62.0, 72.0                      # board outline, mm (Pocket cartridge-sized, TBD vs. real shell)
def seg(a, b):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1]))); s.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1]))); s.SetWidth(mm(0.1)); board.Add(s)
pts = [(0, 0), (W, 0), (W, H), (0, H)]
for i in range(4): seg(pts[i], pts[(i + 1) % 4])

netcache = {}
def net(name):
    if name not in netcache:
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); netcache[name] = ni
    return netcache[name]

SDX, SDY, SDROT = 14, 9, 180   # microSD slot opening faces the top (outer) edge
pos = {}                                # fixed placements: ref -> (x, y, rot, side_back)
pos["U1"] = (31, 34, 0); pos["U2"] = (38, 21, 90); pos["U8"] = (12, 30, 0); pos["J5"] = (31, 70, 0)
pos["J4"] = (6, 56, 90); pos["J6"] = (SDX, SDY, SDROT)
for i, r in enumerate(("U3", "U4", "U5", "U6", "U7")): pos[r] = (14 + 9 * i, 62, 0) if r != "U7" else (50, 63, 0)
pos.update({"J1": (55, 44, 90), "J2": (55, 52, 90), "J3": (55, 33, 90), "SW1": (52, 4, 0)})
other = sorted([r for r in comps if r not in pos], key=lambda r: (r[0], int(''.join(ch for ch in r if ch.isdigit()) or 0)))
for i, r in enumerate(other):           # passives on the back side, grid
    pos[r] = (4 + (i % 28) * 2.0, 20 + (i // 28) * 2.4, 0, True)

for ref, (fpid, val) in sorted(comps.items()):
    lib, name = fpid.split(":")
    libdir = HW / "rr.pretty" if lib == "rr" else FD / f"{lib}.pretty"
    f = pcbnew.FootprintLoad(str(libdir), name)
    if f is None:
        print("missing footprint", fpid); continue
    f.SetReference(ref); f.SetValue(val)
    p = pos[ref]
    f.SetPosition(pcbnew.VECTOR2I(mm(p[0]), mm(p[1])))
    board.Add(f)
    if p[2]: f.SetOrientationDegrees(p[2])
    if len(p) > 3 and p[3]: f.Flip(f.GetPosition(), 0)
    for pad in f.Pads():
        n = nets.get(ref, {}).get(pad.GetNumber())
        if n: pad.SetNet(net(n))
board.Save(str(HW / "rr_card.kicad_pcb"))
print("footprints:", len(board.GetFootprints()), "nets:", len(netcache))

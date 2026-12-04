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

subprocess.run([sys.executable.replace('python3','python3'), str(Path(__file__).parent / 'gen_3d.py')], check=False)
SD, FD = sch.STOCK.parent / "symbols", sch.STOCK.parent / "footprints"
board = pcbnew.BOARD()
mm = pcbnew.FromMM
W, H = 57.5, 76.0                     # outline of the Replicant Analog Card (same Pocket slot): 57.5 x 64 body + 52 x 12 edge tab
def seg(a, b):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1]))); s.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1]))); s.SetWidth(mm(0.1)); board.Add(s)
pts = [(0, 0), (W, 0), (W, 64), (54.75, 64), (54.75, H), (2.75, H), (2.75, 64), (0, 64)]
for i in range(len(pts)): seg(pts[i], pts[(i + 1) % len(pts)])

# 6-layer, 1.0 mm board; rules taken from the Analog Card project (0.09 mm class, 0.4/0.2 vias, 0.3/0.1 microvias)
ds = board.GetDesignSettings()
board.SetCopperLayerCount(6)
ds.SetBoardThickness(mm(1.0))
ds.m_TrackMinWidth = mm(0.09); ds.m_MinClearance = mm(0.09); ds.m_ViasMinSize = mm(0.35); ds.m_MinThroughDrill = mm(0.2)
ds.m_MicroViasMinSize = mm(0.2); ds.m_MicroViasMinDrill = mm(0.1); ds.m_CopperEdgeClearance = mm(0.2)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetTrackWidth(mm(0.1)); nc.SetClearance(mm(0.1)); nc.SetViaDiameter(mm(0.4)); nc.SetViaDrill(mm(0.2))
nc.SetuViaDiameter(mm(0.3)); nc.SetuViaDrill(mm(0.1))

netcache = {}
def net(name):
    if name not in netcache:
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); netcache[name] = ni
    return netcache[name]

SDX, SDY, SDROT = 14, 9, 180   # microSD slot opening faces the top (outer) edge
pos = {}                                # fixed placements: ref -> (x, y, rot, side_back)
pos["U1"] = (28.75, 36, 0); pos["U2"] = (37, 21, 90); pos["U8"] = (11, 36, 0); pos["J5"] = (28.75, 74, 0)
pos["J4"] = (5, 52, 90); pos["J6"] = (SDX, SDY, SDROT)
for i, r in enumerate(("U3", "U4", "U5", "U6", "U7")): pos[r] = (13 + 9 * i, 58, 0) if r != "U7" else (50, 59, 0)
pos.update({"J1": (52, 44, 90), "J2": (52, 52, 90), "J3": (52, 33, 90), "SW1": (50, 4, 0)})
other = sorted([r for r in comps if r not in pos], key=lambda r: (r[0], int(''.join(ch for ch in r if ch.isdigit()) or 0)))
for i, r in enumerate(other):           # passives on the back side, grid
    pos[r] = (3 + (i % 26) * 2.0, 18 + (i // 26) * 2.4, 0, True)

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
def zone(layer, netname):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(net(netname)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetMinThickness(mm(0.1)); z.SetLocalClearance(mm(0.15))
    ol = z.Outline(); ol.NewOutline()
    for x, y in [(0.4, 0.4), (W - 0.4, 0.4), (W - 0.4, 63.8), (54.35, 63.8), (54.35, H - 0.4), (3.15, H - 0.4), (3.15, 63.8), (0.4, 63.8)]:
        ol.Append(mm(x), mm(y))
    board.Add(z)
zone(pcbnew.In1_Cu, "GND"); zone(pcbnew.In4_Cu, "VCC_3V3")
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(str(HW / "rr_card.kicad_pcb"))
print("footprints:", len(board.GetFootprints()), "nets:", len(netcache))

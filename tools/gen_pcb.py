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
other = [r for r in comps if r not in pos]
rects = []                 # occupied rectangles of passives on the back side

def size(fpid):
    n = fpid.split(":")[1]
    if n.startswith("L_"): return 3.4, 3.0
    if "0805" in n: return 2.6, 1.7
    if "0603" in n: return 2.2, 1.3
    if "Crystal" in n: return 4.0, 3.2
    return 1.7, 1.0

fps = {}
def add(ref, x, y, rot=0, back=False):
    fpid, val = comps[ref]
    lib, name = fpid.split(":")
    libdir = HW / "rr.pretty" if lib == "rr" else FD / f"{lib}.pretty"
    f = pcbnew.FootprintLoad(str(libdir), name)
    f.SetReference(ref); f.SetValue(val)
    f.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    board.Add(f)
    if rot: f.SetOrientationDegrees(rot)
    if back: f.Flip(f.GetPosition(), 0)
    for pad in f.Pads():
        n = nets.get(ref, {}).get(pad.GetNumber())
        if n: pad.SetNet(net(n))
    fps[ref] = f
    return f

for ref in sorted(comps):
    if ref in pos:
        add(ref, *pos[ref][:3])

# pads of the fixed parts by net: passives are placed on the back side next to their pads
padsby = {}
for ref, f in fps.items():
    for pad in f.Pads():
        if pad.GetNetname():
            padsby.setdefault(pad.GetNetname(), []).append((ref, pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6))
use = {}
def free(x, y, w, h):
    if not (1.5 < x < W - 1.5 and 1.5 < y < H - 1.5): return False
    if y > 64 and not (3.5 < x < W - 3.5): return False
    return all(abs(x - rx) > (w + rw) / 2 + 0.15 or abs(y - ry) > (h + rh) / 2 + 0.15 for rx, ry, rw, rh in rects)
for ref in sorted(other, key=lambda r: (r[0] != "C", r)):
    target = None
    for n in nets.get(ref, {}).values():
        if n == "GND": continue
        cand = padsby.get(n, [])
        if cand:
            i = use.get(n, 0); use[n] = i + 1
            target = cand[i % len(cand)]; break
    if target is None:
        target = ("", 28.75, 30)
    w, h = size(comps[ref][0])
    done = False
    for k in range(0, 600):
        ang = k * 2.4; r_ = 0.5 + 0.35 * k ** 0.5 * 1.6
        x, y = target[1] + r_ * math.cos(ang), target[2] + r_ * math.sin(ang)
        if free(x, y, w, h):
            rects.append((x, y, w, h)); add(ref, x, y, 0, True); done = True; break
    if not done:
        print("could not place", ref); add(ref, 3 + len(rects) % 20, 3, 0, True)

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

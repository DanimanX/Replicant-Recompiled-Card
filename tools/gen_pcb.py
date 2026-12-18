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
ds.m_TrackMinWidth = mm(0.09); ds.m_MinClearance = mm(0.09); ds.m_ViasMinSize = mm(0.3); ds.m_MinThroughDrill = mm(0.15)
ds.m_MicroViasMinSize = mm(0.2); ds.m_MicroViasMinDrill = mm(0.1); ds.m_CopperEdgeClearance = mm(0.2)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetTrackWidth(mm(0.1)); nc.SetClearance(mm(0.1)); nc.SetViaDiameter(mm(0.3)); nc.SetViaDrill(mm(0.15))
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
pos["U11"] = (8.8, 7.95, 90)
other = [r for r in comps if r not in pos]
rects = []                 # occupied rectangles of passives on the back side

def size(fpid):
    n = fpid.split(":")[1]
    if n.startswith("L_"): return 3.4, 3.0
    if "0805" in n: return 2.6, 1.7
    if "0603" in n: return 2.2, 1.3
    if "Crystal" in n: return 4.0, 3.2
    return 2.0, 1.1

fps = {}
def add(ref, x, y, rot=0, back=False):
    fpid, val = comps[ref]
    lib, name = fpid.split(":")
    libdir = HW / "rr.pretty" if lib == "rr" else FD / f"{lib}.pretty"
    f = pcbnew.FootprintLoad(str(libdir), name)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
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
    if ref == "U11":
        wifi = add(ref, *pos[ref][:2])
        wifi.Flip(wifi.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        wifi.SetOrientationDegrees(pos[ref][2])
        rects.append((8.8, 7.95, 13.5, 15.7))
        continue
    if ref in pos:
        add(ref, *pos[ref][:3])

# ---------------------------------------------------------------- BGA / QFN fan-out (HDI-style, via-in-pad)
VIA_D, VIA_H, TR_W = 0.3, 0.15, 0.1
def add_via(x, y, netname):
    v = pcbnew.PCB_VIA(board); v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y))); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(VIA_H)); v.SetNet(net(netname)); board.Add(v); rects.append((x, y, VIA_D + 0.3, VIA_D + 0.3))
def add_trk(x0, y0, x1, y1, layer, netname):
    t = pcbnew.PCB_TRACK(board); t.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0))); t.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
    t.SetWidth(mm(TR_W)); t.SetLayer(layer); t.SetNet(net(netname)); board.Add(t)

def fanout_u1():
    f = fps["U1"]; c = f.GetPosition(); cx, cy = c.x / 1e6, c.y / 1e6
    n_out = 0
    for pad in f.Pads():
        nn = pad.GetNetname()
        if not nn: continue
        x, y = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
        dx, dy = x - cx, y - cy
        name = pad.GetNumber()
        if name.startswith("1"):                         # inner 0.65 mm array: via-in-pad
            add_via(x, y, nn); continue
        depth = min(7.4 - abs(dx), 6.8 - abs(dy))
        if depth < 0.2:                                  # outermost row: F.Cu stub outward, staggered vias
            if 7.4 - abs(dx) <= 6.8 - abs(dy): ux, uy = (1 if dx > 0 else -1), 0
            else: ux, uy = 0, (1 if dy > 0 else -1)
            idx = int(round((dy if ux else dx) / 0.4))
            L = 0.55 if idx % 2 == 0 else 1.0
            add_trk(x, y, x + ux * L, y + uy * L, pcbnew.F_Cu, nn); add_via(x + ux * L, y + uy * L, nn); n_out += 1
        else:                                            # second row: via-in-pad
            add_via(x, y, nn)
    print("U1 fan-out: outer stubs", n_out)

def fanout_generic(ref, pitch_skip=False):
    f = fps[ref]
    for pad in f.Pads():
        nn = pad.GetNetname()
        if nn: add_via(pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6, nn)

def fanout_qfn(ref):
    f = fps[ref]; c = f.GetPosition(); cx, cy = c.x / 1e6, c.y / 1e6
    sz = {}
    k = 0
    for pad in f.Pads():
        nn = pad.GetNetname()
        if not nn: continue
        x, y = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
        dx, dy = x - cx, y - cy
        if abs(dx) < 2.8 and abs(dy) < 2.8:               # exposed pad: GND via array
            continue
        if abs(dx) > abs(dy): ux, uy = (1 if dx > 0 else -1), 0
        else: ux, uy = 0, (1 if dy > 0 else -1)
        k += 1
        L = 0.6 if k % 2 else 1.1
        add_trk(x, y, x + ux * L, y + uy * L, pcbnew.F_Cu if f.GetLayer() == pcbnew.F_Cu else pcbnew.B_Cu, nn)
        add_via(x + ux * L, y + uy * L, nn)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            add_via(cx + i * 1.6, cy + j * 1.6, "GND")

fanout_u1(); fanout_generic("U2"); fanout_qfn("U8")

# through-hole / mechanical-hole parts block the back side under them
for _r, _f in fps.items():
    if any(p.GetDrillSize().x > 0 for p in _f.Pads()):
        bb = _f.GetBoundingBox(False, False)
        rects.append((bb.GetCenter().x / 1e6, bb.GetCenter().y / 1e6, bb.GetWidth() / 1e6 + 0.6, bb.GetHeight() / 1e6 + 0.6))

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
    return all(abs(x - rx) > (w + rw) / 2 + 0.25 or abs(y - ry) > (h + rh) / 2 + 0.25 for rx, ry, rw, rh in rects)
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
zone(pcbnew.In1_Cu, "GND"); zone(pcbnew.In4_Cu, "GND")      # In1/In4: pure GND planes; 3.3 V is routed as tracks
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(str(HW / "rr_card.kicad_pcb"))
print("footprints:", len(board.GetFootprints()), "nets:", len(netcache))

# project file carrying the design rules used by DRC and by the router (6 layers, 0.1/0.1 mm, 0.3/0.15 mm filled via-in-pad)
import json
pro = {"meta": {"filename": "rr_card.kicad_pro", "version": 3},
       "board": {"design_settings": {"defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.1,
                                                  "copper_text_size_h": 0.8, "copper_text_size_v": 0.8},
                                     "rules": {"min_clearance": 0.1, "min_connection": 0.0, "min_copper_edge_clearance": 0.2,
                                               "min_hole_clearance": 0.15, "min_hole_to_hole": 0.25, "min_microvia_diameter": 0.2,
                                               "min_microvia_drill": 0.1, "min_resolved_spokes": 1, "min_silk_clearance": 0.0,
                                               "min_text_height": 0.8, "min_text_thickness": 0.08, "min_through_hole_diameter": 0.15,
                                               "min_track_width": 0.09, "min_via_annular_width": 0.075, "min_via_diameter": 0.3,
                                               "solder_mask_to_copper_clearance": 0.0},
                                     "rule_severities": {"silk_over_copper": "ignore", "silk_overlap": "ignore", "silk_edge_clearance": "ignore",
                                                         "courtyards_overlap": "error", "solder_mask_bridge": "error",
                                                         "via_dangling": "error", "footprint_type_mismatch": "ignore"}}},
       "net_settings": {"classes": [{"name": "Default", "clearance": 0.1, "track_width": 0.1, "via_diameter": 0.3, "via_drill": 0.15,
                                     "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.1, "diff_pair_gap": 0.1,
                                     "bus_width": 12, "line_style": 0, "priority": 2147483647, "wire_width": 6,
                                     "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "tuning_profile": ""}],
                        "meta": {"version": 4}, "net_colors": None, "netclass_assignments": None, "netclass_patterns": []}}
(HW / "rr_card.kicad_pro").write_text(json.dumps(pro, indent=2))

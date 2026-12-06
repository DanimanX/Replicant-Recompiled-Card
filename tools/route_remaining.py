#!/usr/bin/env python3
"""Route remaining unconnected items (LPDDR4X with 0.025 mm targeted DDR rip-up + non-DDR signals/power)
with exact floating-point DRC obstacle checks.
Usage (KiCad Python):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/route_remaining.py [--ddr-only]
"""
import json, math, re, subprocess, sys
from collections import defaultdict
from pathlib import Path
if sys.platform == "darwin":
    import wx
    _app = wx.App()
import pcbnew

ROOT = Path(__file__).resolve().parent.parent
HW = ROOT / "hardware" / "rr_card"
PCB_PATH = Path(__file__).resolve().parent.parent / "hardware" / "rr_card" / "rr_card.kicad_pcb"
CPP_PATH = Path(__file__).resolve().parent / "route_remaining.cpp"
BIN_PATH = Path("/tmp/route_remaining")
SCENE_PATH = Path("/tmp/rem_scene.txt")
OUT_PATH = Path("/tmp/rem_out.txt")
DRC_PATH = Path("/tmp/rem_drc.json")
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
if not Path(KICAD_CLI).exists():
    KICAD_CLI = "kicad-cli"

LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.In5_Cu, pcbnew.B_Cu]
LAYER_MAP = {l: i for i, l in enumerate(LAYERS)}

def is_ddr_net(nn: str) -> bool:
    return nn.startswith("LPDDR4_") or nn == "DRAM_ZQ"

def main():
    ddr_only = "--ddr-only" in sys.argv
    if not BIN_PATH.exists():
        print("Compiling route_remaining.cpp...")
        compiler = "clang++" if subprocess.run(["which", "clang++"], capture_output=True).returncode == 0 else "g++"
        subprocess.run([compiler, "-O3", "-std=c++17", str(CPP_PATH), "-o", str(BIN_PATH)], check=True)

    subprocess.run([KICAD_CLI, "pcb", "drc", "--output", str(DRC_PATH), "--format", "json", "--severity-all", str(PCB_PATH)],
                   check=False, capture_output=True)
    drc = json.loads(DRC_PATH.read_text())
    unconn = drc.get("unconnected_items", [])
    print(f"DRC reports {len(unconn)} unconnected items.")

    b = pcbnew.LoadBoard(str(PCB_PATH))
    toMM = pcbnew.ToMM
    fromMM = pcbnew.FromMM

    net_ids = {}
    def get_nid(name):
        if name not in net_ids:
            net_ids[name] = len(net_ids) + 1
        return net_ids[name]

    via_locs = defaultdict(list)
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vp = t.GetPosition()
            via_locs[t.GetNetname()].append((toMM(vp.x), toMM(vp.y)))

    def find_layer_at(netname, x, y, desc=""):
        # If a via of this net sits right on (x, y), it connects ALL 6 signal layers (-1)!
        for vx, vy in via_locs.get(netname, ()):
            if math.hypot(vx - x, vy - y) < 0.06:
                return -1
        if "Vía " in desc or "Via " in desc or "Pad PTH" in desc or "Zona " in desc:
            return -1
        for lname, idx in (("F.Cu", 0), ("In2.Cu", 1), ("In3.Cu", 2), ("In4.Cu", 3), ("In5.Cu", 4), ("B.Cu", 5)):
            if f"({lname})" in desc or f"en {lname}" in desc:
                return idx
        best_l, best_d = 0, 1e9
        for fp in b.GetFootprints():
            for p in fp.Pads():
                if p.GetNetname() != netname:
                    continue
                pos = p.GetPosition()
                d = math.hypot(toMM(pos.x) - x, toMM(pos.y) - y)
                if d < best_d:
                    best_d = d
                    best_l = -1 if p.GetDrillSize().x > 0 else (0 if p.IsOnLayer(pcbnew.F_Cu) else (5 if p.IsOnLayer(pcbnew.B_Cu) else 0))
        return best_l

    # Collect DDR pad pairs for DDRINFO (needed to re-route ripped DDR blockers)
    ddr_pads = defaultdict(list)
    for fp in b.GetFootprints():
        for p in fp.Pads():
            nn = p.GetNetname()
            if is_ddr_net(nn):
                l = 0 if p.IsOnLayer(pcbnew.F_Cu) else (5 if p.IsOnLayer(pcbnew.B_Cu) else 0)
                pos = p.GetPosition()
                ddr_pads[nn].append((l, toMM(pos.x), toMM(pos.y)))

    tasks = []
    for u in unconn:
        items = u.get("items", [])
        if len(items) < 2:
            continue
        desc0 = items[0].get("description", "")
        m = re.search(r"\[([^\]]+)\]", desc0)
        if not m:
            continue
        nn = m.group(1)
        is_ddr = is_ddr_net(nn)
        if ddr_only and not is_ddr:
            continue
        p0, p1 = items[0]["pos"], items[1]["pos"]
        x0, y0 = float(p0["x"]), float(p0["y"])
        x1, y1 = float(p1["x"]), float(p1["y"])
        # Snap to a nearby via of the same net (within 0.70 mm) if one exists, so dogboned POFV vias are used!
        for vx, vy in via_locs.get(nn, ()):
            if math.hypot(vx - x0, vy - y0) < 0.70:
                x0, y0 = vx, vy; break
        for vx, vy in via_locs.get(nn, ()):
            if math.hypot(vx - x1, vy - y1) < 0.70:
                x1, y1 = vx, vy; break
        l0 = find_layer_at(nn, x0, y0, items[0].get("description", ""))
        l1 = find_layer_at(nn, x1, y1, items[1].get("description", ""))
        w = 0.092 if is_ddr else (0.11 if nn.startswith(("VCC", "VDD", "VSYS", "VBAT")) else 0.092)
        dist = math.hypot(x1 - x0, y1 - y0)
        tasks.append((0 if is_ddr else 1, dist, get_nid(nn), nn, w, l0, x0, y0, l1, x1, y1, 1 if is_ddr else 0))

    first_net = sys.argv[sys.argv.index("--first")+1] if "--first" in sys.argv else ""
    tasks.sort(key=lambda t: (-1 if t[3]==first_net else t[0], t[1]))
    print(f"Prepared {len(tasks)} routing tasks ({sum(1 for t in tasks if t[0]==0)} DDR, {sum(1 for t in tasks if t[0]==1)} non-DDR).")

    lines = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            lmask = 0
            for idx, l in enumerate(LAYERS):
                if p.IsOnLayer(l):
                    lmask |= (1 << idx)
            if lmask == 0:
                continue
            pos = p.GetPosition()
            sz = p.GetSize()
            rot = p.GetOrientationDegrees()
            drill = toMM(p.GetDrillSize().x) if p.GetDrillSize().x > 0 else 0.0
            is_rnd = 1 if p.GetShape() in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL) else 0
            nn = p.GetNetname()
            nid = get_nid(nn) if nn else 0
            lines.append(f"PAD {lmask} {toMM(pos.x):.4f} {toMM(pos.y):.4f} {toMM(sz.x):.4f} {toMM(sz.y):.4f} {rot:.2f} {drill:.4f} {is_rnd} {nid}")
    # Respect J6 microSD F.Cu keepout courtyard so router never places F.Cu tracks/vias inside it
    lines.append("PAD 1 14.0000 9.0000 15.6000 19.0000 0.00 0.0000 0 0")

    for t in b.GetTracks():
        nn = t.GetNetname()
        nid = get_nid(nn) if nn else 0
        df = 1 if is_ddr_net(nn) else 0
        if t.GetClass() == "PCB_VIA":
            pos = t.GetPosition()
            lines.append(f"VIA {toMM(pos.x):.4f} {toMM(pos.y):.4f} {toMM(t.GetWidth(pcbnew.F_Cu)):.4f} {toMM(t.GetDrill()):.4f} {nid} {df}")
        else:
            l = t.GetLayer()
            if l not in LAYER_MAP:
                continue
            s, e = t.GetStart(), t.GetEnd()
            lines.append(f"SEG {LAYER_MAP[l]} {toMM(s.x):.4f} {toMM(s.y):.4f} {toMM(e.x):.4f} {toMM(e.y):.4f} {toMM(t.GetWidth()):.4f} {nid} {df}")

    for nn, pads in ddr_pads.items():
        if len(pads) == 2:
            p0, p1 = pads[0], pads[1]
            lines.append(f"DDRINFO {get_nid(nn)} {nn} 0.095 {p0[0]} {p0[1]:.4f} {p0[2]:.4f} {p1[0]} {p1[1]:.4f} {p1[2]:.4f}")

    for _, _, nid, nn, w, l0, x0, y0, l1, x1, y1, df in tasks:
        lines.append(f"TASK {nid} {nn} {w:.3f} {l0} {x0:.4f} {y0:.4f} {l1} {x1:.4f} {y1:.4f} {df}")

    SCENE_PATH.write_text("\n".join(lines) + "\n")
    subprocess.run([str(BIN_PATH), str(SCENE_PATH), str(OUT_PATH)], check=True)

    # Parse REPLACE and NET blocks
    replace_set = set()
    out_lines = OUT_PATH.read_text().splitlines()
    for line in out_lines:
        if line.startswith("REPLACE "):
            replace_set.add(line.split()[1])

    if replace_set:
        rem = 0
        for t in list(b.GetTracks()):
            if t.GetNetname() in replace_set:
                b.Remove(t)
                rem += 1
        print(f"Removed {rem} old tracks/vias on {len(replace_set)} replaced DDR nets.")

    cur_net = None
    n_segs = n_vias = 0
    for line in out_lines:
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "NET":
            cur_net = b.FindNet(parts[1])
        elif parts[0] == "S" and cur_net:
            l = LAYERS[int(parts[1])]
            x1, y1, x2, y2, w = map(float, parts[2:7])
            trk = pcbnew.PCB_TRACK(b)
            trk.SetStart(pcbnew.VECTOR2I(fromMM(x1), fromMM(y1)))
            trk.SetEnd(pcbnew.VECTOR2I(fromMM(x2), fromMM(y2)))
            trk.SetWidth(fromMM(w))
            trk.SetLayer(l)
            trk.SetNet(cur_net)
            b.Add(trk)
            n_segs += 1
        elif parts[0] == "V" and cur_net:
            x, y = map(float, parts[1:3])
            v = pcbnew.PCB_VIA(b)
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetPosition(pcbnew.VECTOR2I(fromMM(x), fromMM(y)))
            v.SetWidth(fromMM(0.26))
            v.SetDrill(fromMM(0.15))
            v.SetNet(cur_net)
            b.Add(v)
            n_vias += 1

    print(f"Added {n_segs} segments, {n_vias} vias. Refilling zones...")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(str(PCB_PATH), b)
    print("Saved", PCB_PATH)

if __name__ == "__main__":
    main()

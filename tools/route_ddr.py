#!/usr/bin/env python3
"""Route all 68 LPDDR4X + DRAM_ZQ nets in hardware/rr_card/rr_card.kicad_pcb using tools/ddr_router.cpp.
Usage (KiCad Python):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/route_ddr.py
"""
import math, re, subprocess, sys
from collections import defaultdict
from pathlib import Path
import wx
_app = wx.App()
import pcbnew

ROOT = Path(__file__).resolve().parent.parent
HW = ROOT / "hardware" / "rr_card"
PCB_PATH = HW / "rr_card.kicad_pcb"
CPP_PATH = ROOT / "tools" / "ddr_router.cpp"
BIN_PATH = Path("/tmp/ddr_router")
SCENE_PATH = Path("/tmp/ddr_scene.txt")
OUT_PATH = Path("/tmp/ddr_routes.txt")

LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.B_Cu]
LAYER_MAP = {l: i for i, l in enumerate(LAYERS)}

def is_ddr(name: str) -> bool:
    return name.startswith("LPDDR4_") or name == "DRAM_ZQ"

def classify_net(name: str):
    """Returns (group, is_diff, width, neck_width). is_diff: 0=SE, 1=P, 2=N."""
    if name in ("DRAM_ZQ", "LPDDR4_RESETn"):
        return ("MISC", 0, 0.12, 0.095)
    m = re.match(r"^LPDDR4_([AB])_(CLK|DQS0|DQS1)_([PN])$", name)
    if m:
        ch, sig, pol = m.groups()
        return (f"DIFF_{ch}_{sig}", 1 if pol == "P" else 2, 0.12, 0.095)
    m = re.match(r"^LPDDR4_([AB])_(DQ(\d+)|DM([01]))$", name)
    if m:
        ch = m.group(1)
        if m.group(3) is not None:
            b = 0 if int(m.group(3)) < 8 else 1
        else:
            b = int(m.group(4))
        return (f"BYTE_{ch}{b}", 0, 0.14, 0.095)
    m = re.match(r"^LPDDR4_([AB])_(A\d|CKE0|CS0n|ODT0_CA)$", name)
    if m:
        ch = m.group(1)
        return (f"CA_{ch}", 0, 0.14, 0.095)
    return ("OTHER", 0, 0.14, 0.095)

def main():
    # 1. Compile router
    print("Compiling ddr_router.cpp...")
    subprocess.run(["clang++", "-O3", "-std=c++17", str(CPP_PATH), "-o", str(BIN_PATH)], check=True)

    # 2. Load board
    b = pcbnew.LoadBoard(str(PCB_PATH))
    toMM = pcbnew.ToMM
    fromMM = pcbnew.FromMM

    # Strip any existing DDR tracks/vias so script is idempotent
    to_remove = [t for t in b.GetTracks() if is_ddr(t.GetNetname())]
    for t in to_remove:
        b.Remove(t)
    if to_remove:
        print(f"Removed {len(to_remove)} existing DDR tracks/vias.")

    # Collect DDR net pads
    ddr_pads = defaultdict(list)
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        for p in fp.Pads():
            nn = p.GetNetname()
            if is_ddr(nn):
                l = 0 if p.IsOnLayer(pcbnew.F_Cu) else (3 if p.IsOnLayer(pcbnew.B_Cu) else 0)
                pos = p.GetPosition()
                sz = p.GetSize()
                ddr_pads[nn].append((ref, p.GetNumber(), l, toMM(pos.x), toMM(pos.y), max(toMM(sz.x), toMM(sz.y)) * 0.5))

    net_names = sorted(ddr_pads.keys())
    net_id_map = {nn: i for i, nn in enumerate(net_names)}

    # Build scene file
    lines = []
    # Pads (within window x in [13..51], y in [10..42])
    for fp in b.GetFootprints():
        for p in fp.Pads():
            pos = p.GetPosition()
            x, y = toMM(pos.x), toMM(pos.y)
            if not (13.0 <= x <= 51.0 and 10.0 <= y <= 42.0):
                continue
            lmask = 0
            for idx, l in enumerate(LAYERS):
                if p.IsOnLayer(l):
                    lmask |= (1 << idx)
            if lmask == 0:
                continue
            sz = p.GetSize()
            sx, sy = toMM(sz.x), toMM(sz.y)
            rot = p.GetOrientationDegrees()
            drill = toMM(p.GetDrillSize().x) if p.GetDrillSize().x > 0 else 0.0
            is_rnd = 1 if p.GetShape() in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL) else 0
            nn = p.GetNetname()
            nid = net_id_map[nn] if nn in net_id_map else -1
            lines.append(f"PAD {lmask} {x:.4f} {y:.4f} {sx:.4f} {sy:.4f} {rot:.2f} {drill:.4f} {is_rnd} {nid}")

    # Fixed vias and segments
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            pos = t.GetPosition()
            x, y = toMM(pos.x), toMM(pos.y)
            if not (13.0 <= x <= 51.0 and 10.0 <= y <= 42.0):
                continue
            d = toMM(t.GetWidth(pcbnew.F_Cu))
            dr = toMM(t.GetDrill())
            lines.append(f"VIA {x:.4f} {y:.4f} {d:.4f} {dr:.4f}")
        else:
            l = t.GetLayer()
            if l not in LAYER_MAP:
                continue
            s, e = t.GetStart(), t.GetEnd()
            x1, y1, x2, y2 = toMM(s.x), toMM(s.y), toMM(e.x), toMM(e.y)
            if max(x1, x2) < 13.0 or min(x1, x2) > 51.0 or max(y1, y2) < 10.0 or min(y1, y2) > 42.0:
                continue
            w = toMM(t.GetWidth())
            lines.append(f"SEG {LAYER_MAP[l]} {x1:.4f} {y1:.4f} {x2:.4f} {y2:.4f} {w:.4f}")

    # DDR nets
    for i, nn in enumerate(net_names):
        pads = ddr_pads[nn]
        assert len(pads) == 2, f"Expected 2 pads for {nn}, got {len(pads)}"
        # Order U1 first if present
        if pads[1][0] == "U1":
            pads = [pads[1], pads[0]]
        grp, is_diff, width, neck = classify_net(nn)
        pair_id = -1
        if is_diff == 1:
            n_name = nn[:-2] + "_N"
            pair_id = net_id_map[n_name]
        elif is_diff == 2:
            p_name = nn[:-2] + "_P"
            pair_id = net_id_map[p_name]
        p0, p1 = pads[0], pads[1]
        lines.append(f"NET {i} {nn} {grp} {is_diff} {pair_id} {width:.3f} {neck:.3f} "
                     f"{p0[2]} {p0[3]:.4f} {p0[4]:.4f} {p0[5]:.4f} "
                     f"{p1[2]} {p1[3]:.4f} {p1[4]:.4f} {p1[5]:.4f}")

    SCENE_PATH.write_text("\n".join(lines) + "\n")
    print(f"Wrote {SCENE_PATH} ({len(lines)} records). Running router...")

    # 3. Run router
    subprocess.run([str(BIN_PATH), str(SCENE_PATH), str(OUT_PATH)], check=True)

    # 4. Import routes into PCB
    net_objs = {b.FindNet(nn).GetNetname(): b.FindNet(nn) for nn in net_names}
    lengths = {}
    routed_flags = {}
    cur_net = None
    n_segs = n_vias = 0

    for line in OUT_PATH.read_text().splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "NET":
            cur_net = parts[1]
            routed_flags[cur_net] = (parts[2] == "1")
            lengths[cur_net] = float(parts[3])
        elif parts[0] == "S" and cur_net:
            l = LAYERS[int(parts[1])]
            x1, y1, x2, y2, w = map(float, parts[2:7])
            trk = pcbnew.PCB_TRACK(b)
            trk.SetStart(pcbnew.VECTOR2I(fromMM(x1), fromMM(y1)))
            trk.SetEnd(pcbnew.VECTOR2I(fromMM(x2), fromMM(y2)))
            trk.SetWidth(fromMM(w))
            trk.SetLayer(l)
            trk.SetNet(net_objs[cur_net])
            b.Add(trk)
            n_segs += 1
        elif parts[0] == "V" and cur_net:
            x, y = map(float, parts[1:3])
            v = pcbnew.PCB_VIA(b)
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetPosition(pcbnew.VECTOR2I(fromMM(x), fromMM(y)))
            v.SetWidth(fromMM(0.30))
            v.SetDrill(fromMM(0.15))
            v.SetNet(net_objs[cur_net])
            b.Add(v)
            n_vias += 1

    # Refill GND/power zones around all newly placed DDR vias
    filler = pcbnew.ZONE_FILLER(b)
    filler.Fill(b.Zones())
    pcbnew.SaveBoard(str(PCB_PATH), b)
    print(f"\nSaved {PCB_PATH}: added {n_segs} segments, {n_vias} vias.")

    # 5. Print length-matching summary
    print("\n=== LPDDR4X Length Summary ===")
    by_grp = defaultdict(list)
    for nn in net_names:
        grp = classify_net(nn)[0]
        by_grp[grp].append((nn, lengths.get(nn, 0.0), routed_flags.get(nn, False)))

    for grp in sorted(by_grp):
        items = by_grp[grp]
        ls = [x[1] for x in items if x[2]]
        spread = (max(ls) - min(ls)) if ls else 0.0
        ok_cnt = sum(1 for x in items if x[2])
        print(f"  {grp:12s}: {ok_cnt}/{len(items)} routed | min={min(ls) if ls else 0:.2f} max={max(ls) if ls else 0:.2f} spread={spread:.2f} mm")

if __name__ == "__main__":
    main()

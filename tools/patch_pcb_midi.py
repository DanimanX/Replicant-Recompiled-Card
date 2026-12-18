#!/usr/bin/env python3
"""Incrementally patch the already-routed 8-layer rr_card.kicad_pcb to add:
  - J7 (MIDI IN, 3.5mm TRS Type A) at (40.9, 5.5) rot=0
  - J8 (MIDI OUT, 3.5mm TRS Type A) at (52.15, 5.5) rot=0
  - Shift J4 (USB-C) -4.0 mm left to (29.5, 4.5) to make room on top edge
  - Move SW1 (POWER) to right side edge (54.8, 22.0) as right-angle SW_SPST_EVQP7A
  - Place MIDI IN/OUT circuit (U9 TLP2361, U10 SN74LVC1G17DBV, D1 1N4148WS, R23..R26, C130..C131)
    in the empty top-right zone (X=44..56, Y=14..27) and connect RK3566 U1 balls D37/B38 (UART8_M0).
Run inside kicad/kicad:10.0 Docker (or KiCad 10 Python).
"""
import math, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sch
import pcbnew

ROOT = Path(__file__).resolve().parent.parent
HW = ROOT / "hardware" / "rr_card"
PCB = HW / "rr_card.kicad_pcb"
NET = HW / "rr.net"
FD = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
if not FD.exists():
    FD = Path("/usr/share/kicad/footprints")

mm = pcbnew.FromMM
to_mm = pcbnew.ToMM


def main():
    subprocess.run(
        ["kicad-cli", "sch", "export", "netlist", str(HW / "rr_card.kicad_sch"), "-o", str(NET)],
        check=True,
    )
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

    board = pcbnew.LoadBoard(str(PCB))
    assert board is not None, "Failed to load PCB"

    netcache = {ni.GetNetname(): ni for ni in board.GetNetInfo().NetsByName().values()}

    def get_net(name):
        if not name:
            return board.FindNet(0)
        if name not in netcache:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            netcache[name] = ni
        return netcache[name]

    # 1. Update U1 balls D37 (MIDI_TX) and B38 (MIDI_RX) + clean outer-ring fanout stub for B38
    u1 = next(f for f in board.GetFootprints() if f.GetReference() == "U1")
    for p in u1.Pads():
        if p.GetNumber() == "D37":
            p.SetNet(get_net("MIDI_TX"))
        elif p.GetNumber() == "B38":
            p.SetNet(get_net("MIDI_RX"))
            bx, by = to_mm(p.GetPosition().x), to_mm(p.GetPosition().y)
            # Outer-ring fanout stub + POFV via pointing right (+X) into free corridor
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(mm(bx), mm(by)))
            t.SetEnd(pcbnew.VECTOR2I(mm(bx + 0.70), mm(by)))
            t.SetWidth(mm(0.10))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(get_net("MIDI_RX"))
            board.Add(t)
            v = pcbnew.PCB_VIA(board)
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetPosition(pcbnew.VECTOR2I(mm(bx + 0.70), mm(by)))
            v.SetWidth(mm(0.30))
            v.SetDrill(mm(0.15))
            v.SetNet(get_net("MIDI_RX"))
            board.Add(v)

    # 2. Remove old tracks/vias that directly served J4 (old pos 33.5, 4.5), SW1 (old pos 50.0, 4.0), and J1 (3P -> 2P)
    j4_nets = set(nets.get("J4", {}).values()) - {"GND"}
    sw1_nets = set(nets.get("SW1", {}).values()) - {"GND"}
    to_del = []
    for t in board.GetTracks():
        nn = t.GetNetname()
        is_via = t.GetClass() == "PCB_VIA"
        if is_via:
            x, y = to_mm(t.GetPosition().x), to_mm(t.GetPosition().y)
            layer = ""
        else:
            x1, y1 = to_mm(t.GetStart().x), to_mm(t.GetStart().y)
            x2, y2 = to_mm(t.GetEnd().x), to_mm(t.GetEnd().y)
            x, y = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            layer = t.GetLayerName()
        # Rip out J4 signal nets & SW1 PWRON completely so router reconnects with 0 dangling tracks
        if nn in j4_nets or nn in sw1_nets:
            to_del.append(t)
        # Also rip out old F.Cu/B.Cu GND stubs & vias that belonged to old J4 / SW1 along the top edge
        elif nn == "GND" and x > 24.0 and y < 12.2 and (is_via or layer in ("F.Cu", "B.Cu")):
            to_del.append(t)
        # Rip out old BAT_TS completely (no longer goes to J1) and BAT_N only near J1 (preserve U8 pin 62 fanout!)
        elif nn == "BAT_TS":
            to_del.append(t)
        elif nn == "BAT_N" and x > 45.0:
            to_del.append(t)
    print(f"Removing {len(to_del)} old J4/SW1/J1 tracks/vias")
    for t in to_del:
        board.Remove(t)

    # 3. Shift J4 left by 4.0 mm -> (29.5, 4.5)
    j4 = next(f for f in board.GetFootprints() if f.GetReference() == "J4")
    j4.SetPosition(pcbnew.VECTOR2I(mm(29.5), mm(4.5)))

    # 4. Replace SW1 with right-angle SW_SPST_EVQP7A at (54.8, 26.0) rot=90, and J1 with 2-pin JST-PH at (52.0, 44.0) rot=90
    old_sw1 = next(f for f in board.GetFootprints() if f.GetReference() == "SW1")
    board.Remove(old_sw1)
    old_j1 = next(f for f in board.GetFootprints() if f.GetReference() == "J1")
    board.Remove(old_j1)

    def load_and_place(ref, x, y, rot=0.0, back=False):
        fpid, val = comps[ref]
        lib, name = fpid.split(":")
        libdir = HW / "rr.pretty" if lib == "rr" else FD / f"{lib}.pretty"
        fp = pcbnew.FootprintLoad(str(libdir), name)
        assert fp is not None, f"Could not load footprint {fpid} from {libdir}"
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(ref)
        fp.SetValue(val)
        fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        board.Add(fp)
        if rot:
            fp.SetOrientationDegrees(rot)
        if back:
            fp.Flip(fp.GetPosition(), False)
        for p in fp.Pads():
            nn = nets.get(ref, {}).get(p.GetNumber())
            if nn:
                p.SetNet(get_net(nn))
        return fp

    load_and_place("SW1", 54.8, 26.0, rot=90.0)
    load_and_place("J1", 52.0, 44.0, rot=90.0)

    # 5. Identify newly added MIDI components and place them cleanly on F.Cu in top-right free zone
    existing = {f.GetReference() for f in board.GetFootprints()}
    new_refs = sorted(set(comps) - existing)
    print("Adding new MIDI components:", [(r, comps[r][1]) for r in new_refs])

    # Fixed placements (all clear of U2 X<=44.5, C69 @ 39.36,11.99, and right edge X=57.5)
    fixed = {
        "J7": (40.9, 5.5, 0.0),
        "J8": (52.15, 5.5, 0.0),
        "U9": (50.6, 18.6, 0.0),
        "D1": (48.0, 15.47, 0.0),
        "U10": (49.2, 24.5, 0.0),
    }

    # Passive placements keyed by (prefix, value) -> list of (x, y, rot)
    passive_slots = {
        ("R", "330R"): [(45.2, 15.0, 0.0)],
        ("R", "4.7k"): [(48.0, 21.3, 0.0)],
        ("R", "10R"): [(55.2, 15.46, 90.0)],
        ("R", "33R"): [(52.8, 15.46, 90.0)],
        ("C", "100nF"): [(51.2, 21.3, 0.0), (50.5, 28.0, 0.0)],
    }

    for ref in new_refs:
        val = comps[ref][1]
        if ref in fixed:
            x, y, rot = fixed[ref]
            load_and_place(ref, x, y, rot=rot)
        else:
            key = (ref[0], val)
            assert key in passive_slots and passive_slots[key], f"No slot for {ref} ({val})"
            x, y, rot = passive_slots[key].pop(0)
            load_and_place(ref, x, y, rot=rot)

    # 6. Refill GND planes (In1.Cu and In6.Cu)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(PCB))
    print(f"Saved patched PCB: {len(board.GetFootprints())} footprints, {len(netcache)} nets")


if __name__ == "__main__":
    main()

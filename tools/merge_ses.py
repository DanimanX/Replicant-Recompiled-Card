#!/usr/bin/env python3
"""Merge routed tracks & vias from a Freerouting .ses into rr_card.kicad_pcb WITHOUT wiping other nets!
Usage (KiCad Python): merge_ses.py <routed.ses> [target.kicad_pcb]
"""
import sys
from pathlib import Path
import wx
_app = wx.App()
import pcbnew

HW = Path(__file__).resolve().parent.parent / "hardware" / "rr_card"
ses_path = sys.argv[1]
pcb_path = Path(sys.argv[2]) if len(sys.argv) > 2 else (HW / "rr_card.kicad_pcb")

# 1. Load a fresh temporary copy and import the SES into it
tmp_b = pcbnew.LoadBoard(str(pcb_path))
ok = pcbnew.ImportSpecctraSES(tmp_b, ses_path)
print("ImportSpecctraSES into tmp:", ok)

# Collect all tracks/vias from tmp_b grouped by netname
new_tracks = []
ses_nets = set()
for t in tmp_b.GetTracks():
    nn = t.GetNetname()
    if not nn:
        continue
    ses_nets.add(nn)
    if t.GetClass() == "PCB_VIA":
        new_tracks.append(("V", nn, t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu), t.GetDrill()))
    else:
        new_tracks.append(("S", nn, t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetWidth()))

print(f"SES contains {len(new_tracks)} items across {len(ses_nets)} nets.")

# 2. Load the real board, remove old tracks ONLY for nets in ses_nets, then copy new_tracks in
b = pcbnew.LoadBoard(str(pcb_path))
removed = 0
for t in list(b.GetTracks()):
    if t.GetNetname() in ses_nets:
        b.Remove(t)
        removed += 1
print(f"Removed {removed} old items on those {len(ses_nets)} nets.")

added = 0
for item in new_tracks:
    net = b.FindNet(item[1])
    if not net:
        continue
    if item[0] == "V":
        _, nn, x, y, w, dr = item
        v = pcbnew.PCB_VIA(b)
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetPosition(pcbnew.VECTOR2I(x, y))
        v.SetWidth(w)
        v.SetDrill(dr)
        v.SetNet(net)
        b.Add(v)
    else:
        _, nn, l, x1, y1, x2, y2, w = item
        trk = pcbnew.PCB_TRACK(b)
        trk.SetStart(pcbnew.VECTOR2I(x1, y1))
        trk.SetEnd(pcbnew.VECTOR2I(x2, y2))
        trk.SetWidth(w)
        trk.SetLayer(l)
        trk.SetNet(net)
        b.Add(trk)
    added += 1

print(f"Added {added} merged items. Refilling zones...")
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(str(pcb_path), b)
print("Saved", pcb_path)

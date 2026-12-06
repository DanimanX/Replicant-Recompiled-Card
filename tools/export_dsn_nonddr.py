#!/usr/bin/env python3
"""Export a Specctra DSN of rr_card.kicad_pcb for Freerouting WITHOUT the LPDDR4X nets (they are routed by hand):
 - LPDDR4_* / DRAM_ZQ pads, vias and tracks lose their net in a temporary copy (they stay as obstacles),
 - a keep-out rule area over the U1-U2 corridor (F/In2/In3) keeps other nets out of it,
 - In1.Cu and In4.Cu are exported as power (plane) layers so Freerouting does not route signals there.
Usage (KiCad python): export_dsn_nonddr.py out.dsn"""
import sys, re
from pathlib import Path
import wx
_app = wx.App()
import pcbnew
HW = Path(__file__).resolve().parent.parent / "hardware" / "rr_card"
b = pcbnew.LoadBoard(str(HW / "rr_card.kicad_pcb"))
mm = pcbnew.FromMM
noneNet = pcbnew.NETINFO_ITEM(b, "")
n = 0
isddr = lambda s: s.startswith("LPDDR4_") or s == "DRAM_ZQ"
for fp in b.GetFootprints():
    for p in fp.Pads():
        if isddr(p.GetNetname()): p.SetNetCode(0); n += 1
for t in b.GetTracks():
    if isddr(t.GetNetname()): t.SetNetCode(0); n += 1
print("DDR items made netless:", n)
# keep-out corridor between U1 and U2 (signal layers F, In2, In3), temporary copy only
z = pcbnew.ZONE(b); z.SetIsRuleArea(True)
z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowZoneFills(False)
ls = pcbnew.LSET(); [ls.AddLayer(l) for l in (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu)]
z.SetLayerSet(ls)
ol = z.Outline(); ol.NewOutline()
for x, y in [(21.5, 25.5), (44.0, 25.5), (44.0, 31.5), (21.5, 31.5)]: ol.Append(mm(x), mm(y))
b.Add(z)
out = sys.argv[1]
print("export:", pcbnew.ExportSpecctraDSN(b, out))
t = Path(out).read_text()
for layer in ("In1.Cu", "In4.Cu"):
    t, k = re.subn(r"\(layer %s\s*\(type signal\)" % re.escape(layer), "(layer %s\n      (type power)" % layer, t)
    print(layer, "-> power:", k)
Path(out).write_text(t)

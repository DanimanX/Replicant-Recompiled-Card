#!/usr/bin/env python3
"""Import a Freerouting .ses into rr_card.kicad_pcb, then strip the router's tracks on the LPDDR4X nets (they must be routed by hand
with length matching / controlled impedance), keeping only the fan-out vias, refill zones and save.
Usage: kicad python: import_ses.py <routed.ses>"""
import sys
from pathlib import Path
import wx
_app = wx.App()
import pcbnew
HW = Path(__file__).resolve().parent.parent / "hardware" / "rr_card"
board = pcbnew.LoadBoard(str(HW / "rr_card.kicad_pcb"))
print("import:", pcbnew.ImportSpecctraSES(board, sys.argv[1]))
pads = {(p.GetPosition().x, p.GetPosition().y) for f in board.GetFootprints() for p in f.Pads()}
def is_ddr(n): return n.startswith("LPDDR4_") or n.startswith("DRAM_")
removed = 0
for t in list(board.GetTracks()):
    if not is_ddr(t.GetNetname()): continue
    if t.Type() == pcbnew.PCB_VIA_T:
        if (t.GetPosition().x, t.GetPosition().y) in pads: continue
    board.Remove(t); removed += 1
print("removed DDR router items:", removed)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(str(HW / "rr_card.kicad_pcb"))

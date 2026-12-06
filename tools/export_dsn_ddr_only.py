#!/usr/bin/env python3
"""Export a Specctra DSN of rr_card.kicad_pcb with ONLY the 68 LPDDR4X + DRAM_ZQ nets routable:
 - All non-DDR pads, vias, and tracks are made netless (fixed obstacles) so Freerouting never touches them.
 - In1.Cu and In4.Cu are marked as (type power) so Freerouting never routes signals on the GND planes.
 - DDR track width is set to 0.11 mm (safe neck-down through 0.65 mm BGA via channels) with 0.102 mm clearance;
   corridor segments can be widened to 0.14 mm / 0.12 mm and length-tuned afterward.
Usage (KiCad Python): export_dsn_ddr_only.py out.dsn [width_mm]
"""
import re, sys
from pathlib import Path
import wx
_app = wx.App()
import pcbnew

HW = Path(__file__).resolve().parent.parent / "hardware" / "rr_card"
b = pcbnew.LoadBoard(str(HW / "rr_card.kicad_pcb"))
mm = pcbnew.FromMM
width_mm = float(sys.argv[2]) if len(sys.argv) > 2 else 0.11

def is_ddr(s: str) -> bool:
    return s.startswith("LPDDR4_") or s == "DRAM_ZQ"

# Remove any existing DDR tracks/vias
for t in list(b.GetTracks()):
    if is_ddr(t.GetNetname()):
        b.Remove(t)

# Make all non-DDR pads, tracks, and vias netless so they remain fixed obstacles
n_fixed = 0
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetCode() != 0 and not is_ddr(p.GetNetname()):
            p.SetNetCode(0)
            n_fixed += 1
for t in b.GetTracks():
    if t.GetNetCode() != 0 and not is_ddr(t.GetNetname()):
        t.SetNetCode(0)
        n_fixed += 1
print(f"Non-DDR items locked as fixed obstacles: {n_fixed}")

# Set default netclass to DDR routing width + 0.102 mm clearance + 0.30/0.15 mm via
ds = b.GetDesignSettings()
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetTrackWidth(mm(width_mm))
nc.SetClearance(mm(0.102))
nc.SetViaDiameter(mm(0.30))
nc.SetViaDrill(mm(0.15))

out = sys.argv[1]
print("ExportSpecctraDSN:", pcbnew.ExportSpecctraDSN(b, out))

t = Path(out).read_text()
# Protect In1.Cu and In4.Cu GND planes
for layer in ("In1.Cu", "In4.Cu"):
    t, k = re.subn(r"\(layer %s\s*\(type signal\)" % re.escape(layer),
                   "(layer %s\n      (type power)" % layer, t)
    print(f"  {layer} -> power: {k}")

# Ensure all net classes in DSN use the chosen width & clearance (override any 0.14 mm that blocks BGA escape)
w_um = int(round(width_mm * 1000))
clr_um = 102
t = re.sub(r"\(width \d+(?:\.\d+)?\)", f"(width {w_um})", t)
t = re.sub(r"\(clearance \d+(?:\.\d+)?\)", f"(clearance {clr_um})", t)

Path(out).write_text(t)
print(f"Wrote {out} (DDR width={width_mm} mm, clearance=0.102 mm)")

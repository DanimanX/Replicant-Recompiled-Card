#!/usr/bin/env python3
"""Write the JLCPCB 6-layer 1.0 mm stack-up (as supplied by the project owner, code JLC06101H-1080 variant chosen by the project owner (thin 0.0764 mm outer prepreg) -- NOT independently verified)
into rr_card.kicad_pcb and add the LPDDR4X net classes to rr_card.kicad_pro.  Edits the files in place (keeps the routing)."""
import json, re
from pathlib import Path
HW = Path(__file__).resolve().parent.parent / "hardware" / "rr_card"
pcb = HW / "rr_card.kicad_pcb"
t = pcb.read_text()
def cu(n, th): return f'\t\t\t(layer "{n}"\n\t\t\t\t(type "copper")\n\t\t\t\t(thickness {th})\n\t\t\t)\n'
def di(i, typ, th, er): return (f'\t\t\t(layer "dielectric {i}"\n\t\t\t\t(type "{typ}")\n\t\t\t\t(thickness {th})\n\t\t\t\t(material "FR4")\n'
                                f'\t\t\t\t(epsilon_r {er})\n\t\t\t\t(loss_tangent 0.02)\n\t\t\t)\n')
stack = ('\t\t(stackup\n\t\t\t(layer "F.SilkS"\n\t\t\t\t(type "Top Silk Screen")\n\t\t\t)\n\t\t\t(layer "F.Paste"\n\t\t\t\t(type "Top Solder Paste")\n\t\t\t)\n'
         '\t\t\t(layer "F.Mask"\n\t\t\t\t(type "Top Solder Mask")\n\t\t\t\t(thickness 0.01)\n\t\t\t\t(material "Solder Mask")\n\t\t\t\t(epsilon_r 3.8)\n\t\t\t\t(loss_tangent 0.02)\n\t\t\t)\n'
         + cu("F.Cu", 0.035) + di(1, "prepreg", 0.0764, 4.1) + cu("In1.Cu", 0.0152) + di(2, "core", 0.28, 4.6)
         + cu("In2.Cu", 0.0152) + di(3, "prepreg", 0.11, 4.1) + cu("In3.Cu", 0.0152) + di(4, "core", 0.28, 4.6)
         + cu("In4.Cu", 0.0152) + di(5, "prepreg", 0.0764, 4.1) + cu("B.Cu", 0.035)
         + '\t\t\t(layer "B.Mask"\n\t\t\t\t(type "Bottom Solder Mask")\n\t\t\t\t(thickness 0.01)\n\t\t\t\t(material "Solder Mask")\n\t\t\t\t(epsilon_r 3.8)\n\t\t\t\t(loss_tangent 0.02)\n\t\t\t)\n'
         '\t\t\t(layer "B.Paste"\n\t\t\t\t(type "Bottom Solder Paste")\n\t\t\t)\n\t\t\t(layer "B.SilkS"\n\t\t\t\t(type "Bottom Silk Screen")\n\t\t\t)\n'
         '\t\t\t(copper_finish "ENIG")\n\t\t\t(dielectric_constraints no)\n\t\t)\n')
t = re.sub(r"\t\t\(stackup.*?\n\t\t\)\n", "", t, flags=re.S)       # drop an existing stackup, if any
t = t.replace("\t(setup\n", "\t(setup\n" + stack, 1)
pcb.write_text(t)
pro = HW / "rr_card.kicad_pro"
d = json.loads(pro.read_text())
base = d["net_settings"]["classes"][0]
def cls(name, w, gap=None):
    c = dict(base); c["name"] = name; c["track_width"] = w; c["clearance"] = 0.1
    if gap: c["diff_pair_width"] = w; c["diff_pair_gap"] = gap
    return c
d["net_settings"]["classes"] = [base, cls("DDR_SE", 0.14), cls("DDR_DIFF", 0.12, 0.13), cls("Power", 0.15)]
pats = [("DDR_DIFF", "LPDDR4_*_CLK_*"), ("DDR_DIFF", "LPDDR4_*_DQS*"), ("DDR_SE", "LPDDR4_*_DQ*"), ("DDR_SE", "LPDDR4_*_DM*"),
        ("DDR_SE", "LPDDR4_*_A*"), ("DDR_SE", "LPDDR4_*_CKE*"), ("DDR_SE", "LPDDR4_*_CS*"), ("DDR_SE", "LPDDR4_*_ODT*")] + \
       [("Power", n) for n in ("VCC_3V3", "VCC_1V1", "VCC_1V8", "VDDQ_0V6", "VCCA_0V9", "VCCA_1V8", "VSYS", "VBAT", "VDD_CPU", "VDD_LOGIC", "USB_VBUS", "VCC_SD")]
d["net_settings"]["netclass_patterns"] = [{"netclass": c, "pattern": q} for c, q in pats]
pro.write_text(json.dumps(d, indent=2))
print("stack-up + DDR net classes written")

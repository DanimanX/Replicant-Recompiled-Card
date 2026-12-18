#!/usr/bin/env python3
"""Simple parametric VRML bodies (box + solder-ball layer) for the custom BGA/QFN footprints and link them in the .kicad_mod files."""
from pathlib import Path
HW = Path(__file__).resolve().parent.parent / "hardware" / "rr_card"
MODELS = {  # footprint: (w, d, body_h, ball_h, body rgb, ball rgb)
    "FCCSP-565_15.5x14.4mm_P0.4-0.65mm": (15.5, 14.4, 0.75, 0.22, (0.08, 0.08, 0.09), (0.75, 0.75, 0.78)),
    "TFBGA-200_10x14.5mm_Layout10x20_P0.8x0.65mm": (10.0, 14.5, 0.80, 0.20, (0.08, 0.08, 0.09), (0.75, 0.75, 0.78)),
    "QFN-68-1EP_7x7mm_P0.35mm_EP5.49x5.49mm": (7.0, 7.0, 0.85, 0.05, (0.08, 0.08, 0.09), (0.75, 0.75, 0.78)),
}

def box(w, d, z0, h, rgb):
    x, y = w / 2, d / 2
    v = [(-x, -y, z0), (x, -y, z0), (x, y, z0), (-x, y, z0), (-x, -y, z0 + h), (x, -y, z0 + h), (x, y, z0 + h), (-x, y, z0 + h)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return (f"Shape {{ appearance Appearance {{ material Material {{ diffuseColor {rgb[0]} {rgb[1]} {rgb[2]} specularColor 0.3 0.3 0.3 shininess 0.3 }} }}\n"
            f"  geometry IndexedFaceSet {{ coord Coordinate {{ point [ {', '.join('%g %g %g' % p for p in v)} ] }}\n"
            f"    coordIndex [ {', '.join(' '.join(map(str, q)) + ' -1' for q in f)} ] }} }}\n")

def wifi_model():
    # Approximate package heights for the supplier's 1.55 mm envelope.
    def part(x, y, w, d, h, color, z=0.6):
        return f"Transform {{ translation {x} {y} 0 children [ " + box(w, d, z, h, color) + "] }\n"

    gold, black, silver = (0.94, 0.69, 0.22), (0.06, 0.07, 0.08), (0.75, 0.76, 0.72)
    body = "#VRML V2.0 utf8\n" + box(12.3, 13, 0, 0.6, (0.025, 0.26, 0.13))
    body += part(-1.2, 1.4, 5, 5, 0.83, black) + part(3.3, -2.4, 2.5, 3.2, 0.95, silver)
    for x, ys in ((-5.85, [5.3, 2.5, -1, -3.5]), (5.85, [-4.3, -2.2])):
        for y in ys:
            body += part(x, y, 0.6, 1.3, 0.02, gold)
    for x, y in [(-4.5, 3), (-4.5, 1), (-4.5, -1), (-3, -3), (-1.5, -3),
                 (1.9, 3), (1.9, 1), (3.4, 3), (3.4, 1), (4.9, 3), (4.9, 1)]:
        body += part(x, y, 0.65, 1.2, 0.45, silver)
        body += part(x, y, 0.65, 0.75, 0.47, black)
    (HW / "3dmodels/BL-R8188EU1.wrl").write_text(body)


wifi_model()
for name, (w, d, bh, ballh, brgb, srgb) in MODELS.items():
    (HW / "3dmodels" / f"{name}.wrl").write_text("#VRML V2.0 utf8\n" + box(w - 0.1, d - 0.1, ballh, bh, brgb) + box(w - 0.6, d - 0.6, 0, ballh, srgb))
    p = HW / "rr.pretty" / f"{name}.kicad_mod"
    t = p.read_text()
    if "(model " in t:
        continue
    model = (f'\t(model "${{KIPRJMOD}}/3dmodels/{name}.wrl"\n\t\t(offset (xyz 0 0 0))\n\t\t(scale (xyz 0.3937 0.3937 0.3937))\n'
             f'\t\t(rotate (xyz 0 0 0))\n\t)\n')
    i = t.rstrip().rfind(")")
    p.write_text(t[:i] + model + t[i:])
print("ok")

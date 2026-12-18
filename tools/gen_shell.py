#!/usr/bin/env python3
"""Generate watertight 3D-printable STL cartridge shells for Replicant Recompiled Card (RR Card v0.7)
using manifold3d CSG, matching hardware/shell/rr_card_shell.scad and hardware/rr_card/rr_card.kicad_pcb.

Outputs:
  - hardware/shell/rr_card_shell_front.stl (Front half with Replicant Star + RR CARD engraving)
  - hardware/shell/rr_card_shell_back.stl  (Rear half with LiPo 503035 bay, cooling vents & cutouts)
  - hardware/shell/rr_card_shell_pair.stl  (Both halves side-by-side ready for slicing)
"""
import math, struct
from pathlib import Path
import numpy as np
import manifold3d as m3d

OUT = Path(__file__).resolve().parent.parent / "hardware" / "shell"

# External Cartridge Dimensions (mm) — Analogue Pocket compatible
# Updated for 705068 LiPo (7.0 x 50 x 68 mm, 2500-2800 mAh) + 2x top-edge 3.5mm TRS MIDI IN/OUT
CART_W       = 60.5
UPPER_W      = 73.0   # Rear upper bay width (centered; 15 mm narrower than 88 mm Pocket)
SIDE_WING    = (UPPER_W - CART_W) / 2.0  # 6.25 mm wing on each side of rear upper bay
CART_LOWER_H = 26.0
CART_UPPER_H = 53.0
CART_TOTAL_H = CART_LOWER_H + CART_UPPER_H  # 79.0 mm (keeps PCB top-edge connectors flush!)
CART_LOWER_T = 7.8
CART_UPPER_T = 19.6   # Rear bulge: PCB (1.2) + 3.5mm TRS (5.0) + 705068 LiPo (7.0) + walls
WALL         = 1.35
FLOOR_T      = 1.6

BAT_L, BAT_W = 68.0, 50.0
BAT_X0, BAT_Y0 = (CART_W - BAT_L) / 2.0, 26.5  # -3.75, 26.5 (horizontal 705068)
RIB_H = 3.0

def box(x, y, z, dx, dy, dz):
    return m3d.Manifold.cube([dx, dy, dz], False).translate([x, y, z])

def cyl(x, y, z, d, h, segs=32):
    return m3d.Manifold.cylinder(h, d / 2.0, d / 2.0, segs, False).translate([x, y, z])

def replicant_star_solid(cx, cy, z0, depth, r_out=10.0, r_in=2.3, r_diag=5.8):
    # Primary 4-point star
    pts1 = [
        (0, r_out), (-r_in, r_in), (-r_out, 0), (-r_in, -r_in),
        (0, -r_out), (r_in, -r_in), (r_out, 0), (r_in, r_in),
    ]
    # Secondary diagonal 4-point star (rotated 45 deg, CCW)
    c45 = math.sqrt(0.5)
    ri2 = r_in * 0.75
    raw2 = [
        (0, r_diag), (-ri2, ri2), (-r_diag, 0), (-ri2, -ri2),
        (0, -r_diag), (ri2, -ri2), (r_diag, 0), (ri2, ri2),
    ]
    pts2 = [(px * c45 - py * c45, px * c45 + py * c45) for px, py in raw2]
    cs1 = m3d.CrossSection([np.array(pts1, dtype=np.float64)])
    cs2 = m3d.CrossSection([np.array(pts2, dtype=np.float64)])
    star_cs = cs1 + cs2
    # Center diamond cutout (creates crisp Replicant prism core, CCW)
    core = m3d.CrossSection([np.array([(0, 2.2), (-1.3, 0), (0, -2.2), (1.3, 0)], dtype=np.float64)])
    star_cs = star_cs - core
    return m3d.Manifold.extrude(star_cs, depth).translate([cx, cy, z0])

# Clean vector block strokes for engraving "RR CARD" on the outer front face (mirrored in X)
GLYPHS = {
    "R": [((0,0),(0,1)), ((0,1),(0.75,1)), ((0.75,1),(0.95,0.82)), ((0.95,0.82),(0.95,0.62)),
          ((0.95,0.62),(0.75,0.48)), ((0.75,0.48),(0,0.48)), ((0.50,0.48),(0.98,0))],
    "C": [((0.95,0.85),(0.75,1)), ((0.75,1),(0.22,1)), ((0.22,1),(0,0.78)), ((0,0.78),(0,0.22)),
          ((0,0.22),(0.22,0)), ((0.22,0),(0.75,0)), ((0.75,0),(0.95,0.15))],
    "A": [((0,0),(0.48,1)), ((0.48,1),(0.96,0)), ((0.20,0.34),(0.76,0.34))],
    "D": [((0,0),(0,1)), ((0,1),(0.68,1)), ((0.68,1),(0.96,0.76)), ((0.96,0.76),(0.96,0.24)),
          ((0.96,0.24),(0.68,0)), ((0.68,0),(0,0))],
    " ": [],
}

def stroke_text_solid(text, cx, cy, z0, height, stroke_w, depth, mirror_x=True):
    char_w = height * 0.68
    gap = height * 0.24
    total_w = len(text) * char_w + max(0, len(text) - 1) * gap
    x_cur = -total_w / 2.0
    parts = []
    for ch in text:
        for (x1, y1), (x2, y2) in GLYPHS.get(ch, []):
            ax, ay = x_cur + x1 * char_w, y1 * height
            bx, by = x_cur + x2 * char_w, y2 * height
            if mirror_x:
                ax, bx = -ax, -bx
            dx, dy = bx - ax, by - ay
            L = math.hypot(dx, dy)
            if L < 1e-6:
                continue
            ang = math.degrees(math.atan2(dy, dx))
            seg = m3d.Manifold.cube([L + stroke_w, stroke_w, depth], False)
            seg = seg.translate([-stroke_w / 2.0, -stroke_w / 2.0, 0.0])
            seg = seg.rotate([0.0, 0.0, ang])
            seg = seg.translate([cx + ax, cy + ay, z0])
            parts.append(seg)
        x_cur += char_w + gap
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if parts else m3d.Manifold()

def half_shell(is_front=True):
    half_low = CART_LOWER_T / 2.0  # 3.9 mm
    back_t   = CART_UPPER_T - half_low  # 10.7 mm total rear thickness
    step_z   = 0.0 if is_front else (back_t - half_low)  # 6.8 mm rear bulge behind Pocket lip
    mate_z   = half_low if is_front else back_t

    if is_front:
        # Front half stays 60.5 mm wide so it slides cleanly inside the Analogue Pocket's 61 mm slot rails!
        body = box(0, 0, 0, CART_W, CART_TOTAL_H, half_low)
    else:
        # Rear half: mating plane at z = back_t (15.7 mm).
        #   - Inner 60.5 mm core (z = step_z..back_t) mates flush with front half inside the 61 mm slot rails.
        #   - Rear 73.0 mm upper battery bay (z = 0..step_z, strictly BEHIND the Pocket's back face!)
        #     has solid closed side wings so it never collides with the Pocket's 61 mm slot walls!
        body = box(0, 0, step_z, CART_W, CART_TOTAL_H, half_low) + \
               box(-SIDE_WING, CART_LOWER_H - 1.0, 0, UPPER_W, CART_UPPER_H + 1.0, step_z + 0.5)

    # Cavity & cutout floor Z (leaves FLOOR_T wall on outer face)
    cav_low_z = FLOOR_T if is_front else (step_z + FLOOR_T)
    cav_up_z  = FLOOR_T

    if is_front:
        upper_cav = box(WALL, CART_LOWER_H - 1.0, cav_up_z, CART_W - 2 * WALL, CART_TOTAL_H - (CART_LOWER_H - 1.0) - FLOOR_T, 18.0)
        sw1_cut   = box(CART_W - WALL - 1.0, 47.5, mate_z - 3.6, WALL + 2.0, 8.0, 4.0)
    else:
        # Wide 70.3 mm battery cavity in z = FLOOR_T .. step_z - FLOOR_T (closed front wing walls!),
        # plus 57.8 mm PCB cavity all the way up to mate_z.
        upper_cav = (
            box(-SIDE_WING + WALL, CART_LOWER_H - 1.0, FLOOR_T, UPPER_W - 2 * WALL, CART_TOTAL_H - (CART_LOWER_H - 1.0) - FLOOR_T, step_z - 2 * FLOOR_T) +
            box(WALL, CART_LOWER_H - 1.0, FLOOR_T, CART_W - 2 * WALL, CART_TOTAL_H - (CART_LOWER_H - 1.0) - FLOOR_T, 18.0)
        )
        sw1_cut = box(CART_W - WALL - 1.0, 47.5, mate_z - 4.2, SIDE_WING + WALL + 2.5, 8.0, 4.6)

    cuts = [
        # Inner PCB cavity (lower portion inside tongue + full deep upper cavity)
        box(WALL, 12.0, cav_low_z, CART_W - 2 * WALL, CART_LOWER_H - 12.0 + 1.0, 18.0),
        upper_cav,
        # Bottom 32-pin gold edge finger opening (J5)
        box(3.5, -0.5, cav_low_z, CART_W - 7.0, 13.0, 12.0),
        # Top edge microSD slot (J6: pcb_x = 14.0 -> shell_x = 15.5) + finger crescent
        box(7.5, CART_TOTAL_H - FLOOR_T - 1.0, mate_z - 3.0, 16.0, FLOOR_T + 2.0, 3.5),
        cyl(0, 0, 0, 9.0, 3.0, 24).rotate([90, 0, 0]).translate([15.5, CART_TOTAL_H + 1.2, mate_z - 1.5]),
        # Top edge USB-C charging/debug port (J4: pcb_x = 29.5 -> shell_x = 31.0)
        box(25.8, CART_TOTAL_H - FLOOR_T - 1.0, mate_z - 4.4, 10.4, FLOOR_T + 2.0, 4.8),
        # Top edge 3.5mm TRS MIDI IN (J7: pcb_x = 40.9 -> shell_x = 42.4)
        cyl(0, 0, 0, 6.4, FLOOR_T + 2.5, 28).rotate([-90, 0, 0]).translate([42.4, CART_TOTAL_H - FLOOR_T - 1.0, mate_z - 3.7]),
        # Top edge 3.5mm TRS MIDI OUT (J8: pcb_x = 52.15 -> shell_x = 53.65)
        cyl(0, 0, 0, 6.4, FLOOR_T + 2.5, 28).rotate([-90, 0, 0]).translate([53.65, CART_TOTAL_H - FLOOR_T - 1.0, mate_z - 3.7]),
        # Right side POWER button opening (SW1: pcb_y = 26.0 -> shell_y = 51.5)
        sw1_cut,
        # M2.5 screw bosses through-holes
        cyl(7.0, 35.5, -0.5, 2.6 if is_front else 2.1, 22.0, 28),
        cyl(CART_W - 7.0, 35.5, -0.5, 2.6 if is_front else 2.1, 22.0, 28),
    ]

    if is_front:
        # Engrave Replicant Star + "RR CARD" + grip ribs into outer front face (z = 0)
        cuts.append(replicant_star_solid(CART_W / 2.0, 62.5, -0.05, 0.70, 10.2, 2.3, 5.8))
        cuts.append(stroke_text_solid("RR CARD", CART_W / 2.0, 43.0, -0.05, 5.6, 1.05, 0.70, mirror_x=True))
        for gy in (18.0, 21.0, 24.0):
            cuts.append(box(12.0, gy, -0.05, CART_W - 24.0, 1.1, 0.60))
    else:
        # Rear half: rear cooling vents over RK3566/LPDDR4X + upper side vents
        for i in range(5):
            cuts.append(box(15.25 + i * 7.0, 44.0, -0.5, 2.2, 22.0, FLOOR_T + 1.0))
        for i in range(3):
            cuts.append(box(-SIDE_WING - 0.5, 34.0 + i * 6.0, FLOOR_T + 1.5, WALL + 1.2, 2.4, back_t - FLOOR_T - 3.5))
            cuts.append(box(CART_W + SIDE_WING - WALL - 0.7, 34.0 + i * 6.0, FLOOR_T + 1.5, WALL + 1.2, 2.4, back_t - FLOOR_T - 3.5))

    shell = body - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)

    if not is_front:
        # Add 4 L-shaped LiPo 503035 retention ribs inside rear upper bay
        c = 0.3
        ribs = []
        for cx in (0, 1):
            for cy in (0, 1):
                x = BAT_X0 - c - 1.2 + cx * (BAT_L + 2 * c + 1.2)
                y = BAT_Y0 - c - 1.2 + cy * (BAT_W + 2 * c + 1.2)
                ribs.append(box(x, y + (-4.8 if cy else 0.0), FLOOR_T, 1.2, 6.0, RIB_H))
                ribs.append(box(x + (-4.8 if cx else 0.0), y, FLOOR_T, 6.0, 1.2, RIB_H))
        shell = shell + m3d.Manifold.batch_boolean(ribs, m3d.OpType.Add)

    return shell

def write_binary_stl(manifold: m3d.Manifold, path: Path, header_text: str):
    mesh = manifold.to_mesh()
    verts = np.asarray(mesh.vert_properties, dtype=np.float32)[:, :3]
    tris = np.asarray(mesh.tri_verts, dtype=np.int32)
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    normals = np.cross(v1 - v0, v2 - v0)
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    normals /= norms

    with path.open("wb") as f:
        hdr = header_text.encode("ascii")[:80].ljust(80, b"\x00")
        f.write(hdr)
        f.write(struct.pack("<I", len(tris)))
        rec = np.zeros(len(tris), dtype=[
            ("n", "<f4", (3,)), ("v0", "<f4", (3,)), ("v1", "<f4", (3,)), ("v2", "<f4", (3,)), ("attr", "<u2")
        ])
        rec["n"] = normals
        rec["v0"] = v0
        rec["v1"] = v1
        rec["v2"] = v2
        f.write(rec.tobytes())
    print(f"Wrote {path.name}: {len(tris)} tris, volume={manifold.volume()/1000:.2f} cm3, status={manifold.status()}")

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    front = half_shell(is_front=True)
    # Mirror rear half in X for print-bed orientation (interior-up, flips over PCB at assembly)
    back = half_shell(is_front=False).mirror([1.0, 0.0, 0.0]).translate([CART_W, 0.0, 0.0])
    pair = front + back.translate([CART_W + 18.0, 0.0, 0.0])

    write_binary_stl(front, OUT / "rr_card_shell_front.stl", "RR Card v0.9 Front Shell - By DanimanX")
    write_binary_stl(back,  OUT / "rr_card_shell_back.stl",  "RR Card v0.9 Back Shell (705068 + MIDI) - By DanimanX")
    write_binary_stl(pair,  OUT / "rr_card_shell_pair.stl",  "RR Card v0.9 Front+Back Shells - By DanimanX")

if __name__ == "__main__":
    main()

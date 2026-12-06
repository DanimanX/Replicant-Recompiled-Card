#!/usr/bin/env python3
"""Render a 360-degree 3D animated GIF (docs/media/pocket_inserted.gif) showing the
Replicant Recompiled Card (real front + back STL shells) inserted into an Analogue Pocket!
Uses manifold3d + numpy + PIL.
"""
import math, shutil, struct, subprocess
from pathlib import Path
import numpy as np
import manifold3d as m3d
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SHELL_DIR = ROOT / "hardware" / "shell"
MEDIA_DIR = ROOT / "docs" / "media"


def load_binary_stl(path: Path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    dtype = np.dtype([("n", "<f4", (3,)), ("v0", "<f4", (3,)), ("v1", "<f4", (3,)), ("v2", "<f4", (3,)), ("attr", "<u2")])
    arr = np.frombuffer(data, dtype=dtype, offset=84, count=n)
    return np.stack([arr["v0"], arr["v1"], arr["v2"]], axis=1).astype(np.float64)


def manifold_to_tris(m: m3d.Manifold):
    mesh = m.to_mesh()
    verts = np.asarray(mesh.vert_properties, dtype=np.float64)[:, :3]
    tris = np.asarray(mesh.tri_verts, dtype=np.int32)
    return verts[tris]


def box(x, y, z, dx, dy, dz):
    return m3d.Manifold.cube([dx, dy, dz], False).translate([x, y, z])


def cyl(x, y, z, d, h, segs=24):
    return m3d.Manifold.cylinder(h, d / 2.0, d / 2.0, segs, False).translate([x, y, z])


def rounded_box_xy(w, h, t, r=5.0, segs=12):
    """Extrude a 2D rounded rectangle [0..w] x [0..h] along Z = 0..t."""
    pts = []
    corners = [(w - r, h - r, 0), (r, h - r, 90), (r, r, 180), (w - r, r, 270)]
    for cx, cy, a0 in corners:
        for k in range(segs + 1):
            ang = math.radians(a0 + 90.0 * k / segs)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    cs = m3d.CrossSection([np.array(pts, dtype=np.float64)])
    return m3d.Manifold.extrude(cs, t)


def build_pocket_parts():
    """Accurate Analogue Pocket dimensions: 88.0 x 149.0 x 22.0 mm (centered in X around 44.0).
    Coordinate frame:
      X: 0 .. 88.0 mm (left to right looking at front screen)
      Y: 0 .. 149.0 mm (bottom to top)
      Z: 0 .. 22.0 mm (back face = 0, front screen = +22.0 mm)
    Rear cartridge slot bay: X = 13.5 .. 74.5 (61 mm wide), Y = 110.0 .. 149.0 (open back),
    recessed 8.0 mm into the back face (Z = 0 .. 8.0 mm), plus lower enclosed slot Y = 85..112.
    """
    PW, PH, PT = 88.0, 149.0, 22.0

    # Rounded matte-black Analogue Pocket body
    body = rounded_box_xy(PW, PH, PT, r=5.5, segs=10)
    # Recessed cartridge bay on rear (Z = 0..8.0, Y = 110..150, X = 13.5..74.5)
    bay_cut = box(13.5, 110.0, -0.5, 61.0, 40.5, 8.5)
    # Inner enclosed lower slot behind rear lip (Y = 84..112, Z = 1.6..9.6)
    slot_cut = box(13.5, 84.0, 1.6, 61.0, 28.0, 8.0)
    # Subtle front screen glass bezel recess
    scr_cut = box(6.0, 68.0, PT - 0.6, 76.0, 72.0, 1.0)
    # Rear case screw holes (4 corners on back face Z=0)
    screws = m3d.Manifold.batch_boolean([
        cyl(7.0, 10.0, -0.5, 3.0, 2.0, 16),
        cyl(PW - 7.0, 10.0, -0.5, 3.0, 2.0, 16),
        cyl(7.0, 80.0, -0.5, 3.0, 2.0, 16),
        cyl(PW - 7.0, 80.0, -0.5, 3.0, 2.0, 16),
    ], m3d.OpType.Add)
    body = body - (bay_cut + slot_cut + scr_cut + screws)

    # Active 3.5" LCD glass panel (glowing retro cyberpunk teal)
    screen = box(9.5, 72.5, PT - 0.55, 69.0, 62.0, 0.45)

    # Controls on front face (+Z = 22.0) + L/R triggers on upper corners
    ctrl = []
    # D-Pad (left, centered at X=21, Y=41)
    ctrl.append(box(17.5, 31.0, PT - 0.2, 7.0, 20.0, 2.2))
    ctrl.append(box(11.0, 37.5, PT - 0.2, 20.0, 7.0, 2.2))
    # 4 Face buttons (right, diamond around X=66, Y=41)
    for bx, by in [(66.0, 49.0), (74.0, 41.0), (66.0, 33.0), (58.0, 41.0)]:
        ctrl.append(cyl(bx, by, PT - 0.2, 8.2, 2.2, 24))
    # Analogue Home + Start + Select (bottom center)
    ctrl.append(cyl(44.0, 16.0, PT - 0.2, 6.2, 1.4, 24))
    ctrl.append(cyl(33.5, 16.0, PT - 0.2, 3.8, 1.3, 20))
    ctrl.append(cyl(54.5, 16.0, PT - 0.2, 3.8, 1.3, 20))
    # Shoulder L/R triggers cleanly framing the cartridge slot
    ctrl.append(box(1.5, 134.0, 2.0, 10.5, 13.0, 9.0))
    ctrl.append(box(PW - 12.0, 134.0, 2.0, 10.5, 13.0, 9.0))
    # Side power + volume buttons (left side)
    ctrl.append(box(-0.8, 62.0, 9.0, 1.5, 14.0, 4.0))
    controls = m3d.Manifold.batch_boolean(ctrl, m3d.OpType.Add)

    return [
        (manifold_to_tris(body),     (30, 33, 42),   0.20),  # Matte dark Analogue Pocket shell
        (manifold_to_tris(controls), (50, 55, 68),   0.28),  # Graphite buttons & L/R triggers
        (manifold_to_tris(screen),   (16, 185, 205), 0.55),  # Lit 3.5" LCD screen
    ]


def rot_matrix(rx_deg, ry_deg, rz_deg):
    rx, ry, rz = map(math.radians, (rx_deg, ry_deg, rz_deg))
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def render_scene(parts, w=540, h=640, rx=-14, ry=0, rz=0, scale_fill=0.80):
    all_v = np.concatenate([p[0] for p in parts], axis=0)
    mn = all_v.reshape(-1, 3).min(axis=0)
    mx = all_v.reshape(-1, 3).max(axis=0)
    ctr = (mn + mx) * 0.5
    rad = np.linalg.norm(mx - mn) * 0.5
    R = rot_matrix(rx, ry, rz).T

    L1 = np.array([0.45, 0.55, 0.70]); L1 /= np.linalg.norm(L1)
    L2 = np.array([-0.75, 0.25, 0.60]); L2 /= np.linalg.norm(L2)
    L3 = np.array([0.30, -0.80, 0.50]); L3 /= np.linalg.norm(L3)

    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (8, 6, 18)
    zbuf = np.full((h, w), -1e18, dtype=np.float64)

    cam_dist = rad * 4.5
    f = (min(w, h) * scale_fill) / (2.0 * rad) * cam_dist

    for tris, (br, bg, bb), spec_k in parts:
        V = (tris - ctr) @ R
        N = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])
        nl = np.linalg.norm(N, axis=1, keepdims=True)
        nl[nl == 0] = 1.0
        N /= nl

        z_cam = cam_dist - V[:, :, 2]
        sx = w * 0.5 + (V[:, :, 0] * f) / z_cam
        sy = h * 0.5 - (V[:, :, 1] * f) / z_cam

        nd1 = np.clip(np.abs(N @ L1), 0, 1)
        nd2 = np.clip(N @ L2, 0, 1)
        nd3 = np.clip(N @ L3, 0, 1)
        spec = np.power(np.clip(N[:, 2], 0, 1), 16) * spec_k

        col = np.zeros((len(V), 3), dtype=np.float64)
        col[:, 0] = br * (0.30 + 0.85 * nd1) + 12.0 * nd2 + 45.0 * nd3 + 180.0 * spec
        col[:, 1] = bg * (0.30 + 0.85 * nd1) + 45.0 * nd2 + 12.0 * nd3 + 210.0 * spec
        col[:, 2] = bb * (0.30 + 0.85 * nd1) + 65.0 * nd2 + 35.0 * nd3 + 230.0 * spec
        col = np.clip(col, 0, 255).astype(np.uint8)

        for i in range(len(V)):
            x0, x1, x2 = sx[i, 0], sx[i, 1], sx[i, 2]
            y0, y1, y2 = sy[i, 0], sy[i, 1], sy[i, 2]
            minx = max(0, int(math.floor(min(x0, x1, x2))))
            maxx = min(w - 1, int(math.ceil(max(x0, x1, x2))))
            miny = max(0, int(math.floor(min(y0, y1, y2))))
            maxy = min(h - 1, int(math.ceil(max(y0, y1, y2))))
            if minx > maxx or miny > maxy:
                continue
            denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(denom) < 1e-6:
                continue
            xs = np.arange(minx, maxx + 1, dtype=np.float64) + 0.5
            ys = np.arange(miny, maxy + 1, dtype=np.float64) + 0.5
            X, Y = np.meshgrid(xs, ys)
            w0 = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / denom
            w1 = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / denom
            w2 = 1.0 - w0 - w1
            mask = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            if not np.any(mask):
                continue
            z_interp = w0 * V[i, 0, 2] + w1 * V[i, 1, 2] + w2 * V[i, 2, 2]
            sub_z = zbuf[miny:maxy+1, minx:maxx+1]
            upd = mask & (z_interp > sub_z)
            if np.any(upd):
                sub_z[upd] = z_interp[upd]
                img[miny:maxy+1, minx:maxx+1][upd] = col[i]
    return Image.fromarray(img)


def main():
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    parts = build_pocket_parts()

    # Load real RR Card front & back shells and insert into Analogue Pocket rear slot!
    front = load_binary_stl(SHELL_DIR / "rr_card_shell_front.stl")
    back  = load_binary_stl(SHELL_DIR / "rr_card_shell_back.stl")

    # Assemble cartridge in its own local frame: front face +Z = 3.9, back rear bulge -Z = -15.7
    front_asm = front.copy()
    front_asm[:, :, 0] = 60.5 - front_asm[:, :, 0]
    front_asm[:, :, 2] = 3.9 - front_asm[:, :, 2]
    back_asm = back.copy()
    back_asm[:, :, 2] = back_asm[:, :, 2] - 15.7
    cart = np.concatenate([front_asm, back_asm], axis=0)

    # Position cartridge cleanly inside Analogue Pocket rear slot:
    #   X centered on Pocket X=44.0 (cart core width 60.5 -> offset +13.75 mm)
    #   Y bottom inserted at Y=86.0 (lower 26mm tongue inside rear lip, upper bay rises to Y=165.0)
    #   Z front face of cart sits flush at Z=7.9 inside the 8.0mm deep slot (offset +4.0 mm),
    #     so the 73mm rear battery bay starts at Z = -0.0 mm (flush against Pocket's flat rear face, ZERO clipping!)
    cart[:, :, 0] += (88.0 - 60.5) / 2.0
    cart[:, :, 1] += 86.0
    cart[:, :, 2] += 4.0

    # Highlighted 3.5mm TRS MIDI jack collars protruding on top of the cartridge at Y = 165.0
    j1_c = m3d.Manifold.cylinder(2.2, 2.6, 2.6, 24, False).rotate([-90, 0, 0]).translate([13.75 + 60.5 - 43.3, 164.5, 4.0 - 2.5])
    j2_c = m3d.Manifold.cylinder(2.2, 2.6, 2.6, 24, False).rotate([-90, 0, 0]).translate([13.75 + 60.5 - 53.8, 164.5, 4.0 - 2.5])
    jacks_tris = manifold_to_tris(j1_c + j2_c)

    parts.append((cart, (82, 58, 142), 0.30))         # Cyberpunk purple/indigo RR Card shell
    parts.append((jacks_tris, (0, 215, 240), 0.55))   # Highlighted cyan TRS MIDI jack collars

    frames_dir = Path("/tmp/rr_pocket_frames")
    frames_dir.mkdir(parents=True, exist_ok=True)
    # 36-frame smooth 360-deg spin starting from rear-3/4 view so the inserted RR Card is front and center!
    for i in range(36):
        ang = 150 + i * 10
        im = render_scene(parts, w=480, h=560, rx=-15, ry=ang, rz=0, scale_fill=0.82)
        im.save(frames_dir / f"p_{i:02d}.png")

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        subprocess.run([
            ffmpeg, "-y", "-framerate", "14",
            "-i", str(frames_dir / "p_%02d.png"),
            "-vf", "split[s0][s1];[s0]palettegen=max_colors=128[p];[s1][p]paletteuse=dither=bayer",
            str(MEDIA_DIR / "pocket_inserted.gif"),
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        pil_frames = [Image.open(frames_dir / f"p_{i:02d}.png").convert("P", palette=Image.ADAPTIVE, colors=128) for i in range(36)]
        pil_frames[0].save(MEDIA_DIR / "pocket_inserted.gif", save_all=True, append_images=pil_frames[1:], duration=71, loop=0, optimize=True)
    print("Saved docs/media/pocket_inserted.gif (36 frames)")


if __name__ == "__main__":
    main()

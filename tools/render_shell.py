#!/usr/bin/env python3
"""Render clean shaded 3D previews (PNG + animated spin GIF) of the RR Card 3D cartridge shells."""
import math, struct, subprocess
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SHELL_DIR = ROOT / "hardware" / "shell"
MEDIA_DIR = ROOT / "docs" / "media"

def load_binary_stl(path: Path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    dtype = np.dtype([("n", "<f4", (3,)), ("v0", "<f4", (3,)), ("v1", "<f4", (3,)), ("v2", "<f4", (3,)), ("attr", "<u2")])
    arr = np.frombuffer(data, dtype=dtype, offset=84, count=n)
    verts = np.stack([arr["v0"], arr["v1"], arr["v2"]], axis=1).astype(np.float64)
    return verts

def rot_matrix(rx_deg, ry_deg, rz_deg):
    rx, ry, rz = map(math.radians, (rx_deg, ry_deg, rz_deg))
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx

def render_mesh(tris, w=640, h=640, rx=20, ry=0, rz=0, scale_fill=0.76, base_rgb=(28, 30, 46)):
    # Center mesh
    mn = tris.reshape(-1, 3).min(axis=0)
    mx = tris.reshape(-1, 3).max(axis=0)
    ctr = (mn + mx) * 0.5
    rad = np.linalg.norm(mx - mn) * 0.5
    V = (tris - ctr) @ rot_matrix(rx, ry, rz).T

    # Compute face normals after rotation
    e1 = V[:, 1] - V[:, 0]
    e2 = V[:, 2] - V[:, 0]
    N = np.cross(e1, e2)
    nl = np.linalg.norm(N, axis=1, keepdims=True)
    nl[nl == 0] = 1.0
    N /= nl

    # Orthographic-perspective projection
    cam_dist = rad * 4.2
    z_cam = cam_dist - V[:, :, 2]
    f = (min(w, h) * scale_fill) / (2.0 * rad) * cam_dist
    sx = w * 0.5 + (V[:, :, 0] * f) / z_cam
    sy = h * 0.5 - (V[:, :, 1] * f) / z_cam

    # Lighting: key light (warm white) + cyan rim + magenta fill
    L1 = np.array([0.45, 0.55, 0.70]); L1 /= np.linalg.norm(L1)
    L2 = np.array([-0.75, 0.25, 0.60]); L2 /= np.linalg.norm(L2)
    L3 = np.array([0.30, -0.80, 0.50]); L3 /= np.linalg.norm(L3)

    nd1 = np.clip(np.abs(N @ L1), 0, 1)
    nd2 = np.clip(N @ L2, 0, 1)
    nd3 = np.clip(N @ L3, 0, 1)
    spec = np.power(np.clip(N[:, 2], 0, 1), 16) * 0.28

    # Highlight engraved recesses on front face (z close to 3.9 - 0.65) with subtle Cyan glow
    # Compute face centroids in model space before rotation? Easier: use face normal + slightly higher contrast
    col = np.zeros((len(V), 3), dtype=np.float64)
    br, bg, bb = base_rgb
    col[:, 0] = br * (0.28 + 0.90 * nd1) + 0.0 * nd2 + 105.0 * nd3 + 190.0 * spec
    col[:, 1] = bg * (0.28 + 0.90 * nd1) + 135.0 * nd2 + 20.0 * nd3 + 225.0 * spec
    col[:, 2] = bb * (0.28 + 0.90 * nd1) + 165.0 * nd2 + 80.0 * nd3 + 245.0 * spec
    # Tint engraved recess bottoms on the front shell (+Z ~ 3.2..3.3 mm in assembled coords) bright Replicant Cyan!
    face_z = tris[:, :, 2].mean(axis=1)
    recess = (face_z > 3.10) & (face_z < 3.40) & (tris[:, :, 1].mean(axis=1) > 15.0)
    col[recess] = [0.0, 235.0, 255.0]
    col = np.clip(col, 0, 255).astype(np.uint8)

    # Dark Cyberpunk background
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (8, 5, 18)
    zbuf = np.full((h, w), -1e18, dtype=np.float64)

    # Rasterize triangles (fast vectorized bounding box)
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
    front = load_binary_stl(SHELL_DIR / "rr_card_shell_front.stl")
    back  = load_binary_stl(SHELL_DIR / "rr_card_shell_back.stl")

    # Assemble cartridge (flip front so outer engraved face points +Z, back behind it)
    front_asm = front.copy()
    front_asm[:, :, 0] = 60.5 - front_asm[:, :, 0]
    front_asm[:, :, 2] = 3.9 - front_asm[:, :, 2]
    # Back shell placed behind front shell (back_t = 15.7 mm for 705068 LiPo + MIDI TRS)
    back_asm = back.copy()
    back_asm[:, :, 2] = back_asm[:, :, 2] - 15.7

    assembled = np.concatenate([front_asm, back_asm], axis=0)

    # 1. Static dual preview: Front (outer engraved face) + Back (outer vented face) side-by-side
    img_f = render_mesh(assembled, w=640, h=640, rx=-14, ry=24, rz=0, scale_fill=0.82)
    img_b = render_mesh(assembled, w=640, h=640, rx=-14, ry=204, rz=0, scale_fill=0.82)
    combo = Image.new("RGB", (1280, 640), (8, 5, 18))
    combo.paste(img_f, (0, 0))
    combo.paste(img_b, (640, 0))
    combo.save(MEDIA_DIR / "shell_preview_v09.png")
    print("Saved docs/media/shell_preview_v09.png")

    # 2. 36-frame 360-deg spin GIF of the assembled 3D cartridge
    frames_dir = Path("/tmp/rr_shell_frames")
    frames_dir.mkdir(parents=True, exist_ok=True)
    for i in range(36):
        ang = i * 10
        im = render_mesh(assembled, w=512, h=512, rx=-16, ry=ang, rz=0, scale_fill=0.80)
        im.save(frames_dir / f"s_{i:02d}.png")
    import shutil
    ffmpeg = "/opt/homebrew/bin/ffmpeg" if Path("/opt/homebrew/bin/ffmpeg").exists() else shutil.which("ffmpeg")
    if ffmpeg:
        subprocess.run([
            ffmpeg, "-y", "-framerate", "14",
            "-i", str(frames_dir / "s_%02d.png"),
            "-vf", "split[s0][s1];[s0]palettegen=max_colors=128[p];[s1][p]paletteuse=dither=bayer",
            str(MEDIA_DIR / "shell_spin_v09.gif")
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        pil_frames = [Image.open(frames_dir / f"s_{i:02d}.png").convert("P", palette=Image.ADAPTIVE, colors=128) for i in range(36)]
        pil_frames[0].save(MEDIA_DIR / "shell_spin_v09.gif", save_all=True, append_images=pil_frames[1:], duration=71, loop=0, optimize=True)
    print("Saved docs/media/shell_spin_v09.gif")

if __name__ == "__main__":
    main()

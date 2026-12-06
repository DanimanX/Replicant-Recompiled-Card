#!/usr/bin/env python3
"""
Generate docs/media/usage_walkthrough.gif explaining how to use the
Replicant Recompiled Card Analogue Pocket openFPGA core + minimal RK3566 Linux image
and PortMaster-style .sh launcher menu.
"""
import os
import subprocess
import tempfile
from PIL import Image, ImageDraw, ImageFont

W, H = 960, 540
BG       = (10, 18, 30)
PANEL    = (16, 30, 48)
HEADER   = (18, 42, 70)
CYAN     = (0, 216, 255)
CYAN_DIM = (24, 96, 130)
TEXT     = (232, 244, 255)
MUTED    = (138, 164, 190)
GREEN    = (32, 224, 96)
AMBER    = (240, 168, 32)
RED      = (216, 56, 56)
BLUE     = (40, 108, 220)
POCKET_BODY = (32, 36, 44)
POCKET_EDGE = (62, 70, 84)
BTN_IDLE    = (52, 58, 70)
BTN_ACTIVE  = (0, 216, 255)

def load_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/noto/NotoSansMono-Bold.ttf" if bold else "/usr/share/fonts/noto/NotoSansMono-Regular.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

F_TITLE = load_font(22, bold=True)
F_H2    = load_font(16, bold=True)
F_BODY  = load_font(13, bold=False)
F_SMALL = load_font(11, bold=False)
F_TINY  = load_font(10, bold=True)

def new_canvas(step_num, step_title, subtitle):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # Outer frame
    d.rectangle([6, 6, W - 7, H - 7], outline=CYAN_DIM, width=2)
    # Top bar
    d.rectangle([14, 14, W - 15, 68], fill=HEADER, outline=CYAN_DIM, width=1)
    # Step pill
    d.rounded_rectangle([24, 24, 118, 56], radius=6, fill=CYAN)
    d.text((35, 31), f"STEP {step_num}/4", fill=(8, 16, 28), font=F_H2)
    d.text((134, 21), step_title, fill=TEXT, font=F_TITLE)
    d.text((134, 48), subtitle, fill=MUTED, font=F_SMALL)
    # Progress dots
    for i in range(1, 5):
        cx = W - 120 + (i - 1) * 24
        col = CYAN if i == step_num else (40, 64, 92)
        d.ellipse([cx - 6, 35, cx + 6, 47], fill=col)
    return img, d

def draw_pocket(d, x, y, screen_img=None, active_btns=(), cart_inserted=1.0):
    """Draw a stylized Analogue Pocket with cartridge at top and interactive buttons."""
    pw, ph = 290, 420
    # Cartridge sticking out top
    cart_y = int(y - 34 + (1.0 - cart_inserted) * -36)
    d.rounded_rectangle([x + 62, cart_y, x + pw - 62, y + 20], radius=6, fill=(22, 46, 74), outline=CYAN, width=2)
    d.text((x + 86, cart_y + 8), "RR CARD RK3566", fill=CYAN, font=F_TINY)
    # Pocket body
    d.rounded_rectangle([x, y, x + pw, y + ph], radius=18, fill=POCKET_BODY, outline=POCKET_EDGE, width=3)
    # Screen bezel
    sx, sy, sw, sh = x + 21, y + 22, 248, 186
    d.rounded_rectangle([sx - 6, sy - 6, sx + sw + 6, sy + sh + 6], radius=8, fill=(12, 14, 18), outline=(72, 80, 96), width=2)
    if screen_img is not None:
        scaled = screen_img.resize((sw, sh), Image.Resampling.BILINEAR)
        d._image.paste(scaled, (sx, sy))
    else:
        d.rectangle([sx, sy, sx + sw, sy + sh], fill=(8, 14, 24))
    # D-Pad
    dx, dy = x + 66, y + 286
    d.rectangle([dx - 12, dy - 34, dx + 12, dy + 34], fill=BTN_IDLE, outline=POCKET_EDGE)
    d.rectangle([dx - 34, dy - 12, dx + 34, dy + 12], fill=BTN_IDLE, outline=POCKET_EDGE)
    if "UP" in active_btns:
        d.rectangle([dx - 10, dy - 32, dx + 10, dy - 10], fill=BTN_ACTIVE)
    if "DOWN" in active_btns:
        d.rectangle([dx - 10, dy + 10, dx + 10, dy + 32], fill=BTN_ACTIVE)
    # ABXY
    abxy = {
        "Y": (x + 190, y + 286),
        "X": (x + 218, y + 258),
        "B": (x + 218, y + 314),
        "A": (x + 246, y + 286),
    }
    for name, (bx, by) in abxy.items():
        col = BTN_ACTIVE if name in active_btns else BTN_IDLE
        d.ellipse([bx - 13, by - 13, bx + 13, by + 13], fill=col, outline=POCKET_EDGE, width=2)
        d.text((bx - 4, by - 6), name, fill=(10, 18, 30) if name in active_btns else TEXT, font=F_TINY)
    # Select / Analogue / Start
    for name, bx in [("SEL", x + 98), ("HOME", x + 145), ("STA", x + 192)]:
        col = BTN_ACTIVE if name in active_btns else BTN_IDLE
        d.rounded_rectangle([bx - 18, y + 372, bx + 18, y + 388], radius=6, fill=col, outline=POCKET_EDGE)
        d.text((bx - 10, y + 375), name, fill=(10, 18, 30) if name in active_btns else MUTED, font=F_TINY)

def draw_fpga_standby_screen(cart_ok, uart_ok, bt_ok, pulse):
    im = Image.new("RGB", (320, 240), (8, 16, 28))
    d = ImageDraw.Draw(im)
    d.rectangle([2, 2, 317, 237], outline=CYAN, width=2)
    d.rectangle([12, 10, 307, 32], fill=(16, 40, 64))
    d.text((48, 15), "RR CARD FPGA BRIDGE", fill=CYAN, font=F_BODY)
    boxes = [
        (36,  "CART",   GREEN if cart_ok else RED),
        (124, "UART",   GREEN if uart_ok else AMBER),
        (212, "BT1120", GREEN if bt_ok   else BLUE),
    ]
    for bx, label, col in boxes:
        d.rectangle([bx, 68, bx + 72, 100], fill=col)
        d.text((bx + 12, 78), label, fill=(8, 14, 22), font=F_SMALL)
    # Animated scan bar
    d.rectangle([40, 124, 280, 134], fill=(24, 36, 54))
    px = 40 + int((pulse % 1.0) * 190)
    d.rectangle([px, 124, px + 50, 134], fill=CYAN)
    # Color bars
    cols = [(224,224,224), (224,224,0), (0,224,224), (0,224,0), (224,0,224), (224,0,0), (0,0,224)]
    for i, c in enumerate(cols):
        d.rectangle([20 + i * 40, 166, 60 + i * 40, 218], fill=c)
    return im

def draw_launcher_screen(selected_idx, launching=False):
    im = Image.new("RGB", (320, 240), (10, 18, 30))
    d = ImageDraw.Draw(im)
    d.rectangle([2, 2, 317, 237], outline=CYAN, width=2)
    d.rectangle([6, 6, 313, 28], fill=HEADER)
    d.text((12, 11), "REPLICANT RECOMPILED", fill=CYAN, font=F_SMALL)
    d.rectangle([232, 9, 308, 25], fill=(13, 58, 34), outline=GREEN)
    d.text((240, 12), "POCKET:OK", fill=GREEN, font=F_TINY)
    # List panel
    d.rectangle([6, 34, 178, 210], fill=PANEL, outline=(31, 59, 92))
    d.text((12, 38), "PORTS (3)", fill=MUTED, font=F_TINY)
    games = [
        ("Daytona Recomp", "Racing", "DaytonaRecomp.sh"),
        ("Super Mario 64", "Platformer", "SM64.sh"),
        ("Hello Recomp",   "Template", "HelloRecomp.sh"),
    ]
    for i, (title, _, _) in enumerate(games):
        ry = 56 + i * 24
        if i == selected_idx:
            d.rectangle([10, ry, 174, ry + 20], fill=(0, 88, 122), outline=CYAN)
            d.text((14, ry + 5), f"> {title}", fill=(255, 255, 255), font=F_TINY)
        else:
            d.text((20, ry + 5), title, fill=TEXT, font=F_TINY)
    # Details panel
    d.rectangle([184, 34, 313, 210], fill=PANEL, outline=(31, 59, 92))
    t, g, s = games[selected_idx]
    d.text((190, 40), t, fill=CYAN, font=F_TINY)
    d.text((190, 62), f"GENRE: {g}", fill=TEXT, font=F_TINY)
    d.text((190, 80), f"SCRIPT:", fill=MUTED, font=F_TINY)
    d.text((190, 94), s, fill=GREEN, font=F_TINY)
    d.text((190, 120), "ARM64 Native Port", fill=TEXT, font=F_TINY)
    d.text((190, 134), "Mali-G52 GLES", fill=MUTED, font=F_TINY)
    if launching:
        d.rectangle([60, 100, 260, 146], fill=(10, 32, 54), outline=CYAN, width=2)
        d.text((76, 117), f"Launching {s}...", fill=CYAN, font=F_SMALL)
    # Footer
    d.rectangle([6, 214, 313, 232], fill=HEADER)
    d.text((12, 218), "[UP/DN] Select  [A] Launch  [SEL+STA] Exit", fill=TEXT, font=F_TINY)
    return im

def draw_game_screen(t_phase, exiting=False):
    im = Image.new("RGB", (320, 240), (14, 24, 52))
    d = ImageDraw.Draw(im)
    # Retro 3D racing/platform horizon demo
    d.rectangle([0, 0, 320, 110], fill=(24, 62, 138))
    d.rectangle([0, 110, 320, 240], fill=(30, 110, 52))
    # Road trapezoid
    d.polygon([(130, 110), (190, 110), (290, 240), (30, 240)], fill=(48, 52, 62))
    # Animated center dashes
    for k in range(5):
        z = ((k * 0.22 + t_phase) % 1.0)
        y1 = int(112 + z * z * 125)
        y2 = int(112 + min(1.0, z + 0.08) ** 2 * 125)
        d.line([(160, y1), (160, y2)], fill=(255, 224, 64), width=max(2, int(z * 6)))
    # HUD
    d.rectangle([8, 8, 166, 30], fill=(10, 18, 30), outline=CYAN)
    d.text((14, 14), "MALI-G52  60 FPS", fill=GREEN, font=F_TINY)
    d.rectangle([208, 8, 312, 30], fill=(10, 18, 30), outline=CYAN)
    d.text((216, 14), "BT.1120 480p", fill=CYAN, font=F_TINY)
    if exiting:
        d.rectangle([38, 92, 282, 148], fill=(12, 24, 42), outline=AMBER, width=2)
        d.text((62, 106), "SELECT + START / MENU", fill=AMBER, font=F_SMALL)
        d.text((64, 124), "Returning to rr-launcher...", fill=TEXT, font=F_TINY)
    return im

def main():
    frames = []

    # ---- SCENE 1: Prepare the 2 microSD cards (24 frames) ----
    for i in range(24):
        img, d = new_canvas(1, "PREPARE MICROSD CARDS", "Flash minimal Linux image to RR Card SD & copy openFPGA core to Pocket SD")
        # Left box: Pocket SD
        d.rounded_rectangle([32, 92, 456, 396], radius=10, fill=PANEL, outline=CYAN, width=2)
        d.text((52, 108), "1. ANALOGUE POCKET microSD", fill=CYAN, font=F_H2)
        lines1 = [
            "Copy pocket-core/dist/ to SD root:",
            "",
            "  /Cores/DanimanX.RRCard/",
            "    |- bitstream.rbf_r  (Cyclone V)",
            "    |- core.json  (cartridge_adapter: 0)",
            "    |- video.json (640x480 @ 60 Hz)",
            "    |- audio.json (48 kHz I2S)",
            "    |- interact.json (Menu / Reset)",
            "  /Platforms/rrcard.json",
        ]
        for idx, ln in enumerate(lines1):
            col = GREEN if "bitstream" in ln else (TEXT if ln.startswith("  ") else MUTED)
            d.text((52, 142 + idx * 24), ln, fill=col, font=F_BODY)

        # Right box: RR Card SD
        d.rounded_rectangle([504, 92, 928, 396], radius=10, fill=PANEL, outline=GREEN, width=2)
        d.text((524, 108), "2. RR CARD microSD (sdcard.img)", fill=GREEN, font=F_H2)
        lines2 = [
            "Flash arm/output/images/sdcard.img:",
            "",
            "  [p1] RR_BOOT  (FAT32): Image + DTB",
            "  [p2] rootfs   (ext4) : BusyBox + Mesa",
            "                         SDL2 + rr-launcher",
            "  [p3] RR_PORTS (FAT32): Drop .sh ports!",
            "       |- control.txt  (PortMaster shim)",
            "       |- SM64.sh      + sm64/port.json",
            "       |- DaytonaRecomp.sh",
        ]
        for idx, ln in enumerate(lines2):
            col = AMBER if "RR_PORTS" in ln or ".sh" in ln else (TEXT if ln.startswith("  ") else MUTED)
            d.text((524, 142 + idx * 24), ln, fill=col, font=F_BODY)

        # Bottom tip bar with subtle animated highlight
        bar_col = CYAN if (i // 6) % 2 == 0 else CYAN_DIM
        d.rounded_rectangle([32, 420, 928, 506], radius=8, fill=HEADER, outline=bar_col, width=2)
        d.text((56, 438), "Plug RR Card into Analogue Pocket cartridge slot -> Launch openFPGA Core -> RRCard", fill=TEXT, font=F_H2)
        d.text((56, 468), "The RK3566 boots minimal Linux in seconds and streams 640x480@60Hz over BT.1120.", fill=MUTED, font=F_BODY)
        frames.append(img)

    # ---- SCENE 2: Boot & 32-pin Hardware Handshake (28 frames) ----
    for i in range(28):
        img, d = new_canvas(2, "FPGA BRIDGE & LINUX BOOT", "Cyclone V shows live hardware status until RK3566 starts BT.1120 video")
        cart_ins = min(1.0, i / 5.0)
        cart_ok = i >= 6
        uart_ok = i >= 13
        bt_ok   = i >= 21
        scr = draw_fpga_standby_screen(cart_ok, uart_ok, bt_ok, i / 12.0)
        draw_pocket(d, 56, 102, screen_img=scr, cart_inserted=cart_ins)

        # Right side: 32-pin live bus telemetry
        d.rounded_rectangle([396, 98, 928, 496], radius=10, fill=PANEL, outline=CYAN_DIM, width=2)
        d.text((420, 116), "32-PIN CARTRIDGE BUS HANDSHAKE", fill=CYAN, font=F_H2)

        stages = [
            ("1. CART_VALID (Pin 31)", "RK3566 powered & kernel booted", cart_ok),
            ("2. UART2 1 Mbaud (Pins 2, 26)", "rr_ctrl.v <-> rr-launcher (RR_HELLO / ACK)", uart_ok),
            ("3. BT.1120 16-bit (Pins 6-22)", "VOP2 640x480 @ 25.2 MHz -> M10K line buffer", bt_ok),
            ("4. I2S3 Audio (Pins 23-25)", "ALSA 48 kHz 16-bit -> Pocket 12.288 MHz DAC", bt_ok),
        ]
        for idx, (title, desc, ok) in enumerate(stages):
            ry = 160 + idx * 78
            col = GREEN if ok else (70, 86, 108)
            d.rounded_rectangle([420, ry, 904, ry + 62], radius=8, fill=(14, 24, 40), outline=col, width=2)
            d.ellipse([436, ry + 20, 456, ry + 40], fill=GREEN if ok else AMBER)
            d.text((472, ry + 12), title, fill=TEXT, font=F_H2)
            d.text((472, ry + 36), desc, fill=MUTED, font=F_SMALL)
        frames.append(img)

    # ---- SCENE 3: Minimal PortMaster-Style Launcher Menu (30 frames) ----
    for i in range(30):
        img, d = new_canvas(3, "PORTMASTER-STYLE LAUNCHER MENU", "rr-launcher renders 640x480 UI on /dev/fb0 and scans /ports/*.sh")
        if i < 10:
            sel, btns, launch = 0, (), False
        elif i < 14:
            sel, btns, launch = 1, ("DOWN",), False
        elif i < 22:
            sel, btns, launch = 1, (), False
        else:
            sel, btns, launch = 1, ("A",), True

        scr = draw_launcher_screen(sel, launching=launch)
        draw_pocket(d, 56, 102, screen_img=scr, active_btns=btns)

        d.rounded_rectangle([396, 98, 928, 496], radius=10, fill=PANEL, outline=CYAN_DIM, width=2)
        d.text((420, 116), "HOW PORTMASTER .SH GAMES LAUNCH", fill=CYAN, font=F_H2)
        notes = [
            ("Menu Navigation", "Pocket D-Pad + A sent via UART2 (RR_INPUT)"),
            ("Zero-Bloat UI", "Direct /dev/fb0 software renderer (boots <4s)"),
            ("PortMaster Compatible", "Exports controlfolder, RR_CARD=1, SDL2 KMSDRM"),
            ("Virtual Gamepad", "Creates Linux /dev/uinput controller automatically"),
        ]
        for idx, (k, v) in enumerate(notes):
            ry = 158 + idx * 58
            d.text((424, ry), f"* {k}:", fill=GREEN if (launch and idx >= 2) else CYAN, font=F_H2)
            d.text((442, ry + 22), v, fill=TEXT, font=F_BODY)

        d.rounded_rectangle([420, 404, 904, 476], radius=6, fill=(8, 16, 28), outline=GREEN if launch else CYAN_DIM)
        d.text((434, 416), "$ sh /ports/SM64.sh", fill=GREEN, font=F_BODY)
        d.text((434, 440), "  SDL_VIDEODRIVER=kmsdrm  SDL_AUDIODRIVER=alsa", fill=MUTED, font=F_SMALL)
        frames.append(img)

    # ---- SCENE 4: Native ARM64 Game Running + Return to Menu (30 frames) ----
    for i in range(30):
        img, d = new_canvas(4, "PLAY RECOMPILED ARM64 GAMES", "Native Mali-G52 GLES/Vulkan output to Pocket + instant return to menu")
        exiting = i >= 20
        btns = ("SEL", "STA") if exiting else (("A",) if (i // 4) % 2 == 0 else ("UP",))
        scr = draw_game_screen(i * 0.08, exiting=exiting)
        draw_pocket(d, 56, 102, screen_img=scr, active_btns=btns)

        d.rounded_rectangle([396, 98, 928, 496], radius=10, fill=PANEL, outline=CYAN_DIM, width=2)
        d.text((420, 116), "LIVE GAMEPLAY PIPELINE", fill=CYAN, font=F_H2)
        pipe = [
            ("VIDEO", "Mali-G52 -> VOP2 BT.1120 -> Cyclone V -> Pocket LCD", CYAN),
            ("AUDIO", "ALSA default -> I2S3 48kHz -> Pocket Speaker/DAC", GREEN),
            ("INPUT", "Pocket + Dock -> UART2 -> /dev/uinput Gamepad", AMBER),
        ]
        for idx, (tag, desc, col) in enumerate(pipe):
            ry = 160 + idx * 66
            d.rounded_rectangle([420, ry, 904, ry + 52], radius=6, fill=(14, 24, 40), outline=col, width=2)
            d.text((436, ry + 16), tag, fill=col, font=F_H2)
            d.text((510, ry + 18), desc, fill=TEXT, font=F_SMALL)

        box_col = AMBER if exiting else CYAN_DIM
        d.rounded_rectangle([420, 376, 904, 476], radius=8, fill=(24, 22, 16) if exiting else HEADER, outline=box_col, width=2)
        d.text((438, 392), "RETURN TO MENU ANYTIME:", fill=AMBER, font=F_H2)
        d.text((438, 420), "1. Hold SELECT + START (1.2s) on Analogue Pocket", fill=TEXT, font=F_BODY)
        d.text((438, 444), "2. Or openFPGA Menu -> Core Settings -> Return to RR Menu", fill=TEXT, font=F_BODY)
        frames.append(img)

    out_gif = os.path.join("docs", "media", "usage_walkthrough.gif")
    os.makedirs(os.path.dirname(out_gif), exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        for idx, im in enumerate(frames):
            im.save(os.path.join(td, f"f_{idx:04d}.png"))
        pal = os.path.join(td, "palette.png")
        subprocess.run([
            "ffmpeg", "-y", "-framerate", "8", "-i", os.path.join(td, "f_%04d.png"),
            "-vf", "palettegen=max_colors=128:stats_mode=diff", pal
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run([
            "ffmpeg", "-y", "-framerate", "8", "-i", os.path.join(td, "f_%04d.png"),
            "-i", pal, "-lavfi", "paletteuse=dither=bayer:bayer_scale=3", out_gif
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sz = os.path.getsize(out_gif)
    print(f"Generated {out_gif} ({len(frames)} frames, {sz/1024:.1f} KiB)")

if __name__ == "__main__":
    main()

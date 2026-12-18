"""Render the current KiCad board and its rotation. Set KICAD10_3DMODEL_DIR for stock STEP files."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PCB = ROOT / "hardware/rr_card/rr_card.kicad_pcb"
MEDIA = ROOT / "docs/media"


def render(path, angle, size):
    run(["kicad-cli", "pcb", "render", "--width", str(size), "--height", str(size),
         "--rotate", angle, "--zoom", "0.84", "--background", "opaque",
         "--output", str(path), str(PCB)], check=True)


def main():
    for side, angle in (("top", 0), ("bottom", 180)):
        render(MEDIA / f"pcb_{side}_v09.png", f"0,{angle},0", 1440)
    frames = []
    with TemporaryDirectory() as directory:
        frame = Path(directory) / "view.png"
        for i in range(48):
            render(frame, f"8,{i * 7.5},0", 900)
            with Image.open(frame) as im:
                frames.append(im.convert("RGB").resize((720, 720), Image.Resampling.LANCZOS))
    frames[0].save(MEDIA / "pcb_spin_v09.gif", save_all=True, append_images=frames[1:],
                   duration=70, loop=0, disposal=2)


if __name__ == "__main__":
    main()

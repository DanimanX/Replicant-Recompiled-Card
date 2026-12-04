#!/usr/bin/env python3
"""
Extract the 200-ball dual-channel x32 ball assignment (Figure 6) of the Micron MT53E1G32D2 (LPDDR4/LPDDR4X)
automotive data sheet (200b_z32m_sdp_ddp_qdp_auto_lpddr4_lpddr4x, Rev F 12/2020, page 22)
into hardware/memory/mt53e1g32d2_balls.csv.

  /tmp/v/bin/python tools/extract_lpddr4_balls.py MT53E1G32D2FW.pdf
"""
import csv, re, sys
from pathlib import Path
import fitz

page = fitz.open(sys.argv[1])[21]
words = [((x0 + x1) / 2, (y0 + y1) / 2, w) for x0, y0, x1, y1, w, *_ in page.get_text("words")]
hdr = sorted((x, int(w)) for x, y, w in words if abs(y - 126) < 6 and re.fullmatch(r"\d{1,2}", w))
assert [n for _, n in hdr] == list(range(1, 13)), hdr
rowlab = sorted((y, w) for x, y, w in words if x < 106 and re.fullmatch(r"[A-Z]{1,2}", w) and 130 < y < 700)
cells = {}
for x, y, w in words:
    if x < 106 or y < 130 or y > 578 or w in ("Micron", "Confidential"):
        continue
    if re.fullmatch(r"\d{1,2}", w) and abs(x - 106) < 400 and y > 600:
        continue
    col = min(hdr, key=lambda h: abs(h[0] - x))[1]
    row = min(rowlab, key=lambda r: abs(r[0] - y))[1]
    cells.setdefault((row, col), []).append((y, x, w))
out = Path(__file__).resolve().parent.parent / "hardware/memory/mt53e1g32d2_balls.csv"
rows_order = [r for _, r in rowlab]
with open(out, "w", newline="") as f:
    wr = csv.writer(f); wr.writerow(["ball", "name"])
    for r in rows_order:
        for c in range(1, 13):
            if (r, c) in cells:
                wr.writerow([f"{r}{c}", "".join(w for _, _, w in sorted(cells[(r, c)], key=lambda t: (round(t[1]/200), t[1])))])
print("wrote", out, sum(1 for _ in open(out)) - 1)

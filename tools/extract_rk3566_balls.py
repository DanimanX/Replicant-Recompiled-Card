#!/usr/bin/env python3
"""
Extract the RK3566 ball table (datasheet Rev 1.0, section 2.5 'Pin Number List', pages 22-28)
into hardware/rk3566/rk3566_balls.csv  (ball, full multiplexed name).

  python3 -m venv /tmp/v && /tmp/v/bin/pip install pymupdf
  /tmp/v/bin/python tools/extract_rk3566_balls.py "Rockchip RK3566 Datasheet V1.0-20201210.pdf"

The PDF (from Pine64's datasheet page) is not committed; only the extracted facts are.
Ball IDs: 343 inner balls ('1A1'..'1V20', 0.65 mm pitch) + 222 outer-ring balls ('A1'..'AR38', 0.4 mm pitch).
"""
import csv, re, sys
from pathlib import Path
import fitz

pdf = sys.argv[1]
out = Path(__file__).resolve().parent.parent / "hardware/rk3566/rk3566_balls.csv"
d = fitz.open(pdf)
isid = lambda w: re.fullmatch(r"\d?[A-Z]{1,2}\d{1,2}", w)
cols = [(55, 250, 250, 298), (298, 500, 500, 570)]   # (name x0,x1, id x0,x1)
balls = {}
for pg in range(21, 28):
    ws = d[pg].get_text("words")
    ymax = min([y0 - 1 for x0, y0, x1, y1, w, *_ in ws if w == "2.6"] + [800])
    items = [(y0, x0, w) for x0, y0, x1, y1, w, *_ in ws if (y0 > 600 if pg == 21 else 45 < y0 < ymax)]
    for nx0, nx1, ix0, ix1 in cols:
        ids = sorted((y0, w) for y0, x0, w in items if ix0 <= x0 < ix1 and isid(w))
        names = sorted((y0, x0, w) for y0, x0, w in items
                       if nx0 <= x0 < nx1 and not (w in ("Pin", "Name", "PIN") and y0 < 620) and not isid(w))
        parts = {i: [] for i in range(len(ids))}
        for y, x, w in names:
            j = min(range(len(ids)), key=lambda i: abs(ids[i][0] - y))
            if abs(ids[j][0] - y) < 14:
                parts[j].append((y, w))
        for j, (_, iid) in enumerate(ids):
            n = "".join(w for _, w in sorted(parts[j]))
            if n or iid not in balls:
                balls[iid] = n
assert len(balls) == 565 and all(balls.values()), len(balls)
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["ball", "name"])
    for k in sorted(balls, key=lambda s: (not s.startswith("1"), len(s.lstrip("1")) , s)):
        w.writerow([k, balls[k]])
print("wrote", out, len(balls))

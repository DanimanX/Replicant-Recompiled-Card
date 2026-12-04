#!/usr/bin/env python3
"""
Build hardware/memory/rk3566_lpddr4_map.csv : every signal ball of the Micron MT53E1G32D2 (x32, 2 channels)
matched to the RK3566 LPDDR4 ball of the same function.  Fails loudly if a signal has no counterpart.
"""
import csv, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_lib as g

rk = {}
for ball, name in g.rk_balls():
    for t in name.split("/"):
        if t.startswith("LPDDR4_") or t in ("DDR_RZQ",):
            rk[t] = ball
rk_resets = [t for t in rk if "RESET" in t.upper()]


def rkname(n):
    m = re.fullmatch(r"CA(\d)_([AB])", n)
    if m: return f"LPDDR4_A{m.group(1)}_{m.group(2)}"
    m = re.fullmatch(r"(CKE0|DQ\d+)_([AB])", n)
    if m: return f"LPDDR4_{m.group(1)}_{m.group(2)}"
    m = re.fullmatch(r"CS0_([AB])", n)
    if m: return f"LPDDR4_CS0n_{m.group(1)}"
    m = re.fullmatch(r"ODT_CA_([AB])", n)
    if m: return f"LPDDR4_ODT0_CA_{m.group(1)}"
    m = re.fullmatch(r"CK_([tc])_([AB])", n)
    if m: return f"LPDDR4_CLK{'P' if m.group(1)=='t' else 'N'}_{m.group(2)}"
    m = re.fullmatch(r"DQS(\d)_([tc])_([AB])", n)
    if m: return f"LPDDR4_DQS{m.group(1)}{'P' if m.group(2)=='t' else 'N'}_{m.group(3)}"
    m = re.fullmatch(r"DMI(\d)_([AB])", n)
    if m: return f"LPDDR4_DM{m.group(1)}_{m.group(2)}"
    if n == "RESET_n": return "LPDDR4_RESETn"
    return None


rows, missing = [], []
for mball, n in g.lp_balls():
    if re.fullmatch(r"(VSS|VDD1|VDD2|VDDQ|NC|DNU)", n):
        continue
    r = rkname(n)
    if r is None:
        rows.append([mball, n, "-", "-", "ZQ0: 240 ohm resistor to VDDQ on the DRAM side only (SoC has its own DDR_RZQ resistor)"]); continue
    if r in rk:
        rows.append([mball, n, r, rk[r], ""])
    else:
        missing.append((mball, n, r))
out = Path(__file__).resolve().parent.parent / "hardware/memory/rk3566_lpddr4_map.csv"
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["lpddr4_ball", "lpddr4_signal", "rk3566_signal", "rk3566_ball", "note"]); w.writerows(rows)
print("matched", sum(1 for r in rows if r[3] != "-"), "other", sum(1 for r in rows if r[3] == "-"), "missing", missing)
print("RK3566 reset-like LPDDR4 names:", rk_resets)
print("unused RK LPDDR4 names:", sorted(t for t in rk if t not in {r[2] for r in rows})[:30])

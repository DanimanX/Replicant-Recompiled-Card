#!/usr/bin/env python3
"""Rename the LPDDR4X nets so KiCad's differential-pair router and netclass wildcards work:
   LPDDR4_<sig>_<ch>  ->  LPDDR4_<ch>_<sig>   with the polarity LAST for pairs:
   LPDDR4_CLKP_A -> LPDDR4_A_CLK_P,  LPDDR4_DQS0N_B -> LPDDR4_B_DQS0_N,  LPDDR4_DQ3_A -> LPDDR4_A_DQ3, LPDDR4_A2_B -> LPDDR4_B_A2 ...
Edits only the global labels of memory.kicad_sch and soc.kicad_sch (text).  After running it, open the PCB and press F8
(Update PCB from Schematic) with 'delete tracks' / 'replace footprints' OFF: only net names change, routing stays.
Default is a DRY RUN; pass --apply to write.  Do not run while the schematic/PCB is open in KiCad."""
import re, sys
from pathlib import Path
HW = Path(__file__).resolve().parent.parent / "hardware" / "rr_card"
PAIR = re.compile(r'^LPDDR4_(CLK|DQS0|DQS1)([PN])_([AB])$')
SIG = re.compile(r'^LPDDR4_([A-Za-z0-9]+(?:_CA)?)_([AB])$')
def new(name):
    m = PAIR.match(name)
    if m: return f"LPDDR4_{m.group(3)}_{m.group(1)}_{m.group(2)}"
    m = SIG.match(name)
    if m: return f"LPDDR4_{m.group(2)}_{m.group(1)}"
    return name
if __name__ == "__main__":
    apply = "--apply" in sys.argv
    tot = 0
    for f in ("memory.kicad_sch", "soc.kicad_sch"):
        p = HW / f; t = p.read_text(); n = 0
        def sub(m):
            global n
            r = new(m.group(2))
            if r != m.group(2): n += 1
            return m.group(1) + r + '"'
        t2 = re.sub(r'(\(global_label ")([^"]+)"', sub, t)
        print(f, "labels renamed:", n, "(applied)" if apply else "(dry run)")
        tot += n
        if apply: p.write_text(t2)
    ex = ["LPDDR4_CLKP_A", "LPDDR4_DQS1N_B", "LPDDR4_DQ3_A", "LPDDR4_A2_B", "LPDDR4_CKE0_A", "LPDDR4_CS0n_B", "LPDDR4_ODT0_CA_A", "LPDDR4_RESETn"]
    for e in ex: print(f"  {e} -> {new(e)}")

    # netclass patterns in the project file: plain KiCad wildcards (no /regex/), pairs first so they win over the DQ* pattern
    import json
    pro = HW / "rr_card.kicad_pro"
    d = json.loads(pro.read_text())
    pats = [("DDR_DIFF", "LPDDR4_*_CLK_*"), ("DDR_DIFF", "LPDDR4_*_DQS*"),
            ("DDR_SE", "LPDDR4_*_DQ*"), ("DDR_SE", "LPDDR4_*_DM*"), ("DDR_SE", "LPDDR4_*_A*"),
            ("DDR_SE", "LPDDR4_*_CKE*"), ("DDR_SE", "LPDDR4_*_CS*"), ("DDR_SE", "LPDDR4_*_ODT*")]
    d["net_settings"]["netclass_patterns"] = [{"netclass": c, "pattern": q} for c, q in pats]
    print("netclass patterns ->", [q for _, q in pats], "(applied)" if apply else "(dry run)")
    if apply: pro.write_text(json.dumps(d, indent=2))

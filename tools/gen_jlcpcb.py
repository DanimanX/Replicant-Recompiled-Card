#!/usr/bin/env python3
"""Generate JLCPCB manufacturing package into hardware/jlcpcb/:
  - ReplicantRecompiledCard_v0.9_8L_gerbers.zip (8-layer Gerbers + PTH/NPTH Excellon drills)
  - bom_jlcpcb.csv  (JLCPCB PCBA BOM with LCSC part numbers)
  - cpl_jlcpcb.csv  (JLCPCB Pick & Place / CPL from kicad-cli export pos)
  - drc_report.json (KiCad DRC snapshot)
Usage (KiCad Python):
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/gen_jlcpcb.py
"""
import csv, io, re, shutil, subprocess, sys, zipfile
from collections import defaultdict
from pathlib import Path
if sys.platform == "darwin":
    import wx
    _app = wx.App()
import pcbnew

ROOT = Path(__file__).resolve().parent.parent
HW = ROOT / "hardware" / "rr_card"
PCB = HW / "rr_card.kicad_pcb"
OUT = ROOT / "hardware" / "jlcpcb"
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
if not Path(CLI).exists():
    CLI = "kicad-cli"

# LCSC / JLCPCB part mapping: (value, footprint_substr) -> (MPN, LCSC#)
# Basic parts used wherever possible for passives to minimize JLCPCB extended part fees.
LCSC_MAP = {
    # Active ICs
    "RK3566": ("RK3566", "C2943786"),
    "CXDB4CBAM-MK-A": ("CXDB4CBAM-MK-A", "C20598565"),
    "RK817-5": ("RK817-5", "C5179490"),
    "SN74LVC8T245PW": ("SN74LVC8T245PWR", "C27643"),
    "SN74LVC1T45DBV": ("SN74LVC1T45DBVR", "C7843"),
    "TLP2361": ("TLP2361(TPL,E", "C107626"),
    "SN74LVC1G17DBV": ("SN74LVC1G17DBVR", "C19829662"),
    "BSS138": ("BSS138", "C78284"),
    "1N4148WS": ("1N4148WS", "C2128"),
    # Crystals
    "24 MHz": ("X322524MLB4SI", "C5210646"),
    "32.768 kHz": ("MC-146 32.7680KA-A3", "C32346"),
    # Connectors & Switch (battery pack 705068 excluded from PCBA BOM — sourced separately)
    "USB-C": ("TYPE-C-31-M-12", "C165948"),
    "microSD": ("DM3AT-SF-PEJM5", "C114218"),
    "JST-PH 2P (BAT +/-)": ("B2B-PH-K-S", "C131337"),
    "MIDI IN TRS-A": ("SJ-3523-SMT-TR", "C4991872"),
    "MIDI OUT TRS-A": ("SJ-3523-SMT-TR", "C4991872"),
    "SPEAKER": ("B2B-PH-K-S", "C131337"),
    "HEADPHONE L/R/SNS/GND": ("1271WV-4P", "C7470080"),
    "POWER": ("EVQP7A01P", "C79167"),
    # Inductors (2520 / 1008 0.47uH power inductors)
    "0.47uH 2.5A": ("VLS252010HBX-R47M-1", "C88530"),
    "0.47uH 3A": ("VLS252010HBX-R47M-1", "C88530"),
    "0.47uH 4A": ("VLS252010HBX-R47M-1", "C88530"),
    "0.47uH 5A": ("SLW252012PR47MST", "C207864"),
    # Capacitors (JLCPCB Basic Parts)
    "100nF": ("CL05B104KO5NNNC", "C1525"),
    "12pF": ("CL05C120JB5NNNC", "C1547"),
    "22pF": ("CL05C220JB5NNNC", "C1555"),
    "1uF": ("CL10A105KB8NNNC", "C15849"),
    "2.2uF": ("CL10A225KP8NNNC", "C23630"),
    "4.7uF": ("CL10A475KP8NNNC", "C19666"),
    "10uF": ("CL10A106KP8NNNC", "C19702"),
    "22uF": ("CL10A226MQ8NRNC", "C59461"),
    # Resistors (0402 JLCPCB Basic Parts where available)
    "100k": ("0402WGF1003TCE", "C25741"),
    "10k": ("0402WGF1002TCE", "C25744"),
    "10k 1%": ("0402WGF1002TCE", "C25744"),
    "10m 1%": ("HoCS0402-1/4W-10mR-1%", "C3024467"),
    "22k": ("0402WGF2202TCE", "C25768"),
    "240R 1%": ("0402WGF2400TCE", "C25094"),
    "3.74k 1%": ("0402WGF3741TCE", "C15172"),
    "33k": ("0402WGF3302TCE", "C25779"),
    "4.7k": ("0402WGF4701TCE", "C25900"),
    "5.1k": ("0402WGF5101TCE", "C25905"),
    "10R": ("0402WGF100JTCE", "C25077"),
    "33R": ("0402WGF330JTCE", "C25105"),
    "220R": ("0402WGF2200TCE", "C25091"),
}

def natural_key(ref: str):
    m = re.match(r"([A-Za-z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    gerb_dir = Path("/tmp/rr_gerbers")
    shutil.rmtree(gerb_dir, ignore_errors=True)
    gerb_dir.mkdir(parents=True)

    # 1. Export 8-layer Gerbers (JLCPCB-compatible Protel naming)
    layers = "F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,In5.Cu,In6.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
    subprocess.run([
        CLI, "pcb", "export", "gerbers",
        "--layers", layers,
        "--use-drill-file-origin",
        "--subtract-soldermask",
        "--no-x2",
        "-o", str(gerb_dir),
        str(PCB),
    ], check=True)

    # 2. Export Excellon drill files (separate PTH / NPTH, mm)
    subprocess.run([
        CLI, "pcb", "export", "drill",
        "--format", "excellon",
        "--excellon-units", "mm",
        "--drill-origin", "plot",
        "--generate-map",
        "--map-format", "gerberx2",
        "-o", str(gerb_dir) + "/",
        str(PCB),
    ], check=True)

    # Zip Gerbers + Drills
    for old_zip in OUT.glob("*_gerbers.zip"):
        old_zip.unlink()
    zip_path = OUT / "ReplicantRecompiledCard_v0.9_8L_gerbers.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(gerb_dir.iterdir()):
            if f.is_file():
                zf.write(f, f.name)
    print(f"Created {zip_path} ({zip_path.stat().st_size / 1024:.1f} KB, {len(list(gerb_dir.iterdir()))} files)")

    # 3. Generate JLCPCB BOM
    b = pcbnew.LoadBoard(str(PCB))
    groups = defaultdict(list)
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        if ref == "J5":  # PCB edge fingers, not an assembled part
            continue
        if fp.IsDNP():  # unpopulated (e.g. R24, MIDI_RX pull-up not needed with TLP2361 totem-pole output)
            continue
        val = str(fp.GetValue())
        fpname = str(fp.GetFPID().GetLibItemName())
        groups[(val, fpname)].append(ref)

    bom_path = OUT / "bom_jlcpcb.csv"
    with bom_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "Manufacturer Part", "LCSC Part #", "Qty"])
        for (val, fpname), refs in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            refs_sorted = sorted(refs, key=natural_key)
            mpn, lcsc = LCSC_MAP.get(val, (val, ""))
            w.writerow([val, ",".join(refs_sorted), fpname, mpn, lcsc, len(refs_sorted)])
    print(f"Created {bom_path} ({len(groups)} BOM lines, {sum(len(v) for v in groups.values())} parts)")

    # 4. Export CPL (Pick & Place) via kicad-cli and format for JLCPCB
    raw_pos = Path("/tmp/rr_pos_raw.csv")
    subprocess.run([
        CLI, "pcb", "export", "pos",
        "--format", "csv",
        "--units", "mm",
        "--side", "both",
        "--exclude-dnp",
        "--use-drill-file-origin",
        "-o", str(raw_pos),
        str(PCB),
    ], check=True)

    cpl_path = OUT / "cpl_jlcpcb.csv"
    rows = 0
    with raw_pos.open("r", newline="") as fin, cpl_path.open("w", newline="") as fout:
        r = csv.DictReader(fin)
        w = csv.writer(fout)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in r:
            ref = row["Ref"]
            if ref == "J5":
                continue
            side = "Top" if row["Side"].lower() == "top" else "Bottom"
            x = float(row["PosX"])
            y = float(row["PosY"])
            rot = float(row["Rot"]) % 360.0
            w.writerow([ref, f"{x:.4f}mm", f"{y:.4f}mm", side, f"{rot:.1f}"])
            rows += 1
    print(f"Created {cpl_path} ({rows} placements)")

    # 5. DRC snapshot
    drc_path = OUT / "drc_report.json"
    subprocess.run([
        CLI, "pcb", "drc",
        "--output", str(drc_path),
        "--format", "json",
        "--severity-all",
        str(PCB),
    ], check=False, capture_output=True)
    print(f"Created {drc_path} ({drc_path.stat().st_size / 1024:.1f} KB)")

if __name__ == "__main__":
    main()

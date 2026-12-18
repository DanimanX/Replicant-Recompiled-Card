#!/usr/bin/env python3
"""Generate the KiCad schematic of the Replicant Recompiled Card (hierarchical, global-label connectivity).
Run: python3 tools/gen_schematic.py   -> hardware/rr_card/*.kicad_sch + project files
Power-tree choices are a DRAFT built from the RK3566/RK817 data sheets (see docs/HARDWARE.md, docs/VALIDATION.md)."""
import csv, re, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import sch
from rename_ddr_nets import new as ddr_net

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "hardware" / "rr_card"
PROJ = "rr_card"
ROOT_UUID = sch.uid("root")
RR = sch.Lib("rr", OUT / "rr.kicad_sym")
STK = {n: sch.Lib(n, sch.STOCK / f"{n}.kicad_sym") for n in
       ("Device", "Connector", "Connector_Audio", "Connector_Generic", "Logic_LevelTranslator", "Isolator", "74xGxx", "Transistor_FET", "Switch", "power")}

FP = dict(
    c04="Capacitor_SMD:C_0402_1005Metric", c06="Capacitor_SMD:C_0603_1608Metric", c08="Capacitor_SMD:C_0805_2012Metric",
    r04="Resistor_SMD:R_0402_1005Metric", ind="Inductor_SMD:L_Cenker_CKCS252010",
    xt32="Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", xt24="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
    tssop="Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", sot6="Package_TO_SOT_SMD:SOT-23-6",
    sot5="Package_TO_SOT_SMD:SOT-23-5", sot3="Package_TO_SOT_SMD:SOT-23", so6="Package_SO:SO-5-6_4.55x3.7mm_P1.27mm", sod323="Diode_SMD:D_SOD-323",
    usbc="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", sd="Connector_Card:microSD_HC_Hirose_DM3AT-SF-PEJM5",
    trs="Connector_Audio:Jack_3.5mm_CUI_SJ-3523-SMT_Horizontal",
    jst3="Connector_JST:JST_PH_B3B-PH-K_1x03_P2.00mm_Vertical", jst2="Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
    sw="Button_Switch_SMD:SW_SPST_EVQP7A")


CNT = {}


class Page(sch.Sheet):
    def __init__(self, name, title, paper="A1"):
        super().__init__(PROJ, ROOT_UUID, "/" + sch.uid("sheet", name), title, paper)
        self.name = name
        for l in (RR, *STK.values()):
            self.lib(l)
        self.cnt = CNT

    def ref(self, p):
        self.cnt[p] = self.cnt.get(p, 0) + 1
        return f"{p}{self.cnt[p]}"

    def ext(self, lib_id, unit=1):
        nick, name = lib_id.split(":")
        pins = self.libs[nick].pinsets(name).get(unit) or self.libs[nick].pinsets(name)[1]
        xs = [p[2] for p in pins]; ys = [p[3] for p in pins]
        return min(xs), max(xs), min(ys), max(ys)

    def put(self, lib_id, ref, value, fp, cx, cy, unit=1, labels=None, nc=(), ds="~"):
        """place with the symbol's top-left corner at (cx, cy); returns (w, h)"""
        x0, x1, y0, y1 = self.ext(lib_id, unit)
        g = lambda v: round(v / 1.27) * 1.27
        self.place(lib_id, ref, value, fp, g(g(cx) - x0), g(g(cy) + y1), unit, labels, nc, ds)
        return x1 - x0, y1 - y0

    # passives -------------------------------------------------------------
    def C(self, val, a, b, x, y, fp=None):
        fp = fp or (FP["c04"] if float(val.rstrip("uFpn").replace("n", "") or 0) < 1 or val.endswith(("nF", "pF")) else FP["c06"])
        ref = self.ref("C")
        # Same lands with 0.10 mm placement clearance on the dense rear side.
        if ref in {"C19", "C29", "C51", "C52", "C60", "C71", "C83", "C88",
                   "C90", "C91", "C92", "C112", "C113"}:
            assert fp == FP["c06"]
            fp = "rr:C_0603_1608Metric_Dense"
        self.put("Device:C", ref, val, fp, x, y, labels={"1": a, "2": b})

    def R(self, val, a, b, x, y):
        self.put("Device:R", self.ref("R"), val, FP["r04"], x, y, labels={"1": a, "2": b})

    def L(self, val, a, b, x, y):
        self.put("Device:L", self.ref("L"), val, FP["ind"], x, y, labels={"1": a, "2": b})


def caps_row(pg, specs, x, y, dx=12, per_row=12, dy=14):
    """specs: list of (value, net_a, net_b)"""
    for i, (v, a, b) in enumerate(specs):
        pg.C(v, a, b, x + (i % per_row) * dx, y + (i // per_row) * dy)


# ----------------------------------------------------------------------- data
pinmap = list(csv.DictReader(open(ROOT / "hardware/rk3566_pinmap.csv")))
dram_map = {r["lpddr4_ball"]: r for r in csv.DictReader(open(ROOT / "hardware/memory/rk3566_lpddr4_map.csv"))}

# RK3566 GPIO -> net
GPIO = {}
_PINMAP_NETS = {"6": "BT_D0", "7": "BT_D1", "8": "BT_D2", "9": "BT_D3", "10": "BT_D4", "11": "BT_D5",
                "12": "BT_D6", "13": "BT_D7", "14": "BT_D8", "15": "BT_D9", "16": "BT_D10", "17": "BT_D11",
                "18": "BT_D12", "19": "BT_D13", "20": "BT_D14", "21": "BT_D15", "22": "BT_CLK",
                "23": "I2S3_SCLK", "24": "I2S3_LRCK", "25": "I2S3_SDO", "26": "PK_UART_TX",
                "2": "PK_UART_RX"}
for r in pinmap:
    if r["RK3566_gpio"] not in ("TBD", "-") and r["Pocket_pin"] in _PINMAP_NETS:
        GPIO[r["RK3566_gpio"]] = _PINMAP_NETS[r["Pocket_pin"]]
GPIO.update({"GPIO0_C4": "PK_SPARE0", "GPIO0_C5": "PK_SPARE1", "GPIO0_C6": "PK_SPARE2",   # bank3[5..7]
             "GPIO0_C0": "PK_BUS_DIR", "GPIO0_C7": "PK_VSYNC", "GPIO1_A0": "PK_READY", "GPIO1_A1": "PK_SOFT_RST",
             "GPIO0_A0": "PK_CART_VALID",
             "GPIO0_B1": "I2C0_SCL", "GPIO0_B2": "I2C0_SDA", "GPIO0_A2": "PMIC_SLEEP", "GPIO0_A3": "PMIC_INT",
             "GPIO0_B0": "CLK32K",
             "GPIO1_A2": "I2S1_MCLK", "GPIO1_A3": "I2S1_SCLK", "GPIO1_A5": "I2S1_LRCK", "GPIO1_A7": "I2S1_SDO",
             "GPIO1_B3": "I2S1_SDI",
             "GPIO1_D5": "SD_D0", "GPIO1_D6": "SD_D1", "GPIO1_D7": "SD_D2", "GPIO2_A0": "SD_D3",
             "GPIO2_A1": "SD_CMD", "GPIO2_A2": "SD_CLK", "GPIO0_A4": "SD_DET",
             "GPIO2_C5": "MIDI_TX", "GPIO2_C6": "MIDI_RX"})


def rail(name):
    n = name
    if re.match(r"VDD_CPU", n): return "VDD_CPU"
    if re.match(r"VDD_(GPU|NPU|LOGIC)|PMU_VDD_LOGIC", n): return "VDD_LOGIC"
    if n.startswith("DDRPHY_VDDQ"): return "VDDQ_0V6"
    if "_3V3" in n: return "VCC_3V3"
    if "0V9" in n: return "VCCA_0V9"
    if "1V8" in n or n.startswith(("OTP_VCC18", "SARADC")): return "VCCA_1V8"
    if n.startswith(("VCCIO", "PMUIO")): return "VCC_3V3"
    raise KeyError(n)


# ------------------------------------------------------------------- sheet: SoC
def sheet_soc():
    pg = Page("soc", "RK3566 SoC", "A0")
    pg.text("RK3566 (FCCSP-565) - all connectivity through global labels. Power rails: see pmic sheet.", 10, 8)
    L = RR.pinsets("RK3566")
    x = 20
    for unit in range(1, 10):
        lab, nc = {}, []
        for num, nm, *_ in L[unit]:
            if unit == 1:
                if nm.startswith("LPDDR4_") and not re.search(r"CKE1|CS1n|ODT1", nm): lab[num] = ddr_net(nm)
                elif nm == "DDR_RZQ": lab[num] = "DDR_RZQ"
                else: nc.append(num)
            elif unit in (2, 3, 4, 5, 6):
                if nm in GPIO: lab[num] = GPIO[nm]
                else: nc.append(num)
            elif unit == 7:
                m = {"XIN24M": "XIN24M", "XOUT24M": "XOUT24M", "nPOR_u": "nPOR", "USB_OTG0_DM": "USB_DM", "USB_OTG0_DP": "USB_DP",
                     "USB_OTG0_VBUSDET": "USB_VBUSDET",
                     "USB_HOST3_DM": "WIFI_DM", "USB_HOST3_DP": "WIFI_DP"}
                if nm in m: lab[num] = m[nm]
                else: nc.append(num)
            elif unit == 8: lab[num] = rail(nm)
            else: lab[num] = "GND"
        w, h = pg.put("rr:RK3566", "U1" if unit == 1 else "U1", "RK3566", "rr:FCCSP-565_15.5x14.4mm_P0.4-0.65mm",
                      x + 70 * ((unit - 1) % 5), 20 + 190 * ((unit - 1) // 5) + (0 if unit < 6 else 0), unit, lab, nc,
                      "https://www.rock-chips.com")
    # support parts
    y = 410
    pg.R("240R 1%", "DDR_RZQ", "GND", 20, y)
    pg.put("Device:Crystal", "Y1", "24 MHz", FP["xt24"], 60, y, labels={"1": "XIN24M", "2": "XOUT24M"})
    pg.C("12pF", "XIN24M", "GND", 80, y); pg.C("12pF", "XOUT24M", "GND", 92, y)
    pg.R("22k", "USB_VBUS", "USB_VBUSDET", 110, y); pg.R("33k", "USB_VBUSDET", "GND", 122, y)
    caps_row(pg, [("100nF", "VDD_CPU", "GND")] * 6 + [("4.7uF", "VDD_CPU", "GND")] * 2 + [("100nF", "VDD_LOGIC", "GND")] * 8 +
             [("4.7uF", "VDD_LOGIC", "GND")] * 3 + [("100nF", "VDDQ_0V6", "GND")] * 6 + [("4.7uF", "VDDQ_0V6", "GND")] * 2 +
             [("100nF", "VCCA_0V9", "GND")] * 4 + [("1uF", "VCCA_0V9", "GND")] * 2 + [("100nF", "VCCA_1V8", "GND")] * 6 +
             [("1uF", "VCCA_1V8", "GND")] * 2 + [("100nF", "VCC_3V3", "GND")] * 6 + [("4.7uF", "VCC_3V3", "GND")] * 2,
             20, y + 20)
    pg.text("USB HOST3 - hand solder U11 and 50 ohm coax to ANT / GND", 25, 490)
    pg.put("rr:BL-R8188EU1", "U11", "BL-R8188EU1-ETV", "rr:BL-R8188EU1", 50, 505,
           labels={"1": "VCC_3V3", "2": "WIFI_DM", "3": "WIFI_DP", "4": "GND",
                   "5": "GND", "6": "WIFI_ANT"})
    return pg


# --------------------------------------------------------------------- sheet: memory
def sheet_mem():
    pg = Page("memory", "LPDDR4X 2 GB", "A1")
    pg.text("CXMT CXDB4CBAM-MK-A (alt: CXDB4ABAM-MK), 2GB LPDDR4X 1-rank, standard JEDEC 200-ball x32", 10, 8)
    D = RR.pinsets("CXDB4CBAM-MK-A")
    for unit in (1, 2):
        lab, nc = {}, []
        for num, nm, *_ in D[unit]:
            if unit == 1:
                if num in dram_map and dram_map[num]["rk3566_signal"] not in ("-", ""):
                    lab[num] = ddr_net(dram_map[num]["rk3566_signal"])
                elif nm == "ZQ0": lab[num] = "DRAM_ZQ"
                else: nc.append(num)
            else:
                lab[num] = {"VDD1": "VCC_1V8", "VDD2": "VCC_1V1", "VDDQ": "VDDQ_0V6", "VSS": "GND"}.get(nm)
                if not lab[num]: nc.append(num)
        pg.put("rr:CXDB4CBAM-MK-A", "U2", "CXDB4CBAM-MK-A",
               "rr:TFBGA-200_10x14.5mm_Layout10x20_P0.8x0.65mm", 20 + 110 * (unit - 1), 20, unit, lab, nc,
               "https://www.lcsc.com/product-detail/C20598565.html")
    pg.R("240R 1%", "DRAM_ZQ", "VDDQ_0V6", 20, 230)
    caps_row(pg, [("1uF", "VCC_1V8", "GND")] * 3 + [("100nF", "VCC_1V8", "GND")] * 3 + [("1uF", "VCC_1V1", "GND")] * 4 +
             [("100nF", "VCC_1V1", "GND")] * 6 + [("4.7uF", "VCC_1V1", "GND")] * 2 + [("1uF", "VDDQ_0V6", "GND")] * 4 +
             [("100nF", "VDDQ_0V6", "GND")] * 6 + [("4.7uF", "VDDQ_0V6", "GND")] * 2, 20, 250)
    return pg


# --------------------------------------------------------------------- sheet: pmic
def sheet_pmic():
    pg = Page("pmic", "Power: RK817-5, USB-C, battery", "A1")
    pg.text("RK817-5 per data sheet Fig. 1-1. Rails: BUCK1 VDD_CPU, BUCK2 VDD_LOGIC(+GPU/NPU), BUCK3 VCC_1V1 (DRAM VDD2), BUCK4 VCC_3V3, "
            "LDO1 0.9V analog, LDO2 1.8V analog, LDO3 0.6V DRAM VDDQ, LDO4 1.8V digital + DRAM VDD1, LDO5 SD card 3.3V. "
            "Voltages set by I2C registers at boot (BUCK3 by FB divider).", 10, 8, 1.8)
    lab = {"55": "USB_VBUS", "54": "MIDU", "53": "SW5", "56": "VBAT", "57": "VBAT", "58": "VSYS", "59": "VSYS",
           "61": "BAT_TS", "62": "BAT_N", "63": "GND", "52": "PMIC_PWRON", "49": "PMIC_SLEEP", "67": "nPOR", "68": "CLK32K",
           "1": "I2C0_SCL", "2": "I2C0_SDA", "7": "PMIC_INT", "50": "RTC_XIN", "51": "RTC_XOUT", "45": "VCC_RTC",
           "46": "VREF", "47": "GND", "11": "VSYS", "12": "SW1", "13": "VDD_CPU", "10": "VSYS", "9": "SW2", "8": "VDD_LOGIC",
           "24": "VSYS", "25": "SW3", "26": "VCC_1V1", "27": "FB3", "66": "VSYS", "65": "SW4", "64": "VCC_3V3",
           "22": "VSYS", "23": "VCCA_0V9", "21": "VCCA_1V8", "20": "VDDQ_0V6", "28": "VCC_1V8", "29": "VCC_SD",
           "30": "VSYS", "31": "LDO6_OUT", "4": "VSYS", "3": "LDO7_OUT", "5": "LDO8_OUT", "6": "LDO9_OUT",
           "33": "VSYS", "35": "CPVSS", "36": "CPN", "37": "CPP", "38": "CPVDD",
           "39": "HP_L", "40": "HP_SNS", "41": "HP_R", "14": "I2S1_LRCK", "15": "I2S1_SCLK", "16": "I2S1_MCLK",
           "17": "I2S1_SDO", "18": "I2S1_SDI", "48": "VCC_1P8D", "44": "VCC_1P8A", "69": "GND"}
    nc = ["60", "42", "43", "19", "32", "34"]
    pg.put("rr:RK817-5", "U8", "RK817-5", "rr:QFN-68-1EP_7x7mm_P0.35mm_EP5.49x5.49mm", 20, 20, 1, lab, nc,
           "https://www.rock-chips.com")
    y = 190
    pg.L("0.47uH 5A", "SW5", "VSYS", 20, y)
    pg.L("0.47uH 4A", "SW1", "VDD_CPU", 40, y); pg.L("0.47uH 4A", "SW2", "VDD_LOGIC", 60, y)
    pg.L("0.47uH 2.5A", "SW3", "VCC_1V1", 80, y); pg.L("0.47uH 3A", "SW4", "VCC_3V3", 100, y)
    pg.R("3.74k 1%", "VCC_1V1", "FB3", 120, y); pg.R("10k 1%", "FB3", "GND", 132, y)
    caps_row(pg, [("4.7uF", "USB_VBUS", "GND"), ("22uF", "MIDU", "GND"), ("22uF", "VSYS", "GND"), ("22uF", "VSYS", "GND"),
                  ("10uF", "VBAT", "GND"), ("10uF", "VSYS", "GND"), ("10uF", "VSYS", "GND"), ("10uF", "VSYS", "GND"),
                  ("10uF", "VSYS", "GND"), ("10uF", "VSYS", "GND"), ("1uF", "VSYS", "GND"), ("1uF", "VSYS", "GND"),
                  ("1uF", "VSYS", "GND"), ("22uF", "VDD_CPU", "GND"), ("22uF", "VDD_LOGIC", "GND"), ("22uF", "VCC_1V1", "GND"),
                  ("22uF", "VCC_3V3", "GND"), ("1uF", "VCCA_0V9", "GND"), ("1uF", "VCCA_1V8", "GND"), ("1uF", "VDDQ_0V6", "GND"),
                  ("1uF", "VCC_1V8", "GND"), ("1uF", "VCC_SD", "GND"), ("1uF", "LDO6_OUT", "GND"), ("1uF", "LDO7_OUT", "GND"),
                  ("1uF", "LDO8_OUT", "GND"), ("1uF", "LDO9_OUT", "GND"), ("1uF", "VREF", "GND"), ("1uF", "VCC_RTC", "GND"),
                  ("1uF", "VCC_1P8A", "GND"), ("1uF", "VCC_1P8D", "GND"), ("1uF", "CPVDD", "GND"), ("2.2uF", "CPVSS", "GND"), ("2.2uF", "CPP", "CPN"),
                  ("10uF", "VSYS", "GND"), ("22pF", "RTC_XIN", "GND"), ("22pF", "RTC_XOUT", "GND")], 20, 215)
    pg.put("Device:Crystal", "Y2", "32.768 kHz", FP["xt32"], 170, 190, labels={"1": "RTC_XIN", "2": "RTC_XOUT"})
    pg.R("100k", "PMIC_INT", "VCC_3V3", 190, 190); pg.R("100k", "nPOR", "VCC_3V3", 202, 190)
    pg.R("100k", "CLK32K", "VCC_3V3", 214, 190)
    pg.R("4.7k", "I2C0_SCL", "VCC_3V3", 226, 190); pg.R("4.7k", "I2C0_SDA", "VCC_3V3", 238, 190)
    pg.R("10k", "BAT_TS", "GND", 250, 190)
    pg.R("10m 1%", "BAT_N", "GND", 262, 190)
    pg.put("Switch:SW_Push", "SW1", "POWER", FP["sw"], 280, 190, labels={"1": "PMIC_PWRON", "2": "GND"})
    # Auto-power-on pulse generator: POCKET_VCC rising edge (0 -> 3.3/5V) generates ~200-290ms LOW pulse on PMIC_PWRON
    pg.put("Device:C", "C132", "2.2uF", FP["c06"], 280, 145, 1, labels={"1": "POCKET_VCC", "2": "WAKE_GATE"})
    pg.put("Device:R", "R27", "100k", FP["r04"], 295, 145, 1, labels={"1": "WAKE_GATE", "2": "GND"})
    pg.put("Device:D", "D2", "1N4148WS", FP["sod323"], 310, 145, 1, labels={"1": "WAKE_GATE", "2": "GND"})
    pg.put("Transistor_FET:Q_NMOS_GSD", "Q1", "BSS138", FP["sot3"], 330, 145, 1,
           labels={"1": "WAKE_GATE", "2": "GND", "3": "PMIC_PWRON"})
    pg.put("Connector_Generic:Conn_01x02", "J1", "JST-PH 2P (BAT +/-)", FP["jst2"], 300, 190,
           labels={"1": "VBAT", "2": "BAT_N"})
    pg.put("Connector_Generic:Conn_01x04", "J3", "HEADPHONE L/R/SNS/GND",
           "Connector_PinHeader_1.27mm:PinHeader_1x04_P1.27mm_Vertical", 340, 190,
           labels={"1": "HP_L", "2": "HP_R", "3": "HP_SNS", "4": "GND"})
    for i, n in enumerate(("USB_VBUS", "VBAT", "VCC_RTC", "VDD_CPU", "VDD_LOGIC", "VCC_3V3", "VCC_1V1", "GND")):
        pg.put("power:PWR_FLAG", pg.ref("#FLG"), "PWR_FLAG", "", 20 + 8 * i, 300, labels={"1": n})
    # USB-C
    pg.put("Connector:USB_C_Receptacle_USB2.0_16P", "J4", "USB-C", FP["usbc"], 200, 20,
           labels={"A1": "GND", "A4": "USB_VBUS", "A5": "CC1", "A6": "USB_DP", "A7": "USB_DM", "A9": "USB_VBUS", "A12": "GND",
                   "B1": "GND", "B4": "USB_VBUS", "B5": "CC2", "B6": "USB_DP", "B7": "USB_DM", "B9": "USB_VBUS", "B12": "GND",
                   "SH": "GND"}, nc=["A8", "B8"])
    pg.R("5.1k", "CC1", "GND", 250, 20); pg.R("5.1k", "CC2", "GND", 262, 20)
    return pg


# --------------------------------------------------------------------- sheet: pocket
def sheet_pocket():
    pg = Page("pocket", "Analogue Pocket cartridge interface", "A1")
    pg.text("Pocket side powered at POCKET_VCC (3.3 V or 5 V via the slot switch); RK3566 side at VCC_3V3. Direction is fixed per chip.", 10, 8)
    pins = {r["Pocket_pin"]: r for r in pinmap}
    edge = {str(i): f"POCKET_P{i}" for i in range(1, 32)}
    edge["1"] = "POCKET_VCC"; edge["32"] = "GND"
    pg.put("rr:POCKET_EDGE_32", "J5", "Pocket cartridge edge", "rr:Pocket_Cart_Edge_32P_P1.5mm", 20, 20, 1, edge)

    def shifter(ref, x, y, a_nets, b_nets, direction_high):
        lab = {"1": "VCC_3V3", "23": "POCKET_VCC", "24": "POCKET_VCC", "2": "VCC_3V3" if direction_high else "GND",
               "22": "GND", "11": "GND", "12": "GND", "13": "GND"}
        for i in range(8):
            a, b = a_nets[i], b_nets[i]
            if a: lab[str(3 + i)] = a
            if b: lab[str(21 - i)] = b
        ncs = [str(3 + i) for i in range(8) if not a_nets[i]] + [str(21 - i) for i in range(8) if not b_nets[i]]
        pg.put("Logic_LevelTranslator:SN74LVC8T245", ref, "SN74LVC8T245PW", FP["tssop"], x, y, 1, lab, ncs)
        pg.C("100nF", "VCC_3V3", "GND", x + 35, y); pg.C("100nF", "POCKET_VCC", "GND", x + 47, y)

    P = lambda n: f"POCKET_P{n}"
    shifter("U3", 80, 20, [f"BT_D{i}" for i in range(8)], [P(6 + i) for i in range(8)], True)
    shifter("U4", 80, 80, [f"BT_D{8 + i}" for i in range(8)], [P(14 + i) for i in range(8)], True)
    shifter("U5", 80, 140, ["BT_CLK", "I2S3_SCLK", "I2S3_LRCK", "I2S3_SDO", "PK_UART_TX", "PK_SPARE0", "PK_SPARE1", "PK_SPARE2"],
            [P(22 + i) for i in range(8)], True)
    # inputs to the card: pocket -> RK (DIR low).  Unused B inputs tied low.
    ins = ["PK_UART_RX", "PK_BUS_DIR", "PK_VSYNC", "PK_SOFT_RST", "PK_READY"]
    pins_in = [2, 3, 4, 5, 30]
    lab = {"1": "VCC_3V3", "23": "POCKET_VCC", "24": "POCKET_VCC", "2": "GND", "22": "GND", "11": "GND", "12": "GND", "13": "GND"}
    for i, (n, p) in enumerate(zip(ins, pins_in)):
        lab[str(3 + i)] = n; lab[str(21 - i)] = P(p)
    for i in range(5, 8):
        lab[str(21 - i)] = "GND"
    pg.put("Logic_LevelTranslator:SN74LVC8T245", "U6", "SN74LVC8T245PW", FP["tssop"], 80, 200, 1, lab,
           [str(3 + i) for i in range(5, 8)])
    pg.C("100nF", "VCC_3V3", "GND", 115, 200); pg.C("100nF", "POCKET_VCC", "GND", 127, 200)
    pg.put("Logic_LevelTranslator:SN74LVC1T45DBV", "U7", "SN74LVC1T45DBV", FP["sot6"], 80, 250, 1,
           {"1": "VCC_3V3", "2": "GND", "3": "PK_CART_VALID", "4": P(31), "5": "VCC_3V3", "6": "POCKET_VCC"})
    pg.C("100nF", "VCC_3V3", "GND", 110, 250); pg.C("100nF", "POCKET_VCC", "GND", 122, 250)
    pg.R("100k", P(31), "GND", 134, 250)       # keep CART_VALID low until the ARM side has booted
    return pg


# --------------------------------------------------------------------- sheet: storage
def sheet_storage():
    pg = Page("storage", "microSD", "A3")
    pg.text("microSD (boot + games). Card supply VCC_SD (RK817 LDO5, 3.3 V, switchable).", 10, 8)
    L = STK["Connector"]
    name = "Micro_SD_Card"
    pins = L.pinsets(name)
    print("microSD pins:", [(a, b) for a, b, *_ in pins.get(1, pins[min(pins)])])
    m = {"DAT2": "SD_D2", "DAT3/CD": "SD_D3", "CMD": "SD_CMD", "VDD": "VCC_SD", "CLK": "SD_CLK", "VSS": "GND",
         "DAT0": "SD_D0", "DAT1": "SD_D1", "DET": "SD_DET", "DET_A": "SD_DET", "DET_B": "GND", "SHIELD": "GND"}
    lab = {num: m.get(nm, "GND") for num, nm, *_ in pins.get(1, pins[min(pins)])}
    pg.put(f"Connector:{name}", "J6", "microSD", FP["sd"], 20, 20, min(pins) if 1 not in pins else 1, lab)
    for i, n in enumerate(("SD_CMD", "SD_D0", "SD_D1", "SD_D2", "SD_D3")):
        pg.R("10k", n, "VCC_SD", 80 + 12 * i, 20)
    pg.R("10k", "SD_DET", "VCC_3V3", 140, 20)
    pg.C("4.7uF", "VCC_SD", "GND", 80, 45); pg.C("100nF", "VCC_SD", "GND", 92, 45)
    return pg


# --------------------------------------------------------------------- sheet: midi
def sheet_midi():
    pg = Page("midi", "MIDI IN/OUT (3.5mm TRS Type A)", "A3")
    pg.text("MIDI 1.0 over 3.5mm TRS Type A (MMA CA-033, 3.3 V) on RK3566 UART8_M0 (31,250 baud exact from 24 MHz OSC). "
            "MIDI IN is galvanically isolated (Sleeve NC) via TLP2361 optocoupler; MIDI OUT is buffered via SN74LVC1G17.", 10, 8)
    # MIDI IN (J7, TRS Type A: Tip=Pin 5 Sink, Ring=Pin 4 Source, Sleeve=NC for isolation)
    pg.put("Connector_Audio:AudioJack3", "J7", "MIDI IN TRS-A", FP["trs"], 20, 25, 1,
           {"R": "MIDI_IN_R", "T": "MIDI_IN_T"}, ["S"])
    pg.R("330R", "MIDI_IN_R", "MIDI_IN_ANODE", 55, 25)
    pg.put("Device:D", "D1", "1N4148WS", FP["sod323"], 75, 25, 1,
           {"1": "MIDI_IN_ANODE", "2": "MIDI_IN_T"})
    # Toshiba TLP2361: 1=Anode, 3=Cathode, 4=GND, 5=Vo (totem-pole, inverting), 6=VCC; pin 2 does not exist
    pg.put("Isolator:TLP2361", "U9", "TLP2361", FP["so6"], 105, 25, 1,
           {"1": "MIDI_IN_ANODE", "3": "MIDI_IN_T", "4": "GND", "5": "MIDI_RX", "6": "VCC_3V3"})
    pg.dnp_next = True   # R24: Vo pull-up not needed with the totem-pole output (left unpopulated)
    pg.R("4.7k", "MIDI_RX", "VCC_3V3", 145, 25)
    pg.dnp_next = False
    pg.C("100nF", "VCC_3V3", "GND", 157, 25)

    # MIDI OUT (J8, TRS Type A: Tip=Pin 5 Sink via 33R, Ring=Pin 4 Source via 10R, Sleeve=GND)
    pg.put("74xGxx:74LVC1G17", "U10", "SN74LVC1G17DBV", FP["sot5"], 20, 80, 1,
           {"2": "MIDI_TX", "3": "GND", "4": "MIDI_TX_BUF", "5": "VCC_3V3"}, ["1"])
    pg.C("100nF", "VCC_3V3", "GND", 55, 80)
    pg.R("10R", "VCC_3V3", "MIDI_OUT_R", 75, 80)
    pg.R("33R", "MIDI_TX_BUF", "MIDI_OUT_T", 95, 80)
    pg.put("Connector_Audio:AudioJack3", "J8", "MIDI OUT TRS-A", FP["trs"], 120, 80, 1,
           {"R": "MIDI_OUT_R", "T": "MIDI_OUT_T", "S": "GND"})
    return pg


# ------------------------------------------------------------------------ write
def root_sheet(pages):
    items = []
    for i, p in enumerate(pages):
        x, y = 30 + (i % 3) * 80, 40 + (i // 3) * 40
        items.append(
            f'\t(sheet\n\t\t(at {x} {y})\n\t\t(size 60 20)\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n\t\t(dnp no)\n'
            f'\t\t(stroke\n\t\t\t(width 0.1524)\n\t\t\t(type solid)\n\t\t)\n\t\t(fill\n\t\t\t(color 0 0 0 0.0000)\n\t\t)\n'
            f'\t\t(uuid "{p.sheet.strip("/")}")\n'
            f'\t\t(property "Sheetname" "{p.title}"\n\t\t\t(at {x} {y - 1} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left bottom)\n\t\t\t)\n\t\t)\n'
            f'\t\t(property "Sheetfile" "{p.name}.kicad_sch"\n\t\t\t(at {x} {y + 21} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left top)\n\t\t\t)\n\t\t)\n'
            f'\t\t(instances\n\t\t\t(project "{PROJ}"\n\t\t\t\t(path "/{ROOT_UUID}"\n\t\t\t\t\t(page "{i + 2}")\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)')
    txt = (f'(kicad_sch\n\t(version 20250114)\n\t(generator "rr_gen_sch")\n\t(generator_version "1.0")\n\t(uuid "{ROOT_UUID}")\n'
           f'\t(paper "A3")\n\t(title_block\n\t\t(title "Replicant Recompiled Card")\n\t\t(company "DanimanX")\n\t)\n\t(lib_symbols)\n'
           + "\n".join(items) + '\n\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n')
    (OUT / f"{PROJ}.kicad_sch").write_text(txt)


def main():
    pages = [sheet_soc(), sheet_mem(), sheet_pmic(), sheet_pocket(), sheet_storage(), sheet_midi()]
    for p in pages:
        p.write(OUT / f"{p.name}.kicad_sch")
    root_sheet(pages)
    (OUT / f"{PROJ}.kicad_pro").write_text(json.dumps({"meta": {"filename": f"{PROJ}.kicad_pro", "version": 3}}, indent=2))
    sd = "${KICAD10_SYMBOL_DIR}"; fd = "${KICAD10_FOOTPRINT_DIR}"
    sl = ["rr"] + ["Device", "Connector", "Connector_Audio", "Connector_Generic", "Logic_LevelTranslator", "Isolator", "74xGxx", "Transistor_FET", "Switch", "power"]
    fl = ["Capacitor_SMD", "Resistor_SMD", "Inductor_SMD", "Crystal", "Diode_SMD", "Package_SO", "Package_TO_SOT_SMD", "Connector_USB",
          "Connector_Audio", "Connector_Card", "Connector_JST", "Button_Switch_SMD", "Connector_PinHeader_1.27mm"]
    ent = lambda n, u, k: f'  (lib (name "{n}")(type "KiCad")(uri "{u}")(options "")(descr ""))\n'
    (OUT / "sym-lib-table").write_text("(sym_lib_table\n  (version 7)\n" + ent("rr", "${KIPRJMOD}/rr.kicad_sym", 0) +
        "".join(ent(n, f"{sd}/{n}.kicad_sym", 0) for n in sl[1:]) + ")\n")
    (OUT / "fp-lib-table").write_text("(fp_lib_table\n  (version 7)\n" + ent("rr", "${KIPRJMOD}/rr.pretty", 0) +
        "".join(ent(n, f"{fd}/{n}.pretty", 0) for n in fl) + ")\n")
    print("written", [p.name for p in pages])


main()

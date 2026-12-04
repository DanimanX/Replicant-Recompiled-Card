# Replicant Recompiled Card — Hardware (draft v0.4)

> No FPGA on the card. Items marked **(verify)** are not yet confirmed against a primary document. See [VALIDATION.md](VALIDATION.md).
> Cartridge connector and level shifters are inherited from [Replicant Analog Card Rev C](https://github.com/DanimanX/Replicant-Analog-Card).

## 1. Block diagram

```mermaid
flowchart LR
    subgraph POCKET["Analogue Pocket"]
        PF["Pocket FPGA - RR core"]
    end
    PF <--> EDGE["32-pin edge"] <--> LVL["SN74LVC8T245 x3 + 1T45<br/>(slot 3.3/5 V <-> 3.3 V)"] <--> SOC["Rockchip RK3566"]
    SOC <--> DDR["Zetta ZD512M32Z42MD1DNQ-053BT<br/>LPDDR4X 2 GB / 32-bit"]
    SOC <--> PMIC["RK817-5 PMIC (I2C)"]
    SD["microSD"] <--> SOC
    USBC["USB-C"] --> PMIC
    BAT["LiPo"] <--> PMIC
    EDGE -- "VCC 3.3/5 V (sense/backup)" --> PMIC
```

## 2. Pocket link — pin map (from the datasheet pin table)

Full table: [`hardware/rk3566_pinmap.csv`](../hardware/rk3566_pinmap.csv). Direction is fixed per bank, so dynamic BUS_DIR is not used.

- **Video:** 16 data lines = `VOP_BT1120_D0..D15` (GPIO3_A1…C3) + `VOP_BT1120_CLK` (GPIO3_A6). BT.1120 = YCbCr 4:2:2 with embedded sync (SAV/EAV), so **no HS/VS/DE pins are needed**.
- **Audio:** `I2S3_M1` on GPIO4_C3 (SCLK), GPIO4_C4 (LRCK), GPIO4_C5 (SDO).
- **Control:** `UART2_M0` on GPIO0_D1 (TX) / GPIO0_D0 (RX) — the RK3566 default debug UART.
- **No pinmux conflicts:** BT1120 uses GPIO3, I2S3_M1 uses GPIO4_C, UART2_M0 uses GPIO0_D.
- Pins 30 (READY) and 31 (CART_VALID) stay unused for data until `core_top.v` is read (Analogue clamps pin 30 low in 5 V mode).

| Slot pins | Signal | Card side | RK3566 function |
|---|---|---|---|
| 6–13 (bank1) | D0–D7 | out | BT1120 D0–D7 |
| 14–21 (bank2) | D8–D15 | out | BT1120 D8–D15 |
| 22 (bank3[0]) | PCLK | out | BT1120 CLK |
| 23–25 (bank3[1..3]) | I2S | out | I2S3 SCLK/LRCK/SDO |
| 26 (bank3[4]) | UART TX | out | UART2 TX |
| 27–29 (bank3[5..7]) | spare | out | GPIO |
| 2 (BUS_CLK) | UART RX | **in** | UART2 RX |
| 3, 4 | GPIO | in | Pocket ready / frame sync |
| 5 (SOFT_RST_N) | reset | in | PMIC reset path (TBD per power-up sequence) |
| 31 (CART_VALID) | — | out | "ARM booted" |

## 3. Bandwidth
- Video is 16 bit/pixel (YCbCr 4:2:2). 640×480@60 → pixel clock ≈ 25 MHz; 480×360@60 ≈ 13 MHz; 320×240@60 ≈ 6 MHz.
- The LVC8T245 level shifters handle these rates; the real limit is signal integrity across the connector and capture in the Pocket FPGA **(verify the cartridge bus maximum frequency)**.
- Audio I2S 48 kHz/16-bit stereo = 1.5 Mbit/s. Realistic target: **320×240 – 640×480 @ 60 Hz**.

## 4. Memory — LPDDR4X, Zetta ZD512M32Z42MD1DNQ-053BT
- **2 GB (16 Gbit), 512M × 32 = two x16 channels = 32-bit bus**, one die, **200-ball VFBGA 10 × 14.5 mm (seated height ≤ 0.95 mm)**, 1866 MHz / 3732 Mb/s, **0 to +70 °C** (Zetta data sheet addendum). Price ≈ $8.46 at 30 pcs on LCSC (C5140060, snapshot 2026-12-04).
- **LPDDR4X: VDD1 = 1.8 V, VDD2 = 1.1 V, VDDQ = 0.6 V** (LPDDR4 mode would use VDDQ = 1.1 V). The RK3566 supports LPDDR4X with DDRPHY_VDDQ = 0.54 / 0.6 / 0.66 V (min/typ/max). The 0.6 V I/O swing is what saves energy versus DDR3L (1.35 V) or LPDDR4 (1.1 V I/O), and one package replaces two DDR3L chips.
- Single rank: CKE1, CS1 and ODT1 of the SoC stay unused. Signal-to-ball map: [`hardware/memory/rk3566_lpddr4_map.csv`](../hardware/memory/rk3566_lpddr4_map.csv) (67 signals, generated and checked by `tools/gen_ddr_map.py`).
- **Ball map caveat:** the Zetta document found is a one-page addendum with no ball table. The symbol and footprint use the standard 200-ball x32 dual-channel assignment printed in the Micron MT53E1G32D2 data sheet (Fig. 6, the same 10 × 14.5 mm / 0.8 × 0.65 mm grid). **Confirm with Zetta (full data sheet or supplier) before fabricating.**
- Rails: VDD1 1.8 V, VDD2 1.1 V, VDDQ 0.6 V (also RK3566 DDRPHY_VDDQ): follow the Radxa Zero 3W / CM3 schematics, which use LPDDR4 with the RK817 **(verify when copying the power tree)**.
- Commercial temperature only (0–70 °C): fine for a handheld cartridge, but keep it away from the SoC hot spot.
- Controlled impedance, length-matched byte lanes per channel, per Rockchip's layout guide **(guide not yet obtained)**.

## 5. Power (ESTIMATE)
| Block | Typ. | Peak |
|---|---:|---:|
| RK3566 (gaming load) | 1.5–2 W | 3.5 W |
| LPDDR4X (2 GB) | 0.2 W | 0.5 W |
| Level shifters, microSD, PMIC | 0.2 W | 0.4 W |
| **Total** | **~2.2 W** | **~4.5 W** |

- A 500 mAh LiPo (~1.85 Wh) gives roughly 45 min; target **≥ 1000–1500 mAh** depending on the shell volume.
- The slot is **not guaranteed** to supply ~1 A **(verify)** → power from battery/USB-C; use slot VCC only for sensing/backup.
- Thermal: aluminium spreader over the SoC + kernel throttling.

## 6. PMIC — RK817-5 (QFN-68 7×7, 0.35 mm)
3.5 A switch-mode charger with power path, fuel gauge, RTC, codec; 4 synchronous BUCKs (2.5/2.5/1.5/1.5 A), 1 BOOST, 9 LDOs
(datasheet Rev 1.01). Rail assignment to the RK3566 domains (VDD_CPU, VDD_GPU, VDD_NPU, VDD_LOGIC, VCCIO, DDRPHY_VDDQ…) follows the
public Radxa Zero 3W / CM3 and PineNote schematics, which use the RK3566 + RK817 pair **(to be copied and checked during schematic capture)**.

## 7. Footprint / layout risk
- **RK3566 FCCSP-565, body 15.5 × 14.4 mm**: **222 outer-ring balls at 0.4 mm pitch + 343 inner balls at 0.65 mm pitch**, ball Ø0.25 mm. The footprint in `hardware/rr_card/rr.pretty` is generated from the datasheet drawing (inner array centred in the outer 38×35 grid).
- Needs **HDI** (laser micro-vias / via-in-pad, ≤ 75 µm lines) and likely 8 layers. Check the fab's HDI rules before committing.
- LPDDR4X: 200-ball TFBGA 10 × 14.5 mm, 0.8 × 0.65 mm pitch — fine pitch but standard, and the same package the public RK3566 boards route.
- RK817: QFN-68 0.35 mm pitch — fine-pitch but standard.

## 8. Bring-up checklist
1. Rails unloaded (RK817 sequencing). 2. RK3566 maskrom/UART2 console. 3. U-Boot from microSD. 4. LPDDR4X init/training + memtester over the full 2 GB.
5. BT.1120 test pattern → Pocket core capture. 6. I2S audio. 7. Recompiled test game on the Pocket.

## 7. Schematic (v0.5, draft)
Generated by `tools/gen_schematic.py` into `hardware/rr_card/` (open `rr_card.kicad_pro`): root + sheets `soc`, `memory`, `pmic`, `pocket`, `storage`; all connectivity by global labels (404 nets). `kicad-cli sch erc`: 0 errors that indicate wiring faults; 4 expected `pin_to_pin` notes (RK817 SYS pair, unused SN74LVC8T245 inputs tied low).
**Draft power tree — verify against the Radxa Zero 3W / CM3 schematics before layout:** BUCK1 VDD_CPU, BUCK2 VDD_LOGIC (also GPU, NPU, PMU logic), BUCK3 VCC_1V1 (LPDDR4X VDD2, FB divider 3.74k/10k), BUCK4 VCC_3V3 (all VCCIO/PMUIO), LDO1 VCCA_0V9, LDO2 VCCA_1V8, LDO3 VDDQ_0V6 (DRAM + DDRPHY_VDDQ, 400 mA max — check load), LDO4 VCC_1V8 (400 mA max — check load), LDO5 VCC_SD.
Open points: HDMI_TX_REXT and other unused SoC pins are left open; DDRPHY_VDDQL assumed on VDDQ_0V6; USB VBUS detect divider 22k/33k; battery thermistor replaced by a 10k fixed resistor; extra Pocket spare GPIOs assigned in `hardware/rk3566_pinmap.csv`.

# Datasheet validation (2026-12-04)

Primary sources used: **RK3566 Datasheet Rev 1.0** (Pine64 mirror), **RK817 Datasheet Rev 1.01**, **RK809 Datasheet Rev 1.01** (reference only),
**Samsung K4B4G1646E Rev 1.1**, Analogue developer documentation, Linux `rk3568-pinctrl.dtsi`, public Radxa/Pine64 schematics (referenced, not copied).
The earlier Allwinner H700 candidate was dropped (no public ball table); see git history.

| # | Item | Result | Source |
|---|---|---|---|
| 1 | RK3566 memory | ✅ DDR3/DDR3L/DDR4/LPDDR3/LPDDR4/LPDDR4X, up to **8 GB** (DDR3/DDR3L/DDR4); not used simultaneously | RK3566 datasheet |
| 2 | 2× K4B4G1646E = 1 GB | ✅ 2 × 512 MB on a 32-bit bus | calculation + Samsung datasheet |
| 3 | K4B4G1646E-BYMA | ✅ DDR3L 4 Gbit E-die x16, 96-FBGA, 1.35 V (1.28–1.45 V), DDR3L-1866/1600; "BY" = commercial temperature | Samsung datasheet |
| 4 | RK3566 CPU/GPU/NPU | ✅ quad Cortex-A55, Mali-G52 1-Core-2EE, NPU 0.8 TOPS | RK3566 datasheet |
| 5 | Package | ✅ FCCSP565L, body 15.5 × 14.4 mm, ball 0.3 mm, pitch 0.65 & 0.4 mm; 343 inner + 222 outer balls; inner array centred (1.575/1.675 REF dims) | RK3566 datasheet §2.3, Fig 2-3/2-6 |
| 6 | Ball table | ✅ 565 balls extracted → `hardware/rk3566/rk3566_balls.csv` (`tools/extract_rk3566_balls.py`) | RK3566 datasheet §2.5 |
| 7 | Parallel video out | ⚠ datasheet lists **VOP_BT656 / VOP_BT1120** pins (GPIO3_A1…C3 + CLK) and the kernel has `bt1120` pinctrl; **no RGB888 pin names**. Output mode of VOP2 must be confirmed in the TRM (a kernel mailing-list thread says VOP2 can emit parallel RGB 565/666/888) | datasheet + kernel pinctrl |
| 8 | PMIC | ✅ RK817: QFN-68 7×7 mm, 0.35 mm pitch; charger up to 3.5 A with power path; fuel gauge; RTC; codec; BUCK1/2 2.5 A, BUCK3/4 1.5 A, BOOST 1.5 A, 9 LDO | RK817 datasheet |
| 9 | Pinmux conflicts for the Pocket link | ✅ BT1120 (GPIO3) + I2S3_M1 (GPIO4_C) + UART2_M0 (GPIO0_D) do not overlap | datasheet pin table |
| 10 | Analogue cartridge voltage | ✅ 3.3 V or 5 V set by a mechanical switch | Analogue docs |
| 11 | Pin 30 / safe state | ⚠ pin 30 is clamped low in 5 V mode until the core asserts a control; cart IO must be left in a safe state at boot | Analogue docs |
| 12 | Cartridge bus max frequency | ❌ not found; read `core_top.v` and measure | — |
| 13 | DDR3L on RK3566 in practice | ⚠ supported by the datasheet, but every public RK3566 board uses LPDDR4 → DDR training/parameters need validation | public board schematics |

## Consequences
- Video link switches to **BT.1120** (16 data + CLK, embedded sync) → fewer pins than RGB+sync, Pocket core converts YCbCr→RGB.
- PMIC is **RK817-5** (has charger + fuel gauge; RK809 has no charger path for a single LiPo use).
- Layout is **HDI**: the 0.4 mm outer ring is the main manufacturing risk.

## Still needed
1. RK3566 **TRM Part 1** (VOP output modes) and Rockchip's **hardware design guide / DDR layout guide**.
2. `core_top.v` from the openFPGA template (cart pins, timing).

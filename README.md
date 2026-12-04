<p align="center"><img src="assets/logo.svg" width="220" alt="Replicant Recompiled Card"></p>

# Replicant Recompiled Card

### RR — By DanimanX

An open-hardware **ARM co-processor cartridge for the Analogue Pocket**. It carries a **Rockchip RK3566** SoC
(4× Cortex-A55, Mali-G52 2EE) with **1 GB of DDR3L** (2× Samsung K4B4G1646E-BYMA on a 32-bit bus), an **RK817** PMIC
(charger + fuel gauge) and a microSD slot. **There is no FPGA on the card**: it uses the **Cyclone V FPGA inside the Pocket itself**.

The result is a hybrid system. A core running in the Pocket's FPGA acts as the bridge (video, audio, input) while the
cartridge's ARM runs **recompiled games** (native ARM64 ports using the GPU).

| Project | What it is |
|---|---|
| [Replicant Analog Card](https://github.com/DanimanX/Replicant-Analog-Card) | Cartridge **with its own FPGA** (Cyclone V) |
| **Replicant Recompiled Card** (this repo) | **ARM-only** cartridge; the FPGA is the Pocket's |

> Status: **v0.4 — architecture + KiCad libraries generated from datasheets.** No schematic or PCB yet. See [docs/ROADMAP.md](docs/ROADMAP.md).

## How it works

```
 Analogue Pocket
 ┌────────────────────────────┐   32 pins     ┌─────────────────────────┐
 │ Pocket FPGA (RR core)      │◄─────────────►│ Replicant Recompiled    │
 │  · captures BT.1120 video  │ (level shift) │  · RK3566 (ARM64)       │
 │  · receives I2S audio      │               │  · 2× DDR3L = 1 GB      │
 │  · sends input / control   │               │  · microSD (boot/ROMs)  │
 │  → screen + speaker        │               │  · RK817 PMIC + LiPo    │
 └────────────────────────────┘               └─────────────────────────┘
```

Details: [docs/HARDWARE.md](docs/HARDWARE.md) (pin map, power, footprint, bring-up),
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/VALIDATION.md](docs/VALIDATION.md) (what was checked against which datasheet).

## Why RK3566

Fully documented and widely used: public datasheet, public RK817/RK809 PMIC datasheets, mainline Linux support, and public
reference schematics (Radxa Zero 3W, Radxa CM3, Pine64 SOQuartz/PineNote). The DDR3L interface is supported (up to 8 GB).

## Open issues

1. **Memory (decided):** 1 GB = 2× K4B4G1646E-BYMA (DDR3L 4 Gbit x16) on the RK3566's 32-bit DDR bus. All public RK3566 boards use LPDDR4, so the DDR3L bring-up parameters are new work.
2. **Package:** FCCSP-565, 15.5 × 14.4 mm, **0.4 mm outer ring + 0.65 mm inner array** → HDI (laser micro-vias, fine lines). This is the hardest part of the PCB.
3. **Video format:** the RK3566 exposes **BT.656/BT.1120** parallel output pins (YCbCr 4:2:2, embedded sync), not RGB888 pins. The core in the Pocket converts to RGB. Confirm the VOP output mode in the TRM.
4. **Power:** the RK3566 + DDR3L is a ~2–4 W load; the slot is not guaranteed to supply that → own battery + USB-C.
5. **Pocket core:** the RR core (openFPGA/APF) still has to be written.

## Repository layout

```
assets/        logo
docs/          architecture, hardware, validation, roadmap
hardware/      BOM, RK3566 ball table + Pocket pin map, KiCad library (rr_card/); schematic pending
tools/         gen_lib.py (symbols + footprints from datasheets), extract_rk3566_balls.py
pocket-core/   (pending) openFPGA core for the Pocket's FPGA
arm/           (pending) minimal Linux image + recompiled-game launcher
```

## License

GPL-3.0 (see `LICENSE`). Dragon Ball and Mega Man are trademarks of their owners; the logo is an original tribute and is not affiliated.

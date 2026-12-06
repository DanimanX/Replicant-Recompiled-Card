<p align="center"><img src="assets/logo.svg" width="220" alt="Replicant Recompiled Card"></p>

# Replicant Recompiled Card

### RR — By DanimanX

An open-hardware **ARM co-processor cartridge for the Analogue Pocket**. It carries a **Rockchip RK3566** SoC
(4× Cortex-A55, Mali-G52 2EE) with **2 GB of LPDDR4X** (one Zetta ZD512M32Z42MD1DNQ-053BT, 32-bit, 0.6 V I/O for low power and low cost), an **RK817** PMIC
(charger + fuel gauge) and a microSD slot. **There is no FPGA on the card**: it uses the **Cyclone V FPGA inside the Pocket itself**.

The result is a hybrid system. A core running in the Pocket's FPGA acts as the bridge (video, audio, input) while the
cartridge's ARM runs **recompiled games** (native ARM64 ports using the GPU).

| Project | What it is |
|---|---|
| [Replicant Analog Card](https://github.com/DanimanX/Replicant-Analog-Card) | Cartridge **with its own FPGA** (Cyclone V) |
| **Replicant Recompiled Card** (this repo) | **ARM-only** cartridge; the FPGA is the Pocket's |

> Status: **v0.6d — 6-layer PCB routed with LPDDR4X bus (57/68 SDRAM nets + power/signal links routed, 0 new DRC errors, In1/In4 solid GND planes).** See [docs/ROADMAP.md](docs/ROADMAP.md) and [docs/ROUTING_PLAN.md](docs/ROUTING_PLAN.md).

## How it works

```
 Analogue Pocket
 ┌────────────────────────────┐   32 pins     ┌─────────────────────────┐
 │ Pocket FPGA (RR core)      │◄─────────────►│ Replicant Recompiled    │
 │  · captures BT.1120 video  │ (level shift) │  · RK3566 (ARM64)       │
 │  · receives I2S audio      │               │  · LPDDR4X 2 GB         │
 │  · sends input / control   │               │  · microSD (boot/ROMs)  │
 │  → screen + speaker        │               │  · RK817 PMIC + LiPo    │
 └────────────────────────────┘               └─────────────────────────┘
```

Details: [docs/HARDWARE.md](docs/HARDWARE.md) (pin map, power, footprint, bring-up),
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/VALIDATION.md](docs/VALIDATION.md) (what was checked against which datasheet).

## Why RK3566

Fully documented and widely used: public datasheet, public RK817/RK809 PMIC datasheets, mainline Linux support, and public
reference schematics (Radxa Zero 3W, Radxa CM3, Pine64 SOQuartz/PineNote). LPDDR4/LPDDR4X is supported and is what the public RK3566 boards use, so the memory wiring has direct references.

## Open issues

1. **Memory (decided):** one **LPDDR4X** package, **Zetta ZD512M32Z42MD1DNQ-053BT** — 2 GB (16 Gbit, 512M × 32 = two x16 channels), 200-ball VFBGA 10 × 14.5 mm, VDDQ 0.6 V, 3732 Mb/s, about **$8.5** on LCSC at 30 pcs. LPDDR4X keeps I/O power low and one package replaces two DDR3L chips. Its data sheet is a one-page addendum without a ball map, so the ball map is assumed to be the standard 200-ball x32 map (as printed in the Micron MT53E1G32D2 data sheet) and **must be confirmed with Zetta before fabrication**. Operating range is 0–70 °C. Alternatives and prices: [docs/MEMORY_OPTIONS.md](docs/MEMORY_OPTIONS.md).
2. **Package:** FCCSP-565, 15.5 × 14.4 mm, **0.4 mm outer ring + 0.65 mm inner array** → HDI (laser micro-vias, fine lines). This is the hardest part of the PCB.
3. **Video format:** the RK3566 exposes **BT.656/BT.1120** parallel output pins (YCbCr 4:2:2, embedded sync), not RGB888 pins. The core in the Pocket converts to RGB. Confirm the VOP output mode in the TRM.
4. **Power:** the RK3566 + LPDDR4X is a ~2–4 W load; the slot is not guaranteed to supply that → own battery + USB-C.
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

## Board preview (v0.6d — LPDDR4X + power/signal routing)

![3D render of the routed Replicant Recompiled Card PCB](docs/media/pcb_spin.gif)

| Top (`F.Cu`) | Bottom (`B.Cu`) |
|---|---|
| ![PCB Top View](docs/media/pcb_top.png) | ![PCB Bottom View](docs/media/pcb_bottom.png) |

Generated with `tools/gen_pcb.py`, Freerouting (non-DDR pass), `tools/ddr_router.cpp` + `tools/route_ddr.py` (4-layer PathFinder LPDDR4X router with exact floating-point DRC obstacle checks), and `tools/route_remaining.cpp` + `tools/route_remaining.py` (0.025 mm incremental finisher), rendered with `kicad-cli pcb render`.

**Current routing & DRC status (`kicad-cli pcb drc`):**
- **Stack-up:** 6 layers / 1.0 mm (JLC06101H-1080), **In1.Cu and In4.Cu are 100% solid GND planes** (0 signal tracks on plane layers), 0.30/0.15 mm filled via-in-pad (POFV), 0.095–0.14 mm LPDDR4X traces.
- **Routing progress:** **57 / 68 LPDDR4X + DRAM_ZQ nets routed** (including `DIFF_A_CLK`, `DIFF_A_DQS0`, `DIFF_B_CLK`, `DIFF_B_DQS0`, `DIFF_B_DQS1`, `LPDDR4_RESETn`, `DRAM_ZQ`) and **+42 power/signal links closed** (unconnected reduced from **151 → 53**: 11 dense U1-outer-ring LPDDR4X nets + 42 non-DDR links remaining for final manual push-and-shove in KiCad).
- **DRC violations:** **0 new violations** (`0` DDR violations, `0` hole-to-hole/co-located drill faults; only the pre-existing 8 passive clearance overlaps, 1 passive short, and 32 expected J5 edge-finger warnings remain). See [docs/ROUTING_PLAN.md](docs/ROUTING_PLAN.md) and [docs/ROADMAP.md](docs/ROADMAP.md).

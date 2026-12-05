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

> Status: **v0.4 — architecture + KiCad libraries generated from datasheets.** No schematic or PCB yet. See [docs/ROADMAP.md](docs/ROADMAP.md).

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

## Board preview (partially routed)

![3D render of the partially routed board](docs/media/pcb_spin.gif)

Generated with `tools/gen_pcb.py` (placement + via-in-pad fan-out), Freerouting 2.6.0 and `tools/import_ses.py`, rendered with `kicad-cli pcb render`. **The board is not finished.** 6 layers / 1.0 mm, 0.1/0.1 mm traces, 0.3/0.15 mm filled via-in-pad, GND (In1) and 3.3 V (In4) planes, 3D bodies for the BGA/QFN parts. Left to do by hand in KiCad: all LPDDR4X nets (length-matched, controlled impedance; ~68 unconnected items) and ~45 other single links (inner-array SD/BT/power balls). DRC with the project rules: no hole-to-hole or via faults, 8 passive overlap clearances, 1 short, 32 expected edge-finger warnings on J5. Fabricator support for via-in-pad (POFV) in 6 layers must be confirmed. See `docs/ROADMAP.md`.

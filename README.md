<p align="center"><img src="assets/logo.svg" width="220" alt="RR Card — Replicant Recompiled Card"></p>

# RR Card — Replicant Recompiled Card

### By DanimanX

An open-hardware **ARM co-processor cartridge for the Analogue Pocket**. It carries a **Rockchip RK3566** SoC
(4× Cortex-A55, Mali-G52 2EE) with **2 GB of LPDDR4X** (one CXMT `CXDB4CBAM-MK-A` / alt `CXDB4ABAM-MK`, 32-bit, 0.6 V I/O for low power and low cost), an **RK817** PMIC
(charger + fuel gauge) and a microSD slot. **There is no FPGA on the card**: it uses the **Cyclone V FPGA inside the Pocket itself**.

The result is a hybrid system. A core running in the Pocket's FPGA acts as the bridge (video, audio, input) while the
cartridge's ARM runs **recompiled games** (native ARM64 ports using the GPU).

| Project | What it is |
|---|---|
| [Replicant Analog Card](https://github.com/DanimanX/Replicant-Analog-Card) | Cartridge **with its own FPGA** (Cyclone V) |
| **Replicant Recompiled Card** (this repo) | **ARM-only** cartridge; the FPGA is the Pocket's |

> **Wi-Fi prototype** — Current KiCad sources include a hand-soldered BL-R8188EU1 (RTL8188ETV) on USB_HOST3. See [assembly, checks and Linux configuration](docs/WIFI.md). Use only the [Wi-Fi manufacturing set](hardware/jlcpcb/wifi-prototype/) for this revision. Check the [U11 template](docs/U11.pdf) against a sample and review assembly clearances before ordering.
>
> Released baseline: **v0.9 — 8-layer PCB 100% routed (416 / 416 nets, 0 DRC errors) with dual 3.5 mm TRS MIDI IN/OUT (MMA Type A on UART8) + 705068 2500 mAh LiPo shell + Analogue Pocket openFPGA core compiled in Quartus 25.1 (`bitstream.rbf_r`, 6% ALMs, 0 timing errors) + minimal RK3566 Linux image (`sdcard.img`) & PortMaster-style `.sh` launcher menu ready.** See [docs/ROADMAP.md](docs/ROADMAP.md) and [Releases](https://github.com/DanimanX/Replicant-Recompiled-Card/releases).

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

## Design status & remaining bring-up items

- [x] **Memory:** One **LPDDR4X** package, **CXMT `CXDB4CBAM-MK-A`** (alt: **`CXDB4ABAM-MK`**, 2 GB 1-rank, 200-ball FBGA, LCSC `C20598565`), 68/68 DRAM nets routed with differential pairs on 8L stackup. Details: [docs/MEMORY_OPTIONS.md](docs/MEMORY_OPTIONS.md). **Note:** `CXDB4CBAM-MK-A` (`C20598565`) has **no stock at JLCPCB**, so it must be supplied by the customer (consignment / parts-sourced-by-customer) for PCBA. The JLCPCB BOM (`hardware/jlcpcb/bom_jlcpcb.csv`) has been corrected (LCSC codes re-checked, U9 now Toshiba TLP2361, C95/C96 now 22 µF `C59461`).
  - *Optional:* **Rayson `RS512M32LO4D1BDS-46IT`** (2 GB 1-rank, 200-ball FBGA, -40 to +95 °C). Its [datasheet](https://file.huaqiu.com/web2/M00/49/EB/poYBAGKjFoGAKRq9AHUfazciCho348.pdf) ball map, package and voltages match the current design, so no PCB change is needed. Not yet tested on hardware; the JLCPCB BOM still lists the CXMT part.
- [x] **FCCSP-565 HDI PCB:** 15.5 × 14.4 mm RK3566 (0.4 mm outer / 0.65 mm inner pitch) **100% routed (416 / 416 nets, 0 DRC errors)** on 8-layer ENIG + POFV (`JLC08121H-3313`); JLCPCB Gerbers, BOM & CPL ready in `hardware/jlcpcb/`.
- [x] **Power & MIDI:** Dedicated **705068 LiPo (2500–2800 mAh, 7 × 50 × 68 mm, 2-pin JST-PH 2.0 mm, sourced separately — excluded from PCBA BOM)** + USB-C + RK817 PMIC + **automatic core-launch power-on (`POCKET_VCC` RC edge detector → `BSS138` → `PMIC_PWRON`) & 15 s auto-power-off watchdog in `rr-launcher`** + **2× top-edge 3.5 mm TRS MIDI IN/OUT (MMA Type A, 3.3 V)** on `UART8_M0` (optically isolated via Toshiba `TLP2361`, buffered via `SN74LVC1G17`), integrated in schematic, PCB, DTS, and 3D-printable shell (`hardware/shell/`).
- [x] **Pocket openFPGA core:** Written and compiled in Quartus Prime 25.1 (`5CEBA4F23C8`, **6% ALMs**, 0 timing errors) with BT.1120 capture, YCbCr→RGB (runtime BT.601/BT.709 & Y-byte-order toggles in `interact.json`), 4-line M10K CDC video bridge, I2S3→DAC audio, and 1 Mbaud UART input/control (`pocket-core/dist/`).
- [x] **Minimal RK3566 Linux image & launcher:** Buildroot 2024.11 LTS image (`sdcard.img`: U-Boot + `rkbin` + Linux 6.11.8 + Mesa Panfrost + SDL2 KMSDRM + ALSA) + `rr-launcher` 640×480 menu & PortMaster-style `/ports/*.sh` runner with `/dev/uinput` gamepad bridge.
- [ ] **Rev A hardware bring-up (pending physical PCB):** Confirm on real silicon the RK3566 VOP2 BT.1120 byte lane (`Y_ON_HIGH`, toggleable in `interact.json`), Pocket cartridge bank bit order, pin 30 clamp behavior, and LPDDR4X timing calibration with `rk3566_ddr_1056MHz_v1.18.bin`.

## How to use (openFPGA Core + Minimal Linux Image)

![How to use the Replicant Recompiled Card core and minimal Linux image](docs/media/usage_walkthrough.gif)

1. **Analogue Pocket microSD:** Copy `pocket-core/dist/Cores/` and `pocket-core/dist/Platforms/` (or unzip the `DanimanX.RRCard-openFPGA.zip` release asset) to the root of your Pocket's microSD card.
2. **RR Card microSD:** Flash `sdcard.img` (from the `0.0.1` release or built via `./arm/build-image.sh`) to the cartridge's microSD card. It creates three partitions: `RR_BOOT` (kernel + DTB), `rootfs` (minimal BusyBox + Mesa Panfrost + SDL2 KMSDRM + `rr-launcher`), and **`RR_PORTS`** (FAT32).
3. **Add recompiled games (PortMaster `.sh` style):** Plug the RR Card microSD into any PC and drop your ARM64 recompiled game folders + `.sh` launcher scripts into the `RR_PORTS` partition (see [`arm/ports/`](arm/ports/) for `control.txt`, `HelloRecomp.sh`, and `port.json` templates).
4. **Boot & Play:** Insert the RR Card into the Analogue Pocket, launch **openFPGA → Co-Processor → RRCard**. The Cyclone V core displays a live hardware diagnostic screen (`CART_VALID`, `UART_LINK`, `BT1120_LOCK`) while the RK3566 boots minimal Linux in seconds, then switches automatically to the **640×480 `rr-launcher` menu**.
   - Navigate with the Pocket **D-Pad** and press **A** to launch any `.sh` port.
   - Pocket buttons & Dock analog sticks are automatically exposed to games as a standard Linux `/dev/uinput` gamepad (`Analogue Pocket RR Controller`) over UART2 (1 Mbaud).
   - Hold **`Select + Start`** (1.2 s) or select **`Return to RR Menu`** in the Analogue Pocket openFPGA Core Settings menu to cleanly exit back to the launcher.

## Repository layout

```
assets/        logo
docs/          architecture, hardware, validation, roadmap, media GIFs
hardware/      BOM, RK3566 ball table + Pocket pin map, KiCad 8L PCB, JLCPCB Gerbers, 3D shell
tools/         PCB/schematic/shell generators and usage GIF generator
pocket-core/   Analogue Pocket openFPGA core (Quartus 25.1 project, RTL, dist/ bitstream.rbf_r)
arm/           Minimal RK3566 Linux image (Buildroot + DTS + Docker builder) & PortMaster-style rr-launcher
```

## License

GPL-3.0 (see `LICENSE`).

## 3D-Printable Cartridge Shell · Wi-Fi prototype

![3D Cartridge Shell Preview](docs/media/shell_preview_v09.png)

| Cartridge Shell (360°) | Inserted in Analogue Pocket (360°) |
|---|---|
| <img src="docs/media/shell_spin_v09.gif" width="360" alt="3D spin of the RR Card cartridge shell"> | <img src="docs/media/pocket_inserted_v09.gif" width="360" alt="3D spin of the RR Card inserted into the Analogue Pocket"> |

Parametric 2-part enclosure sized for the **Analogue Pocket** cartridge bay (`60.5 mm` lower slot tongue × `73.0 mm` upper bay × `79.0 mm` total height, `7.8 mm` lower tongue preserving the 5 V sense shoulder, `19.6 mm` rear upper bay for RK3566 + Al spreader + **705068 2500–2800 mAh LiPo** mounted horizontally), with exact cutouts for `J6` (microSD + finger crescent), `J4` (USB-C), **`J7` / `J8` (2× 3.5 mm TRS MIDI IN/OUT)**, side-edge `SW1` (POWER), `J5` (32-pin gold edge fingers), RK3566/LPDDR4X cooling vents, M2.5 screw bosses, and **RR Card + Replicant Star** engraving on the front face:
- [rr_card_shell_front.stl](hardware/shell/rr_card_shell_front.stl) — Front half (7.95 cm³, watertight manifold; 60.5 mm width clears Pocket 61 mm slot rails)
- [rr_card_shell_back.stl](hardware/shell/rr_card_shell_back.stl) — Rear half with closed 73 mm horizontal 705068 LiPo bay, retention ribs & vents (13.10 cm³, watertight manifold)
- [rr_card_shell_pair.stl](hardware/shell/rr_card_shell_pair.stl) — Both halves side-by-side ready for slicing (PLA/PETG/Resin, 0.16 mm layer height, no supports)
- [rr_card_shell.scad](hardware/shell/rr_card_shell.scad) — Parametric OpenSCAD source (also reproducible via `tools/gen_shell.py`)

## Wi-Fi prototype · 8-layer PCB

The rear view shows the optional BL-R8188EU1 module at the upper right. The [manufacturing files](hardware/jlcpcb/wifi-prototype/) include 185 placements. Solder U11 and its antenna cable by hand. Use the updated shell for the revised MIDI IN position.

[KiCad 10.0.9 DRC](hardware/jlcpcb/wifi-prototype/drc_report.json) reports zero violations, open connections or differences between schematic and PCB. See the [assembly notes](docs/WIFI.md) for the four schematic warnings, the compact capacitor footprints and the checks that still need hardware.

![3D render of the routed Replicant Recompiled Card PCB](docs/media/pcb_spin_v09.gif)

| Top (`F.Cu`) | Bottom (`B.Cu`) |
|---|---|
| ![PCB Top View](docs/media/pcb_top_v09.png) | ![PCB Bottom View](docs/media/pcb_bottom_v09.png) |

Generated with `tools/gen_pcb.py`, `tools/patch_pcb_midi.py`, Freerouting, `tools/ddr_router.cpp` + `tools/route_ddr.py`, and `tools/route_remaining.cpp` + `tools/route_remaining.py` (8-layer 0.025 mm incremental router with POFV-preserving rip-up & reroute), rendered with `tools/render_pcb.py`.

**v0.9 baseline routing & DRC status (`kicad-cli pcb drc`):**
- **Stack-up:** **8 layers / 1.2 mm ENIG + POFV** (`JLC08121H-3313`: `F.Cu / In1.Cu [GND] / In2.Cu / In3.Cu / In4.Cu / In5.Cu / In6.Cu [GND] / B.Cu`), **In1.Cu and In6.Cu are 100% solid GND planes** (0 signal tracks on plane layers), `0.26–0.30 / 0.15 mm` filled via-in-pad (POFV), `0.092–0.14 mm` traces.
- **Routing completeness:** **416 / 416 nets routed (100.0%, `0` unconnected)** — all **68 / 68 LPDDR4X + DRAM_ZQ nets** (including all 6 differential pairs `A_CLK`, `A_DQS0`, `A_DQS1`, `B_CLK`, `B_DQS0`, `B_DQS1`), **MIDI IN/OUT (`UART8_M0`)**, and all **348 / 348 power & signal nets** closed.
- **DRC violations:** **`0` real DRC errors** (`0` clearance, `0` shorts, `0` hole-to-hole / hole-clearance, `0` dangling tracks/vias; only the expected `copper_edge_clearance` warnings on the J5 Analogue Pocket gold edge fingers remain).
- **Manufacturing files (`hardware/jlcpcb/`):** ready-to-upload `ReplicantRecompiledCard_v0.9_8L_gerbers.zip` (8-layer Gerbers + Excellon drills), `bom_jlcpcb.csv` (185 parts with LCSC #s including CXMT `CXDB4CBAM-MK-A` `C20598565`, dual 3.5 mm TRS MIDI jacks, and auto-power-on `BSS138` circuit; 705068 LiPo battery excluded from BOM), `cpl_jlcpcb.csv` (185 placements), and `drc_report.json`. See [docs/ROUTING_PLAN.md](docs/ROUTING_PLAN.md) and [docs/ROADMAP.md](docs/ROADMAP.md).

# Roadmap

- [x] v0.0 Concept, logo
- [x] v0.2 Redesign: no on-card FPGA, use the Pocket's FPGA
- [x] v0.3 Datasheet validation ([VALIDATION.md](VALIDATION.md))
- [x] v0.4 **SoC changed to RK3566 + RK817**; KiCad library generated from datasheets (`tools/gen_lib.py`): RK3566 (565 balls, 9 units), RK817, Pocket edge
- [x] v0.4b **Memory changed to LPDDR4X**; final choice **CXMT `CXDB4CBAM-MK-A` (alt: `CXDB4ABAM-MK`, 2 GB 1-rank, LCSC `C20598565`)**: symbol, footprint and RK3566↔DRAM signal map generated
- [x] v0.5 (done: 5 sheets, ERC 4 benign warnings, 404 nets) - Schematic (KiCad): RK817 rails, LPDDR4X, RK3566, Pocket connector + level shifters, microSD, USB-C, battery
- [x] v0.6 Layout (HDI 8-layer ENIG + POFV) + DRC = 0 real errors / 0 unconnected (404/404 nets routed) + JLCPCB manufacturing package (`hardware/jlcpcb/`)
- [x] v0.7 `pocket-core/`: Full Analogue Pocket openFPGA core (`core_top.v`, `rr_video_bridge.v`, `rr_ctrl.v`, 25.2 MHz video PLL, 12.288 MHz audio PLL, APF JSONs) compiled with Quartus 25.1 (`5CEBA4F23C8`, 6% ALMs, 0 timing errors) → `bitstream.rbf_r` ready
- [x] v0.8 `arm/`: Minimal Buildroot RK3566 Linux image (`BR2_EXTERNAL`, `rk3566-rr-card.dts`, `genimage.cfg`, Docker `build-image.sh`) + `rr-launcher` (640×480 framebuffer menu, PortMaster-style `/ports/*.sh` runner, UART↔`uinput` gamepad bridge, host unit tests passing)
- [ ] v0.9 **README media: animated 3D PCB render and exploded-assembly GIFs, like the Replicant Analog Card repo** (kicad-cli 3D renders + ffmpeg)
- [ ] v1.0 Rev A prototype

- [x] v0.6a PCB netlist import + placement-only board (`hardware/rr_card/rr_card.kicad_pcb`, 173 footprints, 404 nets, unrouted) and spin GIF in README
- [x] v0.6b outline from the Analog Card, 6-layer stackup + rules, GND/3V3 planes, 3D bodies for U1/U2/U8 (`tools/gen_3d.py`)
- [~] v0.6c routing, status: placement with via-in-pad fan-out (0.3/0.15 mm, 0.1/0.1 mm traces; U1 outer row = F.Cu stubs) + Freerouting 2.6.0 (`tools/import_ses.py`). Result: 109 connections left by the router; DRC (project rules) 0 clearance faults except 8 passive-placement overlaps + 1 short (unplaced passives), 32 edge-finger warnings on J5 (expected). All LPDDR4X nets (DQ/DQS/DM/CA/CK) were deliberately stripped to be routed by hand with length matching and controlled impedance (~80 unconnected items); ~50 other items (SD, BT_D, VDD_CPU, VCC_SD, ...) remain (second Freerouting round: 113 unconnected total after stripping LPDDR4X; plane check: GND In1 and 3V3 In4 each one main plane of ~3650 mm2, no major islands). Not yet done: LPDDR4X manual routing, plane-island check, thermal vias, fabricator check of via-in-pad (POFV) in 6 layers/1.0 mm
- [x] v0.6d–v0.7 **8-layer upgrade (`JLC08121H-3313`: In1 & In6 solid GND planes) + full routing closure**: all 8 passive overlaps + 1 short fixed, 257 NC vias cleaned, **404 / 404 nets routed (0 unconnected)**, **0 real DRC errors** (only 32 expected J5 edge-finger warnings), JLCPCB 8L Gerbers/BOM/CPL regenerated in `hardware/jlcpcb/`.
- [~] v0.7 pocket-core: RTL simulated with Icarus (3 checks pass, 2 bugs found and fixed), cart-port wrapper added; Quartus build, scaler, openFPGA integration pending
- [~] v0.8 arm: UART protocol library + host test done; no kernel/U-Boot image, launcher or DT node for the BT.1120 output yet (needs RK3566 TRM and a cross-toolchain)

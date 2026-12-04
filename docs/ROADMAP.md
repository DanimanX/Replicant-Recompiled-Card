# Roadmap

- [x] v0.0 Concept, logo, memory decision (1 GB, 2× K4B4G1646E-BYMA)
- [x] v0.2 Redesign: no on-card FPGA, use the Pocket's FPGA
- [x] v0.3 Datasheet validation ([VALIDATION.md](VALIDATION.md))
- [x] v0.4 **SoC changed to RK3566 + RK817**; KiCad library generated from datasheets (`tools/gen_lib.py`): RK3566 (565 balls, 9 units), RK817, K4B4G1646E, Pocket edge
- [ ] v0.5 Schematic (KiCad): RK817 rails, DDR3L, RK3566, Pocket connector + level shifters, microSD, USB-C, battery
- [ ] v0.6 Layout (HDI) + DRC; adapt the generator from Replicant Analog Card
- [ ] v0.7 `pocket-core/`: BT.1120 capture, I2S RX, UART, scaler
- [ ] v0.8 `arm/`: minimal Linux image + recompiled-game launcher
- [ ] v0.9 **README media: animated 3D PCB render and exploded-assembly GIFs, like the Replicant Analog Card repo** (kicad-cli 3D renders + ffmpeg)
- [ ] v1.0 Rev A prototype

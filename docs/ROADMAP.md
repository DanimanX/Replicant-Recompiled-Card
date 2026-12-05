# Roadmap

- [x] v0.0 Concept, logo
- [x] v0.2 Redesign: no on-card FPGA, use the Pocket's FPGA
- [x] v0.3 Datasheet validation ([VALIDATION.md](VALIDATION.md))
- [x] v0.4 **SoC changed to RK3566 + RK817**; KiCad library generated from datasheets (`tools/gen_lib.py`): RK3566 (565 balls, 9 units), RK817, Pocket edge
- [x] v0.4b **Memory changed to LPDDR4X**; final choice **Zetta ZD512M32Z42MD1DNQ-053BT (2 GB, ≈$8.46)**: symbol, footprint and RK3566↔DRAM signal map generated
- [x] v0.5 (done: 5 sheets, ERC 4 benign warnings, 404 nets) - Schematic (KiCad): RK817 rails, LPDDR4X, RK3566, Pocket connector + level shifters, microSD, USB-C, battery
- [ ] v0.6 Layout (HDI) + DRC; adapt the generator from Replicant Analog Card
- [~] v0.7 `pocket-core/`: BT.1120 capture, YCbCr->RGB, I2S RX, UART written + testbench (not simulated yet); scaler and openFPGA integration pending
- [~] v0.8 `arm/`: boot/kernel plan, device-tree overlay sketch and UART protocol draft; no image built yet
- [ ] v0.9 **README media: animated 3D PCB render and exploded-assembly GIFs, like the Replicant Analog Card repo** (kicad-cli 3D renders + ffmpeg)
- [ ] v1.0 Rev A prototype

- [x] v0.6a PCB netlist import + placement-only board (`hardware/rr_card/rr_card.kicad_pcb`, 173 footprints, 404 nets, unrouted) and spin GIF in README
- [x] v0.6b outline from the Analog Card, 6-layer stackup + rules, GND/3V3 planes, 3D bodies for U1/U2/U8 (`tools/gen_3d.py`)
- [ ] v0.6c routing. Passives are now placed next to their pins (shorts removed, DRC ~670 violations / ~500 unconnected). Freerouting 2.6.0 attempt (6 layers, 0.4/0.2 mm through vias, 4 passes, ~55 min): fan-out escaped 61% of SMD pins and 274 of 913 connections stayed unrouted; the optimizer never finished, so the result was discarded. Conclusion: the RK3566 0.4 mm ring needs a manual HDI fan-out (microvias / via-in-pad, finer stackup) before any autorouter pass

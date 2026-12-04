# Hoja de ruta

- [x] v0.0 Concepto, logo, RAM 1 GB (2× K4B4G1646E-BYMA)
- [x] v0.2 Rediseño sin FPGA propia: usa el FPGA de la Pocket; mapa de pines LCD RGB + I2S + UART
- [x] v0.3a Validación parcial ([VALIDATION.md](VALIDATION.md)); KiCad 10.0.8 instalado
- [ ] v0.3b Datasheet H700 (pinmux PD), AXP717, PDF Samsung, `core_top.v`
- [ ] v0.4 Esquemático KiCad (hardware/)
- [ ] v0.5 Layout + DRC (adaptar `tools/` de Analog Card)
- [ ] v0.6 Core APF `pocket-core/`: captura RGB565, I2S RX, UART, escalado
- [ ] v0.7 Imagen Linux mínima + launcher en `arm/`
- [ ] v1.0 Prototipo Rev A

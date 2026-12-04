# Hoja de ruta

- [x] v0.0 Concepto, logo, decisión de RAM (1 GB, 2× K4B4G1646E-BYMA)
- [x] v0.1 Arquitectura, presupuesto de potencia, enlace ARM↔FPGA propuesto
- [ ] v0.2 Verificar datasheets (H700, PMIC, frecuencia del bus cartucho) y cerrar los puntos «verificar»
- [ ] v0.3 Estudio de huella H700 + 2 DDR3L + Cyclone V (57.5 × 76 mm, 8 capas HDI)
- [ ] v0.4 Esquemático KiCad (hardware/)
- [ ] v0.5 Layout + DRC, generador `tools/build_card_pcb.py` adaptado desde Analog Card
- [ ] v0.6 RTL del puente (SPI + captura LCD RGB + I2S) en `fpga/`
- [ ] v0.7 Imagen Linux mínima + launcher de juegos recompilados en `arm/`
- [ ] v1.0 Prototipo Rev A

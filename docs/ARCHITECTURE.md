# Arquitectura (borrador)

```
 Analogue Pocket (Cyclone V)
        │ 32 pines de cartucho (level shifters LVC)
 ┌──────┴─────────────────────────────────────┐
 │ Cyclone V (tarjeta)  ◄── SPI quad / SDIO ──► H700 (ARM64)
 │  · cores retro                              │  · Linux mínimo
 │  · mezcla A/V, input                        │  · juegos recompilados (GLES/Mali)
 │  · SDRAM 2×64 MB                            │  · DDR3L 2× K4B4G1646E (1 GB)
 └─────────────────────────────────────────────┘
        microSD (boot ARM + ROMs)   LiPo + BQ24075
```

## Enlace ARM ↔ FPGA (opciones)
- **SPI quad @ ~100 MHz** (~50 MB/s): simple; suficiente para 240p/480p con compresión ligera.
- **SDIO 4-bit** (FPGA como esclavo SD): ~50–100 MB/s, driver estándar.
- **LCD RGB paralelo del H700 → FPGA**: vídeo sin latencia; pines extra, buen candidato para el vídeo.
- Audio: I2S; entrada: UART/SPI.

## RAM
K4B4G1646E-BYMA = 4 Gbit x16 DDR3L-1600. 2 chips (32 bits) = 1 GB. Para 4 GB hace falta otra memoria (p. ej. LPDDR4 de 32 Gbit) — validar con el datasheet del H700/H616.

## Siguientes pasos
1. Fijar RAM (1 GB DDR3L vs LPDDR4).
2. Elegir enlace ARM↔FPGA y presupuesto de pines del Cyclone V.
3. Estudio de huella: H700 BGA + RAM + FPGA en 57.5 × 76 mm.
4. Esquemático KiCad.

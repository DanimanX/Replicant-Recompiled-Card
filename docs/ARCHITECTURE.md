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

## RAM (decidido)
2× K4B4G1646E-BYMA (DDR3L-1600, 4 Gbit x16) en paralelo = bus de 32 bits, **1 GB**. Ruteo fly-by/T-topology según guía del H700; mantener longitudes igualadas por byte lane.

## Siguientes pasos
1. Elegir enlace ARM↔FPGA y presupuesto de pines del Cyclone V.
2. Estudio de huella: H700 BGA + RAM + FPGA en 57.5 × 76 mm.
3. Esquemático KiCad.

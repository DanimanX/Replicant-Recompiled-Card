<p align="center"><img src="assets/logo.svg" width="220" alt="Replicant Recompiled Card"></p>

# Replicant Recompiled Card

### RR — By DanimanX

Sucesor híbrido de [Replicant Analog Card](https://github.com/DanimanX/Replicant-Analog-Card): un cartucho para la
**Analogue Pocket** que combina

- **FPGA Intel Cyclone V** (cores retro en hardware, como la Replicant Card), y
- **SoC ARM Allwinner H700** (4× Cortex-A53, Mali-G31 MP2) con **1 GB de DDR3L (2× Samsung K4B4G1646E-BYMA, 32 bits)**,

para ejecutar **juegos recompilados** (ports nativos ARM64 con GPU Mali, ya portados en proyectos previos) junto a
cores FPGA, con el FPGA como puente de vídeo/audio/entrada hacia la Pocket.

> Estado: **v0.1 arquitectura**. Sin PCB todavía.

## Idea

| Dominio | Hardware | Uso |
|---|---|---|
| FPGA | Cyclone V (como Replicant Card Rev C) | Cores retro, puente con el bus del cartucho, mezcla de vídeo/audio |
| ARM | H700 + DDR3L | Juegos recompilados (static recomp → ARM64, GLES vía Mali), emulación pesada |
| Enlace | SPI quad / SDIO / LVDS (a decidir) | Frames, audio e input entre ARM y FPGA |

Ver [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/HARDWARE.md](docs/HARDWARE.md) (bloques, potencia, enlace, bring-up) y [docs/ROADMAP.md](docs/ROADMAP.md).

## Puntos abiertos importantes

1. **Memoria (decidido):** 1 GB = 2× K4B4G1646E-BYMA (DDR3L 4 Gbit x16) en el bus de 32 bits del H700.
2. **Espacio:** la tarjeta mide 57.5 × 76 mm; H700 + 2 DDR3L + FPGA + potencia es muy justo en 6–8 capas (HDI probable).
3. **Batería/potencia:** ~3 W típicos; la LiPo de 500 mAh del Rev C solo da ~35 min. Ver `docs/HARDWARE.md` §5.
4. **Vídeo:** la Pocket solo ve el bus del cartucho; el vídeo del ARM debe pasar por el FPGA de la tarjeta y de ahí a un core en la Pocket.

## Estructura

```
assets/    logo
docs/      arquitectura y notas
hardware/  (pendiente) KiCad
fpga/      (pendiente) RTL del puente ARM<->FPGA
arm/       (pendiente) imagen Linux/boot y launcher de juegos recompilados
```

## Licencia

GPL-3.0 (ver `LICENSE`). Dragon Ball y Mega Man son marcas de sus titulares; el logo es una obra original de homenaje y no está afiliado.

<p align="center"><img src="assets/logo.svg" width="220" alt="Replicant Recompiled Card"></p>

# Replicant Recompiled Card

### RR — By DanimanX

Cartucho para la **Analogue Pocket** con un **SoC ARM Allwinner H700** (4× Cortex-A53, Mali-G31 MP2) y **1 GB de DDR3L**
(2× Samsung K4B4G1646E-BYMA, bus de 32 bits). **No lleva FPGA propia:** usa el **FPGA Cyclone V de la propia Pocket**.

Sistema híbrido: un core en el FPGA de la Pocket hace de puente (vídeo, audio, entrada) y el ARM del cartucho ejecuta
**juegos recompilados** (ports nativos ARM64 con GPU Mali).

| Proyecto | Qué es |
|---|---|
| [Replicant Analog Card](https://github.com/DanimanX/Replicant-Analog-Card) | Cartucho **con FPGA propia** (Cyclone V) |
| **Replicant Recompiled Card** (este) | Cartucho **solo ARM**; el FPGA es el de la Pocket |

> Estado: **v0.3 datasheets y pinmux lógico validados (faltan bolas BGA del H700)** ([docs/VALIDATION.md](docs/VALIDATION.md)). Sin PCB todavía.

## Cómo funciona

```
 Analogue Pocket
 ┌───────────────────────────┐   32 pines    ┌───────────────────────┐
 │ FPGA Pocket (core RR)     │◄─────────────►│ Cartucho RR           │
 │  · captura vídeo RGB565   │  (traductores)│  · H700 (ARM64)       │
 │  · recibe audio I2S       │               │  · 2× DDR3L = 1 GB    │
 │  · envía input / control  │               │  · microSD (boot/ROMs)│
 │  → pantalla + altavoz     │               │  · PMIC + LiPo        │
 └───────────────────────────┘               └───────────────────────┘
```

Detalle en [docs/HARDWARE.md](docs/HARDWARE.md) (mapa de pines, potencia, huella, bring-up), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) y [docs/ROADMAP.md](docs/ROADMAP.md).

## Puntos abiertos

1. **Memoria (decidido):** 1 GB = 2× K4B4G1646E-BYMA en el bus de 32 bits del H700.
2. **Potencia:** ~2–3 W típicos; la Pocket no garantiza esa corriente por el slot → batería propia + USB-C (ver HARDWARE §5).
3. **Huella:** H700 (BGA fino) + 2 DDR3L en 57.5 × 76 mm → probable HDI / 6–8 capas.
4. **Ancho de banda:** el bus del cartucho limita resolución/fps (ver HARDWARE §3).
5. **Core de la Pocket:** hay que escribir el core RR (APF) que reciba el vídeo del cartucho.

## Estructura

```
assets/        logo
docs/          arquitectura, hardware, hoja de ruta
hardware/      BOM, mapa de pines H700, librería KiCad (rr_card/); esquemático pendiente
tools/         gen_lib.py: genera símbolos y footprints desde los datasheets
pocket-core/   (pendiente) core APF para el FPGA de la Pocket
arm/           (pendiente) imagen Linux mínima y launcher de juegos recompilados
```

## Licencia

GPL-3.0 (ver `LICENSE`). Dragon Ball y Mega Man son marcas de sus titulares; el logo es una obra original de homenaje y no está afiliado.

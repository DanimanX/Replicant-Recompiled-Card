# Replicant Recompiled Card — Hardware (borrador v0.2)

> Sin FPGA en la tarjeta. Estado de validación: ver [VALIDATION.md](VALIDATION.md). Valores marcados **(verificar)** deben confirmarse con datasheets (H700/H616, PMIC, documentación APF de Analogue).
> El conector y los traductores se heredan de [Replicant Analog Card Rev C](https://github.com/DanimanX/Replicant-Analog-Card).

## 1. Bloques

```mermaid
flowchart LR
    subgraph POCKET["Analogue Pocket"]
        PF["FPGA Pocket - core RR"]
    end
    PF <--> EDGE["Edge 32 pines"] <--> LVL["SN74LVC8T245 x3 + 1T45<br/>(slot 3.3/5 V ↔ 3.3 V)"] <--> H700["Allwinner H700"]
    H700 <--> DDR["2x K4B4G1646E-BYMA<br/>DDR3L 1 GB / 32 bit"]
    H700 <--> PMIC["PMIC (AXP717 típico, verificar)"]
    SD["microSD"] <--> H700
    USBC["USB-C"] --> CHG["Cargador + power path"] --> PMIC
    BAT["LiPo"] <--> CHG
    EDGE -- "VCC 3.3/5 V" --> CHG
```

## 2. Mapa de pines (validado con el pinctrl del kernel)

Mapa completo en [`hardware/h700_pinmap.csv`](../hardware/h700_pinmap.csv). Dirección fija por banco → **no se usa BUS_DIR dinámico**.

- **Vídeo RGB565** sobre la salida RGB888 `lcd0` del banco PD: B[4:0] = PD3–PD7, G[5:0] = PD10–PD15, R[4:0] = PD19–PD23 (bits altos de cada canal). PCLK = **PD24**, DE = **PD25**, HSYNC = **PD26**, VSYNC = **PD27**.
- **Audio:** I2S0 maestro en **PI1 (BCLK), PI2 (LRCK), PI3 (DOUT0)**.
- **Control:** UART0 en **PH0 (TX) / PH1 (RX)**.
- **Sin conflicto de pinmux:** LCD (PD), I2S0 (PI) y UART0 (PH) están en bancos distintos.
- ⚠ PD0–PD11 comparten función con el puerto **TS0** (entrada paralela). Si se usa LCD en D3–D11, TS0 queda inutilizable → la entrada Pocket→ARM va por UART (o SPI esclavo en PH5–PH9), no por TS.

| Pines slot | Señal | Dir. (vista tarjeta) | Función |
|---|---|---|---|
| 6–13 (bank1) | D0–D7 | salida | B0–B4 (PD3–7), G0–G2 (PD10–12) |
| 14–21 (bank2) | D8–D15 | salida | G3–G5 (PD13–15), R0–R4 (PD19–23) |
| 22–25 (bank3[0..3]) | PCLK/DE/HS/VS | salida | PD24/PD25/PD26/PD27 |
| 26–28 (bank3[4..6]) | I2S | salida | PI1/PI2/PI3 |
| 29 (bank3[7]) | UART TX | salida | PH0 |
| 2 (BUS_CLK) | UART RX | **entrada** | PH1 |
| 3, 4 | GPIO | entrada | «Pocket listo», sync de frame |
| 5 (SOFT_RST_N) | reset | entrada | reset del H700 |
| 30 (READY) | — | — | no usar hasta leer `core_top.v` |
| 31 (CART_VALID) | — | salida | «ARM arrancado» |

Los 16 bits de datos ocupan bank1+bank2 completos; bank3 queda lleno (sync + I2S + UART TX).
Las bolas físicas del BGA siguen pendientes (el kernel da pin lógico, no bola): hace falta la tabla de paquete del H700.

## 3. Ancho de banda

- RGB565 = 16 bits/píxel. 640×480@60 → PCLK ≈ 25 MHz; 480×360@60 ≈ 13 MHz; 320×240@60 ≈ 6 MHz.
- LVC8T245 admite estas frecuencias sin problema; el límite real es la integridad de señal por el conector y la captura en el FPGA de la Pocket **(verificar frecuencia máxima del bus del cartucho)**.
- Audio I2S 48 kHz 16 bit estéreo = 1.5 Mbit/s, trivial.
- Objetivo realista: **320×240 – 640×480 @ 60 Hz**; resoluciones mayores requieren comprimir o bajar color.

## 4. Memoria

- 2× **K4B4G1646E-BYMA** (DDR3L-1600, 4 Gbit x16) = **1 GB, 32 bits**.
- CA/CK/CKE compartidos; DQ[15:0] a un chip y DQ[31:16] al otro; fly-by corto o T según guía del H700 **(verificar)**.
- 40 Ω single-ended / ~85 Ω diferencial, igualar longitudes por byte lane. Rail 1.35 V.

## 5. Potencia (ESTIMACIÓN, sin FPGA propia)

| Bloque | Típ. | Pico |
|---|---:|---:|
| H700 (juego) | 1.5 W | 3 W |
| 2× DDR3L | 0.4 W | 0.8 W |
| Traductores, microSD, PMIC | 0.2 W | 0.4 W |
| **Total** | **~2.1 W** | **~4.2 W** |

- Una LiPo de 500 mAh (~1.85 Wh) daría ~50 min; objetivo **≥ 1000–1500 mAh** según el hueco de la carcasa.
- El slot de la Pocket **no está garantizado** para ~1 A sostenido **(verificar)** → alimentar desde batería/USB-C y usar el VCC del slot solo para detectar tensión y cargar.
- Térmica: ~2 W en 57.5 × 76 mm → spreader de aluminio sobre el H700 + throttling en el kernel.

## 6. Raíles
VSYS (cargador+power path) → PMIC: VDD-CPU 0.9–1.1 V, VDD-SYS 0.9 V, VCC-DRAM 1.35 V, VCC-IO 3.3 V/1.8 V **(verificar)**.
Traductores: lado A = VCC del slot (3.3/5 V), lado B = 3.3 V.

## 7. Huella
H700 TFBGA (~0.65 mm, verificar) + 2 DDR3L FBGA-96 en 57.5 × 76 mm: HDI probable, 6–8 capas. Sin Cyclone V el espacio es
mucho más holgado que en la versión híbrida anterior.

## 8. Bring-up
1. Raíles sin carga. 2. UART en modo FEL/BROM del H700. 3. U-Boot desde microSD. 4. memtester 1 GB.
5. Patrón de test LCD RGB → captura en el core RR. 6. Audio I2S. 7. Juego recompilado de prueba en la Pocket.

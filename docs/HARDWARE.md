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

## 2. Mapa de pines propuesto (30 señales del cartucho)

Dirección fija por banco → **no se usa BUS_DIR dinámico**, los traductores tienen DIR cableado.

| Pines slot | Señal | Dir. (vista tarjeta) | Función H700 |
|---|---|---|---|
| 6–13 (bank1[0..7]) | D0–D7 | salida | LCD RGB: R[4:0],G[5:3] |
| 14–21 (bank2[0..7]) | D8–D15 | salida | LCD RGB: G[2:0],B[4:0] |
| 22 (bank3[0]) | PCLK | salida | LCD CLK |
| 23 (bank3[1]) | HS/DE | salida | LCD HSYNC/DE |
| 24 (bank3[2]) | VS | salida | LCD VSYNC |
| 25–27 (bank3[3..5]) | I2S BCLK/LRCK/DOUT | salida | I2S maestro |
| 28 (bank3[6]) | UART TX | salida | UART del H700 |
| 29 (bank3[7]) | UART RX | **entrada** | UART del H700 |
| 2 (BUS_CLK) | — | entrada | reservado (reloj de referencia / GPIO) |
| 3 (BUS_DIR) | — | entrada | GPIO (señal «Pocket listo») |
| 4 (VSYNC) | — | entrada | GPIO (sync de frame de la Pocket) |
| 5 (SOFT_RST_N) | reset | entrada | reset del H700 |
| 30 (READY) | — | entrada | GPIO (input crudo / interrupción) |
| 31 (CART_VALID) | — | salida | «ARM arrancado» (pull-down como en Analog Card) |

Bank3[7] necesita traductor en sentido contrario → usar el **SN74LVC1T45** extra o un 8T245 con DIR partido.
Asignación fina de balls y pines multiplexados del H700 **(verificar)**: hay que comprobar que LCD, I2S y UART se puedan sacar a la vez en un TFBGA sin conflictos de pinmux.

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

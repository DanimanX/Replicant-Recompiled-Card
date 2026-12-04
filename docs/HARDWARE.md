# Replicant Recompiled Card — Hardware (borrador v0.1)

> Valores marcados **(verificar)** salen de memoria/estimación y deben confirmarse con datasheets antes de fabricar.
> Base: [Replicant Analog Card Rev C](https://github.com/DanimanX/Replicant-Analog-Card) (Cyclone V 5CEBA5F23C8N, 6 capas, 57.5 × 76 mm).

## 1. Diagrama de bloques

```mermaid
flowchart LR
    subgraph POCKET["Analogue Pocket (slot 32 pines)"]
        EDGE["VCC + 30 señales"]
    end
    EDGE <--> LVL["Traductores SN74LVC8T245 / 1T45"] <--> FPGA["Cyclone V 5CEBA5F23C8N"]
    FPGA <--> SDRAM["2× SDR SDRAM 64 MB (cores retro)"]
    FPGA <-->|"SPI (ctrl) + LCD RGB (vídeo) + I2S (audio) + UART"| H700["Allwinner H700<br/>4× A53 + Mali-G31"]
    H700 <--> DDR["2× K4B4G1646E-BYMA<br/>DDR3L 1 GB / 32 bit"]
    H700 <--> PMIC["PMIC (AXP717 típico, verificar)"]
    SD["microSD UHS (ARM boot + ROMs)"] <--> H700
    FLASH["W25Q64JV (config FPGA)"] --> FPGA
    USBC["USB-C"] --> CHG["Cargador + power path"] --> PMIC
    CHG --> FPGA
    BAT["LiPo"] <--> CHG
```

## 2. Reparto de funciones

| Función | Quién | Nota |
|---|---|---|
| Bus del cartucho (traductores, protocolo Pocket) | FPGA | Igual que Replicant Card Rev C |
| Cores retro FPGA | FPGA | SDRAM propia, no comparte con el ARM |
| Juegos recompilados | H700 | Linux mínimo + launcher, GLES2/3 sobre Mali |
| Vídeo del ARM → pantalla Pocket | H700 → FPGA → bus cartucho | El FPGA re-empaqueta frames al core de la Pocket |
| Audio ARM | I2S H700 → FPGA | Mezcla en FPGA |
| Entrada (pad Pocket) | Pocket → FPGA → H700 (SPI/UART) | El ARM ve un gamepad virtual |
| Almacenamiento | microSD en el H700 | El FPGA arranca de su flash SPI |

## 3. Enlace ARM ↔ FPGA (decisión propuesta)

| Canal | Interfaz | Pines FPGA aprox. | Motivo |
|---|---|---:|---|
| Vídeo | LCD RGB paralelo del H700 (RGB666 + HS/VS/DE/CLK) | ~22 | Sin driver ni latencia; el FPGA lo captura con el pixel clock |
| Control / entrada | SPI (4 hilos) | 4–6 | Registros, input, estado, handshake |
| Audio | I2S | 3–4 | Estándar en el H700 |
| Debug | UART | 2 | Consola serie de arranque |
| Reset / alimentación | GPIO | 2–3 | Reset del H700 desde FPGA, power-good |
| **Total** | | **~35** | El 5CEBA5F23C8N FBGA-484 tiene de sobra (≈ 240 I/O) |

**Límite real:** el cuello de botella es el bus del cartucho (30 señales hacia la Pocket), no el enlace interno.
Con ~24 líneas de datos a la frecuencia de bus del cartucho **(verificar frecuencia máxima en la documentación de Analogue)** hay que
calcular qué resolución/fps se puede enviar; probablemente 240p–480p con 16 bpp o compresión ligera (RLE/paleta).

## 4. Memoria

- 2× **K4B4G1646E-BYMA** (DDR3L-1600, 4 Gbit x16, FBGA-96) = **1 GB, bus de 32 bits**.
- Topología: ambos chips comparten CA/CK/CKE; cada uno lleva un byte-lane pair (DQ[15:0] y DQ[31:16]). Tipo T-branch o fly-by corto según la guía de layout del H700 **(verificar)**.
- Impedancia controlada 40 Ω single / 80–90 Ω diff, longitudes igualadas por byte lane (±~0.1 mm en DQ/DQS).
- Rail DRAM 1.35 V (DDR3L), VREF por divisor 0.675 V o generado por el SoC.

## 5. Presupuesto de potencia (ESTIMACIÓN)

| Bloque | Típ. | Pico |
|---|---:|---:|
| H700 (carga de juego) | 1.5 W | 3 W |
| 2× DDR3L | 0.4 W | 0.8 W |
| Cyclone V 5CEBA5 | 0.8 W | 1.5 W |
| Resto (traductores, SDRAM, LEDs) | 0.3 W | 0.5 W |
| **Total** | **~3 W** | **~5.8 W** |

**Consecuencias:**
- La LiPo 503035 (500 mAh ≈ 1.85 Wh) del Rev C daría **~35–40 min**. Hay que subir a ≥ 1500 mAh o alimentar por USB-C; el hueco de la Pocket decide cuál.
- El slot del cartucho no está especificado para ~1 A sostenido **(verificar)** → alimentar el ARM desde USB-C/batería y usar el slot solo como respaldo.
- Térmica: ~3 W sin disipador en 57.5 × 76 mm exige spreader de aluminio (ya existe en el Rev C) y *thermal throttling* en el kernel.

## 6. Raíles

| Raíl | Tensión | Carga | Origen |
|---|---|---|---|
| VSYS | 3.0–5.5 V | todo | cargador + power path |
| VDD-CPU | 0.9–1.1 V DVFS | ~1.5 A | PMIC (AXP717 típico) |
| VDD-GPU/SYS | 0.9 V | ~1 A | PMIC |
| VCC-DRAM | 1.35 V | ~0.6 A | PMIC / buck |
| VCC-IO | 1.8 V / 3.3 V | ~0.3 A | PMIC |
| FPGA core 1.1 V, aux 2.5 V, IO 3.3 V | | | bucks del Rev C |

## 7. Apilado y huella

- H700: BGA fino (TFBGA, paso 0.65 mm típico **(verificar)**) → **dog-bone + microvías / HDI** probable; 8 capas con vías ciegas es el objetivo realista.
- Colocar H700 + 2 DDR3L en una cara y el Cyclone V en la otra, o ampliar el PCB al máximo que admite la carcasa de la Pocket.
- Riesgo principal del proyecto: ruteo DDR3L + BGA 0.65 mm en esa superficie. Hacer estudio de huella antes del esquemático definitivo.

## 8. Lista de comprobación de bring-up

1. Raíles sin carga (1.1 V, 2.5 V, 3.3 V, 1.35 V, VCC-CPU).
2. FPGA: JTAG + config desde W25Q64JV (como Rev C).
3. H700: UART de arranque (BROM/FEL), luego U-Boot desde microSD.
4. Test DDR3L (memtester, 1 GB completos).
5. Enlace SPI/LCD ARM↔FPGA con patrón de test.
6. Cartucho en la Pocket: core mínimo que muestre un frame del ARM.

# Validación contra datasheets (2026-12-04)

Fuentes consultadas: manual de usuario **H616 V1.0** (copia en el espejo de Stanford; linux-sunxi.org devolvía 521),
listados de LCSC/JLCPCB, parches del kernel/U-Boot para RG35XX (H700 + AXP717) y la documentación para desarrolladores de Analogue.
Añadidos el 2026-12-04: **resumen (brief) del H700** de Allwinner (4 páginas), **datasheet AXP717 V1.0** y **datasheet Samsung K4B4G1646E Rev 1.1**. El H700 sigue sin tener datasheet completo con pinmux público.

| # | Punto | Resultado | Fuente |
|---|---|---|---|
| 1 | Bus DRAM del H616/H700 | ✅ 32 bits, admite DDR3/DDR3L/DDR4/LPDDR3/LPDDR4, **hasta 4 GB** (manual H616 §1) | manual H616 |
| 2 | 2× K4B4G1646E = 1 GB | ✅ cuenta correcta (2 × 512 MB, 32 bits) | cálculo + listados LCSC |
| 3 | K4B4G1646E-BYMA | ✅ **datasheet oficial Rev 1.1:** DDR3L 4 Gbit E-die x16, 96 FBGA, VDD/VDDQ 1.35 V (1.28–1.45 V; también 1.5 V), DDR3L-1866 (13-13-13), compatible con DDR3L-1600. ⚠ código «BY» = temperatura **comercial** (el listado de LCSC decía industrial; manda el datasheet). Revisión de 2016: comprobar ciclo de vida | PDF Samsung |
| 4 | Inicialización DRAM en U-Boot | ✅ el soporte original de H616 en U-Boot es **DDR3**. ⚠ los handhelds H700 (RG35XX) usan **LPDDR4**, nadie publica placa H700+DDR3L: hay que validar parámetros DRAM propios | parche U-Boot H616 |
| 5 | PMIC AXP717 | ✅ **datasheet V1.0:** QFN-52 6×6 mm; cargador 3 A; TWSI o RSB; DCDC1 0.5–1.54 V/4 A, DCDC2 0.5–3.4 V/3 A, DCDC3 0.5–1.84 V/1.5 A, DCDC4 1.0–3.7 V/3 A (no disponible en modo cargador); 14 LDO (ALDO/BLDO/CLDO 0.5–3.5 V, 200–400 mA). Probado con H700 en RG35XX-H/Plus | PDF AXP717 + parches kernel |
| 6 | Paquete H700 | ⚠ el brief no da paquete; H616 = TFBGA-284. Confirmar paquete/paso del H700 | LCSC/JLCPCB (H616) |
| 7 | **LCD RGB paralelo** | ✅ el **brief del H700 confirma «RGB888, dual-link LVDS, HDMI, CVBS»** y «MIPI CSI y parallel CSI» (el H616 no tenía RGB). ✅ **mapa de pines lógicos validado en el kernel (`pinctrl-sun50i-h616.c`):** `lcd0` D0–D23 = PD0–PD23, CLK = PD24, DE = PD25, HSYNC = PD26, VSYNC = PD27 (el H700 comparte die/tabla). ⚠ falta la bola BGA de cada pin y las temporizaciones | brief H700 + parches RG35XX |
| 8 | I2S | ✅ 3 I2S externos + 1 HDMI; BCLK/LRCK bidireccionales (maestro o esclavo). En H616: I2S0 en PI0–PI4, I2S3 en PH5–PH9 | manual H616 |
| 9 | **SPI** | ❌ **corrección:** el SPI del H616/H700 **sí** puede ser esclavo (CLK/CS entrada). Mi afirmación anterior de «solo maestro» era incorrecta | manual H616 §9 |
| 10 | UART | ✅ UART0 (PH0/1), UART2, UART5 disponibles; velocidad máx. a confirmar | manual H616 |
| 11 | Voltaje del cartucho | ✅ lo fija un interruptor mecánico: **3.3 V o 5 V** | docs Analogue |
| 12 | Pin 30 / estado seguro | ⚠ en modo 5 V el pin 30 está **forzado a bajo** hasta que el core activa un control; el core debe dejar el cartucho en estado seguro al arrancar y no tocar los traductores con alimentación del cartucho activa sin cuidado | docs Analogue |
| 13 | Frecuencia máxima del bus del cartucho | ❌ no encontrada; hay que leer `core_top.v` y probar en hardware | — |

## Hallazgos nuevos del brief H700
- Memoria: «32-bit DDR4/DDR3/DDR3L/LPDDR3/LPDDR4, **máx. 4 GB**»; GPU Mali-G31 **MP2**; OpenGL ES 3.2 / Vulkan 1.1.
- Audio: **3 I²S/PCM** (I2S0, I2S2, I2S3) + OWA out; 8 canales, 32 bit/192 kHz.
- Entrada de vídeo **parallel CSI / BT1120**: canal H700 ← Pocket posible para enviar datos al ARM (pantalla/entrada).
- Interfaces: USB2.0, SDIO3.0, EMAC 1000 Mbps, SPI, UART, TSC (entrada TS paralela), SCR, CIR.

## Datos secundarios del H700 (resumen de terceros, no datasheet)
Fuente: texto pegado por el usuario + página de un distribuidor (sin tabla de bolas ni paquete). Coincide con el brief de Allwinner.
- 2× SPI, 6× UART, 6× TWI, 6× PWM, 4 canales GPADC, 1 LRADC, CIR; 1× USB2.0 OTG + 3× host; 2× EMAC.
- eMMC 5.0 / SD 3.0 (1/4/8 bit); RGB888 hasta 1080p@60.
- **Relojes:** cristal de **24 MHz (X24M)** y de **32.768 kHz (X32K)** → añadir a la BOM.
- PMIC X-Powers por TWI/RSB (coincide con AXP717).

## Consecuencias para el diseño
- Mantener LCD RGB + I²S + UART. RGB888 y pinmux validados: LCD (PD) + I²S0 (PI1–3) + UART0 (PH0–1) coexisten sin conflicto. PD0–PD11 se comparten con TS0 → la entrada Pocket→ARM va por UART/SPI esclavo, no por TS si se usa LCD.
- DRAM 1.35 V: AXP717 DCDC2 (3 A) o DCDC3 (1.84 V máx., 1.5 A) pueden alimentar el rail DDR3L; DCDC1 (1.54 V máx.) para VDD-CPU/SYS. Reparto final al ver la tabla de arranque del H700.
- Ruta de datos Pocket → ARM: parallel CSI o TSC (puerto TS paralelo) del H700, opción a evaluar.
- **Alternativa viable** (corregida): SPI **esclavo** del H700 con la Pocket como maestro para control/entrada.
- Pin 30 (READY) y pin 31 (CART_VALID) no deben usarse como datos rápidos hasta confirmar su comportamiento en `core_top.v`.
- Riesgo nuevo: DDR3L en H700 es hardware-compatible pero no hay precedente; reservar tiempo para portar los parámetros DRAM de boot0/U-Boot.

## Pendiente
1. Tabla de **paquete/bolas BGA** del H700 (el brief y el manual H616 no la incluyen; el manual H616 sí sirve para el pinmux lógico). Opcional: esquema de una RG35XX como referencia.
2. `core_top.v` del template openFPGA (pines del cartucho y temporización).

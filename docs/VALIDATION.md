# Validación contra datasheets (2026-12-04)

Fuentes consultadas: manual de usuario **H616 V1.0** (copia en el espejo de Stanford; linux-sunxi.org devolvía 521),
listados de LCSC/JLCPCB, parches del kernel/U-Boot para RG35XX (H700 + AXP717) y la documentación para desarrolladores de Analogue.
**No** se encontró el datasheet público del H700 ni el PDF oficial de Samsung K4B4G1646E.

| # | Punto | Resultado | Fuente |
|---|---|---|---|
| 1 | Bus DRAM del H616/H700 | ✅ 32 bits, admite DDR3/DDR3L/DDR4/LPDDR3/LPDDR4, **hasta 4 GB** (manual H616 §1) | manual H616 |
| 2 | 2× K4B4G1646E = 1 GB | ✅ cuenta correcta (2 × 512 MB, 32 bits) | cálculo + listados LCSC |
| 3 | K4B4G1646E-BYMA | ✅ DDR3L 4 Gbit x16, FBGA-96 (7.5×13.3 mm), 1.28–1.45 V, −40…95 °C. ⚠ PDF oficial no obtenido; revisar ciclo de vida | LCSC/JLCPCB |
| 4 | Inicialización DRAM en U-Boot | ✅ el soporte original de H616 en U-Boot es **DDR3**. ⚠ los handhelds H700 (RG35XX) usan **LPDDR4**, nadie publica placa H700+DDR3L: hay que validar parámetros DRAM propios | parche U-Boot H616 |
| 5 | PMIC | ✅ H700 se usa con **AXP717** (RSB o I²C), probado en RG35XX-H/Plus | parches kernel/U-Boot |
| 6 | Paquete | ⚠ H616 = **TFBGA-284**; el H700 es variante, confirmar paquete/paso | LCSC/JLCPCB (H616) |
| 7 | **LCD RGB paralelo** | ⚠ el manual H616 **no lo tiene** (solo TCON_TV: HDMI/CVBS). El **H700 sí** expone RGB/LVDS en el banco PD (`tcon_lcd0` @ 0x06511000, RG35XX lo usa con `lcd0_rgb888_pins`). Mapa exacto de pines PD: falta datasheet H700 | parches kernel RG35XX |
| 8 | I2S | ✅ 3 I2S externos + 1 HDMI; BCLK/LRCK bidireccionales (maestro o esclavo). En H616: I2S0 en PI0–PI4, I2S3 en PH5–PH9 | manual H616 |
| 9 | **SPI** | ❌ **corrección:** el SPI del H616/H700 **sí** puede ser esclavo (CLK/CS entrada). Mi afirmación anterior de «solo maestro» era incorrecta | manual H616 §9 |
| 10 | UART | ✅ UART0 (PH0/1), UART2, UART5 disponibles; velocidad máx. a confirmar | manual H616 |
| 11 | Voltaje del cartucho | ✅ lo fija un interruptor mecánico: **3.3 V o 5 V** | docs Analogue |
| 12 | Pin 30 / estado seguro | ⚠ en modo 5 V el pin 30 está **forzado a bajo** hasta que el core activa un control; el core debe dejar el cartucho en estado seguro al arrancar y no tocar los traductores con alimentación del cartucho activa sin cuidado | docs Analogue |
| 13 | Frecuencia máxima del bus del cartucho | ❌ no encontrada; hay que leer `core_top.v` y probar en hardware | — |

## Consecuencias para el diseño
- Mantener LCD RGB + I²S + UART, **pero** el vídeo depende de que el pinmux PD del H700 permita RGB565 + I²S + UART a la vez: bloqueante hasta tener el datasheet del H700.
- **Alternativa viable** (corregida): SPI **esclavo** del H700 con la Pocket como maestro para control/entrada.
- Pin 30 (READY) y pin 31 (CART_VALID) no deben usarse como datos rápidos hasta confirmar su comportamiento en `core_top.v`.
- Riesgo nuevo: DDR3L en H700 es hardware-compatible pero no hay precedente; reservar tiempo para portar los parámetros DRAM de boot0/U-Boot.

## Pendiente de aportar por ti
1. Datasheet/manual del **H700** (o el pinmux PD) y del **AXP717**.
2. PDF oficial de **K4B4G1646E** (Samsung).
3. `core_top.v` del template openFPGA (cart pins y temporización).

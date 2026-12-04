# Arquitectura (v0.2)

La tarjeta es un **coprocesador ARM pasivo respecto al bus**: el **core RR** que corre en el FPGA de la Pocket es el
maestro del sistema y la tarjeta solo expone el H700 por los pines del cartucho.

## Flujo de datos
| Dirección | Contenido | Interfaz H700 |
|---|---|---|
| Cartucho → Pocket | Vídeo RGB565 + PCLK/HS/VS | LCD RGB paralelo del H700 |
| Cartucho → Pocket | Audio 48 kHz 16 bit | I2S (maestro) |
| Cartucho ↔ Pocket | Control: input, estado, comandos | UART |
| Pocket → Cartucho | Reset, input crudo | GPIO / UART RX |

El Pocket captura el vídeo del cartucho en el FPGA, lo escala y lo manda a la pantalla (el core RR hace el escalado/CRT
como cualquier core de Pocket). El ARM no necesita driver de pantalla: solo configura su LCD controller como salida RGB.

## Por qué no SPI/SDIO/USB
- SPI (maestro o esclavo en el H700) es demasiado lento para vídeo; SDIO y USB device requieren PHY/host en el FPGA de la Pocket. SPI esclavo queda como opción de control (ver VALIDATION.md).
- LCD RGB + I2S + UART son interfaces **unidireccionales sencillas** que el FPGA de la Pocket captura con lógica trivial.

## Software
- **ARM:** Linux mínimo (U-Boot + kernel mainline/BSP H700) → launcher → juegos recompilados (GLES sobre Mali, salida por LCD RGB).
- **Pocket:** core APF `pocket-core/` (captura RGB565, I2S RX, UART, menú de la Pocket).

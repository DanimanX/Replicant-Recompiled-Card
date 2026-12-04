# Architecture (v0.4)

The card is a **passive-bus ARM co-processor**: the **RR core** running in the Pocket's own FPGA is the system master, and
the card only exposes the RK3566 through the 32 cartridge pins.

## Data flow
| Direction | Content | RK3566 interface |
|---|---|---|
| Card → Pocket | Video: 16-bit YCbCr 4:2:2 + pixel clock (embedded SAV/EAV sync) | VOP BT.1120 output pins |
| Card → Pocket | Audio 48 kHz 16-bit | I2S3 (master) |
| Card ↔ Pocket | Control: input, status, commands | UART2 |
| Pocket → Card | Reset, handshake | GPIO |

The Pocket's FPGA captures the BT.1120 stream, converts YCbCr→RGB, scales it and drives the screen like any Pocket core.
The ARM never drives a panel: it only configures its VOP as a BT.1120 output.

## Why not SPI / SDIO / USB for video
SPI is too slow for video, and SDIO/USB-device would need a host/PHY implemented in the Pocket's FPGA. BT.1120 + I2S + UART
are simple unidirectional interfaces that the FPGA can capture with trivial logic.

## Software
- **ARM:** U-Boot + mainline/vendor Linux (RK3566 is mainline-supported) → launcher → recompiled games (GLES/Vulkan on Mali-G52), output via BT.1120.
- **Pocket:** `pocket-core/` — BT.1120 capture, I2S RX, UART, scaler, openFPGA menu integration.

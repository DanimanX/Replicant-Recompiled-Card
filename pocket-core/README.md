# pocket-core (Analogue Pocket side)

Quartus Prime openFPGA core for the **Replicant Recompiled Card (RK3566)** running in the Analogue Pocket's Cyclone V (`5CEBA4F23C8`). The ARM card connects over the 32 cartridge pins (see `../hardware/rk3566_pinmap.csv`).

## Architecture

| Module | Function |
|---|---|
| `rtl/rr_cart_if.v` | Maps APF `cart_tran_bank0..3`, `pin30`, `pin31` onto BT.1120, I2S3, UART2, VSYNC, SOFT_RST_N, READY, CART_VALID |
| `rtl/bt1120_rx.v` | 16-bit BT.1120 capture (`bt_clk`), SAV/EAV decode, Cb/Cr 4:2:2→4:4:4 hold |
| `rtl/ycbcr2rgb.v` | YCbCr → RGB888 3-stage pipeline (runtime selectable BT.601 / BT.709 via `interact.json`) |
| `rtl/rr_video_bridge.v` | 4-line dual-clock M10K ring buffer (`bt_clk` → 25.200 MHz 640×480@60Hz) + standby/diagnostic OSD when no video lock |
| `rtl/i2s_rx.v` + `fpga/core/sound_i2s.sv` | I2S3 48 kHz 16-bit slave RX → Pocket 12.288 MHz MCLK I2S DAC |
| `rtl/uart.v` + `rtl/rr_ctrl.v` | 1 Mbaud 8N1 framed `rrproto` engine: sends 60 Hz P1/P2 keys+joys (`RR_INPUT`), `RR_HELLO`, `RR_RETURN_MENU`; receives `RR_ACK`/`RR_STATUS` |
| `fpga/core/rr_video_pll.sv` | Exact integer-N 25.200 MHz + 90° pixel clock from `clk_74a` (74.25 MHz) |
| `fpga/core/rr_audio_pll.sv` | Fractional-N 12.288 MHz (48 kHz × 256) audio MCLK from `clk_74a` |
| `fpga/core/core_top.v` | Full Analogue Pocket openFPGA top-level integration + `interact.json` menu registers |

## Build (Quartus Prime 25.1 Lite)

```bash
./pocket-core/build_quartus.sh
```

Compiles `fpga/rr_pocket.qpf` (`5CEBA4F23C8`) and generates the bit-reversed Analogue Pocket bitstream at:
`pocket-core/dist/Cores/DanimanX.RRCard/bitstream.rbf_r`

### Verified Synthesis & Timing (`5CEBA4F23C8`)
- **ALMs:** 1,178 / 18,480 (6%)
- **M10K RAM Blocks:** 14 / 308 (5%)
- **DSP Blocks:** 16 / 66 (24%)
- **PLLs:** 2 / 4 (50%)
- **Timing (TimeQuest STA):** 0 errors, 0 setup/hold violations across all domains (`clk_74a`, `bt_clk`, `25.200 MHz`, `12.288 MHz`).

## Deploying to Analogue Pocket SD Card
Copy `pocket-core/dist/Cores/` and `pocket-core/dist/Platforms/` to the root of your Analogue Pocket microSD card.

## Interactive Menu (`interact.json`)
- **Return to RR Menu:** sends `RR_RETURN_MENU` over UART2 so `rr-launcher` stops the running game and returns to the game selector.
- **Soft Reset RK3566:** pulses `SOFT_RST_N` (cart pin 5) low for ~56 ms.
- **Color Space:** BT.601 (SD) / BT.709 (HD).
- **BT.1120 Byte Order:** Y on High Byte (`D15..8`) / Y on Low Byte (`D7..0`) — runtime hardware bring-up toggle.
- **Force Test Pattern:** shows the FPGA diagnostic screen (CART_VALID, UART_LINK, BT1120_LOCK indicators + color bars).

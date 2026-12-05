# pocket-core (Analogue Pocket side)

Verilog for the part of the RR core that lives in the Pocket's FPGA. The ARM card is a fixed-direction peripheral on the 32 cartridge pins (see `../hardware/rk3566_pinmap.csv`).

| Module | Pins | Function |
|---|---|---|
| `rtl/bt1120_rx.v` | bank1/bank2 (pins 6-21) + pixel clock (pin 22) | 16-bit BT.1120 capture, SAV/EAV decode, Cb/Cr pairing, line/frame markers |
| `rtl/ycbcr2rgb.v` | - | YCbCr -> RGB888, 3-stage pipeline, BT.601 or BT.709 coefficients |
| `rtl/i2s_rx.v` | pins 23-25 | I2S slave receiver (card is master) |
| `rtl/uart.v` | pins 2 and 26 | 8N1 control link, 1 Mbaud default |
| `sim/tb_bt1120.v` | - | testbench: small frame -> pixel count, SOF/SOL, grey check |

## Status
Written, **not yet simulated or run on hardware**. To do:
1. Simulate: `iverilog -o sim.vvp sim/tb_bt1120.v rtl/bt1120_rx.v rtl/ycbcr2rgb.v && vvp sim.vvp` (needs Icarus Verilog; not installed in the dev environment yet).
2. Confirm which byte lane the RK3566 VOP puts luma on (`Y_ON_HIGH`) and whether it outputs standard BT.1120 sync codes (RK3566 TRM Part 1, not yet obtained).
3. Integrate into the Analogue openFPGA template: `core_top.v` pin handling (bus direction, pin 30/31 behaviour, 3.3/5 V mode) must be read from the official template first (open item in `../docs/VALIDATION.md`). Scaler, frame buffer and `core.json`/`data.json` metadata are not written yet.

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
Simulated with Icarus Verilog 13 (`./run_sim.sh`): all three checks pass (BT.1120 frame -> 32 pixels, 1 SOF, 4 SOL, grey -> r=g=b; I2S left/right words; UART loopback 0xA5/0x3C; `rr_cart_if` elaborates). Writing the testbench found and fixed two real bugs (BT.1120 preamble words leaking out as pixels; I2S losing the MSB). **Not yet run on hardware and not built with Quartus** (not available in the dev environment).

Cartridge ports: `rtl/rr_cart_if.v` uses the port names/widths of Analogue's openFPGA `core_top.v` (read from open-fpga/core-template; its licence could not be confirmed, so no template code was copied, only the interface). In that template the cart is a GBA-style bus: bank1 = A[23:16], bank2 = AD[15:8], bank3 = AD[7:0], bank0[7:4] = PHI#/WR#/RD#/CS1#, pin 30 = CS2#/RES# (FPGA must drive it high for the GBC-reset circuit), pin 31 = IRQ; one `*_dir` per bank (0 = FPGA input).

To do:
1. Confirm which byte lane the RK3566 VOP puts luma on (`Y_ON_HIGH`) and that it emits standard BT.1120 sync codes (RK3566 TRM Part 1, not yet obtained).
2. Verify on hardware the bit order inside each bank, the pin 30 behaviour with a non-GBC card, and what the Pocket does in 5 V mode (pin 30 clamp).
3. Not written: scaler / frame buffer (PSRAM/SDRAM), the real `core_top.v` integration (clocks, PLL, bridge, `core.json`/`data.json`), pixel-clock CDC from `bt_clk` into the video domain.

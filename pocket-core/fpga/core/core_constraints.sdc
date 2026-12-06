# Replicant Recompiled Card: core-side timing constraints.
# Loaded by apf/apf_constraints.sdc after it creates clk_74a / clk_74b and derives PLL clocks.

# External BT.1120 pixel clock driven by RK3566 on cart pin 22 (cart_tran_bank3[0]).
# Target 640x480@60Hz (25.2 MHz) with margin up to 33.3 MHz (30 ns period).
create_clock -name bt_clk -period 30.000 [get_ports {cart_tran_bank3[0]}]

# Asynchronous clock domains:
#   - APF clk_74a / clk_74b
#   - Video PLL (25.200 MHz + 90 deg)
#   - Audio PLL (12.288 MHz)
#   - Card BT.1120 pixel clock (bt_clk)
set_clock_groups -asynchronous \
    -group [get_clocks {clk_74a clk_74b}] \
    -group [get_clocks {*u_vid_pll*counter[0].output_counter|divclk *u_vid_pll*counter[1].output_counter|divclk}] \
    -group [get_clocks {*u_aud_pll*counter[0].output_counter|divclk}] \
    -group [get_clocks {bt_clk}]

# Cartridge I/O pins (async I2S, UART, GPIO handshake, BT.1120 data synchronized by bt_clk)
set_false_path -from [get_ports {cart_tran_bank1[*] cart_tran_bank2[*] cart_tran_bank3[*] cart_tran_pin31}]
set_false_path -to   [get_ports {cart_tran_bank0[*] cart_tran_bank0_dir cart_tran_bank1_dir cart_tran_bank2_dir cart_tran_bank3_dir cart_tran_pin30 cart_tran_pin30_dir cart_tran_pin31_dir cart_pin30_pwroff_reset}]

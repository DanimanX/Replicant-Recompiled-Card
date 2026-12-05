#!/bin/sh
# Run both testbenches with Icarus Verilog (brew install icarus-verilog)
set -e
cd "$(dirname "$0")"
iverilog -g2012 -o /tmp/rr_sim1.vvp sim/tb_bt1120.v rtl/bt1120_rx.v rtl/ycbcr2rgb.v && vvp /tmp/rr_sim1.vvp | grep -E "PASS|FAIL"
iverilog -g2012 -o /tmp/rr_sim2.vvp sim/tb_audio_uart.v rtl/i2s_rx.v rtl/uart.v && vvp /tmp/rr_sim2.vvp | grep -E "PASS|FAIL"
iverilog -g2012 -o /tmp/rr_sim3.vvp rtl/rr_cart_if.v rtl/bt1120_rx.v rtl/ycbcr2rgb.v rtl/i2s_rx.v rtl/uart.v && echo "PASS: rr_cart_if elaborates"

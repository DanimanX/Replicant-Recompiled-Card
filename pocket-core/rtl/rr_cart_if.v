// Cartridge-slot wrapper: maps the Pocket's GBA-style cartridge ports (names/widths as in Analogue's openFPGA core template
// core_top.v) onto the RR card signals.  Pin <-> RK3566 map: hardware/rk3566_pinmap.csv.   Direction convention of the
// template: *_dir = 0 -> FPGA input, 1 -> FPGA output.
//   bank1[7:0]  (pins 6-13)   : BT.1120 D0..D7       card -> FPGA
//   bank2[7:0]  (pins 14-21)  : BT.1120 D8..D15      card -> FPGA
//   bank3[0]    (pin 22)      : BT.1120 pixel clock  card -> FPGA
//   bank3[1..3] (pins 23-25)  : I2S3 SCLK / LRCK / SDO   card -> FPGA
//   bank3[4]    (pin 26)      : UART TX of the card  card -> FPGA
//   bank3[7:5]  (pins 27-29)  : spare              card -> FPGA
//   bank0[7:4]  (pins 2-5)    : to the card: UART RX (2), BUS_DIR/ready (3), VSYNC (4), SOFT_RST_N (5)   FPGA -> card
//   pin30                      : READY (FPGA -> card; GBC-reset circuit: the FPGA must drive it high once configured)
//   pin31                      : CART_VALID (card -> FPGA)
// NOTE: bit order inside each bank (bit 0 = lowest pin number) is an assumption to verify on hardware.
module rr_cart_if (
    input  wire       clk_74a,
    // ---- ports exactly as in core_top.v
    inout  wire [7:0] cart_tran_bank1, output wire cart_tran_bank1_dir,
    inout  wire [7:0] cart_tran_bank2, output wire cart_tran_bank2_dir,
    inout  wire [7:0] cart_tran_bank3, output wire cart_tran_bank3_dir,
    inout  wire [7:4] cart_tran_bank0, output wire cart_tran_bank0_dir,
    inout  wire       cart_tran_pin30, output wire cart_tran_pin30_dir, output wire cart_pin30_pwroff_reset,
    inout  wire       cart_tran_pin31, output wire cart_tran_pin31_dir,
    // ---- card side, as seen by the core
    output wire [15:0] bt_d, output wire bt_clk,
    output wire        i2s_sclk, i2s_lrck, i2s_sd,
    output wire        card_uart_tx,           // card TX -> FPGA RX
    input  wire        card_uart_rx,           // FPGA TX -> card RX
    input  wire        to_card_busdir, to_card_vsync, to_card_soft_rst_n,
    input  wire        to_card_ready,
    output wire        cart_valid
);
    // card -> FPGA banks: FPGA side is input
    assign cart_tran_bank1 = 8'hzz; assign cart_tran_bank1_dir = 1'b0;
    assign cart_tran_bank2 = 8'hzz; assign cart_tran_bank2_dir = 1'b0;
    assign cart_tran_bank3 = 8'hzz; assign cart_tran_bank3_dir = 1'b0;
    assign bt_d         = {cart_tran_bank2, cart_tran_bank1};
    assign bt_clk       = cart_tran_bank3[0];
    assign i2s_sclk     = cart_tran_bank3[1];
    assign i2s_lrck     = cart_tran_bank3[2];
    assign i2s_sd       = cart_tran_bank3[3];
    assign card_uart_tx = cart_tran_bank3[4];

    // FPGA -> card: pins 2..5 (bank0[7:4])
    assign cart_tran_bank0 = {to_card_soft_rst_n, to_card_vsync, to_card_busdir, card_uart_rx};
    assign cart_tran_bank0_dir = 1'b1;

    // pin 30: READY to the card; template note: the FPGA must drive it high for the hardware to let the pin be used
    assign cart_tran_pin30 = to_card_ready;
    assign cart_tran_pin30_dir = 1'b1;
    assign cart_pin30_pwroff_reset = 1'b0;     // as in the template: let the hardware control it (to be verified for a non-GBC card)

    // pin 31: CART_VALID from the card
    assign cart_tran_pin31 = 1'bz; assign cart_tran_pin31_dir = 1'b0;
    assign cart_valid = cart_tran_pin31;
endmodule

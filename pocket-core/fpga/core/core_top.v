//
// core_top: Replicant Recompiled Card (RK3566 ARM64 Cartridge) on Analogue Pocket.
//
// Bridges the Pocket's 32-pin cartridge slot (BT.1120 video, I2S3 audio, UART2 control)
// into the Analogue Pocket Framework (APF) scaler, audio DAC, and controller bridge.
//
`default_nettype none

module core_top (

//
// physical connections
//

///////////////////////////////////////////////////
// clock inputs 74.25mhz. not phase aligned, so treat these domains as asynchronous

input   wire            clk_74a, // mainclk1
input   wire            clk_74b, // mainclk1

///////////////////////////////////////////////////
// cartridge interface

inout   wire    [7:0]   cart_tran_bank2,
output  wire            cart_tran_bank2_dir,

inout   wire    [7:0]   cart_tran_bank3,
output  wire            cart_tran_bank3_dir,

inout   wire    [7:0]   cart_tran_bank1,
output  wire            cart_tran_bank1_dir,

inout   wire    [7:4]   cart_tran_bank0,
output  wire            cart_tran_bank0_dir,

inout   wire            cart_tran_pin30,
output  wire            cart_tran_pin30_dir,
output  wire            cart_pin30_pwroff_reset,

inout   wire            cart_tran_pin31,
output  wire            cart_tran_pin31_dir,

// infrared
input   wire            port_ir_rx,
output  wire            port_ir_tx,
output  wire            port_ir_rx_disable,

// GBA link port
inout   wire            port_tran_si,
output  wire            port_tran_si_dir,
inout   wire            port_tran_so,
output  wire            port_tran_so_dir,
inout   wire            port_tran_sck,
output  wire            port_tran_sck_dir,
inout   wire            port_tran_sd,
output  wire            port_tran_sd_dir,

///////////////////////////////////////////////////
// cellular psram 0 and 1 (unused by RR Card)

output  wire    [21:16] cram0_a,
inout   wire    [15:0]  cram0_dq,
input   wire            cram0_wait,
output  wire            cram0_clk,
output  wire            cram0_adv_n,
output  wire            cram0_cre,
output  wire            cram0_ce0_n,
output  wire            cram0_ce1_n,
output  wire            cram0_oe_n,
output  wire            cram0_we_n,
output  wire            cram0_ub_n,
output  wire            cram0_lb_n,

output  wire    [21:16] cram1_a,
inout   wire    [15:0]  cram1_dq,
input   wire            cram1_wait,
output  wire            cram1_clk,
output  wire            cram1_adv_n,
output  wire            cram1_cre,
output  wire            cram1_ce0_n,
output  wire            cram1_ce1_n,
output  wire            cram1_oe_n,
output  wire            cram1_we_n,
output  wire            cram1_ub_n,
output  wire            cram1_lb_n,

///////////////////////////////////////////////////
// sdram (unused by RR Card)

output  wire    [12:0]  dram_a,
output  wire    [1:0]   dram_ba,
inout   wire    [15:0]  dram_dq,
output  wire    [1:0]   dram_dqm,
output  wire            dram_clk,
output  wire            dram_cke,
output  wire            dram_ras_n,
output  wire            dram_cas_n,
output  wire            dram_we_n,

///////////////////////////////////////////////////
// sram (unused by RR Card)

output  wire    [16:0]  sram_a,
inout   wire    [15:0]  sram_dq,
output  wire            sram_oe_n,
output  wire            sram_we_n,
output  wire            sram_ub_n,
output  wire            sram_lb_n,

///////////////////////////////////////////////////
// vblank driven by dock for sync in a certain mode

input   wire            vblank,

///////////////////////////////////////////////////
// i/o to 6515D breakout usb uart

output  wire            dbg_tx,
input   wire            dbg_rx,

///////////////////////////////////////////////////
// i/o pads near jtag connector user can solder to

output  wire            user1,
input   wire            user2,

///////////////////////////////////////////////////
// RFU internal i2c bus

inout   wire            aux_sda,
output  wire            aux_scl,

///////////////////////////////////////////////////
// RFU, do not use
output  wire            vpll_feed,

//
// logical connections
//

///////////////////////////////////////////////////
// video, audio output to scaler
output  wire    [23:0]  video_rgb,
output  wire            video_rgb_clock,
output  wire            video_rgb_clock_90,
output  wire            video_de,
output  wire            video_skip,
output  wire            video_vs,
output  wire            video_hs,

output  wire            audio_mclk,
input   wire            audio_adc,
output  wire            audio_dac,
output  wire            audio_lrck,

///////////////////////////////////////////////////
// bridge bus connection
// synchronous to clk_74a
output  wire            bridge_endian_little,
input   wire    [31:0]  bridge_addr,
input   wire            bridge_rd,
output  reg     [31:0]  bridge_rd_data,
input   wire            bridge_wr,
input   wire    [31:0]  bridge_wr_data,

///////////////////////////////////////////////////
// controller data

input   wire    [31:0]  cont1_key,
input   wire    [31:0]  cont2_key,
input   wire    [31:0]  cont3_key,
input   wire    [31:0]  cont4_key,
input   wire    [31:0]  cont1_joy,
input   wire    [31:0]  cont2_joy,
input   wire    [31:0]  cont3_joy,
input   wire    [31:0]  cont4_joy,
input   wire    [15:0]  cont1_trig,
input   wire    [15:0]  cont2_trig,
input   wire    [15:0]  cont3_trig,
input   wire    [15:0]  cont4_trig

);

// =========================================================================
// Tie off unused physical interfaces
// =========================================================================
assign port_ir_tx         = 1'b0;
assign port_ir_rx_disable = 1'b1;

assign port_tran_si       = 1'bz;
assign port_tran_si_dir   = 1'b0;
assign port_tran_so       = 1'bz;
assign port_tran_so_dir   = 1'b0;
assign port_tran_sck      = 1'bz;
assign port_tran_sck_dir  = 1'b0;
assign port_tran_sd       = 1'bz;
assign port_tran_sd_dir   = 1'b0;

assign cram0_a     = 6'd0;
assign cram0_dq    = 16'hzzzz;
assign cram0_clk   = 1'b0;
assign cram0_adv_n = 1'b1;
assign cram0_cre   = 1'b0;
assign cram0_ce0_n = 1'b1;
assign cram0_ce1_n = 1'b1;
assign cram0_oe_n  = 1'b1;
assign cram0_we_n  = 1'b1;
assign cram0_ub_n  = 1'b1;
assign cram0_lb_n  = 1'b1;

assign cram1_a     = 6'd0;
assign cram1_dq    = 16'hzzzz;
assign cram1_clk   = 1'b0;
assign cram1_adv_n = 1'b1;
assign cram1_cre   = 1'b0;
assign cram1_ce0_n = 1'b1;
assign cram1_ce1_n = 1'b1;
assign cram1_oe_n  = 1'b1;
assign cram1_we_n  = 1'b1;
assign cram1_ub_n  = 1'b1;
assign cram1_lb_n  = 1'b1;

assign dram_a     = 13'd0;
assign dram_ba    = 2'd0;
assign dram_dq    = 16'hzzzz;
assign dram_dqm   = 2'b11;
assign dram_clk   = 1'b0;
assign dram_cke   = 1'b0;
assign dram_ras_n = 1'b1;
assign dram_cas_n = 1'b1;
assign dram_we_n  = 1'b1;

assign sram_a     = 17'd0;
assign sram_dq    = 16'hzzzz;
assign sram_oe_n  = 1'b1;
assign sram_we_n  = 1'b1;
assign sram_ub_n  = 1'b1;
assign sram_lb_n  = 1'b1;

assign dbg_tx     = 1'b1;
assign user1      = 1'b0;
assign aux_sda    = 1'bz;
assign aux_scl    = 1'b1;
assign vpll_feed  = 1'b0;
assign video_skip = 1'b0;

assign bridge_endian_little = 1'b0;

// =========================================================================
// APF Bridge Command Handler
// =========================================================================
wire        reset_n;
wire [31:0] cmd_bridge_rd_data;

wire        status_boot_done  = pll_vid_locked && pll_aud_locked;
wire        status_setup_done = status_boot_done;
wire        status_running    = reset_n;

core_bridge_cmd icb (
    .clk                ( clk_74a ),
    .reset_n            ( reset_n ),

    .bridge_endian_little ( bridge_endian_little ),
    .bridge_addr        ( bridge_addr ),
    .bridge_rd          ( bridge_rd ),
    .bridge_rd_data     ( cmd_bridge_rd_data ),
    .bridge_wr          ( bridge_wr ),
    .bridge_wr_data     ( bridge_wr_data ),

    .status_boot_done   ( status_boot_done ),
    .status_setup_done  ( status_setup_done ),
    .status_running     ( status_running ),

    .dataslot_requestread       (),
    .dataslot_requestread_id    (),
    .dataslot_requestread_ack   ( 1'b1 ),
    .dataslot_requestread_ok    ( 1'b1 ),

    .dataslot_requestwrite      (),
    .dataslot_requestwrite_id   (),
    .dataslot_requestwrite_size (),
    .dataslot_requestwrite_ack  ( 1'b1 ),
    .dataslot_requestwrite_ok   ( 1'b1 ),

    .dataslot_update            (),
    .dataslot_update_id         (),
    .dataslot_update_size       (),
    .dataslot_update_size_upper (),

    .dataslot_allcomplete       (),

    .rtc_epoch_seconds          (),
    .rtc_date_bcd               (),
    .rtc_time_bcd               (),
    .rtc_valid                  (),

    .savestate_supported        ( 1'b0 ),
    .savestate_addr             ( 32'd0 ),
    .savestate_size             ( 32'd0 ),
    .savestate_maxloadsize      ( 32'd0 ),

    .savestate_start            (),
    .savestate_start_ack        ( 1'b0 ),
    .savestate_start_busy       ( 1'b0 ),
    .savestate_start_ok         ( 1'b0 ),
    .savestate_start_err        ( 1'b0 ),

    .savestate_load             (),
    .savestate_load_ack         ( 1'b0 ),
    .savestate_load_busy        ( 1'b0 ),
    .savestate_load_ok          ( 1'b0 ),
    .savestate_load_err         ( 1'b0 ),

    .osnotify_inmenu            (),

    .target_dataslot_read       ( 1'b0 ),
    .target_dataslot_write      ( 1'b0 ),
    .target_dataslot_getfile    ( 1'b0 ),
    .target_dataslot_openfile   ( 1'b0 ),
    .target_dataslot_ack        (),
    .target_dataslot_done       (),
    .target_dataslot_err        (),
    .target_dataslot_id         ( 16'd0 ),
    .target_dataslot_slotoffset ( 32'd0 ),
    .target_dataslot_bridgeaddr ( 32'd0 ),
    .target_dataslot_length     ( 32'd0 ),

    .target_buffer_param_struct ( 32'd0 ),
    .target_buffer_resp_struct  ( 32'd0 ),

    .datatable_addr             ( 10'd0 ),
    .datatable_wren             ( 1'b0 ),
    .datatable_data             ( 32'd0 ),
    .datatable_q                ()
);

// =========================================================================
// interact.json Registers (0xF000_0000 .. 0xF000_0010)
// =========================================================================
reg        cfg_bt709         = 1'b0;
reg        cfg_y_on_high     = 1'b1;
reg        cfg_force_pattern = 1'b0;
reg        req_return_menu   = 1'b0;
reg [21:0] soft_rst_cnt      = 22'd0;  // ~56ms low pulse on SOFT_RST_N when triggered

always @(posedge clk_74a) begin
    req_return_menu <= 1'b0;
    if (soft_rst_cnt != 22'd0)
        soft_rst_cnt <= soft_rst_cnt - 22'd1;

    if (bridge_wr) begin
        case (bridge_addr)
            32'hF0000000: req_return_menu   <= bridge_wr_data[0];
            32'hF0000004: if (bridge_wr_data[0]) soft_rst_cnt <= 22'h3FFFFF;
            32'hF0000008: cfg_bt709         <= bridge_wr_data[0];
            32'hF000000C: cfg_y_on_high     <= bridge_wr_data[0];
            32'hF0000010: cfg_force_pattern <= bridge_wr_data[0];
            default: ;
        endcase
    end
end

// Bridge read mux
always @(*) begin
    casex (bridge_addr)
        32'hF8xxxxxx: bridge_rd_data = cmd_bridge_rd_data;
        32'hF0000008: bridge_rd_data = {31'd0, cfg_bt709};
        32'hF000000C: bridge_rd_data = {31'd0, cfg_y_on_high};
        32'hF0000010: bridge_rd_data = {31'd0, cfg_force_pattern};
        32'hF0000020: bridge_rd_data = {card_temp, card_batt, card_state, 5'd0, video_locked, card_online, cart_valid};
        default:      bridge_rd_data = 32'd0;
    endcase
end

// =========================================================================
// Clocks: 25.200 MHz Video PLL + 12.288 MHz Audio PLL
// =========================================================================
wire clk_pix;
wire clk_pix_90;
wire pll_vid_locked;
wire clk_audio_mclk;
wire pll_aud_locked;

rr_video_pll u_vid_pll (
    .refclk     ( clk_74a ),
    .rst        ( 1'b0 ),
    .clk_pix    ( clk_pix ),
    .clk_pix_90 ( clk_pix_90 ),
    .locked     ( pll_vid_locked )
);

rr_audio_pll u_aud_pll (
    .refclk     ( clk_74a ),
    .rst        ( 1'b0 ),
    .audio_mclk ( clk_audio_mclk ),
    .locked     ( pll_aud_locked )
);

assign video_rgb_clock    = clk_pix;
assign video_rgb_clock_90 = clk_pix_90;

// =========================================================================
// Cartridge Interface (32 pins <-> RR Card RK3566)
// =========================================================================
wire [15:0] bt_d;
wire        bt_clk;
wire        i2s_sclk, i2s_lrck, i2s_sd;
wire        card_uart_tx, card_uart_rx;
wire        cart_valid;
wire        to_card_soft_rst_n = (soft_rst_cnt == 22'd0);

rr_cart_if u_cart_if (
    .clk_74a            ( clk_74a ),
    .cart_tran_bank1    ( cart_tran_bank1 ),     .cart_tran_bank1_dir ( cart_tran_bank1_dir ),
    .cart_tran_bank2    ( cart_tran_bank2 ),     .cart_tran_bank2_dir ( cart_tran_bank2_dir ),
    .cart_tran_bank3    ( cart_tran_bank3 ),     .cart_tran_bank3_dir ( cart_tran_bank3_dir ),
    .cart_tran_bank0    ( cart_tran_bank0 ),     .cart_tran_bank0_dir ( cart_tran_bank0_dir ),
    .cart_tran_pin30    ( cart_tran_pin30 ),     .cart_tran_pin30_dir ( cart_tran_pin30_dir ),
    .cart_pin30_pwroff_reset ( cart_pin30_pwroff_reset ),
    .cart_tran_pin31    ( cart_tran_pin31 ),     .cart_tran_pin31_dir ( cart_tran_pin31_dir ),

    .bt_d               ( bt_d ),
    .bt_clk             ( bt_clk ),
    .i2s_sclk           ( i2s_sclk ),
    .i2s_lrck           ( i2s_lrck ),
    .i2s_sd             ( i2s_sd ),
    .card_uart_tx       ( card_uart_tx ),
    .card_uart_rx       ( card_uart_rx ),
    .to_card_busdir     ( 1'b1 ),
    .to_card_vsync      ( video_vs ),
    .to_card_soft_rst_n ( to_card_soft_rst_n ),
    .to_card_ready      ( reset_n ),
    .cart_valid         ( cart_valid )
);

// =========================================================================
// Video Path: BT.1120 RX -> YCbCr2RGB (BT.601 / BT.709) -> Dual-Clock Bridge
// =========================================================================
// Runtime byte-lane swap for Y_ON_HIGH (allows toggling from interact.json)
wire [15:0] bt_d_ordered = cfg_y_on_high ? bt_d : {bt_d[7:0], bt_d[15:8]};

wire [7:0]  bt_y, bt_cb, bt_cr;
wire        bt_de_raw, bt_sol_raw, bt_sof_raw;

bt1120_rx #(.Y_ON_HIGH(1)) u_bt1120 (
    .clk    ( bt_clk ),
    .d      ( bt_d_ordered ),
    .y      ( bt_y ),
    .cb     ( bt_cb ),
    .cr     ( bt_cr ),
    .de     ( bt_de_raw ),
    .sol    ( bt_sol_raw ),
    .sof    ( bt_sof_raw ),
    .field  (),
    .vblank ()
);

wire [7:0] r601, g601, b601;
wire [7:0] r709, g709, b709;
wire       de_rgb;

ycbcr2rgb #(.BT709(0)) u_y2r_601 (
    .clk    ( bt_clk ),
    .y      ( bt_y ),
    .cb     ( bt_cb ),
    .cr     ( bt_cr ),
    .de_in  ( bt_de_raw ),
    .r      ( r601 ),
    .g      ( g601 ),
    .b      ( b601 ),
    .de_out ( de_rgb )
);

ycbcr2rgb #(.BT709(1)) u_y2r_709 (
    .clk    ( bt_clk ),
    .y      ( bt_y ),
    .cb     ( bt_cb ),
    .cr     ( bt_cr ),
    .de_in  ( bt_de_raw ),
    .r      ( r709 ),
    .g      ( g709 ),
    .b      ( b709 ),
    .de_out ()
);

// Delay sol/sof by 3 clocks to match ycbcr2rgb pipeline latency
reg [2:0] sol_pipe = 3'd0;
reg [2:0] sof_pipe = 3'd0;
always @(posedge bt_clk) begin
    sol_pipe <= {sol_pipe[1:0], bt_sol_raw};
    sof_pipe <= {sof_pipe[1:0], bt_sof_raw};
end

wire [7:0] bt_r = cfg_bt709 ? r709 : r601;
wire [7:0] bt_g = cfg_bt709 ? g709 : g601;
wire [7:0] bt_b = cfg_bt709 ? b709 : b601;

wire video_locked;

rr_video_bridge u_vid_bridge (
    .bt_clk        ( bt_clk ),
    .bt_r          ( bt_r ),
    .bt_g          ( bt_g ),
    .bt_b          ( bt_b ),
    .bt_de         ( de_rgb ),
    .bt_sol        ( sol_pipe[2] ),
    .bt_sof        ( sof_pipe[2] ),
    .clk_pix       ( clk_pix ),
    .rst_n         ( reset_n && pll_vid_locked ),
    .cart_valid    ( cart_valid ),
    .card_online   ( card_online ),
    .card_state    ( card_state ),
    .force_pattern ( cfg_force_pattern ),
    .video_rgb     ( video_rgb ),
    .video_de      ( video_de ),
    .video_hs      ( video_hs ),
    .video_vs      ( video_vs ),
    .video_locked  ( video_locked )
);

// =========================================================================
// Audio Path: I2S3 RX (from RK3566) -> Pocket sound_i2s (12.288 MHz MCLK)
// =========================================================================
wire [15:0] aud_l, aud_r;
wire        aud_valid_l, aud_valid_r;

i2s_rx #(.BITS(16)) u_i2s_rx (
    .clk     ( clk_74a ),
    .sclk    ( i2s_sclk ),
    .lrck    ( i2s_lrck ),
    .sd      ( i2s_sd ),
    .left    ( aud_l ),
    .right   ( aud_r ),
    .valid_l ( aud_valid_l ),
    .valid_r ( aud_valid_r )
);

sound_i2s #(
    .CHANNEL_WIDTH ( 16 ),
    .SIGNED_INPUT  ( 1 )
) u_sound_i2s (
    .clk_74a    ( clk_74a ),
    .clk_audio  ( clk_74a ),
    .ext_mclk   ( clk_audio_mclk ),
    .audio_l    ( aud_l ),
    .audio_r    ( aud_r ),
    .audio_stb  ( aud_valid_r ),
    .audio_mclk ( audio_mclk ),
    .audio_lrck ( audio_lrck ),
    .audio_dac  ( audio_dac )
);

// =========================================================================
// Control & Input Path: Pocket Controllers -> UART2 (1 Mbaud 8N1)
// =========================================================================
wire [7:0] uart_tx_data, uart_rx_data;
wire       uart_tx_start, uart_tx_busy, uart_rx_valid;

uart #(
    .CLK_HZ ( 74250000 ),
    .BAUD   ( 1000000 )
) u_uart (
    .clk      ( clk_74a ),
    .rx       ( card_uart_tx ),
    .tx       ( card_uart_rx ),
    .tx_data  ( uart_tx_data ),
    .tx_start ( uart_tx_start ),
    .tx_busy  ( uart_tx_busy ),
    .rx_data  ( uart_rx_data ),
    .rx_valid ( uart_rx_valid )
);

// Synchronize video_vs into clk_74a to produce 60 Hz vsync_pulse
reg [2:0] vs_74 = 3'd0;
always @(posedge clk_74a) vs_74 <= {vs_74[1:0], video_vs};
wire vsync_pulse_74 = (vs_74[2:1] == 2'b01);

// Synchronize APF controllers into clk_74a
wire [31:0] cont1_key_s, cont1_joy_s, cont2_key_s, cont2_joy_s;
synch_3 #(.WIDTH(32)) s_k1 (cont1_key, cont1_key_s, clk_74a);
synch_3 #(.WIDTH(32)) s_j1 (cont1_joy, cont1_joy_s, clk_74a);
synch_3 #(.WIDTH(32)) s_k2 (cont2_key, cont2_key_s, clk_74a);
synch_3 #(.WIDTH(32)) s_j2 (cont2_joy, cont2_joy_s, clk_74a);

wire       card_online;
wire [7:0] card_state, card_batt, card_temp;

rr_ctrl #(.CLK_HZ(74250000)) u_rr_ctrl (
    .clk             ( clk_74a ),
    .rst_n           ( reset_n ),
    .tx_data         ( uart_tx_data ),
    .tx_start        ( uart_tx_start ),
    .tx_busy         ( uart_tx_busy ),
    .rx_data         ( uart_rx_data ),
    .rx_valid        ( uart_rx_valid ),
    .cont1_key       ( cont1_key_s[15:0] ),
    .cont1_joy       ( cont1_joy_s ),
    .cont2_key       ( cont2_key_s[15:0] ),
    .cont2_joy       ( cont2_joy_s ),
    .vsync_pulse     ( vsync_pulse_74 ),
    .req_return_menu ( req_return_menu ),
    .card_online     ( card_online ),
    .card_state      ( card_state ),
    .card_batt       ( card_batt ),
    .card_temp       ( card_temp )
);

endmodule

`default_nettype wire

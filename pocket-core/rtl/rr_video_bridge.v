// rr_video_bridge: Dual-clock BT.1120 -> 640x480@60Hz Analogue Pocket video bridge.
//
// Captures RGB888 pixels arriving in the card's bt_clk domain into a 4-line M10K ring
// buffer and scans them out in the Pocket's 25.200 MHz clk_pix domain (800x525 total,
// 640x480 active). When no BT.1120 frames are arriving (or when force_pattern is set),
// renders a clean hardware status & color-bar standby screen.

`default_nettype none

module rr_video_bridge (
    // Card pixel clock domain (write side)
    input  wire        bt_clk,
    input  wire [7:0]  bt_r,
    input  wire [7:0]  bt_g,
    input  wire [7:0]  bt_b,
    input  wire        bt_de,
    input  wire        bt_sol,
    input  wire        bt_sof,

    // Pocket video clock domain (25.200 MHz, read side)
    input  wire        clk_pix,
    input  wire        rst_n,

    // Status & config (synchronized internally)
    input  wire        cart_valid,
    input  wire        card_online,
    input  wire [7:0]  card_state,
    input  wire        force_pattern,

    // Analogue Pocket video outputs
    output reg  [23:0] video_rgb,
    output reg         video_de,
    output reg         video_hs,
    output reg         video_vs,
    output reg         video_locked
);

    // =========================================================================
    // 4-line x 1024-pixel dual-clock M10K BRAM ring buffer
    // =========================================================================
    (* ramstyle = "M10K" *) reg [23:0] linebuf [0:4095];

    reg [9:0] wr_x = 10'd0;
    reg [9:0] wr_y = 10'd0;
    reg       sof_tog = 1'b0;

    always @(posedge bt_clk) begin
        if (bt_de) begin
            if (bt_sof) begin
                linebuf[12'd0] <= {bt_r, bt_g, bt_b};
                wr_x    <= 10'd1;
                wr_y    <= 10'd0;
                sof_tog <= ~sof_tog;
            end else if (bt_sol) begin
                linebuf[{wr_y[1:0] + 2'd1, 10'd0}] <= {bt_r, bt_g, bt_b};
                wr_x <= 10'd1;
                wr_y <= wr_y + 10'd1;
            end else begin
                if (wr_x < 10'd640)
                    linebuf[{wr_y[1:0], wr_x}] <= {bt_r, bt_g, bt_b};
                wr_x <= wr_x + 10'd1;
            end
        end
    end

    // =========================================================================
    // 640x480 @ 60.00 Hz Timing Generator (clk_pix = 25.200 MHz)
    // =========================================================================
    localparam [9:0] H_ACT   = 10'd640;
    localparam [9:0] H_FP    = 10'd16;
    localparam [9:0] H_SYNC  = 10'd96;
    localparam [9:0] H_TOTAL = 10'd800;

    localparam [9:0] V_ACT   = 10'd480;
    localparam [9:0] V_FP    = 10'd10;
    localparam [9:0] V_SYNC  = 10'd2;
    localparam [9:0] V_TOTAL = 10'd525;

    reg [9:0]  hx = 10'd0;
    reg [9:0]  vy = 10'd0;
    reg [7:0]  frame_cnt = 8'd0;

    // CDC synchronizers into clk_pix
    reg [2:0]  sof_sync = 3'd0;
    reg [24:0] lock_timer = 25'd0;
    reg [1:0]  cv_sync = 2'd0;
    reg [1:0]  co_sync = 2'd0;
    reg [1:0]  fp_sync = 2'd0;

    wire sof_edge = (sof_sync[2] != sof_sync[1]);

    // BRAM read port
    reg [23:0] rd_pixel;
    reg        de_d1, hs_d1, vs_d1;
    reg [9:0]  hx_d1, vy_d1;

    always @(posedge clk_pix) begin
        if (!rst_n) begin
            hx           <= 10'd0;
            vy           <= 10'd0;
            frame_cnt    <= 8'd0;
            sof_sync     <= 3'd0;
            lock_timer   <= 25'd0;
            video_locked <= 1'b0;
            cv_sync      <= 2'd0;
            co_sync      <= 2'd0;
            fp_sync      <= 2'd0;
            de_d1        <= 1'b0;
            hs_d1        <= 1'b0;
            vs_d1        <= 1'b0;
            hx_d1        <= 10'd0;
            vy_d1        <= 10'd0;
            video_de     <= 1'b0;
            video_hs     <= 1'b0;
            video_vs     <= 1'b0;
            video_rgb    <= 24'h000000;
        end else begin
            sof_sync <= {sof_sync[1:0], sof_tog};
            cv_sync  <= {cv_sync[0], cart_valid};
            co_sync  <= {co_sync[0], card_online};
            fp_sync  <= {fp_sync[0], force_pattern};

            // Video lock detector (~1.0s timeout at 25.2 MHz)
            if (sof_edge) begin
                lock_timer   <= 25'd25200000;
                video_locked <= 1'b1;
            end else if (lock_timer != 25'd0) begin
                lock_timer   <= lock_timer - 25'd1;
                video_locked <= 1'b1;
            end else begin
                video_locked <= 1'b0;
            end

            // Raster counters
            if (hx == H_TOTAL - 10'd1) begin
                hx <= 10'd0;
                if (vy == V_TOTAL - 10'd1) begin
                    vy        <= 10'd0;
                    frame_cnt <= frame_cnt + 8'd1;
                end else begin
                    vy <= vy + 10'd1;
                end
            end else begin
                hx <= hx + 10'd1;
            end

            // Stage 1: BRAM read + pipeline control
            rd_pixel <= linebuf[{vy[1:0], hx}];
            de_d1    <= (hx < H_ACT) && (vy < V_ACT);
            hs_d1    <= (hx >= H_ACT + H_FP) && (hx < H_ACT + H_FP + H_SYNC);
            vs_d1    <= (vy >= V_ACT + V_FP) && (vy < V_ACT + V_FP + V_SYNC);
            hx_d1    <= hx;
            vy_d1    <= vy;

            // Stage 2: Output mux (live BT.1120 video vs standby status screen)
            video_de <= de_d1;
            video_hs <= hs_d1;
            video_vs <= vs_d1;

            if (!de_d1) begin
                video_rgb <= 24'h000000;
            end else if (video_locked && !fp_sync[1]) begin
                video_rgb <= rd_pixel;
            end else begin
                // Standby / diagnostic screen (640x480)
                // Border frame
                if (hx_d1 < 10'd4 || hx_d1 >= 10'd636 || vy_d1 < 10'd4 || vy_d1 >= 10'd476) begin
                    video_rgb <= 24'h00D8FF; // Replicant cyan border
                end
                // Top header bar
                else if (vy_d1 >= 10'd16 && vy_d1 < 10'd56 && hx_d1 >= 10'd24 && hx_d1 < 10'd616) begin
                    video_rgb <= 24'h102840;
                end
                // 3 Hardware status LEDs (y = 140..188):
                //   Box 1 (x=120..220): CART_VALID (green if detected, red if absent)
                //   Box 2 (x=270..370): UART_LINK  (green if online, amber if waiting)
                //   Box 3 (x=420..520): BT1120     (green if locked, blue if standby)
                else if (vy_d1 >= 10'd140 && vy_d1 < 10'd188 && hx_d1 >= 10'd120 && hx_d1 < 10'd220) begin
                    video_rgb <= cv_sync[1] ? 24'h20E060 : 24'hD03030;
                end else if (vy_d1 >= 10'd140 && vy_d1 < 10'd188 && hx_d1 >= 10'd270 && hx_d1 < 10'd370) begin
                    video_rgb <= co_sync[1] ? 24'h20E060 : 24'hE0A020;
                end else if (vy_d1 >= 10'd140 && vy_d1 < 10'd188 && hx_d1 >= 10'd420 && hx_d1 < 10'd520) begin
                    video_rgb <= video_locked ? 24'h20E060 : 24'h2060D0;
                end
                // Animated boot/waiting scan bar (y = 240..256)
                else if (vy_d1 >= 10'd240 && vy_d1 < 10'd256 && hx_d1 >= 10'd120 && hx_d1 < 10'd520) begin
                    if (hx_d1 >= (10'd120 + {2'b00, frame_cnt}) && hx_d1 < (10'd180 + {2'b00, frame_cnt}))
                        video_rgb <= 24'h00F0FF;
                    else
                        video_rgb <= 24'h182436;
                end
                // SMPTE-style color bars at bottom (y = 340..440)
                else if (vy_d1 >= 10'd340 && vy_d1 < 10'd440 && hx_d1 >= 10'd40 && hx_d1 < 10'd600) begin
                    if      (hx_d1 < 10'd120) video_rgb <= 24'hE0E0E0;
                    else if (hx_d1 < 10'd200) video_rgb <= 24'hE0E000;
                    else if (hx_d1 < 10'd280) video_rgb <= 24'h00E0E0;
                    else if (hx_d1 < 10'd360) video_rgb <= 24'h00E000;
                    else if (hx_d1 < 10'd440) video_rgb <= 24'hE000E0;
                    else if (hx_d1 < 10'd520) video_rgb <= 24'hE00000;
                    else                      video_rgb <= 24'h0000E0;
                end
                // Subtle dark navy background gradient
                else begin
                    video_rgb <= {8'h08, 8'h10 + vy_d1[8:4], 8'h1C + vy_d1[8:3]};
                end
            end
        end
    end

endmodule

`default_nettype wire

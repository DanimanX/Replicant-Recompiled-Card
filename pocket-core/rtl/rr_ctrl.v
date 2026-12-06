// rr_ctrl: Analogue Pocket <-> RK3566 UART control & input protocol engine.
//
// Implements the Pocket side of rrproto (1 Mbaud 8N1 over uart.v):
//   Frame: 0xA5, cmd, len, payload[0..len-1], crc8  (CRC-8 poly 0x07 over cmd, len, payload)
//
// Pocket -> RK3566:
//   0x01 RR_HELLO       (len=2)  : {proto_ver=1, flags}
//   0x02 RR_INPUT       (len=12) : P1 keys[15:0], P1 joy[31:0], P2 keys[15:0], P2 joy[31:0]
//   0x05 RR_RETURN_MENU (len=0)  : request launcher to exit current game and show menu
//
// RK3566 -> Pocket:
//   0x80 RR_ACK         (len>=0)
//   0x81 RR_STATUS      (len>=3) : {state, battery_pct, temp_c, [flags]}

`default_nettype none

module rr_ctrl #(
    parameter CLK_HZ = 74250000
) (
    input  wire        clk,
    input  wire        rst_n,

    // UART byte interface (connect to uart.v)
    output reg  [7:0]  tx_data,
    output reg         tx_start,
    input  wire        tx_busy,
    input  wire [7:0]  rx_data,
    input  wire        rx_valid,

    // Controller inputs (synchronized to clk)
    input  wire [15:0] cont1_key,
    input  wire [31:0] cont1_joy,
    input  wire [15:0] cont2_key,
    input  wire [31:0] cont2_joy,

    // Triggers
    input  wire        vsync_pulse,      // 1-clk pulse at 60 Hz
    input  wire        req_return_menu,  // 1-clk pulse from interact.json

    // Card telemetry decoded from RR_STATUS / RR_ACK
    output reg         card_online,
    output reg  [7:0]  card_state,
    output reg  [7:0]  card_batt,
    output reg  [7:0]  card_temp
);

    localparam [7:0] RR_SOF         = 8'hA5;
    localparam [7:0] RR_HELLO       = 8'h01;
    localparam [7:0] RR_INPUT       = 8'h02;
    localparam [7:0] RR_RETURN_MENU = 8'h05;
    localparam [7:0] RR_ACK         = 8'h80;
    localparam [7:0] RR_STATUS      = 8'h81;

    // CRC-8 (poly 0x07) combinational byte step
    function [7:0] crc8_step(input [7:0] c, input [7:0] d);
        integer i;
        reg [7:0] t;
        begin
            t = c ^ d;
            for (i = 0; i < 8; i = i + 1)
                t = t[7] ? ((t << 1) ^ 8'h07) : (t << 1);
            crc8_step = t;
        end
    endfunction

    // =========================================================================
    // Pending TX requests
    // =========================================================================
    reg        pend_hello;
    reg        pend_menu;
    reg        pend_input;
    reg [15:0] prev_k1, prev_k2;
    reg [25:0] hello_cnt;

    // =========================================================================
    // TX Frame Serializer
    // =========================================================================
    localparam [2:0] TX_IDLE = 3'd0,
                     TX_SEND = 3'd1,
                     TX_WAIT = 3'd2;

    reg [2:0]  tx_st;
    reg [7:0]  tx_buf [0:15];
    reg [4:0]  tx_len;
    reg [4:0]  tx_idx;
    reg [7:0]  tx_crc;
    reg        tx_calc_crc;

    // =========================================================================
    // RX Frame Parser + Online Watchdog (~2s timeout at 74.25 MHz)
    // =========================================================================
    localparam [27:0] ONLINE_TIMEOUT = CLK_HZ * 2;
    reg [27:0] online_cnt;

    reg [2:0]  rx_st;
    reg [7:0]  rx_cmd;
    reg [7:0]  rx_len;
    reg [5:0]  rx_idx;
    reg [7:0]  rx_crc;
    reg [7:0]  rx_p0, rx_p1, rx_p2;

    always @(posedge clk) begin
        if (!rst_n) begin
            tx_data     <= 8'd0;
            tx_start    <= 1'b0;
            tx_st       <= TX_IDLE;
            tx_len      <= 5'd0;
            tx_idx      <= 5'd0;
            tx_crc      <= 8'd0;
            tx_calc_crc <= 1'b0;

            pend_hello  <= 1'b1;
            pend_menu   <= 1'b0;
            pend_input  <= 1'b0;
            prev_k1     <= 16'd0;
            prev_k2     <= 16'd0;
            hello_cnt   <= 26'd0;

            rx_st       <= 3'd0;
            rx_cmd      <= 8'd0;
            rx_len      <= 8'd0;
            rx_idx      <= 6'd0;
            rx_crc      <= 8'd0;
            rx_p0       <= 8'd0;
            rx_p1       <= 8'd0;
            rx_p2       <= 8'd0;

            online_cnt  <= 28'd0;
            card_online <= 1'b0;
            card_state  <= 8'd0;
            card_batt   <= 8'd0;
            card_temp   <= 8'd0;
        end else begin
            tx_start <= 1'b0;

            // Periodic HELLO every ~0.5s (2^25 / 74.25MHz = 0.45s)
            hello_cnt <= hello_cnt + 26'd1;
            if (hello_cnt == 26'h3FFFFFF)
                pend_hello <= 1'b1;

            if (req_return_menu)
                pend_menu <= 1'b1;

            // Send input on every 60 Hz VSYNC or immediately on button edge
            if (vsync_pulse || (cont1_key != prev_k1) || (cont2_key != prev_k2)) begin
                pend_input <= 1'b1;
                prev_k1    <= cont1_key;
                prev_k2    <= cont2_key;
            end

            // TX FSM
            case (tx_st)
                TX_IDLE: begin
                    if (pend_menu) begin
                        pend_menu   <= 1'b0;
                        tx_buf[0]   <= RR_SOF;
                        tx_buf[1]   <= RR_RETURN_MENU;
                        tx_buf[2]   <= 8'd0;
                        tx_len      <= 5'd3; // +1 CRC byte appended dynamically
                        tx_idx      <= 5'd0;
                        tx_crc      <= 8'd0;
                        tx_st       <= TX_SEND;
                    end else if (pend_hello) begin
                        pend_hello  <= 1'b0;
                        tx_buf[0]   <= RR_SOF;
                        tx_buf[1]   <= RR_HELLO;
                        tx_buf[2]   <= 8'd2;
                        tx_buf[3]   <= 8'd1; // protocol v1
                        tx_buf[4]   <= 8'd0; // flags
                        tx_len      <= 5'd5;
                        tx_idx      <= 5'd0;
                        tx_crc      <= 8'd0;
                        tx_st       <= TX_SEND;
                    end else if (pend_input) begin
                        pend_input  <= 1'b0;
                        tx_buf[0]   <= RR_SOF;
                        tx_buf[1]   <= RR_INPUT;
                        tx_buf[2]   <= 8'd12;
                        tx_buf[3]   <= cont1_key[7:0];
                        tx_buf[4]   <= cont1_key[15:8];
                        tx_buf[5]   <= cont1_joy[7:0];
                        tx_buf[6]   <= cont1_joy[15:8];
                        tx_buf[7]   <= cont1_joy[23:16];
                        tx_buf[8]   <= cont1_joy[31:24];
                        tx_buf[9]   <= cont2_key[7:0];
                        tx_buf[10]  <= cont2_key[15:8];
                        tx_buf[11]  <= cont2_joy[7:0];
                        tx_buf[12]  <= cont2_joy[15:8];
                        tx_buf[13]  <= cont2_joy[23:16];
                        tx_buf[14]  <= cont2_joy[31:24];
                        tx_len      <= 5'd15;
                        tx_idx      <= 5'd0;
                        tx_crc      <= 8'd0;
                        tx_st       <= TX_SEND;
                    end
                end

                TX_SEND: begin
                    if (!tx_busy) begin
                        if (tx_idx < tx_len) begin
                            tx_data  <= tx_buf[tx_idx[3:0]];
                            tx_start <= 1'b1;
                            if (tx_idx >= 5'd1)
                                tx_crc <= crc8_step(tx_crc, tx_buf[tx_idx[3:0]]);
                            tx_idx   <= tx_idx + 5'd1;
                            tx_st    <= TX_WAIT;
                        end else begin
                            // Final byte: CRC-8
                            tx_data  <= tx_crc;
                            tx_start <= 1'b1;
                            tx_idx   <= tx_idx + 5'd1;
                            tx_st    <= TX_WAIT;
                        end
                    end
                end

                TX_WAIT: begin
                    // Wait 1 cycle for tx_busy to assert, then wait for it to deassert
                    if (!tx_start && !tx_busy) begin
                        if (tx_idx > tx_len)
                            tx_st <= TX_IDLE;
                        else
                            tx_st <= TX_SEND;
                    end
                end

                default: tx_st <= TX_IDLE;
            endcase

            // Online watchdog
            if (online_cnt != 28'd0) begin
                online_cnt  <= online_cnt - 28'd1;
                card_online <= 1'b1;
            end else begin
                card_online <= 1'b0;
            end

            // RX Parser
            if (rx_valid) begin
                case (rx_st)
                    3'd0: begin
                        if (rx_data == RR_SOF) begin
                            rx_st  <= 3'd1;
                            rx_crc <= 8'd0;
                        end
                    end
                    3'd1: begin
                        rx_cmd <= rx_data;
                        rx_crc <= crc8_step(8'd0, rx_data);
                        rx_st  <= 3'd2;
                    end
                    3'd2: begin
                        if (rx_data > 8'd32) begin
                            rx_st <= 3'd0;
                        end else begin
                            rx_len <= rx_data;
                            rx_crc <= crc8_step(rx_crc, rx_data);
                            rx_idx <= 6'd0;
                            rx_st  <= (rx_data == 8'd0) ? 3'd4 : 3'd3;
                        end
                    end
                    3'd3: begin
                        rx_crc <= crc8_step(rx_crc, rx_data);
                        if (rx_idx == 6'd0) rx_p0 <= rx_data;
                        if (rx_idx == 6'd1) rx_p1 <= rx_data;
                        if (rx_idx == 6'd2) rx_p2 <= rx_data;
                        if (rx_idx + 6'd1 == rx_len[5:0])
                            rx_st <= 3'd4;
                        else
                            rx_idx <= rx_idx + 6'd1;
                    end
                    3'd4: begin
                        rx_st <= 3'd0;
                        if (rx_data == rx_crc) begin
                            if (rx_cmd == RR_ACK || rx_cmd == RR_STATUS) begin
                                online_cnt  <= ONLINE_TIMEOUT;
                                card_online <= 1'b1;
                            end
                            if (rx_cmd == RR_STATUS && rx_len >= 8'd3) begin
                                card_state <= rx_p0;
                                card_batt  <= rx_p1;
                                card_temp  <= rx_p2;
                            end
                        end
                    end
                    default: rx_st <= 3'd0;
                endcase
            end
        end
    end

endmodule

`default_nettype wire

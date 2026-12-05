// YCbCr (BT.601 limited range) -> RGB888, 3-stage pipeline, fixed point (x256).
// R = 1.164(Y-16) + 1.596(Cr-128);  G = 1.164(Y-16) - 0.392(Cb-128) - 0.813(Cr-128);  B = 1.164(Y-16) + 2.017(Cb-128)
// Coefficients are made BT.709-selectable with the BT709 parameter (HD scalers usually use 709).
module ycbcr2rgb #(parameter BT709 = 0) (
    input  wire       clk,
    input  wire [7:0] y, cb, cr,
    input  wire       de_in,
    output reg  [7:0] r, g, b,
    output reg        de_out        // delayed by 3 clocks
);
    localparam signed [11:0] KY  = 12'sd298;                                  // 1.164 * 256
    localparam signed [11:0] KRV = BT709 ? 12'sd459 : 12'sd409;               // Cr -> R
    localparam signed [11:0] KGU = BT709 ? 12'sd55  : 12'sd100;               // Cb -> G
    localparam signed [11:0] KGV = BT709 ? 12'sd136 : 12'sd208;               // Cr -> G
    localparam signed [11:0] KBU = BT709 ? 12'sd541 : 12'sd516;               // Cb -> B

    reg signed [19:0] ay, rv, gu, gv, bu;
    reg               d1, d2;
    reg signed [20:0] sr, sg, sb;

    function [7:0] clip(input signed [20:0] v);   // value is x256
        reg signed [12:0] t;
        begin
            t = v >>> 8;
            clip = (t < 0) ? 8'd0 : (t > 255) ? 8'd255 : t[7:0];
        end
    endfunction

    always @(posedge clk) begin
        // stage 1: products
        ay <= (KY  * ($signed({1'b0, y})  - 16));
        rv <= (KRV * ($signed({1'b0, cr}) - 128));
        gu <= (KGU * ($signed({1'b0, cb}) - 128));
        gv <= (KGV * ($signed({1'b0, cr}) - 128));
        bu <= (KBU * ($signed({1'b0, cb}) - 128));
        d1 <= de_in;
        // stage 2: sums (+128 rounding)
        sr <= ay + rv + 128;
        sg <= ay - gu - gv + 128;
        sb <= ay + bu + 128;
        d2 <= d1;
        // stage 3: clip
        r <= clip(sr); g <= clip(sg); b <= clip(sb);
        de_out <= d2;
    end
endmodule

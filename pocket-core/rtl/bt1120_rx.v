// BT.1120 16-bit (Y + CbCr) capture with embedded SAV/EAV sync, driven by the RK3566 VOP.
// Clocked by the pixel clock received from the card (BT_CLK, cart pin 22).  One pixel per clock: Y plus the current Cb/Cr
// pair (4:2:2 -> 4:4:4 by holding), with data-enable and line/frame markers.  Output latency: 5 clocks.
// The 4-word FF 00 00 XY preamble is detected on the luma lane; a 4-stage pipeline lets the preamble words that
// precede an EAV be cancelled before they reach the output, so only real pixels have de = 1.
// Y_ON_HIGH selects which byte lane carries luma (to be confirmed against the RK3566 TRM, see docs/VALIDATION.md).
module bt1120_rx #(parameter Y_ON_HIGH = 1) (
    input  wire        clk,
    input  wire [15:0] d,           // BT_D15..BT_D0
    output reg  [7:0]  y,
    output reg  [7:0]  cb,
    output reg  [7:0]  cr,
    output reg         de,          // active video pixel
    output reg         sol,         // first active pixel of a line
    output reg         sof,         // first active pixel of a frame
    output reg         field,       // F bit of the last XY word
    output reg         vblank       // V bit of the last XY word
);
    wire [7:0] ya = Y_ON_HIGH ? d[15:8] : d[7:0];
    wire [7:0] ca = Y_ON_HIGH ? d[7:0]  : d[15:8];

    reg [7:0] y1, y2, y3;                       // luma history (previous three words)
    wire sync_hit = (y3 == 8'hFF) && (y2 == 8'h00) && (y1 == 8'h00);   // current word is the XY code
    wire f_bit = ya[6], v_bit = ya[5], h_bit = ya[4];

    reg act, ph, first_pend, fs_pend, prev_v;   // arrival-side state
    // pipeline p0..p3: {valid, first, fs, phase, y, c}
    reg [7:0] py0, py1, py2, py3, pc0, pc1, pc2, pc3;
    reg       pv0, pv1, pv2, pv3, pf0, pf1, pf2, pf3, ps0, ps1, ps2, ps3, pp0, pp1, pp2, pp3;

    always @(posedge clk) begin
        y3 <= y2; y2 <= y1; y1 <= ya;

        if (sync_hit) begin
            field <= f_bit; vblank <= v_bit;
            act <= !h_bit && !v_bit;                         // SAV of an active line opens video
            if (!h_bit && !v_bit) begin
                ph <= 1'b0; first_pend <= 1'b1;
                fs_pend <= prev_v;                           // first active line after vertical blanking
            end
            prev_v <= v_bit;
        end

        // arrival stage: tag the word; the XY word and the three preamble words behind it are cancelled
        pv0 <= act && !sync_hit; py0 <= ya; pc0 <= ca; pp0 <= ph;
        pf0 <= first_pend && act; ps0 <= fs_pend && first_pend && act;
        if (act && !sync_hit) begin
            ph <= ~ph;
            if (first_pend) begin first_pend <= 1'b0; fs_pend <= 1'b0; end
        end
        pv1 <= pv0 && !sync_hit; py1 <= py0; pc1 <= pc0; pf1 <= pf0; ps1 <= ps0; pp1 <= pp0;
        pv2 <= pv1 && !sync_hit; py2 <= py1; pc2 <= pc1; pf2 <= pf1; ps2 <= ps1; pp2 <= pp1;
        pv3 <= pv2 && !sync_hit; py3 <= py2; pc3 <= pc2; pf3 <= pf2; ps3 <= ps2; pp3 <= pp2;

        // output stage
        de <= pv3; sol <= pv3 && pf3; sof <= pv3 && pf3 && ps3;
        if (pv3) begin
            y <= py3;
            if (!pp3) cb <= pc3; else cr <= pc3;
        end
    end

    initial begin
        y3 = 0; y2 = 0; y1 = 0; act = 0; ph = 0; first_pend = 0; fs_pend = 0; prev_v = 1; field = 0; vblank = 1;
        pv0 = 0; pv1 = 0; pv2 = 0; pv3 = 0; pf0 = 0; pf1 = 0; pf2 = 0; pf3 = 0; ps0 = 0; ps1 = 0; ps2 = 0; ps3 = 0;
        de = 0; sol = 0; sof = 0; cb = 8'h80; cr = 8'h80; y = 8'h10;
    end
endmodule

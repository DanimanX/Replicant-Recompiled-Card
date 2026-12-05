// BT.1120 16-bit (Y + CbCr) capture with embedded SAV/EAV sync, driven by the RK3566 VOP.
// Clocked by the pixel clock received from the card (BT_CLK, cart pin 22).  Output is one pixel per clock:
// Y plus the current Cb/Cr pair (4:2:2 -> 4:4:4 by holding), with data-enable and frame/line markers.
// Y_ON_HIGH selects which byte lane carries luma (to be confirmed against the RK3566 TRM, see docs/VALIDATION.md).
module bt1120_rx #(parameter Y_ON_HIGH = 1) (
    input  wire        clk,         // pixel clock from the card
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

    reg [7:0] y1, y2, y3;           // luma history for FF 00 00 XY detection
    reg [7:0] c1;
    reg       act;                  // inside active video (after SAV, before EAV)
    reg       phase;                // 0: Cb, 1: Cr
    reg       first_line, line_start;
    reg       prev_vblank;

    wire sync_hit = (y3 == 8'hFF) && (y2 == 8'h00) && (y1 == 8'h00);   // ya is the XY word
    wire f_bit = ya[6], v_bit = ya[5], h_bit = ya[4];

    always @(posedge clk) begin
        y3 <= y2; y2 <= y1; y1 <= ya;
        de <= 1'b0; sol <= 1'b0; sof <= 1'b0;

        if (sync_hit) begin
            field <= f_bit; vblank <= v_bit;
            if (!h_bit) begin       // SAV
                act <= 1'b1; phase <= 1'b0; line_start <= 1'b1;
                if (prev_vblank && !v_bit) first_line <= 1'b1;
            end else begin          // EAV
                act <= 1'b0;
            end
            prev_vblank <= v_bit;
        end else if (act) begin
            // 16-bit BT.1120: every clock carries one Y; chroma alternates Cb (even pixel) / Cr (odd pixel)
            if (!phase) begin cb <= ca; y <= ya; end else begin cr <= ca; y <= ya; end
            de <= 1'b1;
            if (line_start) begin sol <= 1'b1; line_start <= 1'b0; if (first_line) begin sof <= 1'b1; first_line <= 1'b0; end end
            phase <= ~phase;
        end
    end

    initial begin y3 = 0; y2 = 0; y1 = 0; act = 0; phase = 0; first_line = 0; line_start = 0; prev_vblank = 1; field = 0; vblank = 1; end
endmodule

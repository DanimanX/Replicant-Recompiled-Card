// Testbench: 8x4 active-pixel frame (grey ramp, neutral chroma) with SAV/EAV, checks pixel count and YCbCr->RGB grey result.
`timescale 1ns/1ps
module tb_bt1120;
    reg clk = 0; always #5 clk = ~clk;
    reg [15:0] d = 16'h1080;               // blanking: Y=0x10, C=0x80
    wire [7:0] y, cb, cr, r, g, b; wire de, sol, sof, field, vblank, de_o;
    bt1120_rx #(.Y_ON_HIGH(1)) rx (.clk(clk), .d(d), .y(y), .cb(cb), .cr(cr), .de(de), .sol(sol), .sof(sof), .field(field), .vblank(vblank));
    ycbcr2rgb cc (.clk(clk), .y(y), .cb(cb), .cr(cr), .de_in(de), .r(r), .g(g), .b(b), .de_out(de_o));

    function [7:0] ramp(input integer n); begin ramp = 32 + n * 24; end endfunction
    integer line, px, npix = 0, nsof = 0, nsol = 0, bad = 0;
    task word(input [15:0] w); begin d = w; @(posedge clk); #1; end endtask
    task code(input [7:0] xy); begin word(16'hFFFF); word(16'h0000); word(16'h0000); word({xy, xy}); end endtask
    always @(posedge clk) begin
        if (de) npix <= npix + 1;
        if (sof) nsof <= nsof + 1;
        if (sol) nsol <= nsol + 1;
        if (de_o && !(r == g && g == b)) bad <= bad + 1;   // neutral chroma must give grey
    end
    initial begin
        repeat (4) word(16'h1080);
        // XY words: SAV active = 0x80, EAV active = 0x9D, SAV vblank = 0xAB, EAV vblank = 0xB6
        code(8'hAB); code(8'hB6); word(16'h1080); word(16'h1080);     // one blanking line (V=1)
        for (line = 0; line < 4; line = line + 1) begin
            code(8'h80);
            for (px = 0; px < 8; px = px + 1) word({ramp(px), 8'h80});
            code(8'h9D);
            repeat (4) word(16'h1080);
        end
        repeat (10) word(16'h1080);
        if (npix == 32 && nsof == 1 && nsol == 4 && bad == 0) $display("PASS: pixels=%0d sof=%0d sol=%0d", npix, nsof, nsol);
        else $display("FAIL: pixels=%0d sof=%0d sol=%0d bad=%0d", npix, nsof, nsol, bad);
        $finish;
    end
endmodule

// Testbench: I2S master model -> i2s_rx (left 0x1234 / right 0xABCD), and UART loopback (0xA5, 0x3C).
`timescale 1ns/1ps
module tb_audio_uart;
    reg clk = 0; always #5 clk = ~clk;                // 100 MHz audio-domain clock
    // ---- I2S master: SCLK = clk/16, 16 bits, LRCK changes one SCLK before the MSB
    reg sclk = 0, lrck = 1, sd = 0; integer divc = 0;
    always @(posedge clk) begin divc <= divc + 1; if (divc % 8 == 7) sclk <= ~sclk; end
    reg [15:0] words [0:3]; initial begin words[0] = 16'h1234; words[1] = 16'hABCD; words[2] = 16'h1234; words[3] = 16'hABCD; end
    integer bitn = 0, wi = 0;
    always @(negedge sclk) begin                      // data and LRCK change on the falling edge
        if (bitn == 0) begin lrck <= wi[0]; sd <= 1'b0; end          // delay slot: LRCK toggled, MSB comes next SCLK
        else sd <= words[wi][16 - bitn];
        bitn <= bitn + 1;
        if (bitn == 16) begin bitn <= 0; wi <= (wi + 1) % 4; end
    end
    wire [15:0] left, right; wire vl, vr;
    i2s_rx #(.BITS(16)) i2s (.clk(clk), .sclk(sclk), .lrck(lrck), .sd(sd), .left(left), .right(right), .valid_l(vl), .valid_r(vr));
    integer lok = 0, rok = 0;
    always @(posedge clk) begin
        if (vl && left == 16'h1234) lok <= lok + 1;
        if (vr && right == 16'hABCD) rok <= rok + 1;
    end
    // ---- UART loopback
    wire txw; wire [7:0] rd; wire rv, busy; reg [7:0] td = 0; reg ts = 0; integer got = 0; reg [7:0] r0, r1;
    uart #(.CLK_HZ(100_000_000), .BAUD(5_000_000)) u (.clk(clk), .rx(txw), .tx(txw), .tx_data(td), .tx_start(ts), .tx_busy(busy), .rx_data(rd), .rx_valid(rv));
    always @(posedge clk) if (rv) begin if (got == 0) r0 <= rd; else r1 <= rd; got <= got + 1; end
    initial begin
        #200; @(posedge clk); td <= 8'hA5; ts <= 1; @(posedge clk); ts <= 0; #20;
        wait (!busy); #200; @(posedge clk); td <= 8'h3C; ts <= 1; @(posedge clk); ts <= 0; #20;
        wait (!busy); #2000;
        #20000;
        if (lok >= 2 && rok >= 2 && got == 2 && r0 == 8'hA5 && r1 == 8'h3C) $display("PASS: i2s L/R ok (%0d/%0d), uart %h %h", lok, rok, r0, r1);
        else $display("FAIL: i2s L=%0d R=%0d (left=%h right=%h), uart got=%0d r0=%h r1=%h", lok, rok, left, right, got, r0, r1);
        $finish;
    end
endmodule

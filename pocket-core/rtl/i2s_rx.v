// I2S receiver (card = master, Pocket FPGA = slave) for the RK3566 I2S3 output: SCLK (pin 23), LRCK (pin 24), SDO (pin 25).
// Standard I2S: data MSB-first, one SCLK delay after the LRCK edge, LRCK low = left.  clk is the FPGA audio-domain clock
// (>= 8 x SCLK); the three card signals are synchronised into it.
module i2s_rx #(parameter BITS = 16) (
    input  wire clk,
    input  wire sclk, lrck, sd,
    output reg  [BITS-1:0] left, right,
    output reg  valid_l, valid_r         // 1-clk pulses when a new sample is available
);
    reg [2:0] sc, lc, dc;
    always @(posedge clk) begin sc <= {sc[1:0], sclk}; lc <= {lc[1:0], lrck}; dc <= {dc[1:0], sd}; end
    wire sclk_rise = (sc[2:1] == 2'b01);
    wire lr = lc[1];
    reg  lr_d;
    reg  [BITS-1:0] sh;
    reg  [5:0] cnt;
    always @(posedge clk) begin
        valid_l <= 1'b0; valid_r <= 1'b0;
        if (sclk_rise) begin
            lr_d <= lr;
            if (lr != lr_d) begin                       // word boundary: previous word is complete
                if (lr_d == 1'b0) begin left  <= sh; valid_l <= 1'b1; end
                else              begin right <= sh; valid_r <= 1'b1; end
                cnt <= 0; sh <= 0;
            end else if (cnt < 6'd1 + BITS) begin
                // first SCLK after the edge is the I2S delay slot -> skip it
                if (cnt != 0) sh <= {sh[BITS-2:0], dc[1]};
                cnt <= cnt + 1'b1;
            end
        end
    end
    initial begin lr_d = 0; cnt = 0; sh = 0; left = 0; right = 0; end
endmodule

// Small 8N1 UART (RX + TX) for the Pocket <-> card control link (cart pins 2 and 26).
module uart #(parameter CLK_HZ = 74250000, parameter BAUD = 1000000) (
    input  wire clk,
    input  wire rx,
    output reg  tx,
    input  wire [7:0] tx_data, input wire tx_start, output wire tx_busy,
    output reg  [7:0] rx_data, output reg rx_valid
);
    localparam integer DIV = CLK_HZ / BAUD;
    // RX
    reg [2:0] rs; always @(posedge clk) rs <= {rs[1:0], rx};
    reg [15:0] rc; reg [3:0] rb; reg rbusy; reg [7:0] rsh;
    always @(posedge clk) begin
        rx_valid <= 1'b0;
        if (!rbusy) begin
            if (rs[2] == 1'b0) begin rbusy <= 1; rc <= DIV + DIV / 2 - 1; rb <= 0; end   // start bit seen: sample mid first data bit
        end else if (rc == 0) begin
            rc <= DIV - 1;
            if (rb < 8) begin rsh <= {rs[2], rsh[7:1]}; rb <= rb + 1; end
            else begin rbusy <= 0; if (rs[2]) begin rx_data <= rsh; rx_valid <= 1'b1; end end
        end else rc <= rc - 1;
    end
    // TX
    reg [15:0] tc; reg [3:0] tb; reg [9:0] tsh; reg tbusy;
    assign tx_busy = tbusy;
    always @(posedge clk) begin
        if (!tbusy) begin
            tx <= 1'b1;
            if (tx_start) begin tsh <= {1'b1, tx_data, 1'b0}; tbusy <= 1; tb <= 0; tc <= DIV - 1; end
        end else if (tc == 0) begin
            tx <= tsh[0]; tsh <= {1'b1, tsh[9:1]}; tc <= DIV - 1;
            if (tb == 10) tbusy <= 0; else tb <= tb + 1;
        end else tc <= tc - 1;
    end
    initial begin tx = 1; rbusy = 0; tbusy = 0; rx_valid = 0; rs = 3'b111; end
endmodule

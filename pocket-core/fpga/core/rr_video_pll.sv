// rr_video_pll: Exact 25.200 MHz pixel clock (640x480 @ 60.00 Hz, 800x525 total)
// Reference input: Pocket clk_74a (74.25 MHz)
//
// Integer-N VCO math (0 ppm error):
//   f_vco     = 74.25 * 112 / 11 = 756.0 MHz   (M = 112, N = 11)
//   clk_pix   = 756.0 / 30       = 25.200 MHz  (C0 = 30, 0 deg)
//   clk_pix90 = 756.0 / 30       = 25.200 MHz  (C1 = 30, +90 deg = 9921 ps)

`default_nettype none

module rr_video_pll (
    input  wire refclk,      // clk_74a: 74.25 MHz
    input  wire rst,
    output wire clk_pix,     // 25.200 MHz
    output wire clk_pix_90,  // 25.200 MHz + 90 deg
    output wire locked
);
    wire [1:0] outclk;
    assign clk_pix    = outclk[0];
    assign clk_pix_90 = outclk[1];

    altera_pll #(
        .fractional_vco_multiplier("false"),
        .reference_clock_frequency("74.25 MHz"),
        .operation_mode("direct"),
        .number_of_clocks(2),
        .output_clock_frequency0("25.200000 MHz"),
        .phase_shift0("0 ps"),
        .duty_cycle0(50),
        .output_clock_frequency1("25.200000 MHz"),
        .phase_shift1("9921 ps"),
        .duty_cycle1(50),
        .pll_type("Cyclone V"),
        .pll_subtype("General"),
        .m_cnt_hi_div(56), .m_cnt_lo_div(56),                                     // M = 112
        .n_cnt_hi_div(6),  .n_cnt_lo_div(5),                                      // N = 11
        .m_cnt_bypass_en("false"), .n_cnt_bypass_en("false"),
        .m_cnt_odd_div_duty_en("false"), .n_cnt_odd_div_duty_en("true"),
        .c_cnt_hi_div0(15), .c_cnt_lo_div0(15), .c_cnt_odd_div_duty_en0("false"), // C0 = 30
        .c_cnt_hi_div1(15), .c_cnt_lo_div1(15), .c_cnt_odd_div_duty_en1("false"), // C1 = 30
        .pll_vco_div(1),
        .pll_cp_current(20),
        .pll_bwctrl(4000),
        .pll_output_clk_frequency("756.0 MHz"),
        .mimic_fbclk_type("GCLK"),
        .pll_fbclk_mux_1("glb"),
        .pll_fbclk_mux_2("m_cnt"),
        .pll_m_cnt_in_src("ph_mux_clk"),
        .pll_slf_rst("true")
    ) pll_i (
        .refclk(refclk),
        .rst(rst),
        .fbclk(1'b0),
        .outclk(outclk),
        .locked(locked),
        .zdbclk(),
        .fboutclk()
    );
endmodule

`default_nettype wire

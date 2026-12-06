// Replicant Recompiled Card (RR Card v0.7) — By DanimanX — Parametric 3D-Printable Enclosure (OpenSCAD)
// Fits standard Analogue Pocket / Game Boy cartridge slot (5V sense shoulder preserved!)
// Print in PLA/PETG/Resin (0.16 mm layer height, no supports needed when laid flat).

$fn = 36;

// External Cartridge Dimensions (mm)
cart_w        = 60.5;   // Fits 61.0 mm Pocket cartridge bay cleanly
cart_lower_h  = 39.0;   // Portion inserted inside Analogue Pocket slot
cart_upper_h  = 40.0;   // Extended upper housing above Pocket top lip
cart_total_h  = cart_lower_h + cart_upper_h; // 79.0 mm total
cart_lower_t  = 7.8;    // Standard GB/GBC cartridge thickness (keeps 5V sense switch active!)
cart_upper_t  = 14.6;   // Rear bulge above Pocket: RK3566 + gap pad + Al spreader + LiPo 503035 (5.0 mm)
wall          = 1.35;   // Side walls -> 57.8 mm inner width (0.15 mm clearance/side for 57.5 mm PCB)
floor_t       = 1.6;    // Outer face thickness
pcb_t         = 1.2;    // 8-layer ENIG PCB thickness

// PCB -> Shell coordinate transform:
//   shell_x = 1.5 + pcb_x    (PCB x: 0..57.5 mm)
//   shell_y = 77.5 - pcb_y   (PCB y: 0 top .. 76.0 bottom edge fingers)

// 1S LiPo pack (503035, 5.0 x 30 x 35 mm) in rear upper housing
bat_l         = 35.0;
bat_w         = 30.0;
bat_x0        = 12.75;
bat_y0        = 43.0;
rib_h         = 2.5;

module replicant_star_2d(r_outer = 11.0, r_inner = 2.6, r_diag = 6.4) {
    union() {
        polygon([
            [0, r_outer], [r_inner, r_inner], [r_outer, 0], [r_inner, -r_inner],
            [0, -r_outer], [-r_inner, -r_inner], [-r_outer, 0], [-r_inner, r_inner]
        ]);
        rotate(45)
        polygon([
            [0, r_diag], [r_inner*0.75, r_inner*0.75], [r_diag, 0], [r_inner*0.75, -r_inner*0.75],
            [0, -r_diag], [-r_inner*0.75, -r_inner*0.75], [-r_diag, 0], [-r_inner*0.75, r_inner*0.75]
        ]);
    }
}

module half_shell(is_front = true) {
    half_low = cart_lower_t / 2;              // 3.9 mm
    back_t   = cart_upper_t - half_low;       // 10.7 mm
    step_z   = is_front ? 0 : (back_t - half_low); // 6.8 mm rear bulge behind Pocket lip
    mate_z   = is_front ? half_low : back_t;
    cav_low  = step_z + floor_t;
    difference() {
        union() {
            // Lower slot tongue (standard GB/GBC 5V geometry - NO GBA notch!)
            translate([0, 0, step_z])
                cube([cart_w, cart_lower_h, half_low]);
            // Upper electronics housing (bulges rearward 6.8 mm behind Pocket back)
            translate([0, cart_lower_h - 1.0, 0])
                cube([cart_w, cart_upper_h + 1.0, mate_z]);
        }
        // Inner PCB cavity (lower tongue + deep upper cavity)
        translate([wall, 12.0, cav_low])
            cube([cart_w - 2*wall, cart_lower_h - 12.0 + 1.0, 14.0]);
        translate([wall, cart_lower_h - 1.0, floor_t])
            cube([cart_w - 2*wall, cart_total_h - (cart_lower_h - 1.0) - floor_t, 14.0]);
        // Bottom 32-pin gold edge finger opening (J5)
        translate([3.5, -0.5, cav_low])
            cube([cart_w - 7.0, 13.0, 10.0]);
        // Top edge microSD slot (J6: pcb_x = 14.0 -> shell_x = 15.5, width 16.0 mm) + finger crescent
        translate([7.5, cart_total_h - floor_t - 1.0, mate_z - 3.0])
            cube([16.0, floor_t + 2.0, 3.5]);
        translate([15.5, cart_total_h - 0.3, mate_z - 1.5])
            rotate([90, 0, 0]) cylinder(r = 4.5, h = 3.0, center = true, $fn = 24);
        // Top edge USB-C charging/debug port (J4: pcb_x = 33.5 -> shell_x = 35.0, accessible while playing!)
        translate([29.8, cart_total_h - floor_t - 1.0, mate_z - 4.4])
            cube([10.4, floor_t + 2.0, 4.8]);
        // Top edge POWER button opening (SW1: pcb_x = 50.0 -> shell_x = 51.5)
        translate([48.0, cart_total_h - floor_t - 1.0, mate_z - 3.8])
            cube([7.0, floor_t + 2.0, 4.2]);
        // Front outer face branding: Replicant Star + "RR CARD" + "BY DANIMANX" (mirrored for outside)
        if (is_front) {
            translate([cart_w / 2, 62.5, -0.01]) mirror([1, 0, 0])
                linear_extrude(0.65) replicant_star_2d(10.0, 2.3, 5.8);
            translate([cart_w / 2, 46.5, -0.01]) mirror([1, 0, 0])
                linear_extrude(0.65) text("RR CARD", size = 5.4, halign = "center", font = "Liberation Sans:style=Bold");
            translate([cart_w / 2, 41.0, -0.01]) mirror([1, 0, 0])
                linear_extrude(0.55) text("BY DANIMANX", size = 2.6, halign = "center", font = "Liberation Sans");
        }
        // Rear half: rear cooling vents over RK3566/LPDDR4X + upper side vents (clears top USB-C)
        if (!is_front) {
            for (i = [0:4])
                translate([15.25 + i*7.0, 46.0, -0.5])
                    cube([2.2, 22.0, floor_t + 1.0]);
            for (i = [0:2]) {
                translate([-0.5, 50.0 + i*6.0, floor_t + 1.2])
                    cube([wall + 1.2, 2.4, back_t - floor_t - 2.6]);
                translate([cart_w - wall - 0.7, 50.0 + i*6.0, floor_t + 1.2])
                    cube([wall + 1.2, 2.4, back_t - floor_t - 2.6]);
            }
        }
        // M2.5 screw bosses through-holes
        for (mx = [7.0, cart_w - 7.0]) {
            translate([mx, 35.5, -0.5]) cylinder(h = 16.0, d = is_front ? 2.6 : 2.1);
        }
    }
}

// Battery retention: four L-shaped corner ribs on the inside of the rear (thick) half
module battery_ribs() {
    c = 0.3;
    for (cx = [0, 1], cy = [0, 1]) {
        x = bat_x0 - c - 1.2 + cx * (bat_l + 2*c + 1.2);
        y = bat_y0 - c - 1.2 + cy * (bat_w + 2*c + 1.2);
        translate([x, y + (cy ? -4.8 : 0), floor_t]) cube([1.2, 6.0, rib_h]);
        translate([x + (cx ? -4.8 : 0), y, floor_t]) cube([6.0, 1.2, rib_h]);
    }
}

// Render front & back halves side-by-side ready for slicing
translate([0, 0, 0]) half_shell(true);
translate([2*cart_w + 8, 0, 0]) mirror([1, 0, 0]) { half_shell(false); battery_ribs(); }

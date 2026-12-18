// Replicant Recompiled Card (RR Card v0.9) — By DanimanX — Parametric 3D-Printable Enclosure (OpenSCAD)
// Fits standard Analogue Pocket / Game Boy cartridge slot (5V sense shoulder preserved!)
// Updated for:
//   - 2x top-edge 3.5mm TRS MIDI IN/OUT jacks (J7 @ pcb_x=40.9, J8 @ pcb_x=52.15)
//   - Shifted top-edge USB-C (J4 @ pcb_x=29.5) + right-edge POWER button (SW1 @ pcb_y=26.0)
//   - High-capacity 705068 LiPo battery (7.0 x 50 x 68 mm, 2500-2800 mAh, 2-pin JST-PH 2.0mm) mounted horizontally in rear bay
// Print in PLA/PETG/Resin (0.16 mm layer height, no supports needed when laid flat).

$fn = 36;

// External Cartridge Dimensions (mm)
cart_w        = 60.5;   // Lower tongue fits 61.0 mm Analogue Pocket cartridge bay cleanly
upper_w       = 73.0;   // Rear upper bay width (centered; 15 mm narrower than 88 mm Pocket) -> 70.3 mm inner for 68 mm 705068 LiPo
side_wing     = (upper_w - cart_w) / 2; // 6.25 mm wing on each side of rear upper bay
cart_lower_h  = 26.0;   // Lower slot tongue inside Analogue Pocket rear lip (5V sense switch active!)
cart_upper_h  = 53.0;   // Upper housing height (total 79.0 mm — keeps PCB top-edge ports flush!)
cart_total_h  = cart_lower_h + cart_upper_h; // 79.0 mm total
cart_lower_t  = 7.8;    // Standard GB/GBC cartridge thickness
cart_upper_t  = 19.6;   // Rear bulge: PCB (1.2) + 3.5mm TRS jacks (5.0) + 705068 LiPo (7.0) + walls/clearance
wall          = 1.35;   // Side walls -> 57.8 mm PCB inner width, 70.3 mm battery inner width
floor_t       = 1.6;    // Outer face thickness
pcb_t         = 1.2;    // 8-layer ENIG PCB thickness

// PCB -> Shell coordinate transform:
//   shell_x = 1.5 + pcb_x    (PCB x: 0..57.5 mm)
//   shell_y = 77.5 - pcb_y   (PCB y: 0 top .. 76.0 bottom edge fingers)

// 1S LiPo pack (705068, 7.0 x 50 x 68 mm, ~2500-2800 mAh) mounted horizontally in rear upper housing
bat_l         = 68.0;   // Horizontal span (X)
bat_w         = 50.0;   // Vertical span (Y)
bat_x0        = (cart_w - bat_l) / 2; // -3.75 mm (centered in upper_w = 73.0 mm)
bat_y0        = 26.5;   // 26.5 .. 76.5 mm
rib_h         = 3.0;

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
    back_t   = cart_upper_t - half_low;       // 15.7 mm
    step_z   = is_front ? 0 : (back_t - half_low); // 11.8 mm rear bulge behind Pocket lip
    mate_z   = is_front ? half_low : back_t;
    cav_low  = step_z + floor_t;
    difference() {
        union() {
            // Lower slot tongue (standard GB/GBC 5V geometry - NO GBA notch!)
            translate([0, 0, step_z])
                cube([cart_w, cart_lower_h + 1.0, half_low]);
            // Upper electronics + 705068 battery housing:
            //   - Front half stays 60.5 mm wide to clear Analogue Pocket's 61 mm slot rails!
            //   - Rear 73 mm upper battery bay sits strictly behind the Pocket's rear face with closed front wing walls.
            if (is_front) {
                translate([0, cart_lower_h - 1.0, 0])
                    cube([cart_w, cart_upper_h + 1.0, mate_z]);
            } else {
                translate([0, cart_lower_h - 1.0, step_z])
                    cube([cart_w, cart_upper_h + 1.0, half_low]);
                translate([-side_wing, cart_lower_h - 1.0, 0])
                    cube([upper_w, cart_upper_h + 1.0, step_z + 0.5]);
            }
        }
        // Inner PCB cavity (lower tongue)
        translate([wall, 12.0, cav_low])
            cube([cart_w - 2*wall, cart_lower_h - 12.0 + 1.0, 18.0]);
        // Inner upper cavity (57.8 mm PCB core + 70.3 mm closed rear battery bay for 68 mm 705068 LiPo)
        translate([wall, cart_lower_h - 1.0, floor_t])
            cube([cart_w - 2*wall, cart_total_h - (cart_lower_h - 1.0) - floor_t, 18.0]);
        if (!is_front) {
            translate([-side_wing + wall, cart_lower_h - 1.0, floor_t])
                cube([upper_w - 2*wall, cart_total_h - (cart_lower_h - 1.0) - floor_t, step_z - 2*floor_t]);
        }
        // Bottom 32-pin gold edge finger opening (J5)
        translate([3.5, -0.5, cav_low])
            cube([cart_w - 7.0, 13.0, 12.0]);
        // Top edge microSD slot (J6: pcb_x = 14.0 -> shell_x = 15.5, width 16.0 mm) + finger crescent
        translate([7.5, cart_total_h - floor_t - 1.0, mate_z - 3.0])
            cube([16.0, floor_t + 2.0, 3.5]);
        translate([15.5, cart_total_h - 0.3, mate_z - 1.5])
            rotate([90, 0, 0]) cylinder(r = 4.5, h = 3.0, center = true, $fn = 24);
        // Top edge USB-C charging/debug port (J4: pcb_x = 29.5 -> shell_x = 31.0)
        translate([25.8, cart_total_h - floor_t - 1.0, mate_z - 4.4])
            cube([10.4, floor_t + 2.0, 4.8]);
        // Top edge 3.5mm TRS MIDI IN (J7: pcb_x = 40.9 -> shell_x = 42.4)
        translate([42.4, cart_total_h - floor_t - 1.0, mate_z - 3.7])
            rotate([-90, 0, 0]) cylinder(d = 6.4, h = floor_t + 2.5, $fn = 28);
        // Top edge 3.5mm TRS MIDI OUT (J8: pcb_x = 52.15 -> shell_x = 53.65)
        translate([53.65, cart_total_h - floor_t - 1.0, mate_z - 3.7])
            rotate([-90, 0, 0]) cylinder(d = 6.4, h = floor_t + 2.5, $fn = 28);
        // Right side POWER button opening (SW1: pcb_y = 26.0 -> shell_y = 51.5)
        translate([cart_w + side_wing - wall - 1.0, 47.5, mate_z - 4.2])
            cube([wall + 2.5, 8.0, 4.6]);
        // Front outer face branding: Replicant Star + "RR CARD" + "MIDI"
        if (is_front) {
            translate([cart_w / 2, 62.5, -0.01]) mirror([1, 0, 0])
                linear_extrude(0.65) replicant_star_2d(10.0, 2.3, 5.8);
            translate([cart_w / 2, 46.5, -0.01]) mirror([1, 0, 0])
                linear_extrude(0.65) text("RR CARD", size = 5.4, halign = "center", font = "Liberation Sans:style=Bold");
            translate([cart_w / 2, 41.0, -0.01]) mirror([1, 0, 0])
                linear_extrude(0.55) text("BY DANIMANX", size = 2.6, halign = "center", font = "Liberation Sans");
        }
        // Rear half: cooling vents over RK3566/LPDDR4X + side vents
        if (!is_front) {
            for (i = [0:4])
                translate([15.25 + i*7.0, 44.0, -0.5])
                    cube([2.2, 22.0, floor_t + 1.0]);
            for (i = [0:2]) {
                translate([-side_wing - 0.5, 34.0 + i*6.0, floor_t + 1.5])
                    cube([wall + 1.2, 2.4, back_t - floor_t - 3.5]);
                translate([cart_w + side_wing - wall - 0.7, 34.0 + i*6.0, floor_t + 1.5])
                    cube([wall + 1.2, 2.4, back_t - floor_t - 3.5]);
            }
        }
        // M2.5 screw bosses through-holes
        for (mx = [7.0, cart_w - 7.0]) {
            translate([mx, 35.5, -0.5]) cylinder(h = 22.0, d = is_front ? 2.6 : 2.1);
        }
    }
}

// Battery retention: four L-shaped corner ribs on the inside of the rear (thick) half for 705068 (68x50x7mm)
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
translate([2*cart_w + 18, 0, 0]) mirror([1, 0, 0]) { half_shell(false); battery_ribs(); }

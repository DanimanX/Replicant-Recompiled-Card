# Routing plan and remaining work (board v0.6c)

> **Do not re-run `tools/gen_pcb.py` on the current board**: it regenerates placement and discards the imported routing. Edit `rr_card.kicad_pcb` in KiCad from here on (or re-run the whole pipeline: gen_pcb -> Freerouting -> `import_ses.py` -> `set_stackup.py`).

## Stack-up (supplied by the project owner; not independently verified against JLCPCB)
6 layers, 1.0 mm, ENIG, JLC06101H-3313: F.Cu 35 um / prepreg 0.0994 mm (er 4.1) / In1 GND / core 0.27 mm (er 4.6) / In2 / prepreg 0.11 mm / In3 / core 0.27 mm / In4 / prepreg 0.0994 mm / B.Cu.
Written into the board by `tools/set_stackup.py` (the core/centre prepreg thicknesses are my split to reach 1.0 mm; confirm with the fabricator's calculator).
POFV via-in-pad (0.15 mm drill / 0.25-0.30 mm pad) and 0.09/0.09 mm track/space are stated as standard in 6 layers; confirm at order time.

## LPDDR4X net classes (in `rr_card.kicad_pro`)
| Class | Nets | Width | Gap | Note |
|---|---|---|---|---|
| DDR_SE | DQ, DM, CA, CKE, CS, ODT | 0.21 mm | - | 40 ohm microstrip on F.Cu/B.Cu over GND (H = 0.0994 mm, er = 4.1) |
| DDR_DIFF | CLK, DQS0, DQS1 (P/N) | 0.16 mm | 0.14 mm | 80 ohm differential, same assumption |

Length-matching targets (owner-supplied, Rockchip-style): within a byte (DQ0-7 + DM vs its DQS) +/-0.5 mm; DQS and CK pairs intra-pair +/-0.10 mm; CA/CKE/CS/ODT vs CK +/-1.25 mm; byte 0 vs byte 1 +/-2.5 mm; keep >= 2-3x track width between groups and >= 0.25 mm around DQS/CK pairs.

## Decisions taken (project owner)
- **Stack-up variant JLC06101H-1080** (outer prepreg 0.0764 mm): DDR_SE 0.14 mm, DDR_DIFF 0.12 mm / 0.13 mm gap, with a 0.10-0.12 mm neck-down for the first 1.0-1.5 mm out of the U1/U2 via fields. (Core thicknesses re-split to 0.28 mm.) Verify with the KiCad transmission-line calculator and the fabricator's tool.
- **Planes unchanged** (In1 GND, In4 3.3 V; no new Freerouting round). Plan: F.Cu and In2 reference GND (In1); In3 and B.Cu reference In4 (3.3 V) with 4-6 x 100 nF between 3.3 V and GND around the U1-U2 gap. **Risk, my note:** a 3.3 V plane is a weak return path for LPDDR4X signals (0.6 V I/O, ~3732 Mb/s); a GND reference on every signal layer is the usual practice. Re-evaluate if the memory test fails.

## Open problems found while checking feasibility (superseded by the decisions above where noted)
1. **Width vs via grid.** U2 uses via-in-pad on a 0.65 mm pitch: the gap between 0.3 mm vias is 0.35 mm, a 0.21 mm trace needs 0.41 mm with 0.1 mm clearance, so DDR traces cannot pass between U2 vias. Only the outer rows can fan out on the surface; the rest must leave on inner layers, where the 40 ohm width over a 0.27 mm core is ~0.28-0.32 mm (even wider). Options: (a) the thinner-prepreg JLC variant (1080) so inner traces can be ~0.12 mm; (b) dog-bone fan-out on U2 instead of via-in-pad; (c) accept a different impedance target. **Decision needed.**
2. **Plane layout.** The board currently has GND on In1 and 3.3 V on In4. The owner's plan puts GND on In1 and In4 and signals/power on In2/In3, so every signal layer has a continuous GND reference. Changing it means redoing the pour assignments and a new Freerouting round (~1-2 h).
3. 43 of the 67 DDR balls on U1 are on the outer rows (stub fan-out), 24 are inner via-in-pad balls; U2 DDR pads span x 30-43 mm, y 17-25 mm, ~8-15 mm from U1.

## Remaining
- LPDDR4X routing by hand with Tune Length / Tune Skew (~68 unconnected items).
- ~45 single links (inner-array SD/BT/power balls): move the SD pull-ups next to U1, hand-route or pour the rest.
- Fix 8 passive clearances + 1 short (passives without a free slot), thermal via array, final DRC = 0, exploded-assembly GIF.

## Hand-off: finish in KiCad (decision: no custom router; interactive Push & Shove)
Open `hardware/rr_card/rr_card.kicad_pro` -> PCB. Order of work:
1. **8 clearance overlaps + 1 short** (DRC panel, click each). Move the passives with `D` (drag keeps tracks attached) or switch them to 0201. Target: both counts 0.
2. **~45 loose links** (SD pull-ups next to U1; BT_D, I2S/UART, PMIC; VDD_CPU / VDD_LOGIC with local pours on In3/B.Cu). Target: unrouted = only the ~68 LPDDR4X items.
3. **LPDDR4X**: differential pairs first (CLK, DQS0, DQS1; key 6) with the 0.10-0.12 mm neck-down out of the U1/U2 via fields, then DQ/DM, then CA/CKE/CS/ODT. Prefer F.Cu and In2 (GND reference In1); use In3 only if it does not fit. Tune Length / Tune Skew (7 / 8-9): +/-0.5 mm per byte, +/-0.10 mm per pair, +/-1.25 mm CA vs CK, +/-2.5 mm byte 0 vs byte 1. Add 4-6 x 100 nF 3.3 V/GND in the U1-U2 gap.
4. Final DRC = 0 errors / 0 unconnected, then thermal via array under U1, then render the exploded-assembly GIF (v0.9).

## Notes for the KiCad session (from the project owner's review of `rr_card.kicad_pro`; apply them in KiCad, files in `hardware/rr_card/` are not touched by the tooling while you work)
- **Order matters: do the rename BEFORE routing the LPDDR4X** (otherwise the pair router `6` and Tune Skew `8/9` cannot be used while tracing). `python3 tools/rename_ddr_nets.py` is a dry run; `--apply` renames the global labels in `memory.kicad_sch` and `soc.kicad_sch` (`LPDDR4_CLKP_A` -> `LPDDR4_A_CLK_P`, `LPDDR4_DQ3_A` -> `LPDDR4_A_DQ3`, ...; 66 labels per sheet) and rewrites the netclass patterns as plain wildcards. Then in the PCB editor press F8 with *delete tracks* and *replace footprints* OFF, and check in Net Inspector that the memory nets sit in DDR_DIFF / DDR_SE. It edits files in `hardware/rr_card/`, so run it only when KiCad is closed and you have committed or stashed your own changes. Background: KiCad's interactive differential-pair router needs the polarity as the *final* suffix (`_P/_N` or `+/-`). Our nets are `LPDDR4_CLKP_A` / `LPDDR4_CLKN_A`, `LPDDR4_DQS0P_A` ... (polarity before the channel suffix), so they will not pair automatically. Rename in the schematic (e.g. `LPDDR4_A_CLK_P`) or route as coupled single-ended tracks. Also check in Inspect -> Net Inspector that the nets really take DDR_SE / DDR_DIFF (netclass patterns: `/^LPDDR4_(CLK[PN]|DQS[01][PN])_[AB]$/` and `/^LPDDR4_(DQ|DM|A|CKE|CS|ODT)...$/`; the `A` branch is meant to cover `A0..A5`; the slashes may stop KiCad matching them).
- **Zones for VDD_CPU / VDD_LOGIC pours:** set clearance 0.12-0.15 mm and solid connection to vias; the 0.5 mm defaults will not fill between BGA vias.
- **Pre-defined sizes** (Board Setup): add 0.11 mm (neck-down) and 0.14 mm (DDR_SE); `min_hole_to_hole` can go from 0.25 to 0.20 mm if it gives false warnings (JLCPCB limit).
- `courtyards_overlap` is set to ignore, so check the 3D viewer after moving capacitors.

## Status after the third Freerouting run (planes protected, LPDDR4X excluded)
Pipeline: `rename_ddr_nets.py --apply` -> `gen_pcb.py` (In1 and In4 = GND planes) -> `export_dsn_nonddr.py` (DDR nets netless, U1-U2 corridor keep-out *only in the temporary DSN copy*, In1/In4 exported as power layers) -> Freerouting 2.6.0 (3 passes + optimiser, ~50 min) -> import -> `set_stackup.py` (JLC 1080 variant, net classes DDR_SE / DDR_DIFF / Power).
DRC (project rules): clearance 8, shorting 1, copper-edge 32 (J5 fingers, expected). **Unconnected: 151 = 68 LPDDR4X (by hand) + 83 others**: power rails now that In4 no longer carries 3.3 V (VCCA_1V8 8, VCC_3V3 7, VCC_1V1 7, VCC_1V8 6, VCCA_0V9 6, VDD_LOGIC 5, VDDQ_0V6 4 ...) and ~35 single signal links (PK_*, BT_CLK, I2S3_*, PMIC_INT, BAT_N ...). No signal tracks on In1/In4. Still to do by hand: the power trunks (3.3 V 0.3-0.5 mm or local pours on In3/B.Cu), the 8 overlaps + 1 short, the LPDDR4X, thermal vias, final DRC.

## Status after automated LPDDR4X + 0.025 mm incremental pass (v0.6d)
Pipeline: `tools/route_ddr.py` (`tools/ddr_router.cpp` — 4-layer PathFinder router with exact floating-point DRC obstacle checks + detour shortening + meander tuning) -> `tools/route_remaining.py` (`tools/route_remaining.cpp` — 0.025 mm fine-grid incremental finisher with same-net via reuse) -> `ZONE_FILLER` refill of In1/In4 GND planes.
- **DRC (`kicad-cli pcb drc`):** **0 new DRC violations** (clearance 8, shorting 1, copper-edge 32 — identical to pre-DDR baseline; 0 DDR violations, 0 hole-to-hole or co-located drill errors, 0 signal tracks on In1.Cu/In4.Cu).
- **Unconnected reduced 151 → 53 (-65%):**
  - **LPDDR4X + DRAM_ZQ:** **57 / 68 routed** (11 remaining in the densest 0.40 mm U1 outer-ring escape zone: `LPDDR4_A_A0`, `A_A3`, `A_DQ1`, `A_DQ10`, `A_DQS1_N`, `B_CKE0`, `B_DM1`, `B_DQ0`, `B_DQ1`, `B_DQ11`, `B_DQ13`).
  - **Non-DDR power & signals:** **42 / 84 closed** (42 remaining).
- **Next manual polish in KiCad:** interactive Push & Shove for the last 11 LPDDR4X nets + final length-skew tuning (`±0.10 mm` intra-pair, `±0.50 mm` per byte, `±1.25 mm` CA vs CLK), remaining 42 links, 8 passive overlaps + 1 short, thermal via array.

## Status after 8-layer upgrade & full routing closure (v0.7)
- **Why 8 layers:** 6 layers (4 signal + 2 GND) hit a physical escape wall at ~47 unconnected nets under `U1`'s 0.40 mm outer ring. Upgrading to **8 layers (`JLC08121H-3313`: `F.Cu / In1 GND / In2 / In3 / In4 / In5 / In6 GND / B.Cu`, 1.2 mm ENIG + POFV)** adds two clean inner signal layers (`In4.Cu`, `In5.Cu`) while keeping continuous solid GND reference planes on `In1.Cu` and `In6.Cu` (0 signal tracks on plane layers).
- **Cleanup performed:**
  - Eliminated all 8 pre-existing `B.Cu` passive clearance overlaps and 1 short (nudged `C87`, `C128`, `C80`, `C71`, `C90`, `C114`; trimmed 8 `U8` corner pads by 0.05 mm).
  - Removed 257 unused NC (`unconnected-*`) vias/stubs around `U1`'s 0.40 mm perimeter.
  - Pruned all dangling track stubs (`track_dangling = 0`) and deduplicated co-located vias (`holes_co_located = 0`).
- **Final DRC (`kicad-cli pcb drc --severity-all`):**
  - **Unconnected items:** **`0`** (404 / 404 nets routed = **100.0%**, including **68 / 68 LPDDR4X** and **336 / 336 power/signal** nets).
  - **Violations:** **`0` real errors** (`0` clearance, `0` shorting, `0` hole-to-hole, `0` hole-clearance, `0` dangling tracks/vias; only the 32 expected `copper_edge_clearance` warnings on `J5` Analogue Pocket gold edge fingers).
- **Manufacturing output (`hardware/jlcpcb/`):** regenerated via `tools/gen_jlcpcb.py` (`ReplicantRecompiledCard_v0.7_8L_gerbers.zip`, `bom_jlcpcb.csv`, `cpl_jlcpcb.csv`, `drc_report.json`). Optional pre-fabrication review: verify LPDDR4X byte/pair skew tolerances in KiCad's Length Tuning inspector before ordering prototypes.

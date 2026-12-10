# LPDDR4/LPDDR4X memory options (cost snapshot 2026-12-04)

Prices are LCSC list prices (USD) read from the product pages on the snapshot date; most listings showed **stock 0**, so treat them as indicative and re-check live.

> **JLCPCB stock:** the selected `CXDB4CBAM-MK-A` (`C20598565`) has **no stock at JLCPCB** and must be **consigned** (supplied by the customer) for assembly. The JLCPCB BOM (`hardware/jlcpcb/bom_jlcpcb.csv`) is already corrected for the other parts.
All are 200-ball, x32 packages (10 × 14.5 mm class). **Ball-map compatibility with the footprint in `rr.pretty` is NOT yet verified for any part except the Micron MT53E1G32D2**
(the cheap vendors' datasheets could not be downloaded automatically) — check each ball table before ordering.

| Capacity | Part | Type | Price @1 / @30 | Notes |
|---|---|---|---|---|
| 2 GB (16 Gbit) | Zetta ZD512M32Z42MD1DNQ-053BT (LCSC C5140060) | LPDDR4X 1866 MHz, VFBGA-200 | $11.40 / $8.46 | cheapest listed |
| 2 GB | Alliance AS4C512M32MD4V-053BIN | LPDDR4X, 200-ball | ≈ $9 @120 (Future Electronics) | tray MOQ; well documented Western vendor |
| 2 GB (16 Gbit) | **CXMT `CXDB4CBAM-MK-A`** (alt: `CXDB4ABAM-MK`, LCSC `C20598565`) | LPDDR4X 1866 MHz, FBGA-200, 1-rank | $14.68 / $12.90 (LCSC) · ¥40–80 (~$5.50–$11 Taobao) | **Selected**; widely used on RK3566 boards |
| 4 GB (32 Gbit) | CXMT CXDB5CCBM-MK-A (LCSC C20598566) | LPDDR4X 1866 MHz, FBGA-200 | $20.67 / $19.63 | cheapest 4 GB listed |
| 4 GB | Samsung K4UBE3D4AA-MGCL (LCSC C2920257) | LPDDR4X 2133 MHz, FBGA-200 | $20.54 / $19.45 | |
| 4 GB | Samsung K4UBE3D4AB-MGCL (LCSC C5827966) | LPDDR4X 2133 MHz, FBGA-200 | $80.15 / $75.81 | 282 in stock but 4× the price |
| 4 GB | Micron MT53E1G32D2FW-046 (reference part, data sheet verified) | LPDDR4/4X automotive | not found | most expensive family |

**Selected: CXMT `CXDB4CBAM-MK-A` (compatible alt: `CXDB4ABAM-MK`, 2 GB 1-rank, LCSC `C20598565`, ~$5.50–$11 on Taobao / ~$12–$15 via JLCPCB Global Sourcing).** Switched from Zetta `C5140060` (0 stock on LCSC/JLCPCB).

Recommendation: a retro/recompiled-game console does not need 4 GB, so the **2 GB parts roughly halve the memory cost** (≈ $8–15 vs ≈ $20 for 4 GB).
Taobao could not be searched from this environment (login + captcha). If buying there, beware of re-marked or reclaimed BGA DRAM; prefer LCSC/JLCPCB or an authorised distributor.

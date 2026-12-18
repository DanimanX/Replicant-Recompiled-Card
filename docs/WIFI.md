# RR Card USB Wi-Fi prototype

Use [the Wi-Fi prototype files](../hardware/jlcpcb/wifi-prototype/) together. The parent directory contains the older v0.9 layout. Regenerate the prototype with KiCad 10 and `tools/gen_jlcpcb.py`. C8, C9 and R21 moved. U11 has no paste apertures and is omitted from the assembly BOM and placement file.

## Hand assembly

Buy one [BL-R8188EU1 ETV, SKU 6112304718308](https://item.taobao.com/item.htm?id=731987138778&skuId=6112304718308) and a 2.4 GHz antenna with 50 Ω microcoax. Check the [module photos](https://img.alicdn.com/imgextra/i2/378910622/O1CN013qi5hD1GSvDWklLUA_!!378910622.png), [dimensions and contact positions](https://img.alicdn.com/imgextra/i1/378910622/O1CN01MRDtwJ1GSvDUjq2zO_!!378910622.png) and [antenna notes](https://img.alicdn.com/imgextra/i3/378910622/O1CN012ae8Bx1GSvDZvIKDl_!!378910622.png) against the sample. The project assigns pad numbers locally. The seller omits dimension callouts for the RF contact centers, so their spacing is estimated from the drawing and photos. Print the [rear-view template](U11.pdf) at 100% on A4, verify the 20 mm square and check the sample before ordering boards.

Place U11 on B.Cu behind the microSD socket. With the rear facing you and USB-C at the top, the two coax contacts face the top edge. Use the following order from left to right in that view.

| Row | Contacts |
| --- | --- |
| Top | 6 ANT (coax center), 5 GND (shield) |
| Bottom | 1 VCC_3V3, 2 D− (U1 Y1), 3 D+ (U1 Y2), 4 GND |

Solder coax directly to the two extended lands. Keep exposed center conductor short and provide strain relief. Check antenna performance in the closed shell. No matching network is populated. The module uses BUCK4 directly and remains powered whenever VCC_3V3 is on. Leaving U11 out preserves offline operation.

## Before ordering

- KiCad 10.0.9 reports zero ERC and DRC errors, zero open connections and zero schematic parity issues. The previous U8 SYS and J5/J8 edge errors are resolved. Confirm J5 contact finish, milling, filled and capped vias in pads and the eight-layer stackup with the fabricator.
- The [DRC report](../hardware/jlcpcb/wifi-prototype/drc_report.json) has zero warnings with the KiCad 10.0.9 standard libraries installed. Install the matching KiCad libraries or set `KICAD10_FOOTPRINT_DIR` and `KICAD10_SYMBOL_DIR` to their directories before checking. The schematic has four ERC warnings. WIFI_ANT terminates at the hand-soldered coax land. U6 B6–B8 are tied to ground with DIR low and appear as bidirectional pins on the symbol.
- Use the updated [shell](../hardware/shell/) and placement CSV together. MIDI IN J7 moved 0.90 mm to PCB X = 40.90 mm. Check the opening against the physical jack. Confirm part numbers, paste, rotations and placement tolerances with the assembler.
- C19, C29, C51, C52, C60, C71, C83, C88, C90, C91, C92, C112 and C113 use a 0.10 mm courtyard margin beyond the pad envelope. Confirm this spacing with the assembler. The [dense footprint](../hardware/rr_card/rr.pretty/C_0603_1608Metric_Dense.kicad_mod) adapts KiCad Libraries' [C_0603_1608Metric](https://gitlab.com/kicad/libraries/kicad-footprints/-/blob/10.0.9/Capacitor_SMD.pretty/C_0603_1608Metric.kicad_mod) under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) with the KiCad library exception. Only the name, value field and courtyard changed. Copper, mask and paste are identical.
- Run `python3 tools/gen_jlcpcb.py` with KiCad Python to refill a temporary copy, check ERC, DRC, schematic parity and U11, and export. Regenerate the template with `python3 tools/wifi_template.py` (requires ReportLab). Never mix the parent directory's v0.9 files with this set.
- Both USB traces measure 39.098 mm in planar copper. D− uses five vias and D+ uses four. These traces are separated for part of the run. Verify 90 Ω differential impedance, skew including vias and USB high-speed operation on the actual stackup.
- Check the 13 × 12.3 × 1.55 mm module, coax and insulation against the shell and LiPo without compressing the cell. Verify rail margin and 3.3 V ±0.2 V at U11 during transmit bursts. Check microSD access, BT_D5 video and power stability after the routing changes.

## Linux

Build with `./arm/build-image.sh`. USB_HOST3 uses Linux usb_host1_ehci/ohci and usb2phy1_host. Linux 6.11 maps 0bda:0179 to rtl8xxxu. The module loads after the root filesystem is mounted so rtlwifi/rtl8188eufw.bin is available.

To enable automatic connection, create `/etc/rr-wifi.conf` on the Linux root partition, owned by root with mode 0600. Leave it absent to skip Wi-Fi startup. Example for Chile and WPA2 Personal, replacing both placeholders and using the actual country of operation.

```ini
ctrl_interface=/var/run/wpa_supplicant
country=CL
network={
    ssid="YOUR_SSID"
    psk="YOUR_PASSPHRASE"
}
```

Boot with the antenna attached. Check `dmesg | grep -Ei 'rtl8|firmware|usb'`, `iw dev wlan0 link`, `wpa_cli -i wlan0 status` and `ip addr show wlan0`. Confirm that DHCP assigns an address while the launcher remains usable.

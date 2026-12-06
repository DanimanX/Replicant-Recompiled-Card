# arm (RK3566 side)

Plan for the software on the card (nothing here is built or booted yet):
1. **Boot:** Rockchip DDR init blob + U-Boot (mainline supports RK3566) from microSD; PMIC registers for the RK817 rails set by the SPL.
2. **Kernel:** mainline Linux for RK356x; overlay `rr_card.dtso` enables I2S3, UART2, microSD and the VOP BT.1120 output.
3. **Launcher:** small SDL/GLES program: waits for the Pocket's UART commands (load game, input state), launches the recompiled game and routes its video to the BT.1120 port and audio to I2S3.
4. **Protocol (draft):** UART 1 Mbaud 8N1; frame = `0xA5, cmd, len, payload, crc8`; commands: HELLO, INPUT(state), LOAD(game id), STATUS.

Open items: BT.1120 output mode in the kernel (VOP2 driver support for the parallel port), DDR blob/timings for the CXMT CXDB4CBAM-MK-A / CXDB4ABAM-MK LPDDR4X, RK817 regulator tables for the draft power tree.

## Launcher protocol code (host-tested)
`launcher/rrproto.{h,c}` implements the draft UART frame (`0xA5, cmd, len, payload, crc8`, CRC-8 poly 0x07) with an encoder and a byte-wise parser; `launcher/test_rrproto.c` checks round-trip, CRC-error detection and resync on garbage. Build/run on any host: `cc -o t launcher/test_rrproto.c launcher/rrproto.c && ./t` (passes). The launcher itself (UART port open at 1 Mbaud, game start, input routing) and the matching `uart.v` command decoder on the Pocket side are not written yet.

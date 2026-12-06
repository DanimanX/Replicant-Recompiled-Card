# arm (RK3566 Minimal Linux Image & PortMaster-Style Launcher)

Minimal embedded Linux system and game launcher for the **Replicant Recompiled Card (RK3566 + 2 GB LPDDR4X + RK817)**.

## Components

1. **Minimal Launcher Menu & Pocket Bridge (`launcher/`):**
   - `rr-launcher`: Single zero-dependency C11 binary that:
     - Opens UART2 (`/dev/ttyS2` @ 1 Mbaud 8N1) speaking `rrproto` (`0xA5, cmd, len, payload, crc8`).
     - Exposes Analogue Pocket buttons & Dock analog sticks as a standard Linux **`/dev/uinput` virtual gamepad** (`"Analogue Pocket RR Controller"`).
     - Scans `/ports/*.sh` (PortMaster-compatible `.sh` scripts + optional `<slug>/port.json` or `# RR_TITLE:` / `# RR_GENRE:` / `# RR_DESC:` headers).
     - Renders a crisp **640×480 minimal retro game menu** directly to `/dev/fb0` (output via RK3566 VOP2 BT.1120 to the Analogue Pocket screen).
     - Launches selected `.sh` scripts with PortMaster environment variables (`RR_CARD=1`, `controlfolder`, `SDL_VIDEODRIVER=kmsdrm`, `SDL_AUDIODRIVER=alsa`, `SDL_GAMECONTROLLERCONFIG`), keeping the Pocket→`uinput` bridge active while the game runs.
     - Returns cleanly to the menu when the game exits, when **Select + Start** is held for 1.2s, or when **Return to RR Menu** is triggered from the Analogue Pocket openFPGA menu (`RR_RETURN_MENU`).
2. **Board Device Tree (`dts/rk3566-rr-card.dts`):**
   - Configures RK817 PMIC, 2 GB LPDDR4X, Mali-G52 GPU (Panfrost), `sdmmc0`, `uart2` (`UART2_M0`), `i2s3_2ch` (`I2S3_M1` 48 kHz master), VOP2 640×480@60Hz (25.2 MHz) BT.1120 output, and `CART_VALID` GPIO.
3. **Minimal Buildroot Image (`buildroot/` + `build-image.sh`):**
   - `BR2_EXTERNAL` tree (`rr_card_rk3566_defconfig`) targeting ARM64 Cortex-A55 with BusyBox init (fast boot), Linux 6.12 LTS, mainline U-Boot + ATF, Mesa3D Panfrost (GLES/EGL), SDL2 (KMSDRM), ALSA (`etc/asound.conf` routed to I2S3 48 kHz), and `rr-launcher` auto-started via `/etc/init.d/S99rr-launcher`.
   - `genimage.cfg` creates a 3-partition `sdcard.img`:
     - `RR_BOOT` (FAT32: `Image`, `rk3566-rr-card.dtb`, `extlinux.conf`)
     - `rootfs` (ext4 minimal Linux)
     - `RR_PORTS` (FAT32 mounted at `/ports` — plug the microSD into any PC to drop PortMaster-style `.sh` games!)

## Host Build & Unit Tests (`rr-launcher`)

```bash
make -C arm/launcher test
```

Render a 640×480 PPM preview of the menu on any Linux host:
```bash
./arm/launcher/rr-launcher --ports arm/ports --fb "" --dump-ppm /tmp/rr_menu_preview.ppm
```

## Building the Minimal Linux SD Card Image

Requires Docker:
```bash
./arm/build-image.sh
```
Output: `arm/output/images/sdcard.img`

## PortMaster-Style Game Layout (`/ports/` on `RR_PORTS` partition)

```text
/ports/
├── control.txt          # PortMaster compatibility shim
├── HelloRecomp.sh       # Executable launcher script
└── hellorecomp/
    ├── port.json        # Optional PortMaster metadata (title, desc, genre)
    └── game_arm64       # Your native ARM64 recompiled game binary
```

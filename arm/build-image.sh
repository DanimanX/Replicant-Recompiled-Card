#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="$SCRIPT_DIR/output"
DL_DIR="$SCRIPT_DIR/.dl"

mkdir -p "$OUT_DIR" "$DL_DIR"

echo "==> Building Docker builder image (Buildroot 2024.11 LTS)..."
docker build -t rr-card-builder "$SCRIPT_DIR"

TTY_FLAGS=""
[ -t 1 ] && TTY_FLAGS="-it"

echo "==> Building minimal RK3566 Linux image (sdcard.img)..."
docker run --rm $TTY_FLAGS \
    -v "$SCRIPT_DIR:/work/arm" \
    -v "$OUT_DIR:/work/out" \
    -v "$DL_DIR:/work/dl" \
    -e BR2_DL_DIR=/work/dl \
    -e FORCE_UNSAFE_CONFIGURE=1 \
    rr-card-builder \
    bash -lc '
        make O=/work/out BR2_EXTERNAL=/work/arm/buildroot rr_card_rk3566_defconfig
        make O=/work/out -j"$(nproc)"
    '

echo "==> Image ready: $OUT_DIR/images/sdcard.img"
echo "    Flash to microSD with: sudo dd if=$OUT_DIR/images/sdcard.img of=/dev/sdX bs=4M status=progress conv=fsync"

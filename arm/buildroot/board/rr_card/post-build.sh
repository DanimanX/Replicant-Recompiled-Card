#!/usr/bin/env bash
set -euo pipefail

BOARD_DIR="$(dirname "$0")"
EXTLINUX_DIR="${BINARIES_DIR}/extlinux"

mkdir -p "${EXTLINUX_DIR}"
cat > "${EXTLINUX_DIR}/extlinux.conf" <<'EOF'
default rr-card
timeout 1

label rr-card
    kernel /Image
    fdt /rk3566-rr-card.dtb
    append root=/dev/mmcblk0p2 rootwait rw quiet loglevel=3
EOF

# Stage sample PortMaster-style /ports contents for genimage
rm -rf "${BINARIES_DIR}/ports"
cp -r "${BOARD_DIR}/../../../ports" "${BINARIES_DIR}/ports"
mkdir -p "${TARGET_DIR}/ports"

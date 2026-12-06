#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FPGA_DIR="$SCRIPT_DIR/fpga"
DIST_CORE="$SCRIPT_DIR/dist/Cores/DanimanX.RRCard"

if ! command -v quartus_sh >/dev/null 2>&1; then
    echo "ERROR: quartus_sh not found in PATH." >&2
    exit 1
fi

echo "==> Building Replicant Recompiled Card openFPGA core with Quartus..."
cd "$FPGA_DIR"
quartus_sh --flow compile rr_pocket

RBF_IN="$FPGA_DIR/output_files/rr_pocket.rbf"
RBF_OUT="$DIST_CORE/bitstream.rbf_r"

if [[ ! -f "$RBF_IN" ]]; then
    echo "==> Converting SOF to RBF..."
    quartus_cpf -c -o bitstream_compression=off "$FPGA_DIR/output_files/rr_pocket.sof" "$RBF_IN"
fi

echo "==> Bit-reversing RBF -> $RBF_OUT (Analogue Pocket .rbf_r format)..."
python3 - "$RBF_IN" "$RBF_OUT" <<'PY'
import sys
src, dst = sys.argv[1], sys.argv[2]
lut = bytes(int(f"{b:08b}"[::-1], 2) for b in range(256))
with open(src, "rb") as f:
    data = f.read()
with open(dst, "wb") as f:
    f.write(data.translate(lut))
print(f"Wrote {len(data)} bytes to {dst}")
PY

echo "==> Done! openFPGA package ready in: $SCRIPT_DIR/dist/"

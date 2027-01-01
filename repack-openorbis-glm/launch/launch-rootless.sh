#!/bin/bash
# launch-rootless.sh — proven rootless QEMU launcher for OpenOrbis-OS v1.0.6.
# Baseline configuration used for every measurement in ../evidence/.
# Bottleneck-targeted variant: ../../repack-openorbis-lite/launch-lite.sh
set -euo pipefail

QEMU_ROOT="${QEMU_ROOT:-/tmp/qemuroot}"
ISO="${ISO:-/tmp/openorbis/OpenOrbis-OS-x86_64.iso}"
SMP="${SMP:-2}"
MEM_MB="${MEM_MB:-5400}"
EXPECT_SHA256="c1ad6f620af49934d76ec9ed30544aec2669efd31e4d57ae2480025e3ced8daa"

[ -r "$ISO" ] || { echo "ISO not found: $ISO (set ISO=...)"; exit 1; }
echo "[rootless] verifying ISO SHA-256 (source stays read-only via -cdrom)..."
echo "$EXPECT_SHA256  $ISO" | sha256sum -c - || { echo "[rootless] checksum MISMATCH — refusing to boot"; exit 1; }

mkdir -p /tmp/openorbis
export LD_LIBRARY_PATH="$QEMU_ROOT/root/usr/lib/x86_64-linux-gnu"
QEMU_BIN="$QEMU_ROOT/root/usr/bin/qemu-system-x86_64"

# Notes:
#  - -cdrom keeps the ISO read-only (verified via HMP: "ide1-cd0 ... (raw, read-only)")
#  - hostfwd is loopback-only: the openps4d control surface must not face a network
#  - monitor socket is required for sendkey + host-side screendump (zero guest CPU)
exec "$QEMU_BIN" \
  -accel tcg,thread=multi \
  -cpu max \
  -smp "$SMP" \
  -m "$MEM_MB" \
  -cdrom "$ISO" \
  -boot d \
  -vga std \
  -display none \
  -monitor unix:/tmp/openorbis/mon.sock,server,nowait \
  -serial unix:/tmp/openorbis/ser.sock,server,nowait \
  -L "$QEMU_ROOT/data" \
  -netdev user,id=n0,hostfwd=tcp:127.0.0.1:4040-:4040 \
  -device e1000,netdev=n0 \
  -usb -device usb-tablet \
  -name OpenOrbis-OS

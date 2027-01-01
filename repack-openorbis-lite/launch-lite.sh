#!/bin/bash
# launch-lite.sh — bottleneck-targeted launcher for OpenOrbis-OS v1.0.6 (rootless QEMU).
# Deltas vs the proven baseline (../repack-openorbis-glm/launch/launch-rootless.sh):
#   * -serial none      — serial proven silent in the quiet-splash live boot
#   * USB tablet off    — MOUSE=1 restores; shell is keyboard/remoteInput-driven
#   * SMP pinned to 2   — guest load 3.32-4.31 saturates 2 vCPU; more only adds thrash
#   * telemetry-off doctrine enforced by convention (MJPEG costs +22.7 CPU-PSI points)
# ISO stays read-only (-cdrom); hostfwd stays loopback-only (127.0.0.1:4040).
set -euo pipefail

QEMU_ROOT="${QEMU_ROOT:-/tmp/qemuroot}"
ISO="${ISO:-/tmp/openorbis/OpenOrbis-OS-x86_64.iso}"
SMP="${SMP:-2}"                # do not raise above host cores
MEM_MB="${MEM_MB:-5400}"
MOUSE="${MOUSE:-0}"
EXPECT_SHA256="c1ad6f620af49934d76ec9ed30544aec2669efd31e4d57ae2480025e3ced8daa"

[ -r "$ISO" ] || { echo "[lite] ISO not found: $ISO (set ISO=...)"; exit 1; }
echo "[lite] verifying ISO SHA-256 (read-only source)..."
echo "$EXPECT_SHA256  $ISO" | sha256sum -c - || { echo "[lite] checksum MISMATCH — refusing to boot"; exit 1; }

mkdir -p /tmp/openorbis
export LD_LIBRARY_PATH="$QEMU_ROOT/root/usr/lib/x86_64-linux-gnu"
QEMU_BIN="$QEMU_ROOT/root/usr/bin/qemu-system-x86_64"

ARGS=(
  -accel tcg,thread=multi
  -cpu max
  -smp "$SMP"
  -m "$MEM_MB"
  -cdrom "$ISO"
  -boot d
  -vga std
  -display none
  -monitor "unix:/tmp/openorbis/mon.sock,server,nowait"
  -serial none
  -L "$QEMU_ROOT/data"
  -netdev "user,id=n0,hostfwd=tcp:127.0.0.1:4040-:4040"
  -device "e1000,netdev=n0"
  -name "OpenOrbis-OS-lite"
)
if [ "$MOUSE" = "1" ]; then
  ARGS+=(-usb -device usb-tablet)
  echo "[lite] USB tablet enabled (MOUSE=1)"
fi

echo "[lite] launching: SMP=$SMP MEM=${MEM_MB}MB serial=none mouse=$MOUSE telemetry=off-by-doctrine"
exec "$QEMU_BIN" "${ARGS[@]}"

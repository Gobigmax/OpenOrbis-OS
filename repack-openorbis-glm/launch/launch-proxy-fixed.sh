#!/bin/bash
# launch-proxy-fixed.sh — boot OpenOrbis-OS v1.0.6 with the browser-proxy hotfix
# applied, via DIRECT KERNEL BOOT: original ISO untouched (read-only -cdrom) +
# hotfixed initrd built by ../patch/build-hotfix-initrd.sh.
#
# Status: MEASURED — this is the boot configuration the live fix verification
# ran on. The published recipe was additionally rebuilt from the pristine ISO
# and re-booted clean: hook self-verifies, daemon up, proxy fixed.
#
# Rollback: boot the ISO without -kernel/-initrd (launch-rootless.sh) = 100% stock.
set -euo pipefail

ISO="${ISO:-/tmp/openorbis/OpenOrbis-OS-x86_64.iso}"
BUILD="${BUILD:-/tmp/hotfix-build2}"     # output dir of build-hotfix-initrd.sh
QEMU="${QEMU:-/tmp/qemuroot/root/usr/bin/qemu-system-x86_64}"
QLIB="$(dirname "$QEMU")/../lib/x86_64-linux-gnu"
SOCK="${SOCK:-/tmp/openorbis/mon-fixed.sock}"
LOG="${LOG:-/tmp/prod-fixed.log}"

[ -x "$QEMU" ] || { echo "QEMU missing: $QEMU (see AGENT_BOOTSTRAP §1)"; exit 1; }
[ -f "$BUILD/openorbis-hotfix-initrd" ] || {
  echo "hotfix initrd missing — build it first:"
  echo "  bash patch/build-hotfix-initrd.sh $ISO $BUILD"
  exit 1; }

echo "c1ad6f620af49934d76ec9ed30544aec2669efd31e4d57ae2480025e3ced8daa  $ISO" | sha256sum -c -
rm -f "$SOCK" "$LOG" /tmp/openorbis/rp.token

export LD_LIBRARY_PATH="$QLIB"
exec "$QEMU" \
  -accel tcg,thread=multi -cpu max -smp 2 -m 5400 \
  -kernel "$BUILD/live/vmlinuz" \
  -initrd "$BUILD/openorbis-hotfix-initrd" \
  -append "boot=live components noprompt noeject console=ttyS0,115200 quiet loglevel=3" \
  -cdrom "$ISO" -boot d \
  -vga std -display none \
  -monitor unix:"$SOCK",server,nowait \
  -serial file:"$LOG" -L /tmp/qemuroot/data \
  -netdev user,id=n0,hostfwd=tcp:127.0.0.1:4040-:4040 \
  -device e1000,netdev=n0 \
  -name OpenOrbis-OS-proxy-fixed

# Boot markers to expect in $LOG (serial console):
#   openorbis-hotfix: hook started (rootmnt=/root)
#   openorbis-hotfix: entry patch VERIFIED (orig kept at openps4d.orig)
#   openorbis-hotfix: hook complete
# Watch them with:  grep hotfix "$LOG"
# NOTE: without the (unpublished, optional) wizard-complete profile tree this
# boot presents the normal setup wizard — drive it per AGENT_BOOTSTRAP §4-5.

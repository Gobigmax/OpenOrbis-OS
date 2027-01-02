#!/bin/bash
# build-hotfix-initrd.sh — build a browser-proxy-hotfixed initrd for
# OpenOrbis-OS v1.0.6 from the PRISTINE ISO. The ISO itself is never modified:
# the result is booted via direct kernel boot (-kernel/-initrd) with the
# original ISO still attached read-only as -cdrom. Fully reversible.
#
# Requires: bsdtar (libarchive-tools), cpio, gzip, python3, GNU find.
# Root NOT required — the repack runs under `unshare --map-root-user` so the
# archive records uid/gid 0 (a rootless repack records uid 1001 and the kernel
# panics with "Attempted to kill init! / exitcode=0x00000100" — found the hard way).
#
# Usage: bash build-hotfix-initrd.sh [ISO] [WORKDIR]
# Output: $WORKDIR/openorbis-hotfix-initrd (+ vmlinuz extracted alongside)
set -euo pipefail

ISO="${1:-OpenOrbis-OS-x86_64.iso}"
WORK="${2:-/tmp/hotfix-build}"
PATCH_DIR="$(cd "$(dirname "$0")" && pwd)"

# 0. checksum gate — refuse to build from anything but the verified v1.0.6 ISO
echo "c1ad6f620af49934d76ec9ed30544aec2669efd31e4d57ae2480025e3ced8daa  $ISO" | sha256sum -c -

mkdir -p "$WORK"; cd "$WORK"

# 1. extract the pristine kernel + initrd from the ISO's live/ tree
bsdtar -xf "$(cd "$(dirname "$ISO")" && pwd)/$(basename "$ISO")" live/vmlinuz live/initrd

# 2. split the initrd: Debian live = [early uncompressed cpio segment,
#    zero-padded to a 512-byte boundary] + [single gzipped main cpio archive].
#    Walk newc entries (align absolute offsets to 4) until TRAILER!!!, then
#    align to 512 — the gzipped main archive starts exactly there.
python3 - live/initrd <<'PY'
import sys
data = open(sys.argv[1], 'rb').read()
a4 = lambda x: (x + 3) & ~3
a512 = lambda x: (x + 511) & ~511
off, n = 0, 0
while data[off:off+6] == b'070701':
    h = data[off:off+110]
    ns, fs = int(h[94:102], 16), int(h[54:62], 16)
    name = data[off+110:off+110+ns-1].decode(errors='replace')
    pos = a4(off + 110 + ns)
    end = a4(pos + fs)
    n += 1
    if name == 'TRAILER!!!':
        off = a512(end)
        break
    off = end
assert data[off:off+2] == b'\x1f\x8b', f'no gzip magic at boundary {off}'
open('early.bin', 'wb').write(data[:off])
open('main.cpio.gz', 'wb').write(data[off:])
print(f'split ok: {n} early entries, boundary={off} (expected 36973568 for v1.0.6)')
PY

# 3. unpack the main archive
rm -rf main; mkdir main; cd main
gzip -dc ../main.cpio.gz | cpio -idm --quiet

# 4. install the hook + payload
#    Hook placement is scripts/init-bottom (UNCONDITIONAL pre-switch_root).
#    scripts/local-bottom NEVER runs on a successful live boot — its caller
#    gates it on local_top_used/local_premount_used, which live boots skip.
cp "$PATCH_DIR/99openorbis-hotfix" scripts/init-bottom/
chmod 755 scripts/init-bottom/99openorbis-hotfix
grep -q 99openorbis-hotfix scripts/init-bottom/ORDER || \
  printf '/scripts/init-bottom/99openorbis-hotfix "$@"\n' >> scripts/init-bottom/ORDER
mkdir -p hotfix
cp "$PATCH_DIR/openps4d-fixed" "$PATCH_DIR/sitecustomize-shim.py" hotfix/
# OPTIONAL (keep local, never publish): a wizard-complete shell profile at
#   hotfix/profile-tree/shell-profile — it contains per-boot pairing state.
#   Without it the boot presents the normal setup wizard.

# 5. repack the main archive AS ROOT (uid 0) — see header note
cd "$WORK/main"
unshare --map-root-user bash -c \
  'find . -print0 | cpio -0 -o -H newc --quiet | gzip -9 > ../main-new.cpio.gz'

# 6. concatenate: early segment + new main archive
cd "$WORK"
cat early.bin main-new.cpio.gz > openorbis-hotfix-initrd
echo "built: $WORK/openorbis-hotfix-initrd ($(stat -c%s openorbis-hotfix-initrd) bytes)"

# 7. boot it (see launch/launch-proxy-fixed.sh for the full invocation):
#    qemu-system-x86_64 -accel tcg,thread=multi -cpu max -smp 2 -m 5400 \
#      -kernel "$WORK/live/vmlinuz" -initrd "$WORK/openorbis-hotfix-initrd" \
#      -append "boot=live components noprompt noeject console=ttyS0,115200 quiet loglevel=3" \
#      -cdrom "$ISO" -boot d -vga std -display none …
# Rollback: boot the ISO without -kernel/-initrd (100% stock), or regenerate
# the initrd without step 4.

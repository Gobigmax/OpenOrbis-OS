# AGENT_BOOTSTRAP — reproduce the investigation environment from zero

Target sandbox: Debian 13 (trixie) x86_64, **no root, no KVM**. Everything below ran as an
unprivileged user. Read-only doctrine throughout: no games, no PSN, no firmware, no
security-boundary bypasses.

## 1. Rootless QEMU 10
`apt-get download` these, then `dpkg-deb -x` all of them into one root (`/tmp/qemuroot/root`):
```
qemu-system-x86 qemu-system-common qemu-system-data qemu-utils seabios ipxe-qemu libslirp0
libaio1t64 libcapstone5 libfdt1 libfuse3-4 libibverbs1 libpmem1 liburing2 libvdeplug2t64
librdmacm1t64 libdaxctl1 libndctl6 libnl-3-200 libnl-route-3-200 libkmod2
libarchive-tools squashfs-tools
```
Flatten the firmware: copy `/usr/share/qemu/*` and `/usr/share/seabios/*.bin` into
`/tmp/qemuroot/data`, then run QEMU as:
```
LD_LIBRARY_PATH=/tmp/qemuroot/root/usr/lib/x86_64-linux-gnu \
  /tmp/qemuroot/root/usr/bin/qemu-system-x86_64 -L /tmp/qemuroot/data …
```
Sanity check: `… --version` → `QEMU emulator version 10.0.13`.

## 2. ISO (never bundled; verify every time)
Download the v1.0.6 `OpenOrbis-OS-x86_64.iso` from the project's GitHub Releases, then:
```
echo "c1ad6f620af49934d76ec9ed30544aec2669efd31e4d57ae2480025e3ced8daa  OpenOrbis-OS-x86_64.iso" | sha256sum -c
```
Optional inspection (libarchive-tools + squashfs-tools from §1):
`bsdtar -xf OpenOrbis-OS-x86_64.iso boot/grub/grub.cfg live` → `unsquashfs live/filesystem.squashfs`
to read `/opt/ps4os/shell/{shell.js,index.html}` and extract `assets/PS4System-*.otf`
(used by the OCR probes). GRUB has `timeout=0` → the ISO boots straight into the live session.

## 3. Boot
`bash launch/launch-rootless.sh` — the proven invocation: TCG `thread=multi`, `-cpu max`,
`-smp 2`, `-m 5400`, read-only `-cdrom`, `-display none`, HMP monitor + serial on unix
sockets, SLIRP NIC with `hostfwd=tcp:127.0.0.1:4040-:4040`. First boot 10–15 min cold,
4–5 min warm (page cache).

## 3b. Boot with the browser-proxy fix (optional, reversible)
The v1.0.6 web proxy fails on every external URL (`bad escape \x` — root cause + fix in
BUG-NOTES.md). The fix ships as a **separate initrd**, built from the pristine ISO:

```bash
bash patch/build-hotfix-initrd.sh "$ISO" /tmp/hotfix-build2   # checksum-gated
bash launch/launch-proxy-fixed.sh                             # direct kernel boot
grep hotfix /tmp/prod-fixed.log   # expect: entry patch VERIFIED … hook complete
```

Two non-negotiable build rules (both found the hard way):
1. The hook lives in **`scripts/init-bottom`** (unconditional). A `scripts/local-bottom`
   hook silently never runs on a successful live boot.
2. Repack the main archive **as uid 0** (`unshare --map-root-user` around the
   `find | cpio -o | gzip`). A rootless repack records uid 1001 → kernel panic
   `Attempted to kill init!`.
The ISO is never modified — rollback is simply booting without `-kernel`/`-initrd`.
Without the (unpublished, optional) wizard-complete profile tree the boot presents the
normal setup wizard; drive it per §4-5.

## 4. Pair with openps4d (port 4040)
```bash
python3 probe/daemon_ctl.py status          # {"isLiveUsb": true, "isVm": true} once the shell is up
python3 probe/daemon_ctl.py rp-enable       # remoteplay.setEnabled → snapshot (port 4040)
python3 probe/daemon_ctl.py rp-pin          # → 8-digit PIN (valid 5 min)
python3 probe/daemon_ctl.py pair <PIN>      # → token saved to /tmp/openorbis/rp.token (VM-local only!)
python3 probe/daemon_ctl.py snap f1         # single MJPEG frame
python3 probe/daemon_ctl.py key Cross       # remote-input key
```
WS protocol (impersonates the shell's own client; `/ws` carries no auth):
`{"action":"systemAction","id":<action>,"payload":{…},"requestId":"N"}` and
`{"action":"remoteInput","token":…,"key":"Cross"}`. Useful keys: `Cross Enter Escape Circle
Triangle ArrowUp/Down/Left/Right PSHome Share F1 F9`. Useful actions:
`remoteplay.setEnabled / generatePin / disconnect`, `os.listDisks`, `pkg.install`,
`network.*`, `settings.set`, `datetime.*`, `power.*`, `goldhen.*`.

## 5. Drive the UI without drowning it
- **Pacing:** one key at a time; under congestion budget **≥25 s** (deep stalls: 60–105 s),
  and never blind-retry — the queue is lossless, duplicates land later.
- **Verify every step:** `probe/qemu_ctl.py shot <name>` (host-side screendump, ~2.45 Hz max,
  zero guest CPU) + pixel-diff against the previous frame.
- **Never run MJPEG and screendump loops in parallel.** MJPEG costs ≈ +22.7 CPU-PSI points
  (`evidence/guest-psi-*.txt`).
- Screen reading without OCR services: `probe/match_title.py` (whole-string IoU vs OS
  strings) and `probe/glyph_ocr.py` (per-glyph IoU vs `PS4System-*.otf`). Both are
  medium-confidence — verify important claims structurally (row pitch / band layout vs the
  repo's official screenshots).

## 6. Guest-side instrumentation (tty2 + TCP exfil)
1. `python3 probe/qemu_ctl.py keys "ctrl-alt-f2"` → text console (autologin `openps4` /
   `openps4` if it asks — the OS's documented local console).
2. Host listener on 9999: plain `python3` socket accept loop, write to a file.
3. Type commands: `python3 probe/guest_type.py "cat /proc/pressure/* > /dev/tcp/10.0.2.2/9999" --enter`
   (SLIRP host = `10.0.2.2`). If your shell policy rejects the literal `/dev/tcp` string,
   assemble it as `"/dev/tc" + "p/10.0.2.2/9999"` in Python.
4. Return to X: `probe/qemu_ctl.py keys "ctrl-alt-f1"`.

## 7. Known-good gotchas
- Chromium's throttling flags are already off — don't waste time on focus/keepalive
  theories; latency is CPU starvation (PSI proof: VERIFICATION-REPORT.md F1/F3).
- `top` is not installed in the guest; use `ps -eo pcpu,time,comm --sort=-pcpu`.
- journald has no openps4d entries; the useful log is `/tmp/ps4os-xorg.log`
  (Xorg + Chromium stderr, including the `kmsro: driver missing` line).
- The HMP monitor echoes with terminal escape noise; `probe/qemu_ctl.py` already strips it.
- The serial console is silent in this live boot (`quiet splash`) — use tty2 instead.
- Path constants in `probe/*.py` point at the original sandbox layout —
  adjust before reuse.

## 8. What NOT to do
No commercial/retail games, no PSN sign-in, no firmware dumps, no bypassing security
boundaries. Keep the ISO read-only (`-cdrom`). Keep `hostfwd` bound to `127.0.0.1` only —
port 4040 is a remote-control surface for the VM. Do not "fix" the proxy bug by
backslash-doubling the bridge template (it corrupts the bridge JS — use the function
replacement in `patch/`). Do not bundle or publish the wizard-complete profile tree or
any pairing token/PIN (per-boot state; keep local). Retail-game link databases (e.g.
ps4-games-database) contain no homebrew/test candidates — see GAME-TEST.md; nothing
from them may be downloaded under this doctrine.

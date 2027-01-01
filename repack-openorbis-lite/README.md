# repack-openorbis-lite — bottleneck-targeted launcher for OpenOrbis-OS v1.0.6 (rootless QEMU)

Built directly on the **measured** bottlenecks from the GLM investigation
(see `../repack-openorbis-glm/VERIFICATION-REPORT.md`): SwiftShader CPU starvation on the
`1234:1111` std-VGA (no `kmsro`), CPU PSI 65.15 vs 42.48 (MJPEG A/B), lossless input queue
with p50 ≈ 25.6 s under congestion — while `openps4d` stays healthy (4.9 % CPU) and
Chromium's background-throttling flags are already off.

## What the lite wrapper changes (and why)
| Knob | Lite default | Rationale (measured) |
|---|---|---|
| ISO | SHA-256 verified, read-only `-cdrom` | source integrity; QEMU opens cdrom read-only (HMP: `raw, read-only`) |
| `-smp` | **2** — do not raise | guest load runs 3.32–4.31 on 2 vCPUs; more TCG threads than host cores only adds run-queue thrashing |
| Serial | **`-serial none`** | proven silent under `quiet splash` live boot; one less device + fd + IRQ |
| USB tablet | **off** (`MOUSE=1` restores) | pointer device produced shell pointer-lock episodes; the UI is keyboard/remoteInput-driven |
| Telemetry | **off by doctrine** | MJPEG costs ≈ +22.7 CPU-PSI points (65.15 → 42.48); enable only while actively viewing, one loop max |
| Monitor | unix socket (kept) | required for `sendkey`/`screendump` — host-side, zero guest cost |
| Display | `-display none` + on-demand screendump | no host GL loop; capture budget ≤ ~2.45 Hz |

## What lite deliberately does NOT change
- `-vga std` stays: `virtio-vga` is untested and the guest lacks the KMS driver either way
  (`kmsro: driver missing`).
- `-cpu max` stays (proven); `-cpu SandyBridge` is an untested TCG-overhead knob — measure
  before adopting.
- Machine type default (`pc`); `-m 5400` — guest RAM was never the bottleneck
  (2.9 GB free, swap 0 used, `full` PSI 0).

## Renderer & telemetry relief (reversible rules)
1. **One capture loop, never parallel** MJPEG + screendump — measured: MJPEG is the
   expensive path (+22.7 PSI); screendump is host-side and free.
2. MJPEG only on demand: `probe/daemon_ctl.py snap <name>` for single frames; avoid a
   continuous `/api/remote-play/stream` unless actively watching (1.05 fps nominal,
   0.53 fps congested).
3. Screendump polling budget ≤ ~2.5 Hz (the natural HMP screendump cadence).
4. Everything here is reversible — no guest files or settings are modified.

## Input & bridge stability
- **Pacing:** send one key, then wait for the screendump to settle (≥25 s budget under
  congestion; deep stalls 60–105 s). The queue is **lossless and ordered** — blind retries
  produce duplicate inputs minutes later.
- **Dedup:** none exists shell-side (only an `evdev`-source 1500 ms window); dedup is your
  responsibility: never send the same key twice without an intervening verified frame change.
- **openps4d stability:** measured 4.9 % CPU / 50 MB RSS / HTTP 22–46 ms under worst-case
  congestion — no keepalive or restart logic needed. Chromium's
  `--disable-background-timer-throttling --disable-renderer-backgrounding
  --disable-backgrounding-occluded-windows` are already in the shell's launch line, so
  window-focus hacks are unnecessary.

## Quick start
```bash
bash launch-lite.sh                                        # SMP=2, serial off, USB off, telemetry off
python3 ../repack-openorbis-glm/probe/daemon_ctl.py status # health check
```

## Before/after numbers
See **[BENCHMARKS.md](BENCHMARKS.md)** — every figure cites its raw evidence path.

## Secret hygiene
Regex scan across all staged/committed files: **count = 0**. `/tmp/openorbis/rp.token`
stays VM-local only and is never staged or committed.

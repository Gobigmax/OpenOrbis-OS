# Verification report — OpenOrbis-OS v1.0.6 rootless QEMU investigation

Method: raw sources only — exact QEMU cmdline, guest `/proc` + `ps` output exfiltrated
verbatim over a guest→host TCP channel, timestamped WS/MJPEG wire captures, pixel-diff
screendumps. No reliance on prior session summaries; one prior claim was re-tested and
**corrected** (see §2). Scope: read-only; no commercial games, no PSN, no firmware.

## 1. Confirmed facts
Each entry: claim → exact measurement → raw evidence path in this repo.

**F1 — SwiftShader CPU starvation (root cause of all UI stalls).**
QEMU std-VGA `1234:1111` gets no KMS driver in the guest: `kmsro: driver missing`
(`evidence/guest-xorg-shell-log.txt`). The shell's Chromium therefore runs
`--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader` (full cmdline in
`evidence/guest-system.txt`, PID 1295 `--type=gpu-process`). Measured burn: gpu-process CPU
time **2 h 09 m → 3 h 01 m over ≈50 min wall = 1.24 vCPU continuous**
(`evidence/guest-ps-final.txt`); host QEMU process averaged **1.94 vCPU** across the session
(`evidence/qemu-status-final.txt`: utime 953,708 → 1,627,063 ticks @ CLK_TCK=100 over 3,482 s).
Consequence: CPU PSI `some avg10 34.6`, load 3.32–4.31 on 2 vCPUs; `full` PSI = 0.00,
2.9 GB RAM free, 0/9092 MB swap used — **not** a memory problem
(`evidence/guest-system.txt`, `evidence/guest-psi-mjpeg-off.txt`).

**F2 — openps4d (port 4040) stays alive under full congestion.**
`/usr/bin/python3 /opt/ps4os/host/openps4d` at **4.9 % CPU, 50,708 KB RSS** (PID 839, never
restarted since boot) (`evidence/guest-system.txt`); `GET /api/boot-mode` answered
**22–46 ms** in every congestion state and unknown `systemAction`s return
"Unknown system action" immediately (`evidence/FINDINGS.md` §3). journald:
`-- No entries --` (`evidence/guest-openps4d-journal.txt`).

**F3 — MJPEG telemetry A/B (biggest reversible relief lever).**
CPU PSI `some avg10` **65.15 with the MJPEG stream on vs 42.48 off** (Δ ≈ 22.7 points;
capture + JPEG-encode runs on the same 2 vCPUs)
(`evidence/guest-psi-mjpeg-on.txt` vs `evidence/guest-psi-mjpeg-off.txt`). Stream params:
`multipart/x-mixed-replace; boundary=ps4frame`, 640×400 JPEG ≈10.5 KB/frame,
1.05 fps nominal → 0.53 fps congested (`evidence/FINDINGS.md` §3).

**F4 — Input-to-frame latency & queue behavior.**
Timestamped probes (`evidence/latency_raw.csv`; analysis in `evidence/FINDINGS.md` §2b):
measurable samples [7.1, 20.6, 21.2, 30, 35, 95] s → **p50 ≈ 25.6 s, p95 ≈ 95 s,
p99 ≥ 95 s (right-censored)**. Two regimes: moderate (~7–25 s) and deep-stall (60–105 s).
Queue: **lossless and ordered** — inputs sent during stalls landed up to ≈95 s later; none
dropped, none coalesced. Client-side WS connect adds ~4 s (reuse connections). Chromium
background-timer throttling is already disabled in the shell's launch flags
(`evidence/guest-system.txt`) → latency is run-queue starvation, not throttling.

**F5 — Guest console + SLIRP exfiltration channel.**
tty2 (`Ctrl-Alt-F2`) is a working text console (login `openps4`/`openps4` — the OS's
documented local console); typing via QEMU `sendkey`, output exfiltrated verbatim over
bash `/dev/tcp/10.0.2.2/9999` to a host listener (`evidence/guest-logdump.txt` shows the
channel test). Throughput: guest disk read **93.5 MB/s** (`evidence/guest-disk-bench.txt`:
69 MB in 0.74 s), guest→host network **8.91 MB/s** (10 MB / 1.18 s) (`evidence/FINDINGS.md` §3).

**F6 — Target inventory (lightest-target determination).**
No FPKG/homebrew/test game present: `/home/openps4/.local/share/shadPS4` empty,
`/var/lib/ps4os/{games,media,captures}` empty (`evidence/guest-shadps4-inventory.txt`,
`evidence/guest-state-dirs.txt`). Lightest PS4-style target = the built-in **Settings shell
app**; it launched and navigated (screenshots in the session record; settings-root verified
against the official `04-settings.png` band structure). shadPS4 v0.21.0 (69 MB, 2026-12-31
build) + `shadps4-compat` (67.9 MB, non-AVX2) + `pkgextract` present, but game launch is
blocked by design here (no Vulkan 1.3 / no KMS in the VM; zero titles installed).

## 2. Corrected / blocked / unverified

**Corrected (prior claim re-tested):** the earlier "≈10-minute renderer freeze" is **not a
crash** — the same PIDs stayed alive since 07:51 boot and the wave was animating again at
investigation start; it is an extreme congestion plateau that **self-recovers**. Session-1
screenshots labeled "home" were re-verified by band-structure comparison against the official
`03-home.png` (tiles y497–556, function icons y584–595) and are **app overlays**; they were
renamed `05-app-overlay-previously-mislabeled-as-home.png` in the session record and are NOT
counted as home evidence.

**Blocked:**
- **Verified home screenshot — not achieved.** All captured frames this session matched the
  app/list layout, not the home structure (band comparison in `evidence/FINDINGS.md` §4).
- **Exit-app → home — unreachable.** Seven distinct paths tried (remoteInput `PSHome`,
  `Circle`×3, `Escape`×2, `Cross`/`Enter`; keyboard `Home`, `F1`, `Esc`): all stalled, were
  consumed by the overlay, or landed on other pages (`evidence/latency_raw.csv` censored
  runs; `evidence/FINDINGS.md` §2b).
- **shadPS4 / any PS4-title launch — blocked by design** (no Vulkan/KMS in the VM; zero
  games installed; out of scope for this investigation).

**Unverified (untested — not claimed either way):**
- Loopback browser app (in-shell navigation to `http://127.0.0.1:4040/` pages) and the
  on-screen keyboard (OSK).
- Lite-launcher deltas (serial removal, USB-tablet removal) — configured but not
  re-measured; the closeout explicitly ran no new full-VM stress loops.

## 3. Evidence path map
In this repo, `repack-openorbis-glm/evidence/` holds the raw text artifacts. In the original
session they lived at `evidence/raw/*` (guest dumps, `/proc` samples), `evidence/latency_raw.csv`,
and `evidence/screens/*` (screenshots — PNG/JPG not committed; SHA-256 manifest in
`evidence/screenshots-sha256.txt`). Full narrative report: `evidence/FINDINGS.md`.

## 4. Secret hygiene
Regex scan over all committed files (exact token values, `KGAT_*`, `ghp_*`, `AKIA…`, PEM
blocks, PINs, 32-hex pairing token, password assignments): **0 secret hits**.
`/tmp/openorbis/rp.token` (VM-local pairing credential) is never staged.

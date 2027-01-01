# OpenOrbis-OS v1.0.6 — Read-Only Investigation Report
**Date:** 2027-01-01 · **ISO:** OpenOrbis-OS-x86_64.iso · **SHA-256:** `c1ad6f620af49934d76ec9ed30544aec2669efd31e4d57ae2480025e3ced8daa` (verified at download, session 1)
**Method:** raw sources only — exact QEMU cmdline, /proc samples, guest console command output exfiltrated verbatim over a guest→host TCP channel, timestamped WS/MJPEG wire captures, pixel-diff screendumps. No reliance on prior summaries.

---

## 1. Lightest PS4-style target test

**(a) Target selection.** No FPKG/homebrew/test game exists: `/home/openps4/.local/share/shadPS4` and `/var/lib/ps4os/games` are empty (`evidence/raw/guest-shadps4-inventory.txt`, `guest-state-dirs.txt`). Lightest available target = the **built-in Settings shell app** (pure HTML shell UI + openps4d IPC), launched from the home function row. shadPS4 v0.21.0 + shadps4-compat (non-AVX2) + pkgextract confirmed present but unlaunchable (no Vulkan 1.3 ICD, no KMS: `kmsro: driver missing`).

**(b) Launch/IPC result.** App opened and navigated (screens 01–03): a Wi-Fi subpage, then the Settings root, then a single-row page (likely user selection). All shell↔daemon IPC paths stayed functional: `GET /api/boot-mode` = 22–46 ms at every congestion state; `systemAction` round-trips instantaneous (unknown-action replies return immediately); `openps4d` journal silent (no errors — `guest-openps4d-journal.txt`); renderer/Xorg log unchanged, no crash entries (`guest-xorg-shell-log.txt`).

**(c) Did the ~10-min freeze occur?** No permanent freeze. The session-1 "freeze" was an **extreme congestion plateau that self-recovered**: at investigation start the wave was animating again (1482 bright-diff points/10 s) with the same process PIDs (gpu-process 1295, daemon 839 — never restarted since 07:51 boot). Stalls recurred as multi-second event-loop pauses; worst observed input→frame ≈ 95 s (queued, not dropped). Renderer CPU burn measured across the session: gpu-process CPU time 2 h 09 m → 3 h 01 m over ~50 min wall = **1.24 vCPU continuously** (`guest-ps-final.txt`).

## 2. Root-cause bottleneck

**(a) Mechanism (proven).** QEMU std VGA `1234:1111` has **no KMS driver** in the guest (`kmsro: driver missing`, Xorg log) → Chromium GPU process falls back to **SwiftShader software GL** (`--use-angle=swiftshader --enable-unsafe-swiftshader`, visible in `ps` output) → the WebGL wave is rasterized on CPU at 1.24 vCPU. On a 2-vCPU TCG guest this saturates the run queue: **CPU PSI some avg10 = 34.6 → 65.2 (MJPEG on), load 3.3–4.3**, while `full` PSI = 0 and memory is untouched (2.9 GB free, 9 GB zram swap 0 used). The shell's Chromium already launches with `--disable-background-timer-throttling --disable-renderer-backgrounding --disable-backgrounding-occluded-windows` — **timer throttling is OFF**, so the 25–95 s input latency is pure run-queue starvation, not focus throttling. `openps4d` stays healthy (4.9 % CPU, 50 MB RSS) throughout — the stall is entirely in the renderer/GPU-process.

**(b) Input-to-frame latency (p50/p95/p99).** From timestamped probes (`evidence/latency_raw.csv`, per-poll diffs):
| Sample | Input/path | Latency |
|---|---|---|
| 1 | ArrowRight / WS (moderate state, MJPEG wire timing) | ≈ 7.1 s |
| 2 | Circle / WS | 25.19 s (incl. 4.0 s client connect overhead) |
| 3 | Circle / WS | 24.64 s (incl. 4.0 s overhead) |
| 4 | Circle / WS (deep stall) | >35 s at timeout; landed ≤105 s (obs. 95 s) |
| 5 | Escape / keyboard | ≤30 s |
| 6 | Enter / keyboard | ≤35 s |
| censored | PSHome / WS | >181 s, no visible effect |
| censored | Home key / keyboard | >100 s, no visible effect |
| censored | F1 / keyboard | >40 s, no visible effect |

Measurable samples sorted [7.1, 20.6, 21.2, 30, 35, 95]: **p50 ≈ 25.6 s, p95 ≈ 95 s, p99 ≥ 95 s (censored)**. Two regimes: moderate (~7–25 s) and deep-stall (60–105 s). Queue behavior: **no drops, no coalescing** — inputs sent during stalls landed minutes later in order.

**(c) Secrets / unintended state audit.** Kaggle token `KGAT_…`: **0 occurrences** in workspace, scripts, /tmp. Remote-Play pairing token: only at `/tmp/openorbis/rp.token` (ephemeral, VM-local; absent from all evidence/deliverables). PINs: 0 in evidence. Guest mutations: only intended session-1 usage (setup complete, profile "Player 1", Remote Play enabled + 1 paired device). This session added none (all guest operations read-only; console commands only read /proc, ps, ls, dd-from-file). **Secret-hygiene count = 0.**

## 3. Capability & stress audit

**Daemon & protocol (openps4d, 0.0.0.0:4040).** Routes: `/api/boot-mode`, `/api/remote-play/pair`, `/api/remote-play/stream` (MJPEG `multipart/x-mixed-replace; boundary=ps4frame`, **640×400 JPEG ≈10.5 KB/frame, 1.05 fps nominal, 0.53 fps in deep congestion**; identical frames re-pushed in runs of 6–7), `/api/upload`, `/api/browser-proxy`, `/api/p2p/*`. WS `/ws`: `systemAction` (requestId-correlated), `remoteInput` (token-gated, no focus gate in shell), `gameRequest`, `overlayShape`. systemActions incl. `remoteplay.setEnabled/generatePin/disconnect`, `os.installToDisk/listDisks`, `pkg.install`, `network.*`, `settings.set`, `datetime.*`, `power.*`, `goldhen.*`. Reconnect: shell retries WS every 1 s; remote-play client every 2 s; pairing tokens persist across sessions (PIN valid 5 min). Input queue: unbounded/lossless under observed load. No snapshot/state-read API exists (probed: `settings.get`/`os.snapshot`/`shell.state` → "Unknown system action").

**Inventory.** Disk: overlay 2.6 GB, 7 % used. RAM: 5195 MB total, ~2.9 GB free, swap 0. CPU: 2 vCPU, host QEMU utime delta = **1.94 vCPU average over the investigation** (`qemu-status-final.txt`). Binaries: shadPS4 v0.21.0 (`shadps4` 69 MB, built Dec 31) + `shadps4-compat` (67.9 MB, non-AAVX2) + `pkgextract`. Key scripts present under `/opt/ps4os/host/` (compiled .so modules: openps4d, linux_system, pkg_manager, social_and_store, goldhen_manager) — inspected via strings only, unmodified.

**Freeze root-cause capture.** PSI A/B (`guest-psi-mjpeg-on/off.txt`): **MJPEG ON avg10=65.15 vs OFF avg10=42.48** → each telemetry stream adds ≈23 PSI points (capture+JPEG-encode on CPU). Reversible relief demonstrated: telemetry-off is the single biggest non-invasive lever; screendump polling (host-side) does not add guest PSI.

**Throughput.** Disk read: **93.5 MB/s** (69 MB in 0.74 s). Network guest→host (SLIRP): **8.91 MB/s** (10 MB / 1.18 s). Neither is a bottleneck for the 10.5 KB/frame stream.

### Failure & ceiling matrix
| Capability | Status | Bottleneck | Artifact |
|---|---|---|---|
| Live boot (TCG, ISO read-only) | Works | 5–15 min boot | `qemu-cmdline.txt` |
| Setup wizard → complete | Works (session 1) | 25 s-class input latency | session-1 record |
| Settings app launch/navigate | **Degraded** (25–95 s/input) | CPU starvation | screens 01–03 |
| Exit app → home screen | **Blocked** (7 key paths tried) | input congestion + overlay key consumption | `latency_raw.csv`, screens |
| Verified home screenshot | **Blocked** (never reached; session-1 "home" frames re-verified as app overlays) | same | band comparison vs official `03-home.png` |
| shadPS4 / FPKG game | **Blocked** | no Vulkan/KMS; zero games installed | `guest-shadps4-inventory.txt` |
| openps4d (4040) + WS IPC | Works | — | boot-mode probes, sysact replies |
| Remote Play MJPEG | Degraded (0.5–1 fps) | capture+encode CPU | PSI A/B, wire timeline |
| remoteInput | Degraded (lossless, 25–95 s) | shell event-loop stalls | `latency_raw.csv` |
| Disk / network / memory | Works | — | bench files |
| Renderer stability | Degraded (stalls self-recover; no crash) | SwiftShader @1.24 vCPU | `guest-ps-final.txt` |

## 4. Screenshot evidence & verification
All screens captured this session, each verified against its label before delivery (sha256 in `screenshots-sha256.txt`):
- `01-settings-subpage-wifi.png` — Settings subpage; partial OCR "??e Wi-Fi", row-width matches "Set Manually"/"Time Zone" (medium confidence)
- `02-settings-root-verified.png` — **verified** vs official `04-settings.png`: identical title/divider/row-pitch bands (high confidence)
- `03-single-row-page.png` — one-row page (likely user selection); structural verification only (low confidence, labeled as such)
- `04-guest-console-process-evidence.png` — guest tty2 console showing process table (raw OCR-verified: Xorg/chromium rows)
- `05-settings-root-final-state.png` — end-state = still Settings root (band-identical to 02)
- `06-remote-play-frame-at-start.jpg` — daemon MJPEG frame proving stream alive after session-1 "freeze"

**Security note (1 line):** No tokens or secrets were written to any disk artifact or log — verification grep count = 0.

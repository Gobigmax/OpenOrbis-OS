# BENCHMARKS — before / after, every cell cited

Two measurement campaigns are cited and kept strictly separate:
- **Prior committed** (2027-01-01, settled ~2 h session, settings screens) — raw files in
  the glm evidence pack (on the fork and in `openorbis-closeout-repacks.zip`).
- **Fresh** (2027-01-02, this bundle, live boot, installer screen + tty2 channel) — raw
  files in `evidence/`.
Where a cell was not (re-)measured it says so. No extrapolated or "×100" numbers.

## 1. Telemetry: MJPEG stream OFF vs ON (CPU-PSI, guest, `/proc/pressure/cpu`)
| State | Prior committed (settled) | Fresh 2027-01-02 (early-saturation phase) | Fresh settled A/B (2027-01-02, same boot, settled ≥8 min later) |
|---|---|---|---|
| OFF | some avg10 = **42.48** (`guest-psi-mjpeg-off.txt`) | **36.70** after stream-off + 40 s settle (`psi-exfil-mjpeg-ab.txt`) | **36.69** (settled baseline, stream off since the early-phase test) |
| ON | some avg10 = **65.15** (`guest-psi-mjpeg-on.txt`) | **64.38** mid-stream (`psi-exfil-mjpeg-ab.txt`) | **63.87** (one stream client, 90 s window) |
| Δ (ON − OFF) | **+22.7 PSI points** (clean A/B) | not measurable at the ceiling — see note | **+27.2 PSI points** (clean A/B; recovery read 46.20 ~90 s after off) |
| full PSI | 0.00 in all states | 0.00 in all states | 0.00 in all states |
| Load avg (2 vCPU) | 3.32–4.31 | (not re-read this boot) | (not re-read this boot) |

**Fresh-boot note (honest reading):** this boot's early phase (≈6 min after UI) was
already saturated — baseline *before* the stream read avg10 = 67.01, so the stream could
not add on top (capture/encode work *displaces* other work at the ceiling). After
stream-off + 40 s, avg10 fell to 36.7. Once the boot **settled** (~8 min later), the A/B
became clean: baseline 36.69 → one stream client on → **63.87** (+27.2) → off → 46.20
and falling. Two independent clean A/Bs (prior +22.7, fresh +27.2) now agree:
**keep the MJPEG stream off unless actively watching; it either costs ~23–27 PSI points
(settled) or prolongs the saturated ceiling (boot phase).**

## 2. Host-side QEMU CPU (cross-check, `/proc/<pid>/stat`, 100 ticks/s)
| Window (fresh boot) | Interval | utime Δ | vCPU |
|---|---:|---:|---:|
| baseline → mid-stream | 89 s | 16,823 ticks | **1.89** |
| mid-stream → recovery | 95 s | 17,695 ticks | **1.86** |
| recovery → final (stream fully off) | 44 s | 8,131 ticks | **1.84** |

The guest pins both host threads (~1.85–1.9 vCPU) in *every* window — corroborating the
saturation-ceiling reading above. Prior committed session average: 1.94 vCPU
(`qemu-status-final.txt`). Raw: `evidence/qemu-host-cpu-samples.txt`.

## 3. MJPEG stream throughput
- Fresh: **116 frames / 100 s = 1.16 fps** at PSI ≈ 64 (`evidence/mjpeg-fps.txt`) — the
  capture pipeline holds nominal rate even under congestion.
- Prior committed: 640×400 ≈10.5 KB/frame; 1.05 fps nominal → 0.53 fps in deep
  congestion; identical frames re-pushed in runs of 6–7 (glm `FINDINGS.md` §3).

## 4. Input driving: fixed sleeps vs frame-delta pacing
| Approach | Behavior | Measured |
|---|---|---|
| **Before:** fixed 26–45 s blind sleeps (this is how the home screen was reached on 2027-01-01) | reliable, but unsafe under deep stalls (keys can land mid-transition) and slow when the frame settles early | whole home-drive completed with zero mis-lands; per-key cost = the fixed sleep |
| **After:** `paced` command in patched `probe/daemon_ctl.py` — HMP screendump polling at ~12 s cadence, settle = 2 consecutive low-delta polls, min window 24 s | adapts to the actual frame; **never** declares an unstable frame stable | fresh boot: settle **41 s**, **55 s**, 3× **refused through the 120 s cap** (`evidence/pacing-settle.txt`) |

Pacing is a *safety and adaptivity* win (it refused exactly during the deep-stall regime
where a fixed 26–45 s sleep would have fired the next key into a transitioning frame);
it is **not** a raw-speed claim — the underlying ~25 s render ceiling is unchanged
(BUG-NOTES.md). Host-side screendump polling costs zero guest CPU (vs MJPEG ≈ +23 PSI).

## 5. Probe control plane: blocking vs non-blocking (patched `daemon_ctl.py`)
| Probe | Result |
|---|---|
| Healthy daemon `probe` (5 rounds) | 33 / 23 / 31 / 31 / 27 ms |
| Dead port 4041 `probe` (5 rounds) | **3 ms** clean `Connection refused`, no hang, exit non-zero path clear |
| Dead port with `--deadline 3` | whole command 53 ms wall |
| Watchdog interaction | first benchmark run correctly aborted a `paced` at the default 30 s — fixed by lifting `paced`'s deadline to `max_wait + 45 s` (see BISECT-LOG step 3) |

Raw: `evidence/nonblocking-probe.txt`.

## 6. Carried-forward reference points (unchanged this bundle, cited from the glm pack)
- Disk (guest): 93.5 MB/s read · Network guest→host (SLIRP): 8.91 MB/s
- Memory: never a bottleneck (full PSI 0.00, swap 0/9092 MB used)
- openps4d health: 4.9 % CPU / 50 MB RSS; HTTP 22–46 ms under worst congestion
  (fresh probes above agree: 23–33 ms)

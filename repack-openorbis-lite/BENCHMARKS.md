# Before / after benchmark table

**Before** = proven baseline launcher (`../repack-openorbis-glm/launch/launch-rootless.sh`)
with telemetry active as used during the investigation.
**After** = lite defaults (telemetry off; device-slimmed config). Where "after" was not
re-measured, the closeout scope explicitly forbade new full-VM stress loops, so the cell
says *configured, not re-measured* — no fabricated numbers.
All measured cells cite raw evidence committed in `../repack-openorbis-glm/evidence/`.

| # | Metric | Before (measured) | After | Evidence |
|---|---|---|---|---|
| 1 | CPU PSI `some avg10` (MJPEG stream) | **65.15** | **42.48** with telemetry off (measured) | `guest-psi-mjpeg-on.txt` / `guest-psi-mjpeg-off.txt` |
| 2 | Guest load avg (2 vCPU) | 3.32–4.31 | *configured, not re-measured* (SMP stays 2) | `guest-psi-*.txt`, `guest-system.txt` |
| 3 | chromium gpu-process CPU burn | **1.24 vCPU** (2 h 09 m → 3 h 01 m over ≈50 min; 130 % lifetime) | renderer unchanged; *configured, not re-measured* | `guest-ps-final.txt` |
| 4 | Host QEMU CPU (session avg) | **1.94 vCPU** (utime 953,708 → 1,627,063 ticks / 3,482 s) | *configured, not re-measured* | `qemu-status-final.txt` |
| 5 | Input→frame latency | **p50 ≈ 25.6 s, p95 ≈ 95 s, p99 ≥ 95 s (censored)**; best 7.1 s; queue lossless & ordered | pacing doctrine (≥25 s/key, verified settle) — *not re-measured* | `latency_raw.csv`; `FINDINGS.md` §2b |
| 6 | MJPEG stream | 640×400 ≈10.5 KB/frame, 1.05 fps → 0.53 fps congested | **off by default** (opt-in, single loop) | `FINDINGS.md` §3 |
| 7 | openps4d :4040 health | **4.9 % CPU / 50 MB RSS; HTTP 22–46 ms** in all states | same (measured in both states) | `guest-system.txt` |
| 8 | Guest disk read | **93.5 MB/s** (69 MB / 0.74 s) | n/a (unchanged) | `guest-disk-bench.txt` |
| 9 | Guest→host network (SLIRP) | **8.91 MB/s** (10 MB / 1.18 s) | n/a (unchanged) | `FINDINGS.md` §3 |
| 10 | Guest memory | 2.9 GB free, swap 0/9092 MB, `full` PSI 0 | n/a (unchanged) | `guest-system.txt`, `guest-psi-mjpeg-off.txt` |
| 11 | Emulated serial | unix socket (silent in quiet-splash boot) | **removed** (`-serial none`) — *configured, not re-measured* | `FINDINGS.md` (serial silent) |
| 12 | USB tablet | present (pointer-lock episodes observed) | **off** (`MOUSE=1` restores) — *configured, not re-measured* | session record |

**Overall:** the single biggest measured, reversible relief is **turning telemetry (MJPEG)
off: −22.7 CPU-PSI points**; input latency then follows CPU headroom (best measured 7.1 s in
the moderate state vs 25–95 s congested).

**Secret-hygiene check:** regex scan across all staged/committed files (exact token values,
`KGAT_*`, `ghp_*`, `AKIA…`, PEM blocks, PINs, 32-hex pairing token, password assignments):
**count = 0**. `/tmp/openorbis/rp.token` stays VM-local only and is never staged.

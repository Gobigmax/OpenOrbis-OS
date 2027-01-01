# repack-openorbis-glm — OpenOrbis-OS v1.0.6 rootless-QEMU investigation pack

Sanitized, **text-only** closeout of a read-only investigation of OpenOrbis-OS v1.0.6
(`OpenOrbis-OS-x86_64.iso`, SHA-256 `c1ad6f620af49934d76ec9ed30544aec2669efd31e4d57ae2480025e3ced8daa`)
booted under **rootless QEMU 10 TCG** (no KVM) on a Debian 13 cloud sandbox.

Nothing here bundles the ISO, games/PKGs, firmware dumps, or credentials.
All numbers were measured against the running live system; raw evidence is committed
under `evidence/` and cited by path.

## Headline results (each verified against raw evidence — see VERIFICATION-REPORT.md)
| Finding | Value | Evidence |
|---|---|---|
| Renderer bottleneck | SwiftShader software GL: chromium gpu-process burns **1.24 vCPU** continuously; no KMS on QEMU std-VGA `1234:1111` (`kmsro: driver missing`) | `evidence/guest-xorg-shell-log.txt`, `evidence/guest-ps-final.txt`, `evidence/guest-system.txt` |
| CPU pressure | PSI `some avg10` **65.15 with MJPEG telemetry on vs 42.48 off** (Δ≈22.7); load 3.32–4.31 on 2 vCPU; `full` PSI = 0 | `evidence/guest-psi-mjpeg-on.txt` / `evidence/guest-psi-mjpeg-off.txt` |
| Input→frame latency | **p50 ≈ 25.6 s, p95 ≈ 95 s, p99 ≥ 95 s (right-censored)**; queue lossless & ordered; best observed 7.1 s | `evidence/latency_raw.csv`, `evidence/FINDINGS.md` §2b |
| Daemon (openps4d :4040) | never stalls: **4.9 % CPU, 50 MB RSS**, HTTP 22–46 ms under full congestion | `evidence/guest-system.txt` |
| Guest console channel | tty2 autologin (`openps4`/`openps4`) + SLIRP `10.0.2.2` `/dev/tcp` exfiltration; disk **93.5 MB/s**, guest→host **8.91 MB/s** | `evidence/guest-disk-bench.txt`, `evidence/FINDINGS.md` §3 |

Blocked / unverified items (no verified home screenshot, exit-app→home unreachable,
loopback browser + OSK untested) are separated in
**[VERIFICATION-REPORT.md](VERIFICATION-REPORT.md)**.

## Layout
```
repack-openorbis-glm/
├── README.md                 this file
├── AGENT_BOOTSTRAP.md        reproduce the whole environment from zero (rootless)
├── VERIFICATION-REPORT.md    confirmed facts vs blocked/unverified, each with evidence path
├── .gitignore
├── launch/                   proven boot script + serial bridge
├── probe/                    QEMU monitor ctl, daemon WS client, latency harness,
│                             console typer, settle-wait helper, OCR probes
└── evidence/                 raw guest dumps, journals, CSVs, host /proc samples (text only)
```

## Quick start
```bash
# 1. build rootless QEMU at /tmp/qemuroot (AGENT_BOOTSTRAP.md §1)
# 2. place the SHA-256-verified ISO at /tmp/openorbis/OpenOrbis-OS-x86_64.iso
bash launch/launch-rootless.sh            # boots the live ISO (read-only cdrom)
# 3. pair once with the daemon (AGENT_BOOTSTRAP.md §4), then:
python3 probe/qemu_ctl.py shot s1         # host-side screendump (zero guest CPU)
python3 probe/daemon_ctl.py key Cross     # remote-input key (pace >=25 s under load!)
```

## Conventions & gotchas (full list in AGENT_BOOTSTRAP.md)
- Scripts carry sandbox-absolute path constants (`/home/z/projects/...`, `/tmp/openorbis/...`);
  adjust them to your layout before reuse.
- **One capture loop at a time**: MJPEG costs ≈ +22.7 CPU-PSI points; QEMU screendump is
  host-side and free.
- The shell's Chromium already launches with `--disable-background-timer-throttling` etc. —
  input lag is **CPU starvation**, not timer throttling; don't chase focus hacks.
- The input queue is **lossless**: never blind-retry a key; duplicates land minutes later.

## Hygiene
Secret scan across every committed file: **0 hits** (exact token values, `KGAT_*`, `ghp_*`,
`AKIA*`, PEM blocks, PINs, 32-hex pairing token). The Remote-Play pairing token lives only at
`/tmp/openorbis/rp.token` inside the throwaway VM workspace and is never staged.

Companion pack: `../repack-openorbis-lite/` — bottleneck-targeted launcher + before/after
benchmark table built on the measurements above.

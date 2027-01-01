# AGENT_BOOTSTRAP (lite)

1. Prerequisites: rootless QEMU + SHA-256-verified ISO — build exactly per
   `../repack-openorbis-glm/AGENT_BOOTSTRAP.md` §1–§2.
2. Launch: `bash launch-lite.sh` (env knobs: `QEMU_ROOT`, `ISO`, `SMP` (keep 2), `MEM_MB`,
   `MOUSE=1` to restore the USB tablet).
3. First boot waits 10–15 min cold / 4–5 min warm; health check:
   `python3 ../repack-openorbis-glm/probe/daemon_ctl.py status`
   → `{"isLiveUsb": true, "isVm": true}`.
4. Pair once per daemon lifetime: `rp-enable` → `rp-pin` → `pair <PIN>`
   (token stays at `/tmp/openorbis/rp.token`, VM-local only).
5. Drive the UI: **one key → wait ≥25 s or until the screendump settles → verify with
   `probe/qemu_ctl.py shot` + pixel diff.** Never run MJPEG and screendump loops in parallel;
   never blind-retry a key (the queue is lossless — duplicates land later).
6. To measure safely: PSI snapshots via the tty2 + `/dev/tcp/10.0.2.2` channel
   (glm AGENT_BOOTSTRAP §6); keep any MJPEG A/B window ≤30 s.
7. Teardown: kill the launcher PID. The live session is RAM-only — nothing was written to
   any disk, so teardown leaves no trace.

## Scope
Read-only, non-destructive. No commercial/retail games, no PSN, no firmware dumps, no
security-boundary bypasses. `hostfwd` stays on `127.0.0.1` — port 4040 is a remote-control
surface and must not face a network.

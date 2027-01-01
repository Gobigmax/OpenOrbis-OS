#!/usr/bin/env python3
"""Input-to-frame latency harness for OpenOrbis-OS.

Sends one remoteInput key, then polls QEMU screendumps (fast, lossless) of the
bright-UI region (excludes the dim animated wave background) until it changes.

Usage: latency_probe.py <Key> <timeout_sec> [out_csv]
       latency_probe.py baseline   -> just measure screendump cadence
Writes raw per-sample timestamps to out_csv (default evidence/latency_raw.csv)
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from daemon_ctl import Shell, read_token  # noqa: E402
from qemu_ctl import hmp  # noqa: E402

from PIL import Image  # noqa: E402
import io  # noqa: E402

TMP = "/tmp/openorbis/probe.ppm"
EVID = "/home/z/projects/draft-6ba6930a-514d-4102-8ecb-6db7eb9c8fdb/evidence"


def snap_bright_signature(region=(60, 80, 1200, 700), thumb=(64, 32)):
    """Fast bright-UI signature: downscale, keep only bright pixels."""
    hmp(f"screendump {TMP}", wait=0.25)
    try:
        im = Image.open(TMP).convert("L").crop(region)
    except Exception:
        return None, None
    im = im.resize(thumb)
    px = im.load()
    sig = tuple(1 if px[x, y] > 165 else 0 for y in range(thumb[1]) for x in range(thumb[0]))
    return sig, im


def sig_diff(a, b):
    if a is None or b is None:
        return 999999
    return sum(1 for x, y in zip(a, b) if x != y)


def probe(key, timeout=30.0):
    rows = []
    # baseline: confirm static UI
    s0, _ = snap_bright_signature()
    t_prev = time.time()
    s1, _ = snap_bright_signature()
    static = sig_diff(s0, s1)
    t_send = time.time()
    sh = Shell()
    sh.remote_input(key)
    sh.close()
    t_ack = time.time()
    # poll until change
    changed_at = None
    n_polls = 0
    while time.time() - t_send < timeout:
        sig, _ = snap_bright_signature()
        n_polls += 1
        now = time.time()
        d = sig_diff(s1, sig)
        rows.append((now - t_send, d, n_polls))
        if d > 6 and changed_at is None:
            changed_at = now
            break
        time.sleep(0.1)
    result = {
        "key": key,
        "baseline_static": static,
        "ws_send_s": round(t_ack - t_send, 4),
        "latency_s": round(changed_at - t_send, 3) if changed_at else None,
        "polls": n_polls,
    }
    return result, rows


if __name__ == "__main__":
    os.makedirs(EVID, exist_ok=True)
    if sys.argv[1] == "baseline":
        t0 = time.time()
        for i in range(10):
            s, _ = snap_bright_signature()
            print(f"snap {i}: t+{time.time()-t0:.2f}s")
        sys.exit(0)
    key = sys.argv[1]
    timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    csv = sys.argv[3] if len(sys.argv) > 3 else f"{EVID}/latency_raw.csv"
    res, rows = probe(key, timeout)
    with open(csv, "a") as f:
        for t, d, n in rows:
            f.write(f"{res['key']},{t:.3f},{d},{n}\n")
    print(res)

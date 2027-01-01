#!/usr/bin/env python3
"""Send one remote-input key to the OS shell, then wait until the screen is
static (two identical screenshots 3s apart) — i.e. the page settled.

Usage: send_and_wait.py <Key> [max_wait]
       send_and_wait.py identify   (just identify current page title)
"""
import subprocess
import sys
import time

from PIL import Image, ImageChops

import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SHOTS = "/home/z/projects/draft-6ba6930a-514d-4102-8ecb-6db7eb9c8fdb/run-shots"
TMP = "/tmp/openorbis/wstep.ppm"


def shot():
    from qemu_ctl import hmp
    for attempt in range(4):
        hmp(f"screendump {TMP}", wait=1.2)
        try:
            im = Image.open(TMP).convert("L")
            if im.size == (1280, 800):
                return im.resize((160, 100))
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError("screendump failed")


def static_pair():
    a = shot()
    time.sleep(3)
    b = shot()
    d = ImageChops.difference(a, b)
    px = d.load()
    n = sum(1 for y in range(d.height) for x in range(d.width) if px[x, y] > 20)
    return n, b


def identify(im=None):
    from qemu_ctl import shot as full_shot
    if im is None:
        full_shot("ident")
    full = Image.open(f"{SHOTS}/ident.png").convert("L")
    px = full.load()
    W, H = full.size
    lines = []
    y = 78
    while y < 140:
        row = [x for x in range(60, 1000, 2) if px[x, y] > 170]
        if len(row) > 3:
            y0 = y
            while y < 140 and len([x for x in range(60, 1000, 2) if px[x, y] > 170]) > 1:
                y += 1
            xs = []
            for yy in range(y0, y):
                xs += [x for x in range(60, 1000, 2) if px[x, yy] > 170]
            if xs:
                lines.append((y0, y, min(xs), max(xs)))
            y += 2
        else:
            y += 1
    return lines


def main():
    if sys.argv[1] == "identify":
        print(identify())
        return
    key = sys.argv[1]
    max_wait = int(sys.argv[2]) if len(sys.argv) > 2 else 45
    # pre: wait until already static
    n, _ = static_pair()
    # send
    from daemon_ctl import Shell
    sh = Shell()
    sh.remote_input(key)
    sh.close()
    # wait for transition + settle
    start = time.time()
    time.sleep(2)
    while time.time() - start < max_wait:
        n, b = static_pair()
        if n == 0:
            print(f"settled after {time.time()-start:.0f}s; title: {identify(b)}")
            return
        time.sleep(1)
    print("did not settle in time; title:", identify())


if __name__ == "__main__":
    main()

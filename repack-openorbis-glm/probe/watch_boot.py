#!/usr/bin/env python3
"""Watch the VM screen until the PS4 shell UI appears (resolution change or
bright content), then exit. Logs every poll to /tmp/openorbis/watch.log"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qemu_ctl import shot  # noqa: E402

from PIL import Image  # noqa: E402

RUN = "/home/z/projects/draft-6ba6930a-514d-4102-8ecb-6db7eb9c8fdb/run-shots"
LOG = "/tmp/openorbis/watch.log"


def analyze(path):
    im = Image.open(path).convert("RGB")
    size = im.size
    small = im.resize((80, 50))
    px = list(small.getdata())
    n = len(px)
    avg = tuple(sum(p[i] for p in px) // n for i in range(3))
    bright = sum(1 for p in px if sum(p) > 240) / n
    return size, avg, bright


def main():
    last_sig = None
    i = 0
    with open(LOG, "a") as log:
        while True:
            i += 1
            p = shot(f"watch-{i:03d}")
            try:
                size, avg, bright = analyze(p)
            except Exception as e:
                log.write(f"{i}: analyze error {e}\n")
                time.sleep(45)
                continue
            sig = (size, avg[0] // 16, avg[1] // 16, avg[2] // 16)
            log.write(
                f"{i}: size={size} avg={avg} bright={bright:.3f} sig={sig}\n"
            )
            log.flush()
            os.remove(p)  # keep disk tidy; only keep milestones
            # UI is up when resolution changed OR lots of bright pixels
            if size != (1280, 800) or bright > 0.02:
                log.write(f"{i}: UI DETECTED\n")
                print(f"UI detected at poll {i}: size={size} bright={bright:.3f}")
                return
            if last_sig and sig != last_sig:
                log.write(f"{i}: changed from {last_sig} to {sig}\n")
            last_sig = sig
            time.sleep(45)


if __name__ == "__main__":
    main()

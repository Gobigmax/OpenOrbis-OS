#!/usr/bin/env python3
"""Control helper for the OpenOrbis-OS QEMU VM.

Usage:
  qemu_ctl.py cmd "info status"     -> send an HMP command to the monitor
  qemu_ctl.py shot NAME             -> screendump + convert to run-shots/NAME.png
  qemu_ctl.py keys "down down ret"  -> send a sequence of HMP key events
"""
import os
import socket
import subprocess
import sys
import time

MON = "/tmp/openorbis/mon.sock"
SHOTS = "/home/z/projects/draft-6ba6930a-514d-4102-8ecb-6db7eb9c8fdb/run-shots"


def hmp(cmd: str, wait: float = 0.7) -> str:
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(3)
    s.connect(MON)
    try:  # drain banner
        s.setblocking(False)
        time.sleep(0.15)
        try:
            while s.recv(65536):
                pass
        except BlockingIOError:
            pass
        s.setblocking(True)
        s.sendall((cmd + "\n").encode())
        time.sleep(wait)
        s.setblocking(False)
        out = b""
        try:
            while True:
                b = s.recv(65536)
                if not b:
                    break
                out += b
        except BlockingIOError:
            pass
        return out.decode(errors="replace")
    finally:
        s.close()


def shot(name: str) -> str:
    os.makedirs(SHOTS, exist_ok=True)
    ppm = f"/tmp/openorbis/{name}.ppm"
    png = f"{SHOTS}/{name}.png"
    hmp(f"screendump {ppm}", wait=1.2)
    # PPM screendumps come in at whatever the guest resolution is
    subprocess.run(
        [sys.executable, "-c",
         "import sys;from PIL import Image;"
         f"Image.open('{ppm}').save('{png}')"],
        check=False,
    )
    if os.path.exists(png):
        return png
    return ppm  # fallback: raw ppm still saved


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    if mode == "cmd":
        print(hmp(sys.argv[2]))
    elif mode == "keys":
        for k in sys.argv[2].split():
            hmp(f"sendkey {k}", wait=0.25)
            time.sleep(0.15)
        print("sent:", sys.argv[2])
    elif mode == "shot":
        print(shot(sys.argv[2]))
    else:
        print(hmp("info status"))


if __name__ == "__main__":
    main()

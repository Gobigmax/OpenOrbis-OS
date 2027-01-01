#!/usr/bin/env python3
"""Persistent bridge to the guest serial console.

- Connects to /tmp/openorbis/ser.sock (QEMU serial chardev)
- Tees everything received to /tmp/openorbis/serial.log
- Sends the content of /tmp/openorbis/ser.in (if present) to the guest,
  then removes the file.
"""
import os
import socket
import time

SOCK = "/tmp/openorbis/ser.sock"
LOG = "/tmp/openorbis/serial.log"
IN = "/tmp/openorbis/ser.in"


def main():
    for _ in range(120):
        try:
            s = socket.socket(socket.AF_UNIX)
            s.connect(SOCK)
            break
        except (FileNotFoundError, ConnectionRefusedError):
            time.sleep(1)
    else:
        return
    s.settimeout(0.3)
    log = open(LOG, "ab", buffering=0)
    while True:
        try:
            data = s.recv(65536)
            if data:
                log.write(data)
        except socket.timeout:
            pass
        if os.path.exists(IN):
            try:
                with open(IN, "rb") as f:
                    payload = f.read()
                os.remove(IN)
                if payload:
                    s.sendall(payload)
            except OSError:
                pass
        time.sleep(0.05)


if __name__ == "__main__":
    main()

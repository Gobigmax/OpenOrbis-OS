#!/usr/bin/env python3
"""Drive the OpenOrbis-OS shell through the openps4d daemon.

Commands:
  daemon_ctl.py status                     -> GET /api/boot-mode
  daemon_ctl.py sysact <id> [json_payload] -> send a systemAction over /ws
  daemon_ctl.py rp-enable                  -> remoteplay.setEnabled {enabled:true}
  daemon_ctl.py rp-pin                     -> remoteplay.generatePin {} (prints PIN)
  daemon_ctl.py pair <pin>                 -> POST /api/remote-play/pair -> token
  daemon_ctl.py key <Key>                  -> remoteInput key press (Enter/ArrowDown/...)
  daemon_ctl.py keys "Enter Enter"         -> multiple keys, 0.8s apart
  daemon_ctl.py snap [name]                -> grab one MJPEG frame -> run-shots/name.jpg
"""
import json
import os
import sys
import time
import urllib.request

import websocket  # websocket-client

BASE = "http://127.0.0.1:4040"
WS = "ws://127.0.0.1:4040/ws"
TOKEN_FILE = "/tmp/openorbis/rp.token"
SHOTS = "/home/z/projects/draft-6ba6930a-514d-4102-8ecb-6db7eb9c8fdb/run-shots"
_reqid = [0]


def http_json(path, data=None):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Content-Type": "application/json"},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            body = r.read().decode(errors="replace")
            print(f"HTTP {r.status}: {body[:500]}")
            try:
                return json.loads(body)
            except Exception:
                return {"raw": body}
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        print(f"HTTP {e.code}: {body[:500]}")
        try:
            return json.loads(body)
        except Exception:
            return {"error": body}
    except Exception as e:
        print(f"ERROR: {e}")
        return None


class Shell:
    """A second shell-like client on the daemon /ws."""

    def __init__(self, wait_state=2.0):
        self.ws = websocket.create_connection(WS, timeout=10)
        self.ws.settimeout(wait_state)
        # drain initial state pushes
        try:
            while True:
                msg = self.ws.recv()
                if not msg:
                    break
        except websocket.WebSocketTimeoutException:
            pass

    def sysact(self, action_id, payload=None, timeout=15):
        _reqid[0] += 1
        rid = str(_reqid[0])
        self.ws.send(json.dumps({
            "action": "systemAction",
            "id": action_id,
            "payload": payload or {},
            "requestId": rid,
        }))
        self.ws.settimeout(timeout)
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                msg = self.ws.recv()
            except websocket.WebSocketTimeoutException:
                break
            try:
                data = json.loads(msg)
            except Exception:
                print("non-json:", str(msg)[:200])
                continue
            inner = data.get("data", data)
            sr = inner.get("settingsResult") if isinstance(inner, dict) else None
            if sr and sr.get("requestId") == rid:
                return sr.get("result", sr)
            # also show interesting state pushes
            for k in ("windowsSystem", "remotePlay", "gamepad"):
                if isinstance(inner, dict) and k in inner:
                    print(f"[push] {k}: {json.dumps(inner[k])[:300]}")
        return None

    def remote_input(self, key, token=None):
        tok = token or read_token()
        self.ws.send(json.dumps({"action": "remoteInput", "token": tok, "key": key}))
        self.ws.settimeout(2)
        try:
            while True:
                msg = self.ws.recv()
                if not msg:
                    break
        except websocket.WebSocketTimeoutException:
            pass

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def read_token():
    with open(TOKEN_FILE) as f:
        return f.read().strip()


def snap(name="dshot", token=None):
    tok = token or read_token()
    url = f"{BASE}/api/remote-play/stream?token={tok}"
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            buf = b""
            deadline = time.time() + 8
            while time.time() < deadline:
                chunk = r.read(65536)
                if not chunk:
                    break
                buf += chunk
                # find first complete jpeg in the mjpeg stream
                start = buf.find(b"\xff\xd8")
                end = buf.find(b"\xff\xd9", start + 2) if start >= 0 else -1
                if start >= 0 and end >= 0:
                    os.makedirs(SHOTS, exist_ok=True)
                    path = f"{SHOTS}/{name}.jpg"
                    with open(path, "wb") as f:
                        f.write(buf[start:end + 2])
                    print("saved", path)
                    return path
    except Exception as e:
        print("snap error:", e)
    return None


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        http_json("/api/boot-mode")
    elif cmd == "sysact":
        sh = Shell()
        payload = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
        print(json.dumps(sh.sysact(sys.argv[2], payload)))
        sh.close()
    elif cmd == "rp-enable":
        sh = Shell()
        print(json.dumps(sh.sysact("remoteplay.setEnabled", {"enabled": True})))
        sh.close()
    elif cmd == "rp-pin":
        sh = Shell()
        print(json.dumps(sh.sysact("remoteplay.generatePin", {})))
        sh.close()
    elif cmd == "pair":
        pin = sys.argv[2]
        res = http_json("/api/remote-play/pair", {"pin": pin})
        if isinstance(res, dict):
            tok = res.get("token") or res.get("data", {}).get("token") if isinstance(res.get("data"), dict) else res.get("token")
            if tok:
                with open(TOKEN_FILE, "w") as f:
                    f.write(tok)
                print("token saved")
    elif cmd == "key":
        sh = Shell()
        sh.remote_input(sys.argv[2])
        print("sent", sys.argv[2])
        sh.close()
    elif cmd == "keys":
        sh = Shell()
        for k in sys.argv[2].split():
            sh.remote_input(k)
            time.sleep(0.8)
        print("sent:", sys.argv[2])
        sh.close()
    elif cmd == "snap":
        snap(sys.argv[2] if len(sys.argv) > 2 else "dshot")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()

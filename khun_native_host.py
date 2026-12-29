"""KHUN Download Manager Native Messaging Host (Chrome / Edge / Brave / Firefox)."""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def _settings_path() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "KHUNDownloadManager" / "settings.json"


def _load_bridge_cfg() -> tuple[int, str]:
    try:
        p = _settings_path()
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            port = max(1024, min(65535, int(data.get("browser_bridge_port") or 17890)))
            token = str(data.get("bridge_token") or "").strip()
            return port, token
    except Exception:
        pass
    return 17890, ""


def _read_msg() -> dict | None:
    raw_len = sys.stdin.buffer.read(4)
    if not raw_len or len(raw_len) < 4:
        return None
    msg_len = struct.unpack("<I", raw_len)[0]
    if msg_len <= 0 or msg_len > 4 * 1024 * 1024:
        return None
    body = sys.stdin.buffer.read(msg_len)
    return json.loads(body.decode("utf-8"))


def _send_msg(payload: dict) -> None:
    encoded = json.dumps(payload).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(encoded)))
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()


def _bridge_healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def _launch_desktop() -> bool:
    exe_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    candidate = exe_dir / ("KHUNDownloadManager.exe" if sys.platform == "win32" else "main.py")
    if candidate.is_file():
        cmd = [str(candidate)] if sys.platform == "win32" else [sys.executable, str(candidate)]
        kwargs: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(cmd, **kwargs)
        return True
    return False


def handle_message(msg: dict) -> dict:
    action = str(msg.get("action") or "get_config").lower()
    port, token = _load_bridge_cfg()
    if action == "ping":
        return {"ok": True, "healthy": _bridge_healthy(port), "port": port}
    if action == "get_config":
        return {"ok": bool(token), "port": port, "token": token, "healthy": _bridge_healthy(port)}
    if action == "launch_app":
        launched = _launch_desktop()
        return {"ok": launched, "port": port}
    if action == "add_download":
        if not _bridge_healthy(port):
            _launch_desktop()
            for _ in range(15):
                time.sleep(0.3)
                port, token = _load_bridge_cfg()
                if _bridge_healthy(port):
                    break
        payload = msg.get("payload") or {}
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/add-download",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-KHUN-Token": token},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
    return {"ok": False, "error": f"Unknown action: {action}"}


def main() -> int:
    while True:
        msg = _read_msg()
        if msg is None:
            break
        try:
            resp = handle_message(msg)
        except Exception as exc:
            resp = {"ok": False, "error": str(exc)}
        _send_msg(resp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

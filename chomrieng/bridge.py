from __future__ import annotations

import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from . import APP_VERSION


class BrowserBridgeServer:
    """Localhost-only HTTP bridge (127.0.0.1) for the KHUN Browser Extension."""

    def __init__(
        self,
        port: int = 17890,
        token: str = "",
        on_download: Callable[[dict], None] | None = None,
    ) -> None:
        self.port = 17890 if port is None else int(port)
        self.token = token.strip() if token and token.strip() else secrets.token_hex(16)
        self._on_download = on_download
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._server is not None

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> bool:
        if self._server is not None:
            return True
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

            def _send_json(self, code: int, payload: dict) -> None:
                body = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                origin = self.headers.get("Origin") or ""
                if origin.startswith(("chrome-extension://", "moz-extension://", "edge-extension://")):
                    self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Access-Control-Allow-Headers", "Content-Type, X-KHUN-Token")
                    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.end_headers()
                self.wfile.write(body)

            def _authorized(self) -> bool:
                tok = self.headers.get("X-KHUN-Token") or ""
                if not tok and "?" in self.path:
                    from urllib.parse import parse_qs, urlparse

                    qs = parse_qs(urlparse(self.path).query)
                    tok = (qs.get("token") or [""])[0]
                return bool(tok) and secrets.compare_digest(tok, bridge.token)

            def do_OPTIONS(self) -> None:  # noqa: N802
                self._send_json(200, {"ok": True})

            def do_GET(self) -> None:  # noqa: N802
                path = self.path.split("?", 1)[0]
                if path == "/health":
                    self._send_json(
                        200,
                        {"ok": True, "app": "KHUN Download Manager", "version": APP_VERSION},
                    )
                    return
                self._send_json(404, {"ok": False, "error": "Not found"})

            def do_POST(self) -> None:  # noqa: N802
                path = self.path.split("?", 1)[0]
                if path != "/add-download":
                    self._send_json(404, {"ok": False, "error": "Not found"})
                    return
                if not self._authorized():
                    self._send_json(401, {"ok": False, "error": "Invalid or missing bridge token"})
                    return
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                    raw = self.rfile.read(min(length, 1024 * 1024)) if length > 0 else b"{}"
                    data = json.loads(raw.decode("utf-8"))
                except Exception:
                    self._send_json(400, {"ok": False, "error": "Invalid JSON body"})
                    return
                url = str(data.get("url") or "").strip()
                if not url.lower().startswith(("http://", "https://")):
                    self._send_json(400, {"ok": False, "error": "Valid http/https url required"})
                    return
                if bridge._on_download is not None:
                    try:
                        bridge._on_download(data)
                    except Exception as exc:
                        self._send_json(500, {"ok": False, "error": str(exc)})
                        return
                self._send_json(200, {"ok": True, "queued": url})

        try:
            srv = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        except OSError:
            return False
        self._server = srv
        t = threading.Thread(target=srv.serve_forever, daemon=True, name="KHUNBridgeServer")
        t.start()
        self._thread = t
        return True

    def stop(self) -> None:
        srv = self._server
        self._server = None
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        self._thread = None

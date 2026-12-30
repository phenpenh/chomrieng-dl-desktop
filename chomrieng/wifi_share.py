from __future__ import annotations

import html
import io
import json
import mimetypes
import socket
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from .models import DownloadedTrack, format_file_size


def get_lan_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except Exception:
        return "127.0.0.1"


def make_qr_png_bytes(text: str) -> bytes | None:
    """Generate a QR code PNG using qrcode + Pillow if installed."""
    try:
        import qrcode  # type: ignore[import-untyped]

        img = qrcode.make(text)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


class WifiShareServer:
    """Lightweight LAN HTTP server so phones can download tracks AND beam links to Desktop over Wi-Fi."""

    def __init__(
        self,
        get_tracks: Callable[[], list[DownloadedTrack]],
        port: int = 0,
        on_link_received: Callable[[str, str], None] | None = None,
    ) -> None:
        self._get_tracks = get_tracks
        self._port = port
        self._on_link_received = on_link_received
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.url = ""

    @property
    def is_running(self) -> bool:
        return self._httpd is not None

    def start(self) -> str:
        if self._httpd is not None:
            return self.url

        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

            def do_POST(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path != "/send-link":
                    self.send_error(404, "Not found")
                    return
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                    raw = self.rfile.read(min(length, 65536)).decode("utf-8", "ignore")
                    data = json.loads(raw) if raw.strip().startswith("{") else {}
                    url = str(data.get("url") or "").strip()
                    title = str(data.get("title") or "").strip()
                    if not url.lower().startswith(("http://", "https://")):
                        raise ValueError("Invalid URL")
                    if server_ref._on_link_received is not None:
                        server_ref._on_link_received(url, title)
                    body = json.dumps({"ok": True, "url": url}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except Exception as exc:
                    body = json.dumps({"ok": False, "error": str(exc)}).encode("utf-8")
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

            def do_GET(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path == "/ping":
                    body = json.dumps({"ok": True, "app": "KHUN Download Manager"}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if parsed.path == "/":
                    tracks = server_ref._get_tracks()
                    rows = []
                    for i, t in enumerate(tracks):
                        if not t.file_path or not Path(t.file_path).is_file():
                            continue
                        sz = format_file_size(t.file_size_bytes)
                        rows.append(
                            f'<div class="item">'
                            f'<div class="meta"><b>{html.escape(t.title)}</b>'
                            f'<span>{html.escape(t.artist)} • {html.escape(t.format.upper())} {html.escape(sz)}</span></div>'
                            f'<a class="btn" href="/dl/{i}">⬇ Download</a></div>'
                        )
                    body_html = "\n".join(rows) if rows else '<p class="empty">No downloaded files yet.</p>'
                    page = f"""<!doctype html>
<html lang="km"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>KHUN Download Manager — Wi-Fi Sync &amp; Share</title>
<style>
body{{font-family:system-ui,-apple-system,sans-serif;background:#0b0f1a;color:#f1f5f9;margin:0;padding:16px;}}
h1{{font-size:20px;margin:0 0 12px;color:#3b82f6;}}
.card{{background:#141b2d;border:1px solid #2b3759;border-radius:12px;padding:12px;margin-bottom:14px;display:flex;gap:8px;}}
input{{flex:1;background:#0b0f1a;color:#f1f5f9;border:1px solid #2b3759;border-radius:8px;padding:9px 10px;font-size:14px;}}
.item{{display:flex;align-items:center;justify-content:space-between;background:#141b2d;border:1px solid #2b3759;border-radius:12px;padding:12px;margin-bottom:10px;gap:10px;}}
.meta{{display:flex;flex-direction:column;min-width:0;}}
.meta b{{font-size:14px;word-break:break-word;}}
.meta span{{font-size:12px;color:#94a3b8;margin-top:3px;}}
.btn{{background:linear-gradient(135deg,#2563eb,#7c3aed);color:#fff;text-decoration:none;border:none;padding:8px 12px;border-radius:8px;font-size:13px;font-weight:600;white-space:nowrap;cursor:pointer;}}
.empty{{color:#94a3b8;text-align:center;margin-top:32px;}}
</style></head><body>
<h1>⚡ KHUN Download Manager — Wi-Fi Sync &amp; Share</h1>
<div class="card">
  <input id="u" type="url" placeholder="Paste link to send to PC...">
  <button class="btn" onclick="sendLink()">Send to PC</button>
</div>
<div id="msg" style="font-size:12px;color:#2dd4bf;margin-bottom:10px;"></div>
{body_html}
<script>
async function sendLink(){{
  const u=document.getElementById('u').value.trim();
  if(!u)return;
  const r=await fetch('/send-link',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{url:u}})}});
  const j=await r.json();
  document.getElementById('msg').textContent=j.ok?'✓ Sent to PC queue!':('Error: '+(j.error||'failed'));
  if(j.ok)document.getElementById('u').value='';
}}
</script></body></html>"""
                    data = page.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if parsed.path.startswith("/dl/"):
                    try:
                        idx = int(parsed.path.split("/dl/", 1)[1])
                        tracks = server_ref._get_tracks()
                        track = tracks[idx]
                        fpath = Path(track.file_path)
                        if not fpath.is_file():
                            raise FileNotFoundError
                        mime, _ = mimetypes.guess_type(str(fpath))
                        size = fpath.stat().st_size
                        safe_name = urllib.parse.quote(fpath.name)
                        self.send_response(200)
                        self.send_header("Content-Type", mime or "application/octet-stream")
                        self.send_header("Content-Length", str(size))
                        self.send_header(
                            "Content-Disposition",
                            f"attachment; filename*=UTF-8''{safe_name}",
                        )
                        self.end_headers()
                        with fpath.open("rb") as fh:
                            while True:
                                chunk = fh.read(65536)
                                if not chunk:
                                    break
                                self.wfile.write(chunk)
                        return
                    except Exception:
                        self.send_error(404, "File not found")
                        return

                self.send_error(404, "Not found")

        self._httpd = ThreadingHTTPServer(("0.0.0.0", self._port), Handler)
        actual_port = self._httpd.server_address[1]
        self.url = f"http://{get_lan_ip()}:{actual_port}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
        self._thread = None
        self.url = ""

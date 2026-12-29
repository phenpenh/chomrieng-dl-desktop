from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from .models import format_duration, sanitize_filename
from .site_rules import build_anti_hotlink_header_variants, merge_headers_for_url

_UA = "KHUN-Download-Manager/5.0.0 (Windows NT 10.0; Win64; x64)"
_CHUNK_SIZE = 1024 * 64
_CONTENT_DISP_RE = re.compile(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', re.IGNORECASE)


class DirectDownloadPaused(Exception):
    """Raised when a direct HTTP download is paused or cancelled."""


def _filename_from_headers(url: str, headers) -> str:
    cd = headers.get("Content-Disposition") or ""
    m = _CONTENT_DISP_RE.search(cd)
    if m:
        raw = urllib.parse.unquote(m.group(1).strip())
        if raw:
            return raw
    parsed = urllib.parse.urlparse(url)
    name = Path(urllib.parse.unquote(parsed.path)).name
    if name and "." in name:
        return name
    return f"download_{int(time.time())}.bin"


def _build_headers(
    base: dict[str, str] | None = None,
    referer: str = "",
    user_agent: str = "",
    origin: str = "",
    cookie_header: str = "",
) -> dict[str, str]:
    headers: dict[str, str] = {"User-Agent": user_agent.strip() or _UA}
    if referer and referer.strip():
        headers["Referer"] = referer.strip()
    if origin and origin.strip():
        headers["Origin"] = origin.strip()
    if cookie_header and cookie_header.strip():
        headers["Cookie"] = cookie_header.strip()
    if base:
        headers.update(base)
    return headers


def probe_direct_url(
    url: str,
    proxy_url: str = "",
    timeout: int = 12,
    referer: str = "",
    user_agent: str = "",
    origin: str = "",
    cookie_header: str = "",
) -> tuple[str, int, bool]:
    """Return (filename, total_bytes, supports_range) via HEAD/GET probe with anti-hotlink 403 fallback."""
    opener = _build_opener(proxy_url)
    base_hdrs = merge_headers_for_url(
        url,
        _build_headers(referer=referer, user_agent=user_agent, origin=origin, cookie_header=cookie_header),
    )
    variants = build_anti_hotlink_header_variants(url, base_hdrs)

    for hdrs in variants:
        req = urllib.request.Request(url, method="HEAD", headers=hdrs)
        try:
            with opener.open(req, timeout=timeout) as resp:
                name = _filename_from_headers(url, resp.headers)
                total = int(resp.headers.get("Content-Length") or 0)
                accept_ranges = (resp.headers.get("Accept-Ranges") or "").lower()
                supports_range = "bytes" in accept_ranges and total > 0
                return name, total, supports_range
        except Exception:
            pass

    # Fallback: GET first byte across anti-hotlink header variants
    last_exc: Exception | None = None
    for hdrs in variants:
        get_hdrs = dict(hdrs)
        get_hdrs["Range"] = "bytes=0-0"
        req = urllib.request.Request(url, method="GET", headers=get_hdrs)
        try:
            with opener.open(req, timeout=timeout) as resp:
                name = _filename_from_headers(url, resp.headers)
                cr = resp.headers.get("Content-Range") or ""
                supports_range = resp.status == 206 and "/" in cr
                if supports_range:
                    total_str = cr.rsplit("/", 1)[-1].strip()
                    total = int(total_str) if total_str.isdigit() else 0
                else:
                    total = int(resp.headers.get("Content-Length") or 0)
                return name, total, supports_range
        except Exception as exc:
            last_exc = exc
    if last_exc is not None:
        raise last_exc
    return _filename_from_headers(url, {}), 0, False


def _build_opener(proxy_url: str = "") -> urllib.request.OpenerDirector:
    handlers: list = []
    if proxy_url and proxy_url.strip():
        handlers.append(urllib.request.ProxyHandler({"http": proxy_url.strip(), "https": proxy_url.strip()}))
    return urllib.request.build_opener(*handlers)


def _unique_path(folder: Path, filename: str) -> Path:
    p = Path(filename)
    stem = sanitize_filename(p.stem)
    ext = p.suffix.lstrip(".")
    candidate = folder / (f"{stem}.{ext}" if ext else stem)
    idx = 1
    while candidate.exists():
        candidate = folder / (f"{stem} ({idx}).{ext}" if ext else f"{stem} ({idx})")
        idx += 1
    return candidate


def _format_speed(bytes_per_sec: float) -> str:
    if bytes_per_sec <= 0:
        return ""
    if bytes_per_sec >= 1024 * 1024:
        return f"{bytes_per_sec / (1024 * 1024):.1f} MB/s"
    if bytes_per_sec >= 1024:
        return f"{bytes_per_sec / 1024:.0f} KB/s"
    return f"{bytes_per_sec:.0f} B/s"


def download_direct_file(
    url: str,
    output_dir: str | Path,
    connections: int,
    cancel_event: threading.Event,
    on_progress: Callable[[float, str, str, bool], None],
    preferred_name: str = "",
    proxy_url: str = "",
    rate_limit_bps: int | None = None,
    referer: str = "",
    user_agent: str = "",
    origin: str = "",
    cookie_header: str = "",
) -> tuple[str, int]:
    """Download a direct HTTP/HTTPS file using segmented Range requests (1-8 threads) with pause/resume."""
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    conns = max(1, min(8, int(connections or 4)))

    probed_name, total_bytes, supports_range = probe_direct_url(
        url,
        proxy_url=proxy_url,
        referer=referer,
        user_agent=user_agent,
        origin=origin,
        cookie_header=cookie_header,
    )
    fname = preferred_name.strip() or probed_name
    dest = _unique_path(folder, fname)
    # Deterministic temp name based on preferred/probed name so pause/resume & link refresh reuse chunks
    safe_key = sanitize_filename(Path(fname).stem)[:60]
    meta_path = folder / f".{safe_key}.khunmeta"

    if meta_path.is_file():
        try:
            saved = json.loads(meta_path.read_text(encoding="utf-8"))
            saved_total = int(saved.get("total_bytes") or 0)
            if saved.get("dest") and (saved.get("url") == url or (saved_total > 0 and saved_total == total_bytes)):
                dest = Path(saved["dest"])
                total_bytes = saved_total or total_bytes
        except Exception:
            pass

    start_time = time.monotonic()
    lock = threading.Lock()
    downloaded_total = 0

    def report() -> None:
        elapsed = max(0.05, time.monotonic() - start_time)
        speed_bps = downloaded_total / elapsed
        eta = ""
        if total_bytes > 0 and speed_bps > 0:
            rem = max(0, total_bytes - downloaded_total) / speed_bps
            eta = format_duration(int(rem))
        pct = (downloaded_total / total_bytes) if total_bytes > 0 else 0.0
        on_progress(min(max(pct, 0.0), 0.99), _format_speed(speed_bps), eta, False)

    if supports_range and total_bytes >= 512 * 1024 and conns > 1:
        # Segmented parallel download
        meta_path.write_text(
            json.dumps({"url": url, "dest": str(dest), "total_bytes": total_bytes, "conns": conns}),
            encoding="utf-8",
        )
        seg_size = (total_bytes + conns - 1) // conns
        segments: list[tuple[int, int, int, Path]] = []
        for i in range(conns):
            s = i * seg_size
            e = min(total_bytes - 1, s + seg_size - 1)
            if s > e:
                break
            part = folder / f".{safe_key}.part{i}.khunpart"
            existing = part.stat().st_size if part.is_file() else 0
            if existing > (e - s + 1):
                existing = 0
                part.unlink(missing_ok=True)
            downloaded_total += existing
            segments.append((i, s + existing, e, part))

        def fetch_seg(seg: tuple[int, int, int, Path]) -> None:
            nonlocal downloaded_total
            _, cur, end, part = seg
            if cur > end:
                return
            opener = _build_opener(proxy_url)
            seg_hdrs = _build_headers(
                {"Range": f"bytes={cur}-{end}"},
                referer=referer,
                user_agent=user_agent,
                origin=origin,
                cookie_header=cookie_header,
            )
            req = urllib.request.Request(url, headers=seg_hdrs)
            mode = "ab" if part.is_file() else "wb"
            with opener.open(req, timeout=25) as resp, open(part, mode) as fh:
                while True:
                    if cancel_event.is_set():
                        raise DirectDownloadPaused("Paused/cancelled")
                    chunk = resp.read(_CHUNK_SIZE)
                    if not chunk:
                        break
                    fh.write(chunk)
                    with lock:
                        downloaded_total += len(chunk)
                        report()
                    if rate_limit_bps and rate_limit_bps > 0:
                        per_conn = max(1024, rate_limit_bps / len(segments))
                        time.sleep(min(0.25, len(chunk) / per_conn))

        with ThreadPoolExecutor(max_workers=len(segments)) as pool:
            futures = [pool.submit(fetch_seg, seg) for seg in segments]
            for fut in as_completed(futures):
                fut.result()

        if cancel_event.is_set():
            raise DirectDownloadPaused("Paused/cancelled")

        # Merge segments atomically
        with open(dest, "wb") as out_fh:
            for _, _, _, part in sorted(segments, key=lambda x: x[0]):
                with open(part, "rb") as in_fh:
                    while True:
                        buf = in_fh.read(1024 * 256)
                        if not buf:
                            break
                        out_fh.write(buf)
                part.unlink(missing_ok=True)
        meta_path.unlink(missing_ok=True)
        on_progress(1.0, "", "", False)
        return str(dest), dest.stat().st_size

    # Single-stream fallback with optional resume
    part = folder / f".{safe_key}.khunpart"
    existing = part.stat().st_size if part.is_file() and supports_range else 0
    downloaded_total = existing
    extra = {"Range": f"bytes={existing}-"} if existing > 0 else None
    headers = _build_headers(extra, referer=referer, user_agent=user_agent, origin=origin, cookie_header=cookie_header)
    opener = _build_opener(proxy_url)
    req = urllib.request.Request(url, headers=headers)
    mode = "ab" if existing > 0 else "wb"
    with opener.open(req, timeout=25) as resp, open(part, mode) as fh:
        if total_bytes <= 0:
            total_bytes = int(resp.headers.get("Content-Length") or 0) + existing
        while True:
            if cancel_event.is_set():
                raise DirectDownloadPaused("Paused/cancelled")
            chunk = resp.read(_CHUNK_SIZE)
            if not chunk:
                break
            fh.write(chunk)
            downloaded_total += len(chunk)
            report()
            if rate_limit_bps and rate_limit_bps > 0:
                time.sleep(min(0.25, len(chunk) / rate_limit_bps))

    part.replace(dest)
    meta_path.unlink(missing_ok=True)
    on_progress(1.0, "", "", False)
    return str(dest), dest.stat().st_size

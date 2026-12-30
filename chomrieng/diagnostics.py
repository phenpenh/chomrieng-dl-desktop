from __future__ import annotations

import json
import platform
import sys
import time
import zipfile
from pathlib import Path

from . import APP_NAME, APP_VERSION
from .models import AppSettings, DownloadStatus, DownloadTask


def sanitize_settings_dict(settings: AppSettings) -> dict:
    """Return a copy of settings with tokens, proxy credentials, and cookies redacted."""
    data = settings.to_dict()
    if data.get("bridge_token"):
        data["bridge_token"] = "<redacted>"
    if data.get("proxy_url"):
        px = str(data["proxy_url"])
        if "@" in px and "://" in px:
            scheme, rest = px.split("://", 1)
            _, host = rest.rsplit("@", 1)
            data["proxy_url"] = f"{scheme}://<redacted>@{host}"
    if data.get("cookies_file"):
        data["cookies_file"] = "<configured>"
    # Omit browsing history from diagnostic exports for user privacy
    data.pop("browser_history", None)
    return data


def export_diagnostics_zip(
    dest_path: Path,
    settings: AppSettings,
    tasks: list[DownloadTask],
    ytdlp_version: str = "",
    ffmpeg_found: bool = False,
    deno_found: bool = False,
    adblock_stats: dict | None = None,
) -> Path:
    """Create a privacy-sanitized diagnostics .zip bundle for troubleshooting."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    failed = [
        {
            "title": t.track.title[:100],
            "url": t.track.url[:240],
            "mode": t.media_mode.value,
            "error": (t.error_message or "")[:500],
        }
        for t in tasks
        if t.status == DownloadStatus.FAILED
    ][:25]

    summary = {
        "app": APP_NAME,
        "version": APP_VERSION,
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "engine": {
            "ytdlp_version": ytdlp_version,
            "ffmpeg_found": bool(ffmpeg_found),
            "deno_found": bool(deno_found),
        },
        "adblock": adblock_stats or {},
        "queue_total": len(tasks),
        "failed_count": len(failed),
    }

    with zipfile.ZipFile(dest_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("summary.json", json.dumps(summary, indent=2, ensure_ascii=False))
        zf.writestr("settings_sanitized.json", json.dumps(sanitize_settings_dict(settings), indent=2, ensure_ascii=False))
        zf.writestr("failed_tasks.json", json.dumps(failed, indent=2, ensure_ascii=False))
    return dest_path

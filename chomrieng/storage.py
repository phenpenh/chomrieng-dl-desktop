from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .models import AppSettings, DownloadedTrack


def app_data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    folder = base / "KHUNDownloadManager"
    legacy = base / "ChomriengDL"
    folder.mkdir(parents=True, exist_ok=True)
    if legacy.is_dir():
        for name in ("settings.json", "library.json"):
            src = legacy / name
            dst = folder / name
            if src.is_file() and not dst.exists():
                try:
                    dst.write_bytes(src.read_bytes())
                except Exception:
                    pass
    return folder


class Storage:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or app_data_dir()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.settings_path = self.base_dir / "settings.json"
        self.library_path = self.base_dir / "library.json"

    def load_settings(self) -> AppSettings:
        try:
            if self.settings_path.exists():
                data = json.loads(self.settings_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return AppSettings.from_dict(data)
        except Exception:
            pass
        return AppSettings()

    def save_settings(self, settings: AppSettings) -> None:
        try:
            self.settings_path.write_text(
                json.dumps(settings.to_dict(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def load_library(self) -> list[DownloadedTrack]:
        try:
            if self.library_path.exists():
                raw = json.loads(self.library_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    tracks = [DownloadedTrack.from_dict(x) for x in raw if isinstance(x, dict)]
                    tracks.sort(key=lambda t: t.downloaded_at, reverse=True)
                    return tracks
        except Exception:
            pass
        return []

    def save_library(self, tracks: list[DownloadedTrack]) -> None:
        try:
            self.library_path.write_text(
                json.dumps([t.to_dict() for t in tracks], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

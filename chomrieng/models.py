from __future__ import annotations

import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path


class AudioFormat(str, Enum):
    MP3 = "mp3"
    M4A = "m4a"
    FLAC = "flac"
    OPUS = "opus"

    @property
    def label(self) -> str:
        return self.value.upper()

    @property
    def supports_bitrate(self) -> bool:
        return self != AudioFormat.FLAC

    @property
    def supports_thumbnail_embed(self) -> bool:
        return self != AudioFormat.OPUS

    def description(self, is_khmer: bool) -> str:
        if is_khmer:
            return {
                AudioFormat.MP3: "ឆបគ្នាជាមួយគ្រប់ឧបករណ៍",
                AudioFormat.M4A: "សំឡេងច្បាស់ ទំហំតូច (AAC)",
                AudioFormat.FLAC: "គុណភាពដើម គ្មានការបាត់បង់",
                AudioFormat.OPUS: "គុណភាពខ្ពស់ ទំហំស្រាលបំផុត",
            }[self]
        return {
            AudioFormat.MP3: "Compatible everywhere",
            AudioFormat.M4A: "Crisp quality, compact AAC",
            AudioFormat.FLAC: "Lossless studio quality",
            AudioFormat.OPUS: "High efficiency & clarity",
        }[self]


class AudioQuality(str, Enum):
    BEST = "0"
    KBPS_320 = "320"
    KBPS_256 = "256"
    KBPS_192 = "192"
    KBPS_128 = "128"

    @property
    def label(self) -> str:
        return "Best" if self == AudioQuality.BEST else f"{self.value} kbps"

    @property
    def short_label(self) -> str:
        return "Best" if self == AudioQuality.BEST else f"{self.value}k"


class AppLanguage(str, Enum):
    KHMER = "km"
    ENGLISH = "en"

    @property
    def display_name(self) -> str:
        return "ភាសាខ្មែរ" if self == AppLanguage.KHMER else "English"


class ThemeMode(str, Enum):
    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


class RepeatMode(str, Enum):
    OFF = "off"
    ALL = "all"
    ONE = "one"


class SearchFilter(str, Enum):
    SONGS = "songs"
    PLAYLISTS = "playlists"


class DownloadStatus(str, Enum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    CONVERTING = "converting"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TrackItem:
    id: str
    title: str
    artist: str
    url: str
    album: str = ""
    duration_sec: int = 0
    thumbnail_url: str = ""
    is_playlist: bool = False
    track_count: int = 0


@dataclass
class PlaylistInfo:
    id: str
    title: str
    author: str
    url: str
    thumbnail_url: str = ""
    tracks: list[TrackItem] = field(default_factory=list)


@dataclass
class DownloadTask:
    track: TrackItem
    format: AudioFormat = AudioFormat.MP3
    quality: AudioQuality = AudioQuality.KBPS_320
    embed_thumbnail: bool = True
    crop_thumbnail_square: bool = True
    embed_metadata: bool = True
    fetch_lyrics: bool = False
    playlist_title: str = ""
    playlist_index: int = 0
    playlist_subfolder: bool = True
    number_playlist_tracks: bool = True
    output_dir: str = ""
    cookies_file: str = ""
    cookies_browser: str = ""
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: DownloadStatus = DownloadStatus.QUEUED
    progress: float = 0.0
    speed: str = ""
    eta: str = ""
    error_message: str = ""
    output_path: str = ""
    lyrics_path: str = ""
    file_size_bytes: int = 0
    created_at: float = field(default_factory=time.time)


@dataclass
class DownloadedTrack:
    source_id: str
    title: str
    artist: str
    format: str
    quality: str
    file_name: str
    file_path: str
    album: str = ""
    duration_sec: int = 0
    thumbnail_url: str = ""
    lyrics_path: str = ""
    file_size_bytes: int = 0
    downloaded_at: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> DownloadedTrack:
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            source_id=data.get("source_id", ""),
            title=data.get("title", "Unknown"),
            artist=data.get("artist", "Unknown Artist"),
            album=data.get("album", ""),
            duration_sec=int(data.get("duration_sec", 0) or 0),
            thumbnail_url=data.get("thumbnail_url", ""),
            format=data.get("format", "mp3"),
            quality=data.get("quality", "320"),
            file_name=data.get("file_name", ""),
            file_path=data.get("file_path", ""),
            lyrics_path=data.get("lyrics_path", ""),
            file_size_bytes=int(data.get("file_size_bytes", 0) or 0),
            downloaded_at=float(data.get("downloaded_at", time.time())),
        )


def default_music_dir() -> str:
    return str(Path.home() / "Music" / "Chomrieng")


def clamp_concurrency(value: object, default: int = 3) -> int:
    try:
        n = int(value)  # type: ignore[arg-type]
    except Exception:
        n = default
    return max(1, min(5, n))


@dataclass
class AppSettings:
    default_format: AudioFormat = AudioFormat.MP3
    default_quality: AudioQuality = AudioQuality.KBPS_320
    embed_thumbnail: bool = True
    crop_thumbnail_square: bool = True
    embed_metadata: bool = True
    fetch_lyrics: bool = False
    playlist_subfolder: bool = True
    number_playlist_tracks: bool = True
    skip_duplicates: bool = True
    clipboard_watch: bool = False
    close_to_tray: bool = True
    cookies_file: str = ""
    cookies_browser: str = ""
    language: AppLanguage = AppLanguage.KHMER
    theme_mode: ThemeMode = ThemeMode.SYSTEM
    output_dir: str = field(default_factory=default_music_dir)
    max_concurrent_downloads: int = 3
    search_history: list[str] = field(default_factory=list)
    last_engine_update: str = ""

    def to_dict(self) -> dict:
        return {
            "default_format": self.default_format.value,
            "default_quality": self.default_quality.value,
            "embed_thumbnail": self.embed_thumbnail,
            "crop_thumbnail_square": self.crop_thumbnail_square,
            "embed_metadata": self.embed_metadata,
            "fetch_lyrics": self.fetch_lyrics,
            "playlist_subfolder": self.playlist_subfolder,
            "number_playlist_tracks": self.number_playlist_tracks,
            "skip_duplicates": self.skip_duplicates,
            "clipboard_watch": self.clipboard_watch,
            "close_to_tray": self.close_to_tray,
            "cookies_file": self.cookies_file,
            "cookies_browser": self.cookies_browser,
            "language": self.language.value,
            "theme_mode": self.theme_mode.value,
            "output_dir": self.output_dir,
            "max_concurrent_downloads": clamp_concurrency(self.max_concurrent_downloads),
            "search_history": list(self.search_history[:15]),
            "last_engine_update": self.last_engine_update,
        }

    @classmethod
    def from_dict(cls, data: dict) -> AppSettings:
        def safe_enum(enum_cls, val, fallback):
            try:
                return enum_cls(val)
            except Exception:
                return fallback

        raw_hist = data.get("search_history")
        history = [str(x).strip() for x in raw_hist if str(x).strip()][:15] if isinstance(raw_hist, list) else []

        return cls(
            default_format=safe_enum(AudioFormat, data.get("default_format"), AudioFormat.MP3),
            default_quality=safe_enum(AudioQuality, data.get("default_quality"), AudioQuality.KBPS_320),
            embed_thumbnail=bool(data.get("embed_thumbnail", True)),
            crop_thumbnail_square=bool(data.get("crop_thumbnail_square", True)),
            embed_metadata=bool(data.get("embed_metadata", True)),
            fetch_lyrics=bool(data.get("fetch_lyrics", False)),
            playlist_subfolder=bool(data.get("playlist_subfolder", True)),
            number_playlist_tracks=bool(data.get("number_playlist_tracks", True)),
            skip_duplicates=bool(data.get("skip_duplicates", True)),
            clipboard_watch=bool(data.get("clipboard_watch", False)),
            close_to_tray=bool(data.get("close_to_tray", True)),
            cookies_file=str(data.get("cookies_file", "")),
            cookies_browser=str(data.get("cookies_browser", "")),
            language=safe_enum(AppLanguage, data.get("language"), AppLanguage.KHMER),
            theme_mode=safe_enum(ThemeMode, data.get("theme_mode"), ThemeMode.SYSTEM),
            output_dir=str(data.get("output_dir") or default_music_dir()),
            max_concurrent_downloads=clamp_concurrency(data.get("max_concurrent_downloads", 3)),
            search_history=history,
            last_engine_update=str(data.get("last_engine_update", "")),
        )


_ILLEGAL_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_MULTISPACE = re.compile(r"\s+")


def format_duration(seconds: int | float) -> str:
    sec = int(seconds or 0)
    if sec <= 0:
        return ""
    hrs, rem = divmod(sec, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def format_file_size(num_bytes: int | float) -> str:
    b = int(num_bytes or 0)
    if b <= 0:
        return ""
    kb = b / 1024.0
    mb = kb / 1024.0
    if mb >= 1.0:
        return f"{mb:.1f} MB"
    if kb >= 1.0:
        return f"{kb:.0f} KB"
    return f"{b} B"


def sanitize_filename(raw: str) -> str:
    cleaned = _ILLEGAL_CHARS.sub(" ", raw or "")
    cleaned = _MULTISPACE.sub(" ", cleaned).strip(" .")
    cleaned = cleaned[:120].strip(" .")
    return cleaned or f"track_{int(time.time())}"

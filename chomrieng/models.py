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
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MediaMode(str, Enum):
    AUDIO = "audio"
    VIDEO = "video"
    FILE = "file"


class VideoFormat(str, Enum):
    MP4 = "mp4"
    MKV = "mkv"
    WEBM = "webm"

    @property
    def label(self) -> str:
        return self.value.upper()


class VideoQuality(str, Enum):
    BEST = "best"
    P2160 = "2160"
    P1440 = "1440"
    P1080 = "1080"
    P720 = "720"
    P480 = "480"
    P360 = "360"

    @property
    def label(self) -> str:
        return {
            VideoQuality.BEST: "Best Available",
            VideoQuality.P2160: "4K (2160p)",
            VideoQuality.P1440: "2K (1440p)",
            VideoQuality.P1080: "Full HD (1080p)",
            VideoQuality.P720: "HD (720p)",
            VideoQuality.P480: "SD (480p)",
            VideoQuality.P360: "360p",
        }[self]

    @property
    def short_label(self) -> str:
        if self == VideoQuality.BEST:
            return "Best"
        if self == VideoQuality.P2160:
            return "4K"
        if self == VideoQuality.P1440:
            return "2K"
        return f"{self.value}p"


class FileCategory(str, Enum):
    ALL = "all"
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"
    ARCHIVE = "archive"
    PROGRAM = "program"
    OTHER = "other"


class PostAction(str, Enum):
    NONE = "none"
    SLEEP = "sleep"
    SHUTDOWN = "shutdown"


@dataclass
class FormatOption:
    format_id: str
    label: str
    ext: str
    height: int = 0
    fps: float = 0.0
    filesize_bytes: int = 0
    has_video: bool = True
    has_audio: bool = True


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
    site_name: str = ""
    is_direct_file: bool = False
    referer: str = ""
    user_agent: str = ""
    cookie_header: str = ""
    origin: str = ""


@dataclass
class PlaylistInfo:
    id: str
    title: str
    author: str
    url: str
    thumbnail_url: str = ""
    tracks: list[TrackItem] = field(default_factory=list)


@dataclass
class WatchedPlaylist:
    id: str
    title: str
    url: str
    last_synced: float = 0.0
    known_count: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> WatchedPlaylist:
        return cls(
            id=str(data.get("id") or data.get("url") or str(uuid.uuid4())),
            title=str(data.get("title") or "Playlist"),
            url=str(data.get("url") or ""),
            last_synced=float(data.get("last_synced", 0.0) or 0.0),
            known_count=int(data.get("known_count", 0) or 0),
        )


@dataclass
class DownloadTask:
    track: TrackItem
    format: AudioFormat = AudioFormat.MP3
    quality: AudioQuality = AudioQuality.KBPS_320
    media_mode: MediaMode = MediaMode.AUDIO
    video_format: VideoFormat = VideoFormat.MP4
    video_quality: VideoQuality = VideoQuality.P1080
    custom_format_id: str = ""
    download_subtitles: bool = False
    subtitle_lang: str = "km,en"
    embed_subtitles: bool = True
    direct_connections: int = 4
    embed_thumbnail: bool = True
    crop_thumbnail_square: bool = True
    embed_metadata: bool = True
    fetch_lyrics: bool = False
    normalize_audio: bool = False
    filename_template: str = "{artist} - {title}"
    playlist_title: str = ""
    playlist_index: int = 0
    playlist_subfolder: bool = True
    number_playlist_tracks: bool = True
    output_dir: str = ""
    cookies_file: str = ""
    cookies_browser: str = ""
    speed_limit: str = ""
    proxy_url: str = ""
    custom_ytdlp_args: str = ""
    trim_start: str = ""
    trim_end: str = ""
    referer: str = ""
    user_agent: str = ""
    cookie_header: str = ""
    origin: str = ""
    sponsorblock_remove: bool = False
    use_impersonate: bool = True
    site_subfolder: bool = True
    gallery_dl_fallback: bool = True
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
    category: str = "audio"
    downloaded_at: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> DownloadedTrack:
        fp = str(data.get("file_path", ""))
        cat = str(data.get("category") or "").strip()
        if not cat:
            cat = classify_file_category(fp or data.get("format", "mp3")).value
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
            file_path=fp,
            lyrics_path=data.get("lyrics_path", ""),
            file_size_bytes=int(data.get("file_size_bytes", 0) or 0),
            category=cat,
            downloaded_at=float(data.get("downloaded_at", time.time())),
        )


def default_music_dir() -> str:
    return str(Path.home() / "Music" / "KHUN")


def default_videos_dir() -> str:
    return str(Path.home() / "Videos" / "KHUN")


def default_downloads_root() -> str:
    return str(Path.home() / "Downloads" / "KHUN")


_VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".flv", ".ts", ".m4v", "mp4", "mkv", "webm"}
_AUDIO_EXTS = {".mp3", ".m4a", ".flac", ".opus", ".ogg", ".wav", ".aac", "mp3", "m4a", "flac", "opus"}
_DOC_EXTS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".epub"}
_ARCHIVE_EXTS = {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"}
_PROGRAM_EXTS = {".exe", ".msi", ".apk", ".dmg", ".deb", ".rpm", ".appimage"}
_DIRECT_EXTS = _DOC_EXTS | _ARCHIVE_EXTS | _PROGRAM_EXTS | {".mp4", ".mkv", ".webm", ".mov", ".mp3", ".m4a", ".flac", ".wav", ".png", ".jpg", ".jpeg", ".gif"}


def classify_file_category(name_or_ext: str) -> FileCategory:
    low = (name_or_ext or "").lower().strip()
    ext = Path(low).suffix if "." in low else low
    if ext in _VIDEO_EXTS:
        return FileCategory.VIDEO
    if ext in _AUDIO_EXTS:
        return FileCategory.AUDIO
    if ext in _DOC_EXTS:
        return FileCategory.DOCUMENT
    if ext in _ARCHIVE_EXTS:
        return FileCategory.ARCHIVE
    if ext in _PROGRAM_EXTS:
        return FileCategory.PROGRAM
    return FileCategory.OTHER


def is_direct_file_url(url: str) -> bool:
    import urllib.parse

    try:
        parsed = urllib.parse.urlparse((url or "").strip())
    except Exception:
        return False
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    host = (parsed.hostname or "").lower()
    # Skip known streaming site hosts (let yt-dlp extractors handle them)
    streaming_hosts = (
        "youtube.com", "youtu.be", "tiktok.com", "facebook.com", "fb.watch",
        "instagram.com", "twitter.com", "x.com", "vimeo.com", "reddit.com",
        "dailymotion.com", "bilibili.com", "twitch.tv", "soundcloud.com",
    )
    if any(h in host for h in streaming_hosts):
        return False
    ext = Path(urllib.parse.unquote(parsed.path)).suffix.lower()
    return ext in _DIRECT_EXTS


def clamp_concurrency(value: object, default: int = 3) -> int:
    try:
        n = int(value)  # type: ignore[arg-type]
    except Exception:
        n = default
    return max(1, min(5, n))


def clamp_connections(value: object, default: int = 4) -> int:
    try:
        n = int(value)  # type: ignore[arg-type]
    except Exception:
        n = default
    return max(1, min(8, n))


def site_subfolder_for_url(url: str, site_name: str = "") -> str:
    import urllib.parse

    hint = f"{site_name} {url}".lower()
    mapping = (
        ("youtube", "YouTube"),
        ("youtu.be", "YouTube"),
        ("tiktok", "TikTok"),
        ("facebook", "Facebook"),
        ("fb.watch", "Facebook"),
        ("instagram", "Instagram"),
        ("twitter", "X-Twitter"),
        ("x.com", "X-Twitter"),
        ("vimeo", "Vimeo"),
        ("bilibili", "Bilibili"),
        ("reddit", "Reddit"),
        ("dailymotion", "Dailymotion"),
        ("twitch", "Twitch"),
        ("soundcloud", "SoundCloud"),
    )
    for key, label in mapping:
        if key in hint:
            return label
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        if host:
            return sanitize_filename(host.split(".")[0].title())
    except Exception:
        pass
    return ""


@dataclass
class AppSettings:
    default_format: AudioFormat = AudioFormat.MP3
    default_quality: AudioQuality = AudioQuality.KBPS_320
    default_media_mode: MediaMode = MediaMode.VIDEO
    default_video_format: VideoFormat = VideoFormat.MP4
    default_video_quality: VideoQuality = VideoQuality.P1080
    download_subtitles: bool = False
    subtitle_lang: str = "km,en"
    embed_subtitles: bool = True
    direct_connections: int = 4
    schedule_time: str = ""
    post_action: PostAction = PostAction.NONE
    embed_thumbnail: bool = True
    crop_thumbnail_square: bool = True
    embed_metadata: bool = True
    fetch_lyrics: bool = False
    normalize_audio: bool = False
    filename_template: str = "{artist} - {title}"
    playlist_subfolder: bool = True
    site_subfolder_rules: bool = True
    number_playlist_tracks: bool = True
    skip_duplicates: bool = True
    export_m3u8: bool = True
    clipboard_watch: bool = True
    close_to_tray: bool = True
    sponsorblock_enabled: bool = False
    impersonate_enabled: bool = True
    gallery_dl_fallback: bool = True
    ytdlp_channel: str = "stable"
    browser_bridge_enabled: bool = True
    browser_bridge_port: int = 17890
    bridge_token: str = ""
    bridge_ask_before_download: bool = True
    playlist_max_items: int = 0
    playlist_date_after: str = ""
    adblock_enabled: bool = True
    adblock_popup_shield: bool = True
    adblock_whitelist: list[str] = field(default_factory=list)
    browser_bookmarks: list[dict[str, str]] = field(default_factory=list)
    browser_history: list[dict[str, str]] = field(default_factory=list)
    auto_check_updates: bool = True
    auto_update_ytdlp: bool = True
    auto_update_adblock: bool = True
    skipped_version: str = ""
    last_update_check_ts: float = 0.0
    auto_start_windows: bool = False
    auto_retry_count: int = 3
    adblock_custom_rules: str = ""
    rss_watch_feeds: list[str] = field(default_factory=list)
    bg_download_updates: bool = False
    bandwidth_schedule_enabled: bool = False
    bw_day_limit: str = "2M"
    bw_day_start: str = "08:00"
    bw_day_end: str = "23:00"
    ui_font_scale: float = 1.0
    cookies_file: str = ""
    cookies_browser: str = ""
    speed_limit: str = ""
    proxy_url: str = ""
    custom_ytdlp_args: str = ""
    language: AppLanguage = AppLanguage.KHMER
    theme_mode: ThemeMode = ThemeMode.SYSTEM
    output_dir: str = field(default_factory=default_music_dir)
    video_output_dir: str = field(default_factory=default_videos_dir)
    downloads_output_dir: str = field(default_factory=default_downloads_root)
    max_concurrent_downloads: int = 3
    search_history: list[str] = field(default_factory=list)
    watched_playlists: list[WatchedPlaylist] = field(default_factory=list)
    last_engine_update: str = ""

    def to_dict(self) -> dict:
        return {
            "default_format": self.default_format.value,
            "default_quality": self.default_quality.value,
            "default_media_mode": self.default_media_mode.value,
            "default_video_format": self.default_video_format.value,
            "default_video_quality": self.default_video_quality.value,
            "download_subtitles": self.download_subtitles,
            "subtitle_lang": self.subtitle_lang,
            "embed_subtitles": self.embed_subtitles,
            "direct_connections": clamp_connections(self.direct_connections),
            "schedule_time": self.schedule_time,
            "post_action": self.post_action.value,
            "embed_thumbnail": self.embed_thumbnail,
            "crop_thumbnail_square": self.crop_thumbnail_square,
            "embed_metadata": self.embed_metadata,
            "fetch_lyrics": self.fetch_lyrics,
            "normalize_audio": self.normalize_audio,
            "filename_template": self.filename_template,
            "playlist_subfolder": self.playlist_subfolder,
            "site_subfolder_rules": self.site_subfolder_rules,
            "number_playlist_tracks": self.number_playlist_tracks,
            "skip_duplicates": self.skip_duplicates,
            "export_m3u8": self.export_m3u8,
            "clipboard_watch": self.clipboard_watch,
            "close_to_tray": self.close_to_tray,
            "sponsorblock_enabled": self.sponsorblock_enabled,
            "impersonate_enabled": self.impersonate_enabled,
            "gallery_dl_fallback": self.gallery_dl_fallback,
            "ytdlp_channel": self.ytdlp_channel if self.ytdlp_channel in ("stable", "nightly") else "stable",
            "browser_bridge_enabled": self.browser_bridge_enabled,
            "browser_bridge_port": max(1024, min(65535, int(self.browser_bridge_port or 17890))),
            "bridge_token": self.bridge_token,
            "bridge_ask_before_download": self.bridge_ask_before_download,
            "playlist_max_items": max(0, int(self.playlist_max_items or 0)),
            "playlist_date_after": self.playlist_date_after,
            "adblock_enabled": self.adblock_enabled,
            "adblock_popup_shield": self.adblock_popup_shield,
            "adblock_whitelist": list(self.adblock_whitelist[:200]),
            "browser_bookmarks": list(self.browser_bookmarks[:50]),
            "browser_history": list(self.browser_history[:200]),
            "auto_check_updates": self.auto_check_updates,
            "auto_update_ytdlp": self.auto_update_ytdlp,
            "auto_update_adblock": self.auto_update_adblock,
            "skipped_version": self.skipped_version,
            "last_update_check_ts": float(self.last_update_check_ts or 0.0),
            "auto_start_windows": self.auto_start_windows,
            "auto_retry_count": max(0, min(5, int(self.auto_retry_count))),
            "adblock_custom_rules": self.adblock_custom_rules,
            "rss_watch_feeds": list(self.rss_watch_feeds[:50]),
            "bg_download_updates": self.bg_download_updates,
            "bandwidth_schedule_enabled": self.bandwidth_schedule_enabled,
            "bw_day_limit": self.bw_day_limit,
            "bw_day_start": self.bw_day_start,
            "bw_day_end": self.bw_day_end,
            "ui_font_scale": max(0.85, min(1.35, float(self.ui_font_scale or 1.0))),
            "cookies_file": self.cookies_file,
            "cookies_browser": self.cookies_browser,
            "speed_limit": self.speed_limit,
            "proxy_url": self.proxy_url,
            "custom_ytdlp_args": self.custom_ytdlp_args,
            "language": self.language.value,
            "theme_mode": self.theme_mode.value,
            "output_dir": self.output_dir,
            "video_output_dir": self.video_output_dir,
            "downloads_output_dir": self.downloads_output_dir,
            "max_concurrent_downloads": clamp_concurrency(self.max_concurrent_downloads),
            "search_history": list(self.search_history[:15]),
            "watched_playlists": [p.to_dict() for p in self.watched_playlists],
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

        raw_wl = data.get("adblock_whitelist")
        wl = [str(x).strip().lower() for x in raw_wl if str(x).strip()][:200] if isinstance(raw_wl, list) else []

        raw_bm = data.get("browser_bookmarks")
        bms = (
            [{"title": str(x.get("title") or ""), "url": str(x.get("url") or "")} for x in raw_bm if isinstance(x, dict) and x.get("url")][:50]
            if isinstance(raw_bm, list)
            else []
        )

        raw_bh = data.get("browser_history")
        bhist = (
            [{"title": str(x.get("title") or ""), "url": str(x.get("url") or "")} for x in raw_bh if isinstance(x, dict) and x.get("url")][:200]
            if isinstance(raw_bh, list)
            else []
        )

        raw_rss = data.get("rss_watch_feeds")
        rss_feeds = [str(x).strip() for x in raw_rss if str(x).strip().startswith(("http://", "https://"))][:50] if isinstance(raw_rss, list) else []

        raw_watch = data.get("watched_playlists")
        watched = (
            [WatchedPlaylist.from_dict(x) for x in raw_watch if isinstance(x, dict) and x.get("url")]
            if isinstance(raw_watch, list)
            else []
        )

        ch = str(data.get("ytdlp_channel") or "stable").lower()
        if ch not in ("stable", "nightly"):
            ch = "stable"

        try:
            port = int(data.get("browser_bridge_port") or 17890)
        except Exception:
            port = 17890
        port = max(1024, min(65535, port))

        try:
            pl_max = max(0, int(data.get("playlist_max_items") or 0))
        except Exception:
            pl_max = 0

        try:
            retry_n = max(0, min(5, int(data.get("auto_retry_count", 3))))
        except Exception:
            retry_n = 3

        try:
            last_upd_ts = float(data.get("last_update_check_ts") or 0.0)
        except Exception:
            last_upd_ts = 0.0

        try:
            fscale = max(0.85, min(1.35, float(data.get("ui_font_scale") or 1.0)))
        except Exception:
            fscale = 1.0

        return cls(
            default_format=safe_enum(AudioFormat, data.get("default_format"), AudioFormat.MP3),
            default_quality=safe_enum(AudioQuality, data.get("default_quality"), AudioQuality.KBPS_320),
            default_media_mode=safe_enum(MediaMode, data.get("default_media_mode"), MediaMode.VIDEO),
            default_video_format=safe_enum(VideoFormat, data.get("default_video_format"), VideoFormat.MP4),
            default_video_quality=safe_enum(VideoQuality, data.get("default_video_quality"), VideoQuality.P1080),
            download_subtitles=bool(data.get("download_subtitles", False)),
            subtitle_lang=str(data.get("subtitle_lang") or "km,en"),
            embed_subtitles=bool(data.get("embed_subtitles", True)),
            direct_connections=clamp_connections(data.get("direct_connections", 4)),
            schedule_time=str(data.get("schedule_time", "")),
            post_action=safe_enum(PostAction, data.get("post_action"), PostAction.NONE),
            embed_thumbnail=bool(data.get("embed_thumbnail", True)),
            crop_thumbnail_square=bool(data.get("crop_thumbnail_square", True)),
            embed_metadata=bool(data.get("embed_metadata", True)),
            fetch_lyrics=bool(data.get("fetch_lyrics", False)),
            normalize_audio=bool(data.get("normalize_audio", False)),
            filename_template=str(data.get("filename_template") or "{artist} - {title}"),
            playlist_subfolder=bool(data.get("playlist_subfolder", True)),
            site_subfolder_rules=bool(data.get("site_subfolder_rules", True)),
            number_playlist_tracks=bool(data.get("number_playlist_tracks", True)),
            skip_duplicates=bool(data.get("skip_duplicates", True)),
            export_m3u8=bool(data.get("export_m3u8", True)),
            clipboard_watch=bool(data.get("clipboard_watch", True)),
            close_to_tray=bool(data.get("close_to_tray", True)),
            sponsorblock_enabled=bool(data.get("sponsorblock_enabled", False)),
            impersonate_enabled=bool(data.get("impersonate_enabled", True)),
            gallery_dl_fallback=bool(data.get("gallery_dl_fallback", True)),
            ytdlp_channel=ch,
            browser_bridge_enabled=bool(data.get("browser_bridge_enabled", True)),
            browser_bridge_port=port,
            bridge_token=str(data.get("bridge_token") or ""),
            bridge_ask_before_download=bool(data.get("bridge_ask_before_download", True)),
            playlist_max_items=pl_max,
            playlist_date_after=str(data.get("playlist_date_after") or "").strip(),
            adblock_enabled=bool(data.get("adblock_enabled", True)),
            adblock_popup_shield=bool(data.get("adblock_popup_shield", True)),
            adblock_whitelist=wl,
            browser_bookmarks=bms,
            browser_history=bhist,
            auto_check_updates=bool(data.get("auto_check_updates", True)),
            auto_update_ytdlp=bool(data.get("auto_update_ytdlp", True)),
            auto_update_adblock=bool(data.get("auto_update_adblock", True)),
            skipped_version=str(data.get("skipped_version") or "").strip(),
            last_update_check_ts=last_upd_ts,
            auto_start_windows=bool(data.get("auto_start_windows", False)),
            auto_retry_count=retry_n,
            adblock_custom_rules=str(data.get("adblock_custom_rules") or ""),
            rss_watch_feeds=rss_feeds,
            bg_download_updates=bool(data.get("bg_download_updates", False)),
            bandwidth_schedule_enabled=bool(data.get("bandwidth_schedule_enabled", False)),
            bw_day_limit=str(data.get("bw_day_limit") or "2M").strip(),
            bw_day_start=str(data.get("bw_day_start") or "08:00").strip(),
            bw_day_end=str(data.get("bw_day_end") or "23:00").strip(),
            ui_font_scale=fscale,
            cookies_file=str(data.get("cookies_file", "")),
            cookies_browser=str(data.get("cookies_browser", "")),
            speed_limit=str(data.get("speed_limit", "")),
            proxy_url=str(data.get("proxy_url", "")),
            custom_ytdlp_args=str(data.get("custom_ytdlp_args", "")),
            language=safe_enum(AppLanguage, data.get("language"), AppLanguage.KHMER),
            theme_mode=safe_enum(ThemeMode, data.get("theme_mode"), ThemeMode.SYSTEM),
            output_dir=str(data.get("output_dir") or default_music_dir()),
            video_output_dir=str(data.get("video_output_dir") or default_videos_dir()),
            downloads_output_dir=str(data.get("downloads_output_dir") or default_downloads_root()),
            max_concurrent_downloads=clamp_concurrency(data.get("max_concurrent_downloads", 3)),
            search_history=history,
            watched_playlists=watched,
            last_engine_update=str(data.get("last_engine_update", "")),
        )


_ILLEGAL_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_MULTISPACE = re.compile(r"\s+")
_FUZZY_NOISE_RE = re.compile(
    r"\s*[\(\[](?:official\s*(?:music\s*)?(?:video|audio|mv|lyric|lyrics)|lyrics?|mv|hd|4k|audio|visualizer|color\s*coded)[^\)\]]*[\)\]]",
    re.IGNORECASE,
)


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


def parse_time_seconds(text: str) -> int | None:
    """Parse '90', '1:30', or '1:02:03' into seconds, or None if blank/invalid."""
    raw = (text or "").strip()
    if not raw:
        return None
    parts = raw.split(":")
    try:
        if len(parts) == 1:
            val = int(float(parts[0]))
            return val if val >= 0 else None
        if len(parts) == 2:
            mins, secs = int(parts[0]), int(float(parts[1]))
            return mins * 60 + secs if mins >= 0 and secs >= 0 else None
        if len(parts) == 3:
            hrs, mins, secs = int(parts[0]), int(parts[1]), int(float(parts[2]))
            return hrs * 3600 + mins * 60 + secs if hrs >= 0 and mins >= 0 and secs >= 0 else None
    except ValueError:
        return None
    return None


def parse_speed_limit_bytes(text: str) -> int | None:
    """Parse speed strings like '2M', '500K', '1.5MB/s' into bytes/sec."""
    raw = (text or "").strip().upper().replace("/S", "").replace("B", "").strip()
    if not raw:
        return None
    mult = 1
    if raw.endswith("K"):
        mult = 1024
        raw = raw[:-1].strip()
    elif raw.endswith("M"):
        mult = 1024 * 1024
        raw = raw[:-1].strip()
    elif raw.endswith("G"):
        mult = 1024 * 1024 * 1024
        raw = raw[:-1].strip()
    try:
        val = float(raw)
        return int(val * mult) if val > 0 else None
    except ValueError:
        return None


def render_filename_template(
    template: str,
    title: str,
    artist: str = "",
    album: str = "",
    index: int = 0,
) -> str:
    """Safely render user filename templates like '{artist} - {title}' or '{index} - {title}'."""
    tmpl = (template or "{artist} - {title}").strip()
    clean_title = (title or "track").strip()
    clean_artist = (artist or "").strip()
    clean_album = (album or "").strip()
    idx_str = f"{index:02d}" if index > 0 else ""

    # Avoid duplicating artist if template starts with {artist} - {title} and artist is already in title
    if "{artist}" in tmpl and clean_artist and clean_artist.lower() in clean_title.lower():
        if tmpl.replace(" ", "") == "{artist}-{title}":
            return sanitize_filename(clean_title)

    out = tmpl.replace("{title}", clean_title)
    out = out.replace("{artist}", clean_artist or "Unknown")
    out = out.replace("{album}", clean_album or "Unknown")
    out = out.replace("{index}", idx_str)
    out = re.sub(r"^\s*[-_]+\s*", "", out)
    out = re.sub(r"\s*[-_]+\s*$", "", out)
    return sanitize_filename(out)


def _norm_key(text: str) -> str:
    t = _FUZZY_NOISE_RE.sub("", text or "")
    t = re.sub(r"\s*-\s*topic$", "", t, flags=re.IGNORECASE)
    t = re.sub(r"[^\w\u1780-\u17FF]+", " ", t.lower()).strip()
    return t


def is_fuzzy_duplicate(
    title: str,
    artist: str,
    duration_sec: int,
    existing: list[DownloadedTrack],
    source_id: str = "",
) -> bool:
    """Detect duplicates by exact source_id OR normalized (title, artist, ~duration)."""
    for tr in existing:
        if source_id and tr.source_id and tr.source_id == source_id:
            return True
    nt = _norm_key(title)
    na = _norm_key(artist)
    if not nt:
        return False
    for tr in existing:
        et = _norm_key(tr.title)
        ea = _norm_key(tr.artist)
        if et != nt:
            continue
        artist_ok = (not na) or (not ea) or (na in ea) or (ea in na)
        dur_ok = (duration_sec <= 0) or (tr.duration_sec <= 0) or abs(duration_sec - tr.duration_sec) <= 5
        if artist_ok and dur_ok:
            return True
    return False

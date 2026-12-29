from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

from .direct_dl import DirectDownloadPaused, download_direct_file, probe_direct_url
from .lyrics import save_lrc_for_audio
from .models import (
    AudioFormat,
    DownloadedTrack,
    DownloadTask,
    FormatOption,
    MediaMode,
    PlaylistInfo,
    SearchFilter,
    TrackItem,
    VideoQuality,
    default_downloads_root,
    default_music_dir,
    default_videos_dir,
    format_duration,
    format_file_size,
    is_direct_file_url,
    parse_speed_limit_bytes,
    parse_time_seconds,
    render_filename_template,
    sanitize_filename,
    site_subfolder_for_url,
)

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
_URL_RE = re.compile(r"(?:https?://)?(?:www\.|music\.|m\.)?(?:youtube\.com|youtu\.be)/\S+", re.IGNORECASE)
_HTTP_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_LIST_RE = re.compile(r"[?&]list=([^&#]+)")
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_DEST_LOCK = threading.Lock()


class DownloadCancelled(Exception):
    """Raised when the user cancels or pauses an active download."""


def _candidate_bin_dirs() -> list[Path]:
    dirs: list[Path] = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            dirs.append(Path(meipass) / "bin")
            dirs.append(Path(meipass))
        exe_dir = Path(sys.executable).resolve().parent
        dirs.append(exe_dir / "bin")
        dirs.append(exe_dir)
    else:
        root = Path(__file__).resolve().parent.parent
        dirs.append(root / "bin")
    return dirs


def find_ffmpeg_dir() -> str | None:
    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    for folder in _candidate_bin_dirs():
        if (folder / exe_name).is_file():
            return str(folder)
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return str(Path(system_ffmpeg).parent)
    return None


def find_js_runtimes() -> dict[str, dict]:
    deno_name = "deno.exe" if sys.platform == "win32" else "deno"
    for folder in _candidate_bin_dirs():
        candidate = folder / deno_name
        if candidate.is_file():
            return {"deno": {"path": str(candidate)}}
    system_deno = shutil.which("deno")
    if system_deno:
        return {"deno": {"path": system_deno}}
    system_node = shutil.which("node")
    if system_node:
        return {"node": {"path": system_node}}
    return {}


def sidecar_ytdlp_path() -> Path:
    from .storage import app_data_dir

    bin_name = "yt-dlp.exe" if sys.platform == "win32" else "yt-dlp"
    folder = app_data_dir() / "bin"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / bin_name


def get_sidecar_ytdlp_version() -> str:
    exe = sidecar_ytdlp_path()
    if not exe.is_file():
        return ""
    try:
        kwargs: dict = {"capture_output": True, "text": True, "timeout": 8, "check": False}
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run([str(exe), "--version"], **kwargs)
        if res.returncode == 0:
            return (res.stdout or "").strip()
    except Exception:
        pass
    return ""


def update_sidecar_ytdlp(channel: str = "stable") -> tuple[Path, str]:
    """Download latest official yt-dlp binary (stable or nightly) into user app data folder."""
    import os
    import requests

    is_nightly = (channel or "").lower() == "nightly"
    repo = "yt-dlp/yt-dlp-nightly-builds" if is_nightly else "yt-dlp/yt-dlp"
    asset_name = "yt-dlp.exe" if sys.platform == "win32" else "yt-dlp"
    url = f"https://github.com/{repo}/releases/latest/download/{asset_name}"
    dest = sidecar_ytdlp_path()
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    with requests.get(url, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        with tmp.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=128 * 1024):
                if chunk:
                    fh.write(chunk)
    tmp.replace(dest)
    if sys.platform != "win32":
        os.chmod(dest, 0o755)
    ver = get_sidecar_ytdlp_version() or channel
    return dest, ver


def record_live_stream(
    url: str,
    output_dir: str | Path,
    cancel_event: threading.Event,
    title: str = "live_stream",
    referer: str = "",
    user_agent: str = "",
) -> tuple[str, int]:
    """Record a live HLS/HTTP video stream cleanly into a playable fragmented MP4 until cancelled."""
    import time as _time

    ffmpeg_loc = find_ffmpeg_dir()
    if not ffmpeg_loc:
        raise RuntimeError("FFmpeg not found.")
    ffmpeg_exe = str(Path(ffmpeg_loc) / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"))
    out_folder = Path(output_dir)
    out_folder.mkdir(parents=True, exist_ok=True)
    stem = sanitize_filename(f"{title}_{_time.strftime('%Y%m%d_%H%M%S')}")
    dest = _unique_destination(out_folder, stem, "mp4")

    cmd = [ffmpeg_exe, "-y"]
    headers_lines: list[str] = []
    if referer.strip():
        headers_lines.append(f"Referer: {referer.strip()}")
    if user_agent.strip():
        headers_lines.append(f"User-Agent: {user_agent.strip()}")
    if headers_lines:
        cmd.extend(["-headers", "\r\n".join(headers_lines) + "\r\n"])
    cmd.extend([
        "-i", url,
        "-c", "copy",
        "-bsf:a", "aac_adtstoasc",
        "-movflags", "+frag_keyframe+empty_moov+default_base_moof",
        str(dest),
    ])
    kwargs: dict = {
        "stdin": subprocess.PIPE,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.PIPE,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(cmd, **kwargs)
    try:
        while proc.poll() is None:
            if cancel_event.wait(0.35):
                try:
                    if proc.stdin:
                        proc.stdin.write(b"q\n")
                        proc.stdin.flush()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                break
    finally:
        if proc.stdin:
            try:
                proc.stdin.close()
            except Exception:
                pass
    if not dest.is_file() or dest.stat().st_size == 0:
        raise RuntimeError("No live video data was captured.")
    return str(dest), dest.stat().st_size


def extract_url(text: str) -> str | None:
    raw = (text or "").strip()
    if not raw:
        return None
    match = _HTTP_URL_RE.search(raw) or _URL_RE.search(raw)
    if not match:
        return None
    url = match.group(0).rstrip(".,);]>\"'")
    if not url.lower().startswith(("http://", "https://")):
        url = f"https://{url}"
    return url


def extract_all_urls(text: str) -> list[str]:
    """Extract all unique HTTP/HTTPS URLs from multi-line or dropped text."""
    if not text:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for token in re.split(r"[\s\r\n]+", text):
        url = extract_url(token)
        if url and url.lower().startswith(("http://", "https://")):
            if url not in seen:
                seen.add(url)
                found.append(url)
    return found


def normalize_url(text: str) -> str | None:
    return extract_url(text)


def is_url(input_text: str) -> bool:
    return extract_url(input_text) is not None


def extract_video_id(url: str) -> str | None:
    cleaned = extract_url(url) or (url or "").strip()
    try:
        parsed = urllib.parse.urlparse(cleaned)
    except Exception:
        return None
    host = (parsed.hostname or "").lower()
    if host.endswith("youtu.be"):
        vid = parsed.path.strip("/").split("/")[0]
        return vid if _VIDEO_ID_RE.match(vid) else None
    if "youtube.com" in host:
        qs = urllib.parse.parse_qs(parsed.query)
        if "v" in qs and qs["v"] and _VIDEO_ID_RE.match(qs["v"][0]):
            return qs["v"][0]
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in ("shorts", "embed", "live", "v"):
            if _VIDEO_ID_RE.match(parts[1]):
                return parts[1]
    return None


def is_playlist_url(url: str) -> bool:
    cleaned = extract_url(url) or (url or "").strip()
    lower = cleaned.lower()
    if "/playlist?" in lower or "/playlist&" in lower:
        return True
    match = _LIST_RE.search(cleaned)
    if not match:
        return False
    list_id = match.group(1)
    has_video = extract_video_id(cleaned) is not None
    if has_video and list_id.startswith(("RD", "LL", "UL")):
        return False
    return bool(list_id)


def _fetch_oembed(video_url: str) -> TrackItem | None:
    vid = extract_video_id(video_url)
    if not vid:
        return None
    try:
        target = (
            "https://www.youtube.com/oembed?url="
            + urllib.parse.quote(f"https://music.youtube.com/watch?v={vid}", safe="")
            + "&format=json"
        )
        req = urllib.request.Request(
            target,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        title = str(data.get("title") or "").strip()
        if not title:
            return None
        author = str(data.get("author_name") or "YouTube Music").strip()
        thumb = str(data.get("thumbnail_url") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg")
        return TrackItem(
            id=vid,
            title=title,
            artist=author,
            thumbnail_url=thumb,
            url=f"https://music.youtube.com/watch?v={vid}",
            is_playlist=False,
        )
    except Exception:
        return None


def _unique_destination(folder: Path, base_name: str, ext: str) -> Path:
    candidate = folder / f"{base_name}.{ext}"
    index = 1
    while candidate.exists():
        candidate = folder / f"{base_name} ({index}).{ext}"
        index += 1
    return candidate


def _clean_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text or "").strip()


def apply_cookie_opts(opts: dict, cookies_file: str = "", cookies_browser: str = "") -> None:
    if cookies_file and Path(cookies_file).is_file():
        opts["cookiefile"] = cookies_file
    elif cookies_browser:
        opts["cookiesfrombrowser"] = (cookies_browser.lower().strip(),)


def apply_header_opts(
    opts: dict,
    referer: str = "",
    user_agent: str = "",
    origin: str = "",
    cookie_header: str = "",
    url: str = "",
) -> None:
    from .site_rules import merge_headers_for_url

    hdrs: dict[str, str] = dict(opts.get("http_headers") or {})
    explicit: dict[str, str] = {}
    if referer and referer.strip():
        explicit["Referer"] = referer.strip()
    if user_agent and user_agent.strip():
        explicit["User-Agent"] = user_agent.strip()
    if origin and origin.strip():
        explicit["Origin"] = origin.strip()
    if cookie_header and cookie_header.strip():
        explicit["Cookie"] = cookie_header.strip()
    if url:
        hdrs.update(merge_headers_for_url(url, explicit))
    else:
        hdrs.update(explicit)
    if hdrs:
        opts["http_headers"] = hdrs


def is_impersonate_available() -> bool:
    try:
        import curl_cffi  # noqa: F401
        return True
    except Exception:
        return False


def apply_impersonate_opts(opts: dict, enabled: bool = True) -> None:
    if not enabled or not is_impersonate_available():
        return
    try:
        from yt_dlp.networking.impersonate import ImpersonateTarget
        opts["impersonate"] = ImpersonateTarget.from_str("chrome")
    except Exception:
        pass


def parse_hls_variants_text(text: str, base_url: str = "") -> list[FormatOption]:
    """Parse an HLS master playlist (#EXT-X-STREAM-INF) into sorted FormatOption items."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    variants: list[FormatOption] = []
    seen_heights: set[int] = set()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#EXT-X-STREAM-INF:"):
            attrs = line.split(":", 1)[1]
            res_m = re.search(r"RESOLUTION=\s*(\d+)x(\d+)", attrs, re.IGNORECASE)
            bw_m = re.search(r"BANDWIDTH=\s*(\d+)", attrs, re.IGNORECASE)
            height = int(res_m.group(2)) if res_m else 0
            bw = int(bw_m.group(1)) if bw_m else 0
            next_url = ""
            if i + 1 < len(lines) and not lines[i + 1].startswith("#"):
                next_url = urllib.parse.urljoin(base_url, lines[i + 1]) if base_url else lines[i + 1]
                i += 1
            if height > 0 and height not in seen_heights and next_url:
                seen_heights.add(height)
                mbps = f" • {bw / 1_000_000:.1f} Mbps" if bw >= 100_000 else ""
                variants.append(
                    FormatOption(
                        format_id=f"hls:{next_url}",
                        label=f"{height}p (HLS M3U8){mbps}",
                        ext="mp4",
                        height=height,
                        has_video=True,
                        has_audio=True,
                    )
                )
        i += 1
    return sorted(variants, key=lambda v: v.height, reverse=True)


def fetch_hls_variants(
    m3u8_url: str,
    referer: str = "",
    user_agent: str = "",
    origin: str = "",
    cookie_header: str = "",
    timeout: int = 10,
) -> list[FormatOption]:
    hdrs: dict[str, str] = {"User-Agent": user_agent.strip() or "Mozilla/5.0"}
    if referer:
        hdrs["Referer"] = referer.strip()
    if origin:
        hdrs["Origin"] = origin.strip()
    if cookie_header:
        hdrs["Cookie"] = cookie_header.strip()
    req = urllib.request.Request(m3u8_url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(256 * 1024).decode("utf-8", errors="ignore")
    return parse_hls_variants_text(raw, base_url=m3u8_url)


def is_gallery_dl_available() -> bool:
    try:
        import gallery_dl  # noqa: F401
        return True
    except Exception:
        return bool(shutil.which("gallery-dl"))


def run_gallery_dl_fallback(url: str, out_dir: Path, cookies_file: str = "", user_agent: str = "") -> tuple[str, int] | None:
    if not is_gallery_dl_available():
        return None
    before = {p for p in out_dir.rglob("*") if p.is_file()}
    cmd = [sys.executable, "-m", "gallery_dl"] if not getattr(sys, "frozen", False) else [shutil.which("gallery-dl") or "gallery-dl"]
    cmd.extend(["-d", str(out_dir)])
    if cookies_file and Path(cookies_file).is_file():
        cmd.extend(["--cookies", cookies_file])
    if user_agent:
        cmd.extend(["--user-agent", user_agent])
    cmd.append(url)
    kwargs: dict = {"check": False, "stdout": subprocess.DEVNULL, "stderr": subprocess.PIPE}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    res = subprocess.run(cmd, **kwargs)
    if res.returncode != 0:
        return None
    after = [p for p in out_dir.rglob("*") if p.is_file() and p not in before]
    if not after:
        return None
    biggest = max(after, key=lambda p: p.stat().st_size)
    return str(biggest), biggest.stat().st_size


def apply_custom_metadata(
    file_path: Path,
    fmt: AudioFormat,
    title: str,
    artist: str,
    album: str = "",
    track_number: int = 0,
) -> None:
    """Write edited UTF-8 metadata (Khmer-safe) cleanly using mutagen."""
    try:
        if fmt == AudioFormat.MP3:
            from mutagen.id3 import ID3, TALB, TIT2, TPE1, TRCK, ID3NoHeaderError

            try:
                tags = ID3(str(file_path))
            except ID3NoHeaderError:
                tags = ID3()
            if title:
                tags["TIT2"] = TIT2(encoding=3, text=title)
            if artist:
                tags["TPE1"] = TPE1(encoding=3, text=artist)
            if album:
                tags["TALB"] = TALB(encoding=3, text=album)
            if track_number > 0:
                tags["TRCK"] = TRCK(encoding=3, text=str(track_number))
            tags.save(str(file_path), v2_version=3)
        elif fmt == AudioFormat.M4A:
            from mutagen.mp4 import MP4

            audio = MP4(str(file_path))
            if title:
                audio["\xa9nam"] = [title]
            if artist:
                audio["\xa9ART"] = [artist]
            if album:
                audio["\xa9alb"] = [album]
            if track_number > 0:
                audio["trkn"] = [(track_number, 0)]
            audio.save()
        elif fmt == AudioFormat.FLAC:
            from mutagen.flac import FLAC

            audio = FLAC(str(file_path))
            if title:
                audio["title"] = [title]
            if artist:
                audio["artist"] = [artist]
            if album:
                audio["album"] = [album]
            if track_number > 0:
                audio["tracknumber"] = [str(track_number)]
            audio.save()
        elif fmt == AudioFormat.OPUS:
            from mutagen.oggopus import OggOpus

            audio = OggOpus(str(file_path))
            if title:
                audio["title"] = [title]
            if artist:
                audio["artist"] = [artist]
            if album:
                audio["album"] = [album]
            if track_number > 0:
                audio["tracknumber"] = [str(track_number)]
            audio.save()
    except Exception:
        # Never fail a completed download solely because of optional tag overrides
        pass


class YtDlpEngine:
    def __init__(self) -> None:
        self.ffmpeg_dir = find_ffmpeg_dir()
        self.js_runtimes = find_js_runtimes()

    def ytdlp_version(self) -> str:
        try:
            import yt_dlp

            return getattr(yt_dlp.version, "__version__", "unknown")
        except Exception:
            return "unavailable"

    def search_fallback(self, query: str, search_filter: SearchFilter) -> list[TrackItem]:
        import yt_dlp

        target = (
            f"ytsearch10:{query.strip()} playlist"
            if search_filter == SearchFilter.PLAYLISTS
            else f"ytsearch15:{query.strip()}"
        )
        opts: dict = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
            "ignoreerrors": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(target, download=False) or {}
        entries = info.get("entries") or []
        results: list[TrackItem] = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            item = self._entry_to_track(entry)
            if item:
                results.append(item)
        return results

    def resolve_url(
        self,
        raw_url: str,
        cookies_file: str = "",
        cookies_browser: str = "",
        proxy_url: str = "",
        referer: str = "",
        user_agent: str = "",
        origin: str = "",
        cookie_header: str = "",
        use_impersonate: bool = True,
        playlist_max_items: int = 0,
        date_after: str = "",
    ) -> PlaylistInfo:
        import yt_dlp

        clean_url = normalize_url(raw_url)
        if not clean_url:
            raise RuntimeError("Invalid URL. Please enter a valid http:// or https:// link.")

        from .site_rules import resolve_redirect_url

        clean_url = resolve_redirect_url(
            clean_url,
            headers={"Referer": referer, "User-Agent": user_agent, "Cookie": cookie_header} if (referer or user_agent or cookie_header) else None,
        )

        # Direct HTTP/HTTPS file link (zip, pdf, apk, mp4 direct, etc.)
        if is_direct_file_url(clean_url):
            try:
                fname, total_bytes, _ = probe_direct_url(
                    clean_url,
                    proxy_url=proxy_url,
                    referer=referer,
                    user_agent=user_agent,
                    origin=origin,
                    cookie_header=cookie_header,
                )
            except Exception:
                parsed = urllib.parse.urlparse(clean_url)
                fname = Path(urllib.parse.unquote(parsed.path)).name or "download.bin"
                total_bytes = 0
            host = (urllib.parse.urlparse(clean_url).hostname or "Direct Link").replace("www.", "")
            item = TrackItem(
                id=f"direct_{abs(hash(clean_url))}",
                title=fname,
                artist=host,
                album=format_file_size(total_bytes) if total_bytes > 0 else "Direct File",
                url=clean_url,
                site_name=host,
                is_direct_file=True,
                referer=referer,
                user_agent=user_agent,
                origin=origin,
                cookie_header=cookie_header,
            )
            return PlaylistInfo(
                id=item.id,
                title=item.title,
                author=host,
                url=clean_url,
                tracks=[item],
            )

        playlist_mode = is_playlist_url(clean_url)
        host = (urllib.parse.urlparse(clean_url).hostname or "").replace("www.", "")

        if not playlist_mode:
            vid = extract_video_id(clean_url)
            if vid:
                quick = _fetch_oembed(clean_url)
                if quick is not None:
                    quick.site_name = "YouTube"
                    return PlaylistInfo(
                        id=quick.id,
                        title=quick.title,
                        author=quick.artist,
                        url=quick.url,
                        thumbnail_url=quick.thumbnail_url,
                        tracks=[quick],
                    )
                clean_url = f"https://www.youtube.com/watch?v={vid}"

        opts: dict = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist" if playlist_mode else False,
            "noplaylist": not playlist_mode,
            "skip_download": True,
            "ignoreerrors": True,
            "remote_components": ["ejs:github"],
        }
        if self.js_runtimes:
            opts["js_runtimes"] = self.js_runtimes
        if proxy_url and proxy_url.strip():
            opts["proxy"] = proxy_url.strip()
        if playlist_mode and playlist_max_items and int(playlist_max_items) > 0:
            opts["playlistend"] = int(playlist_max_items)
        if playlist_mode and date_after and date_after.strip():
            clean_da = date_after.strip().replace("-", "")
            if clean_da.isdigit() and len(clean_da) == 8:
                opts["dateafter"] = clean_da
        apply_cookie_opts(opts, cookies_file, cookies_browser)
        apply_header_opts(opts, referer, user_agent, origin, cookie_header)
        apply_impersonate_opts(opts, use_impersonate)

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(clean_url, download=False) or {}

        entries = info.get("entries")
        if entries:
            tracks: list[TrackItem] = []
            playlist_title = str(info.get("title") or "Playlist")
            site = str(info.get("extractor_key") or host or "Web")
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                item = self._entry_to_track(entry)
                if item:
                    if not item.album:
                        item.album = playlist_title
                    item.site_name = site
                    item.referer = referer
                    item.user_agent = user_agent
                    item.origin = origin
                    item.cookie_header = cookie_header
                    tracks.append(item)
            if not tracks:
                raise RuntimeError("No playable media items were found in this playlist.")
            thumbs = info.get("thumbnails") or []
            thumb = thumbs[-1].get("url", "") if thumbs else tracks[0].thumbnail_url
            return PlaylistInfo(
                id=str(info.get("id") or clean_url),
                title=playlist_title,
                author=str(info.get("uploader") or info.get("channel") or site),
                url=clean_url,
                thumbnail_url=thumb,
                tracks=tracks,
            )

        track = self._entry_to_track(info)
        if not track:
            raise RuntimeError("Could not extract media metadata from URL.")
        track.site_name = str(info.get("extractor_key") or host or "Web")
        track.referer = referer
        track.user_agent = user_agent
        track.origin = origin
        track.cookie_header = cookie_header
        return PlaylistInfo(
            id=track.id,
            title=track.title,
            author=track.artist,
            url=clean_url,
            thumbnail_url=track.thumbnail_url,
            tracks=[track],
        )

    def inspect_formats(
        self,
        raw_url: str,
        cookies_file: str = "",
        cookies_browser: str = "",
        proxy_url: str = "",
        referer: str = "",
        user_agent: str = "",
        origin: str = "",
        cookie_header: str = "",
        use_impersonate: bool = True,
    ) -> list[FormatOption]:
        """Return deduplicated video resolution options (yt-dlp or HLS M3U8 master playlist)."""
        import yt_dlp

        clean_url = normalize_url(raw_url)
        if not clean_url or is_direct_file_url(clean_url):
            return []

        if ".m3u8" in clean_url.lower():
            try:
                hls_opts = fetch_hls_variants(
                    clean_url,
                    referer=referer,
                    user_agent=user_agent,
                    origin=origin,
                    cookie_header=cookie_header,
                )
                if hls_opts:
                    return hls_opts
            except Exception:
                pass

        opts: dict = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "skip_download": True,
            "remote_components": ["ejs:github"],
        }
        if self.js_runtimes:
            opts["js_runtimes"] = self.js_runtimes
        if proxy_url and proxy_url.strip():
            opts["proxy"] = proxy_url.strip()
        apply_cookie_opts(opts, cookies_file, cookies_browser)
        apply_header_opts(opts, referer, user_agent, origin, cookie_header)
        apply_impersonate_opts(opts, use_impersonate)

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(clean_url, download=False) or {}

        formats = info.get("formats") or []
        best_audio_size = 0
        for f in formats:
            if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none"):
                sz = int(f.get("filesize") or f.get("filesize_approx") or 0)
                if sz > best_audio_size:
                    best_audio_size = sz

        by_height: dict[int, FormatOption] = {}
        for f in formats:
            vcodec = f.get("vcodec") or "none"
            if vcodec == "none":
                continue
            height = int(f.get("height") or 0)
            if height <= 0:
                continue
            ext = str(f.get("ext") or "mp4")
            fps = float(f.get("fps") or 0.0)
            has_audio = (f.get("acodec") or "none") != "none"
            sz = int(f.get("filesize") or f.get("filesize_approx") or 0)
            if not has_audio and sz > 0:
                sz += best_audio_size
            cur = by_height.get(height)
            # Prefer mp4/larger known size/higher fps
            score = (1 if ext == "mp4" else 0, 1 if sz > 0 else 0, int(fps), sz)
            if cur is not None:
                cur_score = (1 if cur.ext == "mp4" else 0, 1 if cur.filesize_bytes > 0 else 0, int(cur.fps), cur.filesize_bytes)
                if score <= cur_score:
                    continue
            fps_tag = f" {int(round(fps))}fps" if fps >= 45 else ""
            sz_tag = f" • ~{format_file_size(sz)}" if sz > 0 else ""
            label = f"{height}p{fps_tag} ({ext.upper()}){sz_tag}"
            by_height[height] = FormatOption(
                format_id=str(f.get("format_id") or ""),
                label=label,
                ext=ext,
                height=height,
                fps=fps,
                filesize_bytes=sz,
                has_video=True,
                has_audio=has_audio,
            )
        return [by_height[h] for h in sorted(by_height.keys(), reverse=True)]

    def build_output_dir(self, task: DownloadTask) -> Path:
        if task.output_dir:
            base_dir = Path(task.output_dir)
        elif task.media_mode == MediaMode.VIDEO:
            base_dir = Path(default_videos_dir())
        elif task.media_mode == MediaMode.FILE:
            base_dir = Path(default_downloads_root())
        else:
            base_dir = Path(default_music_dir())
        if task.playlist_title and task.playlist_subfolder and task.media_mode != MediaMode.FILE:
            base_dir = base_dir / sanitize_filename(task.playlist_title)
        elif task.site_subfolder and task.media_mode == MediaMode.VIDEO:
            sub = site_subfolder_for_url(task.track.url, task.track.site_name)
            if sub:
                base_dir = base_dir / sub
        base_dir.mkdir(parents=True, exist_ok=True)
        return base_dir

    def build_output_stem(self, task: DownloadTask) -> str:
        artist = (task.track.artist or "").strip()
        title = (task.track.title or "track").strip()
        album = (task.track.album or task.playlist_title or "").strip()
        tmpl = (task.filename_template or "{artist} - {title}").strip()
        raw_name = render_filename_template(tmpl, title=title, artist=artist, album=album, index=task.playlist_index)
        if (
            task.playlist_title
            and task.number_playlist_tracks
            and task.playlist_index > 0
            and "{index}" not in tmpl
        ):
            raw_name = f"{task.playlist_index:02d} - {raw_name}"
        return sanitize_filename(raw_name)

    def download_track(
        self,
        task: DownloadTask,
        cancel_event: threading.Event,
        on_progress: Callable[[float, str, str, bool], None],
    ) -> tuple[str, int, str]:
        out_dir = self.build_output_dir(task)

        # Direct HTTP/HTTPS multi-connection file download (no FFmpeg required)
        if task.media_mode == MediaMode.FILE or task.track.is_direct_file:
            try:
                rate_bytes = parse_speed_limit_bytes(task.speed_limit)
                out_path, size_bytes = download_direct_file(
                    url=task.track.url,
                    output_dir=out_dir,
                    connections=task.direct_connections,
                    cancel_event=cancel_event,
                    on_progress=on_progress,
                    preferred_name=task.track.title if "." in task.track.title else "",
                    proxy_url=task.proxy_url,
                    rate_limit_bps=rate_bytes,
                    referer=task.referer or task.track.referer,
                    user_agent=task.user_agent or task.track.user_agent,
                    origin=task.origin or task.track.origin,
                    cookie_header=task.cookie_header or task.track.cookie_header,
                )
                return out_path, size_bytes, ""
            except DirectDownloadPaused as exc:
                raise DownloadCancelled(str(exc)) from exc

        ffmpeg_loc = self.ffmpeg_dir or find_ffmpeg_dir()
        if not ffmpeg_loc:
            raise RuntimeError(
                "FFmpeg was not found. Please reinstall the full KHUN Download Manager bundle or install FFmpeg on PATH."
            )

        target_url = normalize_url(task.track.url) or task.track.url
        vid = extract_video_id(target_url)
        if vid:
            target_url = f"https://www.youtube.com/watch?v={vid}"

        js_runtimes = self.js_runtimes or find_js_runtimes()

        # Universal Video Mode (MP4/MKV/WEBM, 4K-360p, optional subtitles, SponsorBlock, retry & gallery-dl fallback)
        if task.media_mode == MediaMode.VIDEO:
            video_strats: list[tuple[bool, dict | None]] = [
                (task.use_impersonate, None),
                (False, {"youtube": {"player_client": ["android_vr"]}} if vid else None),
            ]
            last_vid_err: Exception | None = None
            for use_imp, ex_args in video_strats:
                if cancel_event.is_set():
                    raise DownloadCancelled("Download cancelled by user")
                try:
                    out_path, size_bytes = self._run_video_attempt(
                        target_url=target_url,
                        task=task,
                        out_dir=out_dir,
                        ffmpeg_loc=ffmpeg_loc,
                        js_runtimes=js_runtimes,
                        cancel_event=cancel_event,
                        on_progress=on_progress,
                        use_impersonate=use_imp,
                        extractor_args=ex_args,
                    )
                    return out_path, size_bytes, ""
                except DownloadCancelled:
                    raise
                except Exception as exc:
                    last_vid_err = exc
                    continue

            if task.gallery_dl_fallback and not cancel_event.is_set():
                fb = run_gallery_dl_fallback(
                    target_url,
                    out_dir=out_dir,
                    cookies_file=task.cookies_file,
                    user_agent=task.user_agent or task.track.user_agent,
                )
                if fb is not None:
                    on_progress(1.0, "", "", False)
                    return fb[0], fb[1], ""
            raise RuntimeError(str(last_vid_err) if last_vid_err else "Video download failed")

        strategies: list[dict] = [
            {
                "format": "bestaudio/best",
                "extractor_args": None,
                "use_thumb": task.embed_thumbnail and task.format.supports_thumbnail_embed,
                "crop": task.crop_thumbnail_square,
            },
            {
                "format": "bestaudio[ext=m4a]/bestaudio/18/best",
                "extractor_args": {"youtube": {"player_client": ["android_vr"]}},
                "use_thumb": task.embed_thumbnail and task.format.supports_thumbnail_embed,
                "crop": False,
            },
            {
                "format": "bestaudio/18/best",
                "extractor_args": {"youtube": {"player_client": ["android_vr"]}},
                "use_thumb": False,
                "crop": False,
            },
        ]

        last_error: Exception | None = None
        for strat in strategies:
            if cancel_event.is_set():
                raise DownloadCancelled("Download cancelled by user")
            try:
                out_path, size_bytes = self._run_download_attempt(
                    target_url=target_url,
                    task=task,
                    out_dir=out_dir,
                    ffmpeg_loc=ffmpeg_loc,
                    js_runtimes=js_runtimes,
                    fmt_selector=strat["format"],
                    extractor_args=strat["extractor_args"],
                    use_thumb=strat["use_thumb"],
                    crop_square=strat["crop"],
                    cancel_event=cancel_event,
                    on_progress=on_progress,
                )
                lyrics_path = ""
                if task.fetch_lyrics and not cancel_event.is_set():
                    lyrics_path = save_lrc_for_audio(
                        out_path,
                        task.track.title,
                        task.track.artist,
                        task.track.duration_sec,
                    )
                return out_path, size_bytes, lyrics_path
            except DownloadCancelled:
                raise
            except Exception as exc:
                last_error = exc
                continue

        raise RuntimeError(str(last_error) if last_error else "Download failed")

    def _run_video_attempt(
        self,
        target_url: str,
        task: DownloadTask,
        out_dir: Path,
        ffmpeg_loc: str,
        js_runtimes: dict[str, dict],
        cancel_event: threading.Event,
        on_progress: Callable[[float, str, str, bool], None],
        use_impersonate: bool = True,
        extractor_args: dict | None = None,
    ) -> tuple[str, int]:
        import yt_dlp

        work_dir = Path(tempfile.mkdtemp(prefix="khun_vid_"))
        try:
            ext = task.video_format.value
            effective_url = target_url
            if task.custom_format_id.startswith("hls:"):
                effective_url = task.custom_format_id[4:]
                fmt_selector = "best"
            elif task.custom_format_id:
                fmt_selector = f"{task.custom_format_id}+bestaudio/best"
            elif task.video_quality == VideoQuality.BEST:
                fmt_selector = f"bestvideo[ext={ext}]+bestaudio/bestvideo+bestaudio/best"
            else:
                h = task.video_quality.value
                fmt_selector = (
                    f"bestvideo[height<={h}][ext={ext}]+bestaudio[ext=m4a]/"
                    f"bestvideo[height<={h}]+bestaudio/"
                    f"best[height<={h}]/best"
                )

            def progress_hook(d: dict) -> None:
                if cancel_event.is_set():
                    raise DownloadCancelled("Download cancelled by user")
                status = d.get("status")
                if status == "downloading":
                    total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                    downloaded = d.get("downloaded_bytes") or 0
                    pct = (downloaded / total) if total > 0 else 0.0
                    speed = _clean_ansi(str(d.get("_speed_str") or ""))
                    eta_sec = d.get("eta")
                    eta = format_duration(eta_sec) if isinstance(eta_sec, (int, float)) else ""
                    on_progress(min(max(pct, 0.0), 0.99), speed, eta, False)
                elif status == "finished":
                    on_progress(0.95, "", "", True)

            postprocessors: list[dict] = []
            if task.sponsorblock_remove and extract_video_id(target_url):
                postprocessors.append({"key": "SponsorBlock", "categories": ["sponsor"], "when": "after_filter"})
                postprocessors.append({"key": "ModifyChapters", "remove_sponsor_segments": ["sponsor"]})
            if task.download_subtitles and task.embed_subtitles and ext in ("mp4", "mkv"):
                postprocessors.append({"key": "FFmpegEmbedSubtitle"})
            if task.embed_metadata:
                postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True})

            ydl_opts: dict = {
                "format": fmt_selector,
                "merge_output_format": ext,
                "noplaylist": True,
                "outtmpl": str(work_dir / "%(id)s.%(ext)s"),
                "postprocessors": postprocessors,
                "ffmpeg_location": ffmpeg_loc,
                "remote_components": ["ejs:github"],
                "retries": 3,
                "fragment_retries": 3,
                "socket_timeout": 25,
                "progress_hooks": [progress_hook],
                "quiet": True,
                "no_warnings": True,
                "no_mtime": True,
                "restrictfilenames": True,
                "nocolor": True,
            }
            if task.download_subtitles:
                langs = [x.strip() for x in (task.subtitle_lang or "km,en").split(",") if x.strip()]
                ydl_opts["writesubtitles"] = True
                ydl_opts["writeautomaticsub"] = True
                ydl_opts["subtitleslangs"] = langs or ["en"]
                ydl_opts["subtitlesformat"] = "srt/best"
            if js_runtimes:
                ydl_opts["js_runtimes"] = js_runtimes
            if extractor_args:
                ydl_opts["extractor_args"] = extractor_args
            rate_bytes = parse_speed_limit_bytes(task.speed_limit)
            if rate_bytes:
                ydl_opts["ratelimit"] = rate_bytes
            if task.proxy_url and task.proxy_url.strip():
                ydl_opts["proxy"] = task.proxy_url.strip()
            apply_cookie_opts(ydl_opts, task.cookies_file, task.cookies_browser)
            apply_header_opts(
                ydl_opts,
                referer=task.referer or task.track.referer,
                user_agent=task.user_agent or task.track.user_agent,
                origin=task.origin or task.track.origin,
                cookie_header=task.cookie_header or task.track.cookie_header,
                url=effective_url,
            )
            apply_impersonate_opts(ydl_opts, use_impersonate)

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([effective_url])

            if cancel_event.is_set():
                raise DownloadCancelled("Download cancelled by user")

            expected_ext = f".{ext}".lower()
            candidates = [p for p in work_dir.iterdir() if p.is_file() and p.suffix.lower() == expected_ext]
            if not candidates:
                candidates = [p for p in work_dir.iterdir() if p.is_file() and p.suffix.lower() not in (".srt", ".vtt", ".jpg", ".webp")]
            if not candidates:
                raise RuntimeError("Downloaded video file was not found.")
            source = max(candidates, key=lambda p: p.stat().st_size)

            # Move optional standalone subtitle files beside video
            stem = self.build_output_stem(task)
            with _DEST_LOCK:
                dest = _unique_destination(out_dir, stem, source.suffix.lstrip(".") or ext)
                shutil.move(str(source), str(dest))
                if task.download_subtitles and not task.embed_subtitles:
                    for sub in work_dir.glob("*.srt"):
                        sub_dest = out_dir / f"{dest.stem}.{sub.suffix.lstrip('.')}"
                        shutil.move(str(sub), str(sub_dest))
            return str(dest), dest.stat().st_size
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    def _run_download_attempt(
        self,
        target_url: str,
        task: DownloadTask,
        out_dir: Path,
        ffmpeg_loc: str,
        js_runtimes: dict[str, dict],
        fmt_selector: str,
        extractor_args: dict | None,
        use_thumb: bool,
        crop_square: bool,
        cancel_event: threading.Event,
        on_progress: Callable[[float, str, str, bool], None],
    ) -> tuple[str, int]:
        import yt_dlp

        work_dir = Path(tempfile.mkdtemp(prefix="chomrieng_"))
        try:
            postprocessors: list[dict] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": task.format.value,
                    "preferredquality": task.quality.value if task.format.supports_bitrate else "0",
                }
            ]
            if task.embed_metadata:
                postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True})

            if use_thumb:
                postprocessors.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg"})
                postprocessors.append({"key": "EmbedThumbnail"})

            pp_args: dict[str, list[str]] = {}
            if use_thumb and crop_square:
                pp_args["thumbnailsconvertor+ffmpeg_o"] = [
                    "-c:v",
                    "mjpeg",
                    "-qmin",
                    "1",
                    "-qscale:v",
                    "1",
                    "-vf",
                    "crop='if(gt(ih,iw),iw,ih)':'if(gt(iw,ih),ih,iw)'",
                ]

            extract_args: list[str] = []
            if task.normalize_audio:
                extract_args.extend(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"])
            t_start = parse_time_seconds(task.trim_start)
            t_end = parse_time_seconds(task.trim_end)
            if t_start is not None and t_start > 0:
                extract_args.extend(["-ss", str(t_start)])
            if t_end is not None and (t_start is None or t_end > t_start):
                extract_args.extend(["-to", str(t_end)])
            if extract_args:
                pp_args["extractaudio+ffmpeg_o"] = extract_args

            def progress_hook(d: dict) -> None:
                if cancel_event.is_set():
                    raise DownloadCancelled("Download cancelled by user")
                status = d.get("status")
                if status == "downloading":
                    total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                    downloaded = d.get("downloaded_bytes") or 0
                    pct = (downloaded / total) if total > 0 else 0.0
                    speed = _clean_ansi(str(d.get("_speed_str") or ""))
                    eta_sec = d.get("eta")
                    eta = format_duration(eta_sec) if isinstance(eta_sec, (int, float)) else ""
                    on_progress(min(max(pct, 0.0), 0.99), speed, eta, False)
                elif status == "finished":
                    on_progress(0.95, "", "", True)

            def postprocessor_hook(d: dict) -> None:
                if cancel_event.is_set():
                    raise DownloadCancelled("Download cancelled by user")
                if d.get("status") in ("started", "processing"):
                    on_progress(0.97, "", "", True)

            ydl_opts: dict = {
                "format": fmt_selector,
                "noplaylist": True,
                "outtmpl": str(work_dir / "%(id)s.%(ext)s"),
                "writethumbnail": use_thumb,
                "postprocessors": postprocessors,
                "postprocessor_args": pp_args,
                "ffmpeg_location": ffmpeg_loc,
                "remote_components": ["ejs:github"],
                "retries": 3,
                "fragment_retries": 3,
                "socket_timeout": 20,
                "progress_hooks": [progress_hook],
                "postprocessor_hooks": [postprocessor_hook],
                "quiet": True,
                "no_warnings": True,
                "no_mtime": True,
                "restrictfilenames": True,
                "nocolor": True,
            }
            if js_runtimes:
                ydl_opts["js_runtimes"] = js_runtimes
            if extractor_args:
                ydl_opts["extractor_args"] = extractor_args
            rate_bytes = parse_speed_limit_bytes(task.speed_limit)
            if rate_bytes:
                ydl_opts["ratelimit"] = rate_bytes
            if task.proxy_url and task.proxy_url.strip():
                ydl_opts["proxy"] = task.proxy_url.strip()
            if task.custom_ytdlp_args and task.custom_ytdlp_args.strip():
                try:
                    extra_tokens = shlex.split(task.custom_ytdlp_args.strip())
                    if "--geo-bypass" in extra_tokens:
                        ydl_opts["geo_bypass"] = True
                    if "--ignore-errors" in extra_tokens or "-i" in extra_tokens:
                        ydl_opts["ignoreerrors"] = True
                except Exception:
                    pass
            apply_cookie_opts(ydl_opts, task.cookies_file, task.cookies_browser)

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([target_url])

            if cancel_event.is_set():
                raise DownloadCancelled("Download cancelled by user")

            expected_ext = f".{task.format.value}".lower()
            candidates = [
                p for p in work_dir.iterdir()
                if p.is_file() and p.suffix.lower() == expected_ext
            ]
            if not candidates:
                candidates = [p for p in work_dir.iterdir() if p.is_file()]
            if not candidates:
                raise RuntimeError("Downloaded audio file was not found.")

            source = max(candidates, key=lambda p: p.stat().st_size)

            if task.embed_metadata:
                apply_custom_metadata(
                    source,
                    task.format,
                    title=task.track.title,
                    artist=task.track.artist,
                    album=task.track.album or task.playlist_title,
                    track_number=task.playlist_index,
                )

            stem = self.build_output_stem(task)
            if t_start is not None or t_end is not None:
                stem = sanitize_filename(f"{stem} (clip)")
            with _DEST_LOCK:
                dest = _unique_destination(out_dir, stem, task.format.value)
                shutil.move(str(source), str(dest))
            return str(dest), dest.stat().st_size
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    def trim_audio_file(
        self,
        source_path: str,
        start_text: str,
        end_text: str,
        output_suffix: str = "ringtone",
    ) -> str:
        """Trim an existing audio file using FFmpeg and return the new file path."""
        ffmpeg_loc = self.ffmpeg_dir or find_ffmpeg_dir()
        if not ffmpeg_loc:
            raise RuntimeError("FFmpeg not found.")
        ffmpeg_exe = str(Path(ffmpeg_loc) / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"))
        src = Path(source_path)
        if not src.is_file():
            raise RuntimeError("Source file does not exist.")
        t_start = parse_time_seconds(start_text)
        t_end = parse_time_seconds(end_text)
        if t_start is None and t_end is None:
            raise RuntimeError("Please specify a start or end time.")
        if t_start is not None and t_end is not None and t_end <= t_start:
            raise RuntimeError("End time must be after start time.")

        dest = _unique_destination(src.parent, sanitize_filename(f"{src.stem} ({output_suffix})"), src.suffix.lstrip("."))
        cmd = [ffmpeg_exe, "-y", "-i", str(src)]
        if t_start is not None:
            cmd.extend(["-ss", str(t_start)])
        if t_end is not None:
            cmd.extend(["-to", str(t_end)])
        cmd.extend(["-vn", str(dest)])
        kwargs: dict = {"check": True, "stdout": subprocess.DEVNULL, "stderr": subprocess.PIPE}
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(cmd, **kwargs)
        return str(dest)

    def convert_media_file(
        self,
        source_path: str,
        action: str,
        start_text: str = "",
        end_text: str = "",
    ) -> str:
        """Run FFmpeg media tool: 'to_mp3', 'trim', 'compress', or 'gif'."""
        ffmpeg_loc = self.ffmpeg_dir or find_ffmpeg_dir()
        if not ffmpeg_loc:
            raise RuntimeError("FFmpeg not found.")
        ffmpeg_exe = str(Path(ffmpeg_loc) / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"))
        src = Path(source_path)
        if not src.is_file():
            raise RuntimeError("Source file does not exist.")
        t_start = parse_time_seconds(start_text)
        t_end = parse_time_seconds(end_text)
        kwargs: dict = {"check": True, "stdout": subprocess.DEVNULL, "stderr": subprocess.PIPE}
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        if action == "to_mp3":
            dest = _unique_destination(src.parent, sanitize_filename(src.stem), "mp3")
            cmd = [ffmpeg_exe, "-y", "-i", str(src), "-vn", "-ab", "320k", str(dest)]
        elif action == "compress":
            dest = _unique_destination(src.parent, sanitize_filename(f"{src.stem} (720p)"), "mp4")
            cmd = [
                ffmpeg_exe, "-y", "-i", str(src),
                "-vf", "scale=-2:'min(720,ih)'",
                "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
                "-c:a", "aac", "-b:a", "128k",
                str(dest),
            ]
        elif action == "gif":
            dest = _unique_destination(src.parent, sanitize_filename(f"{src.stem} (clip)"), "gif")
            cmd = [ffmpeg_exe, "-y", "-i", str(src)]
            if t_start is not None:
                cmd.extend(["-ss", str(t_start)])
            if t_end is not None and (t_start is None or t_end > t_start):
                cmd.extend(["-to", str(t_end)])
            else:
                cmd.extend(["-t", "8"])
            cmd.extend(["-vf", "fps=12,scale=480:-1:flags=lanczos", str(dest)])
        elif action == "trim":
            dest = _unique_destination(src.parent, sanitize_filename(f"{src.stem} (trimmed)"), src.suffix.lstrip("."))
            cmd = [ffmpeg_exe, "-y", "-i", str(src)]
            if t_start is not None:
                cmd.extend(["-ss", str(t_start)])
            if t_end is not None and (t_start is None or t_end > t_start):
                cmd.extend(["-to", str(t_end)])
            cmd.extend(["-c", "copy", str(dest)])
        else:
            raise RuntimeError(f"Unknown FFmpeg tool action: {action}")

        subprocess.run(cmd, **kwargs)
        return str(dest)


    def _entry_to_track(self, obj: dict) -> TrackItem | None:
        vid = obj.get("id")
        title = str(obj.get("title") or "").strip()
        if not vid or not title or title in ("[Deleted video]", "[Private video]"):
            return None
        artist = str(obj.get("artist") or obj.get("uploader") or obj.get("channel") or "YouTube Music")
        album = str(obj.get("album") or "")
        duration = int(obj.get("duration") or 0)
        thumbs = obj.get("thumbnails") or []
        thumb = str(obj.get("thumbnail") or (thumbs[-1].get("url", "") if thumbs else ""))
        if not thumb:
            thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        raw_url = str(obj.get("webpage_url") or obj.get("url") or "")
        if not raw_url.startswith("http"):
            raw_url = f"https://music.youtube.com/watch?v={vid}"
        return TrackItem(
            id=str(vid),
            title=title,
            artist=artist,
            album=album,
            duration_sec=duration,
            thumbnail_url=thumb,
            url=raw_url,
            is_playlist=False,
        )


def write_m3u8_playlist(dest_path: str | Path, tracks: list[DownloadedTrack], title: str = "") -> Path:
    """Export tracks as a UTF-8 M3U8 playlist file."""
    target = Path(dest_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = ["#EXTM3U"]
    if title:
        lines.append(f"#PLAYLIST:{title}")
    for t in tracks:
        dur = int(t.duration_sec or -1)
        label = f"{t.artist} - {t.title}" if t.artist else t.title
        lines.append(f"#EXTINF:{dur},{label}")
        lines.append(t.file_path)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target

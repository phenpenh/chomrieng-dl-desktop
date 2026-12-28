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

from .lyrics import save_lrc_for_audio
from .models import (
    AudioFormat,
    DownloadedTrack,
    DownloadTask,
    PlaylistInfo,
    SearchFilter,
    TrackItem,
    format_duration,
    parse_speed_limit_bytes,
    parse_time_seconds,
    render_filename_template,
    sanitize_filename,
)

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
_URL_RE = re.compile(r"(?:https?://)?(?:www\.|music\.|m\.)?(?:youtube\.com|youtu\.be)/\S+", re.IGNORECASE)
_HTTP_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_LIST_RE = re.compile(r"[?&]list=([^&#]+)")
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_DEST_LOCK = threading.Lock()


class DownloadCancelled(Exception):
    """Raised when the user cancels an active download."""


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
    """Extract all unique YouTube / YouTube Music URLs from multi-line or dropped text."""
    if not text:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for token in re.split(r"[\s\r\n]+", text):
        url = extract_url(token)
        if url and ("youtube.com" in url.lower() or "youtu.be" in url.lower()):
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
    ) -> PlaylistInfo:
        import yt_dlp

        clean_url = normalize_url(raw_url)
        if not clean_url:
            raise RuntimeError("Invalid YouTube / YouTube Music link.")

        playlist_mode = is_playlist_url(clean_url)

        if not playlist_mode:
            vid = extract_video_id(clean_url)
            if vid:
                quick = _fetch_oembed(clean_url)
                if quick is not None:
                    return PlaylistInfo(
                        id=quick.id,
                        title=quick.title,
                        author=quick.artist,
                        url=quick.url,
                        thumbnail_url=quick.thumbnail_url,
                        tracks=[quick],
                    )
                clean_url = f"https://music.youtube.com/watch?v={vid}"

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
        apply_cookie_opts(opts, cookies_file, cookies_browser)

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(clean_url, download=False) or {}

        entries = info.get("entries")
        if entries:
            tracks: list[TrackItem] = []
            playlist_title = str(info.get("title") or "YouTube Music Playlist")
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                item = self._entry_to_track(entry)
                if item:
                    if not item.album:
                        item.album = playlist_title
                    tracks.append(item)
            if not tracks:
                raise RuntimeError("No playable tracks were found in this playlist.")
            thumbs = info.get("thumbnails") or []
            thumb = thumbs[-1].get("url", "") if thumbs else tracks[0].thumbnail_url
            return PlaylistInfo(
                id=str(info.get("id") or clean_url),
                title=playlist_title,
                author=str(info.get("uploader") or info.get("channel") or "YouTube Music"),
                url=clean_url,
                thumbnail_url=thumb,
                tracks=tracks,
            )

        track = self._entry_to_track(info)
        if not track:
            raise RuntimeError("Could not read track metadata from URL.")
        return PlaylistInfo(
            id=track.id,
            title=track.title,
            author=track.artist,
            url=clean_url,
            thumbnail_url=track.thumbnail_url,
            tracks=[track],
        )

    def build_output_dir(self, task: DownloadTask) -> Path:
        base_dir = Path(task.output_dir or (Path.home() / "Music" / "Chomrieng"))
        if task.playlist_title and task.playlist_subfolder:
            base_dir = base_dir / sanitize_filename(task.playlist_title)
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
        ffmpeg_loc = self.ffmpeg_dir or find_ffmpeg_dir()
        if not ffmpeg_loc:
            raise RuntimeError(
                "FFmpeg was not found. Please reinstall the full Chomrieng DL bundle or install FFmpeg on PATH."
            )

        target_url = normalize_url(task.track.url) or task.track.url
        vid = extract_video_id(target_url)
        if vid:
            target_url = f"https://www.youtube.com/watch?v={vid}"

        js_runtimes = self.js_runtimes or find_js_runtimes()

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

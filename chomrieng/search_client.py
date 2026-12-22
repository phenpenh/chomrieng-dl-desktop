from __future__ import annotations

import re
import threading
from collections import OrderedDict
from typing import Any

import requests

from .models import SearchFilter, TrackItem

SEARCH_ENDPOINT = "https://music.youtube.com/youtubei/v1/search?prettyPrint=false"
SUGGESTIONS_ENDPOINT = "https://music.youtube.com/youtubei/v1/music/get_search_suggestions?prettyPrint=false"

# Verified live WEB_REMIX params (~0.25s–0.35s response vs 5–10s yt-dlp fallback).
TRACKS_PARAMS = "EgWKAQIQAWoMEAQQBRAVEAoQEBAR"
PLAYLISTS_PARAMS = "EgeKAQQoAEABagwQBBAFEBUQChAQEBE%3D"

CLIENT_VERSION = "1.20261201.01.00"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_COUNT_RE = re.compile(r"(\d+)\s+(song|track|video)", re.IGNORECASE)
_THUMB_SIZE_RE = re.compile(r"=w\d+-h\d+")
_DURATION_RE = re.compile(r"^(\d+):([0-5]\d)(?::([0-5]\d))?$")


class YouTubeMusicSearchClient:
    def __init__(self, cache_size: int = 50) -> None:
        self._session = requests.Session()
        self._session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Origin": "https://music.youtube.com",
                "Referer": "https://music.youtube.com/",
                "Content-Type": "application/json",
                "X-YouTube-Client-Name": "67",
                "X-YouTube-Client-Version": CLIENT_VERSION,
            }
        )
        self._cache_size = cache_size
        self._cache_lock = threading.Lock()
        self._cache: OrderedDict[str, list[TrackItem]] = OrderedDict()

    def warm_up(self) -> None:
        def _ping() -> None:
            try:
                self._session.head("https://music.youtube.com/generate_204", timeout=4)
            except Exception:
                pass

        threading.Thread(target=_ping, daemon=True).start()

    def get_suggestions(self, query: str) -> list[str]:
        trimmed = (query or "").strip()
        if len(trimmed) < 2:
            return []
        try:
            payload = {
                "context": {
                    "client": {
                        "clientName": "WEB_REMIX",
                        "clientVersion": CLIENT_VERSION,
                        "hl": "en",
                        "gl": "KH",
                    }
                },
                "input": trimmed,
            }
            resp = self._session.post(SUGGESTIONS_ENDPOINT, json=payload, timeout=(4, 5))
            if not resp.ok:
                return []
            data = resp.json()
            out: list[str] = []
            self._collect_suggestions(data, out)
            seen: set[str] = set()
            result: list[str] = []
            for item in out:
                key = item.lower()
                if key not in seen:
                    seen.add(key)
                    result.append(item)
            return result[:6]
        except Exception:
            return []

    def search(self, query: str, search_filter: SearchFilter) -> list[TrackItem]:
        trimmed = (query or "").strip()
        if not trimmed:
            return []

        cache_key = f"{search_filter.value}|{trimmed.lower()}"
        with self._cache_lock:
            cached = self._cache.get(cache_key)
            if cached is not None:
                self._cache.move_to_end(cache_key)
                return list(cached)

        preferred = TRACKS_PARAMS if search_filter == SearchFilter.SONGS else PLAYLISTS_PARAMS
        items = self._execute_search(trimmed, search_filter, preferred)
        if not items:
            items = self._execute_search(trimmed, search_filter, None)

        if items:
            with self._cache_lock:
                self._cache[cache_key] = list(items)
                self._cache.move_to_end(cache_key)
                while len(self._cache) > self._cache_size:
                    self._cache.popitem(last=False)
        return items

    def _execute_search(
        self, query: str, search_filter: SearchFilter, params: str | None
    ) -> list[TrackItem]:
        payload: dict[str, Any] = {
            "context": {
                "client": {
                    "clientName": "WEB_REMIX",
                    "clientVersion": CLIENT_VERSION,
                    "hl": "en",
                    "gl": "KH",
                }
            },
            "query": query,
        }
        if params:
            payload["params"] = params

        resp = self._session.post(SEARCH_ENDPOINT, json=payload, timeout=(5, 8))
        resp.raise_for_status()
        data = resp.json()
        return self._parse_results(data, search_filter)

    def _parse_results(self, data: Any, search_filter: SearchFilter) -> list[TrackItem]:
        renderers: list[dict[str, Any]] = []
        self._collect_responsive_items(data, renderers)

        items: list[TrackItem] = []
        seen_ids: set[str] = set()
        for renderer in renderers:
            parsed = (
                self._parse_song_renderer(renderer)
                if search_filter == SearchFilter.SONGS
                else self._parse_playlist_renderer(renderer)
            )
            if parsed and parsed.id not in seen_ids:
                seen_ids.add(parsed.id)
                items.append(parsed)
        return items[:25]

    def _collect_suggestions(self, node: Any, out: list[str]) -> None:
        if isinstance(node, dict):
            renderer = node.get("searchSuggestionRenderer")
            if isinstance(renderer, dict):
                runs = renderer.get("suggestion", {}).get("runs", [])
                text = "".join(r.get("text", "") for r in runs if isinstance(r, dict)).strip()
                if text:
                    out.append(text)
            for value in node.values():
                self._collect_suggestions(value, out)
        elif isinstance(node, list):
            for child in node:
                self._collect_suggestions(child, out)

    def _collect_responsive_items(self, node: Any, out: list[dict[str, Any]]) -> None:
        if isinstance(node, dict):
            renderer = node.get("musicResponsiveListItemRenderer")
            if isinstance(renderer, dict):
                out.append(renderer)
            for value in node.values():
                self._collect_responsive_items(value, out)
        elif isinstance(node, list):
            for child in node:
                self._collect_responsive_items(child, out)

    def _parse_song_renderer(self, renderer: dict[str, Any]) -> TrackItem | None:
        video_id = (
            renderer.get("playlistItemData", {}).get("videoId")
            or _find_nested_string(renderer, "videoId")
        )
        if not video_id:
            return None

        columns = renderer.get("flexColumns") or []
        if not columns:
            return None
        title = _extract_column_text(columns[0])
        if not title:
            return None

        runs = _extract_column_runs(columns[1]) if len(columns) > 1 else []
        artist = ""
        album = ""
        duration_sec = 0

        for text in runs:
            cleaned = text.strip()
            if not cleaned or cleaned in ("•", "·"):
                continue
            dur = _parse_duration(cleaned)
            if dur is not None:
                duration_sec = dur
            elif cleaned.lower() in ("song", "video", "episode"):
                continue
            elif "plays" in cleaned.lower() or "views" in cleaned.lower():
                continue
            elif not artist:
                artist = cleaned
            elif not album:
                album = cleaned

        return TrackItem(
            id=video_id,
            title=title,
            artist=artist or "YouTube Music",
            album=album,
            duration_sec=duration_sec,
            thumbnail_url=_extract_thumbnail(renderer),
            url=f"https://music.youtube.com/watch?v={video_id}",
            is_playlist=False,
        )

    def _parse_playlist_renderer(self, renderer: dict[str, Any]) -> TrackItem | None:
        browse_id = (
            renderer.get("navigationEndpoint", {})
            .get("browseEndpoint", {})
            .get("browseId", "")
        )
        if browse_id.startswith("VL"):
            playlist_id = browse_id[2:]
        elif browse_id.startswith(("PL", "OLAK5uy_")):
            playlist_id = browse_id
        else:
            return None

        columns = renderer.get("flexColumns") or []
        if not columns:
            return None
        title = _extract_column_text(columns[0])
        if not title:
            return None

        runs = _extract_column_runs(columns[1]) if len(columns) > 1 else []
        author = ""
        track_count = 0

        for text in runs:
            cleaned = text.strip()
            if not cleaned or cleaned in ("•", "·"):
                continue
            match = _COUNT_RE.search(cleaned)
            if match:
                track_count = int(match.group(1))
            elif cleaned.lower() in ("playlist", "album"):
                continue
            elif "views" in cleaned.lower():
                continue
            elif not author:
                author = cleaned

        return TrackItem(
            id=playlist_id,
            title=title,
            artist=author or "Playlist",
            thumbnail_url=_extract_thumbnail(renderer),
            url=f"https://music.youtube.com/playlist?list={playlist_id}",
            is_playlist=True,
            track_count=track_count,
        )


def _extract_column_runs(col: dict[str, Any]) -> list[str]:
    runs = (
        col.get("musicResponsiveListItemFlexColumnRenderer", {})
        .get("text", {})
        .get("runs", [])
    )
    return [r.get("text", "") for r in runs if isinstance(r, dict) and r.get("text")]


def _extract_column_text(col: dict[str, Any]) -> str:
    return "".join(_extract_column_runs(col)).strip()


def _extract_thumbnail(renderer: dict[str, Any]) -> str:
    thumbs = (
        renderer.get("thumbnail", {})
        .get("musicThumbnailRenderer", {})
        .get("thumbnail", {})
        .get("thumbnails", [])
    )
    if not thumbs:
        return ""
    url = str(thumbs[-1].get("url", ""))
    return _THUMB_SIZE_RE.sub("=w300-h300", url) if url else ""


def _find_nested_string(node: Any, key: str) -> str | None:
    if isinstance(node, dict):
        if key in node and isinstance(node[key], str):
            return node[key]
        for value in node.values():
            found = _find_nested_string(value, key)
            if found:
                return found
    elif isinstance(node, list):
        for child in node:
            found = _find_nested_string(child, key)
            if found:
                return found
    return None


def _parse_duration(text: str) -> int | None:
    match = _DURATION_RE.match(text)
    if not match:
        return None
    p1, p2, p3 = match.groups()
    if p3 is not None:
        return int(p1) * 3600 + int(p2) * 60 + int(p3)
    return int(p1) * 60 + int(p2)

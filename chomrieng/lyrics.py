from __future__ import annotations

import re
from pathlib import Path

import requests

LRCLIB_GET = "https://lrclib.net/api/get"
LRCLIB_SEARCH = "https://lrclib.net/api/search"
USER_AGENT = "ChomriengDL/1.1.0 (https://github.com/phenpenh/chomrieng-dl-desktop)"

_NOISE_RE = re.compile(
    r"\s*[\(\[](?:official\s*(?:music\s*)?(?:video|audio|mv|lyric|lyrics)|lyrics?|mv|hd|4k|audio|visualizer|color\s*coded)[^\)\]]*[\)\]]",
    re.IGNORECASE,
)
_TOPIC_RE = re.compile(r"\s*-\s*topic$", re.IGNORECASE)
_FEAT_RE = re.compile(r"\s*(?:ft\.?|feat\.?)\s+.*$", re.IGNORECASE)


def clean_query_text(raw: str) -> str:
    text = _NOISE_RE.sub("", raw or "")
    text = _TOPIC_RE.sub("", text)
    return re.sub(r"\s+", " ", text).strip(" -_")


def fetch_lyrics(title: str, artist: str = "", duration_sec: int = 0) -> tuple[str | None, bool]:
    """Fetch synced LRC (preferred) or plain lyrics from LRCLIB. Returns (content, is_synced)."""
    clean_title = clean_query_text(title)
    clean_artist = clean_query_text(_FEAT_RE.sub("", artist or ""))
    # If title contains "Artist - Song", split cleanly when artist looks like channel/topic
    if " - " in clean_title:
        left, right = clean_title.split(" - ", 1)
        if not clean_artist or clean_artist.lower() in left.lower():
            clean_artist = clean_artist or left.strip()
            clean_title = right.strip()
    if not clean_title:
        return None, False

    headers = {"User-Agent": USER_AGENT}
    try:
        params: dict[str, str | int] = {"track_name": clean_title}
        if clean_artist:
            params["artist_name"] = clean_artist
        if duration_sec > 0:
            params["duration"] = int(duration_sec)
        resp = requests.get(LRCLIB_GET, params=params, headers=headers, timeout=6)
        if resp.ok:
            item = resp.json()
            synced = (item.get("syncedLyrics") or "").strip()
            plain = (item.get("plainLyrics") or "").strip()
            if synced:
                return synced, True
            if plain:
                return plain, False
    except Exception:
        pass

    try:
        q = f"{clean_artist} {clean_title}".strip()
        resp = requests.get(LRCLIB_SEARCH, params={"q": q}, headers=headers, timeout=6)
        if resp.ok:
            items = resp.json()
            if isinstance(items, list):
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    synced = (item.get("syncedLyrics") or "").strip()
                    if synced:
                        return synced, True
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    plain = (item.get("plainLyrics") or "").strip()
                    if plain:
                        return plain, False
    except Exception:
        pass
    return None, False


def save_lrc_for_audio(audio_path: str, title: str, artist: str = "", duration_sec: int = 0) -> str:
    content, _ = fetch_lyrics(title, artist, duration_sec)
    if not content:
        return ""
    target = Path(audio_path).with_suffix(".lrc")
    try:
        target.write_text(content, encoding="utf-8")
        return str(target)
    except Exception:
        return ""

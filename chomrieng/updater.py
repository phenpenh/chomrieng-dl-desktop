from __future__ import annotations

import re
from dataclasses import dataclass

import requests

from . import APP_VERSION, GITHUB_REPO


@dataclass(frozen=True)
class UpdateInfo:
    current_version: str
    latest_version: str
    release_url: str
    is_newer: bool
    notes: str = ""


def parse_version_tuple(raw: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", raw or "")
    return tuple(int(n) for n in nums[:4]) if nums else (0,)


def is_version_newer(latest: str, current: str) -> bool:
    lt = list(parse_version_tuple(latest))
    ct = list(parse_version_tuple(current))
    max_len = max(len(lt), len(ct))
    lt.extend([0] * (max_len - len(lt)))
    ct.extend([0] * (max_len - len(ct)))
    return tuple(lt) > tuple(ct)


def check_for_updates(current_version: str = APP_VERSION, repo: str = GITHUB_REPO) -> UpdateInfo:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    resp = requests.get(url, headers={"Accept": "application/vnd.github+json"}, timeout=8)
    resp.raise_for_status()
    data = resp.json()
    tag = str(data.get("tag_name") or "").lstrip("vV")
    html_url = str(data.get("html_url") or f"https://github.com/{repo}/releases")
    body = str(data.get("body") or "").strip()
    return UpdateInfo(
        current_version=current_version,
        latest_version=tag or current_version,
        release_url=html_url,
        is_newer=bool(tag) and is_version_newer(tag, current_version),
        notes=body[:400],
    )

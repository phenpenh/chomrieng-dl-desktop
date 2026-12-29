from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests

from . import APP_VERSION, GITHUB_REPO


@dataclass(frozen=True)
class UpdateInfo:
    current_version: str
    latest_version: str
    release_url: str
    is_newer: bool
    notes: str = ""
    installer_url: str = ""
    installer_name: str = ""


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

    installer_url = ""
    installer_name = ""
    for asset in data.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "")
        if name.lower().endswith(".exe") and "setup" in name.lower():
            installer_url = str(asset.get("browser_download_url") or "")
            installer_name = name
            break

    return UpdateInfo(
        current_version=current_version,
        latest_version=tag or current_version,
        release_url=html_url,
        is_newer=bool(tag) and is_version_newer(tag, current_version),
        notes=body[:400],
        installer_url=installer_url,
        installer_name=installer_name,
    )


def download_installer(
    url: str,
    filename: str = "KHUN-Download-Manager-Setup.exe",
    on_progress: Callable[[float], None] | None = None,
) -> Path:
    """Download Setup.exe installer to a temp directory and return its local path."""
    dest = Path(tempfile.gettempdir()) / (filename or "KHUN-Download-Manager-Setup.exe")
    with requests.get(url, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("content-length") or 0)
        done = 0
        with dest.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=128 * 1024):
                if not chunk:
                    continue
                fh.write(chunk)
                done += len(chunk)
                if on_progress and total > 0:
                    on_progress(min(done / total, 1.0))
    return dest

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
import tempfile
import time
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
    sha256: str = ""
    checksum_url: str = ""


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


def should_auto_check(last_check_ts: float, interval_hours: float = 24.0, now_ts: float | None = None) -> bool:
    """Return True if enough time has elapsed since the previous silent update check."""
    now = time.time() if now_ts is None else float(now_ts)
    if last_check_ts <= 0:
        return True
    return (now - float(last_check_ts)) >= (interval_hours * 3600.0)


def parse_sha256_sums(text: str, target_filename: str) -> str:
    """Extract lowercase 64-char SHA-256 hex digest for target_filename from SHA256SUMS.txt content."""
    target = (target_filename or "").strip().lower()
    if not target or not text:
        return ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        digest = parts[0].strip().lower()
        name = parts[-1].lstrip("*").strip().lower()
        if len(digest) == 64 and all(ch in "0123456789abcdef" for ch in digest):
            if name == target or name.endswith("/" + target) or name.endswith("\\" + target):
                return digest
    return ""


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(256 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def verify_file_sha256(path: Path, expected_sha256: str) -> bool:
    expected = (expected_sha256 or "").strip().lower()
    if not expected:
        return True
    if not path.is_file():
        return False
    return compute_file_sha256(path) == expected


def fetch_sha256_for_asset(checksum_url: str, filename: str, timeout: int = 8) -> str:
    if not checksum_url or not filename:
        return ""
    try:
        resp = requests.get(checksum_url, timeout=timeout)
        if resp.status_code == 200:
            return parse_sha256_sums(resp.text, filename)
    except Exception:
        pass
    return ""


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
    checksum_url = ""
    for asset in data.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "")
        low = name.lower()
        dl_url = str(asset.get("browser_download_url") or "")
        if low.endswith(".exe") and "setup" in low and not installer_url:
            installer_url = dl_url
            installer_name = name
        elif "sha256" in low and low.endswith(".txt"):
            checksum_url = dl_url

    sha256 = fetch_sha256_for_asset(checksum_url, installer_name) if (checksum_url and installer_name) else ""

    return UpdateInfo(
        current_version=current_version,
        latest_version=tag or current_version,
        release_url=html_url,
        is_newer=bool(tag) and is_version_newer(tag, current_version),
        notes=body[:1200],
        installer_url=installer_url,
        installer_name=installer_name,
        sha256=sha256,
        checksum_url=checksum_url,
    )


def download_installer(
    url: str,
    filename: str = "KHUN-Download-Manager-Setup.exe",
    expected_sha256: str = "",
    on_progress: Callable[[float], None] | None = None,
) -> Path:
    """Download Setup.exe installer to temp dir, verify SHA-256 if provided, and return local path."""
    dest = Path(tempfile.gettempdir()) / (filename or "KHUN-Download-Manager-Setup.exe")
    with requests.get(url, stream=True, timeout=120) as resp:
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

    if expected_sha256 and not verify_file_sha256(dest, expected_sha256):
        dest.unlink(missing_ok=True)
        raise RuntimeError("SHA-256 checksum verification failed for downloaded installer.")
    return dest


def launch_silent_installer(installer_path: Path, silent: bool = True) -> bool:
    """Launch Windows Inno Setup installer with silent upgrade + auto-relaunch flags."""
    if not installer_path.is_file():
        return False
    if sys.platform != "win32":
        return False
    args = [str(installer_path)]
    if silent:
        args.extend(["/SILENT", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"])
    try:
        subprocess.Popen(args, close_fds=True)
        return True
    except Exception:
        return False


def staged_update_meta_path() -> Path:
    from .storage import app_data_dir

    return app_data_dir() / "staged_update.json"


def rollback_marker_path() -> Path:
    from .storage import app_data_dir

    return app_data_dir() / "update_rollback.json"


def save_staged_update_meta(version: str, installer_path: str, sha256: str = "", path: Path | None = None) -> None:
    import json

    target = path or staged_update_meta_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(
            {"version": version, "path": installer_path, "sha256": sha256, "staged_at": time.time()},
            indent=2,
        ),
        encoding="utf-8",
    )


def load_staged_update_meta(path: Path | None = None) -> dict | None:
    import json

    target = path or staged_update_meta_path()
    if not target.is_file():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("version") and data.get("path"):
            if Path(data["path"]).is_file():
                return data
    except Exception:
        pass
    return None


def clear_staged_update_meta(path: Path | None = None) -> None:
    target = path or staged_update_meta_path()
    try:
        target.unlink(missing_ok=True)
    except Exception:
        pass


def write_rollback_marker(previous_version: str, target_version: str, path: Path | None = None) -> None:
    import json

    target = path or rollback_marker_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(
            {
                "previous_version": previous_version,
                "target_version": target_version,
                "written_at": time.time(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def load_rollback_marker(path: Path | None = None) -> dict | None:
    import json

    target = path or rollback_marker_path()
    if not target.is_file():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def clear_rollback_marker(path: Path | None = None) -> None:
    target = path or rollback_marker_path()
    try:
        target.unlink(missing_ok=True)
    except Exception:
        pass

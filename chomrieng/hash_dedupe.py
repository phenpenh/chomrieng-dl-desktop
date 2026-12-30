from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

_MEDIA_EXTS = {
    ".mp4", ".mkv", ".webm", ".mov", ".avi", ".flv", ".ts",
    ".mp3", ".m4a", ".flac", ".wav", ".opus", ".ogg", ".aac",
    ".zip", ".rar", ".7z", ".pdf", ".apk",
}


@dataclass(frozen=True)
class DuplicateGroup:
    sha256: str
    size_bytes: int
    files: tuple[Path, ...]

    @property
    def reclaimable_bytes(self) -> int:
        return max(0, (len(self.files) - 1) * self.size_bytes)


def compute_sha256(path: Path, chunk_size: int = 256 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def find_duplicate_files(
    folders: list[Path | str],
    min_size_bytes: int = 1024,
    extensions: set[str] | None = None,
) -> list[DuplicateGroup]:
    """Find content-identical files across folders using size pre-filter + SHA-256."""
    allowed = {e.lower() for e in (extensions or _MEDIA_EXTS)}
    by_size: dict[int, list[Path]] = {}
    seen_paths: set[Path] = set()

    for raw_folder in folders:
        folder = Path(raw_folder)
        if not folder.is_dir():
            continue
        for fp in folder.rglob("*"):
            if not fp.is_file():
                continue
            try:
                resolved = fp.resolve()
                if resolved in seen_paths:
                    continue
                seen_paths.add(resolved)
                if allowed and fp.suffix.lower() not in allowed:
                    continue
                sz = fp.stat().st_size
                if sz < min_size_bytes:
                    continue
                by_size.setdefault(sz, []).append(fp)
            except OSError:
                continue

    groups: list[DuplicateGroup] = []
    for sz, candidates in by_size.items():
        if len(candidates) < 2:
            continue
        by_hash: dict[str, list[Path]] = {}
        for fp in candidates:
            try:
                digest = compute_sha256(fp)
                by_hash.setdefault(digest, []).append(fp)
            except OSError:
                continue
        for digest, matched in by_hash.items():
            if len(matched) >= 2:
                groups.append(DuplicateGroup(sha256=digest, size_bytes=sz, files=tuple(sorted(matched))))

    groups.sort(key=lambda g: g.reclaimable_bytes, reverse=True)
    return groups


def total_reclaimable_bytes(groups: list[DuplicateGroup]) -> int:
    return sum(g.reclaimable_bytes for g in groups)

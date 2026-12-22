from pathlib import Path

from chomrieng.engine import extract_url, is_playlist_url, is_url
from chomrieng.models import (
    AppLanguage,
    AppSettings,
    AudioFormat,
    AudioQuality,
    DownloadedTrack,
    ThemeMode,
    format_duration,
    format_file_size,
    sanitize_filename,
)
from chomrieng.search_client import PLAYLISTS_PARAMS, TRACKS_PARAMS
from chomrieng.storage import Storage


def test_format_duration():
    assert format_duration(0) == ""
    assert format_duration(45) == "0:45"
    assert format_duration(185) == "3:05"
    assert format_duration(3729) == "1:02:09"


def test_format_file_size():
    assert format_file_size(0) == ""
    assert format_file_size(512) == "512 B"
    assert format_file_size(24 * 1024) == "24 KB"
    assert format_file_size(int(4.5 * 1024 * 1024)) == "4.5 MB"


def test_sanitize_filename_keeps_khmer():
    assert sanitize_filename("Artist: Song / Test*? <2026>..") == "Artist Song Test 2026"
    khmer = "ព្រាប សុវត្ថិ - បទចម្រៀងថ្មី"
    assert sanitize_filename(khmer) == khmer


def test_url_and_playlist_detection():
    from chomrieng.engine import extract_video_id, normalize_url

    assert is_url("https://music.youtube.com/watch?v=4adgQhWKoLk")
    assert is_url("https://youtu.be/4adgQhWKoLk")
    assert is_url("music.youtube.com/watch?v=4adgQhWKoLk")
    assert is_url("Check out https://music.youtube.com/watch?v=4adgQhWKoLk")
    assert not is_url("TEPPISETH How Dare You")

    assert normalize_url("music.youtube.com/watch?v=4adgQhWKoLk") == "https://music.youtube.com/watch?v=4adgQhWKoLk"
    assert extract_video_id("https://music.youtube.com/watch?v=4adgQhWKoLk&si=xyz") == "4adgQhWKoLk"
    assert extract_video_id("https://youtu.be/4adgQhWKoLk?si=xyz") == "4adgQhWKoLk"
    assert extract_video_id("https://youtube.com/shorts/4adgQhWKoLk") == "4adgQhWKoLk"

    assert is_playlist_url("https://music.youtube.com/playlist?list=PLZ7ItSoZQRjGnjYMduQt")
    assert not is_playlist_url("https://music.youtube.com/watch?v=4adgQhWKoLk&list=RD4adgQhWKoLk")
    assert is_playlist_url("https://music.youtube.com/watch?v=4adgQhWKoLk&list=PL12345")
    assert extract_url("Check out https://music.youtube.com/watch?v=4adgQhWKoLk).") == "https://music.youtube.com/watch?v=4adgQhWKoLk"


def test_verified_search_params_present():
    assert TRACKS_PARAMS == "EgWKAQIQAWoMEAQQBRAVEAoQEBAR"
    assert PLAYLISTS_PARAMS == "EgeKAQQoAEABagwQBBAFEBUQChAQEBE%3D"


def test_storage_roundtrip(tmp_path: Path):
    storage = Storage(base_dir=tmp_path)
    settings = AppSettings(
        default_format=AudioFormat.FLAC,
        default_quality=AudioQuality.BEST,
        language=AppLanguage.ENGLISH,
        theme_mode=ThemeMode.SYSTEM,
        output_dir=str(tmp_path / "Music"),
    )
    storage.save_settings(settings)
    loaded = storage.load_settings()
    assert loaded.default_format == AudioFormat.FLAC
    assert loaded.theme_mode == ThemeMode.SYSTEM
    assert loaded.language == AppLanguage.ENGLISH

    track = DownloadedTrack(
        source_id="abc",
        title="How Dare You",
        artist="Tep Piseth",
        format="mp3",
        quality="320",
        file_name="Tep Piseth - How Dare You.mp3",
        file_path=str(tmp_path / "song.mp3"),
        file_size_bytes=5_000_000,
    )
    storage.save_library([track])
    lib = storage.load_library()
    assert len(lib) == 1
    assert lib[0].title == "How Dare You"


def test_concurrency_clamping_and_roundtrip(tmp_path: Path):
    from chomrieng.models import clamp_concurrency

    assert clamp_concurrency(0) == 1
    assert clamp_concurrency(-3) == 1
    assert clamp_concurrency(3) == 3
    assert clamp_concurrency(5) == 5
    assert clamp_concurrency(99) == 5
    assert clamp_concurrency("bad") == 3

    storage = Storage(base_dir=tmp_path)
    assert storage.load_settings().max_concurrent_downloads == 3
    storage.save_settings(AppSettings(max_concurrent_downloads=5))
    assert storage.load_settings().max_concurrent_downloads == 5

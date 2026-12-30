from pathlib import Path

from chomrieng.engine import (
    YtDlpEngine,
    extract_all_urls,
    extract_url,
    extract_video_id,
    is_playlist_url,
    is_url,
    normalize_url,
)
from chomrieng.lyrics import clean_query_text
from chomrieng.models import (
    AppLanguage,
    AppSettings,
    AudioFormat,
    AudioQuality,
    DownloadedTrack,
    DownloadTask,
    ThemeMode,
    TrackItem,
    clamp_concurrency,
    format_duration,
    format_file_size,
    sanitize_filename,
)
from chomrieng.search_client import PLAYLISTS_PARAMS, TRACKS_PARAMS
from chomrieng.storage import Storage
from chomrieng.updater import is_version_newer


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

    multi = extract_all_urls(
        "https://music.youtube.com/watch?v=4adgQhWKoLk\nhttps://youtu.be/4adgQhWKoLk\nhttps://music.youtube.com/watch?v=4adgQhWKoLk"
    )
    assert len(multi) == 2


def test_playlist_subfolder_and_numbering(tmp_path: Path):
    eng = YtDlpEngine()
    track = TrackItem(id="abc", title="Song One", artist="Singer", url="https://youtu.be/abc")
    task = DownloadTask(
        track=track,
        playlist_title="Khmer: Hits?",
        playlist_index=3,
        playlist_subfolder=True,
        number_playlist_tracks=True,
        output_dir=str(tmp_path),
    )
    out_dir = eng.build_output_dir(task)
    assert out_dir.name == "Khmer Hits"
    assert out_dir.is_dir()
    assert eng.build_output_stem(task) == "03 - Singer - Song One"


def test_lyrics_cleaning_and_updater_semver():
    assert clean_query_text("How Dare You (Official Music Video) [HD]") == "How Dare You"
    assert clean_query_text("Neang Davin - Topic") == "Neang Davin"
    assert is_version_newer("1.2.0", "1.1.0")
    assert not is_version_newer("1.1.0", "1.1.0")
    assert not is_version_newer("1.0.9", "1.1.0")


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
        fetch_lyrics=True,
        playlist_subfolder=True,
        number_playlist_tracks=True,
        skip_duplicates=True,
        clipboard_watch=True,
        close_to_tray=False,
        cookies_browser="chrome",
        search_history=["VannDa", "Tep Piseth"],
    )
    storage.save_settings(settings)
    loaded = storage.load_settings()
    assert loaded.default_format == AudioFormat.FLAC
    assert loaded.fetch_lyrics is True
    assert loaded.clipboard_watch is True
    assert loaded.close_to_tray is False
    assert loaded.cookies_browser == "chrome"
    assert loaded.search_history == ["VannDa", "Tep Piseth"]

    track = DownloadedTrack(
        source_id="abc",
        title="How Dare You",
        artist="Tep Piseth",
        format="mp3",
        quality="320",
        file_name="Tep Piseth - How Dare You.mp3",
        file_path=str(tmp_path / "song.mp3"),
        lyrics_path=str(tmp_path / "song.lrc"),
        file_size_bytes=5_000_000,
    )
    storage.save_library([track])
    lib = storage.load_library()
    assert len(lib) == 1
    assert lib[0].lyrics_path.endswith(".lrc")


def test_concurrency_clamping_and_roundtrip(tmp_path: Path):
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


def test_lrc_karaoke_parser_and_active_index():
    from chomrieng.lyrics import find_active_lrc_index, parse_lrc_lines

    sample = "[00:01.50] Hello\n[00:05.00] World\n[00:10.25] Khmer Song"
    lines = parse_lrc_lines(sample)
    assert len(lines) == 3
    assert lines[0] == (1500, "Hello")
    assert lines[1] == (5000, "World")
    assert lines[2] == (10250, "Khmer Song")
    assert find_active_lrc_index(lines, 500) == 0
    assert find_active_lrc_index(lines, 6000) == 1
    assert find_active_lrc_index(lines, 15000) == 2
    assert parse_lrc_lines("plain text only") == []


def test_filename_template_time_and_speed_parsers():
    from chomrieng.models import parse_speed_limit_bytes, parse_time_seconds, render_filename_template

    assert render_filename_template("{index} - {title}", "Song", "Art", "Alb", index=2) == "02 - Song"
    assert render_filename_template("{artist} - {title}", "Art - Song", "Art") == "Art - Song"
    assert render_filename_template("{album} - {title}", "Song", "Art", "Hits") == "Hits - Song"

    assert parse_time_seconds("45") == 45
    assert parse_time_seconds("1:30") == 90
    assert parse_time_seconds("1:02:03") == 3723
    assert parse_time_seconds("") is None

    assert parse_speed_limit_bytes("500K") == 500 * 1024
    assert parse_speed_limit_bytes("2M") == 2 * 1024 * 1024
    assert parse_speed_limit_bytes("") is None


def test_fuzzy_duplicate_and_m3u8_export(tmp_path: Path):
    from chomrieng.engine import write_m3u8_playlist
    from chomrieng.models import is_fuzzy_duplicate

    existing = [
        DownloadedTrack(
            source_id="id_audio",
            title="LAOR-ល្អ",
            artist="Neang Davin",
            format="mp3",
            quality="320",
            file_name="song.mp3",
            file_path=str(tmp_path / "song.mp3"),
            duration_sec=210,
        )
    ]
    assert is_fuzzy_duplicate("LAOR-ល្អ (Official Music Video)", "Neang Davin - Topic", 212, existing, source_id="id_mv")
    assert not is_fuzzy_duplicate("Different Song", "Neang Davin", 210, existing, source_id="id_other")

    m3u = write_m3u8_playlist(tmp_path / "mix.m3u8", existing, title="Khmer Mix")
    content = m3u.read_text(encoding="utf-8")
    assert "#EXTM3U" in content
    assert "#PLAYLIST:Khmer Mix" in content
    assert "Neang Davin - LAOR-ល្អ" in content


def test_watched_playlists_and_advanced_settings_roundtrip(tmp_path: Path):
    from chomrieng.models import WatchedPlaylist

    storage = Storage(base_dir=tmp_path)
    s = AppSettings(
        normalize_audio=True,
        filename_template="{index} - {artist} - {title}",
        export_m3u8=True,
        speed_limit="2M",
        proxy_url="socks5://127.0.0.1:1080",
        custom_ytdlp_args="--geo-bypass",
        watched_playlists=[WatchedPlaylist(id="PL1", title="Top KH", url="https://music.youtube.com/playlist?list=PL1", known_count=12)],
    )
    storage.save_settings(s)
    loaded = storage.load_settings()
    assert loaded.normalize_audio is True
    assert loaded.filename_template == "{index} - {artist} - {title}"
    assert loaded.speed_limit == "2M"
    assert loaded.proxy_url == "socks5://127.0.0.1:1080"
    assert len(loaded.watched_playlists) == 1
    assert loaded.watched_playlists[0].title == "Top KH"


def test_wifi_share_server_serves_listing(tmp_path: Path):
    import requests
    from chomrieng.wifi_share import WifiShareServer

    audio = tmp_path / "demo.mp3"
    audio.write_bytes(b"fake-mp3-data")
    tr = DownloadedTrack(
        source_id="x1",
        title="Demo KH",
        artist="Artist",
        format="mp3",
        quality="320",
        file_name="demo.mp3",
        file_path=str(audio),
        file_size_bytes=audio.stat().st_size,
    )
    srv = WifiShareServer(lambda: [tr])
    url = srv.start()
    try:
        r = requests.get(url, timeout=4)
        assert r.ok
        assert "Demo KH" in r.text
        dl = requests.get(f"{url}/dl/0", timeout=4)
        assert dl.ok
        assert dl.content == b"fake-mp3-data"
    finally:
        srv.stop()


def test_khun_v2_rebrand_categories_and_direct_url_detection():
    from chomrieng import APP_NAME, APP_VERSION
    from chomrieng.models import FileCategory, classify_file_category, is_direct_file_url

    assert APP_NAME == "KHUN Download Manager"
    assert APP_VERSION == "8.0.0"

    assert is_direct_file_url("https://example.com/files/archive.zip")
    assert is_direct_file_url("https://cdn.example.org/videos/movie.mp4?token=1")
    assert not is_direct_file_url("https://www.youtube.com/watch?v=4adgQhWKoLk")
    assert not is_direct_file_url("https://www.tiktok.com/@user/video/12345")
    assert not is_direct_file_url("https://www.facebook.com/reel/12345")

    assert classify_file_category("clip.mp4") == FileCategory.VIDEO
    assert classify_file_category("song.flac") == FileCategory.AUDIO
    assert classify_file_category("report.pdf") == FileCategory.DOCUMENT
    assert classify_file_category("bundle.7z") == FileCategory.ARCHIVE
    assert classify_file_category("setup.exe") == FileCategory.PROGRAM
    assert classify_file_category("mystery.dat") == FileCategory.OTHER


def test_khun_v2_settings_and_universal_urls_roundtrip(tmp_path: Path):
    from chomrieng.models import MediaMode, PostAction, VideoFormat, VideoQuality, clamp_connections

    assert clamp_connections(0) == 1
    assert clamp_connections(4) == 4
    assert clamp_connections(99) == 8

    urls = extract_all_urls(
        "https://www.tiktok.com/@abc/video/123\nhttps://example.com/file.zip\nhttps://youtu.be/4adgQhWKoLk"
    )
    assert len(urls) == 3

    storage = Storage(base_dir=tmp_path)
    s = AppSettings(
        default_media_mode=MediaMode.VIDEO,
        default_video_format=VideoFormat.MKV,
        default_video_quality=VideoQuality.P2160,
        download_subtitles=True,
        subtitle_lang="km,en",
        embed_subtitles=True,
        direct_connections=8,
        schedule_time="23:45",
        post_action=PostAction.SLEEP,
        video_output_dir=str(tmp_path / "Videos"),
        downloads_output_dir=str(tmp_path / "Downloads"),
    )
    storage.save_settings(s)
    loaded = storage.load_settings()
    assert loaded.default_media_mode == MediaMode.VIDEO
    assert loaded.default_video_format == VideoFormat.MKV
    assert loaded.default_video_quality == VideoQuality.P2160
    assert loaded.download_subtitles is True
    assert loaded.direct_connections == 8
    assert loaded.schedule_time == "23:45"
    assert loaded.post_action == PostAction.SLEEP


def test_direct_http_segmented_download(tmp_path: Path):
    import http.server
    import threading
    from chomrieng.direct_dl import download_direct_file

    payload = (b"KHUN-DOWNLOAD-MANAGER-2026-" * 30000)  # ~810 KB -> triggers segmented Range download

    class RangeHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_HEAD(self):
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Disposition", 'attachment; filename="sample_khun.bin"')
            self.end_headers()

        def do_GET(self):
            rng = self.headers.get("Range")
            if rng and rng.startswith("bytes="):
                start_s, end_s = rng[6:].split("-", 1)
                start = int(start_s)
                end = int(end_s) if end_s else len(payload) - 1
                chunk = payload[start : end + 1]
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{end}/{len(payload)}")
                self.send_header("Content-Length", str(len(chunk)))
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                self.wfile.write(chunk)
            else:
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RangeHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        ev = threading.Event()
        seen_prog = []
        out_path, size = download_direct_file(
            url=f"http://127.0.0.1:{port}/sample_khun.bin",
            output_dir=tmp_path,
            connections=4,
            cancel_event=ev,
            on_progress=lambda pct, spd, eta, conv: seen_prog.append(pct),
        )
        assert size == len(payload)
        assert Path(out_path).read_bytes() == payload
        assert seen_prog and max(seen_prog) >= 0.99
    finally:
        server.shutdown()
        server.server_close()


def test_v3_site_subfolders_and_hls_parser():
    from chomrieng.engine import parse_hls_variants_text
    from chomrieng.models import site_subfolder_for_url

    assert site_subfolder_for_url("https://www.tiktok.com/@u/video/123") == "TikTok"
    assert site_subfolder_for_url("https://www.facebook.com/watch/?v=1") == "Facebook"
    assert site_subfolder_for_url("https://youtu.be/j8PAl1NZfK4") == "YouTube"
    assert site_subfolder_for_url("https://cdn.example.org/v.mp4") == "Cdn"

    m3u8 = """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=800000,RESOLUTION=640x360
360p/index.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=2800000,RESOLUTION=1280x720
720p/index.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=5500000,RESOLUTION=1920x1080
1080p/index.m3u8
"""
    variants = parse_hls_variants_text(m3u8, base_url="https://stream.example.com/live/master.m3u8")
    assert [v.height for v in variants] == [1080, 720, 360]
    assert variants[0].format_id == "hls:https://stream.example.com/live/1080p/index.m3u8"


def test_v3_bridge_server_auth_and_dispatch():
    import requests
    from chomrieng.bridge import BrowserBridgeServer

    received = []
    srv = BrowserBridgeServer(port=0, token="secret123", on_download=lambda p: received.append(p))
    assert srv.start()
    # Grab ephemeral assigned port
    srv.port = srv._server.server_address[1]
    try:
        from chomrieng import APP_VERSION

        health = requests.get(f"{srv.base_url}/health", timeout=5)
        assert health.status_code == 200
        assert health.json()["version"] == APP_VERSION

        unauth = requests.post(f"{srv.base_url}/add-download", json={"url": "https://example.com/v.mp4"}, timeout=5)
        assert unauth.status_code == 401

        ok = requests.post(
            f"{srv.base_url}/add-download",
            headers={"X-KHUN-Token": "secret123"},
            json={"url": "https://example.com/v.mp4", "referer": "https://example.com/", "mode": "video"},
            timeout=5,
        )
        assert ok.status_code == 200
        assert ok.json()["ok"] is True
        assert len(received) == 1
        assert received[0]["referer"] == "https://example.com/"
    finally:
        srv.stop()


def test_v3_settings_roundtrip(tmp_path: Path):
    storage = Storage(base_dir=tmp_path)
    s = AppSettings(
        sponsorblock_enabled=True,
        site_subfolder_rules=True,
        impersonate_enabled=True,
        gallery_dl_fallback=True,
        ytdlp_channel="nightly",
        browser_bridge_enabled=True,
        browser_bridge_port=18999,
        bridge_token="tok_abc",
    )
    storage.save_settings(s)
    loaded = storage.load_settings()
    assert loaded.sponsorblock_enabled is True
    assert loaded.site_subfolder_rules is True
    assert loaded.ytdlp_channel == "nightly"
    assert loaded.browser_bridge_port == 18999
    assert loaded.bridge_token == "tok_abc"


def test_v4_error_assistant_cli_and_native_host(tmp_path: Path):
    from chomrieng.error_helper import diagnose_download_error
    from main import _parse_cli_launch
    import khun_native_host

    assert diagnose_download_error("HTTP Error 403: Forbidden").suggested_action == "headers"
    assert diagnose_download_error("Sign in to confirm you're not a bot").suggested_action == "cookies"
    assert diagnose_download_error("DRM Widevine protected").code == "drm"
    assert diagnose_download_error("HTTP 410 Gone expired").suggested_action == "refresh_link"
    assert diagnose_download_error("Unsupported URL: foo").suggested_action == "update_nightly"

    u, wiz = _parse_cli_launch(["KHUNDownloadManager.exe", "khundm://download?url=https%3A%2F%2Fexample.com%2Fv.mp4", "--setup-extension"])
    assert u == "https://example.com/v.mp4"
    assert wiz is True

    # Native host ping/unknown action smoke test
    assert khun_native_host.handle_message({"action": "ping"})["ok"] is True
    assert khun_native_host.handle_message({"action": "bad_op"})["ok"] is False

    storage = Storage(base_dir=tmp_path)
    s = AppSettings(bridge_ask_before_download=False, playlist_max_items=25, playlist_date_after="2026-01-01")
    storage.save_settings(s)
    loaded = storage.load_settings()
    assert loaded.bridge_ask_before_download is False
    assert loaded.playlist_max_items == 25
    assert loaded.playlist_date_after == "2026-01-01"


def test_v5_adblock_site_rules_and_browser_helpers(tmp_path: Path):
    from chomrieng.adblock import AdBlockEngine
    from chomrieng.site_rules import (
        SiteRule,
        build_anti_hotlink_header_variants,
        load_site_rules,
        merge_headers_for_url,
        save_site_rules,
    )
    from chomrieng.ui.browser_view import (
        classify_media_type,
        is_sniffable_media_url,
        normalize_browser_input,
    )

    # AdBlock built-in + EasyList/ABP parser + exception + whitelist + cosmetic CSS
    ab = AdBlockEngine(enabled=True, popup_shield=True)
    ab.reset_to_builtin()
    assert ab.should_block("https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js", "https://example.com/")
    assert ab.should_block("https://popads.net/pop.js", "https://movies.example.com/")
    assert not ab.should_block("https://www.youtube.com/watch?v=abc", "https://www.youtube.com/")
    assert ab.blocked_count("https://example.com/") == 1

    added = ab.parse_filter_text(
        """! Comment
||eviltracker.test^
@@||safe.eviltracker.test^
example.org##.custom-ad-banner
/ads/video_preroll
"""
    )
    assert added >= 3
    assert ab.should_block("https://sub.eviltracker.test/a.js", "https://news.com/")
    assert not ab.should_block("https://safe.eviltracker.test/ok.js", "https://news.com/")
    assert ab.should_block("https://cdn.example.com/ads/video_preroll.js", "https://news.com/")
    css = ab.get_cosmetic_css("https://example.org/watch")
    assert ".custom-ad-banner" in css
    assert ".adsbygoogle" in css

    assert ab.toggle_whitelist("https://example.org/watch") is True
    assert not ab.should_block("https://popads.net/pop.js", "https://example.org/watch")
    assert ab.get_cosmetic_css("https://example.org/watch") == ""
    assert ab.toggle_whitelist("https://example.org/watch") is False

    # Site rules JSON roundtrip & anti-hotlink header variants
    rules_file = tmp_path / "site_rules.json"
    rules = [SiteRule(host_pattern="cdn.myvideo.kh", headers={"Referer": "https://myvideo.kh/"}, prefer_engine="direct")]
    save_site_rules(rules, rules_file)
    loaded_rules = load_site_rules(rules_file)
    assert len(loaded_rules) == 1
    merged = merge_headers_for_url("https://cdn.myvideo.kh/v.mp4", {"User-Agent": "TestUA"}, loaded_rules)
    assert merged["Referer"] == "https://myvideo.kh/"
    assert merged["User-Agent"] == "TestUA"
    variants = build_anti_hotlink_header_variants("https://cdn.example.com/a.mp4", {"Referer": "https://other.site/"})
    assert len(variants) >= 3
    assert any("Referer" not in v for v in variants)

    # Browser helpers
    assert is_sniffable_media_url("https://cdn.example.com/master.m3u8?token=1")
    assert is_sniffable_media_url("https://cdn.example.com/movie.mp4")
    assert not is_sniffable_media_url("blob:https://youtube.com/123")
    assert not is_sniffable_media_url("https://cdn.example.com/thumb.png")
    assert classify_media_type("https://x.com/a.m3u8") == "HLS M3U8"
    assert classify_media_type("https://x.com/a.mpd") == "DASH MPD"
    assert normalize_browser_input("youtube.com") == "https://youtube.com"
    assert normalize_browser_input("khmer remix 2026").startswith("https://www.google.com/search?q=")

    # AppSettings v5 roundtrip
    storage = Storage(base_dir=tmp_path)
    s = AppSettings(
        adblock_enabled=True,
        adblock_popup_shield=False,
        adblock_whitelist=["trusted.example.com"],
        browser_bookmarks=[{"title": "YT", "url": "https://www.youtube.com"}],
        browser_history=[{"title": "Test", "url": "https://example.com"}],
    )
    storage.save_settings(s)
    loaded = storage.load_settings()
    assert loaded.adblock_enabled is True
    assert loaded.adblock_popup_shield is False
    assert loaded.adblock_whitelist == ["trusted.example.com"]
    assert loaded.browser_bookmarks[0]["url"] == "https://www.youtube.com"
    assert loaded.browser_history[0]["title"] == "Test"


def test_v6_autoupdate_pause_rss_diagnostics_and_lan_sync(tmp_path: Path):
    import json
    import zipfile
    import requests
    from chomrieng.adblock import AdBlockEngine
    from chomrieng.diagnostics import export_diagnostics_zip, sanitize_settings_dict
    from chomrieng.rss_watcher import parse_feed_xml
    from chomrieng.updater import (
        compute_file_sha256,
        parse_sha256_sums,
        should_auto_check,
        verify_file_sha256,
    )
    from chomrieng.wifi_share import WifiShareServer

    # 1. Updater SHA-256 + auto-check interval
    sample_file = tmp_path / "KHUN-Download-Manager-Setup-v6.0.0.exe"
    sample_file.write_bytes(b"khun-installer-payload-v6")
    digest = compute_file_sha256(sample_file)
    sums_text = f"{digest}  KHUN-Download-Manager-Setup-v6.0.0.exe\n"
    assert parse_sha256_sums(sums_text, "KHUN-Download-Manager-Setup-v6.0.0.exe") == digest
    assert verify_file_sha256(sample_file, digest) is True
    assert verify_file_sha256(sample_file, "0" * 64) is False
    assert should_auto_check(0.0, 24.0, now_ts=1000.0) is True
    assert should_auto_check(1000.0, 24.0, now_ts=1000.0 + 3600.0) is False
    assert should_auto_check(1000.0, 24.0, now_ts=1000.0 + 25 * 3600.0) is True

    # 2. AdBlock pause timer + custom rules
    ab = AdBlockEngine(enabled=True)
    ab.set_custom_rules("||mycustomad.test^")
    assert ab.should_block("https://sub.mycustomad.test/banner.js", "https://example.com/")
    ab.pause_for_seconds(300)
    assert ab.is_paused() is True
    assert not ab.should_block("https://popads.net/pop.js", "https://example.com/")
    ab.resume()
    assert ab.is_paused() is False
    assert ab.should_block("https://popads.net/pop.js", "https://example.com/")

    # 3. RSS / Atom YouTube channel parser
    atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <title>KHUN Channel</title>
      <entry>
        <title>New Video 2026</title>
        <link rel="alternate" href="https://www.youtube.com/watch?v=xyz123"/>
        <published>2026-12-30T00:00:00Z</published>
      </entry>
    </feed>"""
    atom_items = parse_feed_xml(atom_xml)
    assert len(atom_items) == 1
    assert atom_items[0].url == "https://www.youtube.com/watch?v=xyz123"
    assert atom_items[0].feed_title == "KHUN Channel"

    # 4. Diagnostics zip redaction
    s = AppSettings(
        bridge_token="super-secret-token",
        proxy_url="http://user:pass@proxy.example.com:8080",
        cookies_file="/path/to/cookies.txt",
        browser_history=[{"title": "Private", "url": "https://secret.example"}],
        auto_check_updates=True,
        auto_retry_count=4,
        skipped_version="6.0.1",
        rss_watch_feeds=["https://www.youtube.com/feeds/videos.xml?channel_id=UC123"],
    )
    san = sanitize_settings_dict(s)
    assert san["bridge_token"] == "<redacted>"
    assert "pass@" not in san["proxy_url"]
    assert "browser_history" not in san
    diag_zip = export_diagnostics_zip(tmp_path / "diag.zip", s, [], ytdlp_version="2026.12.01", ffmpeg_found=True)
    with zipfile.ZipFile(diag_zip, "r") as zf:
        names = set(zf.namelist())
        assert {"summary.json", "settings_sanitized.json", "failed_tasks.json"} <= names
        assert json.loads(zf.read("summary.json"))["version"] == "8.0.0"

    # 5. LAN WifiShareServer /send-link endpoint
    received = []
    ws = WifiShareServer(lambda: [], port=0, on_link_received=lambda u, t: received.append((u, t)))
    base = ws.start()
    try:
        r = requests.post(
            f"{base}/send-link",
            json={"url": "https://example.com/phone_video.mp4", "title": "From Phone"},
            timeout=5,
        )
        assert r.status_code == 200
        assert received == [("https://example.com/phone_video.mp4", "From Phone")]
    finally:
        ws.stop()

    # 6. AppSettings v6 roundtrip
    st = Storage(base_dir=tmp_path)
    st.save_settings(s)
    loaded = st.load_settings()
    assert loaded.auto_check_updates is True
    assert loaded.auto_retry_count == 4
    assert loaded.skipped_version == "6.0.1"
    assert loaded.rss_watch_feeds == ["https://www.youtube.com/feeds/videos.xml?channel_id=UC123"]


def test_v7_phases_14_15_16(tmp_path: Path):
    from chomrieng.bandwidth import effective_speed_limit
    from chomrieng.crypto_backup import decrypt_json_payload, encrypt_json_payload, load_encrypted_backup, save_encrypted_backup
    from chomrieng.error_helper import diagnose_download_error
    from chomrieng.hash_dedupe import find_duplicate_files, total_reclaimable_bytes
    from chomrieng.updater import (
        clear_rollback_marker,
        clear_staged_update_meta,
        load_rollback_marker,
        load_staged_update_meta,
        save_staged_update_meta,
        write_rollback_marker,
    )

    # 1. Phase 14: Staged update meta & rollback guard
    fake_exe = tmp_path / "KHUN-Setup-v7.1.0.exe"
    fake_exe.write_bytes(b"setup-payload")
    meta_file = tmp_path / "staged.json"
    save_staged_update_meta("7.1.0", str(fake_exe), sha256="ab" * 32, path=meta_file)
    staged = load_staged_update_meta(meta_file)
    assert staged is not None and staged["version"] == "7.1.0"
    clear_staged_update_meta(meta_file)
    assert load_staged_update_meta(meta_file) is None

    rb_file = tmp_path / "rb.json"
    write_rollback_marker("7.0.0", "7.1.0", path=rb_file)
    assert load_rollback_marker(rb_file)["target_version"] == "7.1.0"
    clear_rollback_marker(rb_file)
    assert load_rollback_marker(rb_file) is None

    # 2. Phase 15: Cloudflare / anti-bot session hint
    diag = diagnose_download_error("HTTP Error 403 caused by Cloudflare anti-bot challenge")
    assert diag.code == "antibot"
    assert diag.suggested_action == "open_browser"

    # 3. Phase 16: Smart Bandwidth Scheduler
    assert effective_speed_limit("5M", False, "2M", "08:00", "23:00", now_hhmm="02:00") == "5M"
    assert effective_speed_limit("5M", True, "2M", "08:00", "23:00", now_hhmm="14:30") == "2M"
    assert effective_speed_limit("5M", True, "2M", "08:00", "23:00", now_hhmm="02:30") == ""

    # 4. Phase 16: SHA-256 Duplicate File Finder
    d1 = tmp_path / "Movies"
    d2 = tmp_path / "Downloads"
    d1.mkdir()
    d2.mkdir()
    content = b"X" * 4096
    (d1 / "movie_a.mp4").write_bytes(content)
    (d2 / "movie_a_copy.mp4").write_bytes(content)
    (d1 / "unique.mp4").write_bytes(b"Y" * 4096)
    groups = find_duplicate_files([d1, d2])
    assert len(groups) == 1
    assert len(groups[0].files) == 2
    assert total_reclaimable_bytes(groups) == 4096

    # 5. Phase 16: Passphrase-Encrypted Backup (.khunbak)
    payload = {"version": "7.0.0", "bookmarks": [{"title": "YT", "url": "https://www.youtube.com"}]}
    bak_path = save_encrypted_backup(tmp_path / "test.khunbak", payload, "myStrongPass2026")
    assert load_encrypted_backup(bak_path, "myStrongPass2026") == payload
    try:
        load_encrypted_backup(bak_path, "wrongPass")
        assert False, "Should reject wrong passphrase"
    except ValueError:
        pass
    blob = encrypt_json_payload(payload, "abc123")
    tampered = blob[:-2] + (b"AA" if not blob.endswith(b"AA") else b"BB")
    try:
        decrypt_json_payload(tampered, "abc123")
        assert False, "Should detect tampered backup"
    except Exception:
        pass

    # 6. AppSettings v7 roundtrip
    st = Storage(base_dir=tmp_path)
    s = AppSettings(
        bg_download_updates=True,
        bandwidth_schedule_enabled=True,
        bw_day_limit="1.5M",
        bw_day_start="09:00",
        bw_day_end="22:00",
        ui_font_scale=1.1,
    )
    st.save_settings(s)
    loaded = st.load_settings()
    assert loaded.bg_download_updates is True
    assert loaded.bandwidth_schedule_enabled is True
    assert loaded.bw_day_limit == "1.5M"
    assert loaded.ui_font_scale == 1.1


def test_v8_font_scale_and_strings():
    from chomrieng import APP_VERSION
    from chomrieng.strings import ENGLISH, KHMER
    from chomrieng.theme import DARK_PALETTE, build_stylesheet

    assert APP_VERSION == "8.0.0"
    assert "v8.0.0" in KHMER.version_label
    assert "v8.0.0" in ENGLISH.version_label

    css_default = build_stylesheet(DARK_PALETTE, font_scale=1.0)
    css_large = build_stylesheet(DARK_PALETTE, font_scale=1.25)
    assert "font-size: 13px;" in css_default
    assert "font-size: 16px;" in css_large
    assert "font-size: 28px;" in css_large
    assert "font-size: 13.5px;" not in css_default

    # Clamping bounds (0.85 .. 1.35)
    css_tiny = build_stylesheet(DARK_PALETTE, font_scale=0.1)
    assert "font-size: 11px;" in css_tiny
    css_huge = build_stylesheet(DARK_PALETTE, font_scale=5.0)
    assert "font-size: 18px;" in css_huge







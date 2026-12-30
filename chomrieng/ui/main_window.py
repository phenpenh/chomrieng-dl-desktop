from __future__ import annotations

import json
import random
import threading
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QAction,
    QDesktopServices,
    QDragEnterEvent,
    QDropEvent,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QShortcut,
)
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_VERSION
from ..bridge import BrowserBridgeServer
from ..engine import (
    DownloadCancelled,
    YtDlpEngine,
    apply_custom_metadata,
    extract_all_urls,
    is_playlist_url,
    is_url,
    normalize_url,
    record_live_stream,
    update_sidecar_ytdlp,
    write_m3u8_playlist,
)
from ..error_helper import diagnose_download_error
from ..lyrics import fetch_lyrics
from ..models import (
    AppSettings,
    AudioFormat,
    AudioQuality,
    DownloadedTrack,
    DownloadStatus,
    DownloadTask,
    MediaMode,
    PlaylistInfo,
    PostAction,
    RepeatMode,
    SearchFilter,
    ThemeMode,
    TrackItem,
    WatchedPlaylist,
    classify_file_category,
    is_fuzzy_duplicate,
    sanitize_filename,
)
from ..search_client import YouTubeMusicSearchClient
from ..storage import Storage
from ..strings import get_strings
from ..theme import build_stylesheet, resolve_palette
from ..updater import check_for_updates, download_installer
from ..wifi_share import WifiShareServer
from .library_view import LibraryView
from .queue_view import QueueView
from .search_view import SearchView
from ..adblock import AdBlockEngine
from ..autostart import set_windows_autostart
from ..bandwidth import effective_speed_limit
from ..crypto_backup import load_encrypted_backup, save_encrypted_backup
from ..diagnostics import export_diagnostics_zip
from ..hash_dedupe import find_duplicate_files, total_reclaimable_bytes
from ..rss_watcher import fetch_feed_items
from ..site_rules import load_site_rules, site_rules_path
from ..updater import (
    check_for_updates,
    clear_rollback_marker,
    clear_staged_update_meta,
    download_installer,
    launch_silent_installer,
    load_staged_update_meta,
    save_staged_update_meta,
    should_auto_check,
    write_rollback_marker,
)
from .browser_view import BrowserView
from .settings_view import SettingsView
from .widgets import (
    BulkMetadataDialog,
    CustomRulesDialog,
    ExtensionSetupDialog,
    FormatDialog,
    ImageCache,
    LiveRecorderDialog,
    LyricsDialog,
    MediaToolsDialog,
    MiniPlayerBar,
    PlaylistDialog,
    RefreshLinkDialog,
    RssWatcherDialog,
    ShortcutsDialog,
    TrimDialog,
    UpdateDialog,
    WifiShareDialog,
)


class _WorkerSignals(QObject):
    search_done = Signal(int, list, str)
    suggestions_done = Signal(str, list)
    resolve_done = Signal(object, str)
    formats_inspected = Signal(list, str)
    download_progress = Signal(str, float, str, str, bool)
    download_done = Signal(str, str, int, str, str)
    lyrics_loaded = Signal(str, str)
    update_checked = Signal(object, str)
    installer_downloaded = Signal(str, str, str)
    trim_done = Signal(str, str)
    tool_done = Signal(str, str)
    bridge_download_received = Signal(dict)
    ytdlp_updated = Signal(str, str)
    adblock_updated = Signal(int, str)


class _FuncTask(QRunnable):
    def __init__(self, fn) -> None:
        super().__init__()
        self.fn = fn

    def run(self) -> None:
        self.fn()


class MainWindow(QMainWindow):
    def __init__(
        self,
        icon_path: Path | None = None,
        initial_url: str = "",
        open_extension_wizard: bool = False,
    ) -> None:
        super().__init__()
        self._initial_url = (initial_url or "").strip()
        self._open_ext_wizard_on_start = bool(open_extension_wizard)
        self.storage = Storage()
        self.settings: AppSettings = self.storage.load_settings()
        self.library: list[DownloadedTrack] = self.storage.load_library()
        self.tasks: list[DownloadTask] = []
        self._cancel_events: dict[str, threading.Event] = {}
        self._paused_ids: set[str] = set()
        self._active_task_ids: set[str] = set()
        self._retry_attempts: dict[str, int] = {}
        self._session_hint_url = ""
        self._search_seq = 0
        self._last_queue_paint = 0.0
        self._last_clip_url = ""
        self._pending_clip_url = ""
        self._force_quit = False
        self._shuffle = False
        self._repeat_mode = RepeatMode.OFF
        self._icon_path = icon_path
        self.tray: QSystemTrayIcon | None = None
        self._active_lyrics_dlg: LyricsDialog | None = None
        self._active_format_dlg: FormatDialog | None = None
        self._last_sched_fired = ""
        self._sched_timer = QTimer(self)
        self._sched_timer.timeout.connect(self._check_schedule)
        self._sched_timer.start(30_000)
        self.wifi_server = WifiShareServer(
            lambda: list(self.library),
            on_link_received=lambda u, t: self.signals.bridge_download_received.emit(
                {"url": u, "title": t or "Phone Sync", "mode": "video"}
            ),
        )
        self.signals = _WorkerSignals()
        self.bridge_server = BrowserBridgeServer(
            port=self.settings.browser_bridge_port,
            token=self.settings.bridge_token,
            on_download=lambda payload: self.signals.bridge_download_received.emit(payload),
        )
        if not self.settings.bridge_token:
            self.settings.bridge_token = self.bridge_server.token
            self.storage.save_settings(self.settings)
        if self.settings.browser_bridge_enabled:
            self.bridge_server.start()

        self.search_client = YouTubeMusicSearchClient()
        self.search_client.warm_up()
        self.engine = YtDlpEngine()
        self.adblock = AdBlockEngine(
            enabled=self.settings.adblock_enabled,
            popup_shield=self.settings.adblock_popup_shield,
        )
        self.adblock.set_whitelist(self.settings.adblock_whitelist)
        if self.settings.adblock_custom_rules:
            self.adblock.set_custom_rules(self.settings.adblock_custom_rules)
        self.pool = QThreadPool.globalInstance()
        if self.pool.maxThreadCount() < 8:
            self.pool.setMaxThreadCount(8)
        self.image_cache = ImageCache()

        self.setWindowTitle(f"{get_strings(self.settings.language).app_title} — {APP_NAME}")
        self.resize(1140, 760)
        self.setMinimumSize(900, 600)
        self.setAcceptDrops(True)
        if icon_path and icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

        # Audio player
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(0.9)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio_output)
        self._current_track: DownloadedTrack | None = None
        self.player.positionChanged.connect(self._on_player_pos)
        self.player.playbackStateChanged.connect(self._on_player_state)
        self.player.mediaStatusChanged.connect(self._on_media_status)

        self._build_ui()
        self._setup_tray()
        self._setup_media_shortcuts()
        self._wire_signals()
        self._apply_theme()
        self._sync_library_views()
        self.search_view.set_history(self.settings.search_history)
        self.search_view.set_watched_playlists(self.settings.watched_playlists)
        self._switch_tab(0)

        app = QGuiApplication.instance()
        if app is not None:
            try:
                app.styleHints().colorSchemeChanged.connect(self._on_system_scheme_changed)
            except Exception:
                pass
            try:
                app.clipboard().dataChanged.connect(self._on_clipboard_changed)
            except Exception:
                pass

    def _setup_media_shortcuts(self) -> None:
        bindings = [
            (Qt.Key.Key_MediaTogglePlayPause, self._toggle_play),
            (Qt.Key.Key_MediaPlay, lambda: self.player.play()),
            (Qt.Key.Key_MediaPause, lambda: self.player.pause()),
            (Qt.Key.Key_MediaNext, self._play_next),
            (Qt.Key.Key_MediaPrevious, self._play_prev),
            (Qt.Key.Key_MediaStop, self._stop_player),
        ]
        self._shortcuts = []
        for key, fn in bindings:
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.ApplicationShortcut)
            sc.activated.connect(fn)
            self._shortcuts.append(sc)

    def _build_ui(self) -> None:
        strings = get_strings(self.settings.language)
        host = QWidget()
        host.setObjectName("CentralHost")
        self.setCentralWidget(host)

        outer = QVBoxLayout(host)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # v7.0.0 Restart-to-Update banner (Chrome/VS Code style)
        self.restart_banner = QFrame()
        self.restart_banner.setObjectName("CardHighlight")
        rbl = QHBoxLayout(self.restart_banner)
        rbl.setContentsMargins(16, 8, 16, 8)
        self.restart_lbl = QLabel()
        self.restart_btn = QPushButton()
        self.restart_btn.setObjectName("PrimaryBtn")
        self.restart_btn.clicked.connect(self._install_staged_update)
        self.restart_dismiss_btn = QPushButton("✕")
        self.restart_dismiss_btn.setObjectName("SecondaryBtn")
        self.restart_dismiss_btn.setFixedWidth(32)
        self.restart_dismiss_btn.clicked.connect(lambda: self.restart_banner.setVisible(False))
        rbl.addWidget(self.restart_lbl, 1)
        rbl.addWidget(self.restart_btn)
        rbl.addWidget(self.restart_dismiss_btn)
        self.restart_banner.setVisible(False)
        outer.addWidget(self.restart_banner)

        # Clipboard prompt banner
        self.clip_banner = QFrame()
        self.clip_banner.setObjectName("CardHighlight")
        cbl = QHBoxLayout(self.clip_banner)
        cbl.setContentsMargins(16, 8, 16, 8)
        self.clip_lbl = QLabel()
        self.clip_dl_btn = QPushButton()
        self.clip_dl_btn.setObjectName("PrimaryBtn")
        self.clip_dl_btn.clicked.connect(self._accept_clip_url)
        self.clip_dismiss_btn = QPushButton("✕")
        self.clip_dismiss_btn.setObjectName("SecondaryBtn")
        self.clip_dismiss_btn.setFixedWidth(32)
        self.clip_dismiss_btn.clicked.connect(lambda: self.clip_banner.setVisible(False))
        cbl.addWidget(self.clip_lbl, 1)
        cbl.addWidget(self.clip_dl_btn)
        cbl.addWidget(self.clip_dismiss_btn)
        self.clip_banner.setVisible(False)
        outer.addWidget(self.clip_banner)

        # v8.0.0 Session Hint Banner (1-click open verification/login URL in In-App Browser)
        self.session_banner = QFrame()
        self.session_banner.setObjectName("CardHighlight")
        sbl = QHBoxLayout(self.session_banner)
        sbl.setContentsMargins(16, 8, 16, 8)
        self.session_lbl = QLabel()
        self.session_lbl.setWordWrap(True)
        self.session_open_btn = QPushButton()
        self.session_open_btn.setObjectName("PrimaryBtn")
        self.session_open_btn.clicked.connect(self._open_session_hint_in_browser)
        self.session_dismiss_btn = QPushButton("✕")
        self.session_dismiss_btn.setObjectName("SecondaryBtn")
        self.session_dismiss_btn.setFixedWidth(32)
        self.session_dismiss_btn.clicked.connect(lambda: self.session_banner.setVisible(False))
        sbl.addWidget(self.session_lbl, 1)
        sbl.addWidget(self.session_open_btn)
        sbl.addWidget(self.session_dismiss_btn)
        self.session_banner.setVisible(False)
        outer.addWidget(self.session_banner)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(226)
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(14, 20, 14, 16)
        sl.setSpacing(6)

        self.brand_title = QLabel()
        self.brand_title.setObjectName("BrandTitle")
        self.brand_sub = QLabel()
        self.brand_sub.setObjectName("BrandSub")
        sl.addWidget(self.brand_title)
        sl.addWidget(self.brand_sub)
        sl.addSpacing(18)

        self._nav_stack_order = [0, 4, 1, 2, 3]
        self.nav_buttons: list[QPushButton] = []
        for stack_idx in self._nav_stack_order:
            btn = QPushButton()
            btn.setObjectName("NavButton")
            btn.clicked.connect(lambda _=False, i=stack_idx: self._switch_tab(i))
            sl.addWidget(btn)
            self.nav_buttons.append(btn)

        sl.addStretch(1)

        self.toast_lbl = QLabel()
        self.toast_lbl.setObjectName("ToastLabel")
        self.toast_lbl.setWordWrap(True)
        self.toast_lbl.setVisible(False)
        sl.addWidget(self.toast_lbl)
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(lambda: self.toast_lbl.setVisible(False))

        # v8.0.0 Always-visible compact Check Update button in Sidebar
        self.sidebar_update_btn = QPushButton()
        self.sidebar_update_btn.setObjectName("SecondaryBtn")
        self.sidebar_update_btn.clicked.connect(self._check_updates)
        sl.addWidget(self.sidebar_update_btn)

        body.addWidget(sidebar)

        self.stack = QStackedWidget()
        self.search_view = SearchView(self.image_cache, strings)
        self.queue_view = QueueView(
            self.image_cache, strings, concurrency=self.settings.max_concurrent_downloads
        )
        self.library_view = LibraryView(self.image_cache, strings, self.settings.output_dir)
        self.settings_view = SettingsView(
            self.settings,
            strings,
            ytdlp_version=self.engine.ytdlp_version(),
            ffmpeg_found=bool(self.engine.ffmpeg_dir),
            deno_found="deno" in self.engine.js_runtimes,
        )
        self.browser_view = BrowserView(
            adblock=self.adblock,
            s=strings,
            bookmarks=self.settings.browser_bookmarks or None,
            history=self.settings.browser_history or None,
            parent=self,
        )
        self.stack.addWidget(self.search_view)
        self.stack.addWidget(self.queue_view)
        self.stack.addWidget(self.library_view)
        self.stack.addWidget(self.settings_view)
        self.stack.addWidget(self.browser_view)
        body.addWidget(self.stack, 1)

        outer.addLayout(body, 1)

        self.mini_player = MiniPlayerBar(self.image_cache)
        outer.addWidget(self.mini_player)

        self._refresh_strings()

    def _setup_tray(self) -> None:
        self.tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(self)
        if self._icon_path and self._icon_path.is_file():
            tray.setIcon(QIcon(str(self._icon_path)))
        else:
            tray.setIcon(self.windowIcon())
        tray.setToolTip(APP_NAME)
        menu = QMenu()
        self._act_show = QAction("", self)
        self._act_show.triggered.connect(self._restore_from_tray)
        self._act_quit = QAction("", self)
        self._act_quit.triggered.connect(self._quit_app)
        menu.addAction(self._act_show)
        menu.addSeparator()
        menu.addAction(self._act_quit)
        tray.setContextMenu(menu)
        tray.activated.connect(
            lambda reason: self._restore_from_tray()
            if reason == QSystemTrayIcon.ActivationReason.DoubleClick
            else None
        )
        tray.show()
        self.tray = tray
        self._refresh_tray_labels()

    def _refresh_tray_labels(self) -> None:
        if self.tray is not None:
            s = get_strings(self.settings.language)
            self._act_show.setText(s.tray_show)
            self._act_quit.setText(s.tray_quit)

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _quit_app(self) -> None:
        self._force_quit = True
        if self.tray is not None:
            self.tray.hide()
        self.close()

    def closeEvent(self, event) -> None:
        if (
            not self._force_quit
            and self.settings.close_to_tray
            and self.tray is not None
            and self.tray.isVisible()
            and self._active_task_ids
        ):
            event.ignore()
            self.hide()
            return
        self.wifi_server.stop()
        self.bridge_server.stop()
        if hasattr(self, "browser_view") and self.browser_view is not None:
            self.browser_view.cleanup()
        super().closeEvent(event)

    # ---------- Drag & Drop ----------
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasText() and extract_all_urls(event.mimeData().text()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = extract_all_urls(event.mimeData().text())
        if not urls:
            return
        event.acceptProposedAction()
        self._switch_tab(0)
        for u in urls:
            self._resolve_url(u)

    # ---------- Clipboard Watcher ----------
    def _on_clipboard_changed(self) -> None:
        if not self.settings.clipboard_watch:
            return
        text = (QGuiApplication.clipboard().text() or "").strip()
        if not text:
            return
        urls = extract_all_urls(text)
        if not urls:
            return
        candidate = urls[0]
        if candidate == self._last_clip_url:
            return
        self._last_clip_url = candidate
        self._pending_clip_url = candidate
        s = get_strings(self.settings.language)
        self.clip_lbl.setText(f"{s.clipboard_detected}  {candidate[:70]}")
        self.clip_dl_btn.setText(s.download)
        self.clip_banner.setVisible(True)

    def _accept_clip_url(self) -> None:
        self.clip_banner.setVisible(False)
        if self._pending_clip_url:
            self._switch_tab(0)
            self._resolve_url(self._pending_clip_url)

    def _wire_signals(self) -> None:
        self.search_view.query_typed.connect(self._on_query_typed)
        self.search_view.search_submitted.connect(self._on_search_submitted)
        self.search_view.track_clicked.connect(self._on_track_clicked)
        self.search_view.history_cleared.connect(self._clear_history)
        self.search_view.batch_import_clicked.connect(self._import_batch_file)
        self.search_view.sync_playlist_clicked.connect(self._sync_watched_playlist)
        self.search_view.remove_watched_clicked.connect(self._remove_watched_playlist)
        self.search_view.clipboard_empty.connect(
            lambda: self._show_toast(get_strings(self.settings.language).clipboard_empty)
        )

        self.queue_view.cancel_clicked.connect(self._cancel_task)
        self.queue_view.pause_clicked.connect(self._pause_task)
        self.queue_view.resume_clicked.connect(self._resume_task)
        self.queue_view.refresh_link_clicked.connect(self._refresh_task_link)
        self.queue_view.retry_clicked.connect(self._retry_task)
        self.queue_view.retry_all_clicked.connect(self._retry_all_failed)
        self.queue_view.remove_clicked.connect(self._remove_task)
        self.queue_view.copy_log_clicked.connect(self._copy_error_log)
        self.queue_view.clear_completed_clicked.connect(self._clear_completed)
        self.queue_view.concurrency_changed.connect(self._on_concurrency_changed)

        self.library_view.play_clicked.connect(self._play_track)
        self.library_view.delete_clicked.connect(self._delete_track)
        self.library_view.lyrics_clicked.connect(self._open_lyrics_for_track)
        self.library_view.trim_clicked.connect(self._trim_library_track)
        self.library_view.tools_clicked.connect(self._open_media_tools)
        self.library_view.wifi_share_clicked.connect(self._open_wifi_share)
        self.library_view.export_m3u8_clicked.connect(self._export_m3u8)
        self.library_view.bulk_edit_clicked.connect(self._bulk_edit_metadata)

        self.settings_view.settings_changed.connect(self._on_settings_changed)
        self.settings_view.check_updates_clicked.connect(self._check_updates)
        self.settings_view.update_all_clicked.connect(self._update_all)
        self.settings_view.export_backup_clicked.connect(self._export_backup)
        self.settings_view.import_backup_clicked.connect(self._import_backup)
        self.settings_view.copy_bridge_token_clicked.connect(self._copy_bridge_token)
        self.settings_view.open_ext_folder_clicked.connect(self._open_extension_folder)
        self.settings_view.open_ext_wizard_clicked.connect(self._open_extension_wizard)
        self.settings_view.update_ytdlp_clicked.connect(self._update_sidecar_ytdlp)
        self.settings_view.live_recorder_clicked.connect(self._open_live_recorder)
        self.settings_view.update_adblock_clicked.connect(self._update_adblock_filters)
        self.settings_view.open_site_rules_clicked.connect(self._open_site_rules_file)
        self.settings_view.open_custom_rules_clicked.connect(self._open_custom_rules_dialog)
        self.settings_view.open_rss_watcher_clicked.connect(self._open_rss_watcher_dialog)
        self.settings_view.export_diagnostics_clicked.connect(self._export_diagnostics)
        self.settings_view.scan_duplicates_clicked.connect(self._scan_duplicate_hashes)
        self.settings_view.export_enc_backup_clicked.connect(self._export_encrypted_backup)
        self.settings_view.import_enc_backup_clicked.connect(self._import_encrypted_backup)
        self.settings_view.open_shortcuts_clicked.connect(self._open_shortcuts_dialog)

        # Clear rollback marker on healthy launch & show Restart-to-Update banner if staged
        clear_rollback_marker()
        staged = load_staged_update_meta()
        if staged and staged.get("version") != APP_VERSION:
            self._staged_update = staged
            s = get_strings(self.settings.language)
            self.restart_lbl.setText(s.restart_to_update_banner.format(ver=staged["version"]))
            self.restart_btn.setText(s.restart_now_btn)
            self.restart_banner.setVisible(True)
        else:
            self._staged_update = None

        self.browser_view.media_download_requested.connect(self._on_browser_media_download)
        self.browser_view.bookmarks_changed.connect(self._on_browser_bookmarks_changed)
        self.browser_view.history_changed.connect(self._on_browser_history_changed)
        self.browser_view.adblock_state_changed.connect(self._on_adblock_state_changed)
        self.browser_view.update_filters_requested.connect(self._update_adblock_filters)
        self.browser_view.custom_rules_requested.connect(self._open_custom_rules_dialog)

        self.mini_player.toggle_play.connect(self._toggle_play)
        self.mini_player.prev_clicked.connect(self._play_prev)
        self.mini_player.next_clicked.connect(self._play_next)
        self.mini_player.seek_requested.connect(self._seek_to)
        self.mini_player.volume_changed.connect(self.audio_output.setVolume)
        self.mini_player.shuffle_toggled.connect(self._toggle_shuffle)
        self.mini_player.repeat_cycled.connect(self._cycle_repeat)
        self.mini_player.lyrics_clicked.connect(
            lambda: self._open_lyrics_for_track(self._current_track) if self._current_track else None
        )
        self.mini_player.close_clicked.connect(self._stop_player)

        self.signals.search_done.connect(self._on_search_done)
        self.signals.suggestions_done.connect(self._on_suggestions_done)
        self.signals.resolve_done.connect(self._on_resolve_done)
        self.signals.formats_inspected.connect(self._on_formats_inspected)
        self.signals.bridge_download_received.connect(self._on_bridge_download)
        self.signals.ytdlp_updated.connect(self._on_ytdlp_updated)
        self.signals.adblock_updated.connect(self._on_adblock_updated)

        if self._initial_url:
            QTimer.singleShot(350, lambda: self._resolve_url(self._initial_url))
        if self._open_ext_wizard_on_start:
            QTimer.singleShot(500, self._open_extension_wizard)
        # v6.0.0 silent startup auto-update check (non-blocking)
        self._manual_update_check = False
        QTimer.singleShot(4500, self._run_startup_auto_updates)
        self.signals.download_progress.connect(self._on_download_progress)
        self.signals.download_done.connect(self._on_download_done)
        self.signals.lyrics_loaded.connect(self._on_lyrics_loaded)
        self.signals.update_checked.connect(self._on_update_checked)
        self.signals.installer_downloaded.connect(self._on_installer_downloaded)
        self.signals.trim_done.connect(self._on_trim_done)
        self.signals.tool_done.connect(self._on_tool_done)

    def _existing_source_ids(self) -> set[str]:
        return {t.source_id for t in self.library if t.source_id}

    def _sync_library_views(self) -> None:
        self.library_view.set_tracks(self.library)
        self.search_view.set_existing_ids(self._existing_source_ids())

    def _refresh_strings(self) -> None:
        s = get_strings(self.settings.language)
        self.setWindowTitle(f"{s.app_title} — {APP_NAME} v{APP_VERSION}")
        self.brand_title.setText(s.app_title)
        self.brand_sub.setText(s.app_subtitle)
        active = sum(
            1 for t in self.tasks
            if t.status in (DownloadStatus.QUEUED, DownloadStatus.DOWNLOADING, DownloadStatus.CONVERTING)
        )
        labels = [
            f"🔎  {s.tab_search}",
            f"🌐  {s.tab_browser}",
            f"⬇  {s.tab_queue}" + (f" ({active})" if active else ""),
            f"🎵  {s.tab_library}",
            f"⚙  {s.tab_settings}",
        ]
        for btn, txt in zip(self.nav_buttons, labels):
            btn.setText(txt)
        self.search_view.apply_strings(s)
        self.queue_view.apply_strings(s)
        self.library_view.apply_strings(s, self.settings.output_dir)
        self.settings_view.apply_strings(s)
        self.browser_view.apply_strings(s)
        self.sidebar_update_btn.setText(s.sidebar_update_btn.format(ver=APP_VERSION))
        self.session_open_btn.setText(s.session_hint_open_browser)
        self._refresh_tray_labels()

    def _apply_theme(self) -> None:
        palette = resolve_palette(self.settings.theme_mode)
        self.setStyleSheet(build_stylesheet(palette, font_scale=self.settings.ui_font_scale))

    def _effective_speed_limit(self) -> str:
        return effective_speed_limit(
            self.settings.speed_limit,
            self.settings.bandwidth_schedule_enabled,
            self.settings.bw_day_limit,
            self.settings.bw_day_start,
            self.settings.bw_day_end,
        )

    def _open_session_hint_in_browser(self) -> None:
        self.session_banner.setVisible(False)
        url = self._session_hint_url.strip()
        if url:
            self.browser_view.open_url_in_browser(url)
            self._switch_tab(4)

    def _on_system_scheme_changed(self, *_) -> None:
        if self.settings.theme_mode == ThemeMode.SYSTEM:
            self._apply_theme()

    def _switch_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for stack_idx, btn in zip(self._nav_stack_order, self.nav_buttons):
            btn.setProperty("active", stack_idx == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _show_toast(self, message: str) -> None:
        self.toast_lbl.setText(message)
        self.toast_lbl.setVisible(True)
        self._toast_timer.start(3500)

    def _on_settings_changed(self, updated: AppSettings) -> None:
        self.settings = updated
        self.storage.save_settings(updated)
        self.adblock.enabled = updated.adblock_enabled
        self.adblock.popup_shield = updated.adblock_popup_shield
        self.adblock.set_whitelist(updated.adblock_whitelist)
        set_windows_autostart(updated.auto_start_windows)
        self.browser_view._refresh_shield_badge()
        self.queue_view.set_concurrency(updated.max_concurrent_downloads)
        if updated.browser_bridge_enabled and not self.bridge_server.is_running:
            self.bridge_server.start()
        elif not updated.browser_bridge_enabled and self.bridge_server.is_running:
            self.bridge_server.stop()
        self._apply_theme()
        self._refresh_strings()
        self._ensure_worker()

    def _on_concurrency_changed(self, value: int) -> None:
        clamped = max(1, min(5, int(value)))
        self.settings.max_concurrent_downloads = clamped
        self.settings_view.set_concurrency(clamped)
        self.storage.save_settings(self.settings)
        self._ensure_worker()

    def _record_history(self, query: str) -> None:
        q = query.strip()
        if not q or is_url(q):
            return
        updated = [q] + [h for h in self.settings.search_history if h.lower() != q.lower()]
        self.settings.search_history = updated[:15]
        self.storage.save_settings(self.settings)
        self.search_view.set_history(self.settings.search_history)

    def _clear_history(self) -> None:
        self.settings.search_history = []
        self.storage.save_settings(self.settings)
        self.search_view.set_history([])

    # ---------- Search & Resolve ----------
    def _on_query_typed(self, text: str) -> None:
        def job() -> None:
            sug = self.search_client.get_suggestions(text)
            self.signals.suggestions_done.emit(text, sug)

        self.pool.start(_FuncTask(job))

    def _on_suggestions_done(self, query: str, items: list) -> None:
        if self.search_view.search_input.text().strip() == query:
            self.search_view.set_suggestions(items)

    def _on_search_submitted(self, query: str, search_filter: SearchFilter) -> None:
        if is_url(query):
            self._resolve_url(query)
            return

        self._record_history(query)
        self._search_seq += 1
        seq = self._search_seq
        self.search_view.set_loading(True, playlist=False)

        def job() -> None:
            error_msg = ""
            items: list[TrackItem] = []
            try:
                items = self.search_client.search(query, search_filter)
            except Exception as exc:
                error_msg = str(exc)

            if not items:
                try:
                    items = self.engine.search_fallback(query, search_filter)
                    error_msg = ""
                except Exception as exc:
                    error_msg = str(exc) or error_msg

            self.signals.search_done.emit(seq, items, error_msg)

        self.pool.start(_FuncTask(job))

    def _on_search_done(self, seq: int, items: list, error: str) -> None:
        if seq != self._search_seq:
            return
        self.search_view.set_results(items, error=error)

    def _resolve_url(self, url: str) -> None:
        clean = normalize_url(url) or url.strip()
        self.search_view.set_query_text(clean)
        self.search_view.set_loading(True, playlist=is_playlist_url(clean))
        cf = self.settings.cookies_file
        cb = self.settings.cookies_browser
        px = self.settings.proxy_url

        def job() -> None:
            try:
                info = self.engine.resolve_url(
                    clean,
                    cookies_file=cf,
                    cookies_browser=cb,
                    proxy_url=px,
                    use_impersonate=self.settings.impersonate_enabled,
                    playlist_max_items=self.settings.playlist_max_items,
                    date_after=self.settings.playlist_date_after,
                )
                self.signals.resolve_done.emit(info, "")
            except Exception as exc:
                self.signals.resolve_done.emit(None, str(exc))

        self.pool.start(_FuncTask(job))

    def _on_formats_inspected(self, options: list, error: str) -> None:
        dlg = self._active_format_dlg
        if dlg is None:
            return
        if error:
            dlg.inspect_btn.setEnabled(True)
            dlg.inspect_btn.setText(get_strings(self.settings.language).inspect_formats)
            self._show_toast(error)
            return
        dlg.set_inspected_formats(options)

    def _on_resolve_done(self, info: PlaylistInfo | None, error: str) -> None:
        self.search_view.set_loading(False)
        s = get_strings(self.settings.language)
        if error or info is None:
            msg = f"{s.error_occurred}: {error}"
            self.search_view.set_results([], error=msg)
            self._show_toast(msg)
            return
        self.search_view.set_results(info.tracks)
        if len(info.tracks) == 1 and not is_playlist_url(info.url):
            self._open_track_dialog(info.tracks[0])
        else:
            existing = set(self._existing_source_ids())
            for t in info.tracks:
                if is_fuzzy_duplicate(t.title, t.artist, t.duration_sec, self.library, source_id=t.id):
                    existing.add(t.id)
            dlg = PlaylistDialog(self, info, self.settings, s, self.image_cache, existing)
            if dlg.exec():
                selected_pairs, fmt, qual = dlg.selected()
                skipped = len(info.tracks) - len(selected_pairs)
                if dlg.cb_watch.isChecked():
                    self._save_watched_playlist(info)
                self._enqueue_playlist(selected_pairs, fmt, qual, info.title)
                if skipped > 0 and dlg.cb_skip_dups.isChecked():
                    self._show_toast(s.skipped_duplicates_toast.format(count=skipped))
                self._switch_tab(1)

    def _save_watched_playlist(self, info: PlaylistInfo) -> None:
        s = get_strings(self.settings.language)
        entry = WatchedPlaylist(
            id=info.id,
            title=info.title,
            url=info.url,
            last_synced=time.time(),
            known_count=len(info.tracks),
        )
        updated = [entry] + [w for w in self.settings.watched_playlists if w.id != entry.id and w.url != entry.url]
        self.settings.watched_playlists = updated[:20]
        self.storage.save_settings(self.settings)
        self.search_view.set_watched_playlists(self.settings.watched_playlists)
        self._show_toast(s.playlist_watched_toast.format(title=info.title))

    def _sync_watched_playlist(self, wp: WatchedPlaylist) -> None:
        self._resolve_url(wp.url)

    def _remove_watched_playlist(self, pid: str) -> None:
        self.settings.watched_playlists = [w for w in self.settings.watched_playlists if w.id != pid]
        self.storage.save_settings(self.settings)
        self.search_view.set_watched_playlists(self.settings.watched_playlists)

    def _import_batch_file(self) -> None:
        s = get_strings(self.settings.language)
        path, _ = QFileDialog.getOpenFileName(
            self, s.import_batch, "", "Text / CSV (*.txt *.csv);;All files (*.*)"
        )
        if not path:
            return
        try:
            content = Path(path).read_text(encoding="utf-8", errors="replace")
            urls = extract_all_urls(content)
            if not urls:
                self._show_toast(s.no_results)
                return
            self._show_toast(s.batch_imported.format(count=len(urls)))
            new_tasks = [
                DownloadTask(
                    track=TrackItem(id=f"batch_{i}_{int(time.time())}", title=u, artist="Web", url=u),
                    format=self.settings.default_format,
                    quality=self.settings.default_quality,
                    media_mode=self.settings.default_media_mode,
                    video_format=self.settings.default_video_format,
                    video_quality=self.settings.default_video_quality,
                    direct_connections=self.settings.direct_connections,
                    embed_thumbnail=self.settings.embed_thumbnail,
                    crop_thumbnail_square=self.settings.crop_thumbnail_square,
                    embed_metadata=self.settings.embed_metadata,
                    fetch_lyrics=self.settings.fetch_lyrics,
                    normalize_audio=self.settings.normalize_audio,
                    filename_template=self.settings.filename_template,
                    output_dir=self.settings.video_output_dir if self.settings.default_media_mode == MediaMode.VIDEO else self.settings.output_dir,
                    cookies_file=self.settings.cookies_file,
                    cookies_browser=self.settings.cookies_browser,
                    speed_limit=self._effective_speed_limit(),
                    proxy_url=self.settings.proxy_url,
                    custom_ytdlp_args=self.settings.custom_ytdlp_args,
                )
                for i, u in enumerate(urls, 1)
            ]
            self.tasks = new_tasks + self.tasks
            self.queue_view.set_tasks(self.tasks)
            self._refresh_strings()
            self._ensure_worker()
            self._switch_tab(1)
        except Exception as exc:
            QMessageBox.warning(self, s.error_occurred, str(exc))

    def _on_track_clicked(self, track: TrackItem) -> None:
        if track.is_playlist:
            self._resolve_url(track.url)
        else:
            self._open_track_dialog(track)

    def _open_track_dialog(self, track: TrackItem) -> None:
        s = get_strings(self.settings.language)
        dlg = FormatDialog(self, track, self.settings, s, self.image_cache)
        self._active_format_dlg = dlg

        def on_inspect() -> None:
            dlg.inspect_btn.setEnabled(False)
            dlg.inspect_btn.setText(s.inspecting_formats)
            cf = self.settings.cookies_file
            cb = self.settings.cookies_browser
            px = self.settings.proxy_url

            def job() -> None:
                try:
                    opts = self.engine.inspect_formats(
                        track.url,
                        cookies_file=cf,
                        cookies_browser=cb,
                        proxy_url=px,
                        referer=dlg.referer_edit.text().strip() or track.referer,
                        user_agent=dlg.ua_edit.text().strip() or track.user_agent,
                        origin=track.origin,
                        cookie_header=track.cookie_header,
                        use_impersonate=self.settings.impersonate_enabled,
                    )
                    self.signals.formats_inspected.emit(opts, "")
                except Exception as exc:
                    self.signals.formats_inspected.emit([], str(exc))

            self.pool.start(_FuncTask(job))

        dlg.inspect_btn.clicked.connect(on_inspect)
        accepted = dlg.exec()
        self._active_format_dlg = None
        if accepted:
            fmt, qual, embed_thumb, crop_sq, embed_meta, fetch_lrc, title, artist, album = (
                dlg.selected_options()
            )
            norm_audio, trim_start, trim_end = dlg.selected_extra()
            v2 = dlg.selected_v2()
            mode: MediaMode = v2["media_mode"]
            target_dir = (
                self.settings.video_output_dir
                if mode == MediaMode.VIDEO
                else (self.settings.downloads_output_dir if mode == MediaMode.FILE else self.settings.output_dir)
            )
            edited = TrackItem(
                id=track.id,
                title=title,
                artist=artist,
                album=album,
                duration_sec=track.duration_sec,
                thumbnail_url=track.thumbnail_url,
                url=track.url,
                is_playlist=False,
                site_name=track.site_name,
                is_direct_file=track.is_direct_file,
                referer=v2.get("referer") or track.referer,
                user_agent=v2.get("user_agent") or track.user_agent,
                origin=track.origin,
                cookie_header=track.cookie_header,
            )
            task = DownloadTask(
                track=edited,
                format=fmt,
                quality=qual,
                media_mode=mode,
                video_format=v2["video_format"],
                video_quality=v2["video_quality"],
                custom_format_id=v2["custom_format_id"],
                download_subtitles=v2["download_subtitles"],
                subtitle_lang=v2["subtitle_lang"],
                embed_subtitles=v2["embed_subtitles"],
                direct_connections=self.settings.direct_connections,
                embed_thumbnail=embed_thumb,
                crop_thumbnail_square=crop_sq,
                embed_metadata=embed_meta,
                fetch_lyrics=fetch_lrc,
                normalize_audio=norm_audio,
                filename_template=self.settings.filename_template,
                output_dir=target_dir,
                cookies_file=self.settings.cookies_file,
                cookies_browser=self.settings.cookies_browser,
                speed_limit=self._effective_speed_limit(),
                proxy_url=self.settings.proxy_url,
                custom_ytdlp_args=self.settings.custom_ytdlp_args,
                trim_start=trim_start,
                trim_end=trim_end,
                referer=v2.get("referer") or track.referer,
                user_agent=v2.get("user_agent") or track.user_agent,
                origin=track.origin,
                cookie_header=track.cookie_header,
                sponsorblock_remove=bool(v2.get("sponsorblock_remove", self.settings.sponsorblock_enabled)),
                use_impersonate=self.settings.impersonate_enabled,
                site_subfolder=self.settings.site_subfolder_rules,
                gallery_dl_fallback=self.settings.gallery_dl_fallback,
            )
            self.tasks.insert(0, task)
            self.queue_view.set_tasks(self.tasks)
            self._refresh_strings()
            self._show_toast(s.added_toast.format(title=edited.title))
            self._ensure_worker()
            self._switch_tab(1)

    # ---------- Downloads ----------
    def _enqueue_playlist(
        self,
        pairs: list[tuple[TrackItem, int]],
        fmt: AudioFormat,
        qual: AudioQuality,
        playlist_title: str,
    ) -> None:
        if not pairs:
            return
        new_tasks = [
            DownloadTask(
                track=t,
                format=fmt,
                quality=qual,
                embed_thumbnail=self.settings.embed_thumbnail,
                crop_thumbnail_square=self.settings.crop_thumbnail_square,
                embed_metadata=self.settings.embed_metadata,
                fetch_lyrics=self.settings.fetch_lyrics,
                normalize_audio=self.settings.normalize_audio,
                filename_template=self.settings.filename_template,
                playlist_title=playlist_title,
                playlist_index=idx,
                playlist_subfolder=self.settings.playlist_subfolder,
                number_playlist_tracks=self.settings.number_playlist_tracks,
                output_dir=self.settings.output_dir,
                cookies_file=self.settings.cookies_file,
                cookies_browser=self.settings.cookies_browser,
                speed_limit=self._effective_speed_limit(),
                proxy_url=self.settings.proxy_url,
                custom_ytdlp_args=self.settings.custom_ytdlp_args,
            )
            for t, idx in pairs
        ]
        self.tasks = new_tasks + self.tasks
        self.queue_view.set_tasks(self.tasks)
        self._refresh_strings()
        s = get_strings(self.settings.language)
        self._show_toast(s.added_playlist_toast.format(count=len(new_tasks)))
        self._ensure_worker()

    def _ensure_worker(self) -> None:
        limit = max(1, min(5, int(self.settings.max_concurrent_downloads)))
        started_any = False
        while len(self._active_task_ids) < limit:
            next_task = next(
                (t for t in reversed(self.tasks) if t.status == DownloadStatus.QUEUED),
                None,
            )
            if next_task is None:
                break
            self._start_task(next_task)
            started_any = True
        if started_any:
            self.queue_view.set_tasks(self.tasks)

    def _start_task(self, task: DownloadTask) -> None:
        task_id = task.task_id
        self._active_task_ids.add(task_id)
        task.speed_limit = self._effective_speed_limit()
        task.status = DownloadStatus.DOWNLOADING
        task.progress = 0.02
        cancel_ev = threading.Event()
        self._cancel_events[task_id] = cancel_ev

        def job() -> None:
            try:
                def on_prog(pct: float, speed: str, eta: str, converting: bool) -> None:
                    self.signals.download_progress.emit(task_id, pct, speed, eta, converting)

                out_path, size_bytes, lrc_path = self.engine.download_track(task, cancel_ev, on_prog)
                self.signals.download_done.emit(task_id, out_path, size_bytes, lrc_path, "")
            except DownloadCancelled:
                self.signals.download_done.emit(task_id, "", 0, "", "__CANCELLED__")
            except Exception as exc:
                self.signals.download_done.emit(task_id, "", 0, "", str(exc))

        self.pool.start(_FuncTask(job))

    def _on_download_progress(
        self, task_id: str, pct: float, speed: str, eta: str, converting: bool
    ) -> None:
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task is None:
            return
        prev_status = task.status
        task.status = DownloadStatus.CONVERTING if converting else DownloadStatus.DOWNLOADING
        task.progress = pct
        task.speed = speed
        task.eta = eta
        now = time.monotonic()
        if task.status != prev_status or (now - self._last_queue_paint) > 0.2:
            self._last_queue_paint = now
            self.queue_view.set_tasks(self.tasks)

    def _on_download_done(
        self, task_id: str, out_path: str, size_bytes: int, lrc_path: str, error: str
    ) -> None:
        self._active_task_ids.discard(task_id)
        self._cancel_events.pop(task_id, None)
        s = get_strings(self.settings.language)
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task is not None:
            if error == "__CANCELLED__":
                self._retry_attempts.pop(task_id, None)
                if task_id in self._paused_ids:
                    self._paused_ids.discard(task_id)
                    task.status = DownloadStatus.PAUSED
                else:
                    task.status = DownloadStatus.CANCELLED
                task.speed = ""
                task.eta = ""
            elif error:
                diag = diagnose_download_error(error)
                is_km = self.settings.language.value == "km"
                attempts = self._retry_attempts.get(task_id, 0)
                max_retries = max(0, min(5, int(self.settings.auto_retry_count)))
                if diag.suggested_action == "retry" and attempts < max_retries:
                    self._retry_attempts[task_id] = attempts + 1
                    delay_ms = min(15000, 2000 * (2 ** attempts))
                    task.status = DownloadStatus.QUEUED
                    task.error_message = f"{diag.message(is_km)} (Retry {attempts + 1}/{max_retries})"
                    task.speed = ""
                    task.eta = ""
                    self._show_toast(
                        s.auto_retry_toast.format(
                            attempt=attempts + 1, max=max_retries, title=task.track.title[:36]
                        )
                    )
                    QTimer.singleShot(delay_ms, lambda tid=task_id: self._retry_task(tid, reset_count=False))
                else:
                    self._retry_attempts.pop(task_id, None)
                    task.status = DownloadStatus.FAILED
                    task.error_message = f"{diag.message(is_km)}\n[{error[:180]}]"
                    task.speed = ""
                    task.eta = ""
                    if diag.suggested_action in ("open_browser", "headers"):
                        self._session_hint_url = task.referer or task.track.url
                        self.session_lbl.setText(f"{s.session_banner_msg}  {task.track.title[:48]}")
                        self.session_open_btn.setText(s.session_hint_open_browser)
                        self.session_banner.setVisible(True)
            else:
                self._retry_attempts.pop(task_id, None)
                task.status = DownloadStatus.COMPLETED
                task.progress = 1.0
                task.output_path = out_path
                task.lyrics_path = lrc_path
                task.file_size_bytes = size_bytes
                task.speed = ""
                task.eta = ""
                fmt_label = (
                    task.video_format.value
                    if task.media_mode == MediaMode.VIDEO
                    else (Path(out_path).suffix.lstrip(".").lower() or task.format.value)
                )
                qual_label = (
                    task.video_quality.short_label
                    if task.media_mode == MediaMode.VIDEO
                    else ("direct" if task.media_mode == MediaMode.FILE else task.quality.value)
                )
                cat = classify_file_category(out_path or fmt_label).value
                entry = DownloadedTrack(
                    source_id=task.track.id,
                    title=task.track.title,
                    artist=task.track.artist,
                    album=task.track.album or task.playlist_title,
                    duration_sec=task.track.duration_sec,
                    thumbnail_url=task.track.thumbnail_url,
                    format=fmt_label,
                    quality=qual_label,
                    file_name=Path(out_path).name,
                    file_path=out_path,
                    lyrics_path=lrc_path,
                    file_size_bytes=size_bytes,
                    category=cat,
                )
                self.library = [entry] + [
                    x for x in self.library if x.file_path != entry.file_path
                ]
                self.storage.save_library(self.library)
                self._sync_library_views()

                # Auto-export .m3u8 for playlist downloads when enabled
                if task.playlist_title and self.settings.export_m3u8:
                    pl_tracks = [t for t in self.library if t.album == task.playlist_title]
                    if pl_tracks:
                        try:
                            m3u_path = Path(out_path).parent / f"{sanitize_filename(task.playlist_title)}.m3u8"
                            write_m3u8_playlist(m3u_path, pl_tracks, title=task.playlist_title)
                        except Exception:
                            pass

        self.queue_view.set_tasks(self.tasks)
        self._refresh_strings()
        self._ensure_worker()

        # Run optional post-queue action (Sleep / Shutdown) when all queued & active downloads finish
        still_busy = any(
            t.status in (DownloadStatus.QUEUED, DownloadStatus.DOWNLOADING, DownloadStatus.CONVERTING)
            for t in self.tasks
        )
        if not still_busy and not self._active_task_ids and error != "__CANCELLED__":
            self._run_post_action()

    def _pause_task(self, task_id: str) -> None:
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task is None:
            return
        if task.status == DownloadStatus.QUEUED:
            task.status = DownloadStatus.PAUSED
            self.queue_view.set_tasks(self.tasks)
            self._refresh_strings()
            return
        ev = self._cancel_events.get(task_id)
        if ev is not None:
            self._paused_ids.add(task_id)
            ev.set()

    def _resume_task(self, task_id: str) -> None:
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task and task.status == DownloadStatus.PAUSED:
            self._paused_ids.discard(task_id)
            task.status = DownloadStatus.QUEUED
            task.error_message = ""
            self.queue_view.set_tasks(self.tasks)
            self._refresh_strings()
            self._ensure_worker()

    def _refresh_task_link(self, task_id: str) -> None:
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task is None:
            return
        s = get_strings(self.settings.language)
        dlg = RefreshLinkDialog(self, task.track.url, s)
        if not dlg.exec():
            return
        new_url, new_ref = dlg.values()
        if not new_url.lower().startswith(("http://", "https://")):
            return
        task.track.url = new_url
        if new_ref:
            task.referer = new_ref
            task.track.referer = new_ref
        self._paused_ids.discard(task_id)
        task.status = DownloadStatus.QUEUED
        task.error_message = ""
        self.queue_view.set_tasks(self.tasks)
        self._refresh_strings()
        self._ensure_worker()

    def _on_bridge_download(self, payload: dict) -> None:
        import uuid

        url = str(payload.get("url") or "").strip()
        if not url.lower().startswith(("http://", "https://")):
            return
        mode_raw = str(payload.get("mode") or "video").lower()
        mode = MediaMode.FILE if mode_raw == "file" else (MediaMode.AUDIO if mode_raw == "audio" else MediaMode.VIDEO)
        title = str(payload.get("title") or Path(url.split("?")[0]).name or "Browser Media").strip()
        referer = str(payload.get("referer") or "").strip()
        user_agent = str(payload.get("user_agent") or "").strip()
        origin = str(payload.get("origin") or "").strip()
        cookies = str(payload.get("cookies") or "").strip()

        target_dir = (
            self.settings.video_output_dir
            if mode == MediaMode.VIDEO
            else (self.settings.downloads_output_dir if mode == MediaMode.FILE else self.settings.output_dir)
        )
        track = TrackItem(
            id=f"ext_{uuid.uuid4().hex[:10]}",
            title=title[:120],
            artist="Browser Extension",
            url=url,
            site_name="Browser",
            is_direct_file=(mode == MediaMode.FILE),
            referer=referer,
            user_agent=user_agent,
            origin=origin,
            cookie_header=cookies,
        )
        if self.settings.bridge_ask_before_download:
            self._restore_from_tray()
            self._open_track_dialog(track)
            return

        task = DownloadTask(
            track=track,
            format=self.settings.default_format,
            quality=self.settings.default_quality,
            media_mode=mode,
            video_format=self.settings.default_video_format,
            video_quality=self.settings.default_video_quality,
            direct_connections=self.settings.direct_connections,
            download_subtitles=self.settings.download_subtitles,
            subtitle_lang=self.settings.subtitle_lang,
            embed_subtitles=self.settings.embed_subtitles,
            output_dir=target_dir,
            cookies_file=self.settings.cookies_file,
            cookies_browser=self.settings.cookies_browser,
            speed_limit=self._effective_speed_limit(),
            proxy_url=self.settings.proxy_url,
            referer=referer,
            user_agent=user_agent,
            origin=origin,
            cookie_header=cookies,
            sponsorblock_remove=self.settings.sponsorblock_enabled,
            use_impersonate=self.settings.impersonate_enabled,
            site_subfolder=self.settings.site_subfolder_rules,
            gallery_dl_fallback=self.settings.gallery_dl_fallback,
        )
        self.tasks.insert(0, task)
        self.queue_view.set_tasks(self.tasks)
        self._refresh_strings()
        s = get_strings(self.settings.language)
        self._show_toast(s.added_toast.format(title=track.title))
        self._restore_from_tray()
        self._switch_tab(1)
        self._ensure_worker()

    def _copy_bridge_token(self) -> None:
        tok = self.settings.bridge_token or self.bridge_server.token
        QGuiApplication.clipboard().setText(tok)
        self._show_toast(get_strings(self.settings.language).token_copied)

    def _find_extension_dir(self) -> Path | None:
        import sys

        if getattr(sys, "frozen", False):
            candidates = [
                Path(sys.executable).resolve().parent / "browser_extension",
                Path(getattr(sys, "_MEIPASS", ".")) / "browser_extension",
            ]
        else:
            candidates = [Path(__file__).resolve().parent.parent.parent / "browser_extension"]
        for c in candidates:
            if c.is_dir():
                return c
        return None

    def _open_extension_folder(self) -> None:
        ext_dir = self._find_extension_dir()
        if ext_dir is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(ext_dir)))
        else:
            self._show_toast(get_strings(self.settings.language).ext_folder_missing_toast)

    def _open_extension_wizard(self) -> None:
        s = get_strings(self.settings.language)
        dlg = ExtensionSetupDialog(
            self,
            ext_dir=self._find_extension_dir(),
            bridge_url=self.bridge_server.base_url,
            bridge_token=self.settings.bridge_token or self.bridge_server.token,
            strings=s,
        )
        dlg.exec()

    def _update_sidecar_ytdlp(self) -> None:
        s = get_strings(self.settings.language)
        self.settings_view.update_ytdlp_btn.setEnabled(False)
        self.settings_view.update_ytdlp_btn.setText(s.updating_ytdlp)
        ch = self.settings.ytdlp_channel

        def job() -> None:
            try:
                _, ver = update_sidecar_ytdlp(channel=ch)
                self.signals.ytdlp_updated.emit(ver, "")
            except Exception as exc:
                self.signals.ytdlp_updated.emit("", str(exc))

        self.pool.start(_FuncTask(job))

    def _on_ytdlp_updated(self, version: str, error: str) -> None:
        s = get_strings(self.settings.language)
        self.settings_view.update_ytdlp_btn.setEnabled(True)
        self.settings_view.update_ytdlp_btn.setText(s.update_ytdlp_btn)
        if error:
            self._show_toast(f"{s.error_occurred}: {error[:120]}")
        else:
            self._show_toast(s.ytdlp_updated_msg.format(ver=version))
            self.settings_view.ytdlp_lbl.setText(f"yt-dlp: {version} (sidecar)")

    def _open_live_recorder(self) -> None:
        import uuid

        s = get_strings(self.settings.language)
        dlg = LiveRecorderDialog(self, s)
        if not dlg.exec():
            return
        url, title, ref = dlg.values()
        if not url.lower().startswith(("http://", "https://")):
            return
        task_id = f"live_{uuid.uuid4().hex[:8]}"
        track = TrackItem(id=task_id, title=f"[LIVE] {title}", artist="Live Stream", url=url, site_name="Live", referer=ref)
        task = DownloadTask(track=track, media_mode=MediaMode.VIDEO, output_dir=self.settings.video_output_dir, task_id=task_id, referer=ref)
        self.tasks.insert(0, task)
        self._active_task_ids.add(task_id)
        task.status = DownloadStatus.DOWNLOADING
        cancel_ev = threading.Event()
        self._cancel_events[task_id] = cancel_ev
        self.queue_view.set_tasks(self.tasks)
        self._switch_tab(1)

        def job() -> None:
            try:
                out_path, sz = record_live_stream(url, self.settings.video_output_dir, cancel_ev, title=title, referer=ref)
                self.signals.download_done.emit(task_id, out_path, sz, "", "")
            except Exception as exc:
                self.signals.download_done.emit(task_id, "", 0, "", str(exc))

        self.pool.start(_FuncTask(job))

    def _check_schedule(self) -> None:
        sched = (self.settings.schedule_time or "").strip()
        if not sched or ":" not in sched:
            return
        now_hhmm = time.strftime("%H:%M")
        today_key = time.strftime("%Y-%m-%d %H:%M")
        if now_hhmm == sched and today_key != self._last_sched_fired:
            self._last_sched_fired = today_key
            changed = False
            for t in self.tasks:
                if t.status == DownloadStatus.PAUSED:
                    t.status = DownloadStatus.QUEUED
                    changed = True
            if changed:
                self.queue_view.set_tasks(self.tasks)
                self._refresh_strings()
            self._ensure_worker()

    def _run_post_action(self) -> None:
        import subprocess
        import sys

        act = self.settings.post_action
        if act == PostAction.NONE:
            return
        if sys.platform == "win32":
            if act == PostAction.SHUTDOWN:
                subprocess.Popen(["shutdown", "/s", "/t", "60"])
            elif act == PostAction.SLEEP:
                subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])

    def _cancel_task(self, task_id: str) -> None:
        self._paused_ids.discard(task_id)
        ev = self._cancel_events.get(task_id)
        if ev is not None:
            ev.set()
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task and task.status in (DownloadStatus.QUEUED, DownloadStatus.PAUSED):
            task.status = DownloadStatus.CANCELLED
            self.queue_view.set_tasks(self.tasks)
            self._refresh_strings()

    def _retry_task(self, task_id: str, reset_count: bool = True) -> None:
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task:
            if reset_count:
                self._retry_attempts.pop(task_id, None)
            if task.status in (DownloadStatus.FAILED, DownloadStatus.CANCELLED, DownloadStatus.QUEUED):
                task.status = DownloadStatus.QUEUED
                if reset_count:
                    task.progress = 0.0
                    task.error_message = ""
                self.queue_view.set_tasks(self.tasks)
                self._refresh_strings()
                self._ensure_worker()

    def _retry_all_failed(self) -> None:
        changed = False
        for t in self.tasks:
            if t.status == DownloadStatus.FAILED:
                t.status = DownloadStatus.QUEUED
                t.progress = 0.0
                t.error_message = ""
                changed = True
        if changed:
            self.queue_view.set_tasks(self.tasks)
            self._refresh_strings()
            self._ensure_worker()

    def _copy_error_log(self, msg: str) -> None:
        QGuiApplication.clipboard().setText(msg)
        self._show_toast(get_strings(self.settings.language).log_copied)

    def _remove_task(self, task_id: str) -> None:
        self._cancel_task(task_id)
        self.tasks = [t for t in self.tasks if t.task_id != task_id]
        self.queue_view.set_tasks(self.tasks)
        self._refresh_strings()

    def _clear_completed(self) -> None:
        self.tasks = [
            t for t in self.tasks
            if t.status not in (DownloadStatus.COMPLETED, DownloadStatus.CANCELLED)
        ]
        self.queue_view.set_tasks(self.tasks)
        self._refresh_strings()

    # ---------- Library Tools (Trim / FFmpeg Tools / Bulk Edit / M3U8 / Wi-Fi QR Share) ----------
    def _open_wifi_share(self) -> None:
        s = get_strings(self.settings.language)
        WifiShareDialog(self, self.wifi_server, s).exec()

    def _open_media_tools(self, track: DownloadedTrack) -> None:
        s = get_strings(self.settings.language)
        dlg = MediaToolsDialog(self, track.title, s)
        if not dlg.exec():
            return
        action, start_txt, end_txt = dlg.selected_tool()

        def job() -> None:
            try:
                out_path = self.engine.convert_media_file(track.file_path, action, start_txt, end_txt)
                self.signals.tool_done.emit(out_path, "")
            except Exception as exc:
                self.signals.tool_done.emit("", str(exc))

        self.pool.start(_FuncTask(job))

    def _on_tool_done(self, out_path: str, error: str) -> None:
        s = get_strings(self.settings.language)
        if error:
            QMessageBox.warning(self, s.error_occurred, error)
            return
        p = Path(out_path)
        self._show_toast(f"{s.tool_done}: {p.name}")
        cat = classify_file_category(str(p)).value
        entry = DownloadedTrack(
            source_id=f"tool_{int(time.time())}",
            title=p.stem,
            artist="FFmpeg",
            format=p.suffix.lstrip(".").lower(),
            quality="0",
            file_name=p.name,
            file_path=str(p),
            file_size_bytes=p.stat().st_size if p.is_file() else 0,
            category=cat,
        )
        self.library = [entry] + self.library
        self.storage.save_library(self.library)
        self._sync_library_views()

    def _trim_library_track(self, track: DownloadedTrack) -> None:
        s = get_strings(self.settings.language)
        dlg = TrimDialog(self, track.title, s)
        if not dlg.exec():
            return
        start_txt, end_txt = dlg.values()

        def job() -> None:
            try:
                out_path = self.engine.trim_audio_file(track.file_path, start_txt, end_txt)
                self.signals.trim_done.emit(out_path, "")
            except Exception as exc:
                self.signals.trim_done.emit("", str(exc))

        self.pool.start(_FuncTask(job))

    def _on_trim_done(self, out_path: str, error: str) -> None:
        s = get_strings(self.settings.language)
        if error:
            QMessageBox.warning(self, s.error_occurred, error)
            return
        p = Path(out_path)
        self._show_toast(s.trim_done.format(name=p.name))
        entry = DownloadedTrack(
            source_id=f"clip_{int(time.time())}",
            title=p.stem,
            artist="Clip",
            format=p.suffix.lstrip("."),
            quality="0",
            file_name=p.name,
            file_path=str(p),
            file_size_bytes=p.stat().st_size if p.is_file() else 0,
            category=classify_file_category(str(p)).value,
        )
        self.library = [entry] + self.library
        self.storage.save_library(self.library)
        self._sync_library_views()

    def _export_m3u8(self, tracks: list) -> None:
        s = get_strings(self.settings.language)
        if not tracks:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, s.export_m3u8_btn, "khun-playlist.m3u8", "M3U8 Playlist (*.m3u8)"
        )
        if not path:
            return
        try:
            write_m3u8_playlist(path, tracks, title="KHUN Download Manager")
            self._show_toast(s.m3u8_exported)
        except Exception as exc:
            QMessageBox.warning(self, s.error_occurred, str(exc))

    def _bulk_edit_metadata(self, tracks: list) -> None:
        s = get_strings(self.settings.language)
        if not tracks:
            return
        dlg = BulkMetadataDialog(self, len(tracks), s)
        if not dlg.exec():
            return
        artist, album = dlg.values()
        if not artist and not album:
            return
        count = 0
        for tr in tracks:
            try:
                fmt = AudioFormat(tr.format.lower())
            except Exception:
                continue
            if artist:
                tr.artist = artist
            if album:
                tr.album = album
            if Path(tr.file_path).is_file():
                apply_custom_metadata(
                    Path(tr.file_path), fmt, title=tr.title, artist=tr.artist, album=tr.album
                )
            count += 1
        self.storage.save_library(self.library)
        self._sync_library_views()
        self._show_toast(s.bulk_edit_done.format(count=count))

    # ---------- Synced Karaoke Lyrics ----------
    def _show_lyrics_dialog(self, title: str, content: str) -> None:
        s = get_strings(self.settings.language)
        dlg = LyricsDialog(self, title, content, s)
        dlg.seek_requested.connect(lambda ms: self.player.setPosition(ms))
        dlg.set_position(self.player.position())
        self._active_lyrics_dlg = dlg
        dlg.exec()
        self._active_lyrics_dlg = None

    def _open_lyrics_for_track(self, track: DownloadedTrack) -> None:
        if track.lyrics_path and Path(track.lyrics_path).is_file():
            text = Path(track.lyrics_path).read_text(encoding="utf-8", errors="replace")
            self._show_lyrics_dialog(track.title, text)
            return
        sidecar = Path(track.file_path).with_suffix(".lrc")
        if sidecar.is_file():
            text = sidecar.read_text(encoding="utf-8", errors="replace")
            self._show_lyrics_dialog(track.title, text)
            return

        def job() -> None:
            content, _ = fetch_lyrics(track.title, track.artist, track.duration_sec)
            self.signals.lyrics_loaded.emit(track.title, content or "")

        self.pool.start(_FuncTask(job))

    def _on_lyrics_loaded(self, title: str, content: str) -> None:
        s = get_strings(self.settings.language)
        if not content:
            self._show_toast(s.no_lyrics_found)
            return
        self._show_lyrics_dialog(title, content)

    # ---------- Backup Export / Import ----------
    def _export_backup(self) -> None:
        s = get_strings(self.settings.language)
        path, _ = QFileDialog.getSaveFileName(
            self, s.export_backup, "chomrieng-backup.json", "JSON (*.json)"
        )
        if not path:
            return
        payload = {
            "app": APP_NAME,
            "version": APP_VERSION,
            "tracks": [t.to_dict() for t in self.library],
        }
        Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self._show_toast(s.backup_exported)

    def _import_backup(self) -> None:
        s = get_strings(self.settings.language)
        path, _ = QFileDialog.getOpenFileName(self, s.import_backup, "", "JSON (*.json)")
        if not path:
            return
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
            items = raw.get("tracks", raw if isinstance(raw, list) else [])
            imported = [DownloadedTrack.from_dict(x) for x in items if isinstance(x, dict)]
            existing_ids = self._existing_source_ids()
            new_tracks = [t for t in imported if t.source_id not in existing_ids]
            self.library = new_tracks + self.library
            self.storage.save_library(self.library)
            self._sync_library_views()
            self._show_toast(s.backup_imported.format(count=len(new_tracks)))
        except Exception as exc:
            QMessageBox.warning(self, s.error_occurred, str(exc))

    # ---------- Pro Auto-Updater (v6.0.0) ----------
    def _run_startup_auto_updates(self) -> None:
        if self.settings.auto_check_updates and should_auto_check(self.settings.last_update_check_ts, 24.0):
            self._manual_update_check = False
            self.settings.last_update_check_ts = time.time()
            self.storage.save_settings(self.settings)

            def job() -> None:
                try:
                    info = check_for_updates()
                    self.signals.update_checked.emit(info, "")
                except Exception:
                    pass

            self.pool.start(_FuncTask(job))

        if self.settings.auto_update_adblock:
            def ab_job() -> None:
                try:
                    cnt, err = self.adblock.update_filter_lists()
                    if cnt > 0:
                        self.signals.adblock_updated.emit(cnt, err)
                except Exception:
                    pass

            self.pool.start(_FuncTask(ab_job))

        if self.settings.auto_update_ytdlp and sys.platform == "win32":
            self._update_sidecar_ytdlp()

    def _update_all(self) -> None:
        s = get_strings(self.settings.language)
        self._show_toast(s.update_all_started)
        self._check_updates()
        self._update_adblock_filters()
        self._update_sidecar_ytdlp()

    def _check_updates(self) -> None:
        self._manual_update_check = True
        s = get_strings(self.settings.language)
        self.settings_view.set_update_status(s.checking_updates, busy=True)
        self.settings.last_update_check_ts = time.time()
        self.storage.save_settings(self.settings)

        def job() -> None:
            try:
                info = check_for_updates()
                self.signals.update_checked.emit(info, "")
            except Exception as exc:
                self.signals.update_checked.emit(None, str(exc))

        self.pool.start(_FuncTask(job))

    def _on_update_checked(self, info, error: str) -> None:
        s = get_strings(self.settings.language)
        if error or info is None:
            if self._manual_update_check:
                self.settings_view.set_update_status(f"{s.error_occurred}: {error}", busy=False)
            return
        if info.is_newer:
            if not self._manual_update_check and self.settings.skipped_version == info.latest_version:
                return
            msg = s.update_available.format(version=info.latest_version)
            self.settings_view.set_update_status(msg, busy=False)
            if not self._manual_update_check and self.settings.bg_download_updates and info.installer_url:
                def stage_job() -> None:
                    try:
                        dest = download_installer(info.installer_url, info.installer_name, expected_sha256=info.sha256)
                        save_staged_update_meta(info.latest_version, str(dest), info.sha256)
                        self._staged_update = {"version": info.latest_version, "path": str(dest), "sha256": info.sha256}
                        self.signals.installer_downloaded.emit(str(dest), info.latest_version, "STAGED")
                    except Exception:
                        pass

                self.pool.start(_FuncTask(stage_job))
                return
            dlg = UpdateDialog(self, info, s)
            dlg.exec()
            if dlg.action == "skip":
                self.settings.skipped_version = info.latest_version
                self.storage.save_settings(self.settings)
                return
            if dlg.action != "update":
                return
            if info.installer_url:
                self._show_toast(s.downloading_update_toast.format(ver=info.latest_version))
                expected_sha = info.sha256

                def dl_job() -> None:
                    try:
                        dest = download_installer(
                            info.installer_url,
                            info.installer_name,
                            expected_sha256=expected_sha,
                        )
                        self.signals.installer_downloaded.emit(str(dest), info.latest_version, "")
                    except Exception as exc:
                        self.signals.installer_downloaded.emit("", info.latest_version, str(exc))

                self.pool.start(_FuncTask(dl_job))
            else:
                QDesktopServices.openUrl(QUrl(info.release_url))
        else:
            if self._manual_update_check:
                self.settings_view.set_update_status(s.up_to_date, busy=False)

    def _on_installer_downloaded(self, path: str, version: str, error: str) -> None:
        s = get_strings(self.settings.language)
        if error == "STAGED" and path:
            self.restart_lbl.setText(s.restart_to_update_banner.format(ver=version))
            self.restart_btn.setText(s.restart_now_btn)
            self.restart_banner.setVisible(True)
            return
        if error or not path:
            self._show_toast(f"{s.error_occurred}: {error}")
            QDesktopServices.openUrl(QUrl(f"https://github.com/phenpenh/chomrieng-dl-desktop/releases/tag/v{version}"))
            return
        reply = QMessageBox.question(
            self,
            APP_NAME,
            s.installer_ready.format(ver=version),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            if launch_silent_installer(Path(path), silent=True):
                self._quit_app()
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    # ---------- Built-in Audio Player ----------
    def _toggle_shuffle(self) -> None:
        self._shuffle = not self._shuffle
        self.mini_player.update_modes(self._shuffle, self._repeat_mode)

    def _cycle_repeat(self) -> None:
        order = [RepeatMode.OFF, RepeatMode.ALL, RepeatMode.ONE]
        self._repeat_mode = order[(order.index(self._repeat_mode) + 1) % len(order)]
        self.mini_player.update_modes(self._shuffle, self._repeat_mode)

    def _play_track(self, track: DownloadedTrack) -> None:
        if self._current_track and self._current_track.id == track.id:
            self._toggle_play()
            return
        if not Path(track.file_path).is_file():
            self._show_toast(get_strings(self.settings.language).file_not_found_toast)
            return
        self._current_track = track
        self.player.setSource(QUrl.fromLocalFile(track.file_path))
        self.player.play()
        self.mini_player.update_track(track.title, track.artist, track.thumbnail_url, True)
        self.mini_player.update_modes(self._shuffle, self._repeat_mode)
        self.library_view.set_playback_state(track.id, True)

    def _toggle_play(self) -> None:
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _play_next(self) -> None:
        if not self._current_track or not self.library:
            return
        if self._repeat_mode == RepeatMode.ONE:
            self.player.setPosition(0)
            self.player.play()
            return
        if self._shuffle and len(self.library) > 1:
            choices = [t for t in self.library if t.id != self._current_track.id]
            self._play_track(random.choice(choices))
            return
        idx = next((i for i, t in enumerate(self.library) if t.id == self._current_track.id), -1)
        if idx == len(self.library) - 1 and self._repeat_mode == RepeatMode.OFF:
            self._stop_player()
            return
        nxt = self.library[(idx + 1) % len(self.library)]
        self._play_track(nxt)

    def _play_prev(self) -> None:
        if not self._current_track or not self.library:
            return
        if self.player.position() > 4000:
            self.player.setPosition(0)
            return
        idx = next((i for i, t in enumerate(self.library) if t.id == self._current_track.id), 0)
        prv = self.library[(idx - 1) % len(self.library)]
        self._play_track(prv)

    def _seek_to(self, fraction: float) -> None:
        dur = self.player.duration()
        if dur > 0:
            self.player.setPosition(int(dur * max(0.0, min(1.0, fraction))))

    def _stop_player(self) -> None:
        self.player.stop()
        self._current_track = None
        self.mini_player.setVisible(False)
        self.library_view.set_playback_state("", False)

    def _on_player_pos(self, pos_ms: int) -> None:
        self.mini_player.update_position(pos_ms, max(0, self.player.duration()))
        if self._active_lyrics_dlg is not None:
            self._active_lyrics_dlg.set_position(pos_ms)

    def _on_player_state(self, state: QMediaPlayer.PlaybackState) -> None:
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.mini_player.update_playing(playing)
        if self._current_track:
            self.library_view.set_playback_state(self._current_track.id, playing)

    def _on_media_status(self, status: QMediaPlayer.MediaStatus) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._play_next()

    def _delete_track(self, track: DownloadedTrack) -> None:
        if self._current_track and self._current_track.id == track.id:
            self._stop_player()
        try:
            Path(track.file_path).unlink(missing_ok=True)
            if track.lyrics_path:
                Path(track.lyrics_path).unlink(missing_ok=True)
        except Exception:
            pass
        self.library = [t for t in self.library if t.id != track.id]
        self.storage.save_library(self.library)
        self._sync_library_views()

    # ---------- v5.0.0 In-App Browser, AdBlock & Site Rules ----------
    def _on_browser_media_download(self, url: str, title: str, headers: dict) -> None:
        hdrs = dict(headers or {})
        self._on_bridge_download(
            {
                "url": url,
                "title": title,
                "mode": "video",
                "referer": hdrs.get("Referer", ""),
                "origin": hdrs.get("Origin", ""),
                "user_agent": hdrs.get("User-Agent", ""),
                "cookies": hdrs.get("Cookie", ""),
            }
        )

    def _on_browser_bookmarks_changed(self, bookmarks: list) -> None:
        self.settings.browser_bookmarks = list(bookmarks[:50])
        self.storage.save_settings(self.settings)

    def _on_browser_history_changed(self, history: list) -> None:
        self.settings.browser_history = list(history[:200])
        self.storage.save_settings(self.settings)

    def _on_adblock_state_changed(self, enabled: bool, whitelist: list) -> None:
        self.settings.adblock_enabled = bool(enabled)
        self.settings.adblock_whitelist = list(whitelist[:200])
        self.storage.save_settings(self.settings)
        self.settings_view.cb_adblock.blockSignals(True)
        self.settings_view.cb_adblock.setChecked(self.settings.adblock_enabled)
        self.settings_view.cb_adblock.blockSignals(False)

    def _update_adblock_filters(self) -> None:
        self._show_toast(get_strings(self.settings.language).adblock_update_btn + "...")

        def job() -> None:
            try:
                count, err = self.adblock.update_filter_lists()
                self.signals.adblock_updated.emit(count, err)
            except Exception as exc:
                self.signals.adblock_updated.emit(0, str(exc))

        self.pool.start(_FuncTask(job))

    def _on_adblock_updated(self, count: int, err: str) -> None:
        s = get_strings(self.settings.language)
        if count > 0:
            self._show_toast(s.adblock_updated_msg.format(count=count))
        else:
            self._show_toast(f"{s.error_occurred}: {err}")

    def _open_site_rules_file(self) -> None:
        load_site_rules()  # Ensure default site_rules.json exists
        path = site_rules_path()
        try:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        except Exception as exc:
            self._show_toast(str(exc))

    # ---------- v6.0.0 Custom Rules, RSS Watcher & Diagnostics ----------
    def _open_custom_rules_dialog(self) -> None:
        s = get_strings(self.settings.language)
        dlg = CustomRulesDialog(self, self.settings.adblock_custom_rules, s)
        if dlg.exec():
            rules_text = dlg.rules_text()
            self.settings.adblock_custom_rules = rules_text
            self.storage.save_settings(self.settings)
            added = self.adblock.set_custom_rules(rules_text)
            self._show_toast(s.custom_rules_saved_toast.format(count=added))

    def _open_rss_watcher_dialog(self) -> None:
        s = get_strings(self.settings.language)
        dlg = RssWatcherDialog(self, self.settings.rss_watch_feeds, s)
        if not dlg.exec():
            return
        feeds = dlg.feeds()
        self.settings.rss_watch_feeds = feeds
        self.storage.save_settings(self.settings)
        if not feeds:
            return
        existing = self._existing_source_ids()

        def job() -> None:
            queued = 0
            for feed_url in feeds:
                try:
                    items = fetch_feed_items(feed_url, limit=3)
                    for item in items:
                        if item.url and not any(t.track.url == item.url for t in self.tasks):
                            self.signals.bridge_download_received.emit(
                                {"url": item.url, "title": item.title, "mode": "video"}
                            )
                            queued += 1
                            if queued >= 3:
                                return
                except Exception:
                    continue

        self._show_toast(s.rss_checking_toast.format(count=len(feeds)))
        _ = existing
        self.pool.start(_FuncTask(job))

    def _export_diagnostics(self) -> None:
        s = get_strings(self.settings.language)
        default_name = f"KHUN-DM-diagnostics-{time.strftime('%Y%m%d-%H%M%S')}.zip"
        dest_str, _ = QFileDialog.getSaveFileName(
            self,
            s.diagnostics_btn,
            str(Path(self.settings.downloads_output_dir) / default_name),
            "ZIP Archive (*.zip)",
        )
        if not dest_str:
            return
        try:
            st = self.adblock.stats()
            out = export_diagnostics_zip(
                Path(dest_str),
                self.settings,
                self.tasks,
                ytdlp_version=self.engine.ytdlp_version(),
                ffmpeg_found=bool(self.engine.ffmpeg_dir),
                deno_found="deno" in self.engine.js_runtimes,
                adblock_stats={
                    "domains": st.total_domains,
                    "path_rules": st.total_path_rules,
                    "cosmetic": st.total_cosmetic,
                    "source": st.source,
                },
            )
            self._show_toast(s.diagnostics_saved_msg.format(path=str(out)))
        except Exception as exc:
            self._show_toast(f"{s.error_occurred}: {exc}")

    # ---------- v7.0.0 Restart-to-Update, Hash Dedupe, Encrypted Backup & Shortcuts ----------
    def _install_staged_update(self) -> None:
        staged = getattr(self, "_staged_update", None)
        if not staged:
            return
        path = Path(str(staged.get("path") or ""))
        ver = str(staged.get("version") or "")
        if not path.is_file():
            clear_staged_update_meta()
            self.restart_banner.setVisible(False)
            return
        write_rollback_marker(APP_VERSION, ver)
        clear_staged_update_meta()
        if launch_silent_installer(path, silent=True):
            self._quit_app()
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _scan_duplicate_hashes(self) -> None:
        s = get_strings(self.settings.language)
        folders = [self.settings.output_dir, self.settings.video_output_dir, self.settings.downloads_output_dir]
        groups = find_duplicate_files(folders)
        if not groups:
            QMessageBox.information(self, s.scan_dups_btn, s.dup_none_msg)
            return
        reclaim_mb = total_reclaimable_bytes(groups) / (1024 * 1024)
        lines = [s.dup_found_msg.format(groups=len(groups), mb=reclaim_mb)]
        for g in groups[:10]:
            lines.append(f"• {g.sha256[:12]}… ({len(g.files)}):")
            for fp in g.files[:3]:
                lines.append(f"    {fp}")
        QMessageBox.information(self, s.scan_dups_btn, "\n".join(lines))

    def _export_encrypted_backup(self) -> None:
        from PySide6.QtWidgets import QInputDialog, QLineEdit

        s = get_strings(self.settings.language)
        pwd, ok = QInputDialog.getText(
            self, s.enc_backup_export_btn, s.enc_passphrase_prompt, QLineEdit.EchoMode.Password
        )
        if not ok or len(pwd) < 4:
            return
        dest_str, _ = QFileDialog.getSaveFileName(
            self, s.enc_backup_export_btn, str(Path.home() / "khun-backup.khunbak"), "Encrypted Backup (*.khunbak)"
        )
        if not dest_str:
            return
        payload = {
            "version": APP_VERSION,
            "settings": self.settings.to_dict(),
            "library": [t.to_dict() for t in self.library],
        }
        try:
            out = save_encrypted_backup(Path(dest_str), payload, pwd)
            self._show_toast(s.enc_saved_toast.format(name=out.name))
        except Exception as exc:
            QMessageBox.warning(self, s.error_occurred, str(exc))

    def _import_encrypted_backup(self) -> None:
        from PySide6.QtWidgets import QInputDialog, QLineEdit

        s = get_strings(self.settings.language)
        src_str, _ = QFileDialog.getOpenFileName(
            self, s.enc_backup_import_btn, "", "Encrypted Backup (*.khunbak)"
        )
        if not src_str:
            return
        pwd, ok = QInputDialog.getText(
            self, s.enc_backup_import_btn, s.enc_passphrase_restore, QLineEdit.EchoMode.Password
        )
        if not ok or not pwd:
            return
        try:
            data = load_encrypted_backup(Path(src_str), pwd)
            raw_settings = data.get("settings")
            if isinstance(raw_settings, dict):
                self._on_settings_changed(AppSettings.from_dict(raw_settings))
            raw_lib = data.get("library")
            if isinstance(raw_lib, list):
                existing = {t.id for t in self.library}
                added = 0
                for item in raw_lib:
                    if isinstance(item, dict):
                        tr = DownloadedTrack.from_dict(item)
                        if tr.id not in existing:
                            self.library.append(tr)
                            existing.add(tr.id)
                            added += 1
                self.storage.save_library(self.library)
                self._sync_library_views()
                self._show_toast(s.backup_imported.format(count=added))
        except Exception as exc:
            QMessageBox.warning(self, s.error_occurred, str(exc))

    def _open_shortcuts_dialog(self) -> None:
        ShortcutsDialog(self, get_strings(self.settings.language)).exec()

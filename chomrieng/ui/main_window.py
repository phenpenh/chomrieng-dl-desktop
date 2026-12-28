from __future__ import annotations

import json
import random
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QDragEnterEvent, QDropEvent, QGuiApplication, QIcon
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
from ..engine import (
    DownloadCancelled,
    YtDlpEngine,
    extract_all_urls,
    is_playlist_url,
    is_url,
    normalize_url,
)
from ..lyrics import fetch_lyrics
from ..models import (
    AppSettings,
    AudioFormat,
    AudioQuality,
    DownloadedTrack,
    DownloadStatus,
    DownloadTask,
    PlaylistInfo,
    RepeatMode,
    SearchFilter,
    ThemeMode,
    TrackItem,
)
from ..search_client import YouTubeMusicSearchClient
from ..storage import Storage
from ..strings import get_strings
from ..theme import build_stylesheet, resolve_palette
from ..updater import check_for_updates
from .library_view import LibraryView
from .queue_view import QueueView
from .search_view import SearchView
from .settings_view import SettingsView
from .widgets import FormatDialog, ImageCache, LyricsDialog, MiniPlayerBar, PlaylistDialog


class _WorkerSignals(QObject):
    search_done = Signal(int, list, str)
    suggestions_done = Signal(str, list)
    resolve_done = Signal(object, str)
    download_progress = Signal(str, float, str, str, bool)
    download_done = Signal(str, str, int, str, str)
    lyrics_loaded = Signal(str, str)
    update_checked = Signal(object, str)


class _FuncTask(QRunnable):
    def __init__(self, fn) -> None:
        super().__init__()
        self.fn = fn

    def run(self) -> None:
        self.fn()


class MainWindow(QMainWindow):
    def __init__(self, icon_path: Path | None = None) -> None:
        super().__init__()
        self.storage = Storage()
        self.settings: AppSettings = self.storage.load_settings()
        self.library: list[DownloadedTrack] = self.storage.load_library()
        self.tasks: list[DownloadTask] = []
        self._cancel_events: dict[str, threading.Event] = {}
        self._active_task_ids: set[str] = set()
        self._search_seq = 0
        self._last_queue_paint = 0.0
        self._last_clip_url = ""
        self._pending_clip_url = ""
        self._force_quit = False
        self._shuffle = False
        self._repeat_mode = RepeatMode.OFF
        self._icon_path = icon_path
        self.tray: QSystemTrayIcon | None = None

        self.search_client = YouTubeMusicSearchClient()
        self.search_client.warm_up()
        self.engine = YtDlpEngine()
        self.pool = QThreadPool.globalInstance()
        if self.pool.maxThreadCount() < 8:
            self.pool.setMaxThreadCount(8)
        self.signals = _WorkerSignals()
        self.image_cache = ImageCache()

        self.setWindowTitle(f"{get_strings(self.settings.language).app_title} — {APP_NAME}")
        self.resize(1100, 740)
        self.setMinimumSize(860, 580)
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
        self._wire_signals()
        self._apply_theme()
        self._sync_library_views()
        self.search_view.set_history(self.settings.search_history)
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

    def _build_ui(self) -> None:
        strings = get_strings(self.settings.language)
        host = QWidget()
        host.setObjectName("CentralHost")
        self.setCentralWidget(host)

        outer = QVBoxLayout(host)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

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

        self.nav_buttons: list[QPushButton] = []
        for idx in range(4):
            btn = QPushButton()
            btn.setObjectName("NavButton")
            btn.clicked.connect(lambda _=False, i=idx: self._switch_tab(i))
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
        self.stack.addWidget(self.search_view)
        self.stack.addWidget(self.queue_view)
        self.stack.addWidget(self.library_view)
        self.stack.addWidget(self.settings_view)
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
        if len(urls) == 1:
            self._resolve_url(urls[0])
        else:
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
        self.search_view.clipboard_empty.connect(
            lambda: self._show_toast(get_strings(self.settings.language).clipboard_empty)
        )

        self.queue_view.cancel_clicked.connect(self._cancel_task)
        self.queue_view.retry_clicked.connect(self._retry_task)
        self.queue_view.remove_clicked.connect(self._remove_task)
        self.queue_view.clear_completed_clicked.connect(self._clear_completed)
        self.queue_view.concurrency_changed.connect(self._on_concurrency_changed)

        self.library_view.play_clicked.connect(self._play_track)
        self.library_view.delete_clicked.connect(self._delete_track)
        self.library_view.lyrics_clicked.connect(self._open_lyrics_for_track)

        self.settings_view.settings_changed.connect(self._on_settings_changed)
        self.settings_view.check_updates_clicked.connect(self._check_updates)
        self.settings_view.export_backup_clicked.connect(self._export_backup)
        self.settings_view.import_backup_clicked.connect(self._import_backup)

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
        self.signals.download_progress.connect(self._on_download_progress)
        self.signals.download_done.connect(self._on_download_done)
        self.signals.lyrics_loaded.connect(self._on_lyrics_loaded)
        self.signals.update_checked.connect(self._on_update_checked)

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
        self._refresh_tray_labels()

    def _apply_theme(self) -> None:
        palette = resolve_palette(self.settings.theme_mode)
        self.setStyleSheet(build_stylesheet(palette))

    def _on_system_scheme_changed(self, *_) -> None:
        if self.settings.theme_mode == ThemeMode.SYSTEM:
            self._apply_theme()

    def _switch_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _show_toast(self, message: str) -> None:
        self.toast_lbl.setText(message)
        self.toast_lbl.setVisible(True)
        self._toast_timer.start(3500)

    def _on_settings_changed(self, updated: AppSettings) -> None:
        self.settings = updated
        self.storage.save_settings(updated)
        self.queue_view.set_concurrency(updated.max_concurrent_downloads)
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

        def job() -> None:
            try:
                info = self.engine.resolve_url(clean, cookies_file=cf, cookies_browser=cb)
                self.signals.resolve_done.emit(info, "")
            except Exception as exc:
                self.signals.resolve_done.emit(None, str(exc))

        self.pool.start(_FuncTask(job))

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
            dlg = PlaylistDialog(
                self, info, self.settings, s, self.image_cache, self._existing_source_ids()
            )
            if dlg.exec():
                selected_pairs, fmt, qual = dlg.selected()
                skipped = len(info.tracks) - len(selected_pairs)
                self._enqueue_playlist(selected_pairs, fmt, qual, info.title)
                if skipped > 0 and dlg.cb_skip_dups.isChecked():
                    self._show_toast(s.skipped_duplicates_toast.format(count=skipped))
                self._switch_tab(1)

    def _on_track_clicked(self, track: TrackItem) -> None:
        if track.is_playlist:
            self._resolve_url(track.url)
        else:
            self._open_track_dialog(track)

    def _open_track_dialog(self, track: TrackItem) -> None:
        s = get_strings(self.settings.language)
        dlg = FormatDialog(self, track, self.settings, s, self.image_cache)
        if dlg.exec():
            fmt, qual, embed_thumb, crop_sq, embed_meta, fetch_lrc, title, artist, album = (
                dlg.selected_options()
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
            )
            task = DownloadTask(
                track=edited,
                format=fmt,
                quality=qual,
                embed_thumbnail=embed_thumb,
                crop_thumbnail_square=crop_sq,
                embed_metadata=embed_meta,
                fetch_lyrics=fetch_lrc,
                output_dir=self.settings.output_dir,
                cookies_file=self.settings.cookies_file,
                cookies_browser=self.settings.cookies_browser,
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
                playlist_title=playlist_title,
                playlist_index=idx,
                playlist_subfolder=self.settings.playlist_subfolder,
                number_playlist_tracks=self.settings.number_playlist_tracks,
                output_dir=self.settings.output_dir,
                cookies_file=self.settings.cookies_file,
                cookies_browser=self.settings.cookies_browser,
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
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task is not None:
            if error == "__CANCELLED__":
                task.status = DownloadStatus.CANCELLED
                task.speed = ""
                task.eta = ""
            elif error:
                task.status = DownloadStatus.FAILED
                task.error_message = error
                task.speed = ""
                task.eta = ""
            else:
                task.status = DownloadStatus.COMPLETED
                task.progress = 1.0
                task.output_path = out_path
                task.lyrics_path = lrc_path
                task.file_size_bytes = size_bytes
                task.speed = ""
                task.eta = ""
                entry = DownloadedTrack(
                    source_id=task.track.id,
                    title=task.track.title,
                    artist=task.track.artist,
                    album=task.track.album or task.playlist_title,
                    duration_sec=task.track.duration_sec,
                    thumbnail_url=task.track.thumbnail_url,
                    format=task.format.value,
                    quality=task.quality.value,
                    file_name=Path(out_path).name,
                    file_path=out_path,
                    lyrics_path=lrc_path,
                    file_size_bytes=size_bytes,
                )
                self.library = [entry] + [
                    x for x in self.library if x.file_path != entry.file_path
                ]
                self.storage.save_library(self.library)
                self._sync_library_views()

        self.queue_view.set_tasks(self.tasks)
        self._refresh_strings()
        self._ensure_worker()

    def _cancel_task(self, task_id: str) -> None:
        ev = self._cancel_events.get(task_id)
        if ev is not None:
            ev.set()
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task and task.status == DownloadStatus.QUEUED:
            task.status = DownloadStatus.CANCELLED
            self.queue_view.set_tasks(self.tasks)
            self._refresh_strings()

    def _retry_task(self, task_id: str) -> None:
        task = next((t for t in self.tasks if t.task_id == task_id), None)
        if task:
            task.status = DownloadStatus.QUEUED
            task.progress = 0.0
            task.error_message = ""
            self.queue_view.set_tasks(self.tasks)
            self._refresh_strings()
            self._ensure_worker()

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

    # ---------- Lyrics ----------
    def _open_lyrics_for_track(self, track: DownloadedTrack) -> None:
        if track.lyrics_path and Path(track.lyrics_path).is_file():
            text = Path(track.lyrics_path).read_text(encoding="utf-8", errors="replace")
            LyricsDialog(self, track.title, text, get_strings(self.settings.language)).exec()
            return
        sidecar = Path(track.file_path).with_suffix(".lrc")
        if sidecar.is_file():
            text = sidecar.read_text(encoding="utf-8", errors="replace")
            LyricsDialog(self, track.title, text, get_strings(self.settings.language)).exec()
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
        LyricsDialog(self, title, content, s).exec()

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

    # ---------- Updates ----------
    def _check_updates(self) -> None:
        s = get_strings(self.settings.language)
        self.settings_view.set_update_status(s.checking_updates, busy=True)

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
            self.settings_view.set_update_status(f"{s.error_occurred}: {error}", busy=False)
            return
        if info.is_newer:
            msg = s.update_available.format(ver=info.latest_version)
            self.settings_view.set_update_status(msg, busy=False)
            QDesktopServices.openUrl(QUrl(info.release_url))
        else:
            self.settings_view.set_update_status(s.up_to_date.format(ver=info.current_version), busy=False)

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
            self._show_toast("File not found on disk.")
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

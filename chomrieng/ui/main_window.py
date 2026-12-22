from __future__ import annotations

import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME
from ..engine import DownloadCancelled, YtDlpEngine, is_url
from ..models import (
    AppSettings,
    AudioFormat,
    AudioQuality,
    DownloadedTrack,
    DownloadStatus,
    DownloadTask,
    PlaylistInfo,
    SearchFilter,
    ThemeMode,
    TrackItem,
)
from ..search_client import YouTubeMusicSearchClient
from ..storage import Storage
from ..strings import get_strings
from ..theme import build_stylesheet, resolve_palette
from .library_view import LibraryView
from .queue_view import QueueView
from .search_view import SearchView
from .settings_view import SettingsView
from .widgets import FormatDialog, ImageCache, MiniPlayerBar, PlaylistDialog


class _WorkerSignals(QObject):
    search_done = Signal(int, list, str)
    suggestions_done = Signal(str, list)
    resolve_done = Signal(object, str)
    download_progress = Signal(str, float, str, str, bool)
    download_done = Signal(str, str, int, str)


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

        self.search_client = YouTubeMusicSearchClient()
        self.search_client.warm_up()
        self.engine = YtDlpEngine()
        self.pool = QThreadPool.globalInstance()
        if self.pool.maxThreadCount() < 8:
            self.pool.setMaxThreadCount(8)
        self.signals = _WorkerSignals()
        self.image_cache = ImageCache()

        self.setWindowTitle(f"{get_strings(self.settings.language).app_title} — {APP_NAME}")
        self.resize(1040, 720)
        self.setMinimumSize(820, 560)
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
        self._wire_signals()
        self._apply_theme()
        self.library_view.set_tracks(self.library)
        self._switch_tab(0)

        # Follow OS Light/Dark theme changes live
        app = QGuiApplication.instance()
        if app is not None:
            try:
                app.styleHints().colorSchemeChanged.connect(self._on_system_scheme_changed)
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

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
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

        # Stacked main content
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
        )
        self.stack.addWidget(self.search_view)
        self.stack.addWidget(self.queue_view)
        self.stack.addWidget(self.library_view)
        self.stack.addWidget(self.settings_view)
        body.addWidget(self.stack, 1)

        outer.addLayout(body, 1)

        # Persistent mini player
        self.mini_player = MiniPlayerBar(self.image_cache)
        outer.addWidget(self.mini_player)

        self._refresh_strings()

    def _wire_signals(self) -> None:
        self.search_view.query_typed.connect(self._on_query_typed)
        self.search_view.search_submitted.connect(self._on_search_submitted)
        self.search_view.track_clicked.connect(self._on_track_clicked)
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

        self.settings_view.settings_changed.connect(self._on_settings_changed)

        self.mini_player.toggle_play.connect(self._toggle_play)
        self.mini_player.prev_clicked.connect(self._play_prev)
        self.mini_player.next_clicked.connect(self._play_next)
        self.mini_player.seek_requested.connect(self._seek_to)
        self.mini_player.close_clicked.connect(self._stop_player)

        self.signals.search_done.connect(self._on_search_done)
        self.signals.suggestions_done.connect(self._on_suggestions_done)
        self.signals.resolve_done.connect(self._on_resolve_done)
        self.signals.download_progress.connect(self._on_download_progress)
        self.signals.download_done.connect(self._on_download_done)

    def _refresh_strings(self) -> None:
        s = get_strings(self.settings.language)
        self.setWindowTitle(f"{s.app_title} — {APP_NAME}")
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
        from ..engine import is_playlist_url, normalize_url

        clean = normalize_url(url) or url.strip()
        self.search_view.set_query_text(clean)
        self.search_view.set_loading(True, playlist=is_playlist_url(clean))

        def job() -> None:
            try:
                info = self.engine.resolve_url(clean)
                self.signals.resolve_done.emit(info, "")
            except Exception as exc:
                self.signals.resolve_done.emit(None, str(exc))

        self.pool.start(_FuncTask(job))

    def _on_resolve_done(self, info: PlaylistInfo | None, error: str) -> None:
        from ..engine import is_playlist_url

        self.search_view.set_loading(False)
        s = get_strings(self.settings.language)
        if error or info is None:
            msg = f"{s.error_occurred}: {error}"
            self.search_view.set_results([], error=msg)
            self._show_toast(msg)
            return
        # Also show resolved track(s) in the search results list so the user always sees it clearly
        self.search_view.set_results(info.tracks)
        if len(info.tracks) == 1 and not is_playlist_url(info.url):
            self._open_track_dialog(info.tracks[0])
        else:
            dlg = PlaylistDialog(self, info, self.settings, s, self.image_cache)
            if dlg.exec():
                tracks, fmt, qual = dlg.selected()
                self._enqueue_tracks(tracks, fmt, qual, playlist_title=info.title)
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
            fmt, qual, embed_thumb, crop_sq, embed_meta = dlg.selected_options()
            task = DownloadTask(
                track=track,
                format=fmt,
                quality=qual,
                embed_thumbnail=embed_thumb,
                crop_thumbnail_square=crop_sq,
                embed_metadata=embed_meta,
                output_dir=self.settings.output_dir,
            )
            self.tasks.insert(0, task)
            self.queue_view.set_tasks(self.tasks)
            self._refresh_strings()
            self._show_toast(s.added_toast.format(title=track.title))
            self._ensure_worker()
            self._switch_tab(1)

    # ---------- Downloads ----------
    def _enqueue_tracks(
        self,
        tracks: list[TrackItem],
        fmt: AudioFormat,
        qual: AudioQuality,
        playlist_title: str = "",
    ) -> None:
        if not tracks:
            return
        new_tasks = [
            DownloadTask(
                track=t,
                format=fmt,
                quality=qual,
                embed_thumbnail=self.settings.embed_thumbnail,
                crop_thumbnail_square=self.settings.crop_thumbnail_square,
                embed_metadata=self.settings.embed_metadata,
                playlist_title=playlist_title,
                output_dir=self.settings.output_dir,
            )
            for t in tracks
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

                out_path, size_bytes = self.engine.download_track(task, cancel_ev, on_prog)
                self.signals.download_done.emit(task_id, out_path, size_bytes, "")
            except DownloadCancelled:
                self.signals.download_done.emit(task_id, "", 0, "__CANCELLED__")
            except Exception as exc:
                self.signals.download_done.emit(task_id, "", 0, str(exc))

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
        self, task_id: str, out_path: str, size_bytes: int, error: str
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
                    file_size_bytes=size_bytes,
                )
                self.library = [entry] + [
                    x for x in self.library if x.file_path != entry.file_path
                ]
                self.storage.save_library(self.library)
                self.library_view.set_tracks(self.library)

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

    # ---------- Built-in Audio Player ----------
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
        self.library_view.set_playback_state(track.id, True)

    def _toggle_play(self) -> None:
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _play_next(self) -> None:
        if not self._current_track or not self.library:
            return
        idx = next((i for i, t in enumerate(self.library) if t.id == self._current_track.id), -1)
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
        if status == QMediaPlayer.MediaStatus.EndOfMedia and len(self.library) > 1:
            self._play_next()

    def _delete_track(self, track: DownloadedTrack) -> None:
        if self._current_track and self._current_track.id == track.id:
            self._stop_player()
        try:
            Path(track.file_path).unlink(missing_ok=True)
        except Exception:
            pass
        self.library = [t for t in self.library if t.id != track.id]
        self.storage.save_library(self.library)
        self.library_view.set_tracks(self.library)

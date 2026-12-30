from __future__ import annotations

import threading
from collections import OrderedDict

from pathlib import Path

import requests
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..lyrics import find_active_lrc_index, parse_lrc_lines
from ..models import (
    AppLanguage,
    AppSettings,
    AudioFormat,
    AudioQuality,
    FormatOption,
    MediaMode,
    PlaylistInfo,
    RepeatMode,
    TrackItem,
    VideoFormat,
    VideoQuality,
    format_duration,
)
from ..strings import AppStrings
from ..wifi_share import WifiShareServer, make_qr_png_bytes


class _ImageSignals(QObject):
    loaded = Signal(str, bytes)


class _ImageFetchTask(QRunnable):
    def __init__(self, url: str, signals: _ImageSignals) -> None:
        super().__init__()
        self.url = url
        self.signals = signals

    def run(self) -> None:
        try:
            resp = requests.get(self.url, timeout=6)
            if resp.ok and resp.content:
                self.signals.loaded.emit(self.url, resp.content)
        except Exception:
            pass


class ImageCache(QObject):
    image_ready = Signal(str, QPixmap)

    def __init__(self, max_items: int = 120) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._cache: OrderedDict[str, QPixmap] = OrderedDict()
        self._inflight: set[str] = set()
        self._max_items = max_items
        self._pool = QThreadPool.globalInstance()
        self._signals = _ImageSignals()
        self._signals.loaded.connect(self._on_loaded)

    def get(self, url: str) -> QPixmap | None:
        if not url:
            return None
        with self._lock:
            pix = self._cache.get(url)
            if pix is not None:
                self._cache.move_to_end(url)
                return pix
            if url in self._inflight:
                return None
            self._inflight.add(url)
        self._pool.start(_ImageFetchTask(url, self._signals))
        return None

    def _on_loaded(self, url: str, raw: bytes) -> None:
        pix = QPixmap()
        ok = pix.loadFromData(raw)
        with self._lock:
            self._inflight.discard(url)
            if ok and not pix.isNull():
                self._cache[url] = pix
                self._cache.move_to_end(url)
                while len(self._cache) > self._max_items:
                    self._cache.popitem(last=False)
        if ok and not pix.isNull():
            self.image_ready.emit(url, pix)


def _round_pixmap(source: QPixmap, size: int, radius: int) -> QPixmap:
    scaled = source.scaled(
        size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
    )
    x = max(0, (scaled.width() - size) // 2)
    y = max(0, (scaled.height() - size) // 2)
    cropped = scaled.copy(x, y, size, size)

    out = QPixmap(size, size)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, size, size, radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return out


class ArtworkLabel(QLabel):
    def __init__(self, image_cache: ImageCache, size: int = 56, radius: int = 10) -> None:
        super().__init__()
        self._cache = image_cache
        self._size = size
        self._radius = radius
        self._url = ""
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setText("♪")
        self.setObjectName("Card")
        self._cache.image_ready.connect(self._on_image_ready)

    def set_url(self, url: str) -> None:
        self._url = url or ""
        if not self._url:
            self.setPixmap(QPixmap())
            self.setText("♪")
            return
        pix = self._cache.get(self._url)
        if pix is not None:
            self.setText("")
            self.setPixmap(_round_pixmap(pix, self._size, self._radius))
        else:
            self.setPixmap(QPixmap())
            self.setText("♪")

    def _on_image_ready(self, url: str, pix: QPixmap) -> None:
        if url == self._url:
            self.setText("")
            self.setPixmap(_round_pixmap(pix, self._size, self._radius))


class FormatDialog(QDialog):
    def __init__(
        self,
        parent: QWidget,
        track: TrackItem,
        settings: AppSettings,
        strings: AppStrings,
        image_cache: ImageCache,
    ) -> None:
        super().__init__(parent)
        self.track = track
        self.strings = strings
        self.settings = settings
        self.setWindowTitle(strings.start_download)
        self.setMinimumWidth(510)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        header = QHBoxLayout()
        art = ArtworkLabel(image_cache, size=62, radius=12)
        art.set_url(track.thumbnail_url)
        header.addWidget(art)
        info = QVBoxLayout()
        title_lbl = QLabel(track.title)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet("font-size: 15px; font-weight: 700;")
        meta_parts = [track.artist]
        dur = format_duration(track.duration_sec)
        if dur:
            meta_parts.append(dur)
        sub_lbl = QLabel(" • ".join(p for p in meta_parts if p))
        sub_lbl.setObjectName("MutedText")
        info.addWidget(title_lbl)
        info.addWidget(sub_lbl)
        header.addLayout(info, 1)
        layout.addLayout(header)

        # Metadata editor
        meta_card = QFrame()
        meta_card.setObjectName("Card")
        ml = QVBoxLayout(meta_card)
        ml.setContentsMargins(12, 10, 12, 10)
        ml.setSpacing(6)
        self.title_edit = QLineEdit(track.title)
        self.title_edit.setPlaceholderText(strings.meta_title_label)
        self.artist_edit = QLineEdit(track.artist)
        self.artist_edit.setPlaceholderText(strings.meta_artist_label)
        self.album_edit = QLineEdit(track.album)
        self.album_edit.setPlaceholderText(strings.meta_album_label)
        for lbl_txt, widget in (
            (strings.meta_title_label, self.title_edit),
            (strings.meta_artist_label, self.artist_edit),
            (strings.meta_album_label, self.album_edit),
        ):
            r = QHBoxLayout()
            lbl = QLabel(lbl_txt)
            lbl.setFixedWidth(135)
            lbl.setObjectName("MutedText")
            r.addWidget(lbl)
            r.addWidget(widget, 1)
            ml.addLayout(r)
        layout.addWidget(meta_card)

        # Media mode switcher (Video / Audio / Direct File)
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox()
        if track.is_direct_file:
            self.mode_combo.addItem(strings.mode_file, MediaMode.FILE)
        else:
            self.mode_combo.addItem(strings.mode_video, MediaMode.VIDEO)
            self.mode_combo.addItem(strings.mode_audio, MediaMode.AUDIO)
            self.mode_combo.setCurrentIndex(0 if settings.default_media_mode == MediaMode.VIDEO else 1)
        mode_row.addWidget(self.mode_combo, 1)
        self.inspect_btn = QPushButton(strings.inspect_formats)
        self.inspect_btn.setObjectName("SecondaryBtn")
        self.inspect_btn.setVisible(not track.is_direct_file)
        mode_row.addWidget(self.inspect_btn)
        layout.addLayout(mode_row)

        # Video Format / Quality / Subtitles container
        self.video_group = QFrame()
        self.video_group.setObjectName("Card")
        vg = QVBoxLayout(self.video_group)
        vg.setContentsMargins(12, 10, 12, 10)
        vg.setSpacing(6)
        vfq = QHBoxLayout()
        self.vfmt_combo = QComboBox()
        for vf in VideoFormat:
            self.vfmt_combo.addItem(vf.label, vf)
        self.vfmt_combo.setCurrentIndex(list(VideoFormat).index(settings.default_video_format))
        self.vq_combo = QComboBox()
        for vq in VideoQuality:
            self.vq_combo.addItem(vq.label, vq)
        self.vq_combo.setCurrentIndex(list(VideoQuality).index(settings.default_video_quality))
        vfq.addWidget(QLabel(strings.video_format))
        vfq.addWidget(self.vfmt_combo, 1)
        vfq.addSpacing(8)
        vfq.addWidget(QLabel(strings.video_quality))
        vfq.addWidget(self.vq_combo, 1)
        vg.addLayout(vfq)

        self.custom_fmt_combo = QComboBox()
        self.custom_fmt_combo.addItem("Auto (best matching resolution)", "")
        self.custom_fmt_combo.setVisible(False)
        vg.addWidget(self.custom_fmt_combo)

        sub_row = QHBoxLayout()
        self.cb_subs = QCheckBox(strings.subtitles_label)
        self.cb_subs.setChecked(settings.download_subtitles)
        self.sub_lang_edit = QLineEdit(settings.subtitle_lang or "km,en")
        self.sub_lang_edit.setPlaceholderText("km,en")
        self.sub_lang_edit.setMaximumWidth(100)
        self.cb_embed_subs = QCheckBox(strings.embed_subtitles)
        self.cb_embed_subs.setChecked(settings.embed_subtitles)
        sub_row.addWidget(self.cb_subs)
        sub_row.addWidget(self.sub_lang_edit)
        sub_row.addWidget(self.cb_embed_subs)
        vg.addLayout(sub_row)

        self.cb_sponsor = QCheckBox(strings.sponsorblock_label)
        self.cb_sponsor.setChecked(settings.sponsorblock_enabled)
        vg.addWidget(self.cb_sponsor)
        layout.addWidget(self.video_group)

        # Optional custom HTTP headers (for anti-403 sites)
        hdr_row = QHBoxLayout()
        self.referer_edit = QLineEdit(track.referer)
        self.referer_edit.setPlaceholderText(strings.referer_label)
        self.ua_edit = QLineEdit(track.user_agent)
        self.ua_edit.setPlaceholderText(strings.user_agent_label)
        hdr_row.addWidget(self.referer_edit, 1)
        hdr_row.addWidget(self.ua_edit, 1)
        layout.addLayout(hdr_row)

        # Format / Quality row (Audio)
        self.audio_group = QWidget()
        ag = QVBoxLayout(self.audio_group)
        ag.setContentsMargins(0, 0, 0, 0)
        ag.setSpacing(6)
        fq_row = QHBoxLayout()
        fmt_col = QVBoxLayout()
        fmt_col.addWidget(QLabel(strings.audio_format))
        self.format_combo = QComboBox()
        for fmt in AudioFormat:
            self.format_combo.addItem(fmt.label, fmt)
        self.format_combo.setCurrentIndex(list(AudioFormat).index(settings.default_format))
        fmt_col.addWidget(self.format_combo)

        q_col = QVBoxLayout()
        q_col.addWidget(QLabel(strings.audio_quality))
        self.quality_combo = QComboBox()
        for q in AudioQuality:
            self.quality_combo.addItem(q.label, q)
        self.quality_combo.setCurrentIndex(list(AudioQuality).index(settings.default_quality))
        q_col.addWidget(self.quality_combo)
        fq_row.addLayout(fmt_col, 1)
        fq_row.addLayout(q_col, 1)
        ag.addLayout(fq_row)

        self.fmt_desc = QLabel()
        self.fmt_desc.setObjectName("MutedText")
        ag.addWidget(self.fmt_desc)

        self.lossless_note = QLabel(strings.lossless_note)
        self.lossless_note.setObjectName("MutedText")
        ag.addWidget(self.lossless_note)
        layout.addWidget(self.audio_group)

        # Trim row (optional)
        self.trim_row_widget = QWidget()
        trim_row = QHBoxLayout(self.trim_row_widget)
        trim_row.setContentsMargins(0, 0, 0, 0)
        self.trim_start_edit = QLineEdit()
        self.trim_start_edit.setPlaceholderText(strings.trim_start_label)
        self.trim_end_edit = QLineEdit()
        self.trim_end_edit.setPlaceholderText(strings.trim_end_label)
        trim_lbl = QLabel(f"✂ {strings.trim_title}:")
        trim_lbl.setObjectName("MutedText")
        trim_row.addWidget(trim_lbl)
        trim_row.addWidget(self.trim_start_edit, 1)
        trim_row.addWidget(QLabel("–"))
        trim_row.addWidget(self.trim_end_edit, 1)
        layout.addWidget(self.trim_row_widget)

        # Options card
        self.opts_card = QFrame()
        self.opts_card.setObjectName("Card")
        opts_layout = QVBoxLayout(self.opts_card)
        opts_layout.setContentsMargins(14, 10, 14, 10)
        opts_layout.setSpacing(6)
        self.cb_thumb = QCheckBox(strings.embed_cover_art)
        self.cb_thumb.setChecked(settings.embed_thumbnail)
        self.cb_crop = QCheckBox(strings.crop_square)
        self.cb_crop.setChecked(settings.crop_thumbnail_square)
        self.cb_meta = QCheckBox(strings.embed_metadata)
        self.cb_meta.setChecked(settings.embed_metadata)
        self.cb_lyrics = QCheckBox(strings.fetch_lyrics)
        self.cb_lyrics.setChecked(settings.fetch_lyrics)
        self.cb_norm = QCheckBox(strings.normalize_audio)
        self.cb_norm.setChecked(settings.normalize_audio)
        opts_layout.addWidget(self.cb_thumb)
        opts_layout.addWidget(self.cb_crop)
        opts_layout.addWidget(self.cb_meta)
        opts_layout.addWidget(self.cb_lyrics)
        opts_layout.addWidget(self.cb_norm)
        layout.addWidget(self.opts_card)

        self.mode_combo.currentIndexChanged.connect(self._sync_ui)
        self.format_combo.currentIndexChanged.connect(self._sync_ui)
        self.cb_thumb.toggled.connect(self._sync_ui)
        self._sync_ui()

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton(strings.cancel)
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        ok_btn = QPushButton(strings.start_download)
        ok_btn.setObjectName("PrimaryBtn")
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(ok_btn)
        layout.addLayout(btns)

    def set_inspected_formats(self, options: list[FormatOption]) -> None:
        self.custom_fmt_combo.clear()
        self.custom_fmt_combo.addItem("Auto (best matching resolution)", "")
        for opt in options:
            self.custom_fmt_combo.addItem(opt.label, opt.format_id)
        self.custom_fmt_combo.setVisible(bool(options))
        self.inspect_btn.setEnabled(True)
        self.inspect_btn.setText(self.strings.inspect_formats)

    def _sync_ui(self) -> None:
        mode = MediaMode(self.mode_combo.currentData())
        is_video = mode == MediaMode.VIDEO
        is_audio = mode == MediaMode.AUDIO
        self.video_group.setVisible(is_video)
        self.audio_group.setVisible(is_audio)
        self.trim_row_widget.setVisible(is_audio)
        self.opts_card.setVisible(is_audio or is_video)
        self.cb_thumb.setVisible(is_audio)
        self.cb_crop.setVisible(is_audio)
        self.cb_lyrics.setVisible(is_audio)
        self.cb_norm.setVisible(is_audio)
        self.inspect_btn.setVisible(is_video and not self.track.is_direct_file)
        if is_audio:
            fmt = AudioFormat(self.format_combo.currentData())
            self.fmt_desc.setText(fmt.description(self.settings.language == AppLanguage.KHMER))
            self.quality_combo.setEnabled(fmt.supports_bitrate)
            self.lossless_note.setVisible(not fmt.supports_bitrate)
            self.cb_thumb.setEnabled(fmt.supports_thumbnail_embed)
            self.cb_crop.setEnabled(fmt.supports_thumbnail_embed and self.cb_thumb.isChecked())

    def selected_options(
        self,
    ) -> tuple[AudioFormat, AudioQuality, bool, bool, bool, bool, str, str, str]:
        return (
            AudioFormat(self.format_combo.currentData()),
            AudioQuality(self.quality_combo.currentData()),
            self.cb_thumb.isChecked(),
            self.cb_crop.isChecked(),
            self.cb_meta.isChecked(),
            self.cb_lyrics.isChecked(),
            self.title_edit.text().strip() or self.track.title,
            self.artist_edit.text().strip() or self.track.artist,
            self.album_edit.text().strip(),
        )

    def selected_extra(self) -> tuple[bool, str, str]:
        return (
            self.cb_norm.isChecked(),
            self.trim_start_edit.text().strip(),
            self.trim_end_edit.text().strip(),
        )

    def selected_v2(self) -> dict:
        return {
            "media_mode": MediaMode(self.mode_combo.currentData()),
            "video_format": VideoFormat(self.vfmt_combo.currentData()),
            "video_quality": VideoQuality(self.vq_combo.currentData()),
            "custom_format_id": str(self.custom_fmt_combo.currentData() or ""),
            "download_subtitles": self.cb_subs.isChecked(),
            "subtitle_lang": self.sub_lang_edit.text().strip() or "km,en",
            "embed_subtitles": self.cb_embed_subs.isChecked(),
            "sponsorblock_remove": self.cb_sponsor.isChecked(),
            "referer": self.referer_edit.text().strip(),
            "user_agent": self.ua_edit.text().strip(),
        }


class PlaylistDialog(QDialog):
    def __init__(
        self,
        parent: QWidget,
        playlist: PlaylistInfo,
        settings: AppSettings,
        strings: AppStrings,
        image_cache: ImageCache,
        existing_ids: set[str] | None = None,
    ) -> None:
        super().__init__(parent)
        self.playlist = playlist
        self.strings = strings
        self._existing_ids = existing_ids or set()
        self.setWindowTitle(strings.playlist_title)
        self.setMinimumSize(620, 580)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        header = QHBoxLayout()
        art = ArtworkLabel(image_cache, size=68, radius=12)
        art.set_url(playlist.thumbnail_url)
        header.addWidget(art)
        info = QVBoxLayout()
        title_lbl = QLabel(playlist.title)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet("font-size: 16px; font-weight: 700;")
        sub_lbl = QLabel(f"{playlist.author} • {strings.tracks_count.format(count=len(playlist.tracks))}")
        sub_lbl.setObjectName("MutedText")
        info.addWidget(title_lbl)
        info.addWidget(sub_lbl)
        header.addLayout(info, 1)
        layout.addLayout(header)

        fmt_row = QHBoxLayout()
        self.format_combo = QComboBox()
        for fmt in AudioFormat:
            self.format_combo.addItem(fmt.label, fmt)
        self.format_combo.setCurrentIndex(list(AudioFormat).index(settings.default_format))
        self.quality_combo = QComboBox()
        for q in AudioQuality:
            self.quality_combo.addItem(q.label, q)
        self.quality_combo.setCurrentIndex(list(AudioQuality).index(settings.default_quality))
        fmt_row.addWidget(QLabel(strings.audio_format))
        fmt_row.addWidget(self.format_combo)
        fmt_row.addSpacing(10)
        fmt_row.addWidget(QLabel(strings.audio_quality))
        fmt_row.addWidget(self.quality_combo)
        fmt_row.addStretch(1)
        self.format_combo.currentIndexChanged.connect(
            lambda: self.quality_combo.setEnabled(
                AudioFormat(self.format_combo.currentData()).supports_bitrate
            )
        )
        self.quality_combo.setEnabled(settings.default_format.supports_bitrate)
        layout.addLayout(fmt_row)

        opts_row = QHBoxLayout()
        self.cb_skip_dups = QCheckBox(strings.skip_duplicates)
        self.cb_skip_dups.setChecked(settings.skip_duplicates)
        self.cb_skip_dups.toggled.connect(self._apply_skip_dups)
        self.cb_watch = QCheckBox(strings.watch_playlist)
        self.cb_watch.setChecked(False)
        opts_row.addWidget(self.cb_skip_dups)
        opts_row.addSpacing(12)
        opts_row.addWidget(self.cb_watch)
        opts_row.addStretch(1)
        layout.addLayout(opts_row)

        sel_row = QHBoxLayout()
        sel_row.addWidget(QLabel(strings.playlist_title))
        sel_row.addStretch(1)
        self.toggle_btn = QPushButton(strings.deselect_all)
        self.toggle_btn.setObjectName("SecondaryBtn")
        self.toggle_btn.clicked.connect(self._toggle_all)
        sel_row.addWidget(self.toggle_btn)
        layout.addLayout(sel_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        list_layout = QVBoxLayout(container)
        list_layout.setContentsMargins(0, 0, 6, 0)
        list_layout.setSpacing(6)
        self._checks: list[tuple[QCheckBox, TrackItem, int, bool]] = []
        for idx, track in enumerate(playlist.tracks, 1):
            is_dup = track.id in self._existing_ids
            row = QFrame()
            row.setObjectName("Card")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 6, 10, 6)
            dur = format_duration(track.duration_sec)
            label_text = f"{idx:02d}. {track.title}"
            if track.artist:
                label_text += f"  —  {track.artist}"
            if dur:
                label_text += f"  ({dur})"
            cb = QCheckBox(label_text)
            cb.setChecked(not (is_dup and settings.skip_duplicates))
            cb.toggled.connect(self._update_count)
            rl.addWidget(cb, 1)
            if is_dup:
                dup_badge = QLabel(strings.already_downloaded)
                dup_badge.setObjectName("BadgeMint")
                rl.addWidget(dup_badge)
            list_layout.addWidget(row)
            self._checks.append((cb, track, idx, is_dup))
        list_layout.addStretch(1)
        scroll.setWidget(container)
        layout.addWidget(scroll, 1)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton(strings.cancel)
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        self.ok_btn = QPushButton()
        self.ok_btn.setObjectName("PrimaryBtn")
        self.ok_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(self.ok_btn)
        layout.addLayout(btns)
        self._update_count()

    def _apply_skip_dups(self, skip: bool) -> None:
        if skip:
            for cb, _, _, is_dup in self._checks:
                if is_dup:
                    cb.setChecked(False)
        self._update_count()

    def _toggle_all(self) -> None:
        all_checked = all(cb.isChecked() for cb, _, _, _ in self._checks)
        for cb, _, _, is_dup in self._checks:
            if not all_checked and is_dup and self.cb_skip_dups.isChecked():
                cb.setChecked(False)
            else:
                cb.setChecked(not all_checked)
        self._update_count()

    def _update_count(self) -> None:
        count = sum(1 for cb, _, _, _ in self._checks if cb.isChecked())
        all_checked = count == len(self._checks) and count > 0
        self.toggle_btn.setText(self.strings.deselect_all if all_checked else self.strings.select_all)
        self.ok_btn.setEnabled(count > 0)
        self.ok_btn.setText(
            f"{self.strings.download_all} ({count})"
            if all_checked
            else self.strings.download_selected.format(count=count)
        )

    def selected(self) -> tuple[list[tuple[TrackItem, int]], AudioFormat, AudioQuality]:
        chosen = [(t, idx) for cb, t, idx, _ in self._checks if cb.isChecked()]
        return (
            chosen,
            AudioFormat(self.format_combo.currentData()),
            AudioQuality(self.quality_combo.currentData()),
        )


class LyricsDialog(QDialog):
    """Synced Karaoke Lyrics Viewer — highlights active LRC line and seeks on click."""

    seek_requested = Signal(int)

    def __init__(self, parent: QWidget, title: str, lyrics_text: str, strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{strings.view_lyrics} — {title}")
        self.setMinimumSize(500, 500)
        self._lrc_lines = parse_lrc_lines(lyrics_text)
        self._active_idx = -1

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)
        hdr = QLabel(title)
        hdr.setStyleSheet("font-size: 15px; font-weight: 700;")
        hdr.setWordWrap(True)
        layout.addWidget(hdr)

        if self._lrc_lines:
            hint = QLabel(strings.karaoke_hint)
            hint.setObjectName("MutedText")
            layout.addWidget(hint)
            self.list_widget = QListWidget()
            for ts_ms, line in self._lrc_lines:
                stamp = format_duration(ts_ms // 1000) or "0:00"
                item = QListWidgetItem(f"[{stamp}]  {line}")
                item.setData(Qt.ItemDataRole.UserRole, ts_ms)
                self.list_widget.addItem(item)
            self.list_widget.itemClicked.connect(
                lambda it: self.seek_requested.emit(int(it.data(Qt.ItemDataRole.UserRole) or 0))
            )
            layout.addWidget(self.list_widget, 1)
        else:
            self.list_widget = None
            view = QPlainTextEdit(lyrics_text)
            view.setReadOnly(True)
            layout.addWidget(view, 1)

        close_btn = QPushButton(strings.cancel)
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def set_position(self, position_ms: int) -> None:
        if not self._lrc_lines or self.list_widget is None:
            return
        idx = find_active_lrc_index(self._lrc_lines, position_ms)
        if idx == self._active_idx or idx < 0:
            return
        if 0 <= self._active_idx < self.list_widget.count():
            prev = self.list_widget.item(self._active_idx)
            if prev:
                f = prev.font()
                f.setBold(False)
                prev.setFont(f)
                prev.setForeground(QColor("#9CA3AF"))
        self._active_idx = idx
        cur = self.list_widget.item(idx)
        if cur:
            f = cur.font()
            f.setBold(True)
            cur.setFont(f)
            cur.setForeground(QColor("#FF4B6E"))
            self.list_widget.scrollToItem(cur)


class TrimDialog(QDialog):
    def __init__(self, parent: QWidget, title: str, strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{strings.trim_title} — {title}")
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        hdr = QLabel(title)
        hdr.setWordWrap(True)
        hdr.setStyleSheet("font-weight: 700; font-size: 14px;")
        layout.addWidget(hdr)

        self.start_edit = QLineEdit()
        self.start_edit.setPlaceholderText(strings.trim_start_label)
        self.end_edit = QLineEdit()
        self.end_edit.setPlaceholderText(strings.trim_end_label)
        layout.addWidget(QLabel(strings.trim_start_label))
        layout.addWidget(self.start_edit)
        layout.addWidget(QLabel(strings.trim_end_label))
        layout.addWidget(self.end_edit)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c_btn = QPushButton(strings.cancel)
        c_btn.setObjectName("SecondaryBtn")
        c_btn.clicked.connect(self.reject)
        ok_btn = QPushButton(strings.trim_btn)
        ok_btn.setObjectName("PrimaryBtn")
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(c_btn)
        btns.addWidget(ok_btn)
        layout.addLayout(btns)

    def values(self) -> tuple[str, str]:
        return self.start_edit.text().strip(), self.end_edit.text().strip()


class BulkMetadataDialog(QDialog):
    def __init__(self, parent: QWidget, count: int, strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(strings.bulk_edit_btn)
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        hdr = QLabel(f"{strings.bulk_edit_title} ({count})")
        hdr.setWordWrap(True)
        hdr.setStyleSheet("font-weight: 700;")
        layout.addWidget(hdr)

        self.artist_edit = QLineEdit()
        self.artist_edit.setPlaceholderText(strings.meta_artist_label)
        self.album_edit = QLineEdit()
        self.album_edit.setPlaceholderText(strings.meta_album_label)
        layout.addWidget(QLabel(strings.meta_artist_label))
        layout.addWidget(self.artist_edit)
        layout.addWidget(QLabel(strings.meta_album_label))
        layout.addWidget(self.album_edit)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c_btn = QPushButton(strings.cancel)
        c_btn.setObjectName("SecondaryBtn")
        c_btn.clicked.connect(self.reject)
        ok_btn = QPushButton(strings.bulk_edit_btn)
        ok_btn.setObjectName("PrimaryBtn")
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(c_btn)
        btns.addWidget(ok_btn)
        layout.addLayout(btns)

    def values(self) -> tuple[str, str]:
        return self.artist_edit.text().strip(), self.album_edit.text().strip()


class WifiShareDialog(QDialog):
    def __init__(self, parent: QWidget, server: WifiShareServer, strings: AppStrings) -> None:
        super().__init__(parent)
        self._server = server
        self._strings = strings
        self.setWindowTitle(strings.wifi_share_title)
        self.setMinimumSize(400, 460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)

        desc = QLabel(strings.wifi_share_desc)
        desc.setObjectName("MutedText")
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc)

        self.qr_lbl = QLabel()
        self.qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_lbl.setMinimumSize(220, 220)
        layout.addWidget(self.qr_lbl, 1)

        self.url_lbl = QLabel("—")
        self.url_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.url_lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #FF4B6E;")
        layout.addWidget(self.url_lbl)

        row = QHBoxLayout()
        self.toggle_btn = QPushButton()
        self.toggle_btn.setObjectName("PrimaryBtn")
        self.toggle_btn.clicked.connect(self._toggle)
        self.copy_btn = QPushButton(strings.copy_url)
        self.copy_btn.setObjectName("SecondaryBtn")
        self.copy_btn.clicked.connect(self._copy_url)
        close_btn = QPushButton(strings.cancel)
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(self.accept)
        row.addWidget(self.toggle_btn)
        row.addWidget(self.copy_btn)
        row.addWidget(close_btn)
        layout.addLayout(row)

        if not self._server.is_running:
            self._server.start()
        self._refresh()

    def _toggle(self) -> None:
        if self._server.is_running:
            self._server.stop()
        else:
            self._server.start()
        self._refresh()

    def _copy_url(self) -> None:
        if self._server.url:
            QGuiApplication.clipboard().setText(self._server.url)
            self.url_lbl.setText(f"{self._server.url}  ✓")

    def _refresh(self) -> None:
        if self._server.is_running:
            self.url_lbl.setText(self._server.url)
            self.toggle_btn.setText(self._strings.wifi_stop)
            self.copy_btn.setEnabled(True)
            qr_bytes = make_qr_png_bytes(self._server.url)
            if qr_bytes:
                pix = QPixmap()
                pix.loadFromData(qr_bytes)
                self.qr_lbl.setPixmap(pix.scaled(220, 220, Qt.AspectRatioMode.KeepAspectRatio))
            else:
                self.qr_lbl.setText(self._server.url)
        else:
            self.url_lbl.setText("—")
            self.qr_lbl.setPixmap(QPixmap())
            self.qr_lbl.setText("⏹")
            self.toggle_btn.setText(self._strings.wifi_start)
            self.copy_btn.setEnabled(False)


class MiniPlayerBar(QFrame):
    toggle_play = Signal()
    prev_clicked = Signal()
    next_clicked = Signal()
    seek_requested = Signal(float)
    volume_changed = Signal(float)
    shuffle_toggled = Signal()
    repeat_cycled = Signal()
    lyrics_clicked = Signal()
    close_clicked = Signal()

    def __init__(self, image_cache: ImageCache) -> None:
        super().__init__()
        self.setObjectName("MiniPlayer")
        self._seeking = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        self.artwork = ArtworkLabel(image_cache, size=44, radius=8)
        layout.addWidget(self.artwork)

        meta = QVBoxLayout()
        meta.setSpacing(2)
        self.title_lbl = QLabel("")
        self.title_lbl.setStyleSheet("font-weight: 700;")
        self.artist_lbl = QLabel("")
        self.artist_lbl.setObjectName("MutedText")
        meta.addWidget(self.title_lbl)
        meta.addWidget(self.artist_lbl)
        layout.addLayout(meta, 1)

        controls = QHBoxLayout()
        controls.setSpacing(4)
        self.shuffle_btn = QPushButton("🔀")
        self.shuffle_btn.setObjectName("ChipBtn")
        self.shuffle_btn.setCheckable(True)
        self.shuffle_btn.setFixedSize(34, 32)
        self.shuffle_btn.clicked.connect(self.shuffle_toggled.emit)

        self.prev_btn = QPushButton("⏮")
        self.prev_btn.setObjectName("SecondaryBtn")
        self.prev_btn.setFixedSize(34, 32)
        self.prev_btn.clicked.connect(self.prev_clicked.emit)

        self.play_btn = QPushButton("⏸")
        self.play_btn.setObjectName("PrimaryBtn")
        self.play_btn.setFixedSize(40, 32)
        self.play_btn.clicked.connect(self.toggle_play.emit)

        self.next_btn = QPushButton("⏭")
        self.next_btn.setObjectName("SecondaryBtn")
        self.next_btn.setFixedSize(34, 32)
        self.next_btn.clicked.connect(self.next_clicked.emit)

        self.repeat_btn = QPushButton("🔁")
        self.repeat_btn.setObjectName("ChipBtn")
        self.repeat_btn.setCheckable(True)
        self.repeat_btn.setFixedSize(36, 32)
        self.repeat_btn.clicked.connect(self.repeat_cycled.emit)

        controls.addWidget(self.shuffle_btn)
        controls.addWidget(self.prev_btn)
        controls.addWidget(self.play_btn)
        controls.addWidget(self.next_btn)
        controls.addWidget(self.repeat_btn)
        layout.addLayout(controls)

        self.time_lbl = QLabel("0:00")
        self.time_lbl.setObjectName("MutedText")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setFixedWidth(135)
        self.slider.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.slider.sliderReleased.connect(self._on_seek_released)
        layout.addWidget(self.time_lbl)
        layout.addWidget(self.slider)

        vol_lbl = QLabel("🔊")
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(90)
        self.vol_slider.setFixedWidth(74)
        self.vol_slider.valueChanged.connect(lambda v: self.volume_changed.emit(v / 100.0))
        layout.addWidget(vol_lbl)
        layout.addWidget(self.vol_slider)

        self.lyrics_btn = QPushButton("📝")
        self.lyrics_btn.setObjectName("SecondaryBtn")
        self.lyrics_btn.setFixedSize(32, 30)
        self.lyrics_btn.clicked.connect(self.lyrics_clicked.emit)
        layout.addWidget(self.lyrics_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("SecondaryBtn")
        self.close_btn.setFixedSize(30, 30)
        self.close_btn.clicked.connect(self.close_clicked.emit)
        layout.addWidget(self.close_btn)

        self.setVisible(False)

    def _on_seek_released(self) -> None:
        self._seeking = False
        self.seek_requested.emit(self.slider.value() / 1000.0)

    def update_track(self, title: str, artist: str, thumb_url: str, is_playing: bool) -> None:
        self.title_lbl.setText(title)
        self.artist_lbl.setText(artist)
        self.artwork.set_url(thumb_url)
        self.play_btn.setText("⏸" if is_playing else "▶")
        self.setVisible(True)

    def update_playing(self, is_playing: bool) -> None:
        self.play_btn.setText("⏸" if is_playing else "▶")

    def update_modes(self, shuffle: bool, repeat_mode: RepeatMode) -> None:
        self.shuffle_btn.setChecked(shuffle)
        self.repeat_btn.setChecked(repeat_mode != RepeatMode.OFF)
        self.repeat_btn.setText("🔂" if repeat_mode == RepeatMode.ONE else "🔁")

    def update_position(self, pos_ms: int, dur_ms: int) -> None:
        self.time_lbl.setText(
            f"{format_duration(pos_ms // 1000) or '0:00'} / {format_duration(dur_ms // 1000) or '0:00'}"
        )
        if not self._seeking and dur_ms > 0:
            self.slider.setValue(int((pos_ms / dur_ms) * 1000))


class MediaToolsDialog(QDialog):
    """FFmpeg Media Converter / Trim / Compress 720p / GIF dialog."""

    def __init__(self, parent: QWidget, file_title: str, strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(strings.media_tools_title)
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        lbl = QLabel(file_title)
        lbl.setStyleSheet("font-size: 14px; font-weight: 700;")
        lbl.setWordWrap(True)
        layout.addWidget(lbl)

        self.action_combo = QComboBox()
        self.action_combo.addItem(strings.tool_to_mp3, "to_mp3")
        self.action_combo.addItem(strings.tool_compress, "compress")
        self.action_combo.addItem(strings.tool_trim, "trim")
        self.action_combo.addItem(strings.tool_gif, "gif")
        layout.addWidget(self.action_combo)

        time_row = QHBoxLayout()
        self.start_edit = QLineEdit()
        self.start_edit.setPlaceholderText(strings.trim_start_label)
        self.end_edit = QLineEdit()
        self.end_edit.setPlaceholderText(strings.trim_end_label)
        time_row.addWidget(self.start_edit)
        time_row.addWidget(QLabel("–"))
        time_row.addWidget(self.end_edit)
        self.time_box = QWidget()
        self.time_box.setLayout(time_row)
        layout.addWidget(self.time_box)

        self.action_combo.currentIndexChanged.connect(self._sync_time)
        self._sync_time()

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton(strings.cancel)
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        ok_btn = QPushButton("Run FFmpeg")
        ok_btn.setObjectName("PrimaryBtn")
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(cancel_btn)
        btns.addWidget(ok_btn)
        layout.addLayout(btns)

    def _sync_time(self) -> None:
        act = str(self.action_combo.currentData() or "")
        self.time_box.setVisible(act in ("trim", "gif"))

    def selected_tool(self) -> tuple[str, str, str]:
        return (
            str(self.action_combo.currentData() or "to_mp3"),
            self.start_edit.text().strip(),
            self.end_edit.text().strip(),
        )


class SpeedGraphWidget(QFrame):
    """Real-time Electric Blue-Purple download speed sparkline graph."""

    def __init__(self, max_points: int = 40) -> None:
        super().__init__()
        self.setObjectName("Card")
        self.setFixedHeight(68)
        self._max_points = max_points
        self._samples: list[float] = []
        self._label = "Live Speed"
        self._current_text = ""

    def has_active_data(self) -> bool:
        return any(v > 0 for v in self._samples[-10:])

    def push_sample(self, bytes_per_sec: float, label: str = "Live Speed") -> None:
        self._label = label
        val = max(0.0, float(bytes_per_sec or 0.0))
        self._samples.append(val)
        if len(self._samples) > self._max_points:
            self._samples = self._samples[-self._max_points:]
        if val >= 1024 * 1024:
            self._current_text = f"{val / (1024 * 1024):.1f} MB/s"
        elif val >= 1024:
            self._current_text = f"{val / 1024:.0f} KB/s"
        else:
            self._current_text = f"{val:.0f} B/s" if val > 0 else "—"
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QLinearGradient, QPainter, QPainterPath, QPen

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        h = self.height()
        pad_x, pad_top, pad_bot = 14.0, 22.0, 8.0

        painter.setPen(QColor("#94A3B8"))
        painter.drawText(int(pad_x), 16, f"{self._label}: {self._current_text}")

        if len(self._samples) < 2:
            painter.end()
            return
        max_v = max(max(self._samples), 1024.0)
        usable_w = max(10.0, w - pad_x * 2)
        usable_h = max(10.0, h - pad_top - pad_bot)

        pts: list[QPointF] = []
        n = len(self._samples)
        for i, v in enumerate(self._samples):
            x = pad_x + (usable_w * i) / max(1, n - 1)
            y = pad_top + usable_h * (1.0 - min(1.0, v / max_v))
            pts.append(QPointF(x, y))

        line_path = QPainterPath(pts[0])
        for pt in pts[1:]:
            line_path.lineTo(pt)

        fill_path = QPainterPath(line_path)
        fill_path.lineTo(QPointF(pts[-1].x(), pad_top + usable_h))
        fill_path.lineTo(QPointF(pts[0].x(), pad_top + usable_h))
        fill_path.closeSubpath()

        grad = QLinearGradient(0, pad_top, w, pad_top + usable_h)
        grad.setColorAt(0.0, QColor(59, 130, 246, 95))
        grad.setColorAt(1.0, QColor(124, 58, 237, 25))
        painter.fillPath(fill_path, grad)

        pen = QPen(QColor("#3B82F6"), 2.0)
        painter.setPen(pen)
        painter.drawPath(line_path)
        painter.end()


class RefreshLinkDialog(QDialog):
    """Update an expired download URL while keeping existing resume segments."""

    def __init__(self, parent: QWidget, current_url: str, strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(strings.refresh_link_title)
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        hint = QLabel(strings.refresh_link_hint)
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.url_edit = QLineEdit(current_url)
        self.url_edit.selectAll()
        layout.addWidget(self.url_edit)
        self.referer_edit = QLineEdit()
        self.referer_edit.setPlaceholderText(strings.referer_label)
        layout.addWidget(self.referer_edit)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c_btn = QPushButton(strings.cancel)
        c_btn.setObjectName("SecondaryBtn")
        c_btn.clicked.connect(self.reject)
        ok_btn = QPushButton(strings.resume_btn)
        ok_btn.setObjectName("PrimaryBtn")
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(c_btn)
        btns.addWidget(ok_btn)
        layout.addLayout(btns)

    def values(self) -> tuple[str, str]:
        return self.url_edit.text().strip(), self.referer_edit.text().strip()


class ExtensionSetupDialog(QDialog):
    """1-click guided setup for the bundled KHUN Browser Extension."""

    def __init__(
        self,
        parent: QWidget,
        ext_dir: Path | None,
        bridge_url: str,
        bridge_token: str,
        strings: AppStrings,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(strings.ext_wizard_title)
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        body = QLabel(strings.ext_wizard_body)
        body.setWordWrap(True)
        layout.addWidget(body)

        if ext_dir is not None:
            path_lbl = QLineEdit(str(ext_dir))
            path_lbl.setReadOnly(True)
            layout.addWidget(path_lbl)

        self.status_lbl = QLabel(f"Bridge: {bridge_url}")
        self.status_lbl.setObjectName("MutedText")
        layout.addWidget(self.status_lbl)

        row1 = QHBoxLayout()
        btn_chrome = QPushButton("Open chrome://extensions")
        btn_chrome.setObjectName("SecondaryBtn")
        btn_chrome.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("chrome://extensions")))
        btn_edge = QPushButton("Open edge://extensions")
        btn_edge.setObjectName("SecondaryBtn")
        btn_edge.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("edge://extensions")))
        btn_folder = QPushButton(strings.open_ext_folder_btn)
        btn_folder.setObjectName("PrimaryBtn")
        btn_folder.setEnabled(ext_dir is not None and ext_dir.is_dir())
        btn_folder.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(ext_dir))) if ext_dir else None
        )
        row1.addWidget(btn_chrome)
        row1.addWidget(btn_edge)
        row1.addWidget(btn_folder)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        btn_copy = QPushButton(strings.copy_token_btn)
        btn_copy.setObjectName("SecondaryBtn")
        btn_copy.clicked.connect(lambda: (QGuiApplication.clipboard().setText(bridge_token), self.status_lbl.setText(strings.token_copied)))
        btn_test = QPushButton(strings.ext_test_btn)
        btn_test.setObjectName("SecondaryBtn")
        btn_test.clicked.connect(lambda: self._test_bridge(bridge_url))
        btn_close = QPushButton(strings.cancel)
        btn_close.setObjectName("SecondaryBtn")
        btn_close.clicked.connect(self.accept)
        row2.addWidget(btn_copy)
        row2.addWidget(btn_test)
        row2.addStretch(1)
        row2.addWidget(btn_close)
        layout.addLayout(row2)

    def _test_bridge(self, bridge_url: str) -> None:
        import requests

        try:
            r = requests.get(f"{bridge_url}/health", timeout=3)
            if r.ok:
                data = r.json()
                self.status_lbl.setText(f"✓ Connected: {data.get('app')} v{data.get('version')}")
            else:
                self.status_lbl.setText(f"HTTP {r.status_code}")
        except Exception as exc:
            self.status_lbl.setText(f"Offline: {exc}")


class LiveRecorderDialog(QDialog):
    """Input dialog for starting a live HLS/HTTP stream recording."""

    def __init__(self, parent: QWidget, strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(strings.live_rec_title)
        self.setMinimumWidth(500)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://.../live.m3u8")
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Live Stream Title")
        self.ref_edit = QLineEdit()
        self.ref_edit.setPlaceholderText(strings.referer_label)
        layout.addWidget(QLabel(strings.live_rec_title))
        layout.addWidget(self.url_edit)
        layout.addWidget(self.title_edit)
        layout.addWidget(self.ref_edit)

        btns = QHBoxLayout()
        btns.addStretch(1)
        c_btn = QPushButton(strings.cancel)
        c_btn.setObjectName("SecondaryBtn")
        c_btn.clicked.connect(self.reject)
        ok_btn = QPushButton(strings.live_rec_start)
        ok_btn.setObjectName("PrimaryBtn")
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(c_btn)
        btns.addWidget(ok_btn)
        layout.addLayout(btns)

    def values(self) -> tuple[str, str, str]:
        return (
            self.url_edit.text().strip(),
            self.title_edit.text().strip() or "live_stream",
            self.ref_edit.text().strip(),
        )


class UpdateDialog(QDialog):
    """Auto-Update dialog with What's New, SHA-256 badge, Update Now / Remind Later / Skip Version."""

    def __init__(self, parent: QWidget, info, strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(strings.update_dialog_title)
        self.setMinimumWidth(520)
        self.action = "later"  # update | later | skip

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        hdr = QLabel(f"v{info.current_version}  →  v{info.latest_version}")
        hdr.setStyleSheet("font-size: 16px; font-weight: 700; color: #3B82F6;")
        layout.addWidget(hdr)

        if getattr(info, "sha256", ""):
            sha_lbl = QLabel(f"✓ {strings.update_sha_verified}: {info.sha256[:16]}…")
            sha_lbl.setStyleSheet("color: #2DD4BF; font-size: 12px;")
            layout.addWidget(sha_lbl)

        notes = QTextEdit()
        notes.setReadOnly(True)
        notes.setMinimumHeight(140)
        notes.setPlainText(info.notes or f"KHUN Download Manager v{info.latest_version}")
        layout.addWidget(notes)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        btns = QHBoxLayout()
        skip_btn = QPushButton(strings.skip_version_btn)
        skip_btn.setObjectName("SecondaryBtn")
        skip_btn.clicked.connect(lambda: self._finish("skip"))
        later_btn = QPushButton(strings.remind_later_btn)
        later_btn.setObjectName("SecondaryBtn")
        later_btn.clicked.connect(lambda: self._finish("later"))
        upd_btn = QPushButton(strings.update_now_btn)
        upd_btn.setObjectName("PrimaryBtn")
        upd_btn.clicked.connect(lambda: self._finish("update"))
        btns.addWidget(skip_btn)
        btns.addStretch(1)
        btns.addWidget(later_btn)
        btns.addWidget(upd_btn)
        layout.addLayout(btns)

    def _finish(self, act: str) -> None:
        self.action = act
        self.accept()


class CustomRulesDialog(QDialog):
    """Editor for user custom EasyList/ABP AdBlock rules."""

    def __init__(self, parent: QWidget, rules_text: str, strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(strings.adblock_custom_rules_btn)
        self.resize(520, 380)
        layout = QVBoxLayout(self)
        hint = QLabel("One rule per line: ||ads.example.com^   @@||safe.example.com^   site.com##.banner")
        hint.setWordWrap(True)
        hint.setObjectName("MutedText")
        layout.addWidget(hint)
        self.editor = QTextEdit()
        self.editor.setPlainText(rules_text or "")
        layout.addWidget(self.editor, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel_btn = QPushButton(strings.cancel)
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Save")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self.accept)
        row.addWidget(cancel_btn)
        row.addWidget(save_btn)
        layout.addLayout(row)

    def rules_text(self) -> str:
        return self.editor.toPlainText().strip()


class RssWatcherDialog(QDialog):
    """Manage YouTube Channel / RSS feed URLs and trigger immediate sync."""

    def __init__(self, parent: QWidget, feeds: list[str], strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(strings.rss_watcher_title)
        self.resize(560, 400)
        layout = QVBoxLayout(self)
        hint = QLabel(
            "One RSS/Atom URL per line (e.g. https://www.youtube.com/feeds/videos.xml?channel_id=UC...):"
        )
        hint.setWordWrap(True)
        hint.setObjectName("MutedText")
        layout.addWidget(hint)
        self.editor = QTextEdit()
        self.editor.setPlainText("\n".join(feeds or []))
        layout.addWidget(self.editor, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel_btn = QPushButton(strings.cancel)
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        sync_btn = QPushButton("Save & Fetch Latest")
        sync_btn.setObjectName("PrimaryBtn")
        sync_btn.clicked.connect(self.accept)
        row.addWidget(cancel_btn)
        row.addWidget(sync_btn)
        layout.addLayout(row)

    def feeds(self) -> list[str]:
        return [
            line.strip()
            for line in self.editor.toPlainText().splitlines()
            if line.strip().startswith(("http://", "https://"))
        ][:50]


class ShortcutsDialog(QDialog):
    """Keyboard Shortcuts Cheat Sheet dialog."""

    def __init__(self, parent: QWidget, strings: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(strings.shortcuts_btn)
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        rows = [
            ("Ctrl + V / Paste Link", "Resolve URL or playlist immediately"),
            ("Media Play / Pause", "Play / Pause built-in audio player"),
            ("Media Next / Prev", "Skip to next / previous library track"),
            ("Drag & Drop URL", "Queue dropped website links"),
            ("Double-click tray icon", "Restore KHUN Download Manager"),
            ("Enter in Browser bar", "Navigate URL or search Google"),
        ]
        txt = QTextEdit()
        txt.setReadOnly(True)
        txt.setPlainText("\n".join(f"{k:<26} {v}" for k, v in rows))
        layout.addWidget(txt)
        btn = QPushButton(strings.close)
        btn.setObjectName("PrimaryBtn")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)





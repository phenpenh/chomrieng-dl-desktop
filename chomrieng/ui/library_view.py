from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import DownloadedTrack, FileCategory, format_duration, format_file_size
from ..strings import AppStrings
from .widgets import ArtworkLabel, ImageCache


def open_folder_in_os(path: str) -> None:
    folder = Path(path)
    if folder.is_file():
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", str(folder)])
            return
        folder = folder.parent
    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(str(folder))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(folder)])
    else:
        subprocess.Popen(["xdg-open", str(folder)])


class LibraryView(QWidget):
    play_clicked = Signal(object)
    delete_clicked = Signal(object)
    lyrics_clicked = Signal(object)
    trim_clicked = Signal(object)
    tools_clicked = Signal(object)
    wifi_share_clicked = Signal()
    export_m3u8_clicked = Signal(list)
    bulk_edit_clicked = Signal(list)

    def __init__(self, image_cache: ImageCache, strings: AppStrings, output_dir: str) -> None:
        super().__init__()
        self._cache = image_cache
        self._strings = strings
        self._output_dir = output_dir
        self._tracks: list[DownloadedTrack] = []
        self._filter_text = ""
        self._category = FileCategory.ALL
        self._current_id = ""
        self._is_playing = False

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(10)

        header = QHBoxLayout()
        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        header.addWidget(self.page_title)
        self.count_badge = QLabel()
        self.count_badge.setObjectName("BadgeMint")
        self.count_badge.setVisible(False)
        header.addSpacing(8)
        header.addWidget(self.count_badge)
        header.addStretch(1)

        self.wifi_btn = QPushButton()
        self.wifi_btn.setObjectName("SecondaryBtn")
        self.wifi_btn.clicked.connect(self.wifi_share_clicked.emit)
        header.addWidget(self.wifi_btn)

        self.bulk_btn = QPushButton()
        self.bulk_btn.setObjectName("SecondaryBtn")
        self.bulk_btn.clicked.connect(lambda: self.bulk_edit_clicked.emit(self._filtered_tracks()))
        header.addWidget(self.bulk_btn)

        self.m3u_btn = QPushButton()
        self.m3u_btn.setObjectName("SecondaryBtn")
        self.m3u_btn.clicked.connect(lambda: self.export_m3u8_clicked.emit(self._filtered_tracks()))
        header.addWidget(self.m3u_btn)

        self.open_dir_btn = QPushButton()
        self.open_dir_btn.setObjectName("SecondaryBtn")
        self.open_dir_btn.clicked.connect(lambda: open_folder_in_os(self._output_dir))
        header.addWidget(self.open_dir_btn)
        root.addLayout(header)

        self.folder_lbl = QLabel()
        self.folder_lbl.setObjectName("MutedText")
        root.addWidget(self.folder_lbl)

        # Smart category filter chips
        cat_row = QHBoxLayout()
        cat_row.setSpacing(6)
        self._cat_buttons: dict[FileCategory, QPushButton] = {}
        for cat in (
            FileCategory.ALL,
            FileCategory.VIDEO,
            FileCategory.AUDIO,
            FileCategory.DOCUMENT,
            FileCategory.ARCHIVE,
            FileCategory.PROGRAM,
        ):
            btn = QPushButton()
            btn.setObjectName("ChipBtn")
            btn.setCheckable(True)
            btn.setChecked(cat == self._category)
            btn.clicked.connect(lambda _=False, c=cat: self._set_category(c))
            self._cat_buttons[cat] = btn
            cat_row.addWidget(btn)
        cat_row.addStretch(1)
        root.addLayout(cat_row)

        self.search_input = QLineEdit()
        self.search_input.textChanged.connect(self._on_filter_changed)
        root.addWidget(self.search_input)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 4, 6, 12)
        self.list_layout.setSpacing(10)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

        self.apply_strings(strings, output_dir)

    def apply_strings(self, strings: AppStrings, output_dir: str | None = None) -> None:
        self._strings = strings
        if output_dir:
            self._output_dir = output_dir
        self.page_title.setText(strings.tab_library)
        self.wifi_btn.setText(strings.wifi_share_btn)
        self.bulk_btn.setText(strings.bulk_edit_btn)
        self.m3u_btn.setText(strings.export_m3u8_btn)
        self.open_dir_btn.setText(strings.open_folder)
        self.folder_lbl.setText(f"{strings.save_folder_label}: {self._output_dir}")
        self.search_input.setPlaceholderText(strings.library_search_placeholder)
        labels = {
            FileCategory.ALL: strings.cat_all,
            FileCategory.VIDEO: strings.cat_video,
            FileCategory.AUDIO: strings.cat_audio,
            FileCategory.DOCUMENT: strings.cat_document,
            FileCategory.ARCHIVE: strings.cat_archive,
            FileCategory.PROGRAM: strings.cat_program,
        }
        for cat, btn in self._cat_buttons.items():
            btn.setText(labels[cat])
        self._render()

    def _set_category(self, category: FileCategory) -> None:
        self._category = category
        for cat, btn in self._cat_buttons.items():
            btn.setChecked(cat == category)
        self._render()

    def set_tracks(self, tracks: list[DownloadedTrack]) -> None:
        self._tracks = list(tracks)
        self.count_badge.setText(self._strings.tracks_count.format(count=len(self._tracks)))
        self.count_badge.setVisible(bool(self._tracks))
        self.bulk_btn.setEnabled(bool(self._tracks))
        self.m3u_btn.setEnabled(bool(self._tracks))
        self._render()

    def set_playback_state(self, track_id: str, is_playing: bool) -> None:
        self._current_id = track_id
        self._is_playing = is_playing
        self._render()

    def _on_filter_changed(self, text: str) -> None:
        self._filter_text = text.strip().lower()
        self._render()

    def _confirm_delete(self, track: DownloadedTrack) -> None:
        s = self._strings
        reply = QMessageBox.question(
            self,
            s.confirm_delete_title,
            f"{s.confirm_delete_body}\n\n{track.title}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.delete_clicked.emit(track)

    def _filtered_tracks(self) -> list[DownloadedTrack]:
        items = self._tracks
        if self._category != FileCategory.ALL:
            items = [t for t in items if t.category == self._category.value]
        if not self._filter_text:
            return items
        q = self._filter_text
        return [
            t for t in items
            if q in t.title.lower() or q in t.artist.lower() or q in t.album.lower() or q in t.format.lower()
        ]

    def _render(self) -> None:
        while self.list_layout.count():
            child = self.list_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        s = self._strings
        items = self._filtered_tracks()
        if not items:
            empty = QFrame()
            empty.setObjectName("Card")
            el = QVBoxLayout(empty)
            el.setContentsMargins(24, 48, 24, 48)
            el.setSpacing(8)
            et = QLabel(s.no_results if self._filter_text else s.library_empty_title)
            et.setStyleSheet("font-size: 16px; font-weight: 700;")
            et.setAlignment(Qt.AlignmentFlag.AlignCenter)
            el.addWidget(et)
            if not self._filter_text:
                es = QLabel(s.library_empty_subtitle)
                es.setObjectName("MutedText")
                es.setAlignment(Qt.AlignmentFlag.AlignCenter)
                es.setWordWrap(True)
                el.addWidget(es)
            self.list_layout.addWidget(empty)
            self.list_layout.addStretch(1)
            return

        for track in items:
            is_current = track.id == self._current_id
            card = QFrame()
            card.setObjectName("CardHighlight" if is_current else "Card")
            row = QHBoxLayout(card)
            row.setContentsMargins(12, 10, 14, 10)
            row.setSpacing(8)

            art = ArtworkLabel(self._cache, size=50, radius=10)
            art.set_url(track.thumbnail_url)
            row.addWidget(art)

            meta = QVBoxLayout()
            meta.setSpacing(2)
            t_lbl = QLabel(track.title)
            t_lbl.setStyleSheet("font-weight: 700;")
            t_lbl.setWordWrap(True)
            meta.addWidget(t_lbl)

            sub_parts = [track.artist]
            if track.album:
                sub_parts.append(track.album)
            dur = format_duration(track.duration_sec)
            if dur:
                sub_parts.append(dur)
            sub_lbl = QLabel(" • ".join(p for p in sub_parts if p))
            sub_lbl.setObjectName("MutedText")
            meta.addWidget(sub_lbl)

            badge_row = QHBoxLayout()
            fmt_badge = QLabel(track.format.upper())
            fmt_badge.setObjectName("Badge")
            badge_row.addWidget(fmt_badge)
            if track.lyrics_path:
                lrc_badge = QLabel("LRC")
                lrc_badge.setObjectName("BadgeMint")
                badge_row.addWidget(lrc_badge)
            if track.file_size_bytes > 0:
                sz = QLabel(format_file_size(track.file_size_bytes))
                sz.setObjectName("MutedText")
                badge_row.addWidget(sz)
            badge_row.addStretch(1)
            meta.addLayout(badge_row)
            row.addLayout(meta, 1)

            play_btn = QPushButton("⏸" if (is_current and self._is_playing) else "▶")
            play_btn.setObjectName("PrimaryBtn")
            play_btn.setFixedWidth(40)
            play_btn.clicked.connect(lambda _=False, t=track: self.play_clicked.emit(t))
            row.addWidget(play_btn)

            lrc_btn = QPushButton(s.view_lyrics)
            lrc_btn.setObjectName("SecondaryBtn")
            lrc_btn.clicked.connect(lambda _=False, t=track: self.lyrics_clicked.emit(t))
            row.addWidget(lrc_btn)

            trim_btn = QPushButton(s.trim_btn)
            trim_btn.setObjectName("SecondaryBtn")
            trim_btn.clicked.connect(lambda _=False, t=track: self.trim_clicked.emit(t))
            row.addWidget(trim_btn)

            if track.category in ("video", "audio"):
                tools_btn = QPushButton(s.media_tools_btn)
                tools_btn.setObjectName("SecondaryBtn")
                tools_btn.clicked.connect(lambda _=False, t=track: self.tools_clicked.emit(t))
                row.addWidget(tools_btn)

            show_btn = QPushButton(s.reveal_file)
            show_btn.setObjectName("SecondaryBtn")
            show_btn.clicked.connect(lambda _=False, p=track.file_path: open_folder_in_os(p))
            row.addWidget(show_btn)

            del_btn = QPushButton(s.delete)
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda _=False, t=track: self._confirm_delete(t))
            row.addWidget(del_btn)

            self.list_layout.addWidget(card)
        self.list_layout.addStretch(1)

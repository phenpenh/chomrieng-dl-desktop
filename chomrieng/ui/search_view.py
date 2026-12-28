from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..engine import is_url
from ..models import SearchFilter, TrackItem, WatchedPlaylist, format_duration
from ..strings import AppStrings
from .widgets import ArtworkLabel, ImageCache


class SearchView(QWidget):
    search_submitted = Signal(str, object)
    query_typed = Signal(str)
    filter_changed = Signal(object)
    track_clicked = Signal(object)
    clipboard_empty = Signal()
    history_cleared = Signal()
    batch_import_clicked = Signal()
    sync_playlist_clicked = Signal(object)
    remove_watched_clicked = Signal(str)

    def __init__(self, image_cache: ImageCache, strings: AppStrings) -> None:
        super().__init__()
        self._cache = image_cache
        self._strings = strings
        self._filter = SearchFilter.SONGS
        self._results: list[TrackItem] = []
        self._history: list[str] = []
        self._watched: list[WatchedPlaylist] = []
        self._existing_ids: set[str] = set()
        self._loading = False
        self._has_searched = False
        self._error = ""

        self._suggest_timer = QTimer(self)
        self._suggest_timer.setSingleShot(True)
        self._suggest_timer.setInterval(180)
        self._suggest_timer.timeout.connect(self._emit_suggest_query)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        root.addWidget(self.page_title)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.returnPressed.connect(self._on_submit)
        self.search_input.textChanged.connect(self._on_text_changed)
        bar.addWidget(self.search_input, 1)

        self.paste_btn = QPushButton()
        self.paste_btn.setObjectName("SecondaryBtn")
        self.paste_btn.clicked.connect(self._on_paste)
        bar.addWidget(self.paste_btn)

        self.batch_btn = QPushButton()
        self.batch_btn.setObjectName("SecondaryBtn")
        self.batch_btn.clicked.connect(self.batch_import_clicked.emit)
        bar.addWidget(self.batch_btn)

        self.clear_btn = QPushButton()
        self.clear_btn.setObjectName("SecondaryBtn")
        self.clear_btn.clicked.connect(self._on_clear)
        self.clear_btn.setVisible(False)
        bar.addWidget(self.clear_btn)

        self.search_btn = QPushButton()
        self.search_btn.setObjectName("PrimaryBtn")
        self.search_btn.clicked.connect(self._on_submit)
        bar.addWidget(self.search_btn)
        root.addLayout(bar)

        self.suggestions_box = QFrame()
        self.suggestions_box.setObjectName("SuggestionsBox")
        self.suggestions_layout = QVBoxLayout(self.suggestions_box)
        self.suggestions_layout.setContentsMargins(6, 4, 6, 4)
        self.suggestions_layout.setSpacing(2)
        self.suggestions_box.setVisible(False)
        root.addWidget(self.suggestions_box)

        chips = QHBoxLayout()
        chips.setSpacing(8)
        self.songs_chip = QPushButton()
        self.songs_chip.setObjectName("ChipBtn")
        self.songs_chip.setCheckable(True)
        self.songs_chip.setChecked(True)
        self.songs_chip.clicked.connect(lambda: self._select_filter(SearchFilter.SONGS))

        self.playlists_chip = QPushButton()
        self.playlists_chip.setObjectName("ChipBtn")
        self.playlists_chip.setCheckable(True)
        self.playlists_chip.clicked.connect(lambda: self._select_filter(SearchFilter.PLAYLISTS))
        chips.addWidget(self.songs_chip)
        chips.addWidget(self.playlists_chip)
        chips.addStretch(1)
        root.addLayout(chips)

        self.status_lbl = QLabel()
        self.status_lbl.setObjectName("MutedText")
        self.status_lbl.setVisible(False)
        root.addWidget(self.status_lbl)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 4, 6, 12)
        self.list_layout.setSpacing(10)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

        self.apply_strings(strings)

    def apply_strings(self, strings: AppStrings) -> None:
        self._strings = strings
        self.page_title.setText(strings.tab_search)
        self.search_input.setPlaceholderText(strings.search_placeholder)
        self.paste_btn.setText(strings.paste_link)
        self.batch_btn.setText(strings.import_batch)
        self.clear_btn.setText(strings.clear)
        self.search_btn.setText(strings.search_button)
        self.songs_chip.setText(strings.filter_songs)
        self.playlists_chip.setText(strings.filter_playlists)
        self._render_results()

    def set_history(self, history: list[str]) -> None:
        self._history = list(history)
        if not self._has_searched and not self._results:
            self._render_results()

    def set_watched_playlists(self, items: list[WatchedPlaylist]) -> None:
        self._watched = list(items)
        if not self._has_searched and not self._results:
            self._render_results()

    def set_existing_ids(self, ids: set[str]) -> None:
        self._existing_ids = set(ids)
        if self._results:
            self._render_results()

    def set_query_text(self, text: str) -> None:
        self.search_input.blockSignals(True)
        self.search_input.setText(text)
        self.search_input.blockSignals(False)
        self.clear_btn.setVisible(bool(text))

    def set_suggestions(self, items: list[str]) -> None:
        while self.suggestions_layout.count():
            child = self.suggestions_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        for text in items:
            btn = QPushButton(f"🔎  {text}")
            btn.setObjectName("SuggestionBtn")
            btn.clicked.connect(lambda _=False, t=text: self._pick_suggestion(t))
            self.suggestions_layout.addWidget(btn)
        self.suggestions_box.setVisible(bool(items))

    def set_loading(self, loading: bool, playlist: bool = False) -> None:
        self._loading = loading
        if loading:
            self.set_suggestions([])
            self.status_lbl.setText(
                self._strings.loading_playlist if playlist else self._strings.searching
            )
            self.status_lbl.setVisible(True)
        else:
            self.status_lbl.setVisible(False)
        self.search_btn.setEnabled(not loading)

    def set_results(self, results: list[TrackItem], error: str = "") -> None:
        self._has_searched = True
        self._results = results
        self._error = error
        self.set_loading(False)
        self._render_results()

    def _on_text_changed(self, text: str) -> None:
        self.clear_btn.setVisible(bool(text))
        trimmed = text.strip()
        if len(trimmed) < 2 or is_url(trimmed):
            self._suggest_timer.stop()
            self.set_suggestions([])
            return
        self._suggest_timer.start()

    def _emit_suggest_query(self) -> None:
        text = self.search_input.text().strip()
        if len(text) >= 2 and not is_url(text):
            self.query_typed.emit(text)

    def _pick_suggestion(self, text: str) -> None:
        self.set_query_text(text)
        self.set_suggestions([])
        self.search_submitted.emit(text, self._filter)

    def _on_paste(self) -> None:
        text = (QGuiApplication.clipboard().text() or "").strip()
        if not text:
            self.clipboard_empty.emit()
            return
        self.set_query_text(text)
        self.set_suggestions([])
        self.search_submitted.emit(text, self._filter)

    def _on_clear(self) -> None:
        self._suggest_timer.stop()
        self.set_query_text("")
        self.set_suggestions([])
        self._has_searched = False
        self._results = []
        self._error = ""
        self._render_results()

    def _on_submit(self) -> None:
        text = self.search_input.text().strip()
        if not text:
            return
        self._suggest_timer.stop()
        self.set_suggestions([])
        self.search_submitted.emit(text, self._filter)

    def _select_filter(self, flt: SearchFilter) -> None:
        self._filter = flt
        self.songs_chip.setChecked(flt == SearchFilter.SONGS)
        self.playlists_chip.setChecked(flt == SearchFilter.PLAYLISTS)
        self.filter_changed.emit(flt)
        text = self.search_input.text().strip()
        if text and not is_url(text):
            self.search_submitted.emit(text, flt)

    def _render_results(self) -> None:
        while self.list_layout.count():
            child = self.list_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        s = self._strings
        if self._results:
            for item in self._results:
                self.list_layout.addWidget(self._build_track_card(item))
            self.list_layout.addStretch(1)
            return

        if self._has_searched:
            msg = QLabel(self._error or s.no_results)
            msg.setObjectName("MutedText")
            msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
            msg.setWordWrap(True)
            msg.setContentsMargins(24, 60, 24, 60)
            self.list_layout.addWidget(msg)
            self.list_layout.addStretch(1)
            return

        if self._watched:
            watch_card = QFrame()
            watch_card.setObjectName("Card")
            wl_box = QVBoxLayout(watch_card)
            wl_box.setContentsMargins(16, 12, 16, 12)
            wl_box.setSpacing(8)
            wt_hdr = QLabel(s.watched_playlists_title)
            wt_hdr.setObjectName("SectionTitle")
            wl_box.addWidget(wt_hdr)
            for wp in self._watched:
                row = QHBoxLayout()
                lbl = QLabel(f"📋  {wp.title}")
                lbl.setStyleSheet("font-weight: 600;")
                row.addWidget(lbl, 1)
                sync_btn = QPushButton(s.sync_playlist)
                sync_btn.setObjectName("PrimaryBtn")
                sync_btn.clicked.connect(lambda _=False, p=wp: self.sync_playlist_clicked.emit(p))
                rm_btn = QPushButton("✕")
                rm_btn.setObjectName("SecondaryBtn")
                rm_btn.setFixedWidth(32)
                rm_btn.clicked.connect(lambda _=False, pid=wp.id: self.remove_watched_clicked.emit(pid))
                row.addWidget(sync_btn)
                row.addWidget(rm_btn)
                wl_box.addLayout(row)
            self.list_layout.addWidget(watch_card)

        if self._history:
            hist_card = QFrame()
            hist_card.setObjectName("Card")
            hl = QVBoxLayout(hist_card)
            hl.setContentsMargins(16, 12, 16, 12)
            hl.setSpacing(8)
            hdr = QHBoxLayout()
            ht = QLabel(s.search_history_title)
            ht.setObjectName("SectionTitle")
            hdr.addWidget(ht)
            hdr.addStretch(1)
            clr = QPushButton(s.clear_history)
            clr.setObjectName("SecondaryBtn")
            clr.clicked.connect(self.history_cleared.emit)
            hdr.addWidget(clr)
            hl.addLayout(hdr)
            for term in self._history[:8]:
                btn = QPushButton(f"↺  {term}")
                btn.setObjectName("SuggestionBtn")
                btn.clicked.connect(lambda _=False, t=term: self._pick_suggestion(t))
                hl.addWidget(btn)
            self.list_layout.addWidget(hist_card)

        welcome = QFrame()
        welcome.setObjectName("Card")
        wl = QVBoxLayout(welcome)
        wl.setContentsMargins(24, 24, 24, 24)
        wl.setSpacing(8)
        wt = QLabel(s.search_empty_title)
        wt.setStyleSheet("font-size: 17px; font-weight: 700;")
        wt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ws = QLabel(s.search_empty_subtitle)
        ws.setObjectName("MutedText")
        ws.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ws.setWordWrap(True)
        wl.addWidget(wt)
        wl.addWidget(ws)
        self.list_layout.addWidget(welcome)

        tips = QFrame()
        tips.setObjectName("Card")
        tl = QVBoxLayout(tips)
        tl.setContentsMargins(20, 14, 20, 14)
        tl.setSpacing(6)
        tt = QLabel(s.quick_tips_title)
        tt.setObjectName("SectionTitle")
        tl.addWidget(tt)
        for line in (s.quick_tip_1, s.quick_tip_2, s.quick_tip_3):
            lbl = QLabel(f"•  {line}")
            lbl.setObjectName("MutedText")
            lbl.setWordWrap(True)
            tl.addWidget(lbl)
        self.list_layout.addWidget(tips)
        self.list_layout.addStretch(1)

    def _build_track_card(self, item: TrackItem) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 10, 14, 10)
        row.setSpacing(12)

        art = ArtworkLabel(self._cache, size=56, radius=10)
        art.set_url(item.thumbnail_url)
        row.addWidget(art)

        meta = QVBoxLayout()
        meta.setSpacing(2)
        title_lbl = QLabel(item.title)
        title_lbl.setStyleSheet("font-size: 14px; font-weight: 700;")
        title_lbl.setWordWrap(True)
        meta.addWidget(title_lbl)

        parts = [item.artist]
        if item.is_playlist and item.track_count > 0:
            parts.append(self._strings.tracks_count.format(count=item.track_count))
        elif item.album:
            parts.append(item.album)
        dur = format_duration(item.duration_sec)
        if dur:
            parts.append(dur)
        sub_lbl = QLabel(" • ".join(p for p in parts if p))
        sub_lbl.setObjectName("MutedText")
        meta.addWidget(sub_lbl)

        badges = QHBoxLayout()
        if item.is_playlist:
            badge = QLabel("PLAYLIST")
            badge.setObjectName("BadgeAmber")
            badges.addWidget(badge)
        if not item.is_playlist and item.id in self._existing_ids:
            dup = QLabel(self._strings.already_downloaded)
            dup.setObjectName("BadgeMint")
            badges.addWidget(dup)
        badges.addStretch(1)
        meta.addLayout(badges)

        row.addLayout(meta, 1)

        dl_btn = QPushButton(self._strings.download)
        dl_btn.setObjectName("PrimaryBtn")
        dl_btn.clicked.connect(lambda _=False, t=item: self.track_clicked.emit(t))
        row.addWidget(dl_btn)
        return card

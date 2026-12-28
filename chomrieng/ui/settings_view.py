from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import AppLanguage, AppSettings, AudioFormat, AudioQuality, ThemeMode
from ..strings import AppStrings


class SettingsView(QWidget):
    settings_changed = Signal(object)
    check_updates_clicked = Signal()
    export_backup_clicked = Signal()
    import_backup_clicked = Signal()

    def __init__(
        self,
        settings: AppSettings,
        strings: AppStrings,
        ytdlp_version: str,
        ffmpeg_found: bool,
        deno_found: bool = False,
    ) -> None:
        super().__init__()
        self._settings = settings
        self._strings = strings
        self._ytdlp_version = ytdlp_version
        self._ffmpeg_found = ffmpeg_found
        self._deno_found = deno_found
        self._building = True

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        root.addWidget(self.page_title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 4, 6, 16)
        col.setSpacing(14)

        # Defaults & Folders card
        def_card, def_l = self._make_card()
        self.def_title = QLabel()
        self.def_title.setObjectName("SectionTitle")
        def_l.addWidget(self.def_title)

        row_fmt = QHBoxLayout()
        self.fmt_lbl = QLabel()
        self.fmt_combo = QComboBox()
        for fmt in AudioFormat:
            self.fmt_combo.addItem(fmt.label, fmt)
        self.fmt_combo.setCurrentIndex(list(AudioFormat).index(settings.default_format))
        self.fmt_combo.currentIndexChanged.connect(self._emit_change)
        row_fmt.addWidget(self.fmt_lbl)
        row_fmt.addStretch(1)
        row_fmt.addWidget(self.fmt_combo)
        def_l.addLayout(row_fmt)

        row_q = QHBoxLayout()
        self.qual_lbl = QLabel()
        self.qual_combo = QComboBox()
        for q in AudioQuality:
            self.qual_combo.addItem(q.label, q)
        self.qual_combo.setCurrentIndex(list(AudioQuality).index(settings.default_quality))
        self.qual_combo.currentIndexChanged.connect(self._emit_change)
        row_q.addWidget(self.qual_lbl)
        row_q.addStretch(1)
        row_q.addWidget(self.qual_combo)
        def_l.addLayout(row_q)

        row_conc = QHBoxLayout()
        self.conc_lbl = QLabel()
        self.conc_combo = QComboBox()
        for n in range(1, 6):
            self.conc_combo.addItem("", n)
        self.conc_combo.setCurrentIndex(max(1, min(5, settings.max_concurrent_downloads)) - 1)
        self.conc_combo.currentIndexChanged.connect(self._emit_change)
        row_conc.addWidget(self.conc_lbl)
        row_conc.addStretch(1)
        row_conc.addWidget(self.conc_combo)
        def_l.addLayout(row_conc)

        row_dir = QHBoxLayout()
        self.dir_lbl = QLabel()
        self.dir_val = QLabel(settings.output_dir)
        self.dir_val.setObjectName("MutedText")
        self.browse_btn = QPushButton()
        self.browse_btn.setObjectName("SecondaryBtn")
        self.browse_btn.clicked.connect(self._pick_folder)
        row_dir.addWidget(self.dir_lbl)
        row_dir.addSpacing(8)
        row_dir.addWidget(self.dir_val, 1)
        row_dir.addWidget(self.browse_btn)
        def_l.addLayout(row_dir)

        self.cb_pl_folder = QCheckBox()
        self.cb_pl_folder.setChecked(settings.playlist_subfolder)
        self.cb_pl_folder.toggled.connect(self._emit_change)
        self.cb_pl_num = QCheckBox()
        self.cb_pl_num.setChecked(settings.number_playlist_tracks)
        self.cb_pl_num.toggled.connect(self._emit_change)
        self.cb_skip_dups = QCheckBox()
        self.cb_skip_dups.setChecked(settings.skip_duplicates)
        self.cb_skip_dups.toggled.connect(self._emit_change)
        def_l.addWidget(self.cb_pl_folder)
        def_l.addWidget(self.cb_pl_num)
        def_l.addWidget(self.cb_skip_dups)
        col.addWidget(def_card)

        # Metadata & Lyrics card
        meta_card, meta_l = self._make_card()
        self.meta_title = QLabel()
        self.meta_title.setObjectName("SectionTitle")
        meta_l.addWidget(self.meta_title)
        self.cb_thumb = QCheckBox()
        self.cb_thumb.setChecked(settings.embed_thumbnail)
        self.cb_thumb.toggled.connect(self._emit_change)
        self.cb_crop = QCheckBox()
        self.cb_crop.setChecked(settings.crop_thumbnail_square)
        self.cb_crop.toggled.connect(self._emit_change)
        self.cb_meta = QCheckBox()
        self.cb_meta.setChecked(settings.embed_metadata)
        self.cb_meta.toggled.connect(self._emit_change)
        self.cb_lyrics = QCheckBox()
        self.cb_lyrics.setChecked(settings.fetch_lyrics)
        self.cb_lyrics.toggled.connect(self._emit_change)
        self.cb_norm = QCheckBox()
        self.cb_norm.setChecked(settings.normalize_audio)
        self.cb_norm.toggled.connect(self._emit_change)
        self.cb_m3u8 = QCheckBox()
        self.cb_m3u8.setChecked(settings.export_m3u8)
        self.cb_m3u8.toggled.connect(self._emit_change)
        meta_l.addWidget(self.cb_thumb)
        meta_l.addWidget(self.cb_crop)
        meta_l.addWidget(self.cb_meta)
        meta_l.addWidget(self.cb_lyrics)
        meta_l.addWidget(self.cb_norm)
        meta_l.addWidget(self.cb_m3u8)
        col.addWidget(meta_card)

        # Advanced card (Template / Speed Limit / Proxy / Custom args)
        adv_card, adv_l = self._make_card()
        self.adv_title = QLabel()
        self.adv_title.setObjectName("SectionTitle")
        adv_l.addWidget(self.adv_title)

        self.tmpl_lbl = QLabel()
        self.tmpl_edit = QLineEdit(settings.filename_template)
        self.tmpl_edit.setPlaceholderText("{artist} - {title}")
        self.tmpl_edit.editingFinished.connect(self._emit_change)
        adv_l.addWidget(self.tmpl_lbl)
        adv_l.addWidget(self.tmpl_edit)

        self.speed_lbl = QLabel()
        self.speed_edit = QLineEdit(settings.speed_limit)
        self.speed_edit.setPlaceholderText("2M")
        self.speed_edit.editingFinished.connect(self._emit_change)
        adv_l.addWidget(self.speed_lbl)
        adv_l.addWidget(self.speed_edit)

        self.proxy_lbl = QLabel()
        self.proxy_edit = QLineEdit(settings.proxy_url)
        self.proxy_edit.setPlaceholderText("socks5://127.0.0.1:1080")
        self.proxy_edit.editingFinished.connect(self._emit_change)
        adv_l.addWidget(self.proxy_lbl)
        adv_l.addWidget(self.proxy_edit)

        self.args_lbl = QLabel()
        self.args_edit = QLineEdit(settings.custom_ytdlp_args)
        self.args_edit.setPlaceholderText("--geo-bypass")
        self.args_edit.editingFinished.connect(self._emit_change)
        adv_l.addWidget(self.args_lbl)
        adv_l.addWidget(self.args_edit)
        col.addWidget(adv_card)

        # Automation & Cookies card
        auto_card, auto_l = self._make_card()
        self.auto_title = QLabel()
        self.auto_title.setObjectName("SectionTitle")
        auto_l.addWidget(self.auto_title)
        self.cb_clip = QCheckBox()
        self.cb_clip.setChecked(settings.clipboard_watch)
        self.cb_clip.toggled.connect(self._emit_change)
        self.cb_tray = QCheckBox()
        self.cb_tray.setChecked(settings.close_to_tray)
        self.cb_tray.toggled.connect(self._emit_change)
        auto_l.addWidget(self.cb_clip)
        auto_l.addWidget(self.cb_tray)

        self.cookies_hdr = QLabel()
        self.cookies_hdr.setStyleSheet("font-weight: 700; margin-top: 6px;")
        auto_l.addWidget(self.cookies_hdr)

        row_cf = QHBoxLayout()
        self.cookies_file_lbl = QLabel()
        self.cookies_file_val = QLabel(settings.cookies_file or "—")
        self.cookies_file_val.setObjectName("MutedText")
        self.cookies_pick_btn = QPushButton()
        self.cookies_pick_btn.setObjectName("SecondaryBtn")
        self.cookies_pick_btn.clicked.connect(self._pick_cookies_file)
        self.cookies_clear_btn = QPushButton()
        self.cookies_clear_btn.setObjectName("SecondaryBtn")
        self.cookies_clear_btn.clicked.connect(self._clear_cookies_file)
        row_cf.addWidget(self.cookies_file_lbl)
        row_cf.addWidget(self.cookies_file_val, 1)
        row_cf.addWidget(self.cookies_pick_btn)
        row_cf.addWidget(self.cookies_clear_btn)
        auto_l.addLayout(row_cf)

        row_cb = QHBoxLayout()
        self.cookies_browser_lbl = QLabel()
        self.cookies_browser_combo = QComboBox()
        for label, val in (
            ("—", ""),
            ("Chrome", "chrome"),
            ("Edge", "edge"),
            ("Firefox", "firefox"),
            ("Brave", "brave"),
        ):
            self.cookies_browser_combo.addItem(label, val)
        cur_b = (settings.cookies_browser or "").lower()
        idx_b = max(0, [self.cookies_browser_combo.itemData(i) for i in range(self.cookies_browser_combo.count())].index(cur_b) if cur_b in ("", "chrome", "edge", "firefox", "brave") else 0)
        self.cookies_browser_combo.setCurrentIndex(idx_b)
        self.cookies_browser_combo.currentIndexChanged.connect(self._emit_change)
        row_cb.addWidget(self.cookies_browser_lbl)
        row_cb.addStretch(1)
        row_cb.addWidget(self.cookies_browser_combo)
        auto_l.addLayout(row_cb)
        col.addWidget(auto_card)

        # Backup card
        bak_card, bak_l = self._make_card()
        self.bak_title = QLabel()
        self.bak_title.setObjectName("SectionTitle")
        bak_l.addWidget(self.bak_title)
        bak_row = QHBoxLayout()
        self.export_btn = QPushButton()
        self.export_btn.setObjectName("SecondaryBtn")
        self.export_btn.clicked.connect(self.export_backup_clicked.emit)
        self.import_btn = QPushButton()
        self.import_btn.setObjectName("SecondaryBtn")
        self.import_btn.clicked.connect(self.import_backup_clicked.emit)
        bak_row.addWidget(self.export_btn)
        bak_row.addWidget(self.import_btn)
        bak_row.addStretch(1)
        bak_l.addLayout(bak_row)
        col.addWidget(bak_card)

        # Language & Theme card
        app_card, app_l = self._make_card()
        self.app_title = QLabel()
        self.app_title.setObjectName("SectionTitle")
        app_l.addWidget(self.app_title)

        row_lang = QHBoxLayout()
        self.lang_lbl = QLabel()
        self.lang_combo = QComboBox()
        for lang in AppLanguage:
            self.lang_combo.addItem(lang.display_name, lang)
        self.lang_combo.setCurrentIndex(list(AppLanguage).index(settings.language))
        self.lang_combo.currentIndexChanged.connect(self._emit_change)
        row_lang.addWidget(self.lang_lbl)
        row_lang.addStretch(1)
        row_lang.addWidget(self.lang_combo)
        app_l.addLayout(row_lang)

        row_theme = QHBoxLayout()
        self.theme_lbl = QLabel()
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("", ThemeMode.SYSTEM)
        self.theme_combo.addItem("", ThemeMode.LIGHT)
        self.theme_combo.addItem("", ThemeMode.DARK)
        self.theme_combo.setCurrentIndex(list(ThemeMode).index(settings.theme_mode))
        self.theme_combo.currentIndexChanged.connect(self._emit_change)
        row_theme.addWidget(self.theme_lbl)
        row_theme.addStretch(1)
        row_theme.addWidget(self.theme_combo)
        app_l.addLayout(row_theme)
        col.addWidget(app_card)

        # Engine & Updates card
        eng_card, eng_l = self._make_card()
        self.eng_title = QLabel()
        self.eng_title.setObjectName("SectionTitle")
        eng_l.addWidget(self.eng_title)
        self.ytdlp_lbl = QLabel(f"yt-dlp: {ytdlp_version}")
        self.ffmpeg_lbl = QLabel()
        self.deno_lbl = QLabel()
        self.update_btn = QPushButton()
        self.update_btn.setObjectName("PrimaryBtn")
        self.update_btn.clicked.connect(self.check_updates_clicked.emit)
        self.update_status_lbl = QLabel()
        self.update_status_lbl.setObjectName("MutedText")
        self.update_status_lbl.setVisible(False)
        eng_l.addWidget(self.ytdlp_lbl)
        eng_l.addWidget(self.ffmpeg_lbl)
        eng_l.addWidget(self.deno_lbl)
        eng_l.addWidget(self.update_btn)
        eng_l.addWidget(self.update_status_lbl)
        col.addWidget(eng_card)

        # About card
        about_card, about_l = self._make_card()
        self.ver_title = QLabel()
        self.ver_title.setObjectName("SectionTitle")
        self.about_desc = QLabel()
        self.about_desc.setObjectName("MutedText")
        self.about_desc.setWordWrap(True)
        about_l.addWidget(self.ver_title)
        about_l.addWidget(self.about_desc)
        col.addWidget(about_card)

        col.addStretch(1)
        scroll.setWidget(inner)
        root.addWidget(scroll, 1)

        self._building = False
        self.apply_strings(strings)

    def _make_card(self) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        return card, layout

    def apply_strings(self, strings: AppStrings) -> None:
        self._building = True
        self._strings = strings
        self.page_title.setText(strings.tab_settings)
        self.def_title.setText(strings.settings_defaults)
        self.fmt_lbl.setText(strings.audio_format)
        self.qual_lbl.setText(strings.audio_quality)
        self.dir_lbl.setText(strings.save_folder_label)
        self.browse_btn.setText(strings.browse_folder)
        self.conc_lbl.setText(strings.concurrent_downloads_label)
        for idx, n in enumerate(range(1, 6)):
            self.conc_combo.setItemText(idx, strings.concurrent_downloads_unit.format(n=n))
        self.cb_pl_folder.setText(strings.playlist_subfolder)
        self.cb_pl_num.setText(strings.number_playlist_tracks)
        self.cb_skip_dups.setText(strings.skip_duplicates)

        self.meta_title.setText(strings.settings_metadata)
        self.cb_thumb.setText(strings.embed_cover_art)
        self.cb_crop.setText(strings.crop_square)
        self.cb_meta.setText(strings.embed_metadata)
        self.cb_lyrics.setText(strings.fetch_lyrics)
        self.cb_norm.setText(strings.normalize_audio)
        self.cb_m3u8.setText(strings.export_m3u8)

        self.adv_title.setText(strings.settings_advanced)
        self.tmpl_lbl.setText(strings.filename_template_label)
        self.speed_lbl.setText(strings.speed_limit_label)
        self.proxy_lbl.setText(strings.proxy_label)
        self.args_lbl.setText(strings.custom_args_label)

        self.auto_title.setText(strings.settings_automation)
        self.cb_clip.setText(strings.clipboard_watch)
        self.cb_tray.setText(strings.close_to_tray)
        self.cookies_hdr.setText(strings.cookies_title)
        self.cookies_file_lbl.setText(strings.cookies_file_label)
        self.cookies_pick_btn.setText(strings.choose_file)
        self.cookies_clear_btn.setText(strings.clear_cookies)
        self.cookies_browser_lbl.setText(strings.cookies_browser_label)
        self.cookies_browser_combo.setItemText(0, strings.cookies_none)

        self.bak_title.setText(strings.settings_backup)
        self.export_btn.setText(strings.export_backup)
        self.import_btn.setText(strings.import_backup)

        self.app_title.setText(strings.settings_app)
        self.lang_lbl.setText(strings.language_label)
        self.theme_lbl.setText(strings.theme_mode_label)
        self.theme_combo.setItemText(0, strings.theme_auto)
        self.theme_combo.setItemText(1, strings.theme_light)
        self.theme_combo.setItemText(2, strings.theme_dark)

        self.eng_title.setText(strings.settings_engine)
        self.ffmpeg_lbl.setText(
            f"FFmpeg: {strings.ffmpeg_ready}" if self._ffmpeg_found else f"FFmpeg: {strings.ffmpeg_missing}"
        )
        self.deno_lbl.setText(
            f"JS Runtime: {strings.deno_ready}" if self._deno_found else f"JS Runtime: {strings.deno_missing}"
        )
        self.update_btn.setText(strings.check_updates)
        self.ver_title.setText(strings.version_label)
        self.about_desc.setText(strings.about_desc)

        self.qual_combo.setEnabled(self._settings.default_format.supports_bitrate)
        self.cb_crop.setEnabled(self._settings.embed_thumbnail)
        self._building = False

    def set_concurrency(self, value: int) -> None:
        clamped = max(1, min(5, int(value)))
        self._settings.max_concurrent_downloads = clamped
        self._building = True
        self.conc_combo.setCurrentIndex(clamped - 1)
        self._building = False

    def set_update_status(self, message: str, busy: bool = False) -> None:
        self.update_btn.setEnabled(not busy)
        self.update_btn.setText(self._strings.checking_updates if busy else self._strings.check_updates)
        self.update_status_lbl.setText(message)
        self.update_status_lbl.setVisible(bool(message))

    def _pick_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, self._strings.save_folder_label, self._settings.output_dir)
        if chosen:
            self._settings.output_dir = chosen
            self.dir_val.setText(chosen)
            self.settings_changed.emit(self._settings)

    def _pick_cookies_file(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, self._strings.cookies_file_label, "", "Cookies (*.txt);;All files (*.*)"
        )
        if chosen:
            self._settings.cookies_file = chosen
            self.cookies_file_val.setText(chosen)
            self.settings_changed.emit(self._settings)

    def _clear_cookies_file(self) -> None:
        self._settings.cookies_file = ""
        self.cookies_file_val.setText("—")
        self.settings_changed.emit(self._settings)

    def _emit_change(self) -> None:
        if self._building:
            return
        self._settings.default_format = AudioFormat(self.fmt_combo.currentData())
        self._settings.default_quality = AudioQuality(self.qual_combo.currentData())
        self._settings.max_concurrent_downloads = max(1, min(5, int(self.conc_combo.currentData())))
        self._settings.playlist_subfolder = self.cb_pl_folder.isChecked()
        self._settings.number_playlist_tracks = self.cb_pl_num.isChecked()
        self._settings.skip_duplicates = self.cb_skip_dups.isChecked()
        self._settings.embed_thumbnail = self.cb_thumb.isChecked()
        self._settings.crop_thumbnail_square = self.cb_crop.isChecked()
        self._settings.embed_metadata = self.cb_meta.isChecked()
        self._settings.fetch_lyrics = self.cb_lyrics.isChecked()
        self._settings.normalize_audio = self.cb_norm.isChecked()
        self._settings.export_m3u8 = self.cb_m3u8.isChecked()
        self._settings.filename_template = self.tmpl_edit.text().strip() or "{artist} - {title}"
        self._settings.speed_limit = self.speed_edit.text().strip()
        self._settings.proxy_url = self.proxy_edit.text().strip()
        self._settings.custom_ytdlp_args = self.args_edit.text().strip()
        self._settings.clipboard_watch = self.cb_clip.isChecked()
        self._settings.close_to_tray = self.cb_tray.isChecked()
        self._settings.cookies_browser = str(self.cookies_browser_combo.currentData() or "")
        self._settings.language = AppLanguage(self.lang_combo.currentData())
        self._settings.theme_mode = ThemeMode(self.theme_combo.currentData())
        self.qual_combo.setEnabled(self._settings.default_format.supports_bitrate)
        self.cb_crop.setEnabled(self._settings.embed_thumbnail)
        self.settings_changed.emit(self._settings)

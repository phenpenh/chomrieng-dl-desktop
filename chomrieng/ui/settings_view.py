from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import AppLanguage, AppSettings, AudioFormat, AudioQuality, ThemeMode
from ..strings import AppStrings


class SettingsView(QWidget):
    settings_changed = Signal(object)

    def __init__(
        self,
        settings: AppSettings,
        strings: AppStrings,
        ytdlp_version: str,
        ffmpeg_found: bool,
    ) -> None:
        super().__init__()
        self._settings = settings
        self._strings = strings
        self._ytdlp_version = ytdlp_version
        self._ffmpeg_found = ffmpeg_found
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

        # Defaults card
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

        col.addWidget(def_card)

        # Metadata card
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
        meta_l.addWidget(self.cb_thumb)
        meta_l.addWidget(self.cb_crop)
        meta_l.addWidget(self.cb_meta)
        col.addWidget(meta_card)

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

        # Engine info card
        eng_card, eng_l = self._make_card()
        self.eng_title = QLabel()
        self.eng_title.setObjectName("SectionTitle")
        eng_l.addWidget(self.eng_title)
        self.ytdlp_lbl = QLabel(f"yt-dlp: {ytdlp_version}")
        self.ffmpeg_lbl = QLabel()
        eng_l.addWidget(self.ytdlp_lbl)
        eng_l.addWidget(self.ffmpeg_lbl)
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
        self.meta_title.setText(strings.settings_metadata)
        self.cb_thumb.setText(strings.embed_cover_art)
        self.cb_crop.setText(strings.crop_square)
        self.cb_meta.setText(strings.embed_metadata)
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

    def _pick_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, self._strings.save_folder_label, self._settings.output_dir)
        if chosen:
            self._settings.output_dir = chosen
            self.dir_val.setText(chosen)
            self.settings_changed.emit(self._settings)

    def _emit_change(self) -> None:
        if self._building:
            return
        self._settings.default_format = AudioFormat(self.fmt_combo.currentData())
        self._settings.default_quality = AudioQuality(self.qual_combo.currentData())
        self._settings.max_concurrent_downloads = max(1, min(5, int(self.conc_combo.currentData())))
        self._settings.embed_thumbnail = self.cb_thumb.isChecked()
        self._settings.crop_thumbnail_square = self.cb_crop.isChecked()
        self._settings.embed_metadata = self.cb_meta.isChecked()
        self._settings.language = AppLanguage(self.lang_combo.currentData())
        self._settings.theme_mode = ThemeMode(self.theme_combo.currentData())
        self.qual_combo.setEnabled(self._settings.default_format.supports_bitrate)
        self.cb_crop.setEnabled(self._settings.embed_thumbnail)
        self.settings_changed.emit(self._settings)

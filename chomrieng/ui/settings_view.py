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

from ..models import (
    AppLanguage,
    AppSettings,
    AudioFormat,
    AudioQuality,
    MediaMode,
    PostAction,
    ThemeMode,
    VideoFormat,
    VideoQuality,
)
from ..strings import AppStrings


class SettingsView(QWidget):
    settings_changed = Signal(object)
    check_updates_clicked = Signal()
    export_backup_clicked = Signal()
    import_backup_clicked = Signal()
    copy_bridge_token_clicked = Signal()
    open_ext_folder_clicked = Signal()
    open_ext_wizard_clicked = Signal()
    update_ytdlp_clicked = Signal()
    live_recorder_clicked = Signal()
    update_adblock_clicked = Signal()
    open_site_rules_clicked = Signal()
    open_custom_rules_clicked = Signal()
    open_rss_watcher_clicked = Signal()
    export_diagnostics_clicked = Signal()
    scan_duplicates_clicked = Signal()
    export_enc_backup_clicked = Signal()
    import_enc_backup_clicked = Signal()
    open_shortcuts_clicked = Signal()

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

        row_mode = QHBoxLayout()
        self.mode_lbl = QLabel()
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("", MediaMode.VIDEO)
        self.mode_combo.addItem("", MediaMode.AUDIO)
        self.mode_combo.setCurrentIndex(0 if settings.default_media_mode == MediaMode.VIDEO else 1)
        self.mode_combo.currentIndexChanged.connect(self._emit_change)
        row_mode.addWidget(self.mode_lbl)
        row_mode.addStretch(1)
        row_mode.addWidget(self.mode_combo)
        def_l.addLayout(row_mode)

        row_vfmt = QHBoxLayout()
        self.vfmt_lbl = QLabel()
        self.vfmt_combo = QComboBox()
        for vf in VideoFormat:
            self.vfmt_combo.addItem(vf.label, vf)
        self.vfmt_combo.setCurrentIndex(list(VideoFormat).index(settings.default_video_format))
        self.vfmt_combo.currentIndexChanged.connect(self._emit_change)
        row_vfmt.addWidget(self.vfmt_lbl)
        row_vfmt.addStretch(1)
        row_vfmt.addWidget(self.vfmt_combo)
        def_l.addLayout(row_vfmt)

        row_vq = QHBoxLayout()
        self.vq_lbl = QLabel()
        self.vq_combo = QComboBox()
        for vq in VideoQuality:
            self.vq_combo.addItem(vq.label, vq)
        self.vq_combo.setCurrentIndex(list(VideoQuality).index(settings.default_video_quality))
        self.vq_combo.currentIndexChanged.connect(self._emit_change)
        row_vq.addWidget(self.vq_lbl)
        row_vq.addStretch(1)
        row_vq.addWidget(self.vq_combo)
        def_l.addLayout(row_vq)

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

        row_conns = QHBoxLayout()
        self.conns_lbl = QLabel()
        self.conns_combo = QComboBox()
        for n in (1, 2, 4, 6, 8):
            self.conns_combo.addItem(f"{n}x", n)
        cur_c = settings.direct_connections if settings.direct_connections in (1, 2, 4, 6, 8) else 4
        self.conns_combo.setCurrentIndex((1, 2, 4, 6, 8).index(cur_c))
        self.conns_combo.currentIndexChanged.connect(self._emit_change)
        row_conns.addWidget(self.conns_lbl)
        row_conns.addStretch(1)
        row_conns.addWidget(self.conns_combo)
        def_l.addLayout(row_conns)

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

        row_vdir = QHBoxLayout()
        self.vdir_lbl = QLabel()
        self.vdir_val = QLabel(settings.video_output_dir)
        self.vdir_val.setObjectName("MutedText")
        self.vbrowse_btn = QPushButton()
        self.vbrowse_btn.setObjectName("SecondaryBtn")
        self.vbrowse_btn.clicked.connect(self._pick_video_folder)
        row_vdir.addWidget(self.vdir_lbl)
        row_vdir.addSpacing(8)
        row_vdir.addWidget(self.vdir_val, 1)
        row_vdir.addWidget(self.vbrowse_btn)
        def_l.addLayout(row_vdir)

        row_ddir = QHBoxLayout()
        self.ddir_lbl = QLabel()
        self.ddir_val = QLabel(settings.downloads_output_dir)
        self.ddir_val.setObjectName("MutedText")
        self.dbrowse_btn = QPushButton()
        self.dbrowse_btn.setObjectName("SecondaryBtn")
        self.dbrowse_btn.clicked.connect(self._pick_downloads_folder)
        row_ddir.addWidget(self.ddir_lbl)
        row_ddir.addSpacing(8)
        row_ddir.addWidget(self.ddir_val, 1)
        row_ddir.addWidget(self.dbrowse_btn)
        def_l.addLayout(row_ddir)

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

        self.cb_site_sub = QCheckBox()
        self.cb_site_sub.setChecked(settings.site_subfolder_rules)
        self.cb_site_sub.toggled.connect(self._emit_change)
        self.cb_sponsor = QCheckBox()
        self.cb_sponsor.setChecked(settings.sponsorblock_enabled)
        self.cb_sponsor.toggled.connect(self._emit_change)
        self.cb_imp = QCheckBox()
        self.cb_imp.setChecked(settings.impersonate_enabled)
        self.cb_imp.toggled.connect(self._emit_change)
        self.cb_gdl = QCheckBox()
        self.cb_gdl.setChecked(settings.gallery_dl_fallback)
        self.cb_gdl.toggled.connect(self._emit_change)
        adv_l.addWidget(self.cb_site_sub)
        adv_l.addWidget(self.cb_sponsor)
        adv_l.addWidget(self.cb_imp)
        adv_l.addWidget(self.cb_gdl)

        row_ch = QHBoxLayout()
        self.channel_lbl = QLabel()
        self.channel_combo = QComboBox()
        self.channel_combo.addItem("Stable", "stable")
        self.channel_combo.addItem("Nightly (Latest site fixes)", "nightly")
        self.channel_combo.setCurrentIndex(1 if settings.ytdlp_channel == "nightly" else 0)
        self.channel_combo.currentIndexChanged.connect(self._emit_change)
        row_ch.addWidget(self.channel_lbl)
        row_ch.addStretch(1)
        row_ch.addWidget(self.channel_combo)
        adv_l.addLayout(row_ch)

        row_pl = QHBoxLayout()
        self.pl_max_lbl = QLabel()
        self.pl_max_edit = QLineEdit(str(settings.playlist_max_items or 0))
        self.pl_max_edit.setMaximumWidth(80)
        self.pl_max_edit.editingFinished.connect(self._emit_change)
        self.pl_date_lbl = QLabel()
        self.pl_date_edit = QLineEdit(settings.playlist_date_after)
        self.pl_date_edit.setPlaceholderText("2026-01-01")
        self.pl_date_edit.setMaximumWidth(120)
        self.pl_date_edit.editingFinished.connect(self._emit_change)
        row_pl.addWidget(self.pl_max_lbl)
        row_pl.addWidget(self.pl_max_edit)
        row_pl.addSpacing(10)
        row_pl.addWidget(self.pl_date_lbl)
        row_pl.addWidget(self.pl_date_edit)
        adv_l.addLayout(row_pl)

        self.live_rec_btn = QPushButton()
        self.live_rec_btn.setObjectName("SecondaryBtn")
        self.live_rec_btn.clicked.connect(self.live_recorder_clicked.emit)
        adv_l.addWidget(self.live_rec_btn)
        col.addWidget(adv_card)

        # Browser Extension Bridge card
        br_card, br_l = self._make_card()
        self.bridge_title = QLabel()
        self.bridge_title.setObjectName("SectionTitle")
        br_l.addWidget(self.bridge_title)
        self.cb_bridge = QCheckBox()
        self.cb_bridge.setChecked(settings.browser_bridge_enabled)
        self.cb_bridge.toggled.connect(self._emit_change)
        self.cb_bridge_ask = QCheckBox()
        self.cb_bridge_ask.setChecked(settings.bridge_ask_before_download)
        self.cb_bridge_ask.toggled.connect(self._emit_change)
        br_l.addWidget(self.cb_bridge)
        br_l.addWidget(self.cb_bridge_ask)
        br_row = QHBoxLayout()
        self.bridge_token_lbl = QLabel()
        self.bridge_token_val = QLineEdit(settings.bridge_token)
        self.bridge_token_val.setReadOnly(True)
        self.copy_tok_btn = QPushButton()
        self.copy_tok_btn.setObjectName("SecondaryBtn")
        self.copy_tok_btn.clicked.connect(self.copy_bridge_token_clicked.emit)
        self.open_ext_btn = QPushButton()
        self.open_ext_btn.setObjectName("SecondaryBtn")
        self.open_ext_btn.clicked.connect(self.open_ext_folder_clicked.emit)
        self.ext_wiz_btn = QPushButton()
        self.ext_wiz_btn.setObjectName("PrimaryBtn")
        self.ext_wiz_btn.clicked.connect(self.open_ext_wizard_clicked.emit)
        br_row.addWidget(self.bridge_token_lbl)
        br_row.addWidget(self.bridge_token_val, 1)
        br_row.addWidget(self.copy_tok_btn)
        br_row.addWidget(self.open_ext_btn)
        br_row.addWidget(self.ext_wiz_btn)
        br_l.addLayout(br_row)
        col.addWidget(br_card)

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

        row_sched = QHBoxLayout()
        self.sched_lbl = QLabel()
        self.sched_edit = QLineEdit(settings.schedule_time)
        self.sched_edit.setPlaceholderText("23:30")
        self.sched_edit.setMaximumWidth(120)
        self.sched_edit.editingFinished.connect(self._emit_change)
        row_sched.addWidget(self.sched_lbl)
        row_sched.addStretch(1)
        row_sched.addWidget(self.sched_edit)
        auto_l.addLayout(row_sched)

        row_post = QHBoxLayout()
        self.post_lbl = QLabel()
        self.post_combo = QComboBox()
        self.post_combo.addItem("", PostAction.NONE)
        self.post_combo.addItem("", PostAction.SLEEP)
        self.post_combo.addItem("", PostAction.SHUTDOWN)
        self.post_combo.setCurrentIndex(list(PostAction).index(settings.post_action))
        self.post_combo.currentIndexChanged.connect(self._emit_change)
        row_post.addWidget(self.post_lbl)
        row_post.addStretch(1)
        row_post.addWidget(self.post_combo)
        auto_l.addLayout(row_post)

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

        # Pro AdBlock & Site Rules card (v5.0.0)
        ab_card, ab_l = self._make_card()
        self.ab_title = QLabel()
        self.ab_title.setObjectName("SectionTitle")
        ab_l.addWidget(self.ab_title)
        self.cb_adblock = QCheckBox()
        self.cb_adblock.setChecked(settings.adblock_enabled)
        self.cb_adblock.toggled.connect(self._emit_change)
        self.cb_popup_shield = QCheckBox()
        self.cb_popup_shield.setChecked(settings.adblock_popup_shield)
        self.cb_popup_shield.toggled.connect(self._emit_change)
        ab_l.addWidget(self.cb_adblock)
        ab_l.addWidget(self.cb_popup_shield)
        ab_btns = QHBoxLayout()
        self.update_adblock_btn = QPushButton()
        self.update_adblock_btn.setObjectName("SecondaryBtn")
        self.update_adblock_btn.clicked.connect(self.update_adblock_clicked.emit)
        self.site_rules_btn = QPushButton()
        self.site_rules_btn.setObjectName("SecondaryBtn")
        self.site_rules_btn.clicked.connect(self.open_site_rules_clicked.emit)
        ab_btns.addWidget(self.update_adblock_btn)
        ab_btns.addWidget(self.site_rules_btn)
        ab_btns.addStretch(1)
        ab_l.addLayout(ab_btns)
        col.addWidget(ab_card)

        # v6.0.0 Auto-Update & Automation card
        au_card, au_l = self._make_card()
        self.au_title = QLabel()
        self.au_title.setObjectName("SectionTitle")
        au_l.addWidget(self.au_title)
        self.cb_auto_upd = QCheckBox()
        self.cb_auto_upd.setChecked(settings.auto_check_updates)
        self.cb_auto_upd.toggled.connect(self._emit_change)
        self.cb_auto_ytdlp = QCheckBox()
        self.cb_auto_ytdlp.setChecked(settings.auto_update_ytdlp)
        self.cb_auto_ytdlp.toggled.connect(self._emit_change)
        self.cb_auto_ab = QCheckBox()
        self.cb_auto_ab.setChecked(settings.auto_update_adblock)
        self.cb_auto_ab.toggled.connect(self._emit_change)
        self.cb_autostart = QCheckBox()
        self.cb_autostart.setChecked(settings.auto_start_windows)
        self.cb_autostart.toggled.connect(self._emit_change)
        au_l.addWidget(self.cb_auto_upd)
        au_l.addWidget(self.cb_auto_ytdlp)
        au_l.addWidget(self.cb_auto_ab)
        au_l.addWidget(self.cb_autostart)

        row_retry = QHBoxLayout()
        self.retry_lbl = QLabel()
        self.retry_combo = QComboBox()
        for n in range(0, 6):
            self.retry_combo.addItem(str(n), n)
        self.retry_combo.setCurrentIndex(max(0, min(5, int(settings.auto_retry_count))))
        self.retry_combo.currentIndexChanged.connect(self._emit_change)
        row_retry.addWidget(self.retry_lbl)
        row_retry.addStretch(1)
        row_retry.addWidget(self.retry_combo)
        au_l.addLayout(row_retry)

        au_btns = QHBoxLayout()
        self.custom_rules_btn = QPushButton()
        self.custom_rules_btn.setObjectName("SecondaryBtn")
        self.custom_rules_btn.clicked.connect(self.open_custom_rules_clicked.emit)
        self.rss_btn = QPushButton()
        self.rss_btn.setObjectName("SecondaryBtn")
        self.rss_btn.clicked.connect(self.open_rss_watcher_clicked.emit)
        self.diag_btn = QPushButton()
        self.diag_btn.setObjectName("SecondaryBtn")
        self.diag_btn.clicked.connect(self.export_diagnostics_clicked.emit)
        au_btns.addWidget(self.custom_rules_btn)
        au_btns.addWidget(self.rss_btn)
        au_btns.addWidget(self.diag_btn)
        au_btns.addStretch(1)
        au_l.addLayout(au_btns)

        # v7.0.0 Phase 14-16 controls
        self.cb_bg_upd = QCheckBox()
        self.cb_bg_upd.setChecked(settings.bg_download_updates)
        self.cb_bg_upd.toggled.connect(self._emit_change)
        au_l.addWidget(self.cb_bg_upd)

        self.cb_bw_sched = QCheckBox()
        self.cb_bw_sched.setChecked(settings.bandwidth_schedule_enabled)
        self.cb_bw_sched.toggled.connect(self._emit_change)
        au_l.addWidget(self.cb_bw_sched)

        row_bw = QHBoxLayout()
        self.bw_day_lbl = QLabel()
        self.bw_day_edit = QLineEdit(settings.bw_day_limit)
        self.bw_day_edit.setMaximumWidth(90)
        self.bw_day_edit.editingFinished.connect(self._emit_change)
        self.bw_start_edit = QLineEdit(settings.bw_day_start)
        self.bw_start_edit.setMaximumWidth(70)
        self.bw_start_edit.editingFinished.connect(self._emit_change)
        self.bw_end_edit = QLineEdit(settings.bw_day_end)
        self.bw_end_edit.setMaximumWidth(70)
        self.bw_end_edit.editingFinished.connect(self._emit_change)
        row_bw.addWidget(self.bw_day_lbl)
        row_bw.addWidget(self.bw_day_edit)
        row_bw.addWidget(QLabel("  "))
        row_bw.addWidget(self.bw_start_edit)
        row_bw.addWidget(QLabel("–"))
        row_bw.addWidget(self.bw_end_edit)
        row_bw.addStretch(1)
        au_l.addLayout(row_bw)

        row_fs = QHBoxLayout()
        self.fs_lbl = QLabel()
        self.fs_combo = QComboBox()
        scales = (0.9, 1.0, 1.1, 1.25)
        for sc in scales:
            self.fs_combo.addItem(f"{int(sc * 100)}%", sc)
        cur_sc = min(scales, key=lambda x: abs(x - float(settings.ui_font_scale or 1.0)))
        self.fs_combo.setCurrentIndex(scales.index(cur_sc))
        self.fs_combo.currentIndexChanged.connect(self._emit_change)
        row_fs.addWidget(self.fs_lbl)
        row_fs.addStretch(1)
        row_fs.addWidget(self.fs_combo)
        au_l.addLayout(row_fs)

        v7_btns = QHBoxLayout()
        self.scan_dups_btn = QPushButton()
        self.scan_dups_btn.setObjectName("SecondaryBtn")
        self.scan_dups_btn.clicked.connect(self.scan_duplicates_clicked.emit)
        self.enc_exp_btn = QPushButton()
        self.enc_exp_btn.setObjectName("SecondaryBtn")
        self.enc_exp_btn.clicked.connect(self.export_enc_backup_clicked.emit)
        self.enc_imp_btn = QPushButton()
        self.enc_imp_btn.setObjectName("SecondaryBtn")
        self.enc_imp_btn.clicked.connect(self.import_enc_backup_clicked.emit)
        self.shortcuts_btn = QPushButton()
        self.shortcuts_btn.setObjectName("SecondaryBtn")
        self.shortcuts_btn.clicked.connect(self.open_shortcuts_clicked.emit)
        v7_btns.addWidget(self.scan_dups_btn)
        v7_btns.addWidget(self.enc_exp_btn)
        v7_btns.addWidget(self.enc_imp_btn)
        v7_btns.addWidget(self.shortcuts_btn)
        v7_btns.addStretch(1)
        au_l.addLayout(v7_btns)
        col.addWidget(au_card)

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
        self.update_ytdlp_btn = QPushButton()
        self.update_ytdlp_btn.setObjectName("SecondaryBtn")
        self.update_ytdlp_btn.clicked.connect(self.update_ytdlp_clicked.emit)
        self.update_status_lbl = QLabel()
        self.update_status_lbl.setObjectName("MutedText")
        self.update_status_lbl.setVisible(False)
        eng_l.addWidget(self.ytdlp_lbl)
        eng_l.addWidget(self.ffmpeg_lbl)
        eng_l.addWidget(self.deno_lbl)
        eng_l.addWidget(self.update_btn)
        eng_l.addWidget(self.update_ytdlp_btn)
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
        self.mode_lbl.setText("Default Mode")
        self.mode_combo.setItemText(0, strings.mode_video)
        self.mode_combo.setItemText(1, strings.mode_audio)
        self.vfmt_lbl.setText(strings.video_format)
        self.vq_lbl.setText(strings.video_quality)
        self.fmt_lbl.setText(strings.audio_format)
        self.qual_lbl.setText(strings.audio_quality)
        self.conns_lbl.setText(strings.direct_connections_label)
        self.dir_lbl.setText(strings.save_folder_label)
        self.vdir_lbl.setText(strings.video_folder_label)
        self.ddir_lbl.setText(strings.downloads_folder_label)
        self.browse_btn.setText(strings.browse_folder)
        self.vbrowse_btn.setText(strings.browse_folder)
        self.dbrowse_btn.setText(strings.browse_folder)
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
        self.cb_site_sub.setText(strings.site_subfolder_label)
        self.cb_sponsor.setText(strings.sponsorblock_label)
        self.cb_imp.setText(strings.impersonate_label)
        self.cb_gdl.setText(strings.gallery_dl_label)
        self.channel_lbl.setText(strings.ytdlp_channel_label)
        self.pl_max_lbl.setText(strings.playlist_max_label)
        self.pl_date_lbl.setText(strings.playlist_date_label)
        self.live_rec_btn.setText(strings.live_rec_btn)
        self.bridge_title.setText(strings.bridge_title)
        self.cb_bridge.setText(strings.bridge_enable_label)
        self.cb_bridge_ask.setText(strings.bridge_ask_label)
        self.bridge_token_lbl.setText(strings.bridge_token_label)
        self.copy_tok_btn.setText(strings.copy_token_btn)
        self.open_ext_btn.setText(strings.open_ext_folder_btn)
        self.ext_wiz_btn.setText(strings.ext_wizard_btn)
        self.update_ytdlp_btn.setText(strings.update_ytdlp_btn)

        self.auto_title.setText(strings.settings_automation)
        self.cb_clip.setText(strings.clipboard_watch)
        self.cb_tray.setText(strings.close_to_tray)
        self.sched_lbl.setText(strings.schedule_label)
        self.post_lbl.setText(strings.post_action_label)
        self.post_combo.setItemText(0, strings.post_none)
        self.post_combo.setItemText(1, strings.post_sleep)
        self.post_combo.setItemText(2, strings.post_shutdown)
        self.cookies_hdr.setText(strings.cookies_title)
        self.cookies_file_lbl.setText(strings.cookies_file_label)
        self.cookies_pick_btn.setText(strings.choose_file)
        self.cookies_clear_btn.setText(strings.clear_cookies)
        self.cookies_browser_lbl.setText(strings.cookies_browser_label)
        self.cookies_browser_combo.setItemText(0, strings.cookies_none)

        self.ab_title.setText(strings.adblock_title)
        self.cb_adblock.setText(strings.adblock_enable)
        self.cb_popup_shield.setText(strings.adblock_popup_shield)
        self.update_adblock_btn.setText(strings.adblock_update_btn)
        self.site_rules_btn.setText(strings.site_rules_btn)

        self.au_title.setText(strings.auto_update_title)
        self.cb_auto_upd.setText(strings.auto_check_updates_label)
        self.cb_auto_ytdlp.setText(strings.auto_update_ytdlp_label)
        self.cb_auto_ab.setText(strings.auto_update_adblock_label)
        self.cb_autostart.setText(strings.auto_start_label)
        self.retry_lbl.setText(strings.auto_retry_label)
        self.custom_rules_btn.setText(strings.adblock_custom_rules_btn)
        self.rss_btn.setText(strings.rss_watcher_btn)
        self.diag_btn.setText(strings.diagnostics_btn)
        self.cb_bg_upd.setText(strings.bg_download_updates_label)
        self.cb_bw_sched.setText(strings.bw_sched_label)
        self.bw_day_lbl.setText(strings.bw_day_limit_label)
        self.fs_lbl.setText(strings.font_scale_label)
        self.scan_dups_btn.setText(strings.scan_dups_btn)
        self.enc_exp_btn.setText(strings.enc_backup_export_btn)
        self.enc_imp_btn.setText(strings.enc_backup_import_btn)
        self.shortcuts_btn.setText(strings.shortcuts_btn)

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

    def _pick_video_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, self._strings.video_folder_label, self._settings.video_output_dir)
        if chosen:
            self._settings.video_output_dir = chosen
            self.vdir_val.setText(chosen)
            self.settings_changed.emit(self._settings)

    def _pick_downloads_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, self._strings.downloads_folder_label, self._settings.downloads_output_dir)
        if chosen:
            self._settings.downloads_output_dir = chosen
            self.ddir_val.setText(chosen)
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
        self._settings.default_media_mode = MediaMode(self.mode_combo.currentData())
        self._settings.default_video_format = VideoFormat(self.vfmt_combo.currentData())
        self._settings.default_video_quality = VideoQuality(self.vq_combo.currentData())
        self._settings.default_format = AudioFormat(self.fmt_combo.currentData())
        self._settings.default_quality = AudioQuality(self.qual_combo.currentData())
        self._settings.max_concurrent_downloads = max(1, min(5, int(self.conc_combo.currentData())))
        self._settings.direct_connections = max(1, min(8, int(self.conns_combo.currentData())))
        self._settings.schedule_time = self.sched_edit.text().strip()
        self._settings.post_action = PostAction(self.post_combo.currentData())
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
        self._settings.site_subfolder_rules = self.cb_site_sub.isChecked()
        self._settings.sponsorblock_enabled = self.cb_sponsor.isChecked()
        self._settings.impersonate_enabled = self.cb_imp.isChecked()
        self._settings.gallery_dl_fallback = self.cb_gdl.isChecked()
        self._settings.ytdlp_channel = str(self.channel_combo.currentData() or "stable")
        self._settings.browser_bridge_enabled = self.cb_bridge.isChecked()
        self._settings.bridge_ask_before_download = self.cb_bridge_ask.isChecked()
        try:
            self._settings.playlist_max_items = max(0, int(self.pl_max_edit.text().strip() or 0))
        except Exception:
            self._settings.playlist_max_items = 0
        self._settings.playlist_date_after = self.pl_date_edit.text().strip()
        self._settings.clipboard_watch = self.cb_clip.isChecked()
        self._settings.close_to_tray = self.cb_tray.isChecked()
        self._settings.adblock_enabled = self.cb_adblock.isChecked()
        self._settings.adblock_popup_shield = self.cb_popup_shield.isChecked()
        self._settings.auto_check_updates = self.cb_auto_upd.isChecked()
        self._settings.auto_update_ytdlp = self.cb_auto_ytdlp.isChecked()
        self._settings.auto_update_adblock = self.cb_auto_ab.isChecked()
        self._settings.auto_start_windows = self.cb_autostart.isChecked()
        self._settings.auto_retry_count = max(0, min(5, int(self.retry_combo.currentData())))
        self._settings.bg_download_updates = self.cb_bg_upd.isChecked()
        self._settings.bandwidth_schedule_enabled = self.cb_bw_sched.isChecked()
        self._settings.bw_day_limit = self.bw_day_edit.text().strip() or "2M"
        self._settings.bw_day_start = self.bw_start_edit.text().strip() or "08:00"
        self._settings.bw_day_end = self.bw_end_edit.text().strip() or "23:00"
        self._settings.ui_font_scale = float(self.fs_combo.currentData() or 1.0)
        self._settings.cookies_browser = str(self.cookies_browser_combo.currentData() or "")
        self._settings.language = AppLanguage(self.lang_combo.currentData())
        self._settings.theme_mode = ThemeMode(self.theme_combo.currentData())
        self.qual_combo.setEnabled(self._settings.default_format.supports_bitrate)
        self.cb_crop.setEnabled(self._settings.embed_thumbnail)
        self.settings_changed.emit(self._settings)

    def set_bridge_token(self, token: str) -> None:
        self._settings.bridge_token = token
        self.bridge_token_val.setText(token)

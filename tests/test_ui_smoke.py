import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from chomrieng.models import (
    AppLanguage,
    AudioFormat,
    AudioQuality,
    PlaylistInfo,
    ThemeMode,
    TrackItem,
)
from chomrieng.strings import get_strings
from chomrieng.ui.main_window import MainWindow
from chomrieng.ui.widgets import FormatDialog, PlaylistDialog


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication(sys.argv)
    yield app


def test_format_dialog_all_formats_and_qualities(qt_app):
    win = MainWindow()
    track = TrackItem(
        id="j8PAl1NZfK4",
        title="LAOR-ល្អ",
        artist="Neang Davin - Topic",
        url="https://music.youtube.com/watch?v=j8PAl1NZfK4",
    )
    dlg = FormatDialog(win, track, win.settings, get_strings(AppLanguage.KHMER), win.image_cache)
    for idx in range(dlg.format_combo.count()):
        dlg.format_combo.setCurrentIndex(idx)
        fmt, qual, embed_t, crop_sq, embed_m = dlg.selected_options()
        assert isinstance(fmt, AudioFormat)
        assert isinstance(qual, AudioQuality)
        assert isinstance(embed_t, bool)
        assert isinstance(crop_sq, bool)
        assert isinstance(embed_m, bool)
    dlg.close()
    win.close()


def test_playlist_dialog_selection_and_toggle(qt_app):
    win = MainWindow()
    track = TrackItem(
        id="j8PAl1NZfK4",
        title="LAOR-ល្អ",
        artist="Neang Davin - Topic",
        url="https://music.youtube.com/watch?v=j8PAl1NZfK4",
    )
    info = PlaylistInfo(
        id="PL123",
        title="Khmer Mix",
        author="Tester",
        url="https://music.youtube.com/playlist?list=PL123",
        tracks=[track],
    )
    dlg = PlaylistDialog(win, info, win.settings, get_strings(AppLanguage.KHMER), win.image_cache)
    for idx in range(dlg.format_combo.count()):
        dlg.format_combo.setCurrentIndex(idx)
        tracks, fmt, qual = dlg.selected()
        assert len(tracks) == 1
        assert isinstance(fmt, AudioFormat)
        assert isinstance(qual, AudioQuality)
    dlg.close()
    win.close()


def test_settings_view_all_dropdowns(qt_app):
    win = MainWindow()
    sv = win.settings_view
    for idx in range(sv.fmt_combo.count()):
        sv.fmt_combo.setCurrentIndex(idx)
        assert isinstance(win.settings.default_format, AudioFormat)
    for idx in range(sv.qual_combo.count()):
        sv.qual_combo.setCurrentIndex(idx)
        assert isinstance(win.settings.default_quality, AudioQuality)
    for idx in range(sv.lang_combo.count()):
        sv.lang_combo.setCurrentIndex(idx)
        assert isinstance(win.settings.language, AppLanguage)
    for idx in range(sv.theme_combo.count()):
        sv.theme_combo.setCurrentIndex(idx)
        assert isinstance(win.settings.theme_mode, ThemeMode)
    for idx in range(sv.conc_combo.count()):
        sv.conc_combo.setCurrentIndex(idx)
        assert win.settings.max_concurrent_downloads == idx + 1
        assert win.queue_view.conc_combo.currentIndex() == idx
    win.queue_view.conc_combo.setCurrentIndex(4)  # 5 at a time
    assert win.settings.max_concurrent_downloads == 5
    assert sv.conc_combo.currentIndex() == 4
    win.close()

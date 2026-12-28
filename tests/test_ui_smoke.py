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
    RepeatMode,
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


def test_format_dialog_metadata_editor_and_options(qt_app):
    win = MainWindow()
    track = TrackItem(
        id="j8PAl1NZfK4",
        title="LAOR-ល្អ (Official MV)",
        artist="Neang Davin - Topic",
        url="https://music.youtube.com/watch?v=j8PAl1NZfK4",
    )
    dlg = FormatDialog(win, track, win.settings, get_strings(AppLanguage.KHMER), win.image_cache)
    dlg.title_edit.setText("LAOR-ល្អ")
    dlg.artist_edit.setText("Neang Davin")
    dlg.album_edit.setText("Singles")
    dlg.cb_lyrics.setChecked(True)
    for idx in range(dlg.format_combo.count()):
        dlg.format_combo.setCurrentIndex(idx)
        fmt, qual, embed_t, crop_sq, embed_m, lrc, title, artist, album = dlg.selected_options()
        assert isinstance(fmt, AudioFormat)
        assert isinstance(qual, AudioQuality)
        assert isinstance(embed_t, bool)
        assert isinstance(crop_sq, bool)
        assert isinstance(embed_m, bool)
        assert lrc is True
        assert title == "LAOR-ល្អ"
        assert artist == "Neang Davin"
        assert album == "Singles"
    dlg.close()
    win.close()


def test_playlist_dialog_duplicate_skip(qt_app):
    win = MainWindow()
    t1 = TrackItem(id="dup1", title="Existing", artist="A", url="https://youtu.be/dup1")
    t2 = TrackItem(id="new2", title="Fresh", artist="B", url="https://youtu.be/new2")
    info = PlaylistInfo(
        id="PL123",
        title="Khmer Mix",
        author="Tester",
        url="https://music.youtube.com/playlist?list=PL123",
        tracks=[t1, t2],
    )
    win.settings.skip_duplicates = True
    dlg = PlaylistDialog(
        win, info, win.settings, get_strings(AppLanguage.KHMER), win.image_cache, existing_ids={"dup1"}
    )
    chosen, fmt, qual = dlg.selected()
    assert [t.id for t, _ in chosen] == ["new2"]
    assert chosen[0][1] == 2
    assert isinstance(fmt, AudioFormat)
    assert isinstance(qual, AudioQuality)
    dlg.close()
    win.close()


def test_settings_and_player_controls(qt_app):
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
    win.queue_view.conc_combo.setCurrentIndex(4)
    assert win.settings.max_concurrent_downloads == 5
    sv.cookies_browser_combo.setCurrentIndex(1)
    assert win.settings.cookies_browser == "chrome"

    win._toggle_shuffle()
    assert win._shuffle is True
    win._cycle_repeat()
    assert win._repeat_mode == RepeatMode.ALL
    win._cycle_repeat()
    assert win._repeat_mode == RepeatMode.ONE
    win.close()

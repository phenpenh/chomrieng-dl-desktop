from __future__ import annotations

import re
import time
from dataclasses import dataclass
from urllib.parse import quote_plus, urlparse

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..adblock import AdBlockEngine
from ..site_rules import DEFAULT_DESKTOP_UA, DEFAULT_MOBILE_UA
from ..strings import AppStrings

try:
    from PySide6.QtWebEngineCore import (
        QWebEnginePage,
        QWebEngineProfile,
        QWebEngineScript,
        QWebEngineSettings,
        QWebEngineUrlRequestInfo,
        QWebEngineUrlRequestInterceptor,
    )
    from PySide6.QtWebEngineWidgets import QWebEngineView

    WEBENGINE_AVAILABLE = True
except Exception:
    WEBENGINE_AVAILABLE = False

_SNIFF_EXTS = (".mp4", ".m3u8", ".mpd", ".webm", ".mkv", ".mov", ".mp3", ".m4a")
_SKIP_AD_EXTS = (".gif", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".woff", ".woff2", ".css")

DEFAULT_BOOKMARKS: list[dict[str, str]] = [
    {"title": "YouTube", "url": "https://www.youtube.com"},
    {"title": "Facebook", "url": "https://www.facebook.com"},
    {"title": "TikTok", "url": "https://www.tiktok.com"},
    {"title": "Vimeo", "url": "https://vimeo.com"},
    {"title": "Dailymotion", "url": "https://www.dailymotion.com"},
    {"title": "Bilibili", "url": "https://www.bilibili.com"},
]

_MAIN_WORLD_SNIFFER_JS = r"""
(function() {
  if (window.__khunBrowserHooked) return;
  window.__khunBrowserHooked = true;
  const mediaRe = /\.(m3u8|mpd|mp4|webm|mkv|mov|mp3|m4a)(\?|#|$)|\/(hls|dash|manifest)\//i;
  const seen = new Set();
  function report(rawUrl, source) {
    try {
      if (!rawUrl || typeof rawUrl !== 'string') return;
      if (rawUrl.startsWith('blob:') || rawUrl.startsWith('data:')) return;
      const abs = new URL(rawUrl, location.href).href;
      if (!mediaRe.test(abs) || seen.has(abs)) return;
      seen.add(abs);
      if (seen.size > 200) seen.clear();
      console.info('__KHUN_MEDIA__' + JSON.stringify({url: abs, source: source, title: document.title || ''}));
    } catch (_) {}
  }
  const origFetch = window.fetch;
  if (origFetch) {
    window.fetch = function(input) {
      try {
        const u = typeof input === 'string' ? input : (input && input.url);
        report(u, 'fetch');
      } catch (_) {}
      return origFetch.apply(this, arguments);
    };
  }
  const origOpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function(method, url) {
    try { report(String(url), 'xhr'); } catch (_) {}
    return origOpen.apply(this, arguments);
  };
  function scanVideos() {
    document.querySelectorAll('video, source, audio').forEach(el => {
      const s = el.currentSrc || el.src;
      if (s) report(s, 'dom');
    });
    document.querySelectorAll('iframe').forEach(f => {
      const src = f.src || f.getAttribute('data-src') || '';
      if (src && /vimeo|dailymotion|youtube|jwplayer|plyr|dplayer|embed|player|stream/i.test(src)) {
        report(src, 'embed');
      }
    });
    try {
      if (window.jwplayer) {
        const inst = window.jwplayer();
        const item = inst && inst.getPlaylistItem && inst.getPlaylistItem();
        if (item && item.file) report(item.file, 'jwplayer');
        if (item && Array.isArray(item.sources)) {
          item.sources.forEach(s => s && s.file && report(s.file, 'jwplayer'));
        }
      }
    } catch (_) {}
  }
  document.addEventListener('play', scanVideos, true);
  setInterval(scanVideos, 3500);
})();
"""


def is_sniffable_media_url(url: str) -> bool:
    raw = (url or "").strip()
    if not raw or raw.startswith(("blob:", "data:", "about:", "chrome:")):
        return False
    clean = raw.lower().split("?", 1)[0].split("#", 1)[0]
    if clean.endswith(_SKIP_AD_EXTS):
        return False
    if clean.endswith(_SNIFF_EXTS):
        return True
    return "/hls/" in clean or "playlist.m3u8" in clean or "/dash/" in clean or "manifest.mpd" in clean


def classify_media_type(url: str) -> str:
    low = (url or "").lower()
    if ".m3u8" in low or "/hls/" in low:
        return "HLS M3U8"
    if ".mpd" in low or "/dash/" in low:
        return "DASH MPD"
    if ".mp3" in low:
        return "MP3 Audio"
    if ".m4a" in low:
        return "M4A Audio"
    if ".webm" in low:
        return "WEBM Video"
    if ".mkv" in low:
        return "MKV Video"
    return "MP4 Video"


def normalize_browser_input(text: str) -> str:
    raw = (text or "").strip()
    if not raw:
        return "https://www.youtube.com"
    if raw.startswith(("http://", "https://", "about:")):
        return raw
    if " " not in raw and ("." in raw or raw.startswith("localhost")):
        return "https://" + raw
    return "https://www.google.com/search?q=" + quote_plus(raw)


@dataclass
class SniffedBrowserMedia:
    url: str
    title: str
    media_type: str
    page_url: str
    headers: dict[str, str]
    detected_at: float = 0.0


if WEBENGINE_AVAILABLE:
    class _KhunUrlInterceptor(QWebEngineUrlRequestInterceptor):
        def __init__(self, browser: BrowserView) -> None:
            super().__init__(browser)
            self._browser = browser

        def interceptRequest(self, info: QWebEngineUrlRequestInfo) -> None:  # noqa: N802
            req_url = info.requestUrl().toString()
            first_party = info.firstPartyUrl().toString()
            res_type = str(info.resourceType())

            # AdBlock & Tracker interception
            if self._browser.adblock.should_block(req_url, page_url=first_party, resource_type=res_type):
                info.block(True)
                self._browser.ad_blocked_tick.emit()
                return

            # Media stream sniffing
            if is_sniffable_media_url(req_url):
                headers: dict[str, str] = {}
                if first_party and first_party.startswith(("http://", "https://")):
                    headers["Referer"] = first_party
                    parsed = urlparse(first_party)
                    if parsed.scheme and parsed.netloc:
                        headers["Origin"] = f"{parsed.scheme}://{parsed.netloc}"
                self._browser.media_detected_signal.emit(req_url, first_party, "network", headers)

    class _KhunWebPage(QWebEnginePage):
        def __init__(self, profile: QWebEngineProfile, browser: BrowserView, parent: QWidget | None = None) -> None:
            super().__init__(profile, parent)
            self._browser = browser

        def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID) -> None:  # noqa: N802
            if isinstance(message, str) and message.startswith("__KHUN_MEDIA__"):
                try:
                    import json

                    payload = json.loads(message[len("__KHUN_MEDIA__"):])
                    url = str(payload.get("url") or "").strip()
                    title = str(payload.get("title") or "").strip()
                    source = str(payload.get("source") or "js")
                    page_url = self.url().toString()
                    if url:
                        headers: dict[str, str] = {}
                        if page_url.startswith(("http://", "https://")):
                            headers["Referer"] = page_url
                            p = urlparse(page_url)
                            if p.scheme and p.netloc:
                                headers["Origin"] = f"{p.scheme}://{p.netloc}"
                        self._browser.media_detected_signal.emit(url, page_url or title, source, headers)
                except Exception:
                    pass

        def createWindow(self, win_type):  # noqa: N802
            # Popup Shield: block unwanted popup ad tabs automatically
            if self._browser.adblock.enabled and self._browser.adblock.popup_shield:
                self._browser.popup_blocked_signal.emit()
                return None
            return self._browser.add_new_tab("about:blank").page()


class BrowserHistoryDialog(QDialog):
    def __init__(self, parent: QWidget, history: list[dict[str, str]], s: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(s.browser_history_title)
        self.resize(600, 440)
        self.selected_url = ""
        self.cleared = False

        layout = QVBoxLayout(self)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(s.search_placeholder)
        self.search_input.textChanged.connect(self._filter)
        layout.addWidget(self.search_input)

        self.list_widget = QListWidget()
        self._all_items = list(history)
        self._filter("")
        self.list_widget.itemDoubleClicked.connect(self._pick)
        layout.addWidget(self.list_widget, 1)

        row = QHBoxLayout()
        clear_btn = QPushButton(s.browser_clear_history)
        clear_btn.setObjectName("SecondaryBtn")
        clear_btn.clicked.connect(self._clear)
        open_btn = QPushButton(s.browser_open_url)
        open_btn.setObjectName("PrimaryBtn")
        open_btn.clicked.connect(lambda: self._pick(self.list_widget.currentItem()))
        close_btn = QPushButton(s.close)
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(self.reject)
        row.addWidget(clear_btn)
        row.addStretch(1)
        row.addWidget(close_btn)
        row.addWidget(open_btn)
        layout.addLayout(row)

    def _filter(self, q: str) -> None:
        needle = (q or "").lower().strip()
        self.list_widget.clear()
        for entry in self._all_items:
            title = entry.get("title") or entry.get("url") or ""
            url = entry.get("url") or ""
            if not needle or needle in title.lower() or needle in url.lower():
                item = QListWidgetItem(f"{title}\n{url}")
                item.setData(Qt.ItemDataRole.UserRole, url)
                self.list_widget.addItem(item)

    def _pick(self, item: QListWidgetItem | None) -> None:
        if item is None:
            return
        self.selected_url = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if self.selected_url:
            self.accept()

    def _clear(self) -> None:
        self.cleared = True
        self._all_items = []
        self.list_widget.clear()


class DetectedMediaDialog(QDialog):
    def __init__(self, parent: QWidget, items: list[SniffedBrowserMedia], s: AppStrings) -> None:
        super().__init__(parent)
        self.setWindowTitle(s.browser_detected_title)
        self.resize(660, 420)
        self.chosen: SniffedBrowserMedia | None = None

        layout = QVBoxLayout(self)
        hint = QLabel(s.browser_detected_hint)
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.list_widget = QListWidget()
        for media in items:
            label = f"[{media.media_type}]  {media.title or 'Video'}\n{media.url}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, media)
            self.list_widget.addItem(item)
        if items:
            self.list_widget.setCurrentRow(0)
        self.list_widget.itemDoubleClicked.connect(self._accept_selected)
        layout.addWidget(self.list_widget, 1)

        row = QHBoxLayout()
        close_btn = QPushButton(s.close)
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(self.reject)
        dl_btn = QPushButton(s.download_now)
        dl_btn.setObjectName("PrimaryBtn")
        dl_btn.clicked.connect(self._accept_selected)
        row.addStretch(1)
        row.addWidget(close_btn)
        row.addWidget(dl_btn)
        layout.addLayout(row)

    def _accept_selected(self) -> None:
        cur = self.list_widget.currentItem()
        if cur is not None:
            self.chosen = cur.data(Qt.ItemDataRole.UserRole)
            self.accept()


class BrowserView(QWidget):
    """Built-in Chromium Video Browser with AdBlock, Popup Shield, Multi-Tab & Media Sniffer."""

    media_download_requested = Signal(str, str, dict)  # url, title, headers
    bookmarks_changed = Signal(list)
    history_changed = Signal(list)
    adblock_state_changed = Signal(bool, list)  # enabled, whitelist
    update_filters_requested = Signal()
    custom_rules_requested = Signal()

    # Internal thread-safe bridge signals from QWebEngineUrlRequestInterceptor
    ad_blocked_tick = Signal()
    popup_blocked_signal = Signal()
    media_detected_signal = Signal(str, str, str, dict)

    def __init__(
        self,
        adblock: AdBlockEngine,
        s: AppStrings,
        bookmarks: list[dict[str, str]] | None = None,
        history: list[dict[str, str]] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.adblock = adblock
        self._s = s
        self._bookmarks: list[dict[str, str]] = list(bookmarks) if bookmarks else list(DEFAULT_BOOKMARKS)
        self._history: list[dict[str, str]] = list(history) if history else []
        self._detected: list[SniffedBrowserMedia] = []
        self._detected_urls: set[str] = set()
        self._cookie_map: dict[str, dict[str, str]] = {}
        self._desktop_ua = True
        self._incognito = False
        self._popup_blocked_count = 0

        self.ad_blocked_tick.connect(self._refresh_shield_badge)
        self.popup_blocked_signal.connect(self._on_popup_blocked)
        self.media_detected_signal.connect(self._on_media_detected)

        self._profile = None
        self._interceptor = None

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 10)
        root.setSpacing(8)

        if not WEBENGINE_AVAILABLE:
            warn = QLabel(s.browser_unavailable)
            warn.setWordWrap(True)
            warn.setAlignment(Qt.AlignmentFlag.AlignCenter)
            root.addWidget(warn, 1)
            self.tabs = None
            return

        # Persistent & incognito profile setup
        self._profile = QWebEngineProfile("KHUNBrowser", self)
        self._profile.setHttpUserAgent(DEFAULT_DESKTOP_UA)
        self._incognito_profile = QWebEngineProfile(self)
        self._incognito_profile.setHttpUserAgent(DEFAULT_DESKTOP_UA)

        self._interceptor = _KhunUrlInterceptor(self)
        self._profile.setUrlRequestInterceptor(self._interceptor)
        self._incognito_profile.setUrlRequestInterceptor(self._interceptor)

        # Inject MAIN-world fetch/XHR media sniffer before blob: wrapping
        sniffer_script = QWebEngineScript()
        sniffer_script.setName("khun_media_sniffer")
        sniffer_script.setSourceCode(_MAIN_WORLD_SNIFFER_JS)
        sniffer_script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        sniffer_script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        sniffer_script.setRunsOnSubFrames(True)
        self._profile.scripts().insert(sniffer_script)
        self._incognito_profile.scripts().insert(sniffer_script)

        # Mirror cookies so downloads from authenticated sites inherit session cookies
        self._profile.cookieStore().cookieAdded.connect(self._on_cookie_added)
        self._incognito_profile.cookieStore().cookieAdded.connect(self._on_cookie_added)

        # Top toolbar
        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.btn_back = QPushButton("◀")
        self.btn_fwd = QPushButton("▶")
        self.btn_reload = QPushButton("⟳")
        for b in (self.btn_back, self.btn_fwd, self.btn_reload):
            b.setObjectName("SecondaryBtn")
            b.setFixedWidth(36)
        self.btn_back.clicked.connect(lambda: self._cur_view() and self._cur_view().back())
        self.btn_fwd.clicked.connect(lambda: self._cur_view() and self._cur_view().forward())
        self.btn_reload.clicked.connect(lambda: self._cur_view() and self._cur_view().reload())

        self.address_bar = QLineEdit()
        self.address_bar.setPlaceholderText(s.browser_address_placeholder)
        self.address_bar.returnPressed.connect(self._navigate_from_bar)

        self.btn_star = QPushButton("☆")
        self.btn_star.setObjectName("SecondaryBtn")
        self.btn_star.setFixedWidth(36)
        self.btn_star.setToolTip(s.browser_bookmark_toggle)
        self.btn_star.clicked.connect(self._toggle_bookmark)

        self.btn_ua = QPushButton("PC")
        self.btn_ua.setObjectName("SecondaryBtn")
        self.btn_ua.setFixedWidth(48)
        self.btn_ua.setToolTip(s.browser_ua_toggle)
        self.btn_ua.clicked.connect(self._toggle_ua)

        self.btn_incognito = QPushButton("🕵")
        self.btn_incognito.setObjectName("SecondaryBtn")
        self.btn_incognito.setCheckable(True)
        self.btn_incognito.setFixedWidth(36)
        self.btn_incognito.setToolTip(s.browser_incognito)
        self.btn_incognito.toggled.connect(self._toggle_incognito)

        self.btn_shield = QPushButton("🛡 0")
        self.btn_shield.setObjectName("SecondaryBtn")
        self.btn_shield.clicked.connect(self._show_shield_menu)

        self.btn_history = QPushButton("🕘")
        self.btn_history.setObjectName("SecondaryBtn")
        self.btn_history.setFixedWidth(36)
        self.btn_history.setToolTip(s.browser_history_title)
        self.btn_history.clicked.connect(self._open_history)

        self.btn_new_tab = QPushButton("＋")
        self.btn_new_tab.setObjectName("PrimaryBtn")
        self.btn_new_tab.setFixedWidth(38)
        self.btn_new_tab.clicked.connect(lambda: self.add_new_tab("https://www.youtube.com"))

        bar.addWidget(self.btn_back)
        bar.addWidget(self.btn_fwd)
        bar.addWidget(self.btn_reload)
        bar.addWidget(self.address_bar, 1)
        bar.addWidget(self.btn_star)
        bar.addWidget(self.btn_ua)
        bar.addWidget(self.btn_incognito)
        bar.addWidget(self.btn_shield)
        bar.addWidget(self.btn_history)
        bar.addWidget(self.btn_new_tab)
        root.addLayout(bar)

        # Bookmarks / Speed Dial bar
        self.bookmark_row = QHBoxLayout()
        self.bookmark_row.setSpacing(6)
        root.addLayout(self.bookmark_row)
        self._rebuild_bookmarks_bar()

        self.progress = QProgressBar()
        self.progress.setMaximumHeight(3)
        self.progress.setTextVisible(False)
        self.progress.setVisible(False)
        root.addWidget(self.progress)

        # Multi-tab Chromium view
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        root.addWidget(self.tabs, 1)

        # Bottom media download bar
        media_bar = QHBoxLayout()
        self.media_status_lbl = QLabel(s.browser_no_media)
        self.btn_dl_page = QPushButton(s.browser_download_page)
        self.btn_dl_page.setObjectName("SecondaryBtn")
        self.btn_dl_page.clicked.connect(self._download_current_page)
        self.btn_detected = QPushButton(f"⬇ {s.browser_detected_btn.format(count=0)}")
        self.btn_detected.setObjectName("PrimaryBtn")
        self.btn_detected.clicked.connect(self._open_detected_dialog)
        self.btn_clear_media = QPushButton(s.browser_clear_media)
        self.btn_clear_media.setObjectName("SecondaryBtn")
        self.btn_clear_media.clicked.connect(self._clear_detected)
        media_bar.addWidget(self.media_status_lbl, 1)
        media_bar.addWidget(self.btn_clear_media)
        media_bar.addWidget(self.btn_dl_page)
        media_bar.addWidget(self.btn_detected)
        root.addLayout(media_bar)

        self.add_new_tab("https://www.youtube.com")
        self._refresh_shield_badge()

    def apply_strings(self, s: AppStrings) -> None:
        self._s = s
        if not WEBENGINE_AVAILABLE:
            return
        self.address_bar.setPlaceholderText(s.browser_address_placeholder)
        self.btn_star.setToolTip(s.browser_bookmark_toggle)
        self.btn_ua.setToolTip(s.browser_ua_toggle)
        self.btn_incognito.setToolTip(s.browser_incognito)
        self.btn_history.setToolTip(s.browser_history_title)
        self.btn_dl_page.setText(s.browser_download_page)
        self.btn_clear_media.setText(s.browser_clear_media)
        self.btn_detected.setText(f"⬇ {s.browser_detected_btn.format(count=len(self._detected))}")
        if not self._detected:
            self.media_status_lbl.setText(s.browser_no_media)

    def _on_cookie_added(self, cookie) -> None:
        try:
            domain = bytes(cookie.domain()).decode("utf-8", "ignore").lower().lstrip(".")
            name = bytes(cookie.name()).decode("utf-8", "ignore")
            value = bytes(cookie.value()).decode("utf-8", "ignore")
            if domain and name:
                self._cookie_map.setdefault(domain, {})[name] = value
        except Exception:
            pass

    def get_cookie_header(self, url: str) -> str:
        try:
            host = (urlparse(url).hostname or "").lower().lstrip(".")
        except Exception:
            return ""
        if not host:
            return ""
        pairs: dict[str, str] = {}
        parts = host.split(".")
        for i in range(len(parts) - 1):
            dom = ".".join(parts[i:])
            pairs.update(self._cookie_map.get(dom, {}))
        return "; ".join(f"{k}={v}" for k, v in pairs.items())

    def _active_profile(self):
        return self._incognito_profile if self._incognito else self._profile

    def add_new_tab(self, url: str = "https://www.youtube.com"):
        if not WEBENGINE_AVAILABLE or self.tabs is None:
            return None
        view = QWebEngineView(self.tabs)
        page = _KhunWebPage(self._active_profile(), self, view)
        view.setPage(page)

        st = view.settings()
        st.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        st.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True)
        st.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
        st.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)

        view.urlChanged.connect(lambda qurl, v=view: self._on_url_changed(v, qurl))
        view.titleChanged.connect(lambda title, v=view: self._on_title_changed(v, title))
        view.loadProgress.connect(lambda p, v=view: self._on_progress(v, p))
        view.loadFinished.connect(lambda ok, v=view: self._on_load_finished(v, ok))

        idx = self.tabs.addTab(view, self._s.browser_new_tab)
        self.tabs.setCurrentIndex(idx)
        view.setUrl(QUrl(normalize_browser_input(url)))
        return view

    def _close_tab(self, index: int) -> None:
        if self.tabs is None:
            return
        if self.tabs.count() <= 1:
            v = self._cur_view()
            if v:
                v.setUrl(QUrl("https://www.youtube.com"))
            return
        w = self.tabs.widget(index)
        self.tabs.removeTab(index)
        if w is not None:
            w.deleteLater()

    def _cur_view(self):
        if not WEBENGINE_AVAILABLE or self.tabs is None:
            return None
        return self.tabs.currentWidget()

    def _on_tab_changed(self, _index: int) -> None:
        v = self._cur_view()
        if v is not None:
            self.address_bar.setText(v.url().toString())
            self._update_star_button(v.url().toString())
            self._refresh_shield_badge()

    def _on_url_changed(self, view, qurl: QUrl) -> None:
        url = qurl.toString()
        if view is self._cur_view():
            self.address_bar.setText(url)
            self._update_star_button(url)
            self._refresh_shield_badge()

    def _on_title_changed(self, view, title: str) -> None:
        if self.tabs is None:
            return
        idx = self.tabs.indexOf(view)
        if idx >= 0:
            short = (title or "Tab")[:22]
            self.tabs.setTabText(idx, short)

    def _on_progress(self, view, pct: int) -> None:
        if view is self._cur_view():
            self.progress.setVisible(0 < pct < 100)
            self.progress.setValue(pct)

    def _on_load_finished(self, view, _ok: bool) -> None:
        url = view.url().toString()
        if url.startswith(("http://", "https://")):
            # Inject AdBlock cosmetic CSS hiding
            css = self.adblock.get_cosmetic_css(url)
            if css:
                escaped = css.replace("\\", "\\\\").replace("`", "\\`")
                js = (
                    "(function(){let st=document.getElementById('__khun_adblock_css');"
                    "if(!st){st=document.createElement('style');st.id='__khun_adblock_css';"
                    "document.head&&document.head.appendChild(st);}st.textContent=`" + escaped + "`;})();"
                )
                view.page().runJavaScript(js)
            # Save history if not incognito
            if not self._incognito:
                title = view.title() or url
                self._history = [h for h in self._history if h.get("url") != url]
                self._history.insert(0, {"title": title[:80], "url": url})
                self._history = self._history[:200]
                self.history_changed.emit(list(self._history))

    def _navigate_from_bar(self) -> None:
        v = self._cur_view()
        if v is None:
            return
        target = normalize_browser_input(self.address_bar.text())
        v.setUrl(QUrl(target))

    def _rebuild_bookmarks_bar(self) -> None:
        while self.bookmark_row.count():
            item = self.bookmark_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for bm in self._bookmarks[:8]:
            btn = QPushButton(bm.get("title") or "Site")
            btn.setObjectName("SecondaryBtn")
            url = bm.get("url") or ""
            btn.clicked.connect(lambda _=False, u=url: self._open_bookmark(u))
            self.bookmark_row.addWidget(btn)
        self.bookmark_row.addStretch(1)

    def _open_bookmark(self, url: str) -> None:
        v = self._cur_view()
        if v is not None and url:
            v.setUrl(QUrl(url))

    def _update_star_button(self, url: str) -> None:
        is_saved = any(bm.get("url") == url for bm in self._bookmarks)
        self.btn_star.setText("★" if is_saved else "☆")

    def _toggle_bookmark(self) -> None:
        v = self._cur_view()
        if v is None:
            return
        url = v.url().toString()
        if not url.startswith(("http://", "https://")):
            return
        existing = [bm for bm in self._bookmarks if bm.get("url") == url]
        if existing:
            self._bookmarks = [bm for bm in self._bookmarks if bm.get("url") != url]
        else:
            host = (urlparse(url).hostname or "Site").removeprefix("www.")
            self._bookmarks.insert(0, {"title": (v.title() or host)[:18], "url": url})
        self._update_star_button(url)
        self._rebuild_bookmarks_bar()
        self.bookmarks_changed.emit(list(self._bookmarks))

    def _toggle_ua(self) -> None:
        self._desktop_ua = not self._desktop_ua
        ua = DEFAULT_DESKTOP_UA if self._desktop_ua else DEFAULT_MOBILE_UA
        self.btn_ua.setText("PC" if self._desktop_ua else "Mob")
        if self._profile:
            self._profile.setHttpUserAgent(ua)
        if self._incognito_profile:
            self._incognito_profile.setHttpUserAgent(ua)
        v = self._cur_view()
        if v:
            v.reload()

    def _toggle_incognito(self, enabled: bool) -> None:
        self._incognito = enabled
        if not enabled and self._incognito_profile:
            self._incognito_profile.cookieStore().deleteAllCookies()

    def _refresh_shield_badge(self) -> None:
        if not WEBENGINE_AVAILABLE:
            return
        v = self._cur_view()
        cur_url = v.url().toString() if v else ""
        if not self.adblock.enabled:
            self.btn_shield.setText("🛡 OFF")
        elif self.adblock.is_paused():
            mins = max(1, (self.adblock.pause_remaining_sec() + 59) // 60)
            self.btn_shield.setText(f"🛡 {mins}m")
        elif cur_url and self.adblock.is_whitelisted(cur_url):
            self.btn_shield.setText("🛡 WL")
        else:
            cnt = self.adblock.blocked_count(cur_url)
            self.btn_shield.setText(f"🛡 {cnt}")

    def _on_popup_blocked(self) -> None:
        self._popup_blocked_count += 1
        self._refresh_shield_badge()

    def _show_shield_menu(self) -> None:
        v = self._cur_view()
        cur_url = v.url().toString() if v else ""
        menu = QMenu(self)
        stats = self.adblock.stats()
        info_act = menu.addAction(
            f"{self._s.adblock_rules_count.format(domains=stats.total_domains, css=stats.total_cosmetic)} "
            f"(popups: {self._popup_blocked_count})"
        )
        info_act.setEnabled(False)
        menu.addSeparator()

        toggle_act = menu.addAction(
            self._s.adblock_disable if self.adblock.enabled else self._s.adblock_enable
        )
        toggle_act.triggered.connect(self._toggle_adblock_global)

        if self.adblock.is_paused():
            pause_act = menu.addAction(self._s.adblock_resume)
            pause_act.triggered.connect(self._resume_adblock)
        else:
            pause_act = menu.addAction(self._s.adblock_pause_5m)
            pause_act.triggered.connect(self._pause_adblock_5m)

        if cur_url.startswith(("http://", "https://")):
            is_wl = self.adblock.is_whitelisted(cur_url)
            wl_act = menu.addAction(
                self._s.adblock_whitelist_remove if is_wl else self._s.adblock_whitelist_add
            )
            wl_act.triggered.connect(lambda: self._toggle_site_whitelist(cur_url))

        custom_act = menu.addAction(self._s.adblock_custom_rules_btn)
        custom_act.triggered.connect(lambda: self.custom_rules_requested.emit())

        upd_act = menu.addAction(self._s.adblock_update_btn)
        upd_act.triggered.connect(lambda: self.update_filters_requested.emit())
        menu.exec(self.btn_shield.mapToGlobal(self.btn_shield.rect().bottomLeft()))

    def _pause_adblock_5m(self) -> None:
        self.adblock.pause_for_seconds(300.0)
        self._refresh_shield_badge()
        v = self._cur_view()
        if v:
            v.reload()

    def _resume_adblock(self) -> None:
        self.adblock.resume()
        self._refresh_shield_badge()
        v = self._cur_view()
        if v:
            v.reload()

    def _toggle_adblock_global(self) -> None:
        self.adblock.enabled = not self.adblock.enabled
        self._refresh_shield_badge()
        self.adblock_state_changed.emit(self.adblock.enabled, sorted(self.adblock.whitelist))
        v = self._cur_view()
        if v:
            v.reload()

    def _toggle_site_whitelist(self, url: str) -> None:
        self.adblock.toggle_whitelist(url)
        self._refresh_shield_badge()
        self.adblock_state_changed.emit(self.adblock.enabled, sorted(self.adblock.whitelist))
        v = self._cur_view()
        if v:
            v.reload()

    def _open_history(self) -> None:
        dlg = BrowserHistoryDialog(self, self._history, self._s)
        if dlg.exec():
            if dlg.selected_url:
                v = self._cur_view()
                if v:
                    v.setUrl(QUrl(dlg.selected_url))
        if dlg.cleared:
            self._history = []
            self.history_changed.emit([])

    def _on_media_detected(self, url: str, page_url: str, _source: str, headers: dict) -> None:
        clean = (url or "").strip()
        if not clean or clean in self._detected_urls:
            return
        # Deduplicate noisy segment URLs (keep manifests/videos)
        if re.search(r"seg[-_]?\d+\.ts(\?|$)|chunk[-_]?\d+\.m4s(\?|$)", clean, re.IGNORECASE):
            return
        self._detected_urls.add(clean)
        full_headers = dict(headers or {})
        ua = DEFAULT_DESKTOP_UA if self._desktop_ua else DEFAULT_MOBILE_UA
        full_headers.setdefault("User-Agent", ua)
        ck = self.get_cookie_header(clean) or self.get_cookie_header(page_url)
        if ck:
            full_headers["Cookie"] = ck
        v = self._cur_view()
        title = v.title() if v else ""
        media = SniffedBrowserMedia(
            url=clean,
            title=title,
            media_type=classify_media_type(clean),
            page_url=page_url,
            headers=full_headers,
            detected_at=time.time(),
        )
        self._detected.insert(0, media)
        self._detected = self._detected[:60]
        self.btn_detected.setText(f"⬇ {self._s.browser_detected_btn.format(count=len(self._detected))}")
        self.media_status_lbl.setText(f"[{media.media_type}] {clean[:85]}")

    def _clear_detected(self) -> None:
        self._detected.clear()
        self._detected_urls.clear()
        self.btn_detected.setText(f"⬇ {self._s.browser_detected_btn.format(count=0)}")
        self.media_status_lbl.setText(self._s.browser_no_media)

    def _open_detected_dialog(self) -> None:
        if not self._detected:
            QMessageBox.information(self, self._s.browser_detected_title, self._s.browser_no_media)
            return
        dlg = DetectedMediaDialog(self, self._detected, self._s)
        if dlg.exec() and dlg.chosen is not None:
            m = dlg.chosen
            self.media_download_requested.emit(m.url, m.title, m.headers)

    def _download_current_page(self) -> None:
        v = self._cur_view()
        if v is None:
            return
        url = v.url().toString()
        if not url.startswith(("http://", "https://")):
            return
        headers = {
            "User-Agent": DEFAULT_DESKTOP_UA if self._desktop_ua else DEFAULT_MOBILE_UA,
            "Referer": url,
        }
        ck = self.get_cookie_header(url)
        if ck:
            headers["Cookie"] = ck
        self.media_download_requested.emit(url, v.title() or "", headers)

    def cleanup(self) -> None:
        if not WEBENGINE_AVAILABLE or self.tabs is None:
            return
        try:
            import shiboken6
        except Exception:
            shiboken6 = None

        while self.tabs.count() > 0:
            w = self.tabs.widget(0)
            self.tabs.removeTab(0)
            if w is not None:
                try:
                    page = w.page()
                    w.setPage(None)
                    if page is not None:
                        if shiboken6 is not None and shiboken6.isValid(page):
                            shiboken6.delete(page)
                        else:
                            page.deleteLater()
                except Exception:
                    pass
                try:
                    if shiboken6 is not None and shiboken6.isValid(w):
                        shiboken6.delete(w)
                    else:
                        w.deleteLater()
                except Exception:
                    pass
        for attr in ("_incognito_profile", "_profile"):
            prof = getattr(self, attr, None)
            if prof is not None:
                try:
                    prof.setUrlRequestInterceptor(None)
                    if shiboken6 is not None and shiboken6.isValid(prof):
                        shiboken6.delete(prof)
                    else:
                        prof.deleteLater()
                except Exception:
                    pass
                setattr(self, attr, None)

    def open_url_in_browser(self, url: str) -> None:
        if not WEBENGINE_AVAILABLE:
            return
        clean = normalize_browser_input(url)
        v = self._cur_view()
        if v is not None:
            v.setUrl(QUrl(clean))
        else:
            self.add_new_tab(clean)

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import requests

from .storage import app_data_dir

# Curated built-in ad, tracker, popunder, and video pre-roll domains
BUILTIN_AD_DOMAINS: tuple[str, ...] = (
    # Google / DoubleClick
    "doubleclick.net",
    "googlesyndication.com",
    "googleadservices.com",
    "googletagservices.com",
    "googletagmanager.com",
    "google-analytics.com",
    "pagead2.googlesyndication.com",
    "adservice.google.com",
    "imasdk.googleapis.com",
    "2mdn.net",
    # Major Ad Networks & Exchanges
    "adnxs.com",
    "adsrvr.org",
    "advertising.com",
    "adform.net",
    "admob.com",
    "adroll.com",
    "adtechus.com",
    "amazon-adsystem.com",
    "criteo.com",
    "criteo.net",
    "media.net",
    "moatads.com",
    "outbrain.com",
    "pubmatic.com",
    "quantserve.com",
    "rubiconproject.com",
    "scorecardresearch.com",
    "smartadserver.com",
    "taboola.com",
    "teads.tv",
    "tribalfusion.com",
    "turn.com",
    "yieldmo.com",
    "zemanta.com",
    "mgid.com",
    "revcontent.com",
    "openx.net",
    "casalemedia.com",
    "indexww.com",
    "bidswitch.net",
    "sharethrough.com",
    "triplelift.com",
    "33across.com",
    "contextweb.com",
    "sovrn.com",
    "lijit.com",
    "onetag-sys.com",
    # Popups / Popunders / Redirect / Streaming-site Ads
    "popads.net",
    "popcash.net",
    "propellerads.com",
    "propellerclick.com",
    "adsterra.com",
    "highperformanceformat.com",
    "effectivegatecpm.com",
    "profitableratecpm.com",
    "exoclick.com",
    "exosrv.com",
    "syndication.exoclick.com",
    "juicyads.com",
    "trafficjunky.net",
    "trafficjunky.com",
    "trafficfactory.biz",
    "trafficstars.com",
    "adspyglass.com",
    "tsyndicate.com",
    "realsrv.com",
    "pemsrv.com",
    "clickadu.com",
    "hilltopads.net",
    "hilltopads.com",
    "adcash.com",
    "acscdn.com",
    "onclickalgo.com",
    "onclickmax.com",
    "onclckmn.com",
    "dolohen.com",
    "pushame.com",
    "pushwelcome.com",
    "monetag.com",
    "alwingulla.com",
    "a-ads.com",
    "coinzilla.com",
    "bmksd.com",
    "bet365affiliates.com",
    "ero-advertising.com",
    "plugrush.com",
    "adxpansion.com",
    "adreactor.com",
    "adskeeper.com",
    "adtrue.com",
    "admaven.com",
    "richpush.co",
    "richads.com",
    "evadav.com",
    "galaksion.com",
    "yllix.com",
    "kadam.net",
    "zeropark.com",
    "shorte.st",
    "adf.ly",
    "ouo.press",
    # Video Pre-roll / VAST / Tracking
    "vidoomy.com",
    "spotxchange.com",
    "springserve.com",
    "connatix.com",
    "primis.tech",
    "aniview.com",
    "brid.tv",
    "fwmrm.net",
    "innovid.com",
    "jwpltx.com",
    "serving-sys.com",
    "zedo.com",
    "brightroll.com",
    # Analytics / Telemetry Trackers
    "hotjar.com",
    "mixpanel.com",
    "amplitude.com",
    "branch.io",
    "adjust.com",
    "appsflyer.com",
    "clarity.ms",
    "fullstory.com",
    "mouseflow.com",
    "crazyegg.com",
    "histats.com",
    "statcounter.com",
    "yandex.ru",
    "mc.yandex.ru",
    "pixel.facebook.com",
    "analytics.tiktok.com",
    "ads.tiktok.com",
    "ads-twitter.com",
    "static.ads-twitter.com",
    "ads.reddit.com",
    "ads.linkedin.com",
)

BUILTIN_PATH_PATTERNS: tuple[str, ...] = (
    "/pagead/",
    "/adsid/",
    "/adserver/",
    "/adservice/",
    "/popunder",
    "/popup.js",
    "/vast.xml",
    "/vast?",
    "/vpaid",
    "/preroll",
    "/doubleclick",
    "/googlesyndication",
    "/banner_ad",
    "/native_ad",
    "/ads/vast",
    "/api/ads",
    "/track/impression",
    "/telemetry/ad",
)

BUILTIN_COSMETIC_SELECTORS: tuple[str, ...] = (
    ".adsbygoogle",
    "ins.adsbygoogle",
    "[id^='div-gpt-ad']",
    "[id^='google_ads_iframe']",
    "iframe[src*='doubleclick.net']",
    "iframe[src*='googlesyndication']",
    "iframe[src*='exoclick']",
    "iframe[src*='popads']",
    "iframe[src*='adsterra']",
    ".ad-banner",
    ".ad-container",
    ".ad-wrapper",
    ".ads-box",
    ".advertisement",
    ".popup-overlay",
    ".floating-ad",
    ".sticky-ad",
    ".video-ads",
    ".ytp-ad-module",
    ".ytp-ad-overlay-container",
    ".ytp-ad-player-overlay",
    "#player-ads",
    "ytd-ad-slot-renderer",
    "ytd-display-ad-renderer",
    "ytd-promoted-sparkles-web-renderer",
    "ytd-banner-promo-renderer",
    "[data-ad-slot]",
    "[data-ad-client]",
)

# Public EasyList-compatible filter list sources (lightweight & fast)
DEFAULT_FILTER_LIST_URLS: tuple[str, ...] = (
    "https://pgl.yoyo.org/adservers/serverlist.php?hostformat=adblockplus&showintro=0&mimetype=plaintext",
    "https://raw.githubusercontent.com/uBlockOrigin/uAssets/master/filters/quick-fixes.txt",
)

_HOST_RE = re.compile(r"^[a-z0-9.-]+$")


def _extract_host(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw
    try:
        host = (urlparse(raw).hostname or "").lower().strip(".")
    except Exception:
        return ""
    if host.startswith("www."):
        host = host[4:]
    return host


def _domain_matches(host: str, rule_domain: str) -> bool:
    if not host or not rule_domain:
        return False
    return host == rule_domain or host.endswith("." + rule_domain)


def adblock_cache_path() -> Path:
    return app_data_dir() / "adblock_filters.txt"


@dataclass
class FilterStats:
    total_domains: int = 0
    total_path_rules: int = 0
    total_exceptions: int = 0
    total_cosmetic: int = 0
    last_updated: str = ""
    source: str = "built-in"


@dataclass
class AdBlockEngine:
    enabled: bool = True
    popup_shield: bool = True
    whitelist: set[str] = field(default_factory=set)
    _blocked_domains: set[str] = field(default_factory=set, init=False, repr=False)
    _exception_domains: set[str] = field(default_factory=set, init=False, repr=False)
    _path_rules: list[str] = field(default_factory=list, init=False, repr=False)
    _exception_paths: list[str] = field(default_factory=list, init=False, repr=False)
    _cosmetic_global: list[str] = field(default_factory=list, init=False, repr=False)
    _cosmetic_by_domain: dict[str, list[str]] = field(default_factory=dict, init=False, repr=False)
    _blocked_count: int = field(default=0, init=False, repr=False)
    _blocked_by_page: dict[str, int] = field(default_factory=dict, init=False, repr=False)
    _lock: threading.RLock = field(default_factory=threading.RLock, init=False, repr=False)
    _last_updated: str = field(default="", init=False, repr=False)
    _loaded_cache: bool = field(default=False, init=False, repr=False)
    _paused_until: float = field(default=0.0, init=False, repr=False)
    _custom_rules: str = field(default="", init=False, repr=False)

    def __post_init__(self) -> None:
        self.reset_to_builtin()
        self.load_cache()

    def pause_for_seconds(self, seconds: float = 300.0) -> None:
        with self._lock:
            self._paused_until = time.time() + max(0.0, float(seconds))

    def resume(self) -> None:
        with self._lock:
            self._paused_until = 0.0

    def is_paused(self) -> bool:
        with self._lock:
            return self._paused_until > time.time()

    def pause_remaining_sec(self) -> int:
        with self._lock:
            return max(0, int(self._paused_until - time.time()))

    def set_custom_rules(self, rules_text: str) -> int:
        with self._lock:
            self._custom_rules = (rules_text or "").strip()
        self.reset_to_builtin()
        self.load_cache()
        return self.parse_filter_text(self._custom_rules) if self._custom_rules else 0

    def reset_to_builtin(self) -> None:
        with self._lock:
            self._blocked_domains = {d.lower().strip(".") for d in BUILTIN_AD_DOMAINS}
            self._exception_domains = set()
            self._path_rules = [p.lower() for p in BUILTIN_PATH_PATTERNS]
            self._exception_paths = []
            self._cosmetic_global = list(BUILTIN_COSMETIC_SELECTORS)
            self._cosmetic_by_domain = {}
            self._loaded_cache = False

    def set_whitelist(self, domains: list[str] | set[str]) -> None:
        with self._lock:
            self.whitelist = {_extract_host(d) or d.lower().strip(".") for d in domains if d and d.strip()}

    def is_whitelisted(self, page_url: str) -> bool:
        host = _extract_host(page_url)
        if not host:
            return False
        with self._lock:
            return any(_domain_matches(host, w) for w in self.whitelist)

    def toggle_whitelist(self, page_url: str) -> bool:
        """Toggle whitelist for the given page host. Returns True if now whitelisted."""
        host = _extract_host(page_url)
        if not host:
            return False
        with self._lock:
            existing = [w for w in self.whitelist if _domain_matches(host, w)]
            if existing:
                for w in existing:
                    self.whitelist.discard(w)
                return False
            self.whitelist.add(host)
            return True

    def parse_filter_text(self, text: str) -> int:
        """Parse EasyList / ABP filter lines and merge into engine. Returns added rule count."""
        added = 0
        with self._lock:
            for raw_line in text.splitlines():
                line = raw_line.strip()
                if not line or line.startswith("!") or line.startswith("["):
                    continue

                # Cosmetic hiding rules: ##.selector or domain.com##.selector
                if "##" in line and not line.startswith("#@#"):
                    domains_part, selector = line.split("##", 1)
                    selector = selector.strip()
                    if not selector or len(selector) > 180:
                        continue
                    if not domains_part:
                        if selector not in self._cosmetic_global and len(self._cosmetic_global) < 350:
                            self._cosmetic_global.append(selector)
                            added += 1
                    else:
                        for dom in domains_part.split(","):
                            d = dom.strip().lower().lstrip("~")
                            if d and not dom.strip().startswith("~") and _HOST_RE.match(d):
                                bucket = self._cosmetic_by_domain.setdefault(d, [])
                                if selector not in bucket and len(bucket) < 120:
                                    bucket.append(selector)
                                    added += 1
                    continue

                if "#@#" in line or "#?#" in line or "$popup" in line.lower():
                    # Ignore complex extended selectors here (popup shield handled natively)
                    continue

                # Exception rules: @@||example.com^
                is_exception = False
                if line.startswith("@@"):
                    is_exception = True
                    line = line[2:]

                # Strip options ($script,third-party,...)
                if "$" in line:
                    line = line.split("$", 1)[0].strip()
                if not line:
                    continue

                # Domain anchor rules: ||example.com^
                if line.startswith("||"):
                    dom_part = line[2:].split("^", 1)[0].split("/", 1)[0].lower().strip(".")
                    dom_part = dom_part.lstrip("*.")
                    if dom_part and "." in dom_part and _HOST_RE.match(dom_part):
                        # Only treat pure domain rules as domain entries
                        rest = line[2:].lstrip("*.")
                        if rest in (dom_part, dom_part + "^", dom_part + "/"):
                            if is_exception:
                                self._exception_domains.add(dom_part)
                            else:
                                self._blocked_domains.add(dom_part)
                            added += 1
                            continue

                # Simple substring / path rule (skip regex /.../ to stay fast & safe)
                if not line.startswith("/") or not line.endswith("/"):
                    cleaned = line.lstrip("|").rstrip("^|").lower()
                    if 5 <= len(cleaned) <= 80 and "*" not in cleaned:
                        if is_exception:
                            if cleaned not in self._exception_paths and len(self._exception_paths) < 500:
                                self._exception_paths.append(cleaned)
                                added += 1
                        else:
                            if cleaned not in self._path_rules and len(self._path_rules) < 1200:
                                self._path_rules.append(cleaned)
                                added += 1
        return added

    def load_cache(self, path: Path | None = None) -> bool:
        target = path or adblock_cache_path()
        if not target.is_file():
            return False
        try:
            text = target.read_text(encoding="utf-8", errors="ignore")
            count = self.parse_filter_text(text)
            with self._lock:
                self._loaded_cache = count > 0
                mtime = target.stat().st_mtime
                self._last_updated = time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime))
            return count > 0
        except Exception:
            return False

    def update_filter_lists(
        self,
        urls: tuple[str, ...] | list[str] = DEFAULT_FILTER_LIST_URLS,
        timeout: int = 12,
        cache_path: Path | None = None,
    ) -> tuple[int, str]:
        """Download public EasyList/ABP filter lists and persist to offline cache."""
        chunks: list[str] = []
        errors: list[str] = []
        headers = {"User-Agent": "Mozilla/5.0 (compatible; KHUN-Download-Manager/5.0)"}
        for url in urls:
            try:
                resp = requests.get(url, headers=headers, timeout=timeout)
                if resp.status_code == 200 and resp.text:
                    chunks.append(f"! Source: {url}\n" + resp.text)
                else:
                    errors.append(f"{url} -> HTTP {resp.status_code}")
            except Exception as exc:
                errors.append(f"{url} -> {exc}")

        if not chunks:
            return 0, "; ".join(errors) or "No filter lists downloaded"

        combined = "\n".join(chunks)
        target = cache_path or adblock_cache_path()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(combined, encoding="utf-8")
        except Exception:
            pass

        self.reset_to_builtin()
        added = self.parse_filter_text(combined)
        with self._lock:
            self._loaded_cache = True
            self._last_updated = time.strftime("%Y-%m-%d %H:%M")
        return added, "; ".join(errors)

    def should_block(self, url: str, page_url: str = "", resource_type: str = "") -> bool:
        if not self.enabled or self.is_paused():
            return False
        raw = (url or "").strip()
        if not raw or raw.startswith(("data:", "blob:", "about:", "chrome:", "file:")):
            return False
        if page_url and self.is_whitelisted(page_url):
            return False

        # Never block main document navigation to known video platforms
        lower = raw.lower()
        req_host = _extract_host(raw)
        if not req_host:
            return False

        # Never block media segment/manifest requests unless hosted on explicit ad network
        is_media_ext = any(ext in lower.split("?", 1)[0] for ext in (".mp4", ".webm", ".mkv", ".m3u8", ".mpd"))

        with self._lock:
            # 1. Check exception domains / paths first
            if any(_domain_matches(req_host, d) for d in self._exception_domains):
                return False
            if any(p in lower for p in self._exception_paths):
                return False

            # 2. Check domain rules (walk subdomains right-to-left for O(labels) lookup!)
            parts = req_host.split(".")
            matched = False
            for idx in range(len(parts) - 1):
                candidate = ".".join(parts[idx:])
                if candidate in self._blocked_domains:
                    matched = True
                    break

            # 3. Check path/URL pattern rules
            if not matched and not is_media_ext:
                for pat in self._path_rules:
                    if pat in lower:
                        matched = True
                        break

            if matched:
                self._blocked_count += 1
                page_host = _extract_host(page_url) or req_host
                self._blocked_by_page[page_host] = self._blocked_by_page.get(page_host, 0) + 1
                return True
            return False

    def get_cosmetic_css(self, page_url: str) -> str:
        if not self.enabled or self.is_paused() or (page_url and self.is_whitelisted(page_url)):
            return ""
        host = _extract_host(page_url)
        with self._lock:
            selectors = list(self._cosmetic_global[:120])
            if host:
                for dom, rules in self._cosmetic_by_domain.items():
                    if _domain_matches(host, dom):
                        selectors.extend(rules[:60])
        if not selectors:
            return ""
        unique = list(dict.fromkeys(selectors))
        return ", ".join(unique) + " { display: none !important; visibility: hidden !important; opacity: 0 !important; pointer-events: none !important; }"

    def blocked_count(self, page_url: str = "") -> int:
        with self._lock:
            if not page_url:
                return self._blocked_count
            host = _extract_host(page_url)
            return self._blocked_by_page.get(host, 0)

    def reset_page_count(self, page_url: str) -> None:
        host = _extract_host(page_url)
        if not host:
            return
        with self._lock:
            self._blocked_by_page.pop(host, None)

    def stats(self) -> FilterStats:
        with self._lock:
            return FilterStats(
                total_domains=len(self._blocked_domains),
                total_path_rules=len(self._path_rules),
                total_exceptions=len(self._exception_domains) + len(self._exception_paths),
                total_cosmetic=len(self._cosmetic_global) + sum(len(v) for v in self._cosmetic_by_domain.values()),
                last_updated=self._last_updated,
                source="cached+built-in" if self._loaded_cache else "built-in",
            )

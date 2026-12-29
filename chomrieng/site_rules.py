from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import requests

from .storage import app_data_dir

DEFAULT_DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
DEFAULT_MOBILE_UA = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
)

SHORTENER_HOSTS: tuple[str, ...] = (
    "t.co",
    "bit.ly",
    "tinyurl.com",
    "vm.tiktok.com",
    "vt.tiktok.com",
    "fb.watch",
    "youtu.be",
    "rb.gy",
    "is.gd",
    "cutt.ly",
    "shorturl.at",
    "l.facebook.com",
    "x.com",
)


@dataclass
class SiteRule:
    host_pattern: str
    headers: dict[str, str] = field(default_factory=dict)
    prefer_engine: str = "auto"  # auto | ytdlp | direct | gallery_dl
    note: str = ""

    def matches(self, url: str) -> bool:
        pat = (self.host_pattern or "").strip().lower()
        if not pat:
            return False
        try:
            host = (urlparse(url).hostname or "").lower()
        except Exception:
            host = url.lower()
        if pat.startswith("re:"):
            try:
                return bool(re.search(pat[3:], url, re.IGNORECASE))
            except re.error:
                return False
        return host == pat or host.endswith("." + pat) or pat in host

    def to_dict(self) -> dict:
        return {
            "host_pattern": self.host_pattern,
            "headers": dict(self.headers),
            "prefer_engine": self.prefer_engine,
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, data: dict) -> SiteRule:
        headers = data.get("headers")
        clean_headers = (
            {str(k): str(v) for k, v in headers.items() if str(k).strip() and str(v).strip()}
            if isinstance(headers, dict)
            else {}
        )
        pref = str(data.get("prefer_engine") or "auto").lower()
        if pref not in ("auto", "ytdlp", "direct", "gallery_dl"):
            pref = "auto"
        return cls(
            host_pattern=str(data.get("host_pattern") or "").strip(),
            headers=clean_headers,
            prefer_engine=pref,
            note=str(data.get("note") or "").strip(),
        )


DEFAULT_SITE_RULES: list[SiteRule] = [
    SiteRule(
        host_pattern="bilibili.com",
        headers={"Referer": "https://www.bilibili.com/", "Origin": "https://www.bilibili.com"},
        prefer_engine="ytdlp",
        note="Anti-hotlink Referer for Bilibili",
    ),
    SiteRule(
        host_pattern="bilivideo.com",
        headers={"Referer": "https://www.bilibili.com/", "Origin": "https://www.bilibili.com"},
        prefer_engine="direct",
        note="Anti-hotlink Referer for Bilibili CDN",
    ),
    SiteRule(
        host_pattern="tiktokcdn.com",
        headers={"Referer": "https://www.tiktok.com/"},
        prefer_engine="direct",
        note="Anti-hotlink Referer for TikTok CDN",
    ),
    SiteRule(
        host_pattern="vimeo.com",
        headers={"Referer": "https://vimeo.com/"},
        prefer_engine="ytdlp",
        note="Embed/Referer header for Vimeo",
    ),
]


def site_rules_path() -> Path:
    return app_data_dir() / "site_rules.json"


def load_site_rules(path: Path | None = None) -> list[SiteRule]:
    target = path or site_rules_path()
    if not target.is_file():
        save_site_rules(DEFAULT_SITE_RULES, target)
        return list(DEFAULT_SITE_RULES)
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(data, list):
            rules = [SiteRule.from_dict(x) for x in data if isinstance(x, dict) and x.get("host_pattern")]
            return rules or list(DEFAULT_SITE_RULES)
    except Exception:
        pass
    return list(DEFAULT_SITE_RULES)


def save_site_rules(rules: list[SiteRule], path: Path | None = None) -> None:
    target = path or site_rules_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = [r.to_dict() for r in rules if r.host_pattern]
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def match_site_rule(url: str, rules: list[SiteRule] | None = None) -> SiteRule | None:
    active = rules if rules is not None else load_site_rules()
    for rule in active:
        if rule.matches(url):
            return rule
    return None


def merge_headers_for_url(
    url: str,
    explicit_headers: dict[str, str] | None = None,
    rules: list[SiteRule] | None = None,
) -> dict[str, str]:
    merged: dict[str, str] = {}
    rule = match_site_rule(url, rules)
    if rule:
        merged.update(rule.headers)
    if explicit_headers:
        for k, v in explicit_headers.items():
            if k and v:
                merged[k] = v
    return merged


def build_anti_hotlink_header_variants(
    url: str,
    base_headers: dict[str, str] | None = None,
) -> list[dict[str, str]]:
    """Generate ordered header fallback strategies for 403 Forbidden anti-hotlink retries."""
    base = dict(base_headers or {})
    parsed = urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else ""

    variants: list[dict[str, str]] = [base]
    # 1. Explicit self-origin Referer + Desktop UA
    if origin:
        v1 = dict(base)
        v1.setdefault("Referer", origin + "/")
        v1.setdefault("Origin", origin)
        v1.setdefault("User-Agent", DEFAULT_DESKTOP_UA)
        if v1 != base:
            variants.append(v1)

        # 2. Override Referer to self-origin (in case an unrelated Referer caused 403)
        v2 = dict(base)
        v2["Referer"] = origin + "/"
        v2["Origin"] = origin
        v2["User-Agent"] = DEFAULT_DESKTOP_UA
        if v2 not in variants:
            variants.append(v2)

    # 3. Strip Referer/Origin completely (some CDNs block hotlink Referer headers)
    v3 = {k: v for k, v in base.items() if k.lower() not in ("referer", "origin")}
    v3["User-Agent"] = DEFAULT_DESKTOP_UA
    if v3 not in variants:
        variants.append(v3)
    return variants


def resolve_redirect_url(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 8,
    max_redirects: int = 6,
) -> str:
    """Expand shortener or redirecting URLs safely without downloading body content."""
    clean = (url or "").strip()
    if not clean or not clean.startswith(("http://", "https://")):
        return clean
    try:
        host = (urlparse(clean).hostname or "").lower().removeprefix("www.")
    except Exception:
        return clean

    # Only probe known shorteners to avoid adding latency on normal URLs
    if not any(host == s or host.endswith("." + s) for s in SHORTENER_HOSTS):
        return clean
    # Keep youtu.be/fb.watch canonical or expand if needed
    req_headers = {"User-Agent": DEFAULT_DESKTOP_UA}
    if headers:
        req_headers.update(headers)
    try:
        session = requests.Session()
        session.max_redirects = max_redirects
        resp = session.head(clean, headers=req_headers, allow_redirects=True, timeout=timeout)
        final_url = resp.url or clean
        if final_url.startswith(("http://", "https://")):
            return final_url
    except Exception:
        try:
            resp = requests.get(clean, headers=req_headers, allow_redirects=True, stream=True, timeout=timeout)
            final_url = resp.url or clean
            resp.close()
            if final_url.startswith(("http://", "https://")):
                return final_url
        except Exception:
            pass
    return clean

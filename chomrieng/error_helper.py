from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ErrorDiagnosis:
    code: str
    message_km: str
    message_en: str
    suggested_action: str = ""  # "cookies" | "refresh_link" | "update_nightly" | "headers" | ""

    def message(self, is_khmer: bool) -> str:
        return self.message_km if is_khmer else self.message_en


def diagnose_download_error(raw_error: str) -> ErrorDiagnosis:
    low = (raw_error or "").lower()
    if any(k in low for k in ("drm", "widevine", "fairplay", "encrypted")):
        return ErrorDiagnosis(
            code="drm",
            message_km="វីដេអូនេះការពារដោយ DRM (មិនអាចទាញយកបានទេ)",
            message_en="This video is DRM-protected and cannot be downloaded.",
            suggested_action="",
        )
    if any(k in low for k in ("sign in", "login", "cookies", "private video", "age-restricted", "members-only")):
        return ErrorDiagnosis(
            code="auth",
            message_km="ត្រូវការ Cookies ពី Browser — សូមបើក Cookies ក្នុង Settings",
            message_en="Sign-in required — please import/select Browser Cookies in Settings.",
            suggested_action="cookies",
        )
    if any(k in low for k in ("cloudflare", "cf-mitigated", "just a moment", "anti-bot", "turnstile", "captcha", "verify you are human")):
        return ErrorDiagnosis(
            code="antibot",
            message_km="គេហទំព័រនេះមានការផ្ទៀងផ្ទាត់សុវត្ថិភាព (Cloudflare / Anti-bot) — សូមបើកក្នុង Tab Browser ហើយផ្ទៀងផ្ទាត់ខ្លួនឯងសិន",
            message_en="Site requires human verification (Cloudflare / anti-bot). Open it in the In-App Browser to verify normally.",
            suggested_action="open_browser",
        )
    if any(k in low for k in ("403", "forbidden")):
        return ErrorDiagnosis(
            code="403",
            message_km="HTTP 403 — សាកល្បងដាក់ Referer Header ឬបើក Cookies / Extension",
            message_en="HTTP 403 Forbidden — try passing Referer Header, Cookies, or Browser Extension.",
            suggested_action="headers",
        )
    if any(k in low for k in ("404", "410", "gone", "expired", "no longer available")):
        return ErrorDiagnosis(
            code="expired",
            message_km="Link ផុតកំណត់ ឬរកមិនឃើញ — សូមចុច Refresh Link",
            message_en="Link expired or not found — click Refresh Link with a fresh URL.",
            suggested_action="refresh_link",
        )
    if any(k in low for k in ("unsupported url", "no suitable info", "unable to extract", "requested format")):
        return ErrorDiagnosis(
            code="extractor",
            message_km="វេបសាយទើបប្ដូរកូដ ឬមិនទាន់គាំទ្រ — សាកល្បង Update yt-dlp Nightly ឬ Browser Extension",
            message_en="Site changed or unsupported — try Update yt-dlp (Nightly) or Browser Extension.",
            suggested_action="update_nightly",
        )
    if any(k in low for k in ("timeout", "timed out", "connection reset", "name resolution", "network")):
        return ErrorDiagnosis(
            code="network",
            message_km="បញ្ហាអ៊ីនធឺណិត ឬ Server ឆ្លើយតបយឺត — សូម Retry ម្តងទៀត",
            message_en="Network timeout or connection reset — please retry.",
            suggested_action="retry",
        )
    return ErrorDiagnosis(
        code="unknown",
        message_km=(raw_error or "មានបញ្ហាពេលទាញយក")[:180],
        message_en=(raw_error or "Download failed")[:180],
        suggested_action="retry",
    )

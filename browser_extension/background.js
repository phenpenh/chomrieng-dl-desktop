const NATIVE_HOST = "com.khun.dm";
const MEDIA_EXT_RE = /\.(mp4|m3u8|mpd|webm|mkv|mov|mp3|m4a|flac|zip|rar|7z|pdf|exe|apk|iso|msi)(\?|#|$)/i;
const INTERCEPT_EXT_RE = /\.(zip|rar|7z|iso|exe|msi|apk|pdf|mp4|mkv|webm)(\?|#|$)/i;
const MEDIA_CT_RE = /^(video\/|audio\/|application\/vnd\.apple\.mpegurl|application\/x-mpegurl|application\/dash\+xml)/i;

const tabMedia = new Map();
const reqHeadersByUrl = new Map();

function addMediaItem(tabId, item) {
  if (tabId < 0 || !item.url || !/^https?:\/\//i.test(item.url)) return;
  const list = tabMedia.get(tabId) || [];
  const idx = list.findIndex((x) => x.url === item.url);
  if (idx >= 0) {
    list[idx] = { ...list[idx], ...item };
  } else {
    list.unshift({ ...item, foundAt: Date.now() });
    if (list.length > 40) list.pop();
  }
  tabMedia.set(tabId, list);
  chrome.action.setBadgeText({ tabId, text: String(list.length) }).catch(() => {});
  chrome.action.setBadgeBackgroundColor({ tabId, color: "#2563EB" }).catch(() => {});
}

chrome.webRequest.onSendHeaders.addListener(
  (details) => {
    if (details.tabId < 0 || !details.requestHeaders) return;
    const h = {};
    for (const entry of details.requestHeaders) {
      const name = (entry.name || "").toLowerCase();
      if (name === "referer") h.referer = entry.value || "";
      if (name === "origin") h.origin = entry.value || "";
      if (name === "user-agent") h.user_agent = entry.value || "";
    }
    reqHeadersByUrl.set(details.url, h);
    if (reqHeadersByUrl.size > 300) {
      reqHeadersByUrl.delete(reqHeadersByUrl.keys().next().value);
    }
  },
  { urls: ["<all_urls>"] },
  ["requestHeaders"]
);

chrome.webRequest.onHeadersReceived.addListener(
  (details) => {
    if (details.tabId < 0) return;
    const headers = details.responseHeaders || [];
    const ctHeader = headers.find((x) => (x.name || "").toLowerCase() === "content-type");
    const ct = (ctHeader && ctHeader.value) || "";
    const isMedia = MEDIA_EXT_RE.test(details.url) || MEDIA_CT_RE.test(ct);
    if (!isMedia) return;
    const rh = reqHeadersByUrl.get(details.url) || {};
    addMediaItem(details.tabId, {
      url: details.url,
      contentType: ct.split(";")[0].trim(),
      referer: rh.referer || "",
      origin: rh.origin || "",
      user_agent: rh.user_agent || "",
    });
  },
  { urls: ["<all_urls>"] },
  ["responseHeaders"]
);

chrome.tabs.onRemoved.addListener((tabId) => tabMedia.delete(tabId));
chrome.tabs.onUpdated.addListener((tabId, changeInfo) => {
  if (changeInfo.status === "loading" && changeInfo.url) {
    tabMedia.delete(tabId);
    chrome.action.setBadgeText({ tabId, text: "" }).catch(() => {});
  }
});

async function getCookieHeader(targetUrl) {
  try {
    const cookies = await chrome.cookies.getAll({ url: targetUrl });
    return cookies.map((c) => `${c.name}=${c.value}`).join("; ");
  } catch {
    return "";
  }
}

function nativeCall(message) {
  return new Promise((resolve) => {
    try {
      if (!chrome.runtime || !chrome.runtime.sendNativeMessage) {
        resolve({ ok: false, error: "Native messaging unavailable" });
        return;
      }
      chrome.runtime.sendNativeMessage(NATIVE_HOST, message, (resp) => {
        if (chrome.runtime.lastError || !resp) {
          resolve({ ok: false, error: chrome.runtime.lastError?.message || "No native host" });
        } else {
          resolve(resp);
        }
      });
    } catch (e) {
      resolve({ ok: false, error: String(e) });
    }
  });
}

async function resolveBridgeConfig() {
  const native = await nativeCall({ action: "get_config" });
  if (native && native.ok && native.token) {
    await chrome.storage.local.set({ bridgePort: native.port, bridgeToken: native.token, pairedMode: "native" });
    return { port: native.port, token: native.token, mode: "native", healthy: Boolean(native.healthy) };
  }
  const cfg = await chrome.storage.local.get({ bridgePort: 17890, bridgeToken: "" });
  return { port: cfg.bridgePort, token: cfg.bridgeToken, mode: "manual", healthy: false };
}

async function sendToDesktop(payload) {
  const cookieHeader = payload.cookies || (await getCookieHeader(payload.referer || payload.url));
  const fullPayload = { ...payload, cookies: cookieHeader };

  // Prefer Native Messaging (auto-pairs token & auto-launches Desktop app if closed!)
  const viaNative = await nativeCall({ action: "add_download", payload: fullPayload });
  if (viaNative && viaNative.ok) {
    return viaNative;
  }

  // Fallback to direct localhost HTTP bridge
  const cfg = await resolveBridgeConfig();
  const res = await fetch(`http://127.0.0.1:${cfg.port}/add-download`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-KHUN-Token": cfg.token,
    },
    body: JSON.stringify(fullPayload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.ok) {
    throw new Error(data.error || `HTTP ${res.status}`);
  }
  return data;
}

// Optional auto-intercept big browser file downloads into KHUN 8-thread downloader
chrome.downloads.onCreated.addListener(async (item) => {
  try {
    const cfg = await chrome.storage.local.get({ autoIntercept: false });
    if (!cfg.autoIntercept) return;
    const url = item.finalUrl || item.url || "";
    if (!/^https?:\/\//i.test(url)) return;
    if (!INTERCEPT_EXT_RE.test(url) && !INTERCEPT_EXT_RE.test(item.filename || "")) return;
    const resp = await sendToDesktop({
      url,
      title: (item.filename || "").split(/[\\/]/).pop() || "",
      referer: item.referrer || "",
      mode: "file",
    });
    if (resp && resp.ok) {
      chrome.downloads.cancel(item.id).catch(() => {});
    }
  } catch {
    // Keep normal browser download if KHUN Desktop is unavailable
  }
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "GET_TAB_MEDIA") {
    sendResponse({ ok: true, items: tabMedia.get(msg.tabId) || [] });
    return false;
  }
  if (msg.type === "GET_STATUS") {
    resolveBridgeConfig().then((cfg) => sendResponse({ ok: true, cfg }));
    return true;
  }
  if (msg.type === "REPORT_VIDEO") {
    const tabId = sender.tab ? sender.tab.id : -1;
    if (tabId >= 0) {
      addMediaItem(tabId, {
        url: msg.url,
        title: msg.title || "",
        referer: msg.referer || "",
      });
    }
    sendResponse({ ok: true });
    return false;
  }
  if (msg.type === "SEND_DOWNLOAD") {
    sendToDesktop(msg.payload)
      .then((res) => sendResponse({ ok: true, res }))
      .catch((err) => sendResponse({ ok: false, error: err.message }));
    return true;
  }
  return false;
});

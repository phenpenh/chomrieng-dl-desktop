const MEDIA_EXT_RE = /\.(mp4|m3u8|mpd|webm|mkv|mov|mp3|m4a|flac|zip|rar|7z|pdf|exe|apk)(\?|#|$)/i;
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
      const firstKey = reqHeadersByUrl.keys().next().value;
      reqHeadersByUrl.delete(firstKey);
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

chrome.tabs.onRemoved.addListener((tabId) => {
  tabMedia.delete(tabId);
});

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

async function sendToDesktop(payload) {
  const cfg = await chrome.storage.local.get({ bridgePort: 17890, bridgeToken: "" });
  const cookieHeader = payload.cookies || (await getCookieHeader(payload.referer || payload.url));
  const res = await fetch(`http://127.0.0.1:${cfg.bridgePort}/add-download`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-KHUN-Token": cfg.bridgeToken,
    },
    body: JSON.stringify({ ...payload, cookies: cookieHeader }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.ok) {
    throw new Error(data.error || `HTTP ${res.status}`);
  }
  return data;
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "GET_TAB_MEDIA") {
    const items = tabMedia.get(msg.tabId) || [];
    sendResponse({ ok: true, items });
    return false;
  }
  if (msg.type === "REPORT_VIDEO") {
    const tabId = sender.tab ? sender.tab.id : -1;
    if (tabId >= 0) {
      addMediaItem(tabId, {
        url: msg.url,
        title: msg.title || "",
        referer: msg.referer || "",
        user_agent: navigator.userAgent,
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

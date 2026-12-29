const statusDot = document.getElementById("statusDot");
const mediaList = document.getElementById("mediaList");
const toast = document.getElementById("toast");
const portInput = document.getElementById("portInput");
const tokenInput = document.getElementById("tokenInput");

function showToast(msg) {
  toast.textContent = msg;
  setTimeout(() => { if (toast.textContent === msg) toast.textContent = ""; }, 3000);
}

async function checkHealth(port) {
  try {
    const r = await fetch(`http://127.0.0.1:${port}/health`);
    statusDot.classList.toggle("ok", r.ok);
  } catch {
    statusDot.classList.remove("ok");
  }
}

function sendDownload(payload) {
  chrome.runtime.sendMessage({ type: "SEND_DOWNLOAD", payload }, (resp) => {
    if (resp && resp.ok) {
      showToast("✓ Sent to KHUN Download Manager");
    } else {
      showToast(`Error: ${(resp && resp.error) || "Desktop app offline or invalid token"}`);
    }
  });
}

(async () => {
  const cfg = await chrome.storage.local.get({ bridgePort: 17890, bridgeToken: "" });
  portInput.value = cfg.bridgePort;
  tokenInput.value = cfg.bridgeToken;
  checkHealth(cfg.bridgePort);

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab) return;

  document.getElementById("sendPageVideo").onclick = () => {
    sendDownload({ url: tab.url, title: tab.title || "Video", referer: tab.url, mode: "video" });
  };
  document.getElementById("sendPageAudio").onclick = () => {
    sendDownload({ url: tab.url, title: tab.title || "Audio", referer: tab.url, mode: "audio" });
  };

  chrome.runtime.sendMessage({ type: "GET_TAB_MEDIA", tabId: tab.id }, (resp) => {
    const items = (resp && resp.items) || [];
    if (!items.length) {
      mediaList.innerHTML = `<div class="sub">Play a video on the page to sniff HLS/MP4 links.</div>`;
      return;
    }
    mediaList.innerHTML = "";
    items.forEach((item) => {
      const row = document.createElement("div");
      row.className = "item";
      const label = item.contentType || (item.url.includes(".m3u8") ? "HLS M3U8" : "Media");
      row.innerHTML = `
        <div class="meta">
          <div class="url">${item.title || item.url}</div>
          <div class="sub">${label}</div>
        </div>
        <button class="primary small">⬇</button>
      `;
      row.querySelector("button").onclick = () => {
        const isFile = /\.(zip|rar|7z|pdf|exe|apk)(\?|#|$)/i.test(item.url);
        sendDownload({
          url: item.url,
          title: item.title || tab.title || "Media",
          referer: item.referer || tab.url,
          origin: item.origin || "",
          user_agent: item.user_agent || navigator.userAgent,
          mode: isFile ? "file" : "video",
        });
      };
      mediaList.appendChild(row);
    });
  });

  document.getElementById("saveCfg").onclick = async () => {
    const port = Math.max(1024, Math.min(65535, Number(portInput.value) || 17890));
    const token = tokenInput.value.trim();
    await chrome.storage.local.set({ bridgePort: port, bridgeToken: token });
    checkHealth(port);
    showToast("Saved!");
  };
})();

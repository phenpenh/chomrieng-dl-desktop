const statusDot = document.getElementById("statusDot");
const pairStatus = document.getElementById("pairStatus");
const mediaList = document.getElementById("mediaList");
const toast = document.getElementById("toast");
const portInput = document.getElementById("portInput");
const tokenInput = document.getElementById("tokenInput");
const autoIntercept = document.getElementById("autoIntercept");

function showToast(msg) {
  toast.textContent = msg;
  setTimeout(() => { if (toast.textContent === msg) toast.textContent = ""; }, 3000);
}

async function refreshStatus() {
  chrome.runtime.sendMessage({ type: "GET_STATUS" }, async (resp) => {
    const cfg = resp && resp.cfg;
    if (cfg) {
      portInput.value = cfg.port;
      tokenInput.value = cfg.token || "";
      if (cfg.mode === "native") {
        statusDot.classList.add("ok");
        pairStatus.textContent = cfg.healthy ? "✓ Auto-Paired (Desktop Running)" : "✓ Auto-Paired (Auto-launch Ready)";
        return;
      }
      try {
        const r = await fetch(`http://127.0.0.1:${cfg.port}/health`);
        statusDot.classList.toggle("ok", r.ok);
        pairStatus.textContent = r.ok ? "✓ Connected (Manual Token)" : "Desktop offline";
      } catch {
        statusDot.classList.remove("ok");
        pairStatus.textContent = "Desktop offline or Native Host not registered";
      }
    }
  });
}

function sendDownload(payload) {
  chrome.runtime.sendMessage({ type: "SEND_DOWNLOAD", payload }, (resp) => {
    if (resp && resp.ok) {
      showToast("✓ Sent to KHUN Download Manager");
    } else {
      showToast(`Error: ${(resp && resp.error) || "Desktop app offline"}`);
    }
  });
}

(async () => {
  const cfg = await chrome.storage.local.get({ autoIntercept: false });
  autoIntercept.checked = Boolean(cfg.autoIntercept);
  autoIntercept.onchange = () => {
    chrome.storage.local.set({ autoIntercept: autoIntercept.checked });
    showToast(autoIntercept.checked ? "Auto-intercept ON" : "Auto-intercept OFF");
  };
  refreshStatus();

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
      mediaList.innerHTML = `<div class="sub">Play a video to capture HLS/MP4/fetch streams.</div>`;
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
        const isFile = /\.(zip|rar|7z|pdf|exe|apk|iso|msi)(\?|#|$)/i.test(item.url);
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
    refreshStatus();
    showToast("Saved!");
  };
})();

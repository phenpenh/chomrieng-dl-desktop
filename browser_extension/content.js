(() => {
  let btn = null;
  let activeVideo = null;

  function ensureButton() {
    if (btn) return btn;
    btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = "⬇ KHUN";
    btn.style.cssText = [
      "position:fixed",
      "z-index:2147483647",
      "display:none",
      "padding:6px 12px",
      "border:none",
      "border-radius:999px",
      "background:linear-gradient(135deg,#2563EB,#7C3AED)",
      "color:#fff",
      "font:700 12px/1 system-ui,sans-serif",
      "box-shadow:0 4px 16px rgba(37,99,235,0.45)",
      "cursor:pointer",
    ].join(";");
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      const targetUrl =
        (activeVideo && (activeVideo.currentSrc || activeVideo.src)) || location.href;
      const sendUrl = targetUrl.startsWith("blob:") ? location.href : targetUrl;
      chrome.runtime.sendMessage({
        type: "SEND_DOWNLOAD",
        payload: {
          url: sendUrl,
          title: document.title || "Video",
          referer: location.href,
          origin: location.origin,
          user_agent: navigator.userAgent,
          mode: "video",
        },
      });
      btn.textContent = "✓ Sent";
      setTimeout(() => {
        if (btn) btn.textContent = "⬇ KHUN";
      }, 1500);
    });
    document.documentElement.appendChild(btn);
    return btn;
  }

  function reportUrl(url) {
    if (!url || !/^https?:\/\//i.test(url)) return;
    chrome.runtime.sendMessage({
      type: "REPORT_VIDEO",
      url,
      title: document.title || "",
      referer: location.href,
    }).catch(() => {});
  }

  window.addEventListener("message", (event) => {
    const d = event && event.data;
    if (d && d.source === "KHUN_MAIN_SNIFFER" && d.url) {
      reportUrl(d.url);
    }
  });

  function scanVideos() {
    document.querySelectorAll("video, video source").forEach((el) => {
      reportUrl(el.currentSrc || el.getAttribute("src") || "");
    });
  }

  document.addEventListener("mouseover", (e) => {
    const vid = e.target && e.target.closest ? e.target.closest("video") : null;
    if (!vid) return;
    const rect = vid.getBoundingClientRect();
    if (rect.width < 180 || rect.height < 120) return;
    activeVideo = vid;
    const b = ensureButton();
    b.style.top = `${Math.max(8, rect.top + 10)}px`;
    b.style.left = `${Math.max(8, rect.right - 92)}px`;
    b.style.display = "block";
  });

  setTimeout(scanVideos, 1500);
})();

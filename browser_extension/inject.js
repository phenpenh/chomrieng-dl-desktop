(() => {
  if (window.__khunHooked) return;
  window.__khunHooked = true;
  const MEDIA_RE = /\.(m3u8|mpd|mp4|webm|mkv|mov)(\?|#|$)|\/(hls|dash|manifest)\//i;

  function emit(url) {
    try {
      if (typeof url !== "string") return;
      if (!/^https?:\/\//i.test(url)) return;
      if (!MEDIA_RE.test(url)) return;
      window.postMessage({ source: "KHUN_MAIN_SNIFFER", url }, "*");
    } catch {}
  }

  const origFetch = window.fetch;
  if (typeof origFetch === "function") {
    window.fetch = function (...args) {
      try {
        const target = args[0];
        emit(typeof target === "string" ? target : (target && target.url) || "");
      } catch {}
      return origFetch.apply(this, args);
    };
  }

  const origOpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (method, url, ...rest) {
    try {
      emit(typeof url === "string" ? url : String(url || ""));
    } catch {}
    return origOpen.call(this, method, url, ...rest);
  };
})();

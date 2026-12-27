const els = {
  ma: document.getElementById("ma-status"),
  ytm: document.getElementById("ytm-status"),
  sync: document.getElementById("sync-status"),
  firefox: document.getElementById("firefox-status"),
  banner: document.getElementById("banner"),
  viewer: document.getElementById("viewer"),
  frame: document.getElementById("novnc-frame"),
  start: document.getElementById("btn-start"),
  syncBtn: document.getElementById("btn-sync"),
  stop: document.getElementById("btn-stop"),
  health: document.getElementById("btn-health"),
};

function setBanner(message, kind) {
  if (!message) {
    els.banner.className = "banner hidden";
    els.banner.textContent = "";
    return;
  }
  els.banner.className = `banner ${kind || ""}`;
  els.banner.textContent = message;
}

function setBusy(busy) {
  els.start.disabled = busy;
  els.syncBtn.disabled = busy;
  els.stop.disabled = busy;
  els.health.disabled = busy;
}

function ingressBase() {
  const path = window.location.pathname.replace(/\/$/, "");
  return path || "";
}

function novncUrl() {
  const base = ingressBase();
  // noVNC 1.6 builds the socket URL with new URL(path, location.href) when no
  // host is set. vnc.html is served from <ingress>/novnc/, so a relative path
  // resolves inside <ingress>/novnc/. Passing the ingress prefix here made
  // noVNC request <ingress>/novnc/<ingress>/websockify, which returned 404.
  // "websockify" resolves to <ingress>/novnc/websockify, which the add-on
  // proxies to the local websockify server. A leading slash would drop the
  // ingress prefix, so keep this relative.
  const wsPath = "websockify";
  const params = new URLSearchParams({
    autoconnect: "1",
    resize: "scale",
    reconnect: "1",
    path: wsPath,
  });
  return `${base}/novnc/vnc.html?${params.toString()}`;
}

function render(status) {
  if (!status.music_assistant_configured) {
    els.ma.innerHTML = '<span class="warn">Token not configured</span>';
  } else if (status.music_assistant_connected) {
    els.ma.innerHTML = '<span class="ok">Connected</span>';
  } else {
    els.ma.innerHTML = `<span class="bad">${status.health_error || "Disconnected"}</span>`;
  }

  const provider = status.provider;
  if (!provider) {
    els.ytm.textContent = status.health_error || "Unknown";
  } else if (provider.needs_login) {
    els.ytm.innerHTML = '<span class="warn">Re-login needed</span>';
  } else if (provider.healthy) {
    els.ytm.innerHTML = `<span class="ok">${provider.status}</span>`;
  } else {
    els.ytm.innerHTML = `<span class="bad">${provider.status || "error"}</span>`;
  }

  if (status.last_sync_at) {
    const result = status.last_sync_ok ? "ok" : "failed";
    els.sync.textContent = `${status.last_sync_at} (${result})`;
  } else {
    els.sync.textContent = "Never";
  }

  if (status.firefox_running) {
    els.firefox.innerHTML = '<span class="ok">Running</span>';
    els.viewer.classList.remove("hidden");
    if (!els.frame.src) {
      els.frame.src = novncUrl();
    }
  } else {
    els.firefox.textContent = "Stopped";
    els.viewer.classList.add("hidden");
    els.frame.removeAttribute("src");
  }
}

async function api(path, options) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok || data.ok === false) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

async function refresh() {
  const status = await api("api/status");
  render(status);
  return status;
}

els.start.addEventListener("click", async () => {
  setBusy(true);
  setBanner("Starting Firefox…");
  try {
    await api("api/browser/start", { method: "POST" });
    await refresh();
    setBanner("Sign in to YouTube Music, then tap Sync Cookies & Close Firefox.", "ok");
  } catch (err) {
    setBanner(err.message, "error");
  } finally {
    setBusy(false);
  }
});

els.syncBtn.addEventListener("click", async () => {
  setBusy(true);
  setBanner("Closing Firefox and syncing cookies…");
  try {
    const result = await api("api/sync", { method: "POST" });
    await refresh();
    setBanner(result.message || "Cookies synced.", "ok");
  } catch (err) {
    await refresh().catch(() => {});
    setBanner(err.message, "error");
  } finally {
    setBusy(false);
  }
});

els.stop.addEventListener("click", async () => {
  setBusy(true);
  setBanner("Stopping Firefox…");
  try {
    await api("api/browser/stop", { method: "POST" });
    await refresh();
    setBanner("Firefox stopped. The saved profile was kept.", "ok");
  } catch (err) {
    await refresh().catch(() => {});
    setBanner(err.message, "error");
  } finally {
    setBusy(false);
  }
});

els.health.addEventListener("click", async () => {
  setBusy(true);
  setBanner("Checking Music Assistant…");
  try {
    await api("api/health/check", { method: "POST" });
    await refresh();
    setBanner("Health check complete.", "ok");
  } catch (err) {
    await refresh().catch(() => {});
    setBanner(err.message, "error");
  } finally {
    setBusy(false);
  }
});

refresh().catch((err) => setBanner(err.message, "error"));
setInterval(() => {
  refresh().catch(() => {});
}, 8000);

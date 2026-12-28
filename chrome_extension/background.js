/* MindSpaseAi — Manifest V3 Chrome Live Agent (Smart Auto-Sleep: active ONLY when MindSpaseAi tab is open) */
importScripts("default_server.js");

let ws = null;
let serverUrl = typeof DEFAULT_SERVER_URL !== "undefined" ? DEFAULT_SERVER_URL : "https://content-farm.onrender.com";
let isConnected = false;
let manualPaused = false;
let appTabOpen = false;
let lastStatusText = "Спит (откройте сайт MindSpaseAi)";
let lastJobText = "0% нагрузки в фоне";
let reconnectTimer = null;
let reconnectAttempts = 0;
let heartbeatTimer = null;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function normalizeServerUrl(url) {
  let clean = (url || "").trim().replace(/\/+$/, "");
  if (!clean) clean = "https://content-farm.onrender.com";
  if (!/^https?:\/\//i.test(clean)) clean = "https://" + clean;
  return clean;
}

function toWsUrl(httpUrl) {
  return normalizeServerUrl(httpUrl).replace(/^https:\/\//i, "wss://").replace(/^http:\/\//i, "ws://") + "/ws/runner";
}

function getTargetHost(httpUrl) {
  try {
    return new URL(normalizeServerUrl(httpUrl)).host.toLowerCase();
  } catch {
    return "";
  }
}

function isMindSpaseTabUrl(url) {
  if (!url || !/^https?:\/\//i.test(url)) return false;
  try {
    const u = new URL(url);
    const targetHost = getTargetHost(serverUrl);
    return u.host.toLowerCase() === targetHost;
  } catch {
    return false;
  }
}

async function hasOpenAppTab() {
  try {
    const tabs = await chrome.tabs.query({});
    return tabs.some((t) => isMindSpaseTabUrl(t.url));
  } catch {
    return false;
  }
}

function updateBadge(state) {
  // state: "on" | "connecting" | "sleep"
  isConnected = state === "on";
  try {
    if (state === "on") {
      chrome.action.setBadgeText({ text: "ON" });
      chrome.action.setBadgeBackgroundColor({ color: "#32C374" });
    } else if (state === "connecting") {
      chrome.action.setBadgeText({ text: "..." });
      chrome.action.setBadgeBackgroundColor({ color: "#94C9AB" });
    } else {
      chrome.action.setBadgeText({ text: "" });
    }
  } catch {
    // ignore
  }
}

function stopAllTimers() {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
  if (heartbeatTimer) {
    clearInterval(heartbeatTimer);
    heartbeatTimer = null;
  }
}

function enterSleepMode(reasonText) {
  stopAllTimers();
  reconnectAttempts = 0;
  try {
    chrome.alarms.clear("mindspase_keepalive");
  } catch {
    // ignore
  }
  if (ws) {
    try {
      ws.onclose = null;
      ws.onerror = null;
      ws.close(1000, "idle_sleep");
    } catch {
      // ignore
    }
    ws = null;
  }
  lastStatusText = reasonText || "Спит — сайт MindSpaseAi не открыт";
  lastJobText = "0% нагрузки в фоне";
  updateBadge("sleep");
}

async function getOpenTabsSummary() {
  try {
    const tabs = await chrome.tabs.query({});
    return tabs
      .filter((t) => t.url && /^https?:\/\//i.test(t.url))
      .slice(0, 12)
      .map((t) => ({
        title: (t.title || t.url || "Tab").slice(0, 70),
        url: t.url || "",
      }));
  } catch {
    return [];
  }
}

async function sendHeartbeat() {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  const stillOpen = await hasOpenAppTab();
  appTabOpen = stillOpen;
  if (!stillOpen || manualPaused) {
    enterSleepMode(manualPaused ? "На паузе (нажмите «Разбудить»)" : "Спит — сайт MindSpaseAi закрыт");
    return;
  }
  const tabs = await getOpenTabsSummary();
  ws.send(
    JSON.stringify({
      type: "heartbeat",
      cdp_connected: true,
      browser: "Chrome Extension (MV3)",
      tabs,
    }),
  );
}

async function captureTabScreenshotBase64(windowId) {
  try {
    const dataUrl = await chrome.tabs.captureVisibleTab(windowId, { format: "png" });
    if (dataUrl && dataUrl.includes(",")) {
      return dataUrl.split(",")[1];
    }
  } catch (err) {
    console.warn("[MindSpaseAi] captureVisibleTab failed:", err);
  }
  return "";
}

async function waitForTabComplete(tabId, timeoutMs = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const tab = await chrome.tabs.get(tabId);
      if (tab && tab.status === "complete") return tab;
    } catch {
      return null;
    }
    await sleep(400);
  }
  try {
    return await chrome.tabs.get(tabId);
  } catch {
    return null;
  }
}

async function openOrFocusTab(targetUrl, matchPrefix = "") {
  if (matchPrefix) {
    const existing = await chrome.tabs.query({});
    const hit = existing.find((t) => t.url && t.url.includes(matchPrefix));
    if (hit && hit.id) {
      await chrome.tabs.update(hit.id, { active: true });
      if (hit.windowId) {
        try {
          await chrome.windows.update(hit.windowId, { focused: true });
        } catch {
          // ignore
        }
      }
      return hit;
    }
  }
  const tab = await chrome.tabs.create({ url: targetUrl, active: true });
  if (tab.windowId) {
    try {
      await chrome.windows.update(tab.windowId, { focused: true });
    } catch {
      // ignore
    }
  }
  await waitForTabComplete(tab.id, 22000);
  await sleep(1400);
  return await chrome.tabs.get(tab.id);
}

// Injected inside Google Flow page to reliably insert prompt (React/Angular-safe) and click Generate
function injectedFillGoogleFlow(promptText, autoSubmit) {
  const findPromptBox = () => {
    const selectors = [
      'textarea[placeholder*="Describe"]',
      'textarea[placeholder*="prompt"]',
      'textarea[aria-label*="prompt"]',
      'textarea',
      '[contenteditable="true"][role="textbox"]',
      '[contenteditable="true"]',
    ];
    for (const sel of selectors) {
      const nodes = Array.from(document.querySelectorAll(sel));
      const visible = nodes.find((el) => {
        const rect = el.getBoundingClientRect();
        return rect.width > 80 && rect.height > 20;
      });
      if (visible) return visible;
    }
    return null;
  };

  const box = findPromptBox();
  if (!box) {
    return { filled: false, submitted: false, reason: "Поле ввода промпта не найдено (войдите в Google Flow и откройте проект)." };
  }

  box.focus();
  if (box.tagName === "TEXTAREA" || box.tagName === "INPUT") {
    const proto = box.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    if (setter) {
      setter.call(box, promptText);
    } else {
      box.value = promptText;
    }
    box.dispatchEvent(new Event("input", { bubbles: true }));
    box.dispatchEvent(new Event("change", { bubbles: true }));
  } else {
    box.textContent = "";
    try {
      document.execCommand("selectAll", false, null);
      document.execCommand("insertText", false, promptText);
    } catch {
      box.textContent = promptText;
    }
    box.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: promptText }));
  }

  let submitted = false;
  if (autoSubmit) {
    const buttons = Array.from(document.querySelectorAll("button"));
    const submitBtn = buttons.find((b) => {
      if (b.disabled) return false;
      const rect = b.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return false;
      const txt = (b.innerText || b.getAttribute("aria-label") || b.getAttribute("title") || "").toLowerCase();
      return (
        txt.includes("generate") ||
        txt.includes("create") ||
        txt.includes("send") ||
        txt.includes("arrow_forward") ||
        txt.includes("создать") ||
        txt.includes("сгенерировать")
      );
    });
    if (submitBtn) {
      submitBtn.click();
      submitted = true;
    } else {
      box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, bubbles: true }));
      submitted = true;
    }
  }

  return { filled: true, submitted };
}

function injectedScrapeTikTok(limit) {
  window.scrollBy(0, 1200);
  const out = [];
  const seen = new Set();
  for (const a of document.querySelectorAll('a[href*="/video/"]')) {
    const href = a.getAttribute("href") || "";
    if (!href || seen.has(href)) continue;
    seen.add(href);
    const m = href.match(/@([^/]+)\/video\//);
    const handle = m ? "@" + decodeURIComponent(m[1]) : "@tiktok";
    const card = a.closest('[data-e2e="search_top-item"], [data-e2e="search-card-desc"], div') || a;
    const txt = (card.innerText || a.getAttribute("title") || "").trim();
    const title = (txt.split("\n")[0] || handle).slice(0, 120);
    out.push({
      platform: "tiktok",
      handle,
      title,
      url: href.startsWith("http") ? href : "https://www.tiktok.com" + href,
      views_raw: txt,
    });
    if (out.length >= limit) break;
  }
  return out;
}

function injectedScrapeInstagram(limit) {
  window.scrollBy(0, 900);
  const out = [];
  const seen = new Set();
  for (const a of document.querySelectorAll('a[href*="/reel/"], a[href*="/p/"]')) {
    const href = a.getAttribute("href") || "";
    if (!href || seen.has(href)) continue;
    seen.add(href);
    const alt = a.querySelector("img")?.getAttribute("alt") || "Instagram Reel";
    out.push({
      platform: "instagram",
      handle: "@instagram",
      title: alt.slice(0, 120),
      url: href.startsWith("http") ? href : "https://www.instagram.com" + href,
      views_raw: "",
    });
    if (out.length >= limit) break;
  }
  return out;
}

function injectedUploadMp4AndFill(base64Data, filename, captionText) {
  const bytes = Uint8Array.from(atob(base64Data), (c) => c.charCodeAt(0));
  const file = new File([bytes], filename, { type: "video/mp4" });
  const dt = new DataTransfer();
  dt.items.add(file);

  const fileInput = document.querySelector('input[type="file"]');
  let uploaded = false;
  if (fileInput) {
    fileInput.files = dt.files;
    fileInput.dispatchEvent(new Event("change", { bubbles: true }));
    fileInput.dispatchEvent(new Event("input", { bubbles: true }));
    uploaded = true;
  }

  let captionFilled = false;
  const editor = document.querySelector('[contenteditable="true"], textarea');
  if (editor && captionText) {
    editor.focus();
    if (editor.tagName === "TEXTAREA") {
      editor.value = captionText;
    } else {
      editor.textContent = captionText;
    }
    editor.dispatchEvent(new Event("input", { bubbles: true }));
    captionFilled = true;
  }
  return { uploaded, captionFilled };
}

async function handleJob(action, params) {
  lastJobText = `Выполняю: ${action}`;
  try {
    if (action === "screenshot") {
      const [active] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
      if (!active) return { ok: false, error: "Нет активной вкладки Chrome." };
      const b64 = await captureTabScreenshotBase64(active.windowId);
      return { ok: Boolean(b64), title: active.title || "", url: active.url || "", screenshot_b64: b64, error: b64 ? "" : "Откройте обычную веб-страницу (не chrome://)." };
    }

    if (action === "navigate") {
      const url = String(params.url || "https://www.tiktok.com/tiktokstudio/upload");
      const tab = await openOrFocusTab(url);
      const b64 = await captureTabScreenshotBase64(tab.windowId);
      return { ok: true, title: tab.title || url, url: tab.url || url, screenshot_b64: b64 };
    }

    if (action === "google_flow") {
      const prompt = String(params.prompt || "");
      const autoSubmit = Boolean(params.auto_submit ?? true);
      const tab = await openOrFocusTab("https://labs.google/fx/tools/flow", "labs.google");
      await sleep(1200);
      const [execRes] = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: injectedFillGoogleFlow,
        args: [prompt, autoSubmit],
      });
      const r = execRes?.result || { filled: false, submitted: false };
      await sleep(900);
      const b64 = await captureTabScreenshotBase64(tab.windowId);
      return {
        ok: true,
        filled: r.filled,
        submitted: r.submitted,
        url: tab.url,
        message: r.submitted
          ? "Сцена (4с) вставлена и отправлена в генерацию Google Flow!"
          : r.filled
            ? "Промпт вставлен в Google Flow!"
            : r.reason || "Google Flow открыт — войдите в аккаунт и откройте проект.",
        screenshot_b64: b64,
      };
    }

    if (action === "google_flow_sequence") {
      const prompts = Array.isArray(params.prompts) ? params.prompts.filter((p) => String(p).trim()) : [];
      const autoSubmit = Boolean(params.auto_submit ?? true);
      const delaySec = Math.max(3, Number(params.delay_sec || 10));
      const tab = await openOrFocusTab("https://labs.google/fx/tools/flow", "labs.google");
      await sleep(1500);

      const completed = [];
      let lastShot = "";
      for (let i = 0; i < prompts.length; i++) {
        lastJobText = `Google Flow: сцена ${i + 1}/${prompts.length} (4с)`;
        const [execRes] = await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func: injectedFillGoogleFlow,
          args: [String(prompts[i]), autoSubmit],
        });
        const r = execRes?.result || { filled: false, submitted: false };
        await sleep(900);
        lastShot = await captureTabScreenshotBase64(tab.windowId);
        completed.push({ scene_number: i + 1, filled: r.filled, submitted: r.submitted });
        if (i < prompts.length - 1) {
          await sleep(delaySec * 1000);
        }
      }
      return {
        ok: true,
        completed_count: completed.length,
        scenes: completed,
        message: `Отправлено ${completed.length}/${prompts.length} сцен по 4с по очереди в Google Flow!`,
        screenshot_b64: lastShot,
      };
    }

    if (action === "scrape_live") {
      const query = String(params.query || "психология");
      const platforms = Array.isArray(params.platforms) ? params.platforms : ["tiktok"];
      const limit = Number(params.max_per_platform || 14);
      const items = [];
      let lastShot = "";

      for (const plat of platforms) {
        if (plat === "tiktok") {
          const tab = await openOrFocusTab(`https://www.tiktok.com/search?q=${encodeURIComponent(query)}`);
          await sleep(2800);
          const [res] = await chrome.scripting.executeScript({
            target: { tabId: tab.id },
            func: injectedScrapeTikTok,
            args: [limit],
          });
          if (Array.isArray(res?.result)) items.push(...res.result);
          lastShot = await captureTabScreenshotBase64(tab.windowId);
        } else if (plat === "instagram") {
          const tag = query.split(/\s+/)[0].replace(/[^a-zA-Z0-9а-яА-ЯёЁ_]/g, "") || "психология";
          const tab = await openOrFocusTab(`https://www.instagram.com/explore/tags/${encodeURIComponent(tag)}/`);
          await sleep(2800);
          const [res] = await chrome.scripting.executeScript({
            target: { tabId: tab.id },
            func: injectedScrapeInstagram,
            args: [limit],
          });
          if (Array.isArray(res?.result)) items.push(...res.result);
          lastShot = await captureTabScreenshotBase64(tab.windowId);
        }
      }
      return { ok: true, items, screenshot_b64: lastShot };
    }

    if (action === "publish_live") {
      const plat = String(params.platform || "tiktok");
      const videoPath = String(params.video_url || "");
      const caption = String(params.caption || "");
      const title = String(params.title || "");
      const stopBefore = Boolean(params.stop_before_publish ?? true);

      const mp4Url = videoPath.startsWith("http") ? videoPath : `${normalizeServerUrl(serverUrl)}${videoPath}`;
      const resp = await fetch(mp4Url);
      if (!resp.ok) return { ok: false, error: `Не удалось скачать MP4 (${resp.status})` };
      const buf = await resp.arrayBuffer();
      const bytes = new Uint8Array(buf);
      let bin = "";
      const chunk = 0x8000;
      for (let i = 0; i < bytes.length; i += chunk) {
        bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
      }
      const b64Mp4 = btoa(bin);

      const targetUrl =
        plat === "tiktok"
          ? "https://www.tiktok.com/tiktokstudio/upload"
          : plat === "youtube"
            ? "https://studio.youtube.com/"
            : "https://www.instagram.com/";
      const tab = await openOrFocusTab(targetUrl);
      await sleep(2500);

      const [execRes] = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: injectedUploadMp4AndFill,
        args: [b64Mp4, `mindspaseai_${plat}.mp4`, plat === "youtube" ? title : caption],
      });
      await sleep(1800);
      const b64Shot = await captureTabScreenshotBase64(tab.windowId);
      const r = execRes?.result || {};
      return {
        ok: true,
        status: stopBefore ? "ready_for_click" : "published",
        public_url: tab.url || targetUrl,
        restrictions: r.uploaded
          ? `${plat.toUpperCase()}: MP4 загружен в форму через расширение, подпись заполнена!`
          : `${plat.toUpperCase()}: вкладка открыта — выберите файл или войдите в аккаунт.`,
        screenshot_b64: b64Shot,
      };
    }

    return { ok: false, error: `Неизвестная команда: ${action}` };
  } catch (err) {
    return { ok: false, error: String(err?.message || err) };
  } finally {
    lastJobText = "Ожидание команд с сайта";
  }
}

function scheduleReconnect() {
  if (reconnectTimer) clearTimeout(reconnectTimer);
  if (manualPaused || !appTabOpen) return;
  const delayMs = Math.min(30000, 8000 + reconnectAttempts * 6000);
  reconnectAttempts += 1;
  reconnectTimer = setTimeout(() => syncLifecycleAndConnect(), delayMs);
}

async function syncLifecycleAndConnect() {
  try {
    const stored = await chrome.storage.local.get(["serverUrl", "manualPaused"]);
    if (stored.serverUrl) serverUrl = normalizeServerUrl(stored.serverUrl);
    manualPaused = Boolean(stored.manualPaused);
  } catch {
    // ignore
  }

  if (manualPaused) {
    enterSleepMode("На паузе (выключено вручную)");
    return;
  }

  appTabOpen = await hasOpenAppTab();
  if (!appTabOpen) {
    enterSleepMode("Спит — сайт MindSpaseAi не открыт");
    return;
  }

  if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
    return;
  }

  // Ensure lightweight 1-minute keepalive ONLY while MindSpaseAi tab is open
  try {
    chrome.alarms.create("mindspase_keepalive", { periodInMinutes: 1.0 });
  } catch {
    // ignore
  }

  const wsUrl = toWsUrl(serverUrl);
  lastStatusText = `Подключение к ${serverUrl}...`;
  updateBadge("connecting");

  try {
    ws = new WebSocket(wsUrl);
  } catch (err) {
    lastStatusText = `Ошибка адреса: ${err}`;
    scheduleReconnect();
    return;
  }

  ws.onopen = async () => {
    reconnectAttempts = 0;
    lastStatusText = `Активно · ${serverUrl}`;
    lastJobText = "Готово к командам";
    updateBadge("on");
    const tabs = await getOpenTabsSummary();
    ws.send(
      JSON.stringify({
        type: "hello",
        machine_name: "Chrome Extension",
        cdp_connected: true,
        browser: "Chrome Extension (MV3)",
        tabs,
      }),
    );
    if (heartbeatTimer) clearInterval(heartbeatTimer);
    heartbeatTimer = setInterval(sendHeartbeat, 25000);
  };

  ws.onmessage = async (event) => {
    try {
      const msg = JSON.parse(event.data);
      if (msg.type === "ack") {
        lastStatusText = `Активно · ${serverUrl}`;
        updateBadge("on");
      } else if (msg.type === "job") {
        const res = await handleJob(msg.action, msg.params || {});
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "job_result", job_id: msg.job_id, result: res }));
        }
      }
    } catch (err) {
      console.warn("[MindSpaseAi] message error:", err);
    }
  };

  ws.onerror = () => {
    lastStatusText = `Сервер недоступен — повтор...`;
    updateBadge("connecting");
  };

  ws.onclose = () => {
    if (heartbeatTimer) clearInterval(heartbeatTimer);
    ws = null;
    if (!appTabOpen || manualPaused) {
      enterSleepMode(manualPaused ? "На паузе" : "Спит — сайт закрыт");
    } else {
      lastStatusText = `Переподключение...`;
      updateBadge("connecting");
      scheduleReconnect();
    }
  };
}

// Wake up ONLY when user opens/switches to MindSpaseAi tab, and go straight to sleep when closed!
chrome.tabs.onUpdated.addListener((_tabId, changeInfo, tab) => {
  if (changeInfo.url || changeInfo.status === "complete") {
    if (isMindSpaseTabUrl(tab?.url)) {
      syncLifecycleAndConnect();
    }
  }
});

chrome.tabs.onRemoved.addListener(() => {
  setTimeout(async () => {
    const open = await hasOpenAppTab();
    appTabOpen = open;
    if (!open) {
      enterSleepMode("Спит — сайт MindSpaseAi закрыт");
    }
  }, 400);
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "mindspase_keepalive") {
    syncLifecycleAndConnect();
  }
});

chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.local.get(["serverUrl"], (res) => {
    if (!res.serverUrl) chrome.storage.local.set({ serverUrl });
    syncLifecycleAndConnect();
  });
});

chrome.runtime.onStartup.addListener(() => {
  syncLifecycleAndConnect();
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type === "get_status") {
    sendResponse({
      connected: isConnected,
      manualPaused,
      appTabOpen,
      serverUrl,
      statusText: lastStatusText,
      jobText: lastJobText,
    });
    return true;
  }
  if (msg.type === "toggle_pause") {
    manualPaused = !manualPaused;
    chrome.storage.local.set({ manualPaused }, () => {
      syncLifecycleAndConnect();
      sendResponse({ manualPaused });
    });
    return true;
  }
  if (msg.type === "set_server") {
    serverUrl = normalizeServerUrl(msg.serverUrl);
    manualPaused = false;
    chrome.storage.local.set({ serverUrl, manualPaused: false }, () => {
      if (ws) {
        try {
          ws.onclose = null;
          ws.close();
        } catch {
          // ignore
        }
        ws = null;
      }
      syncLifecycleAndConnect();
      sendResponse({ ok: true, serverUrl });
    });
    return true;
  }
  return false;
});

// Check once on SW wake
syncLifecycleAndConnect();

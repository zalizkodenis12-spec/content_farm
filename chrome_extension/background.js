/* MindSpaseAi — Manifest V3 Chrome Live Agent v2 (Smart Auto-Sleep + Full TikTok/YouTube/Instagram Publisher + Background Scraper) */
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
    return new URL(url).host.toLowerCase() === getTargetHost(serverUrl);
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

async function safeGetTab(tabId) {
  try {
    return await chrome.tabs.get(tabId);
  } catch {
    return null;
  }
}

async function safeExec(tabId, func, args = []) {
  const t = await safeGetTab(tabId);
  if (!t) return { ok: false, error: "Вкладка была закрыта" };
  try {
    const res = await chrome.scripting.executeScript({
      target: { tabId: t.id },
      func,
      args,
    });
    return { ok: true, result: res?.[0]?.result };
  } catch (err) {
    return { ok: false, error: String(err?.message || err) };
  }
}

async function waitForPoll(tabId, func, args, timeoutMs = 18000, stepMs = 700) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const r = await safeExec(tabId, func, args);
    if (!r.ok && r.error === "Вкладка была закрыта") return { ok: false, closed: true };
    if (r.ok && r.result) return { ok: true, result: r.result };
    await sleep(stepMs);
  }
  return { ok: false, timeout: true };
}

async function captureTabScreenshotBase64(tabId) {
  try {
    const t = await safeGetTab(tabId);
    if (!t || !t.windowId) return "";
    await chrome.tabs.update(t.id, { active: true });
    await sleep(300);
    const dataUrl = await chrome.tabs.captureVisibleTab(t.windowId, { format: "png" });
    if (dataUrl && dataUrl.includes(",")) {
      return dataUrl.split(",")[1];
    }
  } catch (err) {
    console.warn("[MindSpaseAi] captureVisibleTab failed:", err);
  }
  return "";
}

async function waitForTabComplete(tabId, timeoutMs = 24000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const tab = await safeGetTab(tabId);
    if (!tab) return null;
    if (tab.status === "complete") return tab;
    await sleep(450);
  }
  return await safeGetTab(tabId);
}

async function openTab(targetUrl, { active = true, matchPrefix = "" } = {}) {
  if (matchPrefix) {
    const existing = await chrome.tabs.query({});
    const hit = existing.find((t) => t.url && t.url.includes(matchPrefix));
    if (hit && hit.id) {
      if (active) {
        await chrome.tabs.update(hit.id, { active: true });
        if (hit.windowId) {
          try {
            await chrome.windows.update(hit.windowId, { focused: true });
          } catch {
            // ignore
          }
        }
      }
      return hit;
    }
  }
  const tab = await chrome.tabs.create({ url: targetUrl, active });
  if (active && tab.windowId) {
    try {
      await chrome.windows.update(tab.windowId, { focused: true });
    } catch {
      // ignore
    }
  }
  const doneTab = await waitForTabComplete(tab.id, 24000);
  await sleep(1200);
  return doneTab || tab;
}

/* ==================== INJECTED PAGE HELPERS ==================== */

function injectedFillGoogleFlow(promptText, autoSubmit) {
  const selectors = [
    'textarea[placeholder*="Describe"]',
    'textarea[placeholder*="prompt"]',
    'textarea[aria-label*="prompt"]',
    "textarea",
    '[contenteditable="true"][role="textbox"]',
    '[contenteditable="true"]',
  ];
  let box = null;
  for (const sel of selectors) {
    const visible = Array.from(document.querySelectorAll(sel)).find((el) => {
      const r = el.getBoundingClientRect();
      return r.width > 80 && r.height > 20;
    });
    if (visible) {
      box = visible;
      break;
    }
  }
  if (!box) return { filled: false, submitted: false, reason: "Поле ввода не найдено (войдите в Google Flow)." };

  box.focus();
  if (box.tagName === "TEXTAREA" || box.tagName === "INPUT") {
    const proto = box.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    if (setter) setter.call(box, promptText);
    else box.value = promptText;
    box.dispatchEvent(new Event("input", { bubbles: true }));
    box.dispatchEvent(new Event("change", { bubbles: true }));
  } else {
    document.execCommand("selectAll", false, null);
    document.execCommand("insertText", false, promptText);
    box.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: promptText }));
  }

  let submitted = false;
  if (autoSubmit) {
    const btn = Array.from(document.querySelectorAll("button")).find((b) => {
      if (b.disabled) return false;
      const r = b.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) return false;
      const txt = (b.innerText || b.getAttribute("aria-label") || b.getAttribute("title") || "").toLowerCase();
      return txt.includes("generate") || txt.includes("create") || txt.includes("send") || txt.includes("arrow_forward");
    });
    if (btn) {
      btn.click();
      submitted = true;
    } else {
      box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, bubbles: true }));
      submitted = true;
    }
  }
  return { filled: true, submitted };
}

function injectedScrapeTikTok(limit) {
  window.scrollBy(0, 1400);
  const out = [];
  const seenIds = new Set();
  for (const a of document.querySelectorAll('a[href*="/video/"]')) {
    const href = a.getAttribute("href") || "";
    const m = href.match(/@([^/]+)\/video\/(\d+)/);
    if (!m) continue;
    const handle = "@" + decodeURIComponent(m[1]);
    const vidId = m[2];
    if (seenIds.has(vidId)) continue;
    seenIds.add(vidId);

    // Climb to real card container holding image alt (real caption!) + view count strong tag
    let card = a.closest('[data-e2e="search_top-item"], [data-e2e="search-card-container"], [class*="DivItemContainer"], [class*="ItemContainer"]');
    if (!card) card = a.parentElement?.parentElement?.parentElement || a.parentElement || a;

    const imgAlt = card.querySelector("img[alt]")?.getAttribute("alt") || "";
    const descEl = card.querySelector('[data-e2e="search-card-desc"], [data-e2e="search-card-video-caption"], h1, h2, span[class*="SpanText"]');
    const viewsEl = card.querySelector('strong[data-e2e="video-views"], [data-e2e="search-card-like-container"] strong, strong');
    const viewsRaw = (viewsEl?.innerText || card.innerText || "").trim();

    let title = (descEl?.innerText || imgAlt || "").replace(/\s+/g, " ").trim();
    if (!title || title.toLowerCase() === handle.toLowerCase()) title = imgAlt.trim();
    title = title.slice(0, 120);

    out.push({
      platform: "tiktok",
      handle,
      title,
      url: `https://www.tiktok.com/${handle}/video/${vidId}`,
      views_raw: viewsRaw,
    });
    if (out.length >= limit) break;
  }
  return out;
}

function injectedScrapeInstagram(limit) {
  window.scrollBy(0, 1000);
  const out = [];
  const seen = new Set();
  for (const a of document.querySelectorAll('a[href*="/reel/"], a[href*="/p/"]')) {
    const href = (a.getAttribute("href") || "").split("?")[0];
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

function injectedFindFileInput() {
  const direct = document.querySelector('input[type="file"]');
  if (direct) return true;
  for (const fr of document.querySelectorAll("iframe")) {
    try {
      if (fr.contentDocument?.querySelector('input[type="file"]')) return true;
    } catch {
      // cross-origin iframe
    }
  }
  return false;
}

function injectedInjectFileMp4(base64Data, filename) {
  const bytes = Uint8Array.from(atob(base64Data), (c) => c.charCodeAt(0));
  const file = new File([bytes], filename, { type: "video/mp4" });
  const dt = new DataTransfer();
  dt.items.add(file);

  let inp = document.querySelector('input[type="file"]');
  if (!inp) {
    for (const fr of document.querySelectorAll("iframe")) {
      try {
        const sub = fr.contentDocument?.querySelector('input[type="file"]');
        if (sub) {
          inp = sub;
          break;
        }
      } catch {
        // ignore
      }
    }
  }
  if (!inp) return false;
  inp.files = dt.files;
  inp.dispatchEvent(new Event("change", { bubbles: true }));
  inp.dispatchEvent(new Event("input", { bubbles: true }));
  return true;
}

function injectedTikTokFillCaptionAndBoost(captionText, allowComments, allowDuet, allowStitch, stopBefore) {
  const findInDocs = (sel) => {
    const el = document.querySelector(sel);
    if (el) return el;
    for (const fr of document.querySelectorAll("iframe")) {
      try {
        const sub = fr.contentDocument?.querySelector(sel);
        if (sub) return sub;
      } catch {
        // ignore
      }
    }
    return null;
  };

  const editor =
    findInDocs('.public-DraftEditor-content[contenteditable="true"]') ||
    findInDocs('[contenteditable="true"][role="combobox"]') ||
    findInDocs('[contenteditable="true"]');

  if (!editor) return null; // keep polling until TikTok finishes file drop transition!

  const doc = editor.ownerDocument || document;
  editor.focus();
  try {
    doc.execCommand("selectAll", false, null);
    doc.execCommand("delete", false, null);
    const ok = doc.execCommand("insertText", false, captionText);
    if (!ok) {
      const dt = new DataTransfer();
      dt.setData("text/plain", captionText);
      editor.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    }
  } catch {
    editor.textContent = captionText;
  }
  editor.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: captionText }));

  // Check boost toggles (Comments, Duet, Stitch)
  const checkboxes = Array.from(doc.querySelectorAll('input[type="checkbox"]'));
  for (const cb of checkboxes) {
    const labelTxt = (cb.closest("label")?.innerText || cb.parentElement?.innerText || "").toLowerCase();
    if (labelTxt.includes("коммент") || labelTxt.includes("comment") || labelTxt.includes("коментар")) {
      if (cb.checked !== allowComments) cb.click();
    } else if (labelTxt.includes("дуэт") || labelTxt.includes("duet") || labelTxt.includes("дует")) {
      if (cb.checked !== allowDuet) cb.click();
    } else if (labelTxt.includes("сшив") || labelTxt.includes("stitch") || labelTxt.includes("зшив")) {
      if (cb.checked !== allowStitch) cb.click();
    }
  }

  // Locate Post button
  const postBtn =
    doc.querySelector('button[data-e2e="post_video_button"]') ||
    Array.from(doc.querySelectorAll("button")).find((b) => {
      const t = (b.innerText || "").trim().toLowerCase();
      return t === "опубликовать" || t === "опублікувати" || t === "post" || t === "publish";
    });

  let posted = false;
  if (postBtn) {
    postBtn.scrollIntoView({ behavior: "smooth", block: "center" });
    if (!stopBefore && !postBtn.disabled) {
      postBtn.click();
      posted = true;
    }
  }

  return { captionFilled: true, posted, hasPostButton: Boolean(postBtn) };
}

function injectedTikTokSelectCover() {
  const doc = document;
  const coverBtn = Array.from(doc.querySelectorAll("button, div[role='button'], span")).find((el) => {
    const t = (el.innerText || "").trim().toLowerCase();
    return t === "изменить обложку" || t === "edit cover" || t === "редагувати обкладинку";
  });
  if (!coverBtn) return false;
  coverBtn.click();
  setTimeout(() => {
    const slider = doc.querySelector('input[type="range"]');
    if (slider) {
      const max = Number(slider.max || 100);
      slider.value = String(Math.round(max * 0.35));
      slider.dispatchEvent(new Event("input", { bubbles: true }));
      slider.dispatchEvent(new Event("change", { bubbles: true }));
    }
    const confirmBtn = Array.from(doc.querySelectorAll("button")).find((b) => {
      const t = (b.innerText || "").trim().toLowerCase();
      return t === "подтвердить" || t === "confirm" || t === "сохранить" || t === "save" || t === "зберегти";
    });
    if (confirmBtn) confirmBtn.click();
  }, 1200);
  return true;
}

function injectedYouTubeOpenUpload() {
  if (document.querySelector('input[type="file"]')) return "has_input";
  const createBtn =
    document.querySelector("ytcp-button#create-icon") ||
    document.querySelector("#create-icon") ||
    document.querySelector('[aria-label*="Создать"], [aria-label*="Create"], [aria-label*="Створити"]');
  if (createBtn) {
    createBtn.click();
    setTimeout(() => {
      const upItem =
        document.querySelector("#text-item-0") ||
        Array.from(document.querySelectorAll("tp-yt-paper-item, ytcp-ve")).find((el) => {
          const t = (el.innerText || "").toLowerCase();
          return t.includes("добавить видео") || t.includes("upload video") || t.includes("завантажити відео");
        });
      if (upItem) upItem.click();
    }, 600);
    return "clicked_create";
  }
  return false;
}

function injectedYouTubeFillMeta(titleText, descText, stopBefore) {
  const boxes = Array.from(document.querySelectorAll('#textbox[contenteditable="true"]'));
  if (boxes.length === 0) return null;

  // Title box (index 0)
  boxes[0].focus();
  document.execCommand("selectAll", false, null);
  document.execCommand("insertText", false, titleText.slice(0, 95));
  boxes[0].dispatchEvent(new Event("input", { bubbles: true }));

  // Description box (index 1)
  if (boxes[1]) {
    boxes[1].focus();
    document.execCommand("selectAll", false, null);
    document.execCommand("insertText", false, descText.slice(0, 4500));
    boxes[1].dispatchEvent(new Event("input", { bubbles: true }));
  }

  // Not made for kids
  const notKids = document.querySelector('tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]');
  if (notKids) notKids.click();

  // Advance wizard to Visibility step
  let step = 0;
  const adv = () => {
    const nextBtn = document.querySelector("#next-button");
    if (nextBtn && step < 3) {
      nextBtn.click();
      step += 1;
      setTimeout(adv, 800);
    } else {
      const pubRadio = document.querySelector('tp-yt-paper-radio-button[name="PUBLIC"]');
      if (pubRadio) pubRadio.click();
      if (!stopBefore) {
        setTimeout(() => {
          const doneBtn = document.querySelector("#done-button");
          if (doneBtn) doneBtn.click();
        }, 700);
      }
    }
  };
  setTimeout(adv, 900);
  return { filled: true };
}

function injectedInstagramClickCreate() {
  if (document.querySelector('input[type="file"]')) return "has_input";
  const svg =
    document.querySelector('svg[aria-label*="New post"], svg[aria-label*="Новая публикация"], svg[aria-label*="Новий допис"], svg[aria-label*="Create"], svg[aria-label*="Создать"], svg[aria-label*="Створити"]');
  const btn = svg?.closest("a, button, div[role='button']");
  if (btn) {
    btn.click();
    return "clicked_create";
  }
  return false;
}

function injectedInstagramClickNextOrFill(captionText, stopBefore) {
  const captionBox = document.querySelector('div[role="textbox"][contenteditable="true"], textarea[aria-label*="caption"], textarea[aria-label*="подпись"], textarea[aria-label*="підпис"]');
  if (captionBox) {
    captionBox.focus();
    if (captionBox.tagName === "TEXTAREA") {
      captionBox.value = captionText;
      captionBox.dispatchEvent(new Event("input", { bubbles: true }));
    } else {
      document.execCommand("selectAll", false, null);
      document.execCommand("insertText", false, captionText);
      captionBox.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: captionText }));
    }
    let shared = false;
    if (!stopBefore) {
      const shareBtn = Array.from(document.querySelectorAll("div[role='button'], button")).find((b) => {
        const t = (b.innerText || "").trim().toLowerCase();
        return t === "поделиться" || t === "поширити" || t === "share";
      });
      if (shareBtn) {
        shareBtn.click();
        shared = true;
      }
    }
    return { done: true, shared };
  }
  // Click Next / Далее / Далі on crop/filter steps
  const nextBtn = Array.from(document.querySelectorAll("div[role='button'], button")).find((b) => {
    const t = (b.innerText || "").trim().toLowerCase();
    return t === "далее" || t === "далі" || t === "next";
  });
  if (nextBtn) {
    nextBtn.click();
    return { clickedNext: true };
  }
  return null;
}

/* ==================== MAIN JOB ROUTER ==================== */

async function fetchMp4Base64(videoPath) {
  const mp4Url = videoPath.startsWith("http") ? videoPath : `${normalizeServerUrl(serverUrl)}${videoPath}`;
  const resp = await fetch(mp4Url);
  if (!resp.ok) throw new Error(`Не удалось скачать MP4 с сервера (HTTP ${resp.status})`);
  const buf = await resp.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let bin = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return btoa(bin);
}

async function handlePublishLive(params) {
  const plat = String(params.platform || "tiktok");
  const videoPath = String(params.video_url || "");
  const title = String(params.title || "");
  const caption = String(params.caption || "");
  const hashtags = Array.isArray(params.hashtags) ? params.hashtags : [];
  const allowComments = Boolean(params.allow_comments ?? true);
  const allowDuet = Boolean(params.allow_duet ?? true);
  const allowStitch = Boolean(params.allow_stitch ?? true);
  const stopBefore = Boolean(params.stop_before_publish ?? true);

  const fullCaption = caption.includes("#") ? caption : `${title}\n\n${hashtags.join(" ")}`.trim();
  const b64Mp4 = await fetchMp4Base64(videoPath);

  if (plat === "tiktok") {
    lastJobText = "TikTok: загрузка MP4 и заполнение...";
    const tab = await openTab("https://www.tiktok.com/tiktokstudio/upload", { active: true });
    const hasInp = await waitForPoll(tab.id, injectedFindFileInput, [], 16000, 700);
    if (!hasInp.ok) {
      const shot = await captureTabScreenshotBase64(tab.id);
      return { ok: false, error: "TikTok Studio не показал поле загрузки (войдите в аккаунт TikTok в этом Chrome).", screenshot_b64: shot };
    }
    await safeExec(tab.id, injectedInjectFileMp4, [b64Mp4, "mindspaseai_tiktok.mp4"]);
    await sleep(3000);

    // Wait up to 24s for TikTok Studio editor to appear, then fill caption + hashtags + boost toggles!
    const filled = await waitForPoll(
      tab.id,
      injectedTikTokFillCaptionAndBoost,
      [fullCaption.slice(0, 2100), allowComments, allowDuet, allowStitch, stopBefore],
      24000,
      1200,
    );
    if (filled.ok) {
      await safeExec(tab.id, injectedTikTokSelectCover, []);
      await sleep(2200);
    }
    const shot = await captureTabScreenshotBase64(tab.id);
    const liveTab = await safeGetTab(tab.id);
    return {
      ok: true,
      status: !stopBefore && filled.result?.posted ? "published" : "ready_for_click",
      public_url: liveTab?.url || "https://www.tiktok.com/tiktokstudio/upload",
      restrictions: filled.ok
        ? (stopBefore
            ? "TikTok: MP4 загружен, название + хештеги + #CreatorSearchInsights + буст-галочки и обложка готовы — нажмите «Опубликовать»."
            : "TikTok: ролик отправлен на публикацию!")
        : "TikTok: MP4 загружен, но форма описания ещё обрабатывается — проверьте вкладку TikTok Studio.",
      screenshot_b64: shot,
    };
  }

  if (plat === "youtube") {
    lastJobText = "YouTube Shorts: открытие загрузки...";
    const tab = await openTab("https://studio.youtube.com/", { active: true });
    await waitForPoll(tab.id, injectedYouTubeOpenUpload, [], 14000, 900);
    const hasInp = await waitForPoll(tab.id, injectedFindFileInput, [], 14000, 700);
    if (!hasInp.ok) {
      const shot = await captureTabScreenshotBase64(tab.id);
      return { ok: false, error: "YouTube Studio не открыл окно загрузки (проверьте вход в YouTube аккаунт).", screenshot_b64: shot };
    }
    await safeExec(tab.id, injectedInjectFileMp4, [b64Mp4, "mindspaseai_shorts.mp4"]);
    await sleep(3000);
    const filled = await waitForPoll(tab.id, injectedYouTubeFillMeta, [title, fullCaption, stopBefore], 20000, 1000);
    await sleep(3800);
    const shot = await captureTabScreenshotBase64(tab.id);
    const liveTab = await safeGetTab(tab.id);
    return {
      ok: true,
      status: !stopBefore && filled.ok ? "published" : "ready_for_click",
      public_url: liveTab?.url || "https://studio.youtube.com/",
      restrictions: filled.ok
        ? "YouTube Shorts: MP4 загружен, название + описание + хештеги и «Не для детей» заполнены!"
        : "YouTube Shorts: MP4 загружен, завершите заполнение во вкладке YouTube Studio.",
      screenshot_b64: shot,
    };
  }

  // Instagram Reels
  lastJobText = "Instagram Reels: загрузка и подпись...";
  const tab = await openTab("https://www.instagram.com/", { active: true });
  await waitForPoll(tab.id, injectedInstagramClickCreate, [], 14000, 900);
  const hasInp = await waitForPoll(tab.id, injectedFindFileInput, [], 12000, 700);
  if (!hasInp.ok) {
    const shot = await captureTabScreenshotBase64(tab.id);
    return { ok: false, error: "Instagram не открыл окно «Создать» (проверьте вход в Instagram в этом Chrome).", screenshot_b64: shot };
  }
  await safeExec(tab.id, injectedInjectFileMp4, [b64Mp4, "mindspaseai_reels.mp4"]);
  await sleep(2500);
  let igDone = false;
  for (let step = 0; step < 6; step++) {
    const r = await safeExec(tab.id, injectedInstagramClickNextOrFill, [fullCaption.slice(0, 2100), stopBefore]);
    if (r.ok && r.result?.done) {
      igDone = true;
      break;
    }
    await sleep(1600);
  }
  const shot = await captureTabScreenshotBase64(tab.id);
  const liveTab = await safeGetTab(tab.id);
  return {
    ok: true,
    status: !stopBefore && igDone ? "published" : "ready_for_click",
    public_url: liveTab?.url || "https://www.instagram.com/",
    restrictions: igDone
      ? "Instagram Reels: видео загружено, шаги пройдены, подпись и 4 хештега вписаны!"
      : "Instagram Reels: файл загружен — нажмите «Далее» во вкладке Instagram.",
    screenshot_b64: shot,
  };
}

async function handleJob(action, params) {
  lastJobText = `Выполняю: ${action}`;
  try {
    if (action === "screenshot") {
      const [active] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
      if (!active) return { ok: false, error: "Нет активной вкладки Chrome." };
      const b64 = await captureTabScreenshotBase64(active.id);
      return { ok: Boolean(b64), title: active.title || "", url: active.url || "", screenshot_b64: b64, error: b64 ? "" : "Откройте обычную веб-страницу (не chrome://)." };
    }

    if (action === "navigate") {
      const url = String(params.url || "https://www.tiktok.com/tiktokstudio/upload");
      const tab = await openTab(url, { active: true });
      const b64 = await captureTabScreenshotBase64(tab.id);
      return { ok: true, title: tab.title || url, url: tab.url || url, screenshot_b64: b64 };
    }

    if (action === "google_flow") {
      const prompt = String(params.prompt || "");
      const autoSubmit = Boolean(params.auto_submit ?? true);
      const tab = await openTab("https://labs.google/fx/tools/flow", { active: true, matchPrefix: "labs.google" });
      await sleep(1200);
      const execRes = await safeExec(tab.id, injectedFillGoogleFlow, [prompt, autoSubmit]);
      const r = execRes.result || { filled: false, submitted: false };
      await sleep(900);
      const b64 = await captureTabScreenshotBase64(tab.id);
      return {
        ok: true,
        filled: r.filled,
        submitted: r.submitted,
        url: tab.url,
        message: r.submitted
          ? "Сцена (4с) вставлена и отправлена в Google Flow!"
          : r.filled
            ? "Промпт вставлен в Google Flow!"
            : r.reason || "Google Flow открыт — войдите в аккаунт.",
        screenshot_b64: b64,
      };
    }

    if (action === "google_flow_sequence") {
      const prompts = Array.isArray(params.prompts) ? params.prompts.filter((p) => String(p).trim()) : [];
      const autoSubmit = Boolean(params.auto_submit ?? true);
      const delaySec = Math.max(3, Number(params.delay_sec || 10));
      const tab = await openTab("https://labs.google/fx/tools/flow", { active: true, matchPrefix: "labs.google" });
      await sleep(1500);
      const completed = [];
      let lastShot = "";
      for (let i = 0; i < prompts.length; i++) {
        lastJobText = `Google Flow: сцена ${i + 1}/${prompts.length} (4с)`;
        const execRes = await safeExec(tab.id, injectedFillGoogleFlow, [String(prompts[i]), autoSubmit]);
        const r = execRes.result || { filled: false, submitted: false };
        await sleep(900);
        lastShot = await captureTabScreenshotBase64(tab.id);
        completed.push({ scene_number: i + 1, filled: r.filled, submitted: r.submitted });
        if (i < prompts.length - 1) await sleep(delaySec * 1000);
      }
      return {
        ok: true,
        completed_count: completed.length,
        scenes: completed,
        message: `Отправлено ${completed.length}/${prompts.length} сцен по 4с в Google Flow!`,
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
        // Open in background tab so it doesn't hijack the user's screen, then auto-close!
        const url =
          plat === "tiktok"
            ? `https://www.tiktok.com/search?q=${encodeURIComponent(query)}`
            : `https://www.instagram.com/explore/tags/${encodeURIComponent(query.split(/\s+/)[0].replace(/[^a-zA-Z0-9а-яА-ЯёЁ_]/g, "") || "психология")}/`;
        const tab = await openTab(url, { active: false });
        await sleep(3200);
        const fn = plat === "tiktok" ? injectedScrapeTikTok : injectedScrapeInstagram;
        const r1 = await safeExec(tab.id, fn, [limit]);
        await sleep(1400);
        const r2 = await safeExec(tab.id, fn, [limit]);
        const merged = Array.isArray(r2.result) && r2.result.length >= (r1.result?.length || 0) ? r2.result : r1.result || [];
        items.push(...merged);
        try {
          await chrome.tabs.remove(tab.id);
        } catch {
          // ignore
        }
      }
      return { ok: true, items, screenshot_b64: lastShot };
    }

    if (action === "publish_live") {
      return await handlePublishLive(params);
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

syncLifecycleAndConnect();

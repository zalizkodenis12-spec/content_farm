const badge = document.getElementById("badge");
const statusText = document.getElementById("statusText");
const jobText = document.getElementById("jobText");
const serverInput = document.getElementById("serverInput");
const saveBtn = document.getElementById("saveBtn");
const presetRender = document.getElementById("presetRender");
const presetLocal = document.getElementById("presetLocal");
const openSiteBtn = document.getElementById("openSiteBtn");
const openFlowBtn = document.getElementById("openFlowBtn");

function refreshStatus() {
  chrome.runtime.sendMessage({ type: "get_status" }, (res) => {
    if (!res) return;
    badge.textContent = res.connected ? "Подключено" : "Ожидание";
    badge.className = res.connected ? "badge on" : "badge";
    statusText.textContent = res.statusText || "Готово";
    jobText.textContent = res.jobText || "";
    if (!serverInput.value && res.serverUrl) {
      serverInput.value = res.serverUrl;
    }
  });
}

saveBtn.addEventListener("click", () => {
  const url = serverInput.value.trim();
  chrome.runtime.sendMessage({ type: "set_server", serverUrl: url }, () => {
    statusText.textContent = "Подключение...";
    setTimeout(refreshStatus, 900);
  });
});

presetRender.addEventListener("click", () => {
  serverInput.value = "https://content-farm.onrender.com";
  saveBtn.click();
});

presetLocal.addEventListener("click", () => {
  serverInput.value = "http://127.0.0.1:8000";
  saveBtn.click();
});

openSiteBtn.addEventListener("click", () => {
  const url = serverInput.value.trim() || "https://content-farm.onrender.com";
  chrome.tabs.create({ url });
});

openFlowBtn.addEventListener("click", () => {
  chrome.tabs.create({ url: "https://labs.google/fx/tools/flow" });
});

refreshStatus();
setInterval(refreshStatus, 2500);

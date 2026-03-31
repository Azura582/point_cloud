const fileInput = document.getElementById("fileInput");
const uploadBtn = document.getElementById("uploadBtn");
const fileInfo = document.getElementById("fileInfo");
const startPointBtn = document.getElementById("startPointBtn");
const openRealBtn = document.getElementById("openRealBtn");
const statusEl = document.getElementById("status");
let isUploading = false;
let isStartingPointMode = false;
let isStartingRenderMode = false;

function setStatus(msg, isError = false) {
  statusEl.textContent = msg;
  statusEl.classList.toggle("error", isError);
}

function openPendingTab() {
  const tab = window.open("about:blank", "_blank");
  return tab || null;
}

async function api(path, method = "GET", body = null) {
  const options = { method, headers: {} };
  if (body) {
    options.body = body;
  }
  const resp = await fetch(path, options);
  const data = await resp.json();
  if (!resp.ok || !data.ok) {
    const detail = data.details ? `\n${data.details}` : "";
    throw new Error((data.error || `请求失败: ${resp.status}`) + detail);
  }
  return data;
}

uploadBtn.addEventListener("click", async () => {
  if (isUploading) {
    return;
  }
  try {
    isUploading = true;
    uploadBtn.disabled = true;
    const file = fileInput.files?.[0];
    if (!file) {
      setStatus("请先选择文件", true);
      return;
    }

    const form = new FormData();
    form.append("file", file);
    setStatus("正在上传...");
    const data = await api("/api/upload", "POST", form);
    fileInfo.textContent = `已上传: ${data.filename}`;
    setStatus("上传成功，可切换模式");
  } catch (err) {
    setStatus(err.message, true);
  } finally {
    isUploading = false;
    uploadBtn.disabled = false;
  }
});

startPointBtn.addEventListener("click", async () => {
  if (isStartingPointMode) {
    return;
  }
  const pendingTab = openPendingTab();
  try {
    isStartingPointMode = true;
    startPointBtn.disabled = true;
    setStatus("正在启动点云模式（大文件可能需要几秒）...");
    const data = await api("/api/point-mode/start", "POST");
    if (pendingTab) {
      pendingTab.location.href = data.viewer_url;
    } else {
      window.open(data.viewer_url, "_blank", "noopener,noreferrer");
    }
    setStatus(`已跳转点云模式页面: ${data.viewer_url}`);
  } catch (err) {
    if (pendingTab && !pendingTab.closed) {
      pendingTab.close();
    }
    setStatus(err.message, true);
  } finally {
    isStartingPointMode = false;
    startPointBtn.disabled = false;
  }
});

openRealBtn.addEventListener("click", async () => {
  if (isStartingRenderMode) {
    return;
  }
  const pendingTab = openPendingTab();
  try {
    isStartingRenderMode = true;
    openRealBtn.disabled = true;
    setStatus("正在生成渲染自动加载链接...");
    const data = await api("/api/render-mode/start", "POST");
    if (pendingTab) {
      pendingTab.location.href = data.render_url;
    } else {
      window.open(data.render_url, "_blank", "noopener,noreferrer");
    }
    setStatus("已打开渲染页面并自动带入文件 URL。若未自动加载，请看下方错误提示。");
  } catch (err) {
    if (pendingTab && !pendingTab.closed) {
      pendingTab.location.href = window.__SPLAT_URL__;
    } else {
      window.open(window.__SPLAT_URL__, "_blank", "noopener,noreferrer");
    }
    setStatus(`渲染自动加载失败，已回退到手动模式。\n${err.message}`, true);
  } finally {
    isStartingRenderMode = false;
    openRealBtn.disabled = false;
  }
});

(async function init() {
  try {
    const data = await api("/api/status");
    if (data.last_file) {
      fileInfo.textContent = `最近文件: ${data.last_file}`;
    }
  } catch {
    setStatus("初始化状态读取失败", true);
  }
})();

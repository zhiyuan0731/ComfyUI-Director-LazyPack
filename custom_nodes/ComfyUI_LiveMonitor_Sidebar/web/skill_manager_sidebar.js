import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { langBtnLabel, langBtnTip, onLangChange, toggleLang, tr } from "./i18n_helper.js";

const STYLE_ID = "comfy-skills-sidebar-style";
let cachedActiveCount = 0;

function injectSkillSidebarStyles() {
  if (document.getElementById(STYLE_ID)) return;
  const style = document.createElement("style");
  style.id = STYLE_ID;
  style.textContent = `
    .csk-root {
      display: flex;
      flex-direction: column;
      height: 100%;
      box-sizing: border-box;
      padding: 14px;
      gap: 12px;
      color: var(--fg-color, #f1f5f9);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
      user-select: none;
      overflow-y: auto;
    }
    .csk-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .csk-title {
      font-size: 15px;
      font-weight: 700;
      letter-spacing: 0.2px;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .csk-hdr-btns {
      display: flex;
      align-items: center;
      gap: 5px;
    }
    .csk-icon-btn {
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid rgba(255, 255, 255, 0.12);
      color: inherit;
      border-radius: 7px;
      padding: 4px 8px;
      font-size: 12px;
      cursor: pointer;
    }
    .csk-icon-btn:hover {
      background: rgba(255, 255, 255, 0.14);
    }
    .csk-quota {
      background: rgba(30, 41, 59, 0.55);
      border: 1px solid rgba(148, 163, 184, 0.18);
      border-radius: 10px;
      padding: 9px 11px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      font-size: 12px;
    }
    .csk-quota-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      color: #cbd5e1;
    }
    .csk-bar-bg {
      height: 5px;
      background: rgba(255, 255, 255, 0.08);
      border-radius: 999px;
      overflow: hidden;
    }
    .csk-bar-fill {
      height: 100%;
      background: linear-gradient(90deg, #3b82f6, #22c55e);
      border-radius: 999px;
      transition: width 0.2s ease;
    }
    .csk-dropzone {
      border: 1.5px dashed rgba(96, 165, 250, 0.45);
      background: rgba(15, 23, 42, 0.45);
      border-radius: 11px;
      padding: 12px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 9px;
      text-align: center;
      transition: border-color 0.15s ease, background 0.15s ease;
    }
    .csk-dropzone.dragover {
      border-color: #38bdf8;
      background: rgba(56, 189, 248, 0.12);
    }
    .csk-drop-hint {
      font-size: 12px;
      color: #94a3b8;
      line-height: 1.45;
    }
    .csk-btn-row {
      display: flex;
      gap: 8px;
      width: 100%;
    }
    .csk-upload-btn {
      flex: 1;
      background: rgba(59, 130, 246, 0.18);
      border: 1px solid rgba(96, 165, 250, 0.4);
      color: #e2e8f0;
      border-radius: 8px;
      padding: 6px 8px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: background 0.15s ease;
      white-space: nowrap;
    }
    .csk-upload-btn:hover:not(:disabled) {
      background: rgba(59, 130, 246, 0.32);
    }
    .csk-upload-btn:disabled {
      opacity: 0.5;
      cursor: wait;
    }
    .csk-banner {
      font-size: 12px;
      padding: 8px 10px;
      border-radius: 8px;
      line-height: 1.45;
      display: none;
      word-break: break-word;
    }
    .csk-banner.ok {
      display: block;
      background: rgba(34, 197, 94, 0.14);
      border: 1px solid rgba(34, 197, 94, 0.38);
      color: #bbf7d0;
    }
    .csk-banner.err {
      display: block;
      background: rgba(239, 68, 68, 0.15);
      border: 1px solid rgba(239, 68, 68, 0.42);
      color: #fecaca;
    }
    .csk-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .csk-empty {
      padding: 22px 10px;
      text-align: center;
      font-size: 12px;
      color: #64748b;
    }
    .csk-card {
      background: rgba(30, 41, 59, 0.48);
      border: 1px solid rgba(148, 163, 184, 0.16);
      border-radius: 10px;
      padding: 10px 11px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      transition: border-color 0.15s ease, opacity 0.15s ease;
    }
    .csk-card.active {
      border-color: rgba(34, 197, 94, 0.4);
      background: rgba(22, 33, 46, 0.68);
    }
    .csk-card.inactive {
      opacity: 0.78;
    }
    .csk-card-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .csk-name-wrap {
      display: flex;
      align-items: center;
      gap: 7px;
      min-width: 0;
      flex: 1;
    }
    .csk-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      flex-shrink: 0;
      background: #64748b;
    }
    .csk-dot.live {
      background: #22c55e;
      box-shadow: 0 0 7px rgba(34, 197, 94, 0.8);
    }
    .csk-dot.warn {
      background: #f59e0b;
    }
    .csk-name {
      font-size: 13px;
      font-weight: 600;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .csk-actions {
      display: flex;
      align-items: center;
      gap: 7px;
      flex-shrink: 0;
    }
    .csk-switch {
      position: relative;
      width: 34px;
      height: 19px;
      background: rgba(100, 116, 139, 0.45);
      border-radius: 999px;
      border: none;
      cursor: pointer;
      padding: 0;
      transition: background 0.18s ease;
    }
    .csk-switch.on {
      background: #22c55e;
    }
    .csk-switch::after {
      content: "";
      position: absolute;
      top: 2px;
      left: 2px;
      width: 15px;
      height: 15px;
      background: #fff;
      border-radius: 50%;
      transition: transform 0.18s ease;
    }
    .csk-switch.on::after {
      transform: translateX(15px);
    }
    .csk-switch:disabled {
      opacity: 0.45;
      cursor: wait;
    }
    .csk-del-btn {
      background: transparent;
      border: 1px solid rgba(255, 255, 255, 0.1);
      color: #94a3b8;
      border-radius: 6px;
      padding: 2px 6px;
      font-size: 11px;
      cursor: pointer;
    }
    .csk-del-btn:hover {
      color: #fca5a5;
      border-color: rgba(239, 68, 68, 0.45);
      background: rgba(239, 68, 68, 0.12);
    }
    .csk-del-btn.confirm {
      color: #fecaca;
      border-color: #ef4444;
      background: rgba(239, 68, 68, 0.28);
      font-weight: 600;
    }
    .csk-desc {
      font-size: 11.5px;
      color: #94a3b8;
      line-height: 1.42;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
      user-select: text;
    }
    .csk-meta {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      font-size: 11px;
      color: #64748b;
    }
    .csk-tag {
      background: rgba(255, 255, 255, 0.05);
      padding: 1px 6px;
      border-radius: 5px;
    }
    .csk-tag.live {
      color: #86efac;
      background: rgba(34, 197, 94, 0.12);
    }
    .csk-tag.split {
      color: #93c5fd;
      background: rgba(59, 130, 246, 0.14);
    }
  `;
  document.head.appendChild(style);
}

async function readAllDirectoryEntries(dirReader) {
  const all = [];
  while (true) {
    const batch = await new Promise((resolve, reject) => {
      dirReader.readEntries(resolve, reject);
    });
    if (!batch || batch.length === 0) break;
    all.push(...batch);
  }
  return all;
}

async function collectDroppedEntryFiles(entry, prefix = "") {
  if (!entry) return [];
  if (entry.isFile) {
    const file = await new Promise((resolve, reject) => entry.file(resolve, reject));
    const rel = prefix ? `${prefix}/${file.name}` : file.name;
    return [{ file, relPath: rel }];
  }
  if (entry.isDirectory) {
    const reader = entry.createReader();
    const children = await readAllDirectoryEntries(reader);
    const nextPrefix = prefix ? `${prefix}/${entry.name}` : entry.name;
    const out = [];
    for (const child of children) {
      const sub = await collectDroppedEntryFiles(child, nextPrefix);
      out.push(...sub);
    }
    return out;
  }
  return [];
}

async function extractDroppedItems(dataTransfer) {
  const items = Array.from(dataTransfer.items || []);
  const entries = items
    .map((it) => (typeof it.webkitGetAsEntry === "function" ? it.webkitGetAsEntry() : null))
    .filter(Boolean);

  if (entries.length > 0) {
    const collected = [];
    for (const entry of entries) {
      const sub = await collectDroppedEntryFiles(entry, "");
      collected.push(...sub);
    }
    if (collected.length > 0) return collected;
  }

  return Array.from(dataTransfer.files || []).map((file) => ({
    file,
    relPath: file.webkitRelativePath || file.name,
  }));
}

function formatKB(bytes) {
  return `${(Number(bytes || 0) / 1024).toFixed(1)} KB`;
}

let activePanelCleanup = null;

function renderSkillsPanel(container) {
  if (activePanelCleanup) {
    activePanelCleanup();
    activePanelCleanup = null;
  }
  injectSkillSidebarStyles();
  container.innerHTML = "";

  const root = document.createElement("div");
  root.className = "csk-root";

  root.innerHTML = `
    <div class="csk-header">
      <div class="csk-title" data-role="title"></div>
      <div class="csk-hdr-btns">
        <button class="csk-icon-btn" data-role="lang"></button>
        <button class="csk-icon-btn" data-role="refresh"></button>
      </div>
    </div>

    <div class="csk-quota">
      <div class="csk-quota-row">
        <span data-role="slot-text"></span>
        <span data-role="byte-text">0.0 / 25.0 KB</span>
      </div>
      <div class="csk-bar-bg"><div class="csk-bar-fill" data-role="bar-fill" style="width: 0%"></div></div>
    </div>

    <div class="csk-dropzone" data-role="dropzone">
      <div class="csk-drop-hint" data-role="drop-hint"></div>
      <div class="csk-btn-row">
        <button class="csk-upload-btn" data-role="pick-dir"></button>
        <button class="csk-upload-btn" data-role="pick-file"></button>
      </div>
      <input type="file" webkitdirectory directory multiple style="display:none" data-role="input-dir" />
      <input type="file" accept=".zip,.md,text/markdown,application/zip" multiple style="display:none" data-role="input-file" />
    </div>

    <div class="csk-banner" data-role="banner"></div>
    <div class="csk-list" data-role="list"></div>
  `;

  container.appendChild(root);

  const titleEl = root.querySelector('[data-role="title"]');
  const langBtn = root.querySelector('[data-role="lang"]');
  const refreshBtn = root.querySelector('[data-role="refresh"]');
  const slotTextEl = root.querySelector('[data-role="slot-text"]');
  const byteTextEl = root.querySelector('[data-role="byte-text"]');
  const barFillEl = root.querySelector('[data-role="bar-fill"]');
  const dropzoneEl = root.querySelector('[data-role="dropzone"]');
  const dropHintEl = root.querySelector('[data-role="drop-hint"]');
  const pickDirBtn = root.querySelector('[data-role="pick-dir"]');
  const pickFileBtn = root.querySelector('[data-role="pick-file"]');
  const inputDirEl = root.querySelector('[data-role="input-dir"]');
  const inputFileEl = root.querySelector('[data-role="input-file"]');
  const bannerEl = root.querySelector('[data-role="banner"]');
  const listEl = root.querySelector('[data-role="list"]');

  let busy = false;
  let lastState = null;

  function showBanner(msg, isErr = false) {
    if (!msg) {
      bannerEl.className = "csk-banner";
      bannerEl.textContent = "";
      return;
    }
    bannerEl.className = `csk-banner ${isErr ? "err" : "ok"}`;
    bannerEl.textContent = msg;
  }

  function setBusy(val) {
    busy = val;
    pickDirBtn.disabled = val;
    pickFileBtn.disabled = val;
  }

  function notifyAgentSkillCatalog() {
    api.fetchApi("/agent/skills").catch(() => {});
  }

  function refreshHeaderLabels() {
    titleEl.textContent = tr("✦ Skills 技能库", "✦ Agent Skills");
    langBtn.textContent = langBtnLabel();
    langBtn.title = langBtnTip();
    refreshBtn.textContent = tr("↻ 刷新", "↻ Refresh");
    refreshBtn.title = tr("刷新并向智能代理核验生效状态", "Refresh & verify live status with Comfy Agent");
    dropHintEl.innerHTML = tr(
      "拖拽 <b>整个 Skill 文件夹</b>、<b>.zip 压缩包</b> 或 <b>SKILL.md</b> 到此处",
      "Drop a <b>Skill Folder</b>, <b>.zip archive</b>, or <b>SKILL.md</b> here"
    );
    pickDirBtn.textContent = tr("📁 上传文件夹", "📁 Upload Folder");
    pickFileBtn.textContent = tr("📦 上传 .zip / .md", "📦 Upload .zip / .md");
    if (lastState) {
      applyState(lastState);
    } else {
      slotTextEl.textContent = tr("激活槽位：0 / 5", "Active Slots: 0 / 5");
    }
  }

  function applyState(state) {
    if (!state) return;
    lastState = state;
    const activeCount = state.active_count || 0;
    const maxPacks = state.max_active_packs || 5;
    const activeBytes = state.active_bytes || 0;
    const maxBytes = state.max_total_bytes || 25600;
    cachedActiveCount = activeCount;

    slotTextEl.textContent = tr(
      `已激活 ${activeCount} / ${maxPacks}`,
      `Active ${activeCount} / ${maxPacks}`
    );
    byteTextEl.textContent = `${formatKB(activeBytes)} / ${formatKB(maxBytes)}`;
    const pct = Math.min(100, Math.max((activeCount / maxPacks) * 100, (activeBytes / maxBytes) * 100));
    barFillEl.style.width = `${Math.round(pct)}%`;

    listEl.innerHTML = "";
    const skills = state.skills || [];
    if (skills.length === 0) {
      const empty = document.createElement("div");
      empty.className = "csk-empty";
      empty.textContent = tr(
        "暂无已上传的 Skill，拖入文件夹或 .zip 即可一键安装到智能代理",
        "No skills installed yet. Drop a folder or .zip above to install."
      );
      listEl.appendChild(empty);
      return;
    }

    for (const sk of skills) {
      const card = document.createElement("div");
      card.className = `csk-card ${sk.enabled ? "active" : "inactive"}`;

      const isLive = sk.enabled && sk.agent_loaded && !sk.skip_reason;
      const dotClass = !sk.enabled ? "" : sk.skip_reason ? "warn" : isLive ? "live" : "warn";

      const top = document.createElement("div");
      top.className = "csk-card-top";

      const nameWrap = document.createElement("div");
      nameWrap.className = "csk-name-wrap";
      const dot = document.createElement("span");
      dot.className = `csk-dot ${dotClass}`;
      const nameEl = document.createElement("span");
      nameEl.className = "csk-name";
      nameEl.textContent = sk.name;
      nameEl.title = sk.name;
      nameWrap.append(dot, nameEl);

      const actions = document.createElement("div");
      actions.className = "csk-actions";

      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.className = `csk-switch ${sk.enabled ? "on" : ""}`;
      toggleBtn.title = sk.enabled
        ? tr("点击停用（保留在本地库）", "Click to disable (kept in local warehouse)")
        : tr("点击启用到 ✦ 智能代理", "Click to enable in ✦ Comfy Agent");
      toggleBtn.addEventListener("click", async () => {
        if (busy) return;
        toggleBtn.disabled = true;
        showBanner("");
        try {
          const resp = await api.fetchApi("/livemonitor/skills/toggle", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name: sk.name, enabled: !sk.enabled }),
          });
          const data = await resp.json();
          if (!resp.ok || !data.ok) throw new Error(data.error || tr("切换失败", "Toggle failed"));
          applyState(data.state);
          notifyAgentSkillCatalog();
        } catch (err) {
          showBanner(err.message || String(err), true);
          toggleBtn.disabled = false;
        }
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "csk-del-btn";
      const delLabel = () => tr("删除", "Delete");
      const confirmLabel = () => tr("确认?", "Sure?");
      delBtn.textContent = delLabel();
      let confirmTimer = null;
      delBtn.addEventListener("click", async () => {
        if (busy) return;
        if (!delBtn.classList.contains("confirm")) {
          delBtn.classList.add("confirm");
          delBtn.textContent = confirmLabel();
          confirmTimer = setTimeout(() => {
            delBtn.classList.remove("confirm");
            delBtn.textContent = delLabel();
          }, 2600);
          return;
        }
        clearTimeout(confirmTimer);
        delBtn.disabled = true;
        showBanner("");
        try {
          const resp = await api.fetchApi(`/livemonitor/skills/${encodeURIComponent(sk.name)}`, {
            method: "DELETE",
          });
          const data = await resp.json();
          if (!resp.ok || !data.ok) throw new Error(data.error || tr("删除失败", "Delete failed"));
          applyState(data.state);
          notifyAgentSkillCatalog();
          showBanner(tr(`已删除 ${sk.name}`, `Deleted ${sk.name}`));
        } catch (err) {
          showBanner(err.message || String(err), true);
          delBtn.disabled = false;
        }
      });

      actions.append(toggleBtn, delBtn);
      top.append(nameWrap, actions);

      const descEl = document.createElement("div");
      descEl.className = "csk-desc";
      descEl.textContent = sk.description || "";

      const metaEl = document.createElement("div");
      metaEl.className = "csk-meta";

      const statusTag = document.createElement("span");
      if (!sk.enabled) {
        statusTag.className = "csk-tag";
        statusTag.textContent = tr("未启用 (已存库)", "Inactive (Stored)");
      } else if (sk.skip_reason) {
        statusTag.className = "csk-tag";
        statusTag.textContent = tr(`跳过: ${sk.skip_reason}`, `Skipped: ${sk.skip_reason}`);
      } else {
        statusTag.className = "csk-tag live";
        statusTag.textContent = sk.agent_online
          ? tr("✦ 已实时生效", "✦ Live in Agent")
          : tr("已启用", "Enabled");
      }
      metaEl.appendChild(statusTag);

      if (sk.attachment_count > 0) {
        const attTag = document.createElement("span");
        attTag.className = "csk-tag";
        attTag.textContent = tr(
          `📎 ${sk.attachment_count} 个参考/样片`,
          `📎 ${sk.attachment_count} files`
        );
        metaEl.appendChild(attTag);
      }

      const sizeTag = document.createElement("span");
      sizeTag.className = "csk-tag";
      sizeTag.textContent = formatKB(sk.pack_bytes);
      metaEl.appendChild(sizeTag);

      if (sk.auto_split) {
        const splitTag = document.createElement("span");
        splitTag.className = "csk-tag split";
        splitTag.textContent = tr("⚡ 已自动拆分 >10KB", "⚡ Auto-split >10KB");
        metaEl.appendChild(splitTag);
      }

      card.append(top, descEl, metaEl);
      listEl.appendChild(card);
    }
  }

  async function refreshList() {
    try {
      const resp = await api.fetchApi("/livemonitor/skills");
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || tr("读取技能列表失败", "Failed to load skills"));
      applyState(data);
    } catch (err) {
      showBanner(err.message || String(err), true);
    }
  }

  async function uploadEntries(items) {
    if (!items || items.length === 0) return;
    setBusy(true);
    showBanner(
      tr(`正在上传并解析 ${items.length} 个文件...`, `Uploading & parsing ${items.length} file(s)...`)
    );
    try {
      const fd = new FormData();
      for (const { file, relPath } of items) {
        fd.append("paths", relPath || file.webkitRelativePath || file.name);
        fd.append("files", file, file.name);
      }
      const resp = await api.fetchApi("/livemonitor/skills/upload", {
        method: "POST",
        body: fd,
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error(data.error || tr("上传失败", "Upload failed"));
      applyState(data.state);
      notifyAgentSkillCatalog();

      const imported = data.imported || [];
      const activeNames = imported.filter((x) => x.enabled).map((x) => x.name);
      const storedNames = imported.filter((x) => !x.enabled).map((x) => x.name);
      if (storedNames.length > 0) {
        showBanner(
          tr(
            `已导入 ${imported.length} 个技能（其中 ${storedNames.join(", ")} 因激活槽位已满暂存本地库，可随时开关切换）`,
            `Imported ${imported.length} skill(s) (${storedNames.join(", ")} saved inactive due to 5-slot cap)`
          )
        );
      } else {
        showBanner(
          tr(`成功安装并激活：${activeNames.join(", ")}`, `Installed & activated: ${activeNames.join(", ")}`)
        );
      }
    } catch (err) {
      showBanner(err.message || String(err), true);
    } finally {
      setBusy(false);
      inputDirEl.value = "";
      inputFileEl.value = "";
    }
  }

  langBtn.addEventListener("click", () => toggleLang());
  pickDirBtn.addEventListener("click", () => inputDirEl.click());
  pickFileBtn.addEventListener("click", () => inputFileEl.click());
  refreshBtn.addEventListener("click", () => {
    showBanner("");
    refreshList();
  });

  inputDirEl.addEventListener("change", () => {
    const items = Array.from(inputDirEl.files || []).map((file) => ({
      file,
      relPath: file.webkitRelativePath || file.name,
    }));
    uploadEntries(items);
  });

  inputFileEl.addEventListener("change", () => {
    const items = Array.from(inputFileEl.files || []).map((file) => ({
      file,
      relPath: file.name,
    }));
    uploadEntries(items);
  });

  dropzoneEl.addEventListener("dragover", (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropzoneEl.classList.add("dragover");
  });
  dropzoneEl.addEventListener("dragleave", (e) => {
    e.preventDefault();
    dropzoneEl.classList.remove("dragover");
  });
  dropzoneEl.addEventListener("drop", async (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropzoneEl.classList.remove("dragover");
    if (busy || !e.dataTransfer) return;
    const items = await extractDroppedItems(e.dataTransfer);
    await uploadEntries(items);
  });

  refreshHeaderLabels();
  activePanelCleanup = onLangChange(refreshHeaderLabels);
  refreshList();
}

app.registerExtension({
  name: "Comfy.LiveMonitor.SkillsSidebar",
  async setup() {
    try {
      const resp = await api.fetchApi("/livemonitor/skills");
      const data = await resp.json();
      if (resp.ok && data.ok) {
        cachedActiveCount = data.active_count || 0;
      }
    } catch (_) {}

    if (app.extensionManager && typeof app.extensionManager.registerSidebarTab === "function") {
      app.extensionManager.registerSidebarTab({
        id: "comfy-skills-library",
        icon: "pi pi-sparkles",
        title: "Skills",
        tooltip: "Skills 技能库 / Agent Skills",
        label: "Skills",
        type: "custom",
        iconBadge: () => (cachedActiveCount > 0 ? String(cachedActiveCount) : null),
        render(el) {
          renderSkillsPanel(el);
        },
        destroy() {
          if (activePanelCleanup) {
            activePanelCleanup();
            activePanelCleanup = null;
          }
        },
      });
    }
  },
});

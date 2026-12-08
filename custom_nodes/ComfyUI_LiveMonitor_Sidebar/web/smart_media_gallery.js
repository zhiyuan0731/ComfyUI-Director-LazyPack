import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { langBtnLabel, langBtnTip, onLangChange, toggleLang, tr } from "./i18n_helper.js";

const SMG_STYLE_ID = "comfy-smart-media-gallery-style";

function injectGalleryStyles() {
  if (document.getElementById(SMG_STYLE_ID)) return;
  const st = document.createElement("style");
  st.id = SMG_STYLE_ID;
  st.textContent = `
    .smg-root {
      width: 100%;
      box-sizing: border-box;
      padding: 10px;
      border-radius: 10px;
      background: rgba(17, 22, 30, 0.92);
      border: 1px solid rgba(99, 179, 237, 0.28);
      color: #eef2f7;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
      user-select: none;
      display: flex;
      flex-direction: column;
      gap: 9px;
    }
    .smg-root.smg-dragover {
      border-color: #22c55e;
      box-shadow: 0 0 0 2px rgba(34, 197, 94, 0.35) inset;
      background: rgba(20, 40, 30, 0.95);
    }
    .smg-toolbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      padding-bottom: 7px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }
    .smg-count-group {
      display: flex;
      align-items: center;
      gap: 4px;
    }
    .smg-select {
      background: #1e293b;
      color: #f8fafc;
      border: 1px solid rgba(148, 163, 184, 0.35);
      border-radius: 6px;
      padding: 4px 8px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
    .smg-btn {
      background: rgba(255, 255, 255, 0.09);
      color: #f1f5f9;
      border: 1px solid rgba(255, 255, 255, 0.16);
      border-radius: 6px;
      padding: 4px 8px;
      font-size: 12px;
      cursor: pointer;
      transition: background 0.15s;
    }
    .smg-btn:hover {
      background: rgba(255, 255, 255, 0.2);
    }
    .smg-btn-primary {
      background: linear-gradient(135deg, #16a34a, #15803d);
      border-color: rgba(74, 222, 128, 0.45);
      color: #ffffff;
      font-weight: 700;
    }
    .smg-btn-primary:hover {
      background: linear-gradient(135deg, #22c55e, #16a34a);
    }
    .smg-btn-danger {
      background: rgba(185, 28, 28, 0.32);
      border-color: rgba(248, 113, 113, 0.35);
      color: #fecaca;
    }
    .smg-btn-danger:hover {
      background: rgba(220, 38, 38, 0.62);
    }
    .smg-empty-banner {
      padding: 14px 10px;
      text-align: center;
      border: 1px dashed rgba(148, 163, 184, 0.35);
      border-radius: 8px;
      font-size: 12px;
      color: #94a3b8;
      background: rgba(15, 23, 42, 0.55);
    }
    .smg-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }
    .smg-grid.smg-grid-single {
      grid-template-columns: minmax(0, 1fr);
    }
    .smg-slot {
      background: rgba(30, 41, 59, 0.78);
      border: 1px solid rgba(148, 163, 184, 0.25);
      border-radius: 8px;
      padding: 6px;
      display: flex;
      flex-direction: column;
      gap: 5px;
      position: relative;
    }
    .smg-slot-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 4px;
      font-size: 11px;
      font-weight: 700;
      color: #93c5fd;
    }
    .smg-slot-actions {
      display: flex;
      align-items: center;
      gap: 3px;
    }
    .smg-mini-btn {
      background: rgba(255, 255, 255, 0.1);
      border: none;
      color: #e2e8f0;
      border-radius: 4px;
      padding: 1px 5px;
      font-size: 11px;
      cursor: pointer;
    }
    .smg-mini-btn:hover {
      background: rgba(255, 255, 255, 0.24);
    }
    .smg-mini-del {
      background: rgba(220, 38, 38, 0.45);
      color: #fee2e2;
    }
    .smg-mini-del:hover {
      background: rgba(239, 68, 68, 0.85);
    }
    .smg-preview-box {
      width: 100%;
      height: 132px;
      border-radius: 6px;
      background: #0f172a;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
      cursor: pointer;
      border: 1px dashed rgba(148, 163, 184, 0.25);
      position: relative;
    }
    .smg-preview-box:hover {
      border-color: #38bdf8;
    }
    .smg-preview-box img,
    .smg-preview-box video {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      display: block;
    }
    .smg-placeholder {
      font-size: 11px;
      color: #94a3b8;
      text-align: center;
      padding: 6px;
      line-height: 1.45;
      white-space: pre-line;
    }
    .smg-file-select {
      width: 100%;
      background: #0f172a;
      color: #cbd5e1;
      border: 1px solid rgba(148, 163, 184, 0.25);
      border-radius: 5px;
      font-size: 11px;
      padding: 2px 4px;
    }
    .smg-status {
      font-size: 11px;
      color: #86efac;
      min-height: 14px;
    }
  `;
  document.head.appendChild(st);
}

function parseViewUrl(annotatedName) {
  const raw = String(annotatedName || "").trim();
  if (!raw) return "";
  const slashIdx = Math.max(raw.lastIndexOf("/"), raw.lastIndexOf("\\"));
  const subfolder = slashIdx >= 0 ? raw.slice(0, slashIdx) : "";
  const filename = slashIdx >= 0 ? raw.slice(slashIdx + 1) : raw;
  const params = new URLSearchParams({ filename, type: "input" });
  if (subfolder) params.set("subfolder", subfolder);
  return api.apiURL(`/view?${params.toString()}`);
}

async function uploadMediaFile(file) {
  const body = new FormData();
  body.append("image", file, file.name);
  body.append("type", "input");
  body.append("overwrite", "false");
  const resp = await api.fetchApi("/upload/image", { method: "POST", body });
  if (!resp.ok) {
    throw new Error((await resp.text()) || tr(`上传失败 (${resp.status})`, `Upload failed (${resp.status})`));
  }
  const info = await resp.json();
  return info.subfolder ? `${info.subfolder}/${info.name}` : info.name;
}

async function fetchExistingMediaList(kind) {
  try {
    const resp = await api.fetchApi(`/livemonitor/list_input_media?kind=${encodeURIComponent(kind)}`);
    if (!resp.ok) return [];
    const data = await resp.json();
    return Array.isArray(data?.files) ? data.files : [];
  } catch {
    return [];
  }
}

function stopCanvasDrag(el) {
  for (const evt of ["pointerdown", "mousedown", "click", "dblclick", "wheel"]) {
    el.addEventListener(evt, (e) => e.stopPropagation());
  }
}

function getWidgetValueStore() {
  try {
    const pinia = app.vueApp?.config?.globalProperties?.$pinia;
    return pinia?._s?.get?.("widgetValue") || null;
  } catch {
    return null;
  }
}

function eachVueWidgetState(node, w, fn) {
  if (!w || !node || typeof fn !== "function") return;
  const store = getWidgetValueStore();
  if (!store) return;
  const graphId = node.graph?.rootGraph?.id ?? node.graph?.id;
  const states = [];
  if (typeof store.getNodeWidgets === "function" && graphId != null) {
    try {
      const found = store.getNodeWidgets(graphId, node.id);
      if (Array.isArray(found)) states.push(...found);
    } catch {
      /* ignore */
    }
  }
  if (w.widgetId && typeof store.getWidget === "function") {
    try {
      const st = store.getWidget(w.widgetId);
      if (st) states.push(st);
    } catch {
      /* ignore */
    }
  }
  for (const st of states) {
    if (!st || (st.name && st.name !== w.name)) continue;
    fn(st);
  }
}

function syncVueWidgetValue(node, w, val) {
  if (!w) return;
  w.value = val;
  eachVueWidgetState(node, w, (st) => {
    st.value = val;
  });
}

function hideBackingJsonWidget(node, w) {
  if (!w) return;
  w.hidden = true;
  w.serialize = true;
  if (!w.options) w.options = {};
  w.options.hidden = true;
  w.computeSize = () => [0, 0];
  w.draw = () => {};
  if (w.element) w.element.style.display = "none";
  eachVueWidgetState(node, w, (st) => {
    if (!st.options || typeof st.options !== "object") st.options = {};
    st.options.hidden = true;
    if ("hidden" in st) st.hidden = true;
  });
}

function mountSmartGallery(node, kind) {
  if (node._smgMounted) return;
  node._smgMounted = true;
  injectGalleryStyles();

  const isVideo = kind === "video";
  const isAudio = kind === "audio";
  const maxSlots = isAudio ? 1 : isVideo ? 3 : 9;
  const getUnitLabel = () =>
    isAudio
      ? tr("首自定义音频", "custom audio")
      : isVideo
        ? tr("段参考视频", "ref video(s)")
        : tr("张参考图", "ref image(s)");

  const slotWidget = (node.widgets || []).find((w) => w.name === "slot_count");
  const jsonWidget = (node.widgets || []).find((w) => w.name === "media_json");
  hideBackingJsonWidget(node, jsonWidget);

  let availableFiles = [];
  const readItems = () => {
    try {
      const parsed = JSON.parse(jsonWidget?.value || "[]");
      return Array.isArray(parsed) ? parsed.map((x) => String(x || "")) : [];
    } catch {
      return [];
    }
  };
  const readCount = () => {
    const n = Number(slotWidget?.value ?? 1);
    return Number.isFinite(n) ? Math.max(0, Math.min(maxSlots, Math.round(n))) : 1;
  };

  const writeState = (newCount, newItems) => {
    const clamped = Math.max(0, Math.min(maxSlots, Math.round(newCount)));
    const padded = [...newItems];
    while (padded.length < clamped) padded.push("");
    const nextJson = JSON.stringify(padded.slice(0, Math.max(clamped, padded.length)));
    syncVueWidgetValue(node, slotWidget, clamped);
    syncVueWidgetValue(node, jsonWidget, nextJson);
    hideBackingJsonWidget(node, jsonWidget);
    render();
    updateNodeHeight(clamped);
    app.graph?.setDirtyCanvas?.(true, true);
  };

  const root = document.createElement("div");
  root.className = "smg-root";
  stopCanvasDrag(root);

  const fileInputMulti = document.createElement("input");
  fileInputMulti.type = "file";
  fileInputMulti.multiple = !isAudio;
  fileInputMulti.accept = isAudio ? "audio/*,video/*" : isVideo ? "video/*" : "image/*";
  fileInputMulti.style.display = "none";

  const fileInputSingle = document.createElement("input");
  fileInputSingle.type = "file";
  fileInputSingle.multiple = false;
  fileInputSingle.accept = isAudio ? "audio/*,video/*" : isVideo ? "video/*" : "image/*";
  fileInputSingle.style.display = "none";
  let pendingSingleSlotIdx = 0;

  const toolbar = document.createElement("div");
  toolbar.className = "smg-toolbar";

  const countGroup = document.createElement("div");
  countGroup.className = "smg-count-group";

  const btnMinus = document.createElement("button");
  btnMinus.type = "button";
  btnMinus.className = "smg-btn";
  btnMinus.textContent = "−";
  btnMinus.onclick = () => writeState(readCount() - 1, readItems());

  const countSelect = document.createElement("select");
  countSelect.className = "smg-select";
  countSelect.onchange = () => writeState(Number(countSelect.value), readItems());

  const btnPlus = document.createElement("button");
  btnPlus.type = "button";
  btnPlus.className = "smg-btn";
  btnPlus.textContent = "+";
  btnPlus.onclick = () => writeState(readCount() + 1, readItems());

  countGroup.append(btnMinus, countSelect, btnPlus);

  const rightBtns = document.createElement("div");
  rightBtns.className = "smg-count-group";

  const btnBatch = document.createElement("button");
  btnBatch.type = "button";
  btnBatch.className = "smg-btn smg-btn-primary";
  btnBatch.onclick = () => {
    fileInputMulti.value = "";
    fileInputMulti.click();
  };

  const btnClear = document.createElement("button");
  btnClear.type = "button";
  btnClear.className = "smg-btn smg-btn-danger";
  btnClear.onclick = () => writeState(isVideo || isAudio ? 0 : 1, []);

  const btnLang = document.createElement("button");
  btnLang.type = "button";
  btnLang.className = "smg-btn";
  btnLang.onclick = () => toggleLang();

  rightBtns.append(btnBatch, btnClear, btnLang);
  toolbar.append(countGroup, rightBtns);

  const gridWrap = document.createElement("div");
  const statusLine = document.createElement("div");
  statusLine.className = "smg-status";

  root.append(toolbar, gridWrap, statusLine, fileInputMulti, fileInputSingle);

  function rebuildCountOptions() {
    const curVal = String(readCount());
    const unitLabel = getUnitLabel();
    countSelect.innerHTML = "";
    for (let i = 0; i <= maxSlots; i++) {
      const opt = document.createElement("option");
      opt.value = String(i);
      opt.textContent =
        i === 0
          ? isAudio
            ? tr("0 首（自动无损提取参考视频原声）", "0 (Auto-extract ref video audio)")
            : isVideo
              ? tr("0 段（不传视频 · 纯图片生视频）", "0 Videos (Image-only to Video)")
              : tr("0 张（不启用参考图）", "0 Images (No reference photos)")
          : isAudio
            ? tr("启用 1 首自定义音频（替代视频原声）", "Use 1 Custom Audio (override video)")
            : tr(`启用 ${i} ${unitLabel}`, `Use ${i} ${unitLabel}`);
      countSelect.appendChild(opt);
    }
    countSelect.value = curVal;
  }

  function refreshToolbarTexts() {
    btnMinus.title = tr("减少1个槽位", "Remove 1 slot");
    btnPlus.title = tr("增加1个槽位", "Add 1 slot");
    btnBatch.textContent = isAudio
      ? tr("+ 上传自定义音频", "+ Upload Audio")
      : isVideo
        ? tr("+ 批量上传视频", "+ Upload Videos")
        : tr("+ 批量多选上传图片", "+ Batch Upload Images");
    btnClear.textContent = isAudio ? tr("恢复视频原声", "Use Video Audio") : tr("清空", "Clear");
    btnLang.textContent = langBtnLabel();
    btnLang.title = langBtnTip();
    rebuildCountOptions();
  }

  const handleBatchFiles = async (fileList) => {
    const files = Array.from(fileList || []).slice(0, maxSlots);
    if (!files.length) return;
    statusLine.textContent = tr(
      `正在上传 ${files.length} 个文件...`,
      `Uploading ${files.length} file(s)...`
    );
    try {
      const items = readItems();
      let count = readCount();
      let cursor = 0;
      while (cursor < count && items[cursor]?.trim()) cursor++;
      for (const f of files) {
        if (cursor >= maxSlots) break;
        const uploadedName = await uploadMediaFile(f);
        items[cursor] = uploadedName;
        cursor++;
      }
      const nextCount = Math.min(maxSlots, Math.max(count, cursor));
      availableFiles = await fetchExistingMediaList(kind);
      statusLine.textContent = tr(
        `已成功导入 ${files.length} 个文件（当前启用 ${nextCount} ${getUnitLabel()}）`,
        `Imported ${files.length} file(s) (${nextCount} ${getUnitLabel()} active)`
      );
      writeState(nextCount, items);
    } catch (err) {
      statusLine.textContent = tr(
        `上传失败: ${err?.message || err}`,
        `Upload error: ${err?.message || err}`
      );
    }
  };

  fileInputMulti.onchange = () => handleBatchFiles(fileInputMulti.files);
  fileInputSingle.onchange = async () => {
    const f = fileInputSingle.files?.[0];
    if (!f) return;
    statusLine.textContent = tr(`正在上传 ${f.name}...`, `Uploading ${f.name}...`);
    try {
      const uploadedName = await uploadMediaFile(f);
      const items = readItems();
      const cnt = Math.max(readCount(), pendingSingleSlotIdx + 1);
      while (items.length < cnt) items.push("");
      items[pendingSingleSlotIdx] = uploadedName;
      availableFiles = await fetchExistingMediaList(kind);
      statusLine.textContent = tr(
        `槽位 ${pendingSingleSlotIdx + 1} 已更新为 ${uploadedName}`,
        `Slot ${pendingSingleSlotIdx + 1} set to ${uploadedName}`
      );
      writeState(cnt, items);
    } catch (err) {
      statusLine.textContent = tr(
        `上传失败: ${err?.message || err}`,
        `Upload error: ${err?.message || err}`
      );
    }
  };

  root.addEventListener("dragover", (e) => {
    e.preventDefault();
    e.stopPropagation();
    root.classList.add("smg-dragover");
  });
  root.addEventListener("dragleave", (e) => {
    e.preventDefault();
    e.stopPropagation();
    root.classList.remove("smg-dragover");
  });
  root.addEventListener("drop", (e) => {
    e.preventDefault();
    e.stopPropagation();
    root.classList.remove("smg-dragover");
    if (e.dataTransfer?.files?.length) {
      handleBatchFiles(e.dataTransfer.files);
    }
  });

  function calcMinHeight(cnt) {
    if (cnt <= 0) return 128;
    if (isAudio) return 245;
    const cols = isVideo || cnt === 1 ? 1 : 2;
    const rows = Math.ceil(cnt / cols);
    return 98 + rows * 212;
  }

  function updateNodeHeight(cnt) {
    const mh = calcMinHeight(cnt);
    root.style.minHeight = `${mh}px`;
    root.style.setProperty("--comfy-widget-min-height", `${mh}px`);
    const curW = Math.max(430, Number(node.size?.[0] || 460));
    const targetH = mh + 95;
    if (typeof node.setSize === "function") {
      node.setSize([curW, targetH]);
    } else {
      node.size = [curW, targetH];
    }
  }

  function render() {
    refreshToolbarTexts();
    const cnt = readCount();
    const items = readItems();
    countSelect.value = String(cnt);
    gridWrap.innerHTML = "";

    if (cnt <= 0) {
      const banner = document.createElement("div");
      banner.className = "smg-empty-banner";
      banner.textContent = isAudio
        ? tr(
            "当前未单独上传音频：将自动无损提取上方参考视频自带的原声（点上方『+ 上传自定义音频』或拖入音乐文件可随时替换）",
            "No custom audio selected: automatically extracts lossless audio from the reference video above (click '+ Upload Audio' or drop an audio file to override)."
          )
        : isVideo
          ? tr(
              "当前已选 0 段视频：视频槽位已收起（将纯靠人物多角度照片+文字生成视频；点上方下拉框或『+ 批量上传视频』可随时展开）",
              "0 reference videos selected: generates video purely from multi-angle photos + text prompt (use dropdown or '+ Upload Videos' above to add 1–3 videos)."
            )
          : tr(
              "当前已选 0 张参考图：图片槽位已收起（点上方下拉框或『+ 批量多选上传图片』可随时添加 1~9 张）",
              "0 reference images selected: slots collapsed (use dropdown or '+ Batch Upload Images' above to add 1–9 photos)."
            );
      gridWrap.appendChild(banner);
      return;
    }

    const grid = document.createElement("div");
    grid.className = isVideo || isAudio || cnt === 1 ? "smg-grid smg-grid-single" : "smg-grid";

    for (let i = 0; i < cnt; i++) {
      const fname = (items[i] || "").trim();
      const card = document.createElement("div");
      card.className = "smg-slot";

      const head = document.createElement("div");
      head.className = "smg-slot-head";
      const badge = document.createElement("span");
      badge.textContent = isAudio
        ? tr("自定义配乐 / 音频（已覆盖参考视频原声）", "Custom Audio / BGM (overrides video audio)")
        : isVideo
          ? tr(`视频 ${i + 1} (<Video ${i + 1}>)`, `Video ${i + 1} (<Video ${i + 1}>)`)
          : tr(`图 ${i + 1} (<Picture ${i + 1}> / <image${i + 1}>)`, `Photo ${i + 1} (<Picture ${i + 1}> / <image${i + 1}>)`);

      const actions = document.createElement("div");
      actions.className = "smg-slot-actions";

      if (isAudio) {
        const bReplace = document.createElement("button");
        bReplace.type = "button";
        bReplace.className = "smg-mini-btn";
        bReplace.textContent = tr("更换文件", "Replace");
        bReplace.onclick = () => {
          pendingSingleSlotIdx = i;
          fileInputSingle.value = "";
          fileInputSingle.click();
        };
        actions.appendChild(bReplace);
      }

      if (i > 0) {
        const bLeft = document.createElement("button");
        bLeft.type = "button";
        bLeft.className = "smg-mini-btn";
        bLeft.textContent = "◀";
        bLeft.title = tr("前移顺位", "Move earlier");
        bLeft.onclick = () => {
          const arr = readItems();
          while (arr.length < cnt) arr.push("");
          [arr[i - 1], arr[i]] = [arr[i], arr[i - 1]];
          writeState(cnt, arr);
        };
        actions.appendChild(bLeft);
      }
      if (i < cnt - 1) {
        const bRight = document.createElement("button");
        bRight.type = "button";
        bRight.className = "smg-mini-btn";
        bRight.textContent = "▶";
        bRight.title = tr("后移顺位", "Move later");
        bRight.onclick = () => {
          const arr = readItems();
          while (arr.length < cnt) arr.push("");
          [arr[i], arr[i + 1]] = [arr[i + 1], arr[i]];
          writeState(cnt, arr);
        };
        actions.appendChild(bRight);
      }

      const bDel = document.createElement("button");
      bDel.type = "button";
      bDel.className = "smg-mini-btn smg-mini-del";
      bDel.textContent = "×";
      bDel.title = tr("删除此槽位", "Remove slot");
      bDel.onclick = () => {
        const arr = readItems().slice(0, cnt);
        const allowZeroDefault = isVideo || isAudio || String(node.title || "").includes("0");
        if (!allowZeroDefault && cnt === 1 && fname) {
          writeState(1, [""]);
          return;
        }
        arr.splice(i, 1);
        writeState(Math.max(0, cnt - 1), arr);
      };
      actions.appendChild(bDel);

      head.append(badge, actions);

      const preview = document.createElement("div");
      preview.className = "smg-preview-box";
      if (isAudio) preview.style.height = "76px";
      preview.title = tr("点击上传或更换此槽位文件", "Click to upload or replace file");
      preview.onclick = () => {
        pendingSingleSlotIdx = i;
        fileInputSingle.value = "";
        fileInputSingle.click();
      };

      if (fname) {
        const url = parseViewUrl(fname);
        if (isAudio) {
          const aud = document.createElement("audio");
          aud.src = url;
          aud.controls = true;
          aud.preload = "metadata";
          aud.style.width = "94%";
          aud.onclick = (e) => e.stopPropagation();
          preview.appendChild(aud);
        } else if (isVideo) {
          const vid = document.createElement("video");
          vid.src = url;
          vid.muted = true;
          vid.loop = true;
          vid.playsInline = true;
          vid.preload = "metadata";
          vid.onmouseenter = () => vid.play().catch(() => {});
          vid.onmouseleave = () => vid.pause();
          preview.appendChild(vid);
        } else {
          const img = document.createElement("img");
          img.src = url;
          img.alt = fname;
          preview.appendChild(img);
        }
      } else {
        const ph = document.createElement("div");
        ph.className = "smg-placeholder";
        ph.textContent = isAudio
          ? tr(
              "+ 点击上传自定义音频 (.mp3 / .wav / .m4a)\n未选择文件时仍自动提取参考视频原声",
              "+ Click to upload audio (.mp3 / .wav / .m4a)\nFalls back to video audio if empty"
            )
          : isVideo
            ? tr(
                `+ 点击上传第 ${i + 1} 段视频\n或把视频文件拖到这里`,
                `+ Click to upload Video ${i + 1}\nor drop video file here`
              )
            : tr(
                `+ 点击上传第 ${i + 1} 张照片\n（如正面 / 侧面 / 背面照）`,
                `+ Click to upload Photo ${i + 1}\n(e.g. front / side / back view)`
              );
        preview.appendChild(ph);
      }

      const fileSel = document.createElement("select");
      fileSel.className = "smg-file-select";
      const emptyOpt = document.createElement("option");
      emptyOpt.value = "";
      emptyOpt.textContent = fname
        ? tr(`当前: ${fname}`, `Current: ${fname}`)
        : tr("— 或从已上传素材库选择 —", "— Or choose from uploaded inputs —");
      fileSel.appendChild(emptyOpt);
      for (const f of availableFiles) {
        const o = document.createElement("option");
        o.value = f;
        o.textContent = f;
        if (f === fname) o.selected = true;
        fileSel.appendChild(o);
      }
      fileSel.onchange = () => {
        const arr = readItems();
        while (arr.length < cnt) arr.push("");
        arr[i] = fileSel.value;
        writeState(cnt, arr);
      };

      card.append(head, preview, fileSel);
      grid.appendChild(card);
    }

    gridWrap.appendChild(grid);
  }

  const unsubLang = onLangChange(() => render());
  const origRemoved = node.onRemoved;
  node.onRemoved = function () {
    unsubLang();
    return origRemoved?.apply(this, arguments);
  };

  if (slotWidget) {
    const prevCb = slotWidget.callback;
    slotWidget.callback = function (...args) {
      const r = prevCb?.apply(this, args);
      render();
      updateNodeHeight(readCount());
      return r;
    };
  }

  const domWidget = node.addDOMWidget("smart_gallery_ui", "smart_gallery", root, {
    serialize: false,
    hideOnZoom: false,
    getValue: () => "",
    setValue: () => {},
    getMinHeight: () => calcMinHeight(readCount()),
  });
  domWidget.serialize = false;
  domWidget.element = root;
  try {
    delete domWidget.computeSize;
  } catch {
    domWidget.computeSize = undefined;
  }
  domWidget.computeLayoutSize = () => ({
    minHeight: calcMinHeight(readCount()),
    maxHeight: undefined,
    minWidth: 410,
  });

  node._smgRefresh = () => {
    hideBackingJsonWidget(node, jsonWidget);
    render();
    updateNodeHeight(readCount());
  };

  const origConfigure = node.onConfigure;
  node.onConfigure = function () {
    const r = origConfigure?.apply(this, arguments);
    hideBackingJsonWidget(node, jsonWidget);
    setTimeout(() => {
      hideBackingJsonWidget(node, jsonWidget);
      render();
      updateNodeHeight(readCount());
    }, 0);
    return r;
  };

  fetchExistingMediaList(kind).then((files) => {
    availableFiles = files;
    render();
    updateNodeHeight(readCount());
  });
}

app.registerExtension({
  name: "Comfy.SmartMediaGallery",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (
      nodeData.name !== "SmartMultiImageUpload" &&
      nodeData.name !== "SmartMultiVideoUpload" &&
      nodeData.name !== "SmartOptionalAudioUpload"
    ) {
      return;
    }
    const kind =
      nodeData.name === "SmartOptionalAudioUpload"
        ? "audio"
        : nodeData.name === "SmartMultiVideoUpload"
          ? "video"
          : "image";
    const origCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const r = origCreated?.apply(this, arguments);
      mountSmartGallery(this, kind);
      return r;
    };
    const origWidgetChanged = nodeType.prototype.onWidgetChanged;
    nodeType.prototype.onWidgetChanged = function (name) {
      const r = origWidgetChanged?.apply(this, arguments);
      if (name === "slot_count" || name === "media_json") {
        queueMicrotask(() => this._smgRefresh?.());
      }
      return r;
    };
  },
});

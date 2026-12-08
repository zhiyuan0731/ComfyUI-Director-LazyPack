import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { langBtnLabel, langBtnTip, onLangChange, toggleLang, tr } from "./i18n_helper.js";

const STYLE_ID = "comfy-live-monitor-sidebar-style";

function injectStyles() {
  if (document.getElementById(STYLE_ID)) return;
  const style = document.createElement("style");
  style.id = STYLE_ID;
  style.textContent = `
    #clm-dock {
      position: fixed;
      right: 16px;
      top: 72px;
      width: 348px;
      background: rgba(18, 19, 24, 0.96);
      border: 1px solid rgba(96, 165, 250, 0.38);
      border-radius: 14px;
      box-shadow: 0 14px 40px rgba(0, 0, 0, 0.62);
      color: #f4f4f6;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
      z-index: 9998;
      backdrop-filter: blur(12px);
      overflow: hidden;
      transition: transform 0.2s ease, opacity 0.2s ease;
      user-select: none;
    }
    #clm-dock.clm-collapsed {
      width: auto;
      border-radius: 999px;
      border-color: rgba(96, 165, 250, 0.55);
    }
    #clm-dock.clm-collapsed .clm-body {
      display: none;
    }
    .clm-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 10px 14px;
      background: linear-gradient(90deg, rgba(30, 41, 59, 0.95), rgba(17, 24, 39, 0.95));
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
      cursor: move;
      gap: 8px;
    }
    #clm-dock.clm-collapsed .clm-header {
      border-bottom: none;
      padding: 8px 14px;
      cursor: pointer;
    }
    .clm-title-wrap {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      font-weight: 700;
      letter-spacing: 0.2px;
    }
    .clm-hdr-btns {
      display: flex;
      align-items: center;
      gap: 5px;
    }
    .clm-dot {
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: #64748b;
      box-shadow: 0 0 0 2px rgba(100, 116, 139, 0.25);
      flex-shrink: 0;
    }
    .clm-dot.running {
      background: #22c55e;
      box-shadow: 0 0 10px #22c55e;
      animation: clm-pulse 1.1s infinite ease-in-out;
    }
    .clm-dot.stopped {
      background: #ef4444;
      box-shadow: 0 0 8px #ef4444;
    }
    @keyframes clm-pulse {
      0%, 100% { transform: scale(1); opacity: 1; }
      50% { transform: scale(1.28); opacity: 0.72; }
    }
    .clm-btn-icon {
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.12);
      color: #e2e8f0;
      border-radius: 7px;
      padding: 3px 9px;
      font-size: 12px;
      cursor: pointer;
    }
    .clm-btn-icon:hover {
      background: rgba(255, 255, 255, 0.18);
    }
    .clm-body {
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .clm-viewport {
      position: relative;
      width: 100%;
      height: 280px;
      background: #090a0f;
      border: 1px solid rgba(255, 255, 255, 0.1);
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
    }
    .clm-viewport img {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      display: none;
    }
    .clm-empty {
      color: #94a3b8;
      font-size: 12px;
      text-align: center;
      line-height: 1.6;
      padding: 0 18px;
    }
    .clm-badge {
      position: absolute;
      top: 8px;
      left: 8px;
      background: rgba(15, 23, 42, 0.84);
      border: 1px solid rgba(255, 255, 255, 0.15);
      color: #bae6fd;
      font-size: 11px;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 6px;
      pointer-events: none;
    }
    .clm-timer {
      position: absolute;
      top: 8px;
      right: 8px;
      background: rgba(15, 23, 42, 0.84);
      border: 1px solid rgba(255, 255, 255, 0.15);
      color: #fde68a;
      font-size: 11px;
      font-variant-numeric: tabular-nums;
      padding: 2px 7px;
      border-radius: 6px;
      pointer-events: none;
    }
    .clm-status-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 12px;
      color: #cbd5e1;
      gap: 6px;
    }
    .clm-status-text {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      font-weight: 500;
    }
    .clm-progress-track {
      width: 100%;
      height: 7px;
      background: rgba(255, 255, 255, 0.1);
      border-radius: 999px;
      overflow: hidden;
    }
    .clm-progress-bar {
      height: 100%;
      width: 0%;
      background: linear-gradient(90deg, #3b82f6, #22c55e);
      border-radius: 999px;
      transition: width 0.15s ease;
    }
    .clm-stop-btn {
      width: 100%;
      padding: 11px 14px;
      border-radius: 10px;
      border: 1px solid rgba(248, 113, 113, 0.55);
      background: linear-gradient(180deg, #dc2626, #991b1b);
      color: #ffffff;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      box-shadow: 0 4px 14px rgba(220, 38, 38, 0.38);
      transition: transform 0.1s ease, filter 0.15s ease, opacity 0.15s ease;
    }
    .clm-stop-btn:hover:not(:disabled) {
      filter: brightness(1.12);
      transform: translateY(-1px);
    }
    .clm-stop-btn:active:not(:disabled) {
      transform: translateY(0px);
    }
    .clm-stop-btn:disabled {
      opacity: 0.45;
      cursor: not-allowed;
      box-shadow: none;
    }
    .clm-options-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 11.5px;
      color: #94a3b8;
      padding-top: 2px;
      border-top: 1px solid rgba(255, 255, 255, 0.07);
    }
    .clm-options-row label {
      display: flex;
      align-items: center;
      gap: 5px;
      cursor: pointer;
    }
    .clm-select {
      background: #1e293b;
      color: #e2e8f0;
      border: 1px solid rgba(255, 255, 255, 0.15);
      border-radius: 5px;
      font-size: 11px;
      padding: 2px 5px;
    }
  `;
  document.head.appendChild(style);
}

app.registerExtension({
  name: "Antigravity.LiveMonitorSidebar",
  async setup() {
    injectStyles();

    const dock = document.createElement("div");
    dock.id = "clm-dock";
    dock.innerHTML = `
      <div class="clm-header" id="clm-drag-handle">
        <div class="clm-title-wrap">
          <span class="clm-dot" id="clm-dot"></span>
          <span id="clm-header-title"></span>
        </div>
        <div class="clm-hdr-btns">
          <button class="clm-btn-icon" id="clm-lang-btn"></button>
          <button class="clm-btn-icon" id="clm-toggle-btn"></button>
        </div>
      </div>
      <div class="clm-body">
        <div class="clm-viewport">
          <img id="clm-img" alt="Live Preview" />
          <div class="clm-empty" id="clm-empty"></div>
          <div class="clm-badge" id="clm-badge"></div>
          <div class="clm-timer" id="clm-timer">00:00</div>
        </div>
        <div class="clm-status-row">
          <span class="clm-status-text" id="clm-status"></span>
          <span id="clm-step-label" style="font-variant-numeric:tabular-nums;">0%</span>
        </div>
        <div class="clm-progress-track">
          <div class="clm-progress-bar" id="clm-bar"></div>
        </div>
        <button class="clm-stop-btn" id="clm-stop-btn" disabled></button>
        <div class="clm-options-row">
          <label id="clm-confirm-label">
            <input type="checkbox" id="clm-confirm-pass1" />
            <span id="clm-confirm-text"></span>
          </label>
          <select class="clm-select" id="clm-preview-mode">
            <option value="taesd" id="clm-opt-taesd" selected></option>
            <option value="latent2rgb" id="clm-opt-rgb"></option>
          </select>
        </div>
      </div>
    `;
    document.body.appendChild(dock);

    const handle = dock.querySelector("#clm-drag-handle");
    const dotEl = dock.querySelector("#clm-dot");
    const headerTitleEl = dock.querySelector("#clm-header-title");
    const langBtn = dock.querySelector("#clm-lang-btn");
    const toggleBtn = dock.querySelector("#clm-toggle-btn");
    const imgEl = dock.querySelector("#clm-img");
    const emptyEl = dock.querySelector("#clm-empty");
    const badgeEl = dock.querySelector("#clm-badge");
    const timerEl = dock.querySelector("#clm-timer");
    const statusEl = dock.querySelector("#clm-status");
    const stepLabelEl = dock.querySelector("#clm-step-label");
    const barEl = dock.querySelector("#clm-bar");
    const stopBtn = dock.querySelector("#clm-stop-btn");
    const confirmLabel = dock.querySelector("#clm-confirm-label");
    const confirmText = dock.querySelector("#clm-confirm-text");
    const confirmCheckbox = dock.querySelector("#clm-confirm-pass1");
    const modeSelect = dock.querySelector("#clm-preview-mode");
    const optTaesd = dock.querySelector("#clm-opt-taesd");
    const optRgb = dock.querySelector("#clm-opt-rgb");

    let isRunning = false;
    let isIdle = true;
    let startTimeMs = 0;
    let timerHandle = null;
    let lastBlobUrl = null;
    let frameCycleHandle = null;
    let autoExpandOnRun = true;

    function refreshStaticTexts() {
      const collapsed = dock.classList.contains("clm-collapsed");
      handle.title = tr("按住可拖动位置 · 点击右侧按钮折叠", "Drag to move · Click right button to collapse");
      headerTitleEl.textContent = collapsed
        ? tr("👁️ 监控", "👁️ Monitor")
        : tr("👁️ 实时生成监控窗", "👁️ Live Generation Monitor");
      toggleBtn.textContent = collapsed ? tr("展开", "Expand") : tr("收起", "Hide");
      toggleBtn.title = tr("折叠 / 展开监控面板", "Collapse / Expand Monitor");
      langBtn.textContent = langBtnLabel();
      langBtn.title = langBtnTip();
      emptyEl.innerHTML = tr(
        "点击顶部「运行」后<br/>此处将实时显示正在生成的视频动态或精修图片<br/>发现姿态/五官不满意可随时点下方红钮秒停",
        "Click Run at the top to start.<br/>Live video frames or image previews appear here.<br/>Hit the red button below anytime to stop instantly."
      );
      if (isIdle && !isRunning) {
        badgeEl.textContent = tr("待命", "Standby");
        statusEl.textContent = tr("等待运行任务...", "Waiting for job...");
      }
      if (!stopBtn.disabled || !isRunning) {
        stopBtn.textContent = tr("⏹ 发现不对 · 立即终止生成", "⏹ Stop Generation Immediately");
      }
      confirmLabel.title = tr(
        "勾选后，视频工作流跑完低清一采会自动暂停，确认动作满意再点运行跑二采超清",
        "Pause automatically after Stage-1 draft video pass so you can verify motion before Stage-2 HD refine"
      );
      confirmText.textContent = tr("视频一采完先暂停把关", "Pause after Stage-1 draft");
      modeSelect.title = tr("切换实时预览解码精度", "Switch live latent preview quality");
      optTaesd.textContent = tr("TAE高清实时预览", "TAE HD Preview");
      optRgb.textContent = tr("极速RGB预览", "Fast RGB Preview");
    }

    refreshStaticTexts();
    onLangChange(refreshStaticTexts);

    langBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      toggleLang();
    });

    function clearFrameCycle() {
      if (frameCycleHandle) {
        clearInterval(frameCycleHandle);
        frameCycleHandle = null;
      }
    }

    function showImageSrc(src, revokeBlob = false) {
      clearFrameCycle();
      if (lastBlobUrl && lastBlobUrl !== src) {
        URL.revokeObjectURL(lastBlobUrl);
        lastBlobUrl = null;
      }
      if (revokeBlob) {
        lastBlobUrl = src;
      }
      imgEl.src = src;
      imgEl.style.display = "block";
      emptyEl.style.display = "none";
    }

    function formatElapsed(ms) {
      const totalSec = Math.max(0, Math.floor(ms / 1000));
      const m = String(Math.floor(totalSec / 60)).padStart(2, "0");
      const s = String(totalSec % 60).padStart(2, "0");
      return `${m}:${s}`;
    }

    function setRunningState(running, customBadge = null) {
      isRunning = running;
      if (running) isIdle = false;
      stopBtn.disabled = !running;
      if (running) {
        dotEl.className = "clm-dot running";
        stopBtn.textContent = tr("⏹ 发现不对 · 立即终止生成", "⏹ Stop Generation Immediately");
        if (customBadge) badgeEl.textContent = customBadge;
        if (!timerHandle) {
          startTimeMs = Date.now();
          timerEl.textContent = "00:00";
          timerHandle = setInterval(() => {
            timerEl.textContent = formatElapsed(Date.now() - startTimeMs);
          }, 500);
        }
        if (autoExpandOnRun && dock.classList.contains("clm-collapsed")) {
          dock.classList.remove("clm-collapsed");
          refreshStaticTexts();
        }
      } else {
        if (timerHandle) {
          clearInterval(timerHandle);
          timerHandle = null;
        }
      }
    }

    toggleBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      dock.classList.toggle("clm-collapsed");
      refreshStaticTexts();
    });
    handle.addEventListener("click", () => {
      if (dock.classList.contains("clm-collapsed")) {
        dock.classList.remove("clm-collapsed");
        refreshStaticTexts();
      }
    });

    let dragging = false;
    let dragOffX = 0;
    let dragOffY = 0;
    handle.addEventListener("mousedown", (e) => {
      if (e.target === toggleBtn || e.target === langBtn || dock.classList.contains("clm-collapsed")) return;
      dragging = true;
      const rect = dock.getBoundingClientRect();
      dragOffX = e.clientX - rect.left;
      dragOffY = e.clientY - rect.top;
      e.preventDefault();
    });
    window.addEventListener("mousemove", (e) => {
      if (!dragging) return;
      const maxX = window.innerWidth - dock.offsetWidth - 6;
      const maxY = window.innerHeight - dock.offsetHeight - 6;
      const left = Math.max(6, Math.min(maxX, e.clientX - dragOffX));
      const top = Math.max(6, Math.min(maxY, e.clientY - dragOffY));
      dock.style.left = `${left}px`;
      dock.style.right = "auto";
      dock.style.top = `${top}px`;
    });
    window.addEventListener("mouseup", () => {
      dragging = false;
    });

    stopBtn.addEventListener("click", async () => {
      stopBtn.disabled = true;
      stopBtn.textContent = tr("🛑 正在紧急刹停...", "🛑 Stopping...");
      statusEl.textContent = tr("正在发送中断信号...", "Sending interrupt signal...");
      try {
        await api.interrupt();
      } catch (_err) {
        try {
          await fetch("/interrupt", { method: "POST" });
        } catch (_) {}
      }
      dotEl.className = "clm-dot stopped";
      badgeEl.textContent = tr("已手动终止", "Stopped");
      statusEl.textContent = tr("⏹ 已提前终止当前生成", "⏹ Generation stopped by user");
      setRunningState(false);
    });

    function syncConfirmCheckboxFromGraph() {
      const nodes = app.graph?._nodes || [];
      const refineNode = nodes.find((n) => n.type === "MiniMaxH3DirectorRefine");
      if (!refineNode || !refineNode.widgets) return;
      const w = refineNode.widgets.find((x) => x.name === "confirm_first_pass");
      if (w) confirmCheckbox.checked = Boolean(w.value);
    }

    confirmCheckbox.addEventListener("change", () => {
      const nodes = app.graph?._nodes || [];
      let touched = 0;
      for (const n of nodes) {
        if (n.type === "MiniMaxH3DirectorRefine" && n.widgets) {
          const w = n.widgets.find((x) => x.name === "confirm_first_pass");
          if (w) {
            w.value = confirmCheckbox.checked;
            if (typeof w.callback === "function") w.callback(w.value);
            touched++;
          }
        }
      }
      app.graph?.setDirtyCanvas(true, true);
      isIdle = false;
      statusEl.textContent = touched
        ? confirmCheckbox.checked
          ? tr("已开启：一采完成后自动暂停供你把关", "Enabled: Pause after Stage-1 draft pass")
          : tr("已关闭一采暂停：一气呵成直出二采成片", "Disabled pause: Run straight through Stage-2 HD")
        : tr("当前为单阶段图像工作流（无需一采暂停）", "Single-stage workflow (no Stage-1 pause needed)");
    });

    modeSelect.addEventListener("change", async () => {
      try {
        await fetch("/livemonitor/preview_mode", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mode: modeSelect.value }),
        });
      } catch (_) {}
    });

    try {
      if (app.ui?.settings?.setSettingValue) {
        const cur = app.ui.settings.getSettingValue("Comfy.Execution.PreviewMethod");
        if (!cur || cur === "none" || cur === "default") {
          app.ui.settings.setSettingValue("Comfy.Execution.PreviewMethod", "taesd");
        }
      }
    } catch (_) {}

    api.addEventListener("execution_start", () => {
      syncConfirmCheckboxFromGraph();
      barEl.style.width = "2%";
      stepLabelEl.textContent = tr("启动中", "Starting");
      statusEl.textContent = tr("正在准备模型与条件特征...", "Preparing models & conditioning...");
      setRunningState(true, tr("实时生成中", "Generating"));
    });

    api.addEventListener("executing", (ev) => {
      const nodeId = ev.detail;
      if (nodeId === null || nodeId === undefined) {
        dotEl.className = "clm-dot";
        badgeEl.textContent = tr("✅ 已完成", "✅ Finished");
        barEl.style.width = "100%";
        stepLabelEl.textContent = "100%";
        statusEl.textContent = tr("生成完成！可在节点或输出目录查看成片", "Done! View output in node or output folder");
        setRunningState(false);
        return;
      }
      setRunningState(true);
      const node = app.graph?.getNodeById(Number(nodeId));
      const title = node?.title || node?.type || `#${nodeId}`;
      statusEl.textContent = tr(`正在执行：${title}`, `Running: ${title}`);
    });

    api.addEventListener("progress", (ev) => {
      const d = ev.detail || {};
      const val = Number(d.value || 0);
      const max = Math.max(1, Number(d.max || 1));
      const pct = Math.min(100, Math.round((val / max) * 100));
      setRunningState(true);
      barEl.style.width = `${pct}%`;
      stepLabelEl.textContent = `${val}/${max} (${pct}%)`;
    });

    api.addEventListener("b_preview", (ev) => {
      const blob = ev.detail;
      if (!(blob instanceof Blob)) return;
      setRunningState(true, tr("实时采样显影", "Live Latent Preview"));
      const url = URL.createObjectURL(blob);
      showImageSrc(url, true);
    });

    api.addEventListener("minimax_director_progress", (ev) => {
      const d = ev.detail || {};
      setRunningState(true);
      const segInfo =
        d.segment_total > 1
          ? tr(`第 ${d.segment}/${d.segment_total} 段 · `, `Seg ${d.segment}/${d.segment_total} · `)
          : "";
      const phaseLabel = d.phase_label || d.phase || tr("采样", "Sampling");
      const pct = d.overall_max ? Math.min(100, Math.round((d.overall_value / d.overall_max) * 100)) : 0;
      badgeEl.textContent = `${segInfo}${phaseLabel}`;
      statusEl.textContent = `${segInfo}${phaseLabel} ${d.frames_label ? `(${d.frames_label})` : ""}`;
      barEl.style.width = `${pct}%`;
      if (d.phase_max > 1) {
        stepLabelEl.textContent = tr(
          `步 ${Math.round(d.phase_value)}/${d.phase_max}`,
          `Step ${Math.round(d.phase_value)}/${d.phase_max}`
        );
      } else {
        stepLabelEl.textContent = `${pct}%`;
      }
    });

    api.addEventListener("minimax_director_preview", (ev) => {
      const d = ev.detail || {};
      setRunningState(true);
      if (d.step && d.total_steps) {
        badgeEl.textContent = tr(
          `动态预览 · 步 ${d.step}/${d.total_steps}`,
          `Live Frames · Step ${d.step}/${d.total_steps}`
        );
      } else {
        badgeEl.textContent = d.live
          ? tr("实时动态显影", "Live Motion Preview")
          : tr(`第 ${(d.segment_index ?? 0) + 1} 段预览`, `Segment ${(d.segment_index ?? 0) + 1} Preview`);
      }
      if (Array.isArray(d.frames) && d.frames.length > 1) {
        clearFrameCycle();
        let idx = 0;
        const mime = d.mime || "image/jpeg";
        imgEl.src = `data:${mime};base64,${d.frames[0]}`;
        imgEl.style.display = "block";
        emptyEl.style.display = "none";
        const intervalMs = Math.max(50, Math.round(1000 / Number(d.fps || 12)));
        frameCycleHandle = setInterval(() => {
          idx = (idx + 1) % d.frames.length;
          imgEl.src = `data:${mime};base64,${d.frames[idx]}`;
        }, intervalMs);
      } else if (d.image_b64) {
        const mime = d.mime || "image/webp";
        showImageSrc(`data:${mime};base64,${d.image_b64}`, false);
      }
    });

    api.addEventListener("executed", (ev) => {
      const out = ev.detail?.output;
      if (!out) return;
      const item = (out.images && out.images[0]) || (out.gifs && out.gifs[0]);
      if (item && item.filename) {
        const params = new URLSearchParams({
          filename: item.filename,
          subfolder: item.subfolder || "",
          type: item.type || "output",
        });
        showImageSrc(api.apiURL(`/view?${params.toString()}`), false);
      }
    });

    api.addEventListener("execution_interrupted", () => {
      dotEl.className = "clm-dot stopped";
      badgeEl.textContent = tr("⏹ 已终止", "⏹ Interrupted");
      statusEl.textContent = tr("已响应你的终止指令，任务安全停止", "Generation safely interrupted");
      setRunningState(false);
    });

    api.addEventListener("execution_error", (ev) => {
      dotEl.className = "clm-dot stopped";
      badgeEl.textContent = tr("⚠️ 运行异常", "⚠️ Error");
      statusEl.textContent =
        ev.detail?.exception_message || tr("节点执行报错，请检查参数", "Node execution error, check inputs");
      setRunningState(false);
    });
  },
});

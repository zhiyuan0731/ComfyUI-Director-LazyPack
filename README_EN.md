# ComfyUI-Director-LazyPack (One-Click GUI `.exe` Installer & Bilingual Toolkit)

<p align="center">
  <a href="./README.md">简体中文</a> ｜ <b>English</b>
</p>

An all-in-one UX & Portrait/Video Director enhancement suite built for **ComfyUI Desktop** and **ComfyUI Windows Portable**. Ships with a **zero-dependency standalone Windows GUI `.exe` Lazy Installer** and **instant `中文 / EN` live language switching** across both the installer and all ComfyUI UI panels & canvas cards.

---

## ✨ What's Included

1. **👁️ Floating Live Generation Monitor (`ComfyUI_LiveMonitor_Sidebar`)**
   - Real-time latent image & multi-segment animated video frame preview (includes a safe 24-channel flat `taeh3.safetensors` decoder patch that prevents `NoneType.show_progress_bar` crashes).
   - One-click emergency interrupt button, Stage-1 draft pause toggle, and instant `中文 / EN` switcher.
2. **🖼️ Two-in-One Smart Dynamic Multi-Media Cards (`SmartMultiImageUpload` / `Video` / `Audio`)**
   - **Smart Multi-Image Card (`0–9 photos`)**: Dynamically pick 0–9 multi-angle character photos (front/side/back) with live thumbnails and automatic `<Picture 1..N>` mapping.
   - **Smart Multi-Video Card (`0–3 videos`)**: Switch seamlessly between `0` (pure image-to-video) and `1–3` motion-reference video segments.
   - **Smart Optional Audio Card (`0–1 track`)**: Automatically extracts lossless original audio from the reference video when set to `0`, or overrides cleanly with custom uploaded music—eliminating unwanted AI prompt-reading TTS and vocal-triggered identity drift.
3. **✦ Left-Sidebar Agent Skills Manager (`Skills Warehouse`)**
   - Adds a native `✦ Skills` tab to ComfyUI's left sidebar. Drag & drop an **entire Skill folder, `.zip` archive, or standalone `SKILL.md`** to install into ComfyUI's built-in `✦ Comfy Agent`.
   - **Unlimited Local Warehouse + `1–5` Active Slot Switches**: Automatically splits `>10 KB` `SKILL.md` files into `references/full-guide.md` inside the AppContainer-authorized workspace and verifies real-time load status via `comfy-agent /health`.
4. **🚀 NVIDIA RTX 4K Upscale & Frame-Gen Nodes (`ComfyUI_Nvidia_VFX_Nodes`) + 8 Ready-to-Run Workflows**
   - Covers outfit/expression editing, HD face swap, RTX 4K image/video super-resolution & frame interpolation, first/last-frame I2V, multi-photo identity-locked R2V, style transfer, and 12s dance motion transfer.

---

## 📦 One-Click Installation (Recommended: Standalone `.exe`)

### Option 1: Standalone Windows GUI Lazy Installer (`.exe`)
1. Download **`ComfyUI-Director-LazySetup.exe`** from **[Releases](../../releases/latest)** (no need to download or extract anything else—all custom plugins and sanitized workflows are embedded inside the single `.exe`!).
2. Double-click **`ComfyUI-Director-LazySetup.exe`**: it automatically locates your **ComfyUI Desktop** or **Windows Portable** folder. Click **`🌐 中文 / English`** at the top-right anytime to switch installer language.
3. Check the components you want, click **`🚀 One-Click Install`**, and restart ComfyUI!

### Option 2: Cross-Platform CLI Script (Windows / macOS / Linux)
```bash
git clone https://github.com/zhiyuan0731/ComfyUI-Director-LazyPack.git
cd ComfyUI-Director-LazyPack

# Interactive bilingual prompt
python install.py

# Or non-interactive one-liner in English
python install.py --lang en --comfy-dir "/path/to/ComfyUI" --yes
```

---

## 🌐 Switching Between English & Chinese Inside ComfyUI

Click the **`EN` / `中文`** toggle button in any of the following places—**all custom panels and canvas cards switch instantaneously without reloading** and remember your preference:
- Top bar of the **👁️ Live Generation Monitor** floating dock;
- Top-right header of the **✦ Skills** left sidebar panel;
- Toolbar of any **Smart Multi-Image / Multi-Video / Optional Audio Card** on the canvas.

---

## 🛠️ Rebuilding the Standalone `.exe` From Source (Optional)

Uses Windows' built-in `.NET Framework 4.x (csc.exe)` compiler—zero third-party build tools required:
```powershell
powershell -ExecutionPolicy Bypass -File .\installer\build_exe.ps1
```

## 📄 License
MIT License

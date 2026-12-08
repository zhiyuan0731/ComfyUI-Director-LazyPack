# ComfyUI-Director-LazyPack（ComfyUI 导演增强套件 · 单文件 EXE 懒人包）

<p align="center">
  <b>简体中文</b> ｜ <a href="./README_EN.md">English</a>
</p>

专为 **ComfyUI 桌面版 (Comfy Desktop)** 与 **便携整合包 (Windows Portable)** 打造的一站式交互增强与人物/视频导演套件。提供**免依赖单文件 `.exe` 图形化懒人安装器**，以及从安装向导到 ComfyUI 面板/节点的**全套 `中文 / EN` 一键实时切换**。

---

## ✨ 核心功能模块

1. **👁️ 右上角实时生成监控悬浮窗 (`Live Generation Monitor`)**
   - 实时解码展示图像采样与多段视频动态帧预览（内置 24 通道扁平 `taeh3.safetensors` 防崩溃安全解码补丁）。
   - 支持「一采低清把关自动暂停」联动开关与发现崩坏**一键秒停**，标题栏带 `EN / 中文` 按钮。
2. **🖼️ 二合一智能动态多媒体上传卡 (`Smart Multi-Media Gallery Cards`)**
   - **智能多图卡 (`0~9 张`)**：自由选择上传人物正面/侧面/背面三维参考图，自动展开/折叠槽位并映射 `<Picture 1..N>`。
   - **智能多视频卡 (`0~3 段`)**：支持 `0 段`（纯图生视频）与 `1~3 段` 动作接力/多段参考无缝切换。
   - **可选卡点配乐卡 (`0~1 首`)**：不传音频时**自动无损提取参考视频原声**，上传音频时精准覆盖对齐，彻底杜绝 AI 乱念提示词与人声触发中途换脸。
3. **✦ 左侧边栏 Agent Skills 极简技能库 (`Skills Warehouse Sidebar`)**
   - 在 ComfyUI 左侧主导航栏新增 `✦ Skills` 面板，支持直接拖入**整个 Skill 文件夹、`.zip` 压缩包或单个 `SKILL.md`** 一键装入 ComfyUI 内置 `✦ 智能代理`。
   - **无限本地仓库 + `1~5` 槽位实时开关**：超过 `10 KB` 的 `SKILL.md` 自动拆分至沙盒授权区 `references/full-guide.md`，实时向 `comfy-agent /health` 核验真实加载状态。
4. **🚀 NVIDIA RTX 4K 超分与补帧节点 (`ComfyUI_Nvidia_VFX_Nodes`) + 8 套开箱即用工作流**
   - 涵盖图片改衣表情、人物高清换脸、RTX 4K 图片/视频超分补帧、图生视频首尾帧、多图参考锁脸原声生视频、视频改风格及 12 秒舞蹈迁移。

---

## 📦 一键懒人安装（推荐：单文件 `.exe`）

### 方式一：Windows 图形界面单文件懒人包（零依赖，双击即用）
1. 前往右侧 **[Releases](../../releases/latest)** 下载单个文件 **`ComfyUI-Director-LazySetup.exe`**（或克隆本仓库后直接双击 `ComfyUI-Director-LazySetup.exe` / `install.bat`）。
2. 双击运行：安装器会自动定位你电脑上的 **ComfyUI Desktop** 或 **便携整合包** 目录（右上角可随时点 `🌐 English / 中文` 切换语言）。
3. 勾选需要安装的模块，点击 **「🚀 一键安装部署」**，完成后重启 ComfyUI 即可使用！

### 方式二：跨平台命令行部署（Windows / macOS / Linux）
```bash
git clone https://github.com/zhiyuan0731/ComfyUI-Director-LazyPack.git
cd ComfyUI-Director-LazyPack

# 交互式双语引导安装
python install.py

# 或指定语言与路径静默一键部署
python install.py --lang zh --comfy-dir "D:/ComfyUI" --yes
```

---

## 🌐 如何在 ComfyUI 内切换中文 / English？

安装并打开 ComfyUI 后，在以下任意一处点击 **`EN`**（或 **`中文`**）按钮，**所有模块将同步无刷新实时切换语言**并自动记住你的偏好：
- 右上角 **「👁️ 实时生成监控窗」** 标题栏；
- 左侧导航栏点开 **「✦ Skills」** 面板右上角；
- 画布任意 **「二合一智能多图 / 多视频 / 音频上传卡」** 顶部工具栏。

---

## 🛠️ 自行重新编译 `.exe` 懒人包（可选）

使用 Windows 系统自带的 `.NET Framework 4.x (csc.exe)` 即可一键将最新插件与工作流重新打包进单个 `.exe`：
```powershell
powershell -ExecutionPolicy Bypass -File .\installer\build_exe.ps1
```

## 📄 开源许可
MIT License

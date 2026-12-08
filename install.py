#!/usr/bin/env python3
"""Cross-platform Bilingual One-Click Deployer for ComfyUI-Director-LazyPack."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys

COMPANION_REPOS = [
    ("ComfyUI_MiniMaxH3_Director", "https://github.com/AIMixer/ComfyUI_MiniMaxH3_Director.git"),
    ("comfyui-kjnodes", "https://github.com/kijai/ComfyUI-KJNodes.git"),
    ("comfyui-easy-use", "https://github.com/yolain/ComfyUI-Easy-Use.git"),
    ("rgthree-comfy", "https://github.com/rgthree/rgthree-comfy.git"),
]

MSG = {
    "zh": {
        "banner": "=== ComfyUI-Director-LazyPack 一键部署工具 (中文 / EN) ===",
        "detected": "已自动检测到 ComfyUI 目录：{0}",
        "ask_dir": "请输入你的 ComfyUI 根目录路径（包含 main.py 和 custom_nodes 的目录）：",
        "bad_dir": "错误：目录 {0} 下未找到 main.py 或 custom_nodes，请确认是否为 ComfyUI 根目录。",
        "step_core": "[1/3] 正在安装自研核心插件 (LiveMonitor + 智能多媒体卡 + Skills 技能库 + RTX VFX)...",
        "step_wf": "[2/3] 正在导入 8 套精选工作流到 user/default/workflows ...",
        "step_deps": "[3/3] 正在检查并按需拉取配套第三方开源节点...",
        "skip_exist": "  - 已存在，跳过克隆：{0}",
        "cloning": "  - 正在拉取：{0} ...",
        "no_git": "  ! 未检测到 git 命令，跳过自动拉取第三方节点（自研插件与工作流已全部装好）。",
        "done": "\n✅ 全部部署完成！请重启 ComfyUI，点击界面右上角或侧边栏的 [EN / 中文] 按钮即可随时切换中英文。",
    },
    "en": {
        "banner": "=== ComfyUI-Director-LazyPack One-Click Installer (EN / 中文) ===",
        "detected": "Auto-detected ComfyUI directory: {0}",
        "ask_dir": "Enter your ComfyUI root directory (containing main.py and custom_nodes): ",
        "bad_dir": "Error: main.py or custom_nodes not found in {0}. Please verify your ComfyUI root path.",
        "step_core": "[1/3] Installing custom plugins (LiveMonitor + Smart Media Cards + Agent Skills + RTX VFX)...",
        "step_wf": "[2/3] Importing 8 verified workflows into user/default/workflows ...",
        "step_deps": "[3/3] Checking & cloning companion third-party custom nodes...",
        "skip_exist": "  - Already installed, skipping: {0}",
        "cloning": "  - Cloning: {0} ...",
        "no_git": "  ! 'git' not found in PATH; skipped cloning third-party nodes (core plugins & workflows are installed).",
        "done": "\n✅ Deployment complete! Restart ComfyUI and click [EN / 中文] in the panels anytime to switch language.",
    },
}


def is_comfy_root(path: str) -> bool:
    return bool(
        path
        and os.path.isdir(path)
        and os.path.isfile(os.path.join(path, "main.py"))
        and os.path.isdir(os.path.join(path, "custom_nodes"))
    )


def auto_detect_comfy_dir() -> str | None:
    candidates: list[str] = []
    if platform.system() == "Windows":
        appdata = os.environ.get("APPDATA", "")
        cfg_p = os.path.join(appdata, "ComfyUI", "config.json")
        if os.path.isfile(cfg_p):
            try:
                with open(cfg_p, "r", encoding="utf-8") as f:
                    bp = json.load(f).get("basePath", "")
                if bp:
                    candidates.extend([bp, os.path.join(bp, "ComfyUI")])
            except Exception:
                pass
        for drv in ("C:", "D:", "E:", "F:", "G:"):
            candidates.extend(
                [
                    rf"{drv}\Comfy-Desktop\ComfyUI-Installs\ComfyUI\ComfyUI",
                    rf"{drv}\ComfyUI_windows_portable\ComfyUI",
                    rf"{drv}\ComfyUI",
                ]
            )
    else:
        home = os.path.expanduser("~")
        candidates.extend(
            [
                os.path.join(home, "ComfyUI"),
                os.path.join(home, "Documents", "ComfyUI"),
                "/workspace/ComfyUI",
            ]
        )

    for c in candidates:
        if is_comfy_root(c):
            return os.path.abspath(c)
    return None


def find_comfy_python(comfy_dir: str) -> str | None:
    parent = os.path.dirname(comfy_dir)
    candidates = [
        os.path.join(comfy_dir, ".venv", "Scripts", "python.exe"),
        os.path.join(parent, ".venv", "Scripts", "python.exe"),
        os.path.join(parent, "python_embeded", "python.exe"),
        os.path.join(comfy_dir, ".venv", "bin", "python"),
        os.path.join(parent, ".venv", "bin", "python"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return sys.executable


def deploy(
    repo_root: str,
    comfy_dir: str,
    lang: str = "zh",
    install_workflows: bool = True,
    install_third_party: bool = True,
) -> None:
    t = MSG["en" if lang == "en" else "zh"]
    if not is_comfy_root(comfy_dir):
        raise SystemExit(t["bad_dir"].format(comfy_dir))

    print(t["step_core"])
    src_cn = os.path.join(repo_root, "custom_nodes")
    dst_cn = os.path.join(comfy_dir, "custom_nodes")
    for pkg in sorted(os.listdir(src_cn)):
        s = os.path.join(src_cn, pkg)
        if not os.path.isdir(s):
            continue
        d = os.path.join(dst_cn, pkg)
        if os.path.exists(d):
            shutil.rmtree(d)
        shutil.copytree(s, d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        req = os.path.join(d, "requirements.txt")
        py_bin = find_comfy_python(comfy_dir)
        if os.path.isfile(req) and py_bin:
            subprocess.run([py_bin, "-m", "pip", "install", "-q", "-r", req], check=False)

    if install_workflows:
        print(t["step_wf"])
        src_wf = os.path.join(repo_root, "workflows")
        dst_wf = os.path.join(comfy_dir, "user", "default", "workflows")
        os.makedirs(dst_wf, exist_ok=True)
        if os.path.isdir(src_wf):
            for fn in sorted(os.listdir(src_wf)):
                if fn.endswith(".json"):
                    shutil.copy2(os.path.join(src_wf, fn), os.path.join(dst_wf, fn))

    if install_third_party:
        print(t["step_deps"])
        if not shutil.which("git"):
            print(t["no_git"])
        else:
            py_bin = find_comfy_python(comfy_dir)
            for folder, url in COMPANION_REPOS:
                target = os.path.join(dst_cn, folder)
                if os.path.isdir(target):
                    print(t["skip_exist"].format(folder))
                    continue
                print(t["cloning"].format(folder))
                subprocess.run(["git", "clone", "--depth", "1", url, target], check=False)
                req = os.path.join(target, "requirements.txt")
                if os.path.isfile(req) and py_bin:
                    subprocess.run([py_bin, "-m", "pip", "install", "-q", "-r", req], check=False)

    print(t["done"])


def main() -> None:
    parser = argparse.ArgumentParser(description="ComfyUI-Director-LazyPack Bilingual Installer")
    parser.add_argument("--lang", choices=["zh", "en"], default=None, help="Language: zh or en")
    parser.add_argument("--comfy-dir", default=None, help="Path to ComfyUI root folder")
    parser.add_argument("--skip-workflows", action="store_true", help="Do not copy workflows")
    parser.add_argument("--skip-third-party", action="store_true", help="Do not clone 3rd-party nodes")
    parser.add_argument("--yes", "-y", action="store_true", help="Non-interactive mode")
    args = parser.parse_args()

    lang = args.lang
    if not lang:
        if args.yes:
            lang = "zh"
        else:
            choice = input("请选择语言 / Select Language [1=简体中文 (默认), 2=English]: ").strip()
            lang = "en" if choice in ("2", "en", "EN") else "zh"

    t = MSG[lang]
    print(t["banner"])
    comfy_dir = args.comfy_dir or auto_detect_comfy_dir()
    if comfy_dir and args.yes:
        print(t["detected"].format(comfy_dir))
    elif comfy_dir:
        print(t["detected"].format(comfy_dir))
        override = input("回车直接使用该路径，或输入新路径 / Press Enter to accept or type another path: ").strip()
        if override:
            comfy_dir = override
    else:
        comfy_dir = input(t["ask_dir"]).strip().strip("\"'")

    repo_root = os.path.dirname(os.path.abspath(__file__))
    deploy(
        repo_root=repo_root,
        comfy_dir=comfy_dir,
        lang=lang,
        install_workflows=not args.skip_workflows,
        install_third_party=not args.skip_third_party,
    )


if __name__ == "__main__":
    main()

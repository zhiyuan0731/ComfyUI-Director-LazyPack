@echo off
chcp 65001 >nul
cd /d "%~dp0"

if exist "%~dp0ComfyUI-Director-LazySetup.exe" (
    start "" "%~dp0ComfyUI-Director-LazySetup.exe"
    exit /b 0
)

where python >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    python "%~dp0install.py" %*
    pause
    exit /b %ERRORLEVEL%
)

echo [提示 / Notice] 未找到 ComfyUI-Director-LazySetup.exe 或系统 Python，请直接从 GitHub Releases 下载单文件 ComfyUI-Director-LazySetup.exe 双击运行！
echo Please download ComfyUI-Director-LazySetup.exe from GitHub Releases and double-click to install!
pause

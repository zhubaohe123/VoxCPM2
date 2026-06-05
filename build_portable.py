import os
import shutil
import time
from pathlib import Path

ROOT_DIR = Path(r"D:\daima\VoxCPM2")
PORTABLE_DIR = ROOT_DIR.parent / "VoxCPM_Portable"

def platform_ignore(path, names):
    ignored = set()
    for name in names:
        if name in ['.git', '__pycache__', '.pytest_cache', '.venv', 'audio', 'uploads', 'lora']:
            ignored.add(name)
        elif name.endswith('.pyc') or name.endswith('.pyo'):
            ignored.add(name)
    return ignored

def voxcpm_ignore(path, names):
    ignored = set()
    for name in names:
        if name in ['.git', '__pycache__']:
            ignored.add(name)
        elif name.endswith('.pyc') or name.endswith('.pyo'):
            ignored.add(name)
    return ignored

def main():
    print("=======================================")
    print("  VoxCPM Portable Builder")
    print("=======================================")
    
    if PORTABLE_DIR.exists():
        print(f"[*] Removing existing {PORTABLE_DIR} (This may take a moment)...")
        shutil.rmtree(PORTABLE_DIR, ignore_errors=True)
        time.sleep(2)
    
    PORTABLE_DIR.mkdir(parents=True, exist_ok=True)
    app_dir = PORTABLE_DIR / "app"
    app_dir.mkdir()
    
    print("[*] Copying VoxCPM core...")
    shutil.copytree(ROOT_DIR / "VoxCPM", app_dir / "VoxCPM", ignore=voxcpm_ignore)
    
    print("[*] Copying platform web interface and models (This includes 5GB models)...")
    shutil.copytree(ROOT_DIR / "platform", app_dir / "platform", ignore=platform_ignore)
    
    print("[*] Copying Python Environment (This includes ~5.8GB dependencies)...")
    env_dir = PORTABLE_DIR / "env"
    shutil.copytree(ROOT_DIR / "platform" / ".venv", env_dir, ignore=platform_ignore)
    
    print("[*] Re-creating empty data directories...")
    for d in ['audio', 'uploads', 'lora']:
        (app_dir / "platform" / "data" / d).mkdir(parents=True, exist_ok=True)
        
    print("[*] Creating one-click startup script...")
    bat_content = """@echo off
chcp 65001 >nul
title VoxCPM 本地语音合成
echo ===================================================
echo   VoxCPM Local AI - 一键便携版
echo ===================================================
echo.
echo 本地访问地址:
echo   http://127.0.0.1:8000
echo.
echo 局域网访问地址 (其他设备):
for /f "usebackq tokens=*" %%a in (`powershell -NoProfile -Command "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | Select-Object -ExpandProperty IPAddress"`) do (
    echo   http://%%a:8000
)
echo.
echo 正在启动本地服务器，请稍候...
echo 初次启动可能需要 10-30 秒加载大模型。
echo.

cd /d "%~dp0\\app\\platform"
..\\..\\env\\Scripts\\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

pause
"""
    with open(PORTABLE_DIR / "一键启动.bat", "w", encoding="utf-8") as f:
        f.write(bat_content)
        
    print(f"\n[+] Packaging complete!")
    print(f"[+] Total size: Approx 11GB")
    print(f"[+] The portable folder is ready at: {PORTABLE_DIR}")

if __name__ == "__main__":
    main()

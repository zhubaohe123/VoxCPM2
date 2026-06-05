import os
import shutil
from pathlib import Path

MINICONDA_PATH = Path(r"D:\Miniconda3-latest-Windows-x86_64")
PORTABLE_DIR = Path(r"D:\daima\VoxCPM_Portable")
BASE_PYTHON_DIR = PORTABLE_DIR / "python_base"

def main():
    if not MINICONDA_PATH.exists():
        print(f"Error: Miniconda not found at {MINICONDA_PATH}")
        return

    print(f"Creating base python at {BASE_PYTHON_DIR}...")
    BASE_PYTHON_DIR.mkdir(parents=True, exist_ok=True)
    
    # 1. Copy DLLs and root executables
    print("Copying executables and DLLs...")
    for item in MINICONDA_PATH.iterdir():
        if item.is_file():
            if item.suffix in ['.exe', '.dll', '.pyd'] or item.name == 'LICENSE.txt':
                shutil.copy2(item, BASE_PYTHON_DIR / item.name)
                
    # 1b. Copy DLLs from Library\bin (especially for OpenSSL, SQLite, etc. in conda)
    lib_bin = MINICONDA_PATH / "Library" / "bin"
    if lib_bin.exists():
        print("Copying DLLs from Library\\bin...")
        for item in lib_bin.iterdir():
            if item.is_file() and item.suffix == '.dll':
                shutil.copy2(item, BASE_PYTHON_DIR / item.name)

    # 2. Copy DLLs folder
    if (MINICONDA_PATH / "DLLs").exists():
        print("Copying DLLs folder...")
        if (BASE_PYTHON_DIR / "DLLs").exists():
            shutil.rmtree(BASE_PYTHON_DIR / "DLLs")
        shutil.copytree(MINICONDA_PATH / "DLLs", BASE_PYTHON_DIR / "DLLs")
        
    # 3. Copy Lib (standard library), but exclude site-packages
    print("Copying Standard Library (Lib)...")
    lib_dest = BASE_PYTHON_DIR / "Lib"
    if lib_dest.exists():
        shutil.rmtree(lib_dest)
        
    def ignore_site_packages(dir_path, contents):
        if Path(dir_path).name == 'Lib':
            return ['site-packages', 'test', 'ensurepip', 'idlelib', 'turtledemo']
        return []
        
    shutil.copytree(MINICONDA_PATH / "Lib", lib_dest, ignore=ignore_site_packages)
    
    # Create the startup batch script using this standalone python
    bat_content = """@echo off
chcp 65001 >nul
title VoxCPM 本地语音合成
echo ===================================================
echo   VoxCPM Local AI - 一键便携版 (Standalone)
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
echo.

set PORTABLE_ROOT=%~dp0
set PYTHONPATH=%PORTABLE_ROOT%env\\Lib\\site-packages
cd /d "%PORTABLE_ROOT%app\\platform"

"%PORTABLE_ROOT%python_base\\python.exe" -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

pause
"""
    bat_path = PORTABLE_DIR / "一键启动.bat"
    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(bat_content)

    print("Standalone Python successfully injected!")

if __name__ == "__main__":
    main()

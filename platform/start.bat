@echo off
chcp 65001 >nul 2>&1
title VoxCPM Platform

echo ============================================
echo   VoxCPM Local Voice Synthesis Platform
echo ============================================
echo.

:: Check Python
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found. Please install Python 3.10+
    echo Download: https://www.python.org/downloads/
    pause
    exit /b 1
)

:: Set paths
set PLATFORM_DIR=%~dp0
set VOXCPM_DIR=%PLATFORM_DIR%..\VoxCPM
set DATA_DIR=%PLATFORM_DIR%data

:: Create data dirs
if not exist "%DATA_DIR%\audio" mkdir "%DATA_DIR%\audio"
if not exist "%DATA_DIR%\uploads" mkdir "%DATA_DIR%\uploads"
if not exist "%DATA_DIR%\models" mkdir "%DATA_DIR%\models"
if not exist "%DATA_DIR%\lora" mkdir "%DATA_DIR%\lora"

:: Create venv if not exists
if not exist "%PLATFORM_DIR%.venv" (
    echo [1/5] Creating Python virtual environment...
    python -m venv "%PLATFORM_DIR%.venv"
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create venv
        pause
        exit /b 1
    )
)

:: Activate venv
call "%PLATFORM_DIR%.venv\Scripts\activate.bat"

:: Set MSVC UTF-8 flag for Windows C++ compilations (e.g. editdistance)
set CL=/utf-8

:: Check PyTorch GPU availability
python -c "import torch; exit(0 if torch.cuda.is_available() else 1)" >nul 2>&1
if %errorlevel% neq 0 (
    where nvidia-smi >nul 2>&1
    if %errorlevel% equ 0 (
        echo [CUDA GPU Detected] Installing/Reinstalling PyTorch with CUDA 12.4 support...
        echo This may take several minutes depending on your network...
        pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124 --force-reinstall
    )
)

:: Install dependencies
echo [2/5] Checking platform dependencies...
pip install -q fastapi uvicorn python-multipart soundfile numpy psutil py-cpuinfo

:: Install VoxCPM dependencies
echo [3/5] Checking VoxCPM dependencies...
if exist "%VOXCPM_DIR%\pyproject.toml" (
    pip install -q -e "%VOXCPM_DIR%"
)

:: Check and download model
echo [4/5] Checking model files...
set MODEL_DIR=%DATA_DIR%\models\openbmb__VoxCPM2
if not exist "%MODEL_DIR%\config.json" (
    echo Model not found locally. Attempting to download...
    echo This may take a while depending on your network speed.
    echo.
    python "%PLATFORM_DIR%scripts\download_model.py" "%MODEL_DIR%"
)

:: Start server
echo [5/5] Starting VoxCPM Platform server...
echo.
echo ============================================
echo   Platform is running at:
echo   http://localhost:8000
echo.
echo   LAN access: http://YOUR_IP:8000
echo ============================================
echo.

cd /d "%PLATFORM_DIR%"
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

pause

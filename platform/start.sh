#!/bin/bash
set -e

echo "============================================"
echo "  VoxCPM Local Voice Synthesis Platform"
echo "============================================"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python 3 not found. Please install Python 3.10+"
    exit 1
fi

# Set paths
PLATFORM_DIR="$(cd "$(dirname "$0")" && pwd)"
VOXCPM_DIR="$PLATFORM_DIR/../VoxCPM"
DATA_DIR="$PLATFORM_DIR/data"

# Create data dirs
mkdir -p "$DATA_DIR/audio" "$DATA_DIR/uploads" "$DATA_DIR/models" "$DATA_DIR/lora"

# Create venv if not exists
if [ ! -d "$PLATFORM_DIR/.venv" ]; then
    echo "[1/5] Creating Python virtual environment..."
    python3 -m venv "$PLATFORM_DIR/.venv"
fi

# Activate venv
source "$PLATFORM_DIR/.venv/bin/activate"

# Install dependencies
echo "[2/5] Installing platform dependencies..."
pip install -q fastapi uvicorn python-multipart soundfile numpy psutil py-cpuinfo 2>/dev/null

# Install VoxCPM dependencies
echo "[3/5] Checking VoxCPM dependencies..."
if [ -f "$VOXCPM_DIR/pyproject.toml" ]; then
    pip install -q -e "$VOXCPM_DIR" 2>/dev/null
fi

# Check and download model
echo "[4/5] Checking model files..."
MODEL_DIR="$DATA_DIR/models/openbmb__VoxCPM2"
if [ ! -f "$MODEL_DIR/config.json" ]; then
    echo "Model not found locally. Attempting to download..."
    echo "This may take a while depending on your network speed."
    echo ""
    python3 -c "
import os
os.environ.setdefault('HF_ENDPOINT', 'https://hf-mirror.com')
try:
    from huggingface_hub import snapshot_download
    snapshot_download('openbmb/VoxCPM2', local_dir='$MODEL_DIR', resume_download=True)
    print('Model downloaded successfully')
except Exception as e:
    print(f'Download failed: {e}')
    print('Please download manually from:')
    print('  https://huggingface.co/openbmb/VoxCPM2')
    print('  https://modelscope.cn/models/OpenBMB/VoxCPM2')
"
fi

# Get LAN IP
LAN_IP=$(hostname -I 2>/dev/null | awk '{print $1}' || ifconfig | grep -Eo 'inet (addr:)?([0-9]*\.){3}[0-9]*' | grep -v '127.0.0.1' | awk '{print $2}' | head -1)

# Start server
echo "[5/5] Starting VoxCPM Platform server..."
echo ""
echo "============================================"
echo "  Platform is running at:"
echo "  http://localhost:8000"
echo ""
echo "  LAN access: http://${LAN_IP:-YOUR_IP}:8000"
echo "============================================"
echo ""

cd "$PLATFORM_DIR"
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

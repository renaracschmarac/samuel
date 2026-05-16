#!/bin/bash
set -e

echo "=========================================="
echo " XTTS-Voice-Cloner Installer"
echo "=========================================="
echo ""

# Check OS
if [[ "$OSTYPE" != "linux-gnu"* ]]; then
    echo "ERROR: This script only works on Linux."
    exit 1
fi

# Check Python version
PYTHON_MINOR=$(python3 --version 2>&1 | sed 's/Python 3\.\([0-9]*\).*/\1/')
if [[ "$PYTHON_MINOR" -lt 10 ]]; then
    echo "ERROR: Python 3.10+ required. Found: $(python3 --version)"
    exit 1
fi
echo "[OK] Python $(python3 --version | awk '{print $2}')"

# Check NVIDIA GPU
if command -v nvidia-smi &>/dev/null; then
    GPU=$(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | head -1)
    echo "[OK] GPU: $GPU"
else
    echo "[WARN] nvidia-smi not found. Will try CPU mode (very slow)."
fi

# Check audio
if command -v aplay &>/dev/null; then
    echo "[OK] aplay available"
elif command -v paplay &>/dev/null; then
    echo "[OK] paplay available (PulseAudio)"
else
    echo "[WARN] Neither aplay nor paplay found. Audio output may not work."
fi

# Create venv
VENV_DIR="$(dirname "$0")/xtts-venv"
echo ""
echo "[1/4] Creating virtual environment at ./xtts-venv ..."
if [[ -d "$VENV_DIR" ]]; then
    echo "       (existing venv found, skipping)"
else
    python3 -m venv "$VENV_DIR"
fi
source "$VENV_DIR/bin/activate"
echo "[OK] Virtual environment ready"

# Upgrade pip
echo ""
echo "[2/4] Upgrading pip ..."
pip install --upgrade pip -q

# Install coqui-tts
echo ""
echo "[3/4] Installing coqui-tts (this may take several minutes) ..."
pip install coqui-tts -q

# Verify install
python3 -c "from TTS.api import TTS; print('TTS version:', TTS.__version__)" || {
    echo ""
    echo "ERROR: coqui-tts installation failed."
    exit 1
}
echo "[OK] coqui-tts installed"

# Download model (auto on first use, but trigger it here)
echo ""
echo "[4/4] Verifying XTTS-v2 model download ..."
echo "      (this downloads ~1.5GB on first run — may take a few minutes)"
python3 -c "
import os
os.environ['COQUI_TOS_AGREED'] = '1'
os.environ['CUDA_VISIBLE_DEVICES'] = '0'
from TTS.api import TTS
print('  downloading model (first run only)...')
t = TTS('tts_models/multilingual/multi-dataset/xtts_v2', gpu=True)
print('  model ready')
" || {
    echo "WARNING: Model download/test failed. It will download on first server start."
}

echo ""
echo "=========================================="
echo " Installation complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "  1. Add your reference voice WAV as ./reference.wav"
echo "  2. Run:  ./run.sh"
echo ""
echo "To set a custom reference audio path, edit samuel_server.py"
echo "at the top: REFERENCE_WAV = './your_file.wav'"
echo ""
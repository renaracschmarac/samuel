#!/bin/bash
# Run the XTTS voice cloner server.
# Assumes install.sh has been run first (venv created, deps installed).

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$SCRIPT_DIR/xtts-venv"
SERVER="$SCRIPT_DIR/samuel_server.py"

if [[ ! -d "$VENV" ]]; then
    echo "ERROR: venv not found at ./xtts-venv"
    echo "  → Run install.sh first."
    exit 1
fi

if [[ ! -f "$SERVER" ]]; then
    echo "ERROR: samuel_server.py not found"
    exit 1
fi

echo "Starting XTTS-Voice-Cloner..."
"$VENV/bin/python3" "$SERVER"
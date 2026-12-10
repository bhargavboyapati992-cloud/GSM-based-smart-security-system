#!/bin/bash
# =====================================================================
# 🛡️ SMART GUARDIAN AI - RASPBERRY PI MANUAL LAUNCHER
# =====================================================================

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

mkdir -p "$DIR/authorized_faces" "$DIR/captures"

# Detect Python binary
PYTHON_BIN="python3"
if [ -f "$DIR/venv/bin/python3" ]; then
    PYTHON_BIN="$DIR/venv/bin/python3"
elif [ -f "$DIR/.venv/bin/python3" ]; then
    PYTHON_BIN="$DIR/.venv/bin/python3"
fi

echo "======================================================"
echo "🛡️ Starting Smart Guardian Vision & Voice AI Node..."
echo "Directory: $DIR"
echo "Python:    $PYTHON_BIN"
echo "======================================================"

exec "$PYTHON_BIN" "$DIR/raspberry_pi_cam_node.py"

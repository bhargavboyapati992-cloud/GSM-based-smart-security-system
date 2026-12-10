#!/bin/bash
# =====================================================================
# 🛡️ SMART GUARDIAN AI - RASPBERRY PI ZERO-TOUCH AUTOSTART INSTALLER
# Makes Raspberry Pi 4B behave like an Arduino:
# Plug in Power Cable -> Auto-boots -> Auto-runs Camera & Biometrics!
# No screen, monitor, or keyboard required.
# =====================================================================

# 1. Resolve Script & Project Directory (handles spaces in paths)
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_FILE="/etc/systemd/system/smart_guardian.service"

# 2. Determine actual logged-in user (even when invoked with sudo)
TARGET_USER="${SUDO_USER:-$USER}"
if [ "$TARGET_USER" = "root" ]; then
    # If still root, detect owner of the project directory
    DIR_OWNER="$(stat -c '%U' "$PROJECT_DIR" 2>/dev/null)"
    if [ -n "$DIR_OWNER" ] && [ "$DIR_OWNER" != "root" ]; then
        TARGET_USER="$DIR_OWNER"
    else
        TARGET_USER="pi"
    fi
fi

echo "=========================================================="
echo "🛡️  INSTALLING SMART GUARDIAN AUTONOMOUS AUTOSTART SERVICE"
echo "=========================================================="
echo "  • Directory: $PROJECT_DIR"
echo "  • Target User: $TARGET_USER"

# 3. Create necessary folders with correct permissions
mkdir -p "$PROJECT_DIR/authorized_faces"
mkdir -p "$PROJECT_DIR/captures"
touch "$PROJECT_DIR/captures/autostart.log"
chown -R "$TARGET_USER:$TARGET_USER" "$PROJECT_DIR/captures" "$PROJECT_DIR/authorized_faces" 2>/dev/null || true

# 4. Grant user access to Camera, Serial UART, GPIO, and Audio
echo "[PERMISSIONS] Adding $TARGET_USER to hardware groups (video, dialout, gpio, audio)..."
sudo usermod -a -G video,dialout,gpio,audio,input "$TARGET_USER" 2>/dev/null || true

# 5. Enable Raspberry Pi Hardware UART if raspi-config exists (frees GPIO 14/15 from serial console)
if command -v raspi-config >/dev/null 2>&1; then
    echo "[HARDWARE] Enabling UART hardware port on GPIO 14 (TX) & GPIO 15 (RX)..."
    sudo raspi-config nonint do_serial 2 2>/dev/null || true
fi

# 6. Locate Python 3 binary (supports virtualenvs if present)
PYTHON_BIN="/usr/bin/python3"
if [ -f "$PROJECT_DIR/venv/bin/python3" ]; then
    PYTHON_BIN="$PROJECT_DIR/venv/bin/python3"
elif [ -f "$PROJECT_DIR/.venv/bin/python3" ]; then
    PYTHON_BIN="$PROJECT_DIR/.venv/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="$(which python3)"
fi
echo "[PYTHON] Using: $PYTHON_BIN"

# 7. Check for essential packages (paho-mqtt, pyserial, opencv, picamera2)
echo "[DEPENDENCIES] Checking required packages..."
MISSING_PKGS=""
if ! $PYTHON_BIN -c "import cv2" 2>/dev/null; then MISSING_PKGS="$MISSING_PKGS python3-opencv"; fi
if ! $PYTHON_BIN -c "import serial" 2>/dev/null; then MISSING_PKGS="$MISSING_PKGS python3-serial"; fi
if ! $PYTHON_BIN -c "import paho.mqtt" 2>/dev/null; then MISSING_PKGS="$MISSING_PKGS python3-paho-mqtt"; fi
if ! $PYTHON_BIN -c "from picamera2 import Picamera2" 2>/dev/null; then MISSING_PKGS="$MISSING_PKGS python3-picamera2"; fi

if [ -n "$MISSING_PKGS" ]; then
    echo "[INSTALL] Installing missing system packages:$MISSING_PKGS..."
    sudo apt-get update -y >/dev/null 2>&1 || true
    sudo apt-get install -y $MISSING_PKGS || true
fi

# 7b. Run Universal Multi-WiFi Provisioning (Auto-connect to any phone hotspot / Wi-Fi)
if [ -f "$PROJECT_DIR/setup_pi_wifi.sh" ]; then
    echo "[WIFI] Provisioning multi-network Wi-Fi auto-connector..."
    bash "$PROJECT_DIR/setup_pi_wifi.sh" 2>/dev/null || true
fi

# 8. Generate Systemd Service Unit File (Properly Quoted for spaces in path)
echo "[SERVICE] Writing $SERVICE_FILE..."
sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=Smart Guardian AI Autonomous Vision & Voice Node
After=network-online.target time-sync.target
Wants=network-online.target

[Service]
Type=simple
User=$TARGET_USER
WorkingDirectory=$PROJECT_DIR
ExecStart=$PYTHON_BIN $PROJECT_DIR/raspberry_pi_cam_node.py
Restart=always
RestartSec=3
Environment=PYTHONUNBUFFERED=1
Environment=DISPLAY=
Environment=QT_QPA_PLATFORM=offscreen
StandardOutput=append:$PROJECT_DIR/captures/autostart.log
StandardError=append:$PROJECT_DIR/captures/autostart.log

[Install]
WantedBy=multi-user.target
EOF

# 9. Reload Systemd, Enable, and Start
echo "[SYSTEMD] Reloading and enabling service..."
sudo systemctl daemon-reload
sudo systemctl enable smart_guardian.service
sudo systemctl restart smart_guardian.service

# 10. Verification & Status Check
sleep 3
if systemctl is-active --quiet smart_guardian.service; then
    echo ""
    echo "=========================================================="
    echo "✅ SUCCESS! Smart Guardian is ACTIVE and RUNNING on boot!"
    echo "=========================================================="
    echo "• Whenever you plug in the Raspberry Pi USB-C power cable,"
    echo "  it will immediately start watching for PIR triggers."
    echo "• Logs: cat $PROJECT_DIR/captures/autostart.log"
    echo "• Status command: sudo systemctl status smart_guardian"
    echo "• Restart command: sudo systemctl restart smart_guardian"
    echo "=========================================================="
else
    echo ""
    echo "⚠️  Service started with warnings. Inspecting recent log:"
    echo "----------------------------------------------------------"
    tail -n 25 "$PROJECT_DIR/captures/autostart.log" 2>/dev/null || sudo journalctl -u smart_guardian -n 20 --no-pager
    echo "----------------------------------------------------------"
fi

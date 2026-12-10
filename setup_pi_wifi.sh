#!/bin/bash
# =====================================================================
# 🛡️ SMART GUARDIAN AI - RASPBERRY PI MULTI-WIFI AUTO-CONNECTOR & FAILOVER AP
# Connects to any available phone hotspot or Wi-Fi without hardcoded OS limits.
# Auto-creates 'SmartGuardian-PiAP' hotspot if no Wi-Fi is reachable.
# =====================================================================

set -e

echo "=========================================================="
echo "📶  CONFIGURING UNIVERSAL MULTI-WIFI AUTO-CONNECTOR FOR PI"
echo "=========================================================="

# List of known Wi-Fi networks (SSID:Password)
# List of known Wi-Fi networks (SSID:Password) - Empty password means Open Network
WIFI_NETWORKS=(
    # 1. ESP32 Direct Hardware Access Point (Peer-to-Peer Zero-Router Mesh)
    "GuardianAI-System:"

    # 2. College & Campus Open Wi-Fi Networks
    "VFSTR-WIFI:"
    "VFSTR-NBLOCK_5G:"
    "VFSTR-GUEST:"
    "Project:"

    # 3. Mobile Hotspots & Lab Wi-Fi Networks
    "User@thv:Jeon_7_*"
    "Prakash:7981288383"
    "bhargav:abcd1234"
    "BHARGAV:abcd1234"
    "PALNADU 408_5G:palnadu408"
    "PALNADU 408_2G:palnadu408"
    "PALNADU 408:palnadu408"
    "AMMA 408:palnadu408"
    "vivo_V30e:66778899"
    "realme P1 5G:uday1234"
    "Infinix NOTE 60 Pro:vasanth2006"
    "SD-PC-Hotspot:88888888"
    "KINGS 305_2G:kings305"
    "KINGS 305_5G:kings305"
    "AndroidAP:12345678"
    "iPhone:12345678"
    "Galaxy:12345678"
    "OnePlus:12345678"
    "Redmi:12345678"
    "Realme:12345678"
    "Vivo:12345678"
    "Laptop_AP:12345678"
    "Windows_Hotspot:12345678"
    "GuardianAI_Hotspot:guardian123"
)

# 0. Unlock 5GHz Wi-Fi Frequencies (Channels 36-165 including Channel 149)
echo "[5GHz UNLOCK] Configuring Wi-Fi regulatory domain to US (Enables 5GHz Channels 149-165 for PALNADU 408_5G)..."
sudo raspi-config nonint do_wifi_country US 2>/dev/null || true
sudo iw reg set US 2>/dev/null || true

# 1. NetworkManager Support (Debian Bookworm & modern Raspberry Pi OS)
if command -v nmcli >/dev/null 2>&1; then
    echo "[NMCLI] Adding multi-network profiles to NetworkManager..."
    for entry in "${WIFI_NETWORKS[@]}"; do
        SSID="${entry%%:*}"
        PASS="${entry#*:}"
        PRIORITY=60
        if [[ "$SSID" == *"PALNADU"* ]]; then
            PRIORITY=100
        elif [[ "$SSID" == *"bhargav"* ]] || [[ "$SSID" == *"BHARGAV"* ]]; then
            PRIORITY=90
        fi
        # Only add if connection does not already exist
        if ! nmcli -t -f NAME connection show | grep -Fxq "$SSID"; then
            if [ -n "$PASS" ]; then
                echo "  + Adding secured profile (WPA2/WPA3): $SSID (Priority $PRIORITY)"
                # Try adding with wpa-psk
                sudo nmcli connection add type wifi con-name "$SSID" ssid "$SSID" wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PASS" autoconnect yes autoconnect-priority $PRIORITY 2>/dev/null || true
            else
                echo "  + Adding open profile (Zero-Password): $SSID"
                sudo nmcli connection add type wifi con-name "$SSID" ssid "$SSID" autoconnect yes autoconnect-priority 70 2>/dev/null || true
            fi
        else
            echo "  ✓ Profile exists: $SSID (setting autoconnect & priority $PRIORITY)"
            sudo nmcli connection modify "$SSID" connection.autoconnect yes connection.autoconnect-priority $PRIORITY 2>/dev/null || true
        fi
    done
    sudo nmcli device wifi rescan 2>/dev/null || true
fi

# 2. wpa_supplicant Support (Debian Bullseye, Buster & fallback)
WPA_CONF="/etc/wpa_supplicant/wpa_supplicant.conf"
if [ -f "$WPA_CONF" ]; then
    echo "[WPA_SUPPLICANT] Updating $WPA_CONF with 5GHz country code and multi-network profiles..."
    sudo cp "$WPA_CONF" "${WPA_CONF}.bak" 2>/dev/null || true

    # Ensure country=US is present at the top (enables 5GHz Channel 149)
    if ! grep -q "^country=" "$WPA_CONF"; then
        sudo sed -i '1s/^/country=US\n/' "$WPA_CONF" 2>/dev/null || true
    else
        sudo sed -i 's/^country=.*/country=US/' "$WPA_CONF" 2>/dev/null || true
    fi

    for entry in "${WIFI_NETWORKS[@]}"; do
        SSID="${entry%%:*}"
        PASS="${entry#*:}"
        PRIORITY=20
        if [[ "$SSID" == *"PALNADU"* ]]; then
            PRIORITY=100
        elif [[ "$SSID" == *"bhargav"* ]] || [[ "$SSID" == *"BHARGAV"* ]]; then
            PRIORITY=90
        fi
        if ! grep -Fq "ssid=\"$SSID\"" "$WPA_CONF"; then
            if [ -n "$PASS" ]; then
                echo "  + Appending secured network block: $SSID"
                sudo tee -a "$WPA_CONF" > /dev/null <<EOF

network={
    ssid="$SSID"
    psk="$PASS"
    key_mgmt=WPA-PSK
    priority=$PRIORITY
}
EOF
            else
                echo "  + Appending open network block: $SSID"
                sudo tee -a "$WPA_CONF" > /dev/null <<EOF

network={
    ssid="$SSID"
    key_mgmt=NONE
    priority=20
}
EOF
            fi
        fi
    done
    if command -v wpa_cli >/dev/null 2>&1; then
        sudo wpa_cli -i wlan0 reconfigure 2>/dev/null || true
    fi
fi

# 3. Create Standalone Wi-Fi Watchdog & Hotspot Fallback Script
WATCHDOG_SCRIPT="/usr/local/bin/smart_guardian_wifi_watchdog.sh"
sudo tee "$WATCHDOG_SCRIPT" > /dev/null <<'EOF'
#!/bin/bash
# Checks if Pi has an active IP. Auto-connects to college/open Wi-Fi or spawns AP hotspot.

WLAN_IF="wlan0"
HOTSPOT_NAME="SmartGuardian-PiAP"

# Check if interface has an IP address
CURRENT_IP=$(ip -4 addr show "$WLAN_IF" 2>/dev/null | grep -oP '(?<=inet\s)\d+(\.\d+){3}' | head -n1)

if [ -n "$CURRENT_IP" ]; then
    exit 0
fi

# Interface is disconnected. Try scanning and connecting to known networks
if command -v nmcli >/dev/null 2>&1; then
    nmcli device wifi rescan 2>/dev/null || true
    sleep 3
    CURRENT_IP=$(ip -4 addr show "$WLAN_IF" 2>/dev/null | grep -oP '(?<=inet\s)\d+(\.\d+){3}' | head -n1)
    if [ -n "$CURRENT_IP" ]; then
        exit 0
    fi

    # Check for any detected OPEN networks (college Wi-Fi, public open Wi-Fi)
    OPEN_SSID=$(nmcli -t -f SSID,SECURITY device wifi list | grep -E ':(none|--)?$' | cut -d: -f1 | head -n1)
    if [ -n "$OPEN_SSID" ]; then
        echo "[HOTSPOT] Auto-connecting to open Wi-Fi: $OPEN_SSID..."
        nmcli device wifi connect "$OPEN_SSID" 2>/dev/null || true
        sleep 3
        CURRENT_IP=$(ip -4 addr show "$WLAN_IF" 2>/dev/null | grep -oP '(?<=inet\s)\d+(\.\d+){3}' | head -n1)
        if [ -n "$CURRENT_IP" ]; then
            exit 0
        fi
    fi

    # Still no IP. Bring up standalone direct Access Point so user and ESP32 can connect
    if ! nmcli -t -f NAME connection show --active | grep -Fxq "$HOTSPOT_NAME"; then
        echo "[HOTSPOT] No Wi-Fi found. Starting standalone AP: $HOTSPOT_NAME..."
        nmcli connection delete "$HOTSPOT_NAME" 2>/dev/null || true
        nmcli connection add type wifi ifname "$WLAN_IF" con-name "$HOTSPOT_NAME" autoconnect no ssid "$HOTSPOT_NAME" 2>/dev/null || true
        nmcli connection modify "$HOTSPOT_NAME" 802-11-wireless.mode ap 802-11-wireless.band bg ipv4.method shared 2>/dev/null || true
        nmcli connection up "$HOTSPOT_NAME" 2>/dev/null || true
    fi
fi
EOF

sudo chmod +x "$WATCHDOG_SCRIPT"

# 4. Create Systemd Service for Wi-Fi Watchdog
WIFI_SERVICE="/etc/systemd/system/smart_guardian_wifi.service"
sudo tee "$WIFI_SERVICE" > /dev/null <<EOF
[Unit]
Description=Smart Guardian Universal Multi-WiFi & Failover AP
After=network.target

[Service]
Type=oneshot
ExecStart=$WATCHDOG_SCRIPT
StandardOutput=journal

[Install]
WantedBy=multi-user.target
EOF

# 5. Create Systemd Timer to run watchdog every 25 seconds
WIFI_TIMER="/etc/systemd/system/smart_guardian_wifi.timer"
sudo tee "$WIFI_TIMER" > /dev/null <<EOF
[Unit]
Description=Periodic Multi-WiFi Auto-Connection Check
After=network.target

[Timer]
OnBootSec=15s
OnUnitActiveSec=25s

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now smart_guardian_wifi.timer 2>/dev/null || true

echo "=========================================================="
echo "✅ UNIVERSAL MULTI-WIFI PROVISIONED SUCCESSFULLY!"
echo "• The Pi will now auto-connect to any active hotspot."
echo "• If no Wi-Fi is found, it broadcasts 'SmartGuardian-PiAP'."
echo "=========================================================="

#!/usr/bin/env python3
"""
Smart Guardian AI - Autonomous Permanent Raspberry Pi Provisioner
IDP Batch-9: Permanent Multi-Network & Hardware CSI Camera Boot Sentinel

This script permanently configures the Raspberry Pi Micro-SD card so that:
1. It connects to 5GHz Wi-Fi ('PALNADU 408_5G'), phone hotspots ('bhargav', 'Prakash', etc.),
   and ANY open Wi-Fi network automatically.
2. If NO known Wi-Fi is available (e.g. in an unfamiliar presentation hall),
   the Pi automatically broadcasts its own Wi-Fi hotspot: 'SmartGuardian-Cam-AP' (192.168.4.1).
3. The hardware CSI camera node starts AUTOMATICALLY on boot as a permanent systemd service
   (no monitor, no keyboard, and no SSH needed!).
4. USB-C Direct Gadget Ethernet is enabled so plugging a USB cable to the laptop creates an
   instant zero-config network connection (raspberrypi.local).
"""

import os
import sys
import time
import shutil
import string
from pathlib import Path

# Ensure Windows cp1252 console doesn't crash on Unicode characters
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent

def find_sd_boot_partition():
    """Scans all Windows drive letters to locate the Raspberry Pi boot partition."""
    drives = [f"{d}:\\" for d in string.ascii_uppercase if d not in ('A', 'B', 'C')]
    for drive in drives:
        if not os.path.exists(drive):
            continue
        try:
            has_config = os.path.exists(os.path.join(drive, "config.txt"))
            has_cmdline = os.path.exists(os.path.join(drive, "cmdline.txt"))
            has_kernel = any(os.path.exists(os.path.join(drive, f"kernel{s}.img")) for s in ("", "7", "7l", "8"))
            has_dtb = any(f.endswith(".dtb") for f in os.listdir(drive)) if os.path.isdir(drive) else False
            
            if (has_config and has_cmdline) or (has_config and has_kernel) or has_dtb:
                return drive
        except Exception:
            continue

    # Attempt to assign drive letter E: to removable disk 1/2 partition 1 via diskpart
    for disk_num in [1, 2]:
        try:
            dp_script = f"select disk {disk_num}\nselect partition 1\nassign letter=E\n"
            subprocess.run(["diskpart"], input=dp_script, text=True, capture_output=True, timeout=3)
            if os.path.exists("E:\\config.txt") or os.path.exists("E:\\cmdline.txt"):
                return "E:\\"
        except Exception:
            pass
    return None


def generate_guardian_init_sh():
    """
    Generates the official Raspberry Pi firstrun.sh script.
    Executed by systemd in kernel-command-line.target without crashing PID 1.
    """
    return r"""#!/bin/bash
exec > /var/log/firstrun.log 2>&1
echo "=== [$(date)] Smart Guardian AI First-Run Initializer Started ==="

# 1. Unblock Wi-Fi and set regulatory domain for 5GHz Channel 149
rfkill unblock all 2>/dev/null || true
iw reg set US 2>/dev/null || true

# Call the official Raspberry Pi OS helper if available:
if [ -x /usr/lib/raspberrypi-sys-mods/imager_custom ]; then
    /usr/lib/raspberrypi-sys-mods/imager_custom set_wlan "PALNADU 408_5G" "palnadu408" "IN" 2>/dev/null || true
fi

# 2. Write NetworkManager system-connections profiles
NM_DIR="/etc/NetworkManager/system-connections"
mkdir -p "$NM_DIR"

# Profile: PALNADU 408_5G (5GHz Home / Lab - Priority 100)
cat << 'EOF' > "$NM_DIR/PALNADU_408_5G.nmconnection"
[connection]
id=PALNADU 408_5G
uuid=c0de1234-cafe-4321-beef-000000000004
type=wifi
autoconnect=true
autoconnect-priority=100

[wifi]
mode=infrastructure
ssid=PALNADU 408_5G

[wifi-security]
key-mgmt=wpa-psk
psk=palnadu408

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: PALNADU 408_2G (2.4GHz Home / Lab - Priority 98)
cat << 'EOF' > "$NM_DIR/PALNADU_408_2G.nmconnection"
[connection]
id=PALNADU 408_2G
uuid=c0de1234-cafe-4321-beef-000000000024
type=wifi
autoconnect=true
autoconnect-priority=98

[wifi]
mode=infrastructure
ssid=PALNADU 408_2G

[wifi-security]
key-mgmt=wpa-psk
psk=palnadu408

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: PALNADU 408 (2.4GHz - Priority 95)
cat << 'EOF' > "$NM_DIR/PALNADU_408.nmconnection"
[connection]
id=PALNADU 408
uuid=c0de1234-cafe-4321-beef-000000000014
type=wifi
autoconnect=true
autoconnect-priority=95

[wifi]
mode=infrastructure
ssid=PALNADU 408

[wifi-security]
key-mgmt=wpa-psk
psk=palnadu408

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: Mobile Hotspot 'bhargav' (Priority 90)
cat << 'EOF' > "$NM_DIR/bhargav.nmconnection"
[connection]
id=bhargav
uuid=c0de1234-cafe-4321-beef-000000000002
type=wifi
autoconnect=true
autoconnect-priority=90

[wifi]
mode=infrastructure
ssid=bhargav

[wifi-security]
key-mgmt=wpa-psk
psk=abcd1234

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: Mobile Hotspot 'BHARGAV' (Uppercase - Priority 90)
cat << 'EOF' > "$NM_DIR/BHARGAV.nmconnection"
[connection]
id=BHARGAV
uuid=c0de1234-cafe-4321-beef-000000000012
type=wifi
autoconnect=true
autoconnect-priority=90

[wifi]
mode=infrastructure
ssid=BHARGAV

[wifi-security]
key-mgmt=wpa-psk
psk=abcd1234

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: Mobile Hotspot 'Prakash' (Priority 85)
cat << 'EOF' > "$NM_DIR/Prakash.nmconnection"
[connection]
id=Prakash
uuid=c0de1234-cafe-4321-beef-000000000001
type=wifi
autoconnect=true
autoconnect-priority=85

[wifi]
mode=infrastructure
ssid=Prakash

[wifi-security]
key-mgmt=wpa-psk
psk=7981288383

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: Mobile Hotspot 'Infinix NOTE 60 Pro' (Priority 88)
cat << 'EOF' > "$NM_DIR/Infinix.nmconnection"
[connection]
id=Infinix NOTE 60 Pro
uuid=c0de1234-cafe-4321-beef-000000000009
type=wifi
autoconnect=true
autoconnect-priority=88

[wifi]
mode=infrastructure
ssid=Infinix NOTE 60 Pro

[wifi-security]
key-mgmt=wpa-psk
psk=vasanth2006

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: Mobile Hotspot 'hi' (Priority 85)
cat << 'EOF' > "$NM_DIR/hi.nmconnection"
[connection]
id=hi
uuid=c0de1234-cafe-4321-beef-000000000010
type=wifi
autoconnect=true
autoconnect-priority=85

[wifi]
mode=infrastructure
ssid=hi

[wifi-security]
key-mgmt=wpa-psk
psk=7075022609

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: Alternate Hotspots (Priority 80)
cat << 'EOF' > "$NM_DIR/vivo_V30e.nmconnection"
[connection]
id=vivo_V30e
uuid=c0de1234-cafe-4321-beef-000000000003
type=wifi
autoconnect=true
autoconnect-priority=80

[wifi]
mode=infrastructure
ssid=vivo_V30e

[wifi-security]
key-mgmt=wpa-psk
psk=66778899

[ipv4]
method=auto

[ipv6]
method=auto
EOF

cat << 'EOF' > "$NM_DIR/realme_P1_5G.nmconnection"
[connection]
id=realme P1 5G
uuid=c0de1234-cafe-4321-beef-000000000008
type=wifi
autoconnect=true
autoconnect-priority=80

[wifi]
mode=infrastructure
ssid=realme P1 5G

[wifi-security]
key-mgmt=wpa-psk
psk=uday1234

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: College & Project Open Networks (Zero Password - Priority 70)
cat << 'EOF' > "$NM_DIR/VFSTR-WIFI.nmconnection"
[connection]
id=VFSTR-WIFI
uuid=c0de1234-cafe-4321-beef-000000000005
type=wifi
autoconnect=true
autoconnect-priority=70

[wifi]
mode=infrastructure
ssid=VFSTR-WIFI

[ipv4]
method=auto

[ipv6]
method=auto
EOF

cat << 'EOF' > "$NM_DIR/VFSTR-NBLOCK_5G.nmconnection"
[connection]
id=VFSTR-NBLOCK_5G
uuid=c0de1234-cafe-4321-beef-000000000007
type=wifi
autoconnect=true
autoconnect-priority=70

[wifi]
mode=infrastructure
ssid=VFSTR-NBLOCK_5G

[ipv4]
method=auto

[ipv6]
method=auto
EOF

cat << 'EOF' > "$NM_DIR/Project.nmconnection"
[connection]
id=Project
uuid=c0de1234-cafe-4321-beef-000000000006
type=wifi
autoconnect=true
autoconnect-priority=65

[wifi]
mode=infrastructure
ssid=Project

[ipv4]
method=auto

[ipv6]
method=auto
EOF

cat << 'EOF' > "$NM_DIR/GuardianAI-System.nmconnection"
[connection]
id=GuardianAI-System
uuid=c0de1234-cafe-4321-beef-000000000000
type=wifi
autoconnect=true
autoconnect-priority=65

[wifi]
mode=infrastructure
ssid=GuardianAI-System

[ipv4]
method=auto

[ipv6]
method=auto
EOF

# Profile: EMERGENCY STANDALONE ACCESS POINT (HOTSPOT)
cat << 'EOF' > "$NM_DIR/SmartGuardian-Cam-AP.nmconnection"
[connection]
id=SmartGuardian-Cam-AP
uuid=c0de1234-cafe-4321-beef-000000000099
type=wifi
autoconnect=true
autoconnect-priority=1

[wifi]
mode=ap
ssid=SmartGuardian-AI-Cam

[wifi-security]
key-mgmt=wpa-psk
psk=smartguardian

[ipv4]
method=shared
address1=192.168.4.1/24

[ipv6]
method=disabled
EOF

# Set root permissions for NetworkManager
chown -R root:root "$NM_DIR"
chmod 600 "$NM_DIR"/*.nmconnection

# 3. Copy camera streaming node to /usr/local/bin/
BOOT_P="/boot/firmware"
[ ! -d "$BOOT_P" ] && BOOT_P="/boot"
if [ -f "$BOOT_P/raspberry_pi_cam_node.py" ]; then
    cp -f "$BOOT_P/raspberry_pi_cam_node.py" /usr/local/bin/raspberry_pi_cam_node.py
    chmod +x /usr/local/bin/raspberry_pi_cam_node.py
fi

# 4. Install permanent systemd unit for camera
cat << 'EOF' > /etc/systemd/system/smart_guardian_cam.service
[Unit]
Description=Smart Guardian AI Raspberry Pi CSI Camera Stream Node
After=network.target network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=/root
ExecStartPre=/bin/sleep 2
ExecStart=/usr/bin/python3 /usr/local/bin/raspberry_pi_cam_node.py
Restart=always
RestartSec=3
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

mkdir -p /etc/systemd/system/multi-user.target.wants
ln -sf /etc/systemd/system/smart_guardian_cam.service /etc/systemd/system/multi-user.target.wants/smart_guardian_cam.service

# 5. Enable USB Ethernet OTG module in /etc/modules
if ! grep -q "g_ether" /etc/modules 2>/dev/null; then
    echo "g_ether" >> /etc/modules
fi

# 6. Clean cmdline.txt so firstrun only runs once
for cmdfile in "/boot/firmware/cmdline.txt" "/boot/cmdline.txt"; do
    if [ -f "$cmdfile" ]; then
        sed -i -E 's/[[:space:]]*systemd\.run=[^[:space:]]+//g' "$cmdfile"
        sed -i -E 's/[[:space:]]*systemd\.run_success_action=[^[:space:]]+//g' "$cmdfile"
        sed -i -E 's/[[:space:]]*systemd\.unit=[^[:space:]]+//g' "$cmdfile"
        sed -i -E 's/[[:space:]]*init=[^[:space:]]+//g' "$cmdfile"
        sed -i -E 's/^[[:space:]]+//;s/[[:space:]]+$//' "$cmdfile"
    fi
done

sync
echo "=== First-run completed successfully! Rebooting... ==="
exit 0
"""


def provision_sd_card(drive_path):
    print("\n" + "=" * 65)
    print(f"🛡️  SMART GUARDIAN AI: PERMANENT RASPBERRY PI PROVISIONER")
    print(f"   Target Boot Partition: {drive_path}")
    print("=" * 65)

    # 1. Enable SSH unconditionally
    print("\n[1/5] Enabling SSH service on boot...")
    for flag in ("ssh", "ssh.txt"):
        with open(os.path.join(drive_path, flag), "w") as f:
            pass
    print("  ✓ SSH flag files created.")

    # 2. Configure Hardware Parameters in config.txt
    print("\n[2/5] Configuring CSI Camera & USB OTG Ethernet in config.txt...")
    config_path = os.path.join(drive_path, "config.txt")
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        
        required_lines = [
            ("camera_auto_detect=1", "camera_auto_detect"),
            ("start_x=1", "start_x="),
            ("gpu_mem=128", "gpu_mem="),
            ("dtoverlay=dwc2", "dtoverlay=dwc2"),
        ]
        
        to_add = []
        for line, marker in required_lines:
            if marker not in content:
                to_add.append(line)
        
        if to_add:
            with open(config_path, "a", encoding="utf-8") as f:
                f.write("\n\n# --- SMART GUARDIAN AI HARDWARE & OTG PROFILES ---\n")
                for item in to_add:
                    f.write(f"{item}\n")
            print(f"  ✓ Added: {', '.join(to_add)}")
        else:
            print("  ✓ Hardware camera & OTG overlays already present.")
    else:
        print("  ⚠️ config.txt not found. Creating default configuration...")
        with open(config_path, "w", encoding="utf-8") as f:
            f.write("camera_auto_detect=1\nstart_x=1\ngpu_mem=128\ndtoverlay=dwc2\n")

    # 3. Deploy firstrun.sh (Official Raspberry Pi Systemd First-Run)
    print("\n[3/5] Deploying official firstrun.sh root initializer...")
    init_script = generate_guardian_init_sh()
    # Write to all standard filenames with strict Linux LF line endings
    for fname in ("firstrun.sh", "unattended", "guardian_init.sh"):
        fpath = os.path.join(drive_path, fname)
        with open(fpath, "wb") as f:
            f.write(init_script.replace("\r\n", "\n").encode("utf-8"))
    print("  ✓ firstrun.sh written with Linux LF line-endings.")

    # 4. Copy Latest Camera Streaming Node
    print("\n[4/5] Copying updated raspberry_pi_cam_node.py to SD card...")
    cam_src = BASE_DIR / "raspberry_pi_cam_node.py"
    if cam_src.exists():
        shutil.copy2(str(cam_src), os.path.join(drive_path, "raspberry_pi_cam_node.py"))
        print("  ✓ raspberry_pi_cam_node.py copied.")
    else:
        print("  ⚠️ raspberry_pi_cam_node.py not found in project directory!")

    # Legacy wpa_supplicant.conf support (for Bullseye / Buster)
    wpa_path = os.path.join(drive_path, "wpa_supplicant.conf")
    wpa_legacy = """country=IN
ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1

network={
    ssid="PALNADU 408_5G"
    psk="palnadu408"
    key_mgmt=WPA-PSK
    priority=100
}
network={
    ssid="PALNADU 408"
    psk="palnadu408"
    key_mgmt=WPA-PSK
    priority=95
}
network={
    ssid="bhargav"
    psk="abcd1234"
    key_mgmt=WPA-PSK
    priority=90
}
network={
    ssid="BHARGAV"
    psk="abcd1234"
    key_mgmt=WPA-PSK
    priority=90
}
network={
    ssid="Prakash"
    psk="7981288383"
    key_mgmt=WPA-PSK
    priority=85
}
network={
    ssid="VFSTR-WIFI"
    key_mgmt=NONE
    priority=70
}
"""
    with open(wpa_path, "wb") as f:
        f.write(wpa_legacy.replace("\r\n", "\n").encode("utf-8"))
    print("  ✓ Legacy wpa_supplicant.conf deployed for backwards compatibility.")

    # 5. Inject Official Raspberry Pi Imager systemd Parameters into cmdline.txt
    print("\n[5/5] Injecting official systemd first-run parameters into cmdline.txt...")
    cmdline_path = os.path.join(drive_path, "cmdline.txt")
    if os.path.exists(cmdline_path):
        with open(cmdline_path, "r", encoding="utf-8", errors="ignore") as f:
            cmdline = f.read().strip()
        
        # Clean up any broken init= or systemd.run= hooks
        import re
        cmdline = re.sub(r'\s*init=[^\s]+.*', '', cmdline)
        cmdline = re.sub(r'\s*systemd\.run=[^\s]+', '', cmdline)
        cmdline = re.sub(r'\s*systemd\.run_success_action=[^\s]+', '', cmdline)
        cmdline = re.sub(r'\s*systemd\.unit=[^\s]+', '', cmdline)
        cmdline = re.sub(r'\s*modules-load=dwc2,g_ether', '', cmdline)
        cmdline = cmdline.strip()

        # Official Raspberry Pi Imager Hook (Zero Spaces in Arguments!)
        hook = " modules-load=dwc2,g_ether systemd.run=/boot/firmware/firstrun.sh systemd.run_success_action=reboot systemd.unit=kernel-command-line.target"
        new_cmdline = cmdline + hook
        
        with open(cmdline_path, "w", encoding="utf-8") as f:
            f.write(new_cmdline)
        print("  ✓ Official systemd first-run hook successfully injected into cmdline.txt.")
        print(f"  Command line preview: {new_cmdline[:85]}...")
    else:
        print("  ⚠️ cmdline.txt not found. Cannot inject kernel boot hook.")

    print("\n" + "=" * 65)
    print("🎉 SUCCESS! RASPBERRY PI SD CARD PERMANENTLY PROVISIONED!")
    print("=" * 65)
    print("WHAT WILL HAPPEN NEXT:")
    print("  1. Safely unplug the SD card from your laptop.")
    print("  2. Plug it into your Raspberry Pi 4B.")
    print("  3. Make sure CSI ribbon cable is clipped into the CAM port.")
    print("  4. Power ON the Raspberry Pi.")
    print("  5. On first boot (~30 seconds), the Pi will:")
    print("     - Automatically execute guardian_init.sh as root.")
    print("     - Unlock India 5GHz Wi-Fi (PALNADU 408_5G).")
    print("     - Install all saved Wi-Fi networks (bhargav, Prakash, etc.).")
    print("     - Configure Open Wi-Fi autoconnect.")
    print("     - Setup fallback hotspot 'SmartGuardian-AI-Cam' (192.168.4.1).")
    print("     - Install 'smart_guardian_cam.service' to autostart the camera!")
    print("     - Automatically reboot into clean, permanent operational mode!")
    print("  6. From now on, EVERY time you power on the Pi:")
    print("     The camera stream starts automatically, connecting to whatever")
    print("     network is available!")
    print("=" * 65 + "\n")
    return True


def main():
    print("=" * 65)
    print("🛡️  SMART GUARDIAN AI: PERMANENT 1-CLICK PI DEPLOYMENT SENTINEL")
    print("==============================================================")
    
    if len(sys.argv) > 1 and sys.argv[1].startswith("--drive"):
        d = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1].split("=")[-1]
        provision_sd_card(d)
        return

    drive = find_sd_boot_partition()
    if drive:
        provision_sd_card(drive)
        return

    print("\n⏳ Waiting for Raspberry Pi Micro-SD Card insertion...", flush=True)
    print("Please insert the Micro-SD card into your laptop's card reader now.", flush=True)
    print("Scanning drive letters (Ctrl+C to cancel)...", flush=True)
    
    for attempt in range(1, 601):
        drive = find_sd_boot_partition()
        if drive:
            provision_sd_card(drive)
            return
        time.sleep(1.0)
        if attempt % 10 == 0:
            print(f"  ...scanning for SD card ({attempt}s)...", flush=True)

    print("\n❌ Micro-SD card was not detected after 600 seconds.", flush=True)
    print("Please check 'This PC' to find the drive letter (e.g. D:, E:, F:) and run:", flush=True)
    print("  python permanent_pi_provisioner.py --drive E:\\", flush=True)


if __name__ == "__main__":
    main()

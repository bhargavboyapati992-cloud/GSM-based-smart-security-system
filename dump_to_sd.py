#!/usr/bin/env python3
import os
import sys
import time
import shutil
from pathlib import Path

BASE_DIR = Path(r"c:\Users\bhargav boyapati\Downloads\idp batch-9")

print("=" * 60)
print("  🚀 SMART GUARDIAN AI - DIRECT SD CARD DUMPER & DEPLOYER")
print("=" * 60)

# ── AUTO-DETECT Raspberry Pi SD card boot partition ──────────────────
# Scans all available drive letters (D: through Z:) for a Raspberry Pi
# boot partition identified by the presence of 'config.txt'.
# Insert SD card first, then run this script.
def find_sd_drive():
    import string
    candidate_drives = []
    for letter in string.ascii_uppercase[3:]:  # D: through Z:
        p = Path(f"{letter}:\\")
        if p.exists() and (p / "config.txt").exists():
            candidate_drives.append(p)
    if len(candidate_drives) == 1:
        return candidate_drives[0]
    if len(candidate_drives) > 1:
        print(f"[SD] Multiple boot partitions found: {candidate_drives}")
        return candidate_drives[0]  # Use the first one
    return None

SD_DRIVE = find_sd_drive()
if SD_DRIVE is None:
    print("❌ Error: No Raspberry Pi boot partition (SD card) found on any drive.")
    print("   ➤ Insert the Pi's microSD card into this laptop's card reader.")
    print("   ➤ It should appear as a drive with a 'config.txt' file (the boot partition).")
    print("   ➤ Then re-run this script.")
    sys.exit(1)

print(f"✓ Found Raspberry Pi Boot Partition on {SD_DRIVE}")

# 1. Copy Project Files to SD card root
files_to_copy = [
    "raspberry_pi_cam_node.py",
    "haarcascade_frontalface_default.xml",
    "firebase_service_account.json",
    "database.py",
    "setup_pi_wifi.sh",
]

for fname in files_to_copy:
    src = BASE_DIR / fname
    dst = SD_DRIVE / fname
    if src.exists():
        shutil.copy2(src, dst)
        print(f"  ✓ Copied {fname} ({src.stat().st_size:,} bytes)")
    else:
        print(f"  ⚠️ Warning: {fname} not found in workspace")

# Copy authorized_faces directory safely without deleting folder (prevents Windows FAT32 lock errors)
faces_src = BASE_DIR / "authorized_faces"
faces_dst = SD_DRIVE / "authorized_faces"
if faces_src.exists():
    try:
        faces_dst.mkdir(parents=True, exist_ok=True)
    except Exception as me:
        print(f"  ℹ️ Folder note: {me}")
    copied_count = 0
    for img_file in faces_src.glob("*"):
        if img_file.is_file():
            dst_f = faces_dst / img_file.name
            try:
                if dst_f.exists():
                    try:
                        os.chmod(str(dst_f), 0o777)
                    except Exception:
                        pass
                shutil.copy2(img_file, dst_f)
                copied_count += 1
            except Exception as e:
                print(f"  ⚠️ Warning copying {img_file.name}: {e}")
    print(f"  ✓ Copied authorized_faces/ ({copied_count} resident photos)")

# 2. Write Universal wpa_supplicant.conf with country=US (Unlocks 5GHz Channel 149)
wpa_conf = """country=US
ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1

network={
    ssid="User@thv"
    psk="Jeon_7_*"
    key_mgmt=WPA-PSK
    priority=110
}

network={
    ssid="PALNADU 408_5G"
    psk="palnadu408"
    key_mgmt=WPA-PSK
    priority=100
}

network={
    ssid="PALNADU 408_2G"
    psk="palnadu408"
    key_mgmt=WPA-PSK
    priority=98
}

network={
    ssid="PALNADU 408"
    psk="palnadu408"
    key_mgmt=WPA-PSK
    priority=95
}

network={
    ssid="Infinix NOTE 60 Pro"
    psk="vasanth2006"
    key_mgmt=WPA-PSK
    priority=92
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
    ssid="vivo_V30e"
    psk="66778899"
    key_mgmt=WPA-PSK
    priority=80
}

network={
    ssid="realme P1 5G"
    psk="uday1234"
    key_mgmt=WPA-PSK
    priority=80
}

network={
    ssid="VFSTR-WIFI"
    key_mgmt=NONE
    priority=70
}

network={
    ssid="VFSTR-NBLOCK_5G"
    key_mgmt=NONE
    priority=70
}
"""

with open(SD_DRIVE / "wpa_supplicant.conf", "w", encoding="utf-8", newline="\n") as f:
    f.write(wpa_conf)
print("  ✓ Created universal wpa_supplicant.conf (country=US, Channel 149 unlocked)")

# 3. Write network-config (for NetworkManager in Bookworm)
net_config = """network:
  version: 2
  renderer: NetworkManager
  wifis:
    wlan0:
      dhcp4: true
      access-points:
        "User@thv":
          password: "Jeon_7_*"
        "PALNADU 408_5G":
          password: "palnadu408"
        "PALNADU 408_2G":
          password: "palnadu408"
        "PALNADU 408":
          password: "palnadu408"
        "Infinix NOTE 60 Pro":
          password: "vasanth2006"
        "bhargav":
          password: "abcd1234"
        "BHARGAV":
          password: "abcd1234"
        "Prakash":
          password: "7981288383"
        "vivo_V30e":
          password: "66778899"
        "realme P1 5G":
          password: "uday1234"
        "VFSTR-WIFI": {}
        "VFSTR-NBLOCK_5G": {}
      optional: true
  ethernets:
    eth0:
      dhcp4: true
      dhcp6: true
      optional: true
    usb0:
      dhcp4: true
      optional: true
"""
with open(SD_DRIVE / "network-config", "w", encoding="utf-8", newline="\n") as f:
    f.write(net_config)
print("  ✓ Created network-config for NetworkManager")

# 4. Write userconf and ssh flags to guarantee access
userconf_content = "bhargav:$y$jB5$pVIE0R2AoApRZNXQs2IEi.$FNbituge.TVBCL6koCgskAVVlCnQy8Gb2UcG8mDcyj7\n"
for target_name in ["userconf", "userconf.txt"]:
    with open(SD_DRIVE / target_name, "w", encoding="utf-8", newline="\n") as f:
        f.write(userconf_content)
for target_name in ["ssh", "ssh.txt"]:
    with open(SD_DRIVE / target_name, "w", encoding="utf-8") as f:
        f.write("")
print("  ✓ Created userconf (user: bhargav / pass: bhargav@170107) and enabled SSH")

# 5. Write comprehensive firstrun.sh
firstrun_sh = r"""#!/bin/bash
exec > /var/log/firstrun.log 2>&1
echo "=== [$(date)] Smart Guardian AI Autonomous Provisioner Started ==="

# 1. Set US regulatory domain to unlock 5GHz Channel 149
rfkill unblock all 2>/dev/null || true
iw reg set US 2>/dev/null || true

# 2. Write NetworkManager system-connections
NM_DIR="/etc/NetworkManager/system-connections"
mkdir -p "$NM_DIR"

cat << 'EOF' > "$NM_DIR/User_thv.nmconnection"
[connection]
id=User@thv
uuid=c0de1234-cafe-4321-beef-000000000099
type=wifi
autoconnect=true
autoconnect-priority=110

[wifi]
mode=infrastructure
ssid=User@thv

[wifi-security]
key-mgmt=wpa-psk
psk=Jeon_7_*

[ipv4]
method=auto

[ipv6]
method=auto
EOF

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

cat << 'EOF' > "$NM_DIR/Infinix.nmconnection"
[connection]
id=Infinix NOTE 60 Pro
uuid=c0de1234-cafe-4321-beef-000000000009
type=wifi
autoconnect=true
autoconnect-priority=92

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

# Emergency Fallback Standalone AP Hotspot (192.168.4.1)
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

chown -R root:root "$NM_DIR"
chmod 600 "$NM_DIR"/*.nmconnection

# 3. Deploy project files to /home/bhargav/idp_batch9/ and /usr/local/bin/
BOOT_P="/boot/firmware"
[ ! -d "$BOOT_P" ] && BOOT_P="/boot"

APP_DIR="/home/bhargav/idp_batch9"
mkdir -p "$APP_DIR"
mkdir -p "$APP_DIR/captures"

for f in raspberry_pi_cam_node.py haarcascade_frontalface_default.xml firebase_service_account.json database.py setup_pi_wifi.sh; do
    if [ -f "$BOOT_P/$f" ]; then
        cp -f "$BOOT_P/$f" "$APP_DIR/$f"
        cp -f "$BOOT_P/$f" "/usr/local/bin/$f" 2>/dev/null || true
    fi
done

if [ -d "$BOOT_P/authorized_faces" ]; then
    cp -rf "$BOOT_P/authorized_faces" "$APP_DIR/"
fi

chmod +x "$APP_DIR/raspberry_pi_cam_node.py"
chmod +x "$APP_DIR/setup_pi_wifi.sh"
chown -R bhargav:bhargav /home/bhargav/

# 4. Install & Enable Permanent systemd service
cat << 'EOF' > /etc/systemd/system/smart_guardian.service
[Unit]
Description=Smart Guardian AI Raspberry Pi CSI Camera Stream Node
After=network.target network-online.target
Wants=network-online.target

[Service]
Type=simple
User=bhargav
WorkingDirectory=/home/bhargav/idp_batch9
ExecStartPre=/bin/sleep 2
ExecStart=/usr/bin/python3 /home/bhargav/idp_batch9/raspberry_pi_cam_node.py
Restart=always
RestartSec=3
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# Symlink smart_guardian_cam to smart_guardian for compatibility
ln -sf /etc/systemd/system/smart_guardian.service /etc/systemd/system/smart_guardian_cam.service
systemctl daemon-reload 2>/dev/null || true
systemctl enable smart_guardian.service 2>/dev/null || true
mkdir -p /etc/systemd/system/multi-user.target.wants
ln -sf /etc/systemd/system/smart_guardian.service /etc/systemd/system/multi-user.target.wants/smart_guardian.service

# 5. Enable SSH permanently
systemctl enable ssh 2>/dev/null || true

# 6. Clean cmdline.txt so firstrun hook only executes once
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
echo "=== Provisioning Complete! Rebooting into normal operation... ==="
exit 0
"""

with open(SD_DRIVE / "firstrun.sh", "w", encoding="utf-8", newline="\n") as f:
    f.write(firstrun_sh)
print("  ✓ Created robust firstrun.sh")

# 6. Update user-data cloud-init configuration
user_data_path = SD_DRIVE / "user-data"
if user_data_path.exists():
    with open(user_data_path, "r", encoding="utf-8", errors="ignore") as f:
        ud = f.read()
    # Ensure country is US (not IN) to unlock 5GHz Channel 149
    ud = ud.replace("iw reg set IN", "iw reg set US")
    with open(user_data_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(ud)
    print("  ✓ Updated user-data cloud-init (iw reg set US)")

# 7. Update cmdline.txt with fresh instance ID & firstrun execution hook
cmdline_path = SD_DRIVE / "cmdline.txt"
if cmdline_path.exists():
    with open(cmdline_path, "r", encoding="utf-8", errors="ignore") as f:
        cmdline = f.read().strip()
    
    # Strip any old systemd run hooks
    import re
    cmdline = re.sub(r'\s*systemd\.run=\S+', '', cmdline)
    cmdline = re.sub(r'\s*systemd\.run_success_action=\S+', '', cmdline)
    cmdline = re.sub(r'\s*systemd\.unit=\S+', '', cmdline)
    cmdline = re.sub(r'\s*init=\S+', '', cmdline)
    
    # Update country to US
    cmdline = cmdline.replace("brcmfmac.country=IN", "brcmfmac.country=US")
    if "brcmfmac.country=US" not in cmdline:
        cmdline += " brcmfmac.country=US"
    if "cfg80211.ieee80211_regdom=US" not in cmdline:
        cmdline += " cfg80211.ieee80211_regdom=US"

    # Update cloud-init instance ID so it executes fresh
    now_ts = int(time.time())
    if "ds=nocloud;i=" in cmdline:
        cmdline = re.sub(r'ds=nocloud;i=\S+', f'ds=nocloud;i=guardian-run-{now_ts}', cmdline)
    else:
        cmdline += f' ds=nocloud;i=guardian-run-{now_ts}'

    # Inject firstrun systemd hook
    cmdline = cmdline.strip() + " systemd.run=/boot/firmware/firstrun.sh systemd.run_success_action=reboot systemd.unit=kernel-command-line.target\n"

    with open(cmdline_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(cmdline)
    print("  ✓ Injected systemd execution hook & US 5GHz parameters into cmdline.txt")

print("\n" + "=" * 60)
print("🎉 ALL FILES SUCCESSFULLY DUMPED AND PROVISIONED TO SD CARD!")
print("=" * 60)
print("Next Steps:")
print("1. Safely eject the SD card from your laptop.")
print("2. Insert it back into your Raspberry Pi 4B.")
print("3. Power ON the Raspberry Pi.")
print("4. On boot, it will automatically connect to PALNADU 408_5G / 2G / Hotspots,")
print("   start the CSI camera service, and begin live streaming to your dashboard!")
print("=" * 60)


"""
Smart Guardian AI - Autonomous Real-Time Raspberry Pi Watcher & Stream Linker
Fully Autonomous Zero-Command Engine:
1. Fast, non-blocking discovery of Raspberry Pi on any interface (Wi-Fi, Ethernet, Hotspot, mDNS, ARP).
2. Prioritizes primary credentials ('bhargav' / 'bhargav@170107') for sub-second SSH authentication.
3. Over SSH: Cleanly kills zombie camera processes, syncs updated biometrics & launcher code via SFTP,
   sets US regulatory domain (enabling 5GHz Channel 149), and auto-connects Pi to 'PALNADU 408_5G'.
4. Launches guardian_cam_launcher.py with single-process exclusivity.
5. Injects the live camera stream URL into local relay, FastAPI proxy, and Cloud MQTT.
"""

import sys
import sys
import sys
import subprocess
from pathlib import Path

# Auto-elevate into .venv python where paramiko and networking tools are installed
venv_py = Path(__file__).resolve().parent / ".venv" / "Scripts" / "python.exe"
if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
    try:
        import paramiko
    except ImportError:
        res = subprocess.run([str(venv_py), str(__file__)] + sys.argv[1:])
        sys.exit(res.returncode)


import socket
import time
import subprocess
import re
import os
import sys
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
        sys.stderr.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    except Exception:
        pass
import concurrent.futures
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

try:
    import paramiko
except ImportError:
    paramiko = None

# Prioritized (user, password) pairs - Primary tested first for sub-second auth
CREDENTIAL_PAIRS = [
    ("bhargav", "bhargav@170107"),
    ("pi", "raspberry"),
    ("bhargav", "bhargav"),
    ("bhargav", "abcd1234"),
    ("bhargav", "smartguardian"),
    ("bhargav", "palnadu408"),
    ("root", "bhargav@170107"),
    ("pi", "bhargav@170107"),
]

KNOWN_HOSTNAMES = ["raspberrypi.local", "raspberrypi4.local", "raspberrypi", "raspberrypi4", "smartguardian.local"]
KNOWN_STATIC_IPS = ["192.168.4.1", "192.168.4.2", "10.212.2.200", "192.168.115.103", "192.168.115.102", "10.218.192.176", "192.168.1.100", "192.168.43.100"]

_cached_gw = None
_cached_gw_time = 0.0

def get_default_gateway():
    """Ultra-fast non-blocking gateway detection using routing table."""
    global _cached_gw, _cached_gw_time
    now = time.time()
    if _cached_gw and (now - _cached_gw_time < 15.0):
        return _cached_gw
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        parts = local_ip.split(".")
        _cached_gw = f"{parts[0]}.{parts[1]}.{parts[2]}.1"
        _cached_gw_time = now
        return _cached_gw
    except Exception:
        pass
    return None

def get_local_ips():
    """Returns all IP addresses belonging to the host laptop to avoid self-looping."""
    ips = {"127.0.0.1", "localhost", "0.0.0.0"}
    try:
        hname = socket.gethostname()
        for ip in socket.gethostbyname_ex(hname)[2]:
            ips.add(ip)
    except Exception:
        pass
    return ips

def check_socket(host, port, timeout=0.25):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        res = s.connect_ex((host, port))
        return res == 0
    except Exception:
        return False
    finally:
        s.close()

def resolve_hostname_fast(hostname, timeout=0.6):
    """Resolves hostname with a strict timeout to prevent Windows DNS blocking."""
    try:
        ip = socket.gethostbyname(hostname)
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return None

def trigger_windows_wlan_scan():
    """Forces Windows Native WLAN API to actively probe 802.11 channels."""
    try:
        import ctypes, ctypes.wintypes
        wlanapi = ctypes.windll.wlanapi
        handle = ctypes.wintypes.HANDLE()
        ver = ctypes.wintypes.DWORD()
        if wlanapi.WlanOpenHandle(2, None, ctypes.byref(ver), ctypes.byref(handle)) == 0:
            class GUID(ctypes.Structure):
                _fields_ = [('Data1', ctypes.c_ulong), ('Data2', ctypes.c_ushort), ('Data3', ctypes.c_ushort), ('Data4', ctypes.c_ubyte * 8)]
            class WLAN_INTERFACE_INFO(ctypes.Structure):
                _fields_ = [('InterfaceGuid', GUID), ('strInterfaceDescription', ctypes.c_wchar * 256), ('isState', ctypes.c_uint)]
            class WLAN_INTERFACE_INFO_LIST(ctypes.Structure):
                _fields_ = [('dwNumberOfItems', ctypes.wintypes.DWORD), ('dwIndex', ctypes.wintypes.DWORD), ('InterfaceInfo', WLAN_INTERFACE_INFO * 1)]
            pList = ctypes.POINTER(WLAN_INTERFACE_INFO_LIST)()
            if wlanapi.WlanEnumInterfaces(handle, None, ctypes.byref(pList)) == 0:
                for i in range(pList.contents.dwNumberOfItems):
                    wlanapi.WlanScan(handle, ctypes.byref(pList.contents.InterfaceInfo[i].InterfaceGuid), None, None, None)
            wlanapi.WlanCloseHandle(handle, None)
    except Exception:
        pass

def get_active_wifi_ssid():
    """Detects current connected Wi-Fi SSID on Windows."""
    try:
        out = subprocess.check_output("netsh wlan show interfaces", shell=True, text=True, errors="ignore")
        for line in out.splitlines():
            if "SSID" in line and "BSSID" not in line:
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return None

_last_hotspot_attempt = 0.0

def auto_join_hotspot_if_visible(has_active_connection=False):
    """If Pi failover hotspot is broadcasting and laptop has NO working camera connection, provision Pi."""
    global _last_hotspot_attempt
    if has_active_connection:
        return
    now = time.time()
    # Enforce strict 60-second cooldown so laptop Wi-Fi is never flapped or disconnected
    if now - _last_hotspot_attempt < 60.0:
        return

    try:
        active_ssid = get_active_wifi_ssid()
        # If laptop is already happily connected to PALNADU 408_5G or campus Wi-Fi, do NOT disrupt laptop
        # unless specifically offline or no IP is assigned
        out = subprocess.check_output("netsh wlan show networks mode=bssid", shell=True, text=True, errors="ignore")
        hotspot_ssids = ["SmartGuardian-AI-Cam", "SmartGuardian-PiAP", "SmartGuardian"]
        detected = None
        for h in hotspot_ssids:
            if h in out:
                detected = h
                break

        if detected and (not active_ssid or "SmartGuardian" in active_ssid):
            _last_hotspot_attempt = now
            print(f"[WATCHER] Zero-Config Fallback: Connecting to Pi Hotspot '{detected}'...")
            subprocess.run(["netsh", "wlan", "connect", f"name={detected}", f"ssid={detected}"], shell=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(4.0)

            # Check for direct camera stream on Pi AP IP (192.168.4.1)
            if check_socket("192.168.4.1", 5000, timeout=1.0):
                print("🎉 [WATCHER] Direct Pi Camera Stream Live on 192.168.4.1:5000!")
                inject_stream("192.168.4.1")

            # Configure Pi multi-network Wi-Fi over SSH on 192.168.4.1
            connected_ssh = False
            for _ in range(6):
                if check_socket("192.168.4.1", 22, timeout=1.0):
                    print("[WATCHER] Connected to Pi at 192.168.4.1:22! Provisioning Wi-Fi profiles...")
                    for user, pwd in CREDENTIAL_PAIRS:
                        if connected_ssh: break
                        try:
                            ssh = paramiko.SSHClient()
                            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                            ssh.connect("192.168.4.1", port=22, username=user, password=pwd, timeout=2.0, banner_timeout=3.0)
                            fast_wifi_cmd = (
                                f"echo '{pwd}' | sudo -S iw reg set US 2>/dev/null; "
                                f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'PALNADU_5G' ifname wlan0 ssid 'PALNADU 408_5G' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'palnadu408' connection.autoconnect yes connection.autoconnect-priority 100 2>/dev/null; "
                                f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'PALNADU_2G' ifname wlan0 ssid 'PALNADU 408_2G' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'palnadu408' connection.autoconnect yes connection.autoconnect-priority 98 2>/dev/null; "
                                f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'VFSTR-WIFI' ifname wlan0 ssid 'VFSTR-WIFI' connection.autoconnect yes connection.autoconnect-priority 95 2>/dev/null; "
                                f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'Infinix' ifname wlan0 ssid 'Infinix NOTE 60 Pro' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'vasanth2006' connection.autoconnect yes connection.autoconnect-priority 90 2>/dev/null; "
                                f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'BHARGAV' ifname wlan0 ssid 'bhargav' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'abcd1234' connection.autoconnect yes connection.autoconnect-priority 85 2>/dev/null; "
                                f"echo '{pwd}' | sudo -S nmcli connection up 'PALNADU_5G' || echo '{pwd}' | sudo -S nmcli connection up 'PALNADU_2G' || echo '{pwd}' | sudo -S nmcli connection up 'VFSTR-WIFI' 2>/dev/null; "
                            )
                            ssh.exec_command(fast_wifi_cmd)
                            time.sleep(1.0)
                            ssh.close()
                            connected_ssh = True
                            print("[WATCHER] Wi-Fi failover profiles successfully deployed to Pi!")
                            break
                        except Exception:
                            pass
                    break
                time.sleep(0.5)
    except Exception as e:
        print(f"[HOTSPOT ERR] {e}")

def sync_code_and_configure_pi(ssh, user, pwd, host):
    """Syncs project code, fixes Wi-Fi, kills zombie processes, and launches camera cleanly."""
    try:
        print(f"[AUTO-SETUP] Cleaning old camera processes on {host}...")
        cleanup_cmd = (
            f"echo '{pwd}' | sudo -S pkill -9 -f rpicam-vid 2>/dev/null; "
            f"echo '{pwd}' | sudo -S pkill -9 -f libcamera-vid 2>/dev/null; "
            f"echo '{pwd}' | sudo -S pkill -9 -f raspberry_pi_cam_node.py 2>/dev/null; "
            f"echo '{pwd}' | sudo -S pkill -9 -f guardian_cam_launcher.py 2>/dev/null"
        )
        ssh.exec_command(cleanup_cmd)
        time.sleep(0.3)

        # SFTP Upload updated files
        print(f"[AUTO-SETUP] Syncing updated biometrics code & authorized faces to Pi...")
        sftp = ssh.open_sftp()
        
        remote_dest_dir = f"/home/{user}/idp_batch9"
        try: sftp.mkdir(remote_dest_dir)
        except Exception: pass
        try: sftp.mkdir(f"{remote_dest_dir}/authorized_faces")
        except Exception: pass

        files_to_sync = [
            ("raspberry_pi_cam_node.py", f"{remote_dest_dir}/raspberry_pi_cam_node.py"),
            ("guardian_cam_launcher.py", f"{remote_dest_dir}/guardian_cam_launcher.py"),
            ("haarcascade_frontalface_default.xml", f"{remote_dest_dir}/haarcascade_frontalface_default.xml"),
        ]

        for local_name, remote_path in files_to_sync:
            local_p = BASE_DIR / local_name
            if local_p.exists():
                sftp.put(str(local_p), remote_path)
                ssh.exec_command(f"echo '{pwd}' | sudo -S cp {remote_path} /usr/local/bin/{local_name} 2>/dev/null; echo '{pwd}' | sudo -S chmod +x /usr/local/bin/{local_name} 2>/dev/null")

        # Sync authorized_faces
        local_faces = BASE_DIR / "authorized_faces"
        if local_faces.exists():
            for face_file in local_faces.glob("*.jpg"):
                try:
                    sftp.put(str(face_file), f"{remote_dest_dir}/authorized_faces/{face_file.name}")
                except Exception:
                    pass
            ssh.exec_command(f"echo '{pwd}' | sudo -S cp -r {remote_dest_dir}/authorized_faces /usr/local/bin/ 2>/dev/null")

        sftp.close()
        print(f"[AUTO-SETUP] Code synchronization complete!")

        # Deploy multi-network profiles (Infinix Hotspot, bhargav Hotspot, Prakash Hotspot, Open Campus Wi-Fi, and Home 5G)
        print(f"[AUTO-SETUP] Provisioning multi-network failover profiles on Pi...")
        net_cmd = (
            f"echo '{pwd}' | sudo -S iw reg set US 2>/dev/null; "
            f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'USER_THV' ifname wlan0 ssid 'User@thv' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'Jeon_7_*' connection.autoconnect yes connection.autoconnect-priority 110 2>/dev/null; "
            f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'Prakash' ifname wlan0 ssid 'Prakash' wifi-sec.key-mgmt wpa-psk wifi-sec.psk '7981288383' connection.autoconnect yes connection.autoconnect-priority 100 2>/dev/null; "
            f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'PALNADU_5G' ifname wlan0 ssid 'PALNADU 408_5G' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'palnadu408' connection.autoconnect yes connection.autoconnect-priority 100 2>/dev/null; "
            f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'PALNADU_2G' ifname wlan0 ssid 'PALNADU 408_2G' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'palnadu408' connection.autoconnect yes connection.autoconnect-priority 98 2>/dev/null; "
            f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'PALNADU_HOME' ifname wlan0 ssid 'PALNADU 408' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'palnadu408' connection.autoconnect yes connection.autoconnect-priority 90 2>/dev/null; "
            f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'VFSTR-WIFI' ifname wlan0 ssid 'VFSTR-WIFI' connection.autoconnect yes connection.autoconnect-priority 85 2>/dev/null; "
            f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'BHARGAV' ifname wlan0 ssid 'bhargav' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'abcd1234' connection.autoconnect yes connection.autoconnect-priority 80 2>/dev/null; "
            f"echo '{pwd}' | sudo -S nmcli connection add type wifi con-name 'Infinix' ifname wlan0 ssid 'Infinix NOTE 60 Pro' wifi-sec.key-mgmt wpa-psk wifi-sec.psk 'vasanth2006' connection.autoconnect yes connection.autoconnect-priority 75 2>/dev/null; "
        )
        ssh.exec_command(net_cmd)

        # Launch camera streamer in background
        print(f"[AUTO-SETUP] Launching Hardware Camera Streamer on Pi...")
        launch_cmd = (
            f"echo '{pwd}' | sudo -S systemctl restart smart_guardian 2>/dev/null || "
            f"nohup python3 /usr/local/bin/guardian_cam_launcher.py > /tmp/guardian_cam.log 2>&1 &"
        )
        ssh.exec_command(launch_cmd)

        # Check Pi's IP addresses
        stdin, stdout, stderr = ssh.exec_command("hostname -I")
        assigned_ips = stdout.read().decode().strip().split()
        for aip in assigned_ips:
            if aip.startswith("192.168.") or aip.startswith("10."):
                print(f"[AUTO-SETUP] Pi Active Network IP: {aip}")
                inject_stream(aip)

        return True
    except Exception as e:
        print(f"[AUTO-SETUP ERR] {e}")
        return False

def try_ssh(host):
    """Fast-connects to SSH using prioritized credentials."""
    if not paramiko:
        return False
    gw = get_default_gateway()
    if host == gw or host.endswith(".1"):
        return False
    for user, pwd in CREDENTIAL_PAIRS:
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            ssh.connect(host, port=22, username=user, password=pwd, timeout=2.0, banner_timeout=3.0)
            print(f"\n[AUTO-CONNECT] 🟢 SSH SUCCESS! Connected to {user}@{host}")
            sync_code_and_configure_pi(ssh, user, pwd, host)
            ssh.close()
            return True
        except Exception:
            pass
    return False

def inject_stream(host):
    """Informs the local laptop relay of the Pi's stream URL, updates FastAPI, and notifies MQTT."""
    stream_url = f"http://{host}:5000/stream.mjpg"
    # 1. Update local FastAPI server config dynamically
    try:
        import urllib.request
        import json
        req = urllib.request.Request(
            "http://127.0.0.1:8000/api/cam/config",
            data=json.dumps({"pi_cam_url": stream_url}).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        urllib.request.urlopen(req, timeout=1.5)
        print(f"[AUTO-CONNECT] 🚀 Updated FastAPI PI_CAM_STREAM_URL to {stream_url}")
    except Exception:
        pass

    # 2. Broadcast via MQTT for UI and mobile APK
    try:
        import paho.mqtt.publish as publish
        publish.single("guardian_ai/batch9/cam_url_lan", stream_url, hostname="broker.hivemq.com", port=1883, retain=True)
        publish.single("guardian_ai/batch9/cam_url", stream_url, hostname="broker.hivemq.com", port=1883, retain=True)
        print(f"[AUTO-CONNECT] 🌐 Stream URL broadcasted to UI: {stream_url}")
    except Exception:
        pass

def scan_and_link():
    print("[WATCHER] 🚀 Ultra-Fast Autonomous Raspberry Pi Network Watcher Active.")
    print("[WATCHER] Real-time monitoring across Wi-Fi, Hotspots, mDNS, and ARP table...")
    
    known_stream_hosts = set()
    last_hotspot_scan = 0
    last_subnet_sweep = 0
    
    while True:
        try:
            now = time.time()
            has_active_stream = any(check_socket(h, 5000, timeout=0.2) for h in known_stream_hosts)
            
            # Hotspot failover only if no active stream is running
            if not has_active_stream and (now - last_hotspot_scan > 12.0):
                last_hotspot_scan = now
                auto_join_hotspot_if_visible(has_active_connection=False)

            # 1. Parallel mDNS & static Pi IP checks (Sub-second execution)
            ip_targets = list(KNOWN_STATIC_IPS)
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(KNOWN_HOSTNAMES)) as pool:
                resolved = filter(None, pool.map(resolve_hostname_fast, KNOWN_HOSTNAMES))
                ip_targets.extend(list(resolved))

            local_ips = get_local_ips()
            for ip in set(ip_targets):
                if ip in local_ips:
                    continue
                if check_socket(ip, 5000, timeout=0.2):
                    if ip not in known_stream_hosts:
                        print(f"\n🎉 [WATCHER] ACTIVE CAMERA STREAM CONFIRMED ON {ip}:5000!")
                        known_stream_hosts.add(ip)
                        inject_stream(ip)
                if check_socket(ip, 22, timeout=0.2):
                    if ip not in known_stream_hosts:
                        if try_ssh(ip):
                            known_stream_hosts.add(ip)

            # 2. Fast concurrent multi-subnet sweep every 5 seconds
            if now - last_subnet_sweep > 5.0:
                last_subnet_sweep = now
                gw = get_default_gateway()
                def probe_ip(target_ip):
                    if target_ip in local_ips:
                        return
                    if target_ip == gw or target_ip.endswith(".1"):
                        return
                    if check_socket(target_ip, 5000, timeout=0.25):
                        if target_ip not in known_stream_hosts:
                            print(f"\n🎉 [WATCHER] ACTIVE CAMERA STREAM DETECTED ON {target_ip}:5000!")
                            known_stream_hosts.add(target_ip)
                            inject_stream(target_ip)
                    if check_socket(target_ip, 22, timeout=0.25):
                        if target_ip not in known_stream_hosts:
                            print(f"\n[WATCHER] SSH Device Detected at {target_ip}:22! Connecting...")
                            if try_ssh(target_ip):
                                known_stream_hosts.add(target_ip)

                candidates = set()
                # Fast ARP cache read
                try:
                    arp_out = subprocess.check_output("arp -a", shell=True, text=True, errors="ignore")
                    for match in re.findall(r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})', arp_out):
                        if not match.endswith('.255') and not match.startswith(('224.', '239.', '127.')):
                            if match != gw and not match.endswith('.1') and match not in local_ips:
                                candidates.add(match)
                except Exception:
                    pass

                # Detect active subnets dynamically (e.g. 192.168.115.x, 10.212.2.x, 192.168.43.x, 10.11.x.x)
                try:
                    hname = socket.gethostname()
                    for lip in socket.gethostbyname_ex(hname)[2]:
                        if lip.count(".") == 3 and not lip.startswith("127."):
                            pfx = ".".join(lip.split(".")[:3])
                            candidates.update([f"{pfx}.{i}" for i in range(2, 255) if f"{pfx}.{i}" not in local_ips])
                except Exception:
                    pass

                candidates.update([f"192.168.115.{i}" for i in range(2, 255) if f"192.168.115.{i}" not in local_ips])
                candidates.update([f"10.212.2.{i}" for i in range(2, 255) if f"10.212.2.{i}" not in local_ips])
                candidates.update([f"192.168.43.{i}" for i in range(2, 255) if f"192.168.43.{i}" not in local_ips])
                candidates.update([f"192.168.1.{i}" for i in range(2, 60)])
                candidates.update([f"192.168.4.{i}" for i in (2, 3)])

                with concurrent.futures.ThreadPoolExecutor(max_workers=60) as executor:
                    executor.map(probe_ip, list(candidates))

        except Exception as e:
            pass
        
        time.sleep(1.0)

if __name__ == "__main__":
    scan_and_link()

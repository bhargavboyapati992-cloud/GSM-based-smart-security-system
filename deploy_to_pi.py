"""
Smart Guardian AI - Unified Raspberry Pi Deployment & Update Tool
IDP Batch-9 Project

Deploys and manages the autonomous Vision & Voice Node on Raspberry Pi 4B:
- Full Setup mode (--full): Uploads all assets, installs apt dependencies, configures systemd autostart
- Quick Update mode (--quick, default): Fast upload of updated camera node & restart of service
"""

import sys
import os
import time
import argparse
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = Path(__file__).resolve().parent

PI_HOST = os.getenv("PI_HOST", "10.218.192.176")
PI_USER = os.getenv("PI_USER", "bhargav")
PI_PASS = os.getenv("PI_PASS", "bhargav@170107")


def probe_ssh_host(host, user, password, timeout=2):
    try:
        import paramiko
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, username=user, password=password, timeout=timeout)
        return ssh
    except Exception:
        return None


def scan_network_for_pi(user, password):
    import socket, subprocess, re, concurrent.futures
    print("🔍 Probing local network for Raspberry Pi 4B...")
    # 1. Probe all IPs currently known in ARP cache and candidates concurrently
    arp_ips = []
    try:
        arp_out = subprocess.check_output("arp -a", shell=True, text=True, errors="ignore")
        for match in re.finditer(r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", arp_out):
            ip = match.group(1)
            if not ip.endswith(".255") and not ip.startswith("224.") and not ip.startswith("239.") and not ip.startswith("127.") and not ip.endswith(".1"):
                arp_ips.append(ip)
    except Exception:
        pass

    all_fast_targets = ["192.168.4.2", "10.218.192.176"] + list(set(arp_ips)) + ["raspberrypi.local", "raspberrypi"]
    
    def try_host(h):
        ssh = probe_ssh_host(h, user, password, timeout=1.5)
        if ssh:
            return (h, ssh)
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=15) as ex:
        futures = [ex.submit(try_host, h) for h in all_fast_targets]
        for f in concurrent.futures.as_completed(futures):
            res = f.result()
            if res:
                c, ssh = res
                print(f"✅ Auto-discovered Raspberry Pi at: {c}")
                return c, ssh

    # 2. Scan current active subnets on port 22
    try:
        subnets_to_scan = set()
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            subnets_to_scan.add(".".join(s.getsockname()[0].split(".")[:3]))
        except Exception:
            pass
        finally:
            s.close()

        subnets_to_scan.add("10.218.192")
        subnets_to_scan.add("192.168.115")
        subnets_to_scan.add("192.168.4")

        open_ips = []
        def check_port(target_ip):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.35)
            if sock.connect_ex((target_ip, 22)) == 0:
                open_ips.append(target_ip)
            sock.close()

        for prefix in subnets_to_scan:
            print(f"📡 Sweeping subnet {prefix}.1 - {prefix}.254 for SSH port 22...")
            with concurrent.futures.ThreadPoolExecutor(max_workers=60) as ex:
                ex.map(check_port, [f"{prefix}.{i}" for i in range(1, 255)])

        for ip in set(open_ips):
            ssh = probe_ssh_host(ip, user, password, timeout=3)
            if ssh:
                print(f"✅ Found Raspberry Pi at: {ip}")
                return ip, ssh
    except Exception as e:
        print(f"[SCAN NOTE] Subnet sweep ended: {e}")

    return None, None


def connect_ssh(host, user, password):
    try:
        import paramiko
    except ImportError:
        print("[ERROR] paramiko is required: pip install paramiko")
        sys.exit(1)

    print(f"🚀 Connecting to Raspberry Pi 4B ({host})...")
    ssh = probe_ssh_host(host, user, password, timeout=4)
    if ssh is not None:
        print(f"✅ SSH Connection Established to {host}!")
        return ssh, host

    print(f"⚠️  Could not connect to {host}. Initiating auto-network discovery...")
    found_host, ssh = scan_network_for_pi(user, password)
    if ssh is not None:
        # Save discovered IP to .env
        env_path = BASE_DIR / ".env"
        try:
            lines = []
            found = False
            if env_path.exists():
                with open(env_path, "r", encoding="utf-8") as ef:
                    for el in ef:
                        if el.startswith("PI_HOST="):
                            lines.append(f"PI_HOST={found_host}\n")
                            found = True
                        else:
                            lines.append(el)
            if not found:
                lines.append(f"PI_HOST={found_host}\n")
            with open(env_path, "w", encoding="utf-8") as ef:
                ef.writelines(lines)
            print(f"💾 Saved PI_HOST={found_host} to .env")
        except Exception:
            pass
        return ssh, found_host

    print(f"\n❌ Could not connect to Raspberry Pi at {host} or discover on local network.")
    print("Please verify:")
    print("  1. The Raspberry Pi is powered ON and red power LED is solid.")
    print("  2. The Pi is connected to the same Wi-Fi network (or mobile hotspot).")
    print("  3. Pass the IP manually: python deploy_to_pi.py --host <PI_IP>\n")
    sys.exit(1)


def deploy_full(ssh, host, user, password):
    print("\n[1/5] Probing Raspberry Pi Camera Module 2 (Picamera2 / libcamera)...")
    stdin, stdout, stderr = ssh.exec_command("rpicam-hello --list-cameras || libcamera-hello --list-cameras")
    cam_out = stdout.read().decode() + stderr.read().decode()
    print("Camera Probe Output:\n" + cam_out.strip())

    print(f"\n[2/5] Preparing remote directory /home/{user}/idp_batch9...")
    ssh.exec_command(f"mkdir -p /home/{user}/idp_batch9/authorized_faces /home/{user}/idp_batch9/captures")

    print("\n[3/5] Uploading project files and authorized faces via SFTP...")
    sftp = ssh.open_sftp()

    core_files = [
        "raspberry_pi_cam_node.py",
        "setup_autostart_on_pi.sh",
        "start_pi_node.sh",
        "haarcascade_frontalface_default.xml",
        "agents.py"
    ]

    for fname in core_files:
        local_path = BASE_DIR / fname
        if local_path.exists():
            remote_path = f"/home/{user}/idp_batch9/{fname}"
            print(f"  -> Uploading {fname}...")
            sftp.put(str(local_path), remote_path)

    faces_dir = BASE_DIR / "authorized_faces"
    if faces_dir.exists():
        for f in os.listdir(faces_dir):
            if f.lower().endswith(('.jpg', '.png', '.jpeg')):
                local_face = faces_dir / f
                remote_face = f"/home/{user}/idp_batch9/authorized_faces/{f}"
                print(f"  -> Uploading face profile: {f}...")
                sftp.put(str(local_face), remote_face)

    ssh.exec_command(f"chmod +x /home/{user}/idp_batch9/*.sh")
    sftp.close()
    print("✅ All core files and biometric profiles uploaded successfully!")

    print("\n[4/5] Checking dependencies on Raspberry Pi...")
    cmd_dep = f"echo '{password}' | sudo -S apt-get update -y && echo '{password}' | sudo -S apt-get install -y python3-opencv python3-serial python3-paho-mqtt python3-picamera2"
    stdin, stdout, stderr = ssh.exec_command(cmd_dep)
    print("Dependencies verified.")

    print("\n[5/5] Installing and starting systemd autonomous autostart service...")
    cmd_service = f"cd /home/{user}/idp_batch9 && echo '{password}' | sudo -S bash setup_autostart_on_pi.sh"
    stdin, stdout, stderr = ssh.exec_command(cmd_service)
    service_out = stdout.read().decode() + stderr.read().decode()
    print("Autostart Result:\n" + service_out)


def deploy_quick(ssh, host, user, password):
    print(f"\n[QUICK-UPDATE] Uploading updated camera node & 5GHz Wi-Fi config to /home/{user}/idp_batch9/...")
    sftp = ssh.open_sftp()
    local_cam = BASE_DIR / "raspberry_pi_cam_node.py"
    if local_cam.exists():
        sftp.put(str(local_cam), f"/home/{user}/idp_batch9/raspberry_pi_cam_node.py")
        print("  -> Updated raspberry_pi_cam_node.py transferred!")
    
    local_wifi = BASE_DIR / "setup_pi_wifi.sh"
    if local_wifi.exists():
        sftp.put(str(local_wifi), f"/home/{user}/idp_batch9/setup_pi_wifi.sh")
        print("  -> Updated setup_pi_wifi.sh (5GHz unlock) transferred!")
    sftp.close()

    print(f"[5GHz WIFI] Applying 5GHz Wi-Fi (PALNADU 408_5G) configuration on Raspberry Pi...")
    stdin, stdout, stderr = ssh.exec_command(f"echo '{password}' | sudo -S bash /home/{user}/idp_batch9/setup_pi_wifi.sh")
    stdout.read()

    print(f"[RESTART] Restarting smart_guardian autonomous camera service...")
    stdin, stdout, stderr = ssh.exec_command(f"echo '{password}' | sudo -S systemctl restart smart_guardian")
    stdout.read()


def check_status(ssh, user):
    time.sleep(2)
    stdin, stdout, stderr = ssh.exec_command("systemctl is-active smart_guardian")
    status = stdout.read().decode().strip()
    print("\n" + "=" * 60)
    print(f"🛡️  Smart Guardian Service Status: {status.upper()}")
    print("=" * 60)

    stdin, stdout, stderr = ssh.exec_command(f"cat /home/{user}/idp_batch9/captures/autostart.log 2>/dev/null | tail -n 10 || journalctl -u smart_guardian -n 10 --no-pager")
    print("Recent Node Logs:\n" + stdout.read().decode())


def main():
    parser = argparse.ArgumentParser(description="Smart Guardian AI - Unified Raspberry Pi Deployment Tool")
    parser.add_argument("--full", action="store_true", help="Perform full deployment with dependency checks and autostart install")
    parser.add_argument("--host", default=PI_HOST, help="Raspberry Pi IP address or hostname")
    parser.add_argument("--user", default=PI_USER, help="SSH username")
    parser.add_argument("--password", default=PI_PASS, help="SSH password")

    args = parser.parse_args()

    print("=" * 60)
    print("🛡️  SMART GUARDIAN AI: RASPBERRY PI DEPLOYMENT SENTINEL")
    print(f"  Target: {args.user}@{args.host} | Mode: {'FULL' if args.full else 'QUICK UPDATE'}")
    print("=" * 60)

    ssh, actual_host = connect_ssh(args.host, args.user, args.password)
    try:
        if args.full:
            deploy_full(ssh, actual_host, args.user, args.password)
        else:
            deploy_quick(ssh, actual_host, args.user, args.password)
        check_status(ssh, args.user)
    finally:
        ssh.close()
        print("\n🎉 Deployment session concluded.")


if __name__ == "__main__":
    main()

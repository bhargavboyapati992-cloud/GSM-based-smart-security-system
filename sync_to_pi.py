# sync_to_pi.py - Automatically pushes patched raspberry_pi_cam_node.py to Raspberry Pi
import os
import sys
import subprocess
import time
import socket
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

# Auto-elevate into .venv python if paramiko is not installed in current interpreter
try:
    import paramiko
except ImportError:
    venv_py = Path(__file__).resolve().parent / ".venv" / "Scripts" / "python.exe"
    if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
        res = subprocess.run([str(venv_py), str(__file__)] + sys.argv[1:])
        sys.exit(res.returncode)

USER = "bhargav"
PASSWORD = "bhargav@170107"

def get_local_subnet():
    """Detects active Wi-Fi subnet prefix (e.g. '192.168.115')."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ".".join(ip.split(".")[:3])
    except Exception:
        return "192.168.115"

def check_ssh_port(ip):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.5)
        ret = s.connect_ex((ip, 22))
        s.close()
        return ip if ret == 0 else None
    except Exception:
        return None

def find_pi():
    priority_ips = [
        "192.168.115.103", "192.168.115.105", "192.168.115.106", "192.168.115.107", 
        "192.168.4.2", "raspberrypi.local", "raspberrypi"
    ]
    for ip in priority_ips:
        if check_ssh_port(ip):
            return ip

    subnet = get_local_subnet()
    candidates = [f"{subnet}.{i}" for i in range(1, 255)]
    with ThreadPoolExecutor(max_workers=60) as executor:
        results = list(executor.map(check_ssh_port, candidates))

    alive = [ip for ip in results if ip and not ip.endswith(".1")]
    if alive:
        return alive[0]
    return None

def sync_file(ip):
    print(f"[SYNC] Pushing updated raspberry_pi_cam_node.py to Raspberry Pi ({ip})...")
    try:
        import paramiko
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(ip, port=22, username=USER, password=PASSWORD, timeout=8)
        sftp = ssh.open_sftp()
        sftp.put("raspberry_pi_cam_node.py", "/home/bhargav/idp_batch9/raspberry_pi_cam_node.py")
        sftp.close()
        print(f"[OK] Uploaded to /home/bhargav/idp_batch9/ on {ip}!")

        cmd = f"echo '{PASSWORD}' | sudo -S cp /home/bhargav/idp_batch9/raspberry_pi_cam_node.py /usr/local/bin/raspberry_pi_cam_node.py && echo '{PASSWORD}' | sudo -S chmod +x /usr/local/bin/raspberry_pi_cam_node.py && echo '{PASSWORD}' | sudo -S systemctl restart smart_guardian.service"
        stdin, stdout, stderr = ssh.exec_command(cmd)
        time.sleep(1.0)
        
        stdin, stdout, stderr = ssh.exec_command("systemctl is-active smart_guardian.service")
        status = stdout.read().decode().strip()
        ssh.close()
        print(f"[OK] Service restarted successfully on Raspberry Pi! Status: {status}")
        print(f"  -> Live CSI Camera Stream: http://{ip}:5000/stream.mjpg")
        return True
    except Exception as e:
        print(f"[ERR] Sync error: {e}")
    return False

if __name__ == "__main__":
    print("[SYNC] Scanning network for Raspberry Pi...")
    pi_ip = find_pi()
    if pi_ip:
        print(f"[PI FOUND] Detected Raspberry Pi on {pi_ip}!")
        sync_file(pi_ip)
    else:
        print("[NOTICE] Raspberry Pi is currently offline or booting up.")

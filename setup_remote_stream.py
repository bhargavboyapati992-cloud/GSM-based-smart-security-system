"""
Smart Guardian AI - Global 5000KM Remote Video Stream Tunnel
IDP Batch-9: Remote Surveillance & Live Camera Telemetry

Uses Cloudflare Tunnel (or Ngrok) to expose the Raspberry Pi Camera stream
to the internet with free, secure, end-to-end encrypted HTTPS.
Zero port forwarding required. Works over cellular hotspot, campus Wi-Fi, or home broadband.
"""

import os
import sys
import time
import shutil
import subprocess
import re

PORT = 5000
STREAM_PATH = "/stream.mjpg"

print("==========================================================")
print("  🌐 SMART GUARDIAN AI: 5000-KM REMOTE STREAM TUNNEL")
print("==========================================================")
print(f"[INFO] Exposing local camera port {PORT} to the global internet...")

# Check if cloudflared is installed
cloudflared_path = shutil.which("cloudflared")

if not cloudflared_path:
    # Check if ngrok is installed
    ngrok_path = shutil.which("ngrok")
    if ngrok_path:
        print("[FOUND] ngrok found. Launching ngrok tunnel...")
        cmd = [ngrok_path, "http", str(PORT)]
    else:
        print("\n[NOTICE] 'cloudflared' was not found on your system PATH.")
        print("To enable instant 5000-km streaming with zero port-forwarding:")
        print("  - On Raspberry Pi (Linux):")
        print("      curl -L --output cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb")
        print("      sudo dpkg -i cloudflared.deb")
        print("  - On Windows:")
        print("      winget install --id Cloudflare.cloudflared")
        print("\n[FALLBACK] You can also view the stream on any device on your local Wi-Fi:")
        print(f"      http://<RaspberryPi_IP>:{PORT}{STREAM_PATH}")
        sys.exit(0)
else:
    print(f"[FOUND] Cloudflare Tunnel binary: {cloudflared_path}")
    print("[START] Spinning up ephemeral public HTTPS tunnel for Raspberry Pi Camera...")
    cmd = [cloudflared_path, "tunnel", "--url", f"http://localhost:{PORT}"]

try:
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    print("[TUNNEL] Connecting to global Cloudflare edge network...")
    public_url = None

    for line in iter(proc.stdout.readline, ''):
        line = line.strip()
        # Look for trycloudflare.com URL
        match = re.search(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com', line)
        if match:
            public_url = match.group(0)
            print("\n" + "=" * 58)
            print("  🎉 5000-KM GLOBAL LIVE STREAM IS ACTIVE!")
            print("=" * 58)
            print(f"  Live Video URL: {public_url}{STREAM_PATH}")
            print(f"  Web Dashboard:  {public_url}")
            print("=" * 58)
            print("  -> Enter this URL in the Smart Guardian Web Dashboard or APK!")
            print("  -> Works from any continent, on any mobile 4G/5G/Wi-Fi connection.\n")
            break
        elif "ngrok.io" in line or "ngrok-free.app" in line:
            m = re.search(r'https://[a-zA-Z0-9-]+\.ngrok[a-zA-Z0-9.-]+', line)
            if m:
                public_url = m.group(0)
                print(f"\n[OK] Ngrok Public Stream: {public_url}{STREAM_PATH}\n")
                break
        time.sleep(0.05)

    if public_url:
        # Write to .env for FastAPI to pick up
        try:
            with open(".env", "a", encoding="utf-8") as f:
                f.write(f"\nCLOUDFLARE_TUNNEL_URL={public_url}\n")
        except Exception:
            pass

    proc.wait()
except KeyboardInterrupt:
    print("\n[STOP] Tunnel closed.")
except Exception as e:
    print(f"[ERROR] Failed to run tunnel: {e}")

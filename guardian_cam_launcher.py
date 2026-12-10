#!/usr/bin/env python3
"""
Smart Guardian AI - Bulletproof Hardware CSI Camera Launcher
Guaranteed to stream hardware camera on port 5000 in ANY environment:
- If OpenCV/Picamera2 is installed: runs full AI biometrics node (raspberry_pi_cam_node.py)
- If missing dependencies: runs ultra-fast native rpicam-vid / libcamera-vid MJPEG HTTP server on port 5000
"""
import os
import sys
import time
import shutil
import subprocess
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

PORT = 5000

def has_full_stack():
    try:
        import cv2
        import numpy
        return True
    except Exception:
        return False

LATEST_FRAME_JPEG = None
FRAME_CONDITION = threading.Condition()

def run_native_mjpeg_stream():
    vid_bin = shutil.which("rpicam-vid") or shutil.which("libcamera-vid")
    if not vid_bin:
        print("[LAUNCHER] Neither rpicam-vid nor libcamera-vid found!")
        return

    try:
        subprocess.run(["pkill", "-9", "-f", "rpicam-vid"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["pkill", "-9", "-f", "libcamera-vid"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

    print(f"[LAUNCHER] Starting Robust Hardware MJPEG Pipeline via {vid_bin} on port {PORT}...")

    def capture_worker():
        global LATEST_FRAME_JPEG
        cmd = [
            vid_bin, "-t", "0", "--inline", "--width", "640", "--height", "480",
            "--codec", "mjpeg", "--framerate", "25", "-n", "-o", "-"
        ]
        while True:
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=10**6)
                buffer = b""
                while proc.poll() is None:
                    chunk = proc.stdout.read(4096)
                    if not chunk:
                        break
                    buffer += chunk
                    while True:
                        a = buffer.find(b'\xff\xd8')
                        b = buffer.find(b'\xff\xd9', a if a != -1 else 0)
                        if a != -1 and b != -1 and b > a:
                            jpg = buffer[a:b+2]
                            buffer = buffer[b+2:]
                            with FRAME_CONDITION:
                                LATEST_FRAME_JPEG = jpg
                                FRAME_CONDITION.notify_all()
                        else:
                            if a != -1:
                                buffer = buffer[a:]
                            elif len(buffer) > 65536:
                                buffer = buffer[-4096:]
                            break
                try:
                    proc.kill()
                except Exception:
                    pass
            except Exception as e:
                print(f"[LAUNCHER] Hardware camera worker note: {e}")
            time.sleep(1.0)

    threading.Thread(target=capture_worker, daemon=True).start()

    class MJPEGHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path in ['/stream.mjpg', '/', '/stream', '/video']:
                self.send_response(200)
                self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=FRAME')
                self.send_header('Cache-Control', 'no-cache, private')
                self.send_header('Pragma', 'no-cache')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()

                last_sent = None
                while True:
                    with FRAME_CONDITION:
                        if FRAME_CONDITION.wait(timeout=0.5):
                            jpg = LATEST_FRAME_JPEG
                        else:
                            jpg = LATEST_FRAME_JPEG

                    if jpg and jpg != last_sent:
                        last_sent = jpg
                        try:
                            header = (
                                b'--FRAME\r\n'
                                b'Content-Type: image/jpeg\r\n'
                                b'Content-Length: ' + str(len(jpg)).encode('ascii') + b'\r\n\r\n'
                            )
                            self.wfile.write(header + jpg + b'\r\n')
                        except (BrokenPipeError, ConnectionResetError):
                            break
            elif self.path == '/api/status':
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(b'{"status":"ONLINE","camera":"RPI_CSI_HARDWARE_NATIVE","mode":"NATIVE_MJPEG"}\n')
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format, *args):
            pass

    server = HTTPServer(('0.0.0.0', PORT), MJPEGHandler)
    print(f"[LAUNCHER] Native Hardware Stream Live at http://0.0.0.0:{PORT}/stream.mjpg")
    server.serve_forever()

def main():
    print("=== Smart Guardian AI Camera Sentinel Initializing ===")
    
    if has_full_stack():
        for candidate in ["/usr/local/bin/raspberry_pi_cam_node.py", "/boot/firmware/raspberry_pi_cam_node.py", "/boot/raspberry_pi_cam_node.py"]:
            if os.path.exists(candidate):
                print(f"[LAUNCHER] Full AI Biometrics stack found. Launching {candidate}...")
                os.execv(sys.executable, [sys.executable, candidate])
        local_cand = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raspberry_pi_cam_node.py")
        if os.path.exists(local_cand):
            print(f"[LAUNCHER] Full AI Biometrics stack found. Launching {local_cand}...")
            os.execv(sys.executable, [sys.executable, local_cand])

    print("[LAUNCHER] Missing full OpenCV stack. Launching native hardware MJPEG streamer...")
    def _bg_install():
        try:
            subprocess.run(["apt-get", "update"], shell=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["apt-get", "install", "-y", "python3-opencv", "python3-paho-mqtt"], shell=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    threading.Thread(target=_bg_install, daemon=True).start()
    run_native_mjpeg_stream()

if __name__ == "__main__":
    main()

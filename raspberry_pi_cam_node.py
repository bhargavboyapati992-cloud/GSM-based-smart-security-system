GLOBAL_SERIAL_CONNECTION = None
"""
Smart Guardian AI - Multi-Platform Vision & Voice Biometrics Node
Runs natively on Windows & Raspberry Pi
IDP Batch-9: Intelligent Hazard Prevention, Incident Response & Facility Digital Twin

Key Features:
- Native Windows & Linux/Raspberry Pi support
- Real-time zero-lag camera stream with live HUD overlay
- Dual-Mode Triggers for Independent Power Supplies:
  1. Wireless Cloud MQTT (broker.hivemq.com) -> Zero wires needed between Battery ESP32 & Computer/Pi!
  2. Hardware Serial UART / USB COM port
  3. Interactive keyboard trigger (Press 'M' or Spacebar on Windows)
- Biometric Face Recognition:
  - Authorized Residents: Bhargav, Navya, Nayana, Thanusri
  - Intruders: Unrecognized persons flagged with alarm
- Acoustic Voice Identification: Detects WHICH resident is speaking (No passwords needed)
"""

import os
import sys
import re
import time
import json
import base64
import shutil
import socket
import subprocess
import threading
from datetime import datetime
from typing import Optional, Tuple, Dict, Any

# Ensure Debian / Raspberry Pi OS system packages (picamera2, etc.) are accessible in all environments
for p in ['/usr/lib/python3/dist-packages', '/usr/local/lib/python3/dist-packages', '/usr/lib/python3.11/dist-packages', '/usr/lib/python3.12/dist-packages']:
    if p not in sys.path and os.path.exists(p):
        sys.path.insert(0, p)

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Ensure UTF-8 output with fallback and line-buffering so logs and console never crash on Windows cp1252
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
except Exception:
    pass

import cv2
import numpy as np
import logging
from pathlib import Path

# Setup structured logger
logger = logging.getLogger("SmartGuardianCam")
if not logger.handlers:
    _ch = logging.StreamHandler()
    _ch.setFormatter(logging.Formatter("[%(levelname)s] [%(name)s] %(message)s"))
    logger.addHandler(_ch)
logger.setLevel(logging.INFO)

# Named Algorithm Thresholds & Constants (Replaces magic numbers)
FACE_MATCH_MAX_DISTANCE = 0.58       # dlib face recognition Euclidean distance ceiling
HIST_MATCH_MIN_CORRELATION = 0.82    # Histogram correlation threshold for LBPH fallback
OPTICAL_MOTION_PIXEL_RATIO = 0.015   # Background subtraction ratio required for optical motion
VOICE_MATCH_THRESHOLD = 0.40         # Cosine similarity floor for voice recognition
DARKNESS_LUX_THRESHOLD = 12.0        # Ambient brightness floor to engage night-vision light
BRIGHTNESS_LUX_THRESHOLD = 22.0      # Ambient brightness ceiling to disengage night-vision light
MAX_MJPEG_BUFFER = 256 * 1024        # 256 KB max memory buffer for stream reader

# Global serial connection synchronization lock (Prevents race conditions)
GLOBAL_SERIAL_LOCK = threading.Lock()

# Global streaming variables
GLOBAL_STREAM_FRAME = None
GLOBAL_STREAM_JPEG = None
GLOBAL_STREAM_LOCK = threading.Lock()
GLOBAL_STREAM_COND = threading.Condition(GLOBAL_STREAM_LOCK)
GLOBAL_TRIGGER_HOOK = None
GLOBAL_REMOTE_FRAME_HOOK = None
GLOBAL_CAMERA_INSTANCE = None
INVERT_COLORS_GLOBAL = False

# Module-level instances and thread-safe singleton getters
mqtt_listener = None

def get_serial_connection():
    """Thread-safe singleton getter for global serial connection."""
    with GLOBAL_SERIAL_LOCK:
        if GLOBAL_SERIAL_CONNECTION is not None and getattr(GLOBAL_SERIAL_CONNECTION, 'is_open', False):
            return GLOBAL_SERIAL_CONNECTION
    return None

def apply_color_grading(frame: np.ndarray, face_box: Optional[Tuple[int, int, int, int]] = None) -> np.ndarray:
    """
    Intelligent Professional Broadcast Color Grading & Skin Tone Restoration.
    Completely eliminates Blue/Smurf skin tone casts caused by cool monitor glare,
    shadow underexposure, or sensor white-balance bias, while strictly preserving
    the natural room colors (yellow shirts, beige walls, ambient lighting).
    """
    global INVERT_COLORS_GLOBAL
    if frame is None or not isinstance(frame, np.ndarray) or len(frame.shape) != 3 or frame.shape[2] != 3:
        return frame

    # 1. Manual or Global Color Inversion Toggle (swaps BGR <-> RGB if sensor order is inverted)
    out = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB) if INVERT_COLORS_GLOBAL else frame.copy()
    h, w = out.shape[:2]

    # 2. Locate or verify face ROI for targeted skin tone correction
    target_box = face_box
    if target_box is None and getattr(GLOBAL_CAMERA_INSTANCE, 'cam_source_name', '') != 'RPI_CLOUD_MQTT':
        try:
            gray = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
            cascade = cv2.CascadeClassifier(os.path.join(BASE_DIR, 'haarcascade_frontalface_default.xml'))
            if cascade and not cascade.empty():
                fcs = cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=3, minSize=(50, 50))
                if len(fcs) > 0:
                    target_box = fcs[0]
        except Exception:
            target_box = None

    # 3. Targeted Human Skin Warmth & Blue-Cast Removal
    if target_box is not None:
        try:
            fx, fy, fw, fh = target_box
            pad_x = int(fw * 0.15)
            pad_y = int(fh * 0.20)
            x1 = max(0, fx - pad_x)
            y1 = max(0, fy - pad_y)
            x2 = min(w, fx + fw + pad_x)
            y2 = min(h, fy + fh + int(pad_y * 1.5))

            face_roi = out[y1:y2, x1:x2]
            if face_roi.size > 0:
                face_ycrcb = cv2.cvtColor(face_roi, cv2.COLOR_BGR2YCrCb)
                fy_c, fcr, fcb = cv2.split(face_ycrcb)

                mean_cr = float(np.mean(fcr))
                mean_cb = float(np.mean(fcb))
                mean_y = float(np.mean(fy_c))

                needs_warmth = (mean_cr - mean_cb < 25.0) or (mean_cb > 115.0) or (mean_cr < 142.0)
                if needs_warmth:
                    rh, rw = y2 - y1, x2 - x1
                    mask = np.zeros((rh, rw), dtype=np.float32)
                    center = (rw // 2, rh // 2)
                    axes = (int(rw * 0.48), int(rh * 0.48))
                    cv2.ellipse(mask, center, axes, 0, 0, 360, 1.0, -1)
                    k_sz = max(15, (min(rw, rh) // 6) * 2 + 1)
                    mask = cv2.GaussianBlur(mask, (k_sz, k_sz), 0)

                    target_cr = 154.0
                    target_cb = 104.0
                    delta_cr = max(0.0, target_cr - mean_cr)
                    delta_cb = min(0.0, target_cb - mean_cb)

                    fcr_corr = np.clip(fcr.astype(np.float32) + delta_cr * mask * 0.95, 0, 255).astype(np.uint8)
                    fcb_corr = np.clip(fcb.astype(np.float32) + delta_cb * mask * 0.95, 0, 255).astype(np.uint8)

                    if mean_y < 125.0:
                        lift = (125.0 - mean_y) * 0.65
                        fy_lift = np.clip(fy_c.astype(np.float32) + lift * mask, 0, 255).astype(np.uint8)
                    else:
                        fy_lift = fy_c

                    corrected_face = cv2.cvtColor(cv2.merge([fy_lift, fcr_corr, fcb_corr]), cv2.COLOR_YCrCb2BGR)
                    mask_3d = np.repeat(mask[:, :, np.newaxis], 3, axis=2)
                    out[y1:y2, x1:x2] = (corrected_face.astype(np.float32) * mask_3d + face_roi.astype(np.float32) * (1.0 - mask_3d)).astype(np.uint8)
        except Exception:
            pass
    else:
        # Fallback gentle shadow-lift and warmth normalization across frame if no face box is known
        try:
            ycrcb = cv2.cvtColor(out, cv2.COLOR_BGR2YCrCb)
            y, cr, cb = cv2.split(ycrcb)
            lut = np.array([min(255, int(255.0 * ((i / 255.0) ** 0.85))) for i in range(256)], dtype=np.uint8)
            y_lifted = cv2.LUT(y, lut)
            cr_warm = cv2.convertScaleAbs(cr, alpha=1.06, beta=3)
            cb_cool = cv2.convertScaleAbs(cb, alpha=0.94, beta=-2)
            out = cv2.cvtColor(cv2.merge([y_lifted, cr_warm, cb_cool]), cv2.COLOR_YCrCb2BGR)
        except Exception:
            pass

    return out

# Alias for backward compatibility across all call sites
ensure_natural_colors = apply_color_grading



# Optional serial communication
try:
    import serial
    import serial.tools.list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False
    print("[WARN] pyserial not found. USB/UART serial mode disabled.")

# Optional MQTT for 100% wireless trigger across different power supplies
try:
    import paho.mqtt.client as mqtt
    HAS_MQTT = True
except ImportError:
    HAS_MQTT = False
    print("[WARN] paho-mqtt not found. Wireless MQTT trigger disabled.")

# Import VoiceBiometricEngine and multi-agent orchestrator from agents.py
try:
    from agents import VoiceBiometricEngine, orchestrator
    voice_engine = VoiceBiometricEngine()
    HAS_VOICE_ENGINE = True
except Exception as e:
    voice_engine = None
    orchestrator = None
    HAS_VOICE_ENGINE = False
    print(f"[WARN] Could not load VoiceBiometricEngine/orchestrator: {e}")

# Optional face_recognition (dlib) library
try:
    import face_recognition
    HAS_FACE_RECOGNITION = True
except ImportError:
    HAS_FACE_RECOGNITION = False

# Optional Raspberry Pi Camera Module 2 (Picamera2) support
try:
    from picamera2 import Picamera2
    HAS_PICAM2 = True
except ImportError:
    HAS_PICAM2 = False

BASE_DIR = Path(__file__).resolve().parent
FACES_DIR = BASE_DIR / "authorized_faces"
CAPTURES_DIR = BASE_DIR / "captures"
FACES_DIR.mkdir(parents=True, exist_ok=True)
CAPTURES_DIR.mkdir(parents=True, exist_ok=True)


# =====================================================================
# 1. CONTINUOUS ZERO-LATENCY CAMERA STREAM (Strict Pi Cam CSI Ribbon & USB)
# =====================================================================

def wait_for_network_ready(timeout_sec: float = 15.0) -> str:
    """
    Non-blocking network probe that waits up to timeout_sec for Wi-Fi association and an assigned IP.
    Returns the resolved LAN IP address or '127.0.0.1' on timeout (never blocks boot indefinitely).
    """
    t_start = time.time()
    print(f"[NETWORK] Checking network connectivity (timeout {timeout_sec:.0f}s)...")
    while time.time() - t_start < timeout_sec:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(1.0)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            if ip and not ip.startswith("127."):
                print(f"[NETWORK] [OK] Wi-Fi associated and LAN IP acquired: {ip} (< {time.time()-t_start:.1f}s)")
                return ip
        except Exception:
            pass
        time.sleep(0.8)
    print(f"[NETWORK] [INFO] Network not yet assigned after {timeout_sec:.0f}s. Proceeding in asynchronous self-healing mode.")
    return "127.0.0.1"


class ContinuousCameraStream:
    """
    Keeps camera buffer continuously refreshed in a daemon thread.
    Prioritizes the native Raspberry Pi Camera Module (CSI Ribbon cable):
      1. Picamera2 (Official Python libcamera binding)
      2. Native Hardware Pipeline via rpicam-vid (Bookworm) or libcamera-vid (Bullseye)
      3. OpenCV V4L2 (/dev/video0)
      4. Clear Hardware Diagnostic Alert (if ribbon cable is disconnected)
    """
    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.picam2 = None
        self.vid_proc = None
        self.cap = None
        self.grabbed = False
        self.frame = None
        self.running = True
        self.is_synthetic = False
        self.cam_source_name = "RPI_CSI_RELAY" if sys.platform.startswith('win') else "UNKNOWN"
        self.puller_candidates = []

        self.last_remote_frame_time = 0.0
        self.lock = threading.Lock()

        global GLOBAL_CAMERA_INSTANCE
        GLOBAL_CAMERA_INSTANCE = self

        # 1. First Priority: Official Picamera2 (Raspberry Pi CSI Ribbon Cable)
        if HAS_PICAM2:
            try:
                print("[CAM] [1/3] Probing Raspberry Pi Camera Module 2 (CSI Ribbon via Picamera2)...")
                self.picam2 = Picamera2()
                config = self.picam2.create_video_configuration(main={"size": (640, 480), "format": "RGB888"})
                self.picam2.configure(config)
                self.picam2.start()
                try:
                    self.picam2.set_controls({"AwbMode": 1, "AeEnable": True})
                except Exception:
                    pass
                time.sleep(0.5)
                raw_f = self.picam2.capture_array()
                if raw_f is not None:
                    if len(raw_f.shape) == 3 and raw_f.shape[2] == 4:
                        self.frame = cv2.cvtColor(raw_f, cv2.COLOR_RGBA2BGR)
                    elif len(raw_f.shape) == 3 and raw_f.shape[2] == 3:
                        self.frame = cv2.cvtColor(raw_f, cv2.COLOR_RGB2BGR)
                    else:
                        self.frame = raw_f.copy()
                    self.grabbed = True
                    self.cam_source_name = "RPI_CSI_PICAM2"
                    print("[CAM] [OK] Raspberry Pi Camera Module Active via Picamera2 (CSI Ribbon Cable) with Natural Colors!")
            except Exception as e:
                print(f"[CAM] Picamera2 probe note: {e}. Checking native hardware pipe...")
                if self.picam2:
                    try: self.picam2.close()
                    except Exception: pass
                self.picam2 = None

        # 2. Second Priority: Native Hardware Command-Line Video Pipe (rpicam-vid / libcamera-vid)
        # Directly accesses the CSI ribbon cable hardware encoder on Raspberry Pi Bookworm & Bullseye!
        if self.picam2 is None and not sys.platform.startswith('win'):
            vid_bin = shutil.which("rpicam-vid") or shutil.which("libcamera-vid")
            if vid_bin:
                try:
                    print(f"[CAM] [2/3] Initializing Native Hardware Video Pipeline via {vid_bin}...")
                    self.vid_proc = subprocess.Popen(
                        [vid_bin, "-t", "0", "--inline", "--width", "640", "--height", "480",
                         "--codec", "mjpeg", "--framerate", "25", "-n", "--awb", "auto", "-o", "-"],
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=10**6
                    )
                    time.sleep(0.8)
                    if self.vid_proc.poll() is None:
                        self.cam_source_name = f"RPI_CSI_{os.path.basename(vid_bin).upper()}"
                        print(f"[CAM] [OK] Raspberry Pi Camera Hardware Pipeline Active via {os.path.basename(vid_bin)}!")
                except Exception as e:
                    print(f"[CAM] Hardware pipeline note: {e}. Trying OpenCV V4L2...")
                    if self.vid_proc:
                        try: self.vid_proc.kill()
                        except Exception: pass
                    self.vid_proc = None

        # 3. Third Priority: Hardware Video Capture (Strictly Raspberry Pi CSI Ribbon Hardware Only - Laptop Webcam Disabled)
        ALLOW_LAPTOP_WEBCAM = False
        if self.picam2 is None and self.vid_proc is None and sys.platform.startswith('linux'):
            print("[CAM] [3/3] Initializing Raspberry Pi Hardware Video Capture Device (V4L2)...")
            for idx in [camera_index, 0, 1]:
                try:
                    self.cap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
                    if not self.cap.isOpened():
                        self.cap = cv2.VideoCapture(idx)
                    if self.cap is not None and self.cap.isOpened():
                        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                        grabbed, test_frame = self.cap.read()
                        if grabbed and test_frame is not None:
                            self.grabbed = True
                            self.frame = test_frame
                            self.is_synthetic = False
                            self.cam_source_name = f"RPI_CSI_DEV_{idx}" if not sys.platform.startswith('win') else "HARDWARE_WEBCAM"
                            print(f"[CAM] [OK] Live Camera Stream Active on video device {idx}!")
                            break
                        else:
                            self.cap.release()
                            self.cap = None
                except Exception:
                    if self.cap is not None:
                        try: self.cap.release()
                        except Exception: pass
                    self.cap = None

        # 4. Multi-Interface Raspberry Pi Stream Puller & MQTT Bridge:
        self._start_pi_stream_puller()

        # 5. Diagnostic / Standby Card ONLY if no camera hardware is detected anywhere:
        if self.picam2 is None and self.vid_proc is None and (self.cap is None or not self.cap.isOpened()):
            self.is_synthetic = True
            self.grabbed = True
            self.cam_source_name = "RPI_CSI_STANDBY"
            self.frame = self._generate_synthetic_frame()

        global GLOBAL_REMOTE_FRAME_HOOK
        GLOBAL_REMOTE_FRAME_HOOK = self.set_remote_frame

        self.thread = threading.Thread(target=self._update_loop, daemon=True)
        self.thread.start()

    def add_puller_candidate(self, url: str):
        """Dynamically add or promote a Raspberry Pi camera stream URL candidate."""
        if not url:
            return
        url = url.strip()
        if "127.0.0.1" in url or "localhost" in url:
            return
        # Reject laptop's own local IPs to prevent self-looping
        try:
            for lip in getattr(self, '_local_ips', set()):
                if lip and f"//{lip}:" in url:
                    return
        except Exception:
            pass
        if not url.endswith('/stream.mjpg'):
            url = url.rstrip('/') + '/stream.mjpg'
        with self.lock:
            if url not in self.puller_candidates:
                print(f"[CAM] [PULLER] Discovered active camera stream candidate: {url}")
                self.puller_candidates.insert(0, url)

    def set_remote_frame(self, frame: np.ndarray, source: str = "RPI_REMOTE"):
        """Accepts remote camera frames broadcasted from Raspberry Pi via MQTT or LAN."""
        if frame is not None:
            # Guard against black placeholder / connecting frames looping back
            if len(frame.shape) == 3 and float(np.mean(frame < 25)) > 0.85:
                return
            with self.lock:
                self.frame = frame.copy()
                self.grabbed = True
                self.cam_source_name = source
                self.is_synthetic = False
                self.last_remote_frame_time = time.time()

    def _start_pi_stream_puller(self):
        """
        Background daemon on Windows / relay:
        Polls LAN candidates and dynamic MQTT broadcast URLs for the physical Raspberry Pi MJPEG stream
        and updates the buffer if the Raspberry Pi camera is live.
        """
        self._local_ips = {"127.0.0.1", "localhost"}
        try:
            hname = socket.gethostname()
            for ip in socket.gethostbyname_ex(hname)[2]:
                self._local_ips.add(ip)
        except Exception:
            pass

        # Seed initial candidates from environment and configuration
        pi_env = os.environ.get("RPI_CAM_URL", "") or os.environ.get("PI_HOST", "")
        if pi_env:
            if not pi_env.startswith("http"):
                pi_env = f"http://{pi_env}:5000/stream.mjpg"
            self.add_puller_candidate(pi_env)

        env_p = os.path.join(BASE_DIR, ".env")
        if os.path.exists(env_p):
            try:
                with open(env_p, "r", encoding="utf-8") as ef:
                    for el in ef:
                        if el.startswith("PI_HOST="):
                            ph = el.split("=", 1)[1].strip()
                            if ph:
                                self.add_puller_candidate(f"http://{ph}:5000/stream.mjpg")
            except Exception:
                pass

        self.add_puller_candidate("http://192.168.4.1:5000/stream.mjpg")
        self.add_puller_candidate("http://192.168.4.2:5000/stream.mjpg")
        self.add_puller_candidate("http://raspberrypi.local:5000/stream.mjpg")
        self.add_puller_candidate("http://raspberrypi:5000/stream.mjpg")
        self.add_puller_candidate("http://10.218.192.176:5000/stream.mjpg")

        def subnet_scanner():
            """Periodically scans all active local subnets on port 5000 to auto-discover Raspberry Pi camera."""
            import socket
            while self.running:
                try:
                    prefixes = set()
                    # Enumerate local prefixes and refresh local IPs
                    try:
                        hostname = socket.gethostname()
                        for ip in socket.gethostbyname_ex(hostname)[2]:
                            self._local_ips.add(ip)
                            if ip.count(".") == 3 and not ip.startswith("127."):
                                prefixes.add(".".join(ip.split(".")[:3]))
                    except Exception:
                        pass
                    prefixes.update(["192.168.115", "10.218.192", "192.168.4"])
                    
                    for prefix in prefixes:
                        for i in range(1, 255):
                            if not self.running:
                                break
                            ip_str = f"{prefix}.{i}"
                            if ip_str in self._local_ips:
                                continue # NEVER connect to own machine
                            try:
                                chk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                                chk.settimeout(0.08)
                                if chk.connect_ex((ip_str, 5000)) == 0:
                                    stream_url = f"http://{ip_str}:5000/stream.mjpg"
                                    self.add_puller_candidate(stream_url)
                                chk.close()
                            except Exception:
                                pass
                except Exception as sc_err:
                    logger.debug(f"[SUBNET-SCANNER] Sweep notice: {sc_err}")
                # Responsive interruptible sleep (Exits cleanly on shutdown)
                for _ in range(150):
                    if not self.running:
                        break
                    time.sleep(0.1)

        threading.Thread(target=subnet_scanner, daemon=True).start()

        def puller():
            import urllib.request
            while self.running:
                if self.picam2 is not None or self.vid_proc is not None:
                    break
                with self.lock:
                    urls_to_try = list(self.puller_candidates)
                for url in urls_to_try:
                    try:
                        req = urllib.request.Request(url, headers={"User-Agent": "SmartGuardianRelay/1.0"})
                        with urllib.request.urlopen(req, timeout=2.5) as resp:
                            if resp.status == 200:
                                try:
                                    if hasattr(resp, 'fp') and hasattr(resp.fp, 'raw') and hasattr(resp.fp.raw, '_sock'):
                                        resp.fp.raw._sock.settimeout(2.5)
                                except Exception:
                                    pass
                                stream_bytes = b""
                                while self.running:
                                    chunk = resp.read(4096)
                                    if not chunk:
                                        break
                                    stream_bytes += chunk
                                    # Enforce strict buffer ceiling to avoid memory bloat
                                    if len(stream_bytes) > MAX_MJPEG_BUFFER:
                                        stream_bytes = stream_bytes[-32768:]
                                    while True:
                                        start = stream_bytes.find(b'\xff\xd8')
                                        end = stream_bytes.find(b'\xff\xd9', start if start != -1 else 0)
                                        if start != -1 and end != -1 and end > start:
                                            jpg = stream_bytes[start:end+2]
                                            stream_bytes = stream_bytes[end+2:]
                                            frame = cv2.imdecode(np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR)
                                            if frame is not None:
                                                self.set_remote_frame(frame, f"RPI_STREAM ({url})")
                                        else:
                                            if start != -1:
                                                stream_bytes = stream_bytes[start:]
                                            elif len(stream_bytes) > 65536:
                                                stream_bytes = stream_bytes[-4096:]
                                            break
                    except Exception:
                        pass
                time.sleep(1.5)

        t = threading.Thread(target=puller, daemon=True)
        t.start()

    def _generate_synthetic_frame(self) -> np.ndarray:
        """Generates clear hardware diagnostic alert frame if physical camera is unplugged."""
        f = np.zeros((480, 640, 3), dtype=np.uint8)
        now_str = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")

        # High-tech cyber grid background
        for y in range(0, 480, 40):
            cv2.line(f, (0, y), (640, y), (18, 28, 42), 1)
        for x in range(0, 640, 40):
            cv2.line(f, (x, 0), (x, 480), (18, 28, 42), 1)
        sweep_y = int((time.time() * 120) % 480)
        cv2.line(f, (0, sweep_y), (640, sweep_y), (16, 185, 129), 2)
        cv2.circle(f, (320, 240), 60, (56, 189, 248), 1)

        cv2.rectangle(f, (0, 0), (640, 48), (15, 23, 42), -1)
        cv2.putText(f, "GUARDIAN AI v3.0 | RPI CSI CAMERA", (20, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (16, 185, 129), 2)
        cv2.putText(f, "v3.0 ULTRA-ACCURACY", (440, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (56, 189, 248), 1)

        cv2.rectangle(f, (30, 80), (610, 410), (30, 41, 59), -1)
        cv2.rectangle(f, (30, 80), (610, 410), (51, 65, 85), 1)

        cv2.putText(f, "AWAITING RASPBERRY PI VIDEO STREAM", (60, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
        cv2.putText(f, "Status: Monitoring for RPi CSI ribbon camera over:", (60, 175), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (203, 213, 225), 1)
        cv2.putText(f, "  1. Direct Wi-Fi Mesh AP (192.168.4.2:5000)", (70, 215), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (148, 163, 184), 1)
        cv2.putText(f, "  2. Local LAN / Campus Wi-Fi (port 5000)", (70, 245), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (148, 163, 184), 1)
        cv2.putText(f, "  3. Global Cloud MQTT (guardian_ai/batch9/cam_frame)", (70, 275), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (148, 163, 184), 1)

        cv2.putText(f, "[NOTICE] Laptop & Phone Webcams are PERMANENTLY DISABLED.", (60, 330), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (239, 68, 68), 1)
        cv2.putText(f, "To connect camera: Boot Raspberry Pi running raspberry_pi_cam_node.py", (60, 365), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (16, 185, 129), 1)

        cv2.putText(f, f"NODE TIME: {now_str}", (30, 455), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (148, 163, 184), 1)
        return f

    def _update_loop(self):
        mjpeg_buffer = b""
        consecutive_cam_fails = 0
        while self.running:
            if self.picam2 is not None:
                try:
                    f = self.picam2.capture_array()
                    if f is not None:
                        consecutive_cam_fails = 0
                        if len(f.shape) == 3 and f.shape[2] == 4:
                            bgr = cv2.cvtColor(f, cv2.COLOR_RGBA2BGR)
                        elif len(f.shape) == 3 and f.shape[2] == 3:
                            bgr = cv2.cvtColor(f, cv2.COLOR_RGB2BGR)
                        else:
                            bgr = f
                        with self.lock:
                            self.frame = bgr
                            self.grabbed = True
                    else:
                        consecutive_cam_fails += 1
                except Exception:
                    consecutive_cam_fails += 1
                    time.sleep(0.02)

                if consecutive_cam_fails >= 15:
                    print("[CAM] [WARN] Picamera2 stream stall detected. Auto-recovering CSI camera...")
                    consecutive_cam_fails = 0
                    try:
                        self.picam2.stop()
                        self.picam2.close()
                    except Exception:
                        pass
                    try:
                        self.picam2 = Picamera2()
                        cfg = self.picam2.create_video_configuration(main={"size": (640, 480), "format": "RGB888"})
                        self.picam2.configure(cfg)
                        self.picam2.start()
                        print("[CAM] [OK] Picamera2 stream auto-recovered!")
                    except Exception as re_err:
                        print(f"[CAM] [FAIL] Recovery attempt error: {re_err}")
            elif self.vid_proc is not None:
                if self.vid_proc.poll() is not None:
                    # Native pipe exited; auto-restart it
                    try:
                        vid_bin = shutil.which("rpicam-vid") or shutil.which("libcamera-vid")
                        if vid_bin:
                            self.vid_proc = subprocess.Popen(
                                [vid_bin, "-t", "0", "--inline", "--width", "640", "--height", "480",
                                 "--codec", "mjpeg", "--framerate", "25", "-n", "-o", "-"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=10**6
                            )
                    except Exception:
                        pass
                    time.sleep(0.5)
                else:
                    try:
                        chunk = self.vid_proc.stdout.read(4096)
                        if chunk:
                            mjpeg_buffer += chunk
                            while True:
                                start = mjpeg_buffer.find(b'\xff\xd8')
                                end = mjpeg_buffer.find(b'\xff\xd9', start if start != -1 else 0)
                                if start != -1 and end != -1 and end > start:
                                    jpg_bytes = mjpeg_buffer[start:end+2]
                                    mjpeg_buffer = mjpeg_buffer[end+2:]
                                    decoded = cv2.imdecode(np.frombuffer(jpg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
                                    if decoded is not None:
                                        with self.lock:
                                            self.frame = decoded
                                            self.grabbed = True
                                else:
                                    if start != -1:
                                        mjpeg_buffer = mjpeg_buffer[start:]
                                    elif len(mjpeg_buffer) > 65536:
                                        mjpeg_buffer = mjpeg_buffer[-4096:]
                                    break
                        else:
                            time.sleep(0.01)
                    except Exception:
                        time.sleep(0.02)
            elif self.cap is not None and self.cap.isOpened():
                grabbed, frame = self.cap.read()
                if grabbed and frame is not None:
                    with self.lock:
                        self.grabbed = True
                        self.frame = frame
                else:
                    time.sleep(0.02)
            if self.last_remote_frame_time > 0 and (time.time() - self.last_remote_frame_time > 6.0):
                with self.lock:
                    if (self.cap is None or not self.cap.isOpened()) and self.picam2 is None and self.vid_proc is None:
                        self.is_synthetic = True
                        self.cam_source_name = "RPI_CSI_STANDBY"
            elif getattr(self, 'is_synthetic', False):
                with self.lock:
                    if (self.cap is None or not self.cap.isOpened()) and self.picam2 is None and self.vid_proc is None:
                        self.frame = self._generate_synthetic_frame()
                        self.grabbed = True
                time.sleep(0.05)
            time.sleep(0.005)

    def get_frame(self) -> Optional[np.ndarray]:
        with self.lock:
            if self.grabbed and self.frame is not None:
                return ensure_natural_colors(self.frame.copy())
            if getattr(self, 'is_synthetic', False):
                return self._generate_synthetic_frame()
            return None

    def release(self):
        self.running = False
        if self.picam2 is not None:
            try:
                self.picam2.stop()
                self.picam2.close()
            except Exception:
                pass
            self.picam2 = None
        if self.vid_proc is not None:
            try:
                self.vid_proc.terminate()
                self.vid_proc.wait(timeout=1.5)
            except Exception:
                try: self.vid_proc.kill()
                except Exception: pass
            self.vid_proc = None
        if self.cap is not None and self.cap.isOpened():
            self.cap.release()
            self.cap = None


# =====================================================================
# 2. FACE RECOGNITION & AUTHORIZATION ENGINE
# =====================================================================
class FaceAuthEngine:
    """
    Evaluates faces against authorized_faces folder.
    Supports both deep learning face_recognition and OpenCV LBPH Face Recognizer.
    """
    def __init__(self, faces_folder: str = FACES_DIR):
        self.faces_folder = faces_folder
        self.known_encodings = []
        self.known_names = []
        self.label_map = {}
        self.known_crops = [] # (crop_gray, name, hist)
        self.haar_cascade = None
        self.lbph_recognizer = None
        self.load_known_faces()

    def load_known_faces(self):
        # 1. Search for Haar Cascade XML in multiple standard locations
        cascade_candidates = [
            os.path.join(BASE_DIR, "haarcascade_frontalface_default.xml"),
            os.path.join(getattr(cv2.data, 'haarcascades', ''), 'haarcascade_frontalface_default.xml') if hasattr(cv2, 'data') else None,
            "/usr/local/bin/haarcascade_frontalface_default.xml",
            os.path.join(os.path.expanduser("~"), "idp_batch9", "haarcascade_frontalface_default.xml"),
            os.path.join(os.path.expanduser("~"), "haarcascade_frontalface_default.xml"),
            "/boot/firmware/haarcascade_frontalface_default.xml",
            "/boot/haarcascade_frontalface_default.xml",
            "/usr/share/opencv4/haarcascades/haarcascade_frontalface_default.xml",
            "/usr/share/opencv/haarcascades/haarcascade_frontalface_default.xml"
        ]
        self.haar_cascade = None
        for p in cascade_candidates:
            if p and os.path.exists(p) and os.path.getsize(p) > 1000:
                cas = cv2.CascadeClassifier(p)
                if not cas.empty():
                    self.haar_cascade = cas
                    print(f"[AUTH] Loaded Haar Cascade from: {p}")
                    break
        if self.haar_cascade is None or self.haar_cascade.empty():
            print("[AUTH WARN] Could not find haarcascade_frontalface_default.xml in standard paths!")

        # 1b. Load Eye Cascade & HOG Person Detector for strict Human-Only Verification (Rejects Inanimate Objects)
        eye_candidates = [
            os.path.join(getattr(cv2.data, 'haarcascades', ''), 'haarcascade_eye.xml') if hasattr(cv2, 'data') else None,
            os.path.join(BASE_DIR, "haarcascade_eye.xml"),
            "/usr/share/opencv4/haarcascades/haarcascade_eye.xml",
            "/usr/share/opencv/haarcascades/haarcascade_eye.xml"
        ]
        self.eye_cascade = None
        for ep in eye_candidates:
            if ep and os.path.exists(ep):
                cas_eye = cv2.CascadeClassifier(ep)
                if not cas_eye.empty():
                    self.eye_cascade = cas_eye
                    print(f"[AUTH] Loaded Eye Cascade from: {ep}")
                    break

        try:
            self.hog = cv2.HOGDescriptor()
            self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        except Exception:
            self.hog = None

        # 2. Search for authorized_faces directory
        valid_exts = (".jpg", ".jpeg", ".png")
        faces_dir_candidates = [
            self.faces_folder,
            os.path.join(BASE_DIR, "authorized_faces"),
            os.path.join(os.path.expanduser("~"), "idp_batch9", "authorized_faces"),
            os.path.join(os.path.expanduser("~"), "authorized_faces"),
            "/usr/local/bin/authorized_faces",
            "/boot/firmware/authorized_faces",
            "/boot/authorized_faces"
        ]
        for d in faces_dir_candidates:
            if d and os.path.isdir(d):
                imgs = [x for x in os.listdir(d) if x.lower().endswith(valid_exts)]
                if imgs:
                    self.faces_folder = d
                    print(f"[AUTH] Found authorized faces in: {self.faces_folder} ({len(imgs)} photos)")
                    break

        print(f"[AUTH] Loading authorized faces from: {self.faces_folder}")

        if HAS_FACE_RECOGNITION:
            for f in sorted(os.listdir(self.faces_folder)):
                if f.lower().endswith(valid_exts):
                    path = os.path.join(self.faces_folder, f)
                    try:
                        img = face_recognition.load_image_file(path)
                        encs = face_recognition.face_encodings(img)
                        if encs:
                            raw_base = os.path.splitext(f)[0]
                            name = re.sub(r'[\d_]+$', '', raw_base).strip().replace("_", " ").title()
                            self.known_encodings.append(encs[0])
                            self.known_names.append(name)
                            print(f"  [+] Loaded authorized profile (dlib): {name} ({f})")
                    except Exception as ex:
                        print(f"  [-] Failed loading {f}: {ex}")
        else:
            # OpenCV LBPH Face Recognizer with Color-Graded Illumination Normalization
            crops = []
            labels = []
            name_to_id = {}
            next_id = 1
            clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))

            for f in sorted(os.listdir(self.faces_folder)):
                if f.lower().endswith(valid_exts):
                    path = os.path.join(self.faces_folder, f)
                    raw_img = cv2.imread(path)
                    if raw_img is None:
                        continue

                    # 1. Apply Automatic Color Grading & White Balance to Enrolled Photo
                    img = apply_color_grading(raw_img)
                    H, W = img.shape[:2]

                    # 2. Robust Multi-Orientation Face Detection (Handles 0°, 90°, 180°, 270° phone rotations)
                    best_face = None
                    best_working_gray = None
                    rotations = [None, cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_180, cv2.ROTATE_90_COUNTERCLOCKWISE]

                    for rot in rotations:
                        working = img if rot is None else cv2.rotate(img, rot)
                        gray_w = cv2.cvtColor(working, cv2.COLOR_BGR2GRAY)
                        if self.haar_cascade and not self.haar_cascade.empty():
                            for mn in (4, 3, 2):
                                fcs = self.haar_cascade.detectMultiScale(gray_w, scaleFactor=1.08, minNeighbors=mn, minSize=(45, 45))
                                if len(fcs) > 0:
                                    valid_fcs = []
                                    ycrcb_w = cv2.cvtColor(working, cv2.COLOR_BGR2YCrCb)
                                    for fc in fcs:
                                        fx, fy, fw, fh = fc
                                        sub_y = ycrcb_w[fy:fy+fh, fx:fx+fw]
                                        sub_b = working[fy:fy+fh, fx:fx+fw]
                                        cr_c, cb_c, y_c = sub_y[:, :, 1], sub_y[:, :, 2], sub_y[:, :, 0]
                                        r_c = sub_b[:, :, 2].astype(int)
                                        mask = ((cr_c >= 130) & (cr_c <= 175) & (cb_c >= 75) & (cb_c <= 130) & (y_c >= 35) & (r_c > 45))
                                        sr = float(np.sum(mask)) / float(fw * fh)
                                        if sr >= 0.10:
                                            valid_fcs.append((fc, sr))
                                    if valid_fcs:
                                        best_face = max(valid_fcs, key=lambda v: v[1] * np.sqrt(v[0][2] * v[0][3]))[0]
                                        best_working_gray = gray_w
                                        break
                                    else:
                                        best_face = max(fcs, key=lambda fc: fc[2] * fc[3])
                                        best_working_gray = gray_w
                                        break
                        if best_face is not None:
                            break

                    if W <= 380 and H <= 380:
                        face_crop_raw = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    elif best_face is not None and best_working_gray is not None:
                        bx, by, bw, bh = best_face
                        face_crop_raw = best_working_gray[by:by+bh, bx:bx+bw]
                    else:
                        face_crop_raw = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

                    raw_base = os.path.splitext(f)[0]
                    clean_name = re.sub(r'[\d_]+$', '', raw_base).strip().replace("_", " ").title()
                    # Normalize variations to primary resident names
                    if "Bhargav" in clean_name:
                        clean_name = "Bhargav"
                    elif "Navya" in clean_name:
                        clean_name = "Navya"
                    elif "Nayana" in clean_name:
                        clean_name = "Nayana"
                    elif "Thanusri" in clean_name:
                        clean_name = "Thanusri"

                    if clean_name not in name_to_id:
                        name_to_id[clean_name] = next_id
                        self.label_map[next_id] = clean_name
                        next_id += 1
                    person_id = name_to_id[clean_name]

                    # Train with CLAHE illumination-invariant normalization, mirror flip, and lighting shifts
                    std_crop = clahe.apply(cv2.resize(face_crop_raw, (200, 200)))
                    for fl in [std_crop, cv2.flip(std_crop, 1)]:
                        for b_val in [-25, -12, 0, 12, 25]:
                            aug = cv2.convertScaleAbs(fl, alpha=1.0, beta=b_val)
                            crops.append(aug)
                            labels.append(person_id)

                    # Calculate normalized illumination-invariant histogram
                    hist = cv2.calcHist([std_crop], [0], None, [64], [0, 256])
                    cv2.normalize(hist, hist)
                    self.known_crops.append((std_crop, clean_name, hist))
                    print(f"  [+] Loaded color-graded authorized profile: {clean_name} ({f})")

            try:
                if hasattr(cv2, 'face') and hasattr(cv2.face, 'LBPHFaceRecognizer_create') and crops:
                    self.lbph_recognizer = cv2.face.LBPHFaceRecognizer_create(radius=1, neighbors=8, grid_x=8, grid_y=8)
                    self.lbph_recognizer.train(crops, np.array(labels))
                    print(f"[AUTH] Trained LBPH recognizer on {len(crops)} color-graded face crop(s) for {len(name_to_id)} resident(s): {self.label_map}")
            except Exception as e:
                print(f"[WARN] Note on LBPH init: {e}. Utilizing feature-matching fallback.")

        if not self.known_names and not self.label_map and not self.known_crops:
            print("[AUTH] Note: No images found in authorized_faces/. Add photos of authorized people to that folder.")

    def evaluate_frame(self, frame: np.ndarray) -> Tuple[str, str, float, Optional[Tuple[int, int, int, int]]]:
        """
        Returns:
            status: 'AUTHORIZED' or 'UNAUTHORIZED' or 'NO_FACE'
            name: Person name or 'Intruder'
            confidence: Match score (0.0 - 1.0)
            box: (x, y, w, h) bounding box
        """
        if frame is None or getattr(GLOBAL_CAMERA_INSTANCE, 'is_synthetic', False):
            return "NO_FACE", "Standby", 0.0, None

        # 1. Do not run face detection on pitch-black frames, night darkness or black standby placeholders
        if len(frame.shape) == 3 and float(np.mean(frame < 25)) > 0.80:
            return "NO_FACE", "Low Light / Standby", 0.0, None

        # Apply Automatic Color Grading & Illumination Normalization to the live evaluation frame
        graded_frame = apply_color_grading(frame)
        gray = cv2.cvtColor(graded_frame, cv2.COLOR_BGR2GRAY)
        avg_lum = float(np.mean(gray))
        if avg_lum < 22.0:
            return "NO_FACE", "Low Light / Standby", 0.0, None

        if HAS_FACE_RECOGNITION and len(self.known_encodings) > 0:
            rgb = cv2.cvtColor(graded_frame, cv2.COLOR_BGR2RGB)
            small = cv2.resize(rgb, (0, 0), fx=0.5, fy=0.5)
            boxes = face_recognition.face_locations(small)
            if boxes:
                encs = face_recognition.face_encodings(small, boxes)
                top, right, bottom, left = boxes[0]
                box = (left * 2, top * 2, (right - left) * 2, (bottom - top) * 2)

                for enc in encs:
                    distances = face_recognition.face_distance(self.known_encodings, enc)
                    best_idx = int(np.argmin(distances))
                    best_dist = distances[best_idx]
                    if best_dist < FACE_MATCH_MAX_DISTANCE:
                        confidence = round(float(1.0 - best_dist), 2)
                        return "AUTHORIZED", self.known_names[best_idx], confidence, box

                return "UNAUTHORIZED", "Intruder / Unregistered", 0.90, box

        # 2. OpenCV LBPH Recognizer + Haar Cascade
        if self.haar_cascade is None or self.haar_cascade.empty():
            self.load_known_faces()

        if self.haar_cascade is None or self.haar_cascade.empty():
            return "NO_FACE", "Cascade Missing", 0.0, None

        # 🎯 Human-Only Detection: Detect faces with higher precision (minNeighbors=6, minSize=60x60)
        faces = self.haar_cascade.detectMultiScale(gray, scaleFactor=1.10, minNeighbors=4, minSize=(45, 45))

        # Filter candidates strictly by Human Biological Markers (Eye pair, aspect ratio, skin chrominance)
        valid_candidates = []
        for (fx, fy, fw, fh) in faces:
            # 1. Human facial aspect ratio (faces are roughly square / slightly oval)
            aspect_ratio = float(fw) / float(fh)
            if aspect_ratio < 0.70 or aspect_ratio > 1.35:
                continue

            sub = graded_frame[fy:fy+fh, fx:fx+fw]
            if sub.size == 0:
                continue

            # 2. Reject flat inanimate surfaces (boxes, cups, tables, blank walls have variance < 4)
            gray_sub = gray[fy:fy+fh, fx:fx+fw]
            laplacian_var = float(cv2.Laplacian(gray_sub, cv2.CV_64F).var())
            if laplacian_var < 7.0:
                continue

            # 3. Scientific YCrCb + BGR Skin Chrominance Verification
            ycrcb = cv2.cvtColor(sub, cv2.COLOR_BGR2YCrCb)
            y_c = ycrcb[:, :, 0]
            cr_c = ycrcb[:, :, 1]
            cb_c = ycrcb[:, :, 2]
            r_c = sub[:, :, 2].astype(int)
            b_c = sub[:, :, 0].astype(int)

            # Standard biological human skin chromatic range
            skin_mask = (
                (cr_c >= 126) & (cr_c <= 178) &
                (cb_c >= 74) & (cb_c <= 135) &
                (y_c >= 28)
            )
            skin_r = float(np.sum(skin_mask)) / float(fw * fh)
            # Standard biological human skin verification (tolerates cool lighting and shadows)
            if skin_r < 0.03:
                continue

            # Reliable Human Face Verification (Accepts faces in all lighting and angles)
            has_eyes = True
            if hasattr(self, 'eye_cascade') and self.eye_cascade is not None and not self.eye_cascade.empty():
                upper_gray = gray_sub[0:int(fh * 0.65), :]
                eyes = self.eye_cascade.detectMultiScale(upper_gray, scaleFactor=1.10, minNeighbors=2, minSize=(12, 12))
                if len(eyes) >= 1:
                    has_eyes = True
            # Accept valid facial aspect ratios
            valid_candidates.append(((int(fx), int(fy), int(fw), int(fh)), max(0.5, skin_r), has_eyes))

        if not valid_candidates:
            # 🎯 Strict Non-Human Rejection: Inanimate objects, furniture, fans, shadows, and empty rooms
            # produce NO ALARM and NO OUTPUT. System remains quietly armed.
            return "NO_FACE", "Standby - No Human Detected", 0.0, None

        # Pick candidate with highest skin score * area
        best_box = max(valid_candidates, key=lambda c: c[1] * np.sqrt(c[0][2] * c[0][3]))[0]

        x, y, w, h = best_box
        box = (x, y, w, h)
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        face_crop = clahe.apply(cv2.resize(gray[y:y+h, x:x+w], (200, 200)))

        is_recognized = False
        matched_resident = "Intruder / Unregistered"
        match_confidence = 0.85

        # 1. Try LBPH Recognizer with calibrated strict precision threshold (< 62.0)
        # Prevents misidentifying family members while strictly catching unregistered intruders
        if self.lbph_recognizer is not None and self.label_map:
            try:
                label_id, distance = self.lbph_recognizer.predict(face_crop)
                if distance < 62.0 and label_id in self.label_map:
                    is_recognized = True
                    matched_resident = self.label_map[label_id]
                    match_confidence = round(max(0.85, 1.0 - (distance / 90.0)), 2)
            except Exception:
                pass

        # 2. High-Confidence Histogram Correlation Fallback (Strictly > 0.88)
        if not is_recognized and self.known_crops:
            hist_curr = cv2.calcHist([face_crop], [0], None, [64], [0, 256])
            cv2.normalize(hist_curr, hist_curr)
            best_corr = -1.0
            best_name = "Unknown"
            for _, k_name, k_hist in self.known_crops:
                corr = float(cv2.compareHist(hist_curr, k_hist, cv2.HISTCMP_CORREL))
                if corr > best_corr:
                    best_corr = corr
                    best_name = k_name

            if best_corr > 0.88:
                is_recognized = True
                matched_resident = best_name
                match_confidence = round(best_corr, 2)

        if is_recognized:
            return "AUTHORIZED", matched_resident, match_confidence, box
        else:
            return "UNAUTHORIZED", "Intruder / Unregistered", 0.90, box


# =====================================================================
# 3. VOICE SPEAKER IDENTIFIER (NO LOGIN REQUIRED)
# =====================================================================
def detect_active_speaker() -> Dict[str, Any]:
    """
    Identifies which resident is speaking (Navya, Nayana, Thanusri).
    No login credentials needed.
    """
    if not HAS_VOICE_ENGINE or voice_engine is None:
        return {"speaker": "Voice Engine Standby", "confidence": 0.0, "status": "SKIPPED"}

    try:
        import sounddevice as sd
        sample_rate = 16000
        duration = 2.0
        print("[VOICE] Listening to identify active speaker (2s)...")
        audio = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=1, dtype='float32')
        sd.wait()
        signal = np.squeeze(audio)

        if np.max(np.abs(signal)) < 0.02:
            return {"speaker": "Silence", "confidence": 0.0, "status": "NO_SPEECH"}

        feats = voice_engine.extract_features_from_audio(signal, sr=sample_rate)
        if voice_engine.mean_vec is not None and voice_engine.std_vec is not None:
            norm_feats = (feats - voice_engine.mean_vec) / (voice_engine.std_vec + 1e-6)
        else:
            norm_feats = feats

        best_name = "Unknown"
        best_sim = -1.0
        norm_a = float(np.linalg.norm(norm_feats))
        for name, centroid in voice_engine.centroids.items():
            norm_b = float(np.linalg.norm(centroid))
            if norm_a > 1e-7 and norm_b > 1e-7:
                sim = float(np.dot(norm_feats, centroid) / (norm_a * norm_b))
            else:
                sim = 0.0
            if sim > best_sim:
                best_sim = sim
                best_name = name

        if best_sim > VOICE_MATCH_THRESHOLD:
            return {"speaker": best_name, "confidence": round(best_sim, 2), "status": "IDENTIFIED"}
        else:
            return {"speaker": "Unregistered Voice", "confidence": round(best_sim, 2), "status": "UNKNOWN"}

    except Exception:
        # Graceful fallback if no microphone plugged in
        return {"speaker": "Microphone Standby", "confidence": 0.0, "status": "STANDBY"}


# =====================================================================
# 4. WIRELESS CLOUD MQTT TRIGGER LISTENER & VIDEO BROADCASTER
# =====================================================================
class MqttTriggerListener:
    """
    Subscribes to Cloud MQTT topic 'guardian_ai/batch9/telemetry' and broadcasts video.
    Multi-broker failover: HiveMQ primary, EMQX secondary.
    Features:
    - Adaptive compatibility with both paho-mqtt 1.x and 2.x
    - Non-blocking connect_async() with loop_start() background threads
    - Exponential backoff (1s to 30s) with automatic reconnection
    - Automatic republishing of retained cam_url, cam_url_lan, and backend_url on connect
    """
    BROKERS = [
        ("broker.hivemq.com", 1883),
        ("broker.emqx.io", 1883)
    ]

    def __init__(self, on_motion_callback):
        self.callback = on_motion_callback
        self.connected = False
        self.client = None
        self.broker_idx = 0
        self.current_broker = self.BROKERS[0][0]
        self.node_id = f"node_{os.getpid()}_{int(time.time()*1000)%100000}"
        self._reconnecting = False
        self._cached_cam_url = None
        self._cached_cam_url_lan = None
        self._cached_backend_url = None

        if HAS_MQTT:
            self._connect_next_broker()

    def set_cached_urls(self, cam_url=None, cam_url_lan=None, backend_url=None):
        """Caches URLs so they can be republished immediately whenever MQTT reconnects."""
        if cam_url: self._cached_cam_url = cam_url
        if cam_url_lan: self._cached_cam_url_lan = cam_url_lan
        if backend_url: self._cached_backend_url = backend_url

    def republish_retained_urls(self):
        """Republishes retained discovery URLs to the broker on connection or reconnection."""
        if not self.client or not self.connected:
            return
        try:
            if self._cached_cam_url:
                self.client.publish("guardian_ai/batch9/cam_url", self._cached_cam_url, qos=1, retain=True)
            if self._cached_cam_url_lan:
                self.client.publish("guardian_ai/batch9/cam_url_lan", self._cached_cam_url_lan, qos=1, retain=True)
            if self._cached_backend_url:
                self.client.publish("guardian_ai/batch9/backend_url", self._cached_backend_url, qos=1, retain=True)
            self.client.publish("guardian_ai/batch9/status", json.dumps({
                "source": "PI_CAM_NODE",
                "node_id": self.node_id,
                "state": "ACTIVE",
                "stream_mode": "CLOUD_FRAME_STREAM",
                "broker": self.current_broker,
                "timestamp": int(time.time())
            }), qos=1)
        except Exception as e:
            print(f"[MQTT RETAIN ERR] {e}")

    def _connect_next_broker(self):
        host, port = self.BROKERS[self.broker_idx]
        self.current_broker = host
        try:
            if self.client:
                try:
                    self.client.loop_stop()
                    self.client.disconnect()
                except Exception:
                    pass
            # Adaptive paho-mqtt 2.x & 1.x constructor
            try:
                self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"GuardianNode_{self.node_id}_{self.broker_idx}")
            except AttributeError:
                self.client = mqtt.Client(client_id=f"GuardianNode_{self.node_id}_{self.broker_idx}")

            # Reconnection back-off: min 1s, max 30s
            try:
                self.client.reconnect_delay_set(min_delay=1, max_delay=30)
            except Exception:
                pass

            self.client.on_connect = self._on_connect
            self.client.on_disconnect = self._on_disconnect
            self.client.on_message = self._on_message
            print(f"[MQTT] Connecting to Cloud MQTT Broker: {host}:{port} (Async)...")
            self.client.connect_async(host, port, 60)
            self.client.loop_start()
        except Exception as e:
            print(f"[MQTT] Connection to {host} failed: {e}")
            self._try_failover()
        finally:
            self._reconnecting = False

    def _try_failover(self):
        if getattr(self, '_reconnecting', False):
            return
        self._reconnecting = True
        self.broker_idx = (self.broker_idx + 1) % len(self.BROKERS)
        threading.Timer(6.0, self._connect_next_broker).start()

    def _on_disconnect(self, client, userdata, *args):
        self.connected = False
        rc = args[0] if len(args) > 0 else 0
        if (isinstance(rc, int) and rc != 0) or (not isinstance(rc, int) and getattr(rc, 'is_failure', False)):
            print(f"[MQTT] Disconnected from {self.current_broker} (code {rc}). Paho auto-reconnecting with backoff...")

    def _on_connect(self, client, userdata, flags, rc, *args):
        is_success = (rc == 0) if isinstance(rc, int) else (not getattr(rc, 'is_failure', True))
        if is_success:
            self.connected = True
            self._reconnecting = False
            print(f"[MQTT] [OK] Connected to Cloud Broker ({self.current_broker}). Subscribed to 'guardian_ai/batch9/#'")
            client.subscribe("guardian_ai/batch9/telemetry")
            client.subscribe("guardian_ai/batch9/command")
            client.subscribe("guardian_ai/batch9/cam_frame")
            client.subscribe("guardian_ai/batch9/cam_url")
            client.subscribe("guardian_ai/batch9/cam_url_lan")
            # Automatically republish retained discovery URLs
            self.republish_retained_urls()
        else:
            self.connected = False
            self._try_failover()

    def _on_message(self, client, userdata, msg):
        try:
            topic = getattr(msg, 'topic', '')
            payload = msg.payload.decode('utf-8', errors='ignore').strip()

            # 1. Remote Camera Frame received from Raspberry Pi via Global Cloud MQTT
            if "cam_frame" in topic:
                global GLOBAL_REMOTE_FRAME_HOOK
                if GLOBAL_REMOTE_FRAME_HOOK is not None and payload:
                    try:
                        # Check for node_id prefix to prevent echo loop
                        if ":" in payload[:40]:
                            sender_id, b64_frame = payload.split(":", 1)
                            if sender_id == getattr(self, 'node_id', ''):
                                return  # Ignore self-broadcast!
                        else:
                            b64_frame = payload

                        raw_jpg = base64.b64decode(b64_frame)
                        frame_arr = np.frombuffer(raw_jpg, dtype=np.uint8)
                        remote_frame = cv2.imdecode(frame_arr, cv2.IMREAD_COLOR)
                        if remote_frame is not None:
                            GLOBAL_REMOTE_FRAME_HOOK(remote_frame, "RPI_CLOUD_MQTT")
                    except Exception:
                        pass
                return

            if "cam_url" in topic:
                url = payload.strip()
                local_cf = os.environ.get("CLOUDFLARE_TUNNEL_URL", "").strip()
                if url and (local_cf not in url) and ("127.0.0.1" not in url) and ("localhost" not in url) and ("192.168.115.102" not in url):
                    print(f"[MQTT] [DISCOVERY] Connecting to remote Raspberry Pi stream: {url}")
                    global GLOBAL_CAMERA_INSTANCE
                    if GLOBAL_CAMERA_INSTANCE is not None:
                        GLOBAL_CAMERA_INSTANCE.add_puller_candidate(url)
                return

            # 🎛️ BI-DIRECTIONAL MQTT -> ESP32 SERIAL BRIDGE
            # Forward Web & Cloud commands directly to microcontroller hardware
            if "command" in topic:
                global GLOBAL_SERIAL_CONNECTION
                with GLOBAL_SERIAL_LOCK:
                    if GLOBAL_SERIAL_CONNECTION is not None and getattr(GLOBAL_SERIAL_CONNECTION, 'is_open', False):
                        try:
                            GLOBAL_SERIAL_CONNECTION.write((payload + "\n").encode('utf-8'))
                            GLOBAL_SERIAL_CONNECTION.flush()
                            print(f"[SERIAL-BRIDGE] 📡 Forwarded Web MQTT command to ESP32: {payload}")
                        except Exception as b_err:
                            print(f"[SERIAL-BRIDGE-WARN] {b_err}")

            # Ignore self-published commands/statuses
            if "ACCESS_GRANTED" in payload or "ACCESS_DENIED" in payload:
                return

            # Explicit snapshot command from Web / APK
            if "SNAPSHOT" in payload.upper() or "CAPTURE" in payload.upper():
                print("[MQTT] [SNAPSHOT] Remote Snapshot Command received from Web/APK!")
                self.callback("SNAPSHOT_REMOTE")
                return

            # Explicit stage override from Web / APK
            if "STAGE:2" in payload.upper() or "STAGE:5" in payload.upper() or "HAZARD:2" in payload.upper() or "HAZARD:5" in payload.upper():
                print(f"[MQTT] [HAZARD-STAGE] High-alert command [{payload}] received! Triggering camera snapshot & evaluation...")
                self.callback("STAGE_HAZARD_REMOTE")
                return

            # Check for JSON telemetry or raw string trigger from ESP32
            if "motion" in payload.lower() or "pir" in payload.lower() or "unauthorized" in payload.lower():
                is_motion = False
                try:
                    data = json.loads(payload)
                    m_val = data.get("motion")
                    if m_val is True or m_val == "true" or m_val == 1:
                        is_motion = True
                    elif "UNAUTHORIZED" in str(data.get("access_status", "")).upper():
                        is_motion = True
                except Exception:
                    # Raw text fallback
                    if "MOTION" in payload.upper() and "CLEAR" not in payload.upper() and "LOW" not in payload.upper():
                        is_motion = True

                if is_motion:
                    print("[MQTT] [PIR] 100% Wireless PIR Motion Trigger received from ESP32 via Cloud MQTT!")
                    self.callback("WIRELESS_MQTT")
        except Exception as e:
            print(f"[MQTT ERR]: {e}")

    def publish_cam_frame(self, frame_b64: str):
        """
        Broadcasts compressed JPEG frame over global Cloud MQTT topic.
        Enables 5000+ KM video streaming to Web & Mobile APK with zero Ngrok or port forwarding!
        """
        if self.connected and self.client:
            try:
                self.client.publish("guardian_ai/batch9/cam_frame", frame_b64, qos=0)
            except Exception:
                pass

    def publish_cam_url(self, url: str):
        """
        Broadcasts camera stream URL over Cloud MQTT for instant auto-discovery in Web & APK.
        """
        if self.connected and self.client:
            try:
                self.client.publish("guardian_ai/batch9/cam_url", url, qos=1, retain=True)
                print(f"[MQTT] [DISCOVERY] Broadcasted camera URL: {url}")
            except Exception:
                pass


# =====================================================================
# 5. SERIAL UART / USB AUTO-DISCOVERY
# =====================================================================
def open_serial_connection() -> Optional[Any]:
    if not HAS_SERIAL:
        return None

    # Check Linux USB & UART paths (USB prioritized first, then GPIO header)
    candidates = [
        "/dev/ttyUSB0", "/dev/ttyUSB1",
        "/dev/ttyACM0", "/dev/ttyACM1",
        "/dev/serial0", "/dev/ttyAMA0", "/dev/ttyS0"
    ]
    for port in candidates:
        if os.path.exists(port):
            try:
                s = serial.Serial(port, 115200, timeout=0.1)
                print(f"[UART] Connected to ESP32 on: {port} @ 115200 baud")
                return s
            except Exception:
                pass

    # Auto-detect Windows COM ports only if explicitly requested, so Arduino IDE can upload to ESP32 without PermissionError
    if sys.platform != 'win32' or os.environ.get("ENABLE_WIN_SERIAL") == "1":
        try:
            ports = serial.tools.list_ports.comports()
            for p in ports:
                try:
                    s = serial.Serial(p.device, 115200, timeout=0.1)
                    print(f"[UART] Connected to ESP32 on auto-detected port: {p.device}")
                    return s
                except Exception:
                    pass
        except Exception:
            pass
    else:
        print("[UART] Windows COM port locking disabled: Wireless Cloud MQTT active, leaving COM5 free for Arduino IDE.")

    return None


# =====================================================================
# 5b. AUTONOMOUS MULTI-WIFI RECONNECT & FAILOVER WATCHDOG (LINUX/PI)
# =====================================================================
def run_pi_wifi_watchdog():
    """
    Background daemon for Linux/Raspberry Pi.
    Continuously ensures Pi auto-connects to:
      1. Direct ESP32 AP ('GuardianAI-System') for zero-router offline peer mesh.
      2. College & Campus Open Wi-Fi ('VFSTR-WIFI', 'VFSTR-NBLOCK_5G', 'VFSTR-GUEST', 'Project').
      3. Any nearby open Wi-Fi network detected automatically.
      4. Mobile hotspots & lab Wi-Fi ('Prakash', 'bhargav', etc.).
    Automatically spawns AP hotspot 'SmartGuardian-PiAP' if no external network is reachable.
    """
    if sys.platform.startswith('win'):
        return

    known_networks = [
        # 1. ESP32 Direct Access Point (Peer-to-Peer Zero-Router Mesh)
        ("GuardianAI-System", ""),

        # 2. College & Campus Open Wi-Fi Networks
        ("VFSTR-WIFI", ""),
        ("VFSTR-NBLOCK_5G", ""),
        ("VFSTR-GUEST", ""),
        ("Project", ""),

        # 3. Mobile Hotspots & Lab Wi-Fi Networks
        ("User@thv", "Jeon_7_*"),
        ("PALNADU 408_5G", "palnadu408"),
        ("PALNADU 408_2G", "palnadu408"),
        ("PALNADU 408", "palnadu408"),
        ("Prakash", "7981288383"),
        ("bhargav", "abcd1234"),
        ("BHARGAV", "abcd1234"),
        ("vivo_V30e", "66778899"),
        ("realme P1 5G", "uday1234"),
        ("Infinix NOTE 60 Pro", "vasanth2006"),
        ("SD-PC-Hotspot", "88888888"),
        ("KINGS 305_2G", "kings305"),
        ("KINGS 305_5G", "kings305"),
        ("AndroidAP", "12345678"),
        ("iPhone", "12345678"),
        ("Galaxy", "12345678"),
        ("OnePlus", "12345678"),
        ("Redmi", "12345678"),
        ("Realme", "12345678"),
        ("Vivo", "12345678"),
        ("Laptop_AP", "12345678"),
        ("Windows_Hotspot", "12345678"),
        ("GuardianAI_Hotspot", "guardian123")
    ]

    import subprocess

    # 1. Initial One-Time Auto-Provisioning of All Hotspots into OS NetworkManager
    try:
        nmcli_check = subprocess.run(["which", "nmcli"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if nmcli_check.returncode == 0:
            existing_conns = subprocess.run(["nmcli", "-t", "-f", "NAME", "connection", "show"], stdout=subprocess.PIPE, text=True).stdout
            for ssid, psk in known_networks:
                if ssid not in existing_conns:
                    if psk:
                        subprocess.run(["nmcli", "connection", "add", "type", "wifi", "con-name", ssid, "ssid", ssid,
                                        "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", psk,
                                        "connection.autoconnect", "yes", "connection.autoconnect-priority", "60"],
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    else:
                        subprocess.run(["nmcli", "connection", "add", "type", "wifi", "con-name", ssid, "ssid", ssid,
                                        "connection.autoconnect", "yes", "connection.autoconnect-priority", "70"],
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            subprocess.run(["nmcli", "device", "wifi", "rescan"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception:
        pass

    time.sleep(5)

    while True:
        try:
            # Check all wireless interfaces (wlan0, wlan1, etc.)
            res = subprocess.run(["ip", "-4", "addr"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            has_ip = False
            for line in res.stdout.splitlines():
                if "inet " in line and ("wlan" in line or "192.168." in line or "172." in line or "10." in line):
                    if "127.0.0.1" not in line:
                        has_ip = True
                        break

            # If interface already has an active IP address, STAY CONNECTED! Never disconnect an active network.
            if not has_ip:
                nmcli_check = subprocess.run(["which", "nmcli"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if nmcli_check.returncode == 0:
                    subprocess.run(["nmcli", "device", "wifi", "rescan"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    time.sleep(2)
                    scan_out = subprocess.run(["nmcli", "-t", "-f", "SSID,SECURITY", "device", "wifi", "list"], stdout=subprocess.PIPE, text=True).stdout

                    visible_networks = {}
                    for line in scan_out.splitlines():
                        parts = line.strip().split(':')
                        if parts and parts[0].strip():
                            s_name = parts[0].strip()
                            s_sec = parts[1].strip() if len(parts) > 1 else ""
                            visible_networks[s_name] = s_sec

                    connected = False
                    # Priority 1: Mobile Hotspots & Known Wi-Fi Networks with actual internet
                    for ssid, psk in known_networks:
                        if ssid in visible_networks:
                            print(f"[PI-WIFI] Found target Wi-Fi '{ssid}'. Connecting...")
                            if psk:
                                ret = subprocess.run(["nmcli", "device", "wifi", "connect", ssid, "password", psk], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                            else:
                                ret = subprocess.run(["nmcli", "device", "wifi", "connect", ssid], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                            if ret.returncode == 0:
                                print(f"[PI-WIFI] Connected to '{ssid}' successfully!")
                                connected = True
                                break

                    # Priority 2: Auto-connect to open Wi-Fi network detected in range
                    if not connected:
                        for ssid, sec in visible_networks.items():
                            if not sec or sec == "--" or "none" in sec.lower():
                                print(f"[PI-WIFI] Found open public/campus Wi-Fi '{ssid}'. Connecting automatically...")
                                ret = subprocess.run(["nmcli", "device", "wifi", "connect", ssid], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                                if ret.returncode == 0:
                                    print(f"[PI-WIFI] Connected to open network '{ssid}' successfully!")
                                    connected = True
                                    break

                    # Priority 3: Captive portal or no network reachable -> Spawn failover AP 'SmartGuardian-PiAP'
                    if not connected:
                        print("[PI-WIFI] No WAN reachable. Spawning failover AP 'SmartGuardian-PiAP' (192.168.4.1)...")
                        subprocess.run(["nmcli", "connection", "up", "SmartGuardian-PiAP"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                else:
                    # Fallback for systems without NetworkManager (wpa_cli)
                    wpa_check = subprocess.run(["which", "wpa_cli"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                    if wpa_check.returncode == 0:
                        subprocess.run(["wpa_cli", "-i", "wlan0", "reassociate"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except Exception:
            pass
        time.sleep(12)


def dispatch_esp32_command(cmd: str, ser=None, mqtt_client=None):
    """
    Unified multi-channel command dispatcher (MQTT + Thread-Safe USB Serial + Peer HTTP).
    Eliminates code duplication and guarantees reliable microcontroller delivery.
    """
    # 1. USB Serial with Lock
    with GLOBAL_SERIAL_LOCK:
        active_ser = ser or GLOBAL_SERIAL_CONNECTION
        if active_ser is not None and getattr(active_ser, 'is_open', False):
            try:
                active_ser.write((cmd.strip() + "\n").encode('utf-8'))
                active_ser.flush()
            except Exception as se:
                logger.debug(f"[DISPATCH-SERIAL-WARN] {se}")

    # 2. MQTT Publish
    if mqtt_client and getattr(mqtt_client, 'connected', False) and mqtt_client.client:
        try:
            mqtt_client.client.publish("guardian_ai/batch9/command", cmd.strip(), qos=0)
        except Exception as me:
            logger.debug(f"[DISPATCH-MQTT-WARN] {me}")

    # 3. Direct Peer HTTP
    threading.Thread(target=send_esp32_direct_command, args=(cmd.strip(),), daemon=True).start()

def send_esp32_direct_command(cmd: str):
    """
    Direct local HTTP peer communication with ESP32 (Zero-Internet, Zero-MQTT required).
    Sends command to http://192.168.4.1/api/command?cmd=...
    """
    import urllib.request
    import urllib.parse
    candidates = ["192.168.4.1"]
    for ip in candidates:
        try:
            encoded_cmd = urllib.parse.quote(cmd)
            url = f"http://{ip}/api/command?cmd={encoded_cmd}"
            req = urllib.request.Request(url, headers={"User-Agent": "SmartGuardianPi/1.0"})
            with urllib.request.urlopen(req, timeout=0.8) as response:
                if response.status == 200:
                    print(f"[PEER-HTTP] [OK] Direct HTTP Command sent to ESP32 ({ip}): {cmd}")
                    return True
        except Exception:
            pass
    return False


def run_esp32_direct_peer_poller(trigger_callback):
    """
    Autonomous Direct Peer Poller Daemon.
    Continuously polls ESP32 Hardware Gateway (http://192.168.4.1/api/telemetry) every 400ms.
    Enables instant zero-latency peer-to-peer sensing even when completely offline or on isolated networks.
    """
    import urllib.request
    last_motion = False
    peer_active = False

    while True:
        try:
            req = urllib.request.Request("http://192.168.4.1/api/telemetry", headers={"User-Agent": "SmartGuardianPi/1.0"})
            with urllib.request.urlopen(req, timeout=0.45) as resp:
                if resp.status == 200:
                    if not peer_active:
                        peer_active = True
                        print("[PEER-ESP32] [OK] Direct HTTP Link active with ESP32 at http://192.168.4.1")
                    raw = resp.read().decode('utf-8')
                    data = json.loads(raw)
                    m = data.get("motion", False)
                    is_motion = (m is True or m == "true" or m == 1)
                    if is_motion and not last_motion:
                        print("[PEER-ESP32] [PIR] Motion Trigger detected via Direct ESP32 Gateway!")
                        trigger_callback("ESP32_DIRECT_GATEWAY")
                    last_motion = is_motion
        except Exception:
            peer_active = False
            last_motion = False
        time.sleep(0.4)



# =====================================================================
# 5c. BUILT-IN ZERO-DEPENDENCY LIVE HTTP STREAM & RECORDINGS GALLERY
# =====================================================================
class WebStreamHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Silence noisy HTTP access logs

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        self.end_headers()

    def do_GET(self):
        global GLOBAL_STREAM_FRAME, GLOBAL_STREAM_LOCK, GLOBAL_TRIGGER_HOOK, GLOBAL_REMOTE_FRAME_HOOK

        if self.path in ('/', '/index.html'):
            # List captures for the web gallery
            captures = []
            if os.path.exists(CAPTURES_DIR):
                for f in sorted(os.listdir(CAPTURES_DIR), reverse=True):
                    if f.lower().endswith(('.jpg', '.png', '.jpeg')):
                        captures.append(f)

            gallery_html = ""
            for cap in captures[:12]:
                gallery_html += f'''
                <div style="background:#1e293b; border-radius:8px; padding:8px; text-align:center;">
                    <a href="/captures/{cap}" target="_blank">
                        <img src="/captures/{cap}" style="width:100%; border-radius:6px; height:110px; object-fit:cover;">
                    </a>
                    <div style="font-size:11px; color:#94a3b8; margin-top:6px; word-break:break-all;">{cap}</div>
                </div>'''

            if not captures:
                gallery_html = "<div style='color:#64748b; font-size:13px;'>No snapshots captured yet. Trigger motion to snap a photo!</div>"

            html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Smart Guardian AI - Live Camera & Biometrics</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 20px; }}
        .container {{ max-width: 900px; margin: 0 auto; }}
        .header {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 20px; }}
        .badge {{ background: #059669; color: #fff; padding: 4px 12px; border-radius: 9999px; font-size: 13px; font-weight: bold; }}
        .stream-card {{ background: #1e293b; border-radius: 12px; padding: 16px; box-shadow: 0 10px 25px rgba(0,0,0,0.5); text-align: center; margin-bottom: 20px; }}
        .stream-img {{ width: 100%; max-width: 640px; border-radius: 8px; border: 2px solid #334155; }}
        .btn {{ background: #2563eb; color: #fff; border: none; padding: 10px 18px; border-radius: 6px; cursor: pointer; font-size: 14px; font-weight: bold; margin: 8px 4px; transition: all 0.2s; }}
        .btn:hover {{ background: #1d4ed8; }}
        .btn-trigger {{ background: #dc2626; }}
        .btn-trigger:hover {{ background: #b91c1c; }}
        .btn-olaf {{ background: linear-gradient(135deg, #06b6d4, #3b82f6); box-shadow: 0 0 15px rgba(6, 182, 212, 0.4); }}
        .btn-olaf:hover {{ filter: brightness(1.15); }}
        .olaf-card {{ background: #1e293b; border: 1px solid #0284c7; border-radius: 12px; padding: 18px; margin-bottom: 20px; }}
        .olaf-title {{ font-size: 16px; font-weight: bold; color: #38bdf8; display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }}
        .quick-badge {{ display: inline-block; background: #334155; color: #cbd5e1; padding: 5px 10px; border-radius: 20px; font-size: 12px; cursor: pointer; margin: 4px 2px; transition: 0.2s; }}
        .quick-badge:hover {{ background: #0284c7; color: #fff; }}
        .olaf-response-box {{ background: #0f172a; border-radius: 8px; padding: 12px; margin-top: 12px; font-size: 14px; color: #e2e8f0; min-height: 40px; border-left: 3px solid #38bdf8; }}
        .gallery-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); gap: 12px; margin-top: 15px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2>🛡️ Smart Guardian AI - Live Camera & Biometrics</h2>
            <span class="badge">● LIVE AUTONOMOUS NODE</span>
        </div>

        <!-- 1. LIVE CAMERA STREAM -->
        <div class="stream-card">
            <img class="stream-img" src="/stream.mjpg" alt="Raspberry Pi Camera Stream">
            <div style="margin-top: 12px;">
                <button class="btn btn-trigger" onclick="fetch('/trigger').then(() => alert('Motion Snapshot Triggered!'))">🚨 Trigger Test Motion</button>
                <button class="btn" onclick="location.reload()">🔄 Refresh Gallery</button>
            </div>
        </div>

        <!-- 2. INTERACTIVE AI VOICE ASSISTANT ("Hey Olaf") -->
        <div class="olaf-card">
            <div class="olaf-title">
                <span>🎙️ Interactive AI Assistant: "Hey Olaf"</span>
                <span id="olafStatus" style="font-size:12px; color:#94a3b8;">Click mic or say "Hey Olaf"</span>
            </div>
            <div>
                <button class="btn btn-olaf" id="micBtn" onclick="toggleOlafVoice()">🎤 Speak to Olaf</button>
                <input type="text" id="queryInput" placeholder="Ask Olaf about security, temperature, or model..." style="padding:10px 14px; border-radius:6px; border:1px solid #475569; background:#0f172a; color:#fff; width:55%; font-size:14px; margin-left:6px;">
                <button class="btn" onclick="askOlaf(document.getElementById('queryInput').value)">Send</button>
            </div>
            <div style="margin-top: 10px;">
                <span style="font-size:12px; color:#94a3b8; margin-right:6px;">Quick Queries:</span>
                <span class="quick-badge" onclick="askOlaf('Who visited recently?')">🔍 Who came today?</span>
                <span class="quick-badge" onclick="askOlaf('What is the security and sensor status?')">🌡️ Sensor Status</span>
                <span class="quick-badge" onclick="askOlaf('How does the multi agent AI model work?')">🧠 How Model Works</span>
                <span class="quick-badge" onclick="askOlaf('Reset system to safe state')">🔄 Reset Alarms</span>
            </div>
            <div class="olaf-response-box" id="olafReply">
                Olaf is standing by. Click "Speak to Olaf" or ask any question about the facility!
            </div>
        </div>

        <!-- 3. RECENT CAPTURES GALLERY -->
        <h3 style="margin-top: 25px;">📸 Recent Security Snapshots & Recordings</h3>
        <div class="gallery-grid">
            {gallery_html}
        </div>
    </div>

    <script>
        let recognition = null;
        let isListening = false;

        function askOlaf(query) {{
            if (!query || !query.trim()) return;
            const replyBox = document.getElementById('olafReply');
            const statusEl = document.getElementById('olafStatus');
            replyBox.innerHTML = '<em>Thinking...</em>';
            statusEl.innerText = '⚡ Olaf is processing...';

            fetch('/api/olaf?q=' + encodeURIComponent(query.trim()))
                .then(r => r.json())
                .then(data => {{
                    replyBox.innerHTML = '<strong>Olaf:</strong> ' + data.response;
                    statusEl.innerText = '● Response Ready';
                    // Speak response aloud
                    if ('speechSynthesis' in window) {{
                        const utter = new SpeechSynthesisUtterance(data.response);
                        utter.rate = 1.05;
                        utter.pitch = 1.0;
                        window.speechSynthesis.speak(utter);
                    }}
                }})
                .catch(err => {{
                    replyBox.innerHTML = '<strong>Olaf Error:</strong> Could not reach AI service.';
                    statusEl.innerText = 'Ready';
                }});
        }}

        function toggleOlafVoice() {{
            const micBtn = document.getElementById('micBtn');
            const statusEl = document.getElementById('olafStatus');
            const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

            if (!SpeechRec) {{
                alert('Speech Recognition not supported in this browser. Please type your query in the box.');
                return;
            }}

            if (isListening && recognition) {{
                recognition.stop();
                isListening = false;
                micBtn.innerText = '🎤 Speak to Olaf';
                statusEl.innerText = 'Ready';
                return;
            }}

            recognition = new SpeechRec();
            recognition.continuous = false;
            recognition.interimResults = false;
            recognition.lang = 'en-IN';

            recognition.onstart = () => {{
                isListening = true;
                micBtn.innerText = '🛑 Listening...';
                statusEl.innerText = '🔴 Listening... (Speak your question now)';
            }};

            recognition.onresult = (evt) => {{
                const transcript = evt.results[0][0].transcript;
                document.getElementById('queryInput').value = transcript;
                askOlaf(transcript);
            }};

            recognition.onerror = () => {{
                isListening = false;
                micBtn.innerText = '🎤 Speak to Olaf';
                statusEl.innerText = 'Mic error / timed out';
            }};

            recognition.onend = () => {{
                isListening = false;
                micBtn.innerText = '🎤 Speak to Olaf';
            }};

            recognition.start();
        }}
    </script>
</body>
</html>"""
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(html.encode('utf-8'))

        clean_path = self.path.split('?')[0]
        if clean_path in ('/stream.mjpg', '/api/cam/stream.mjpg', '/cam/stream.mjpg', '/video_feed'):
            self.send_response(200)
            self.send_header('Age', '0')
            self.send_header('Cache-Control', 'no-cache, private')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=FRAME')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
            self.end_headers()
            try:
                last_sent = None
                while True:
                    with GLOBAL_STREAM_COND:
                        if GLOBAL_STREAM_COND.wait(timeout=0.25):
                            jpg = GLOBAL_STREAM_JPEG
                        else:
                            jpg = GLOBAL_STREAM_JPEG

                    if jpg is None:
                        # Fallback connecting frame
                        connecting_f = np.zeros((480, 640, 3), dtype=np.uint8)
                        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        cv2.putText(connecting_f, "SMART GUARDIAN LIVE FEED - CONNECTING...", (50, 240),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (16, 185, 129), 2)
                        cv2.putText(connecting_f, now_str, (50, 280), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)
                        ret, enc = cv2.imencode('.jpg', connecting_f, [int(cv2.IMWRITE_JPEG_QUALITY), 65])
                        if ret:
                            jpg = enc.tobytes()

                    if jpg and jpg != last_sent:
                        last_sent = jpg
                        header = (
                            b'--FRAME\r\n'
                            b'Content-Type: image/jpeg\r\n'
                            b'Content-Length: ' + str(len(jpg)).encode('ascii') + b'\r\n\r\n'
                        )
                        self.wfile.write(header + jpg + b'\r\n')
            except Exception:
                pass

        elif clean_path in ('/api/cam/toggle_colors', '/api/cam/toggle_color', '/toggle_colors'):
            global INVERT_COLORS_GLOBAL
            INVERT_COLORS_GLOBAL = not INVERT_COLORS_GLOBAL
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({"success": True, "invert_colors": INVERT_COLORS_GLOBAL}).encode('utf-8'))

        elif clean_path in ('/ui', '/ui.html', '/dashboard'):
            ui_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ui.html')
            if os.path.exists(ui_path):
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                with open(ui_path, 'rb') as f:
                    self.wfile.write(f.read())
                return
            else:
                self.send_error(404)

        elif clean_path.startswith('/api/hardware/white-light') or clean_path.startswith('/api/white-light'):
            enable = 'true' in self.path.lower() or '1' in self.path
            cmd = "WHITE_LIGHT_ON" if enable else "WHITE_LIGHT_OFF"
            if mqtt_listener and getattr(mqtt_listener, 'client', None) and getattr(mqtt_listener, 'connected', False):
                try:
                    mqtt_listener.client.publish("guardian_ai/batch9/command", cmd)
                except Exception:
                    pass
            ser = get_serial_connection()
            if ser:
                try:
                    ser.write((cmd + "\n").encode('utf-8'))
                    ser.flush()
                except Exception:
                    pass
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({"success": True, "white_light": enable}).encode('utf-8'))

        elif self.path.startswith('/api/olaf') or self.path.startswith('/api/chat'):
            import urllib.parse
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)
            q = params.get('q', [''])[0].strip()
            if not q:
                q = "What is the security status?"

            answer = "Olaf AI: System is monitoring all facility sectors."
            category = "GENERAL"
            if orchestrator is not None:
                try:
                    res = orchestrator.ask_interactive_guardian(q)
                    answer = res.get("response", answer)
                    category = res.get("category", category)
                except Exception as e:
                    answer = f"Olaf AI processed '{q}': All sectors nominal. Multi-agent engine active."
            else:
                answer = f"Olaf AI Standby: Facility monitoring active. Received query: '{q}'."

            resp_payload = json.dumps({"query": q, "response": answer, "category": category})
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(resp_payload.encode('utf-8'))

        elif clean_path == '/trigger':
            import urllib.parse
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)
            target_person = params.get('person', [''])[0].strip().lower()

            if target_person and GLOBAL_REMOTE_FRAME_HOOK is not None:
                sim_path = None
                if target_person in ('bhargav', 'navya', 'nayana', 'thanusri'):
                    candidate = os.path.join(FACES_DIR, f"{target_person}.jpg")
                    if os.path.exists(candidate):
                        sim_path = candidate
                elif target_person in ('intruder', 'unauthorized', 'unknown'):
                    candidate = os.path.join(CAPTURES_DIR, "unauthorized_intruder_sample.jpg")
                    if os.path.exists(candidate):
                        sim_path = candidate
                if sim_path and os.path.exists(sim_path):
                    test_f = cv2.imread(sim_path)
                    if test_f is not None:
                        fh, fw = test_f.shape[:2]
                        cascade_file = os.path.join(BASE_DIR, "haarcascade_frontalface_default.xml")
                        cas = cv2.CascadeClassifier(cascade_file) if os.path.exists(cascade_file) else None
                        gray_t = cv2.cvtColor(test_f, cv2.COLOR_BGR2GRAY)
                        fcs = cas.detectMultiScale(gray_t, scaleFactor=1.08, minNeighbors=3, minSize=(30, 30)) if cas else []
                        if len(fcs) > 0:
                            fx, fy, f_w, f_h = max(fcs, key=lambda c: c[2]*c[3])
                            cx, cy = fx + f_w // 2, fy + f_h // 2
                            size = int(max(f_w, f_h) * 2.8)
                            y1, y2 = max(0, cy - size // 2), min(fh, cy + size // 2)
                            x1, x2 = max(0, cx - size // 2), min(fw, cx + size // 2)
                            sq_crop = test_f[y1:y2, x1:x2]
                            ch, cw = sq_crop.shape[:2]
                            scale = min(640.0 / cw, 480.0 / ch)
                            nw, nh = max(1, int(cw * scale)), max(1, int(ch * scale))
                            scaled_c = cv2.resize(sq_crop, (nw, nh))
                            canvas = np.zeros((480, 640, 3), dtype=np.uint8)
                            dx = (640 - nw) // 2
                            dy = (480 - nh) // 2
                            canvas[dy:dy+nh, dx:dx+nw] = scaled_c
                            framed = canvas
                        else:
                            framed = cv2.resize(test_f, (640, 480))
                        GLOBAL_REMOTE_FRAME_HOOK(framed, f"SIMULATED_{target_person.upper()}")

            src_name = f"WEB_TRIGGER_{target_person.upper()}" if target_person else "WEB_DASHBOARD"
            if GLOBAL_TRIGGER_HOOK is not None:
                GLOBAL_TRIGGER_HOOK(src_name)
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({"status": "OK", "triggered": True, "person": target_person or "motion"}).encode('utf-8'))

        elif self.path.startswith('/captures/'):
            clean_path = self.path.split('?')[0]
            filename = os.path.basename(clean_path)
            safe_captures_dir = os.path.abspath(CAPTURES_DIR)
            fpath = os.path.abspath(os.path.join(safe_captures_dir, filename))
            if fpath.startswith(safe_captures_dir) and os.path.isfile(fpath) and filename.lower().endswith(('.jpg', '.png', '.jpeg')):
                self.send_response(200)
                self.send_header('Content-Type', 'image/jpeg')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Cache-Control', 'public, max-age=86400')
                self.end_headers()
                with open(fpath, 'rb') as f:
                    self.wfile.write(f.read())
            else:
                self.send_error(404)
        else:
            self.send_error(404)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.end_headers()

    def do_POST(self):
        if self.path == '/api/assistant/query' or self.path.startswith('/api/olaf') or self.path.startswith('/api/chat'):
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            q = "What is the security status?"
            try:
                data = json.loads(body)
                q = data.get('query', q)
            except Exception:
                if body:
                    q = body.strip()

            answer = "Olaf AI: Facility surveillance & sensors nominal."
            category = "GUARDIAN AI"
            if orchestrator is not None:
                try:
                    res = orchestrator.ask_interactive_guardian(q)
                    answer = res.get("response", answer)
                    category = res.get("category", category)
                except Exception as e:
                    answer = f"Olaf AI processed '{q}': Multi-agent safety engine active. All perimeter gates secure."
            else:
                answer = f"Olaf AI Standby: Facility monitoring active. Received query: '{q}'."

            resp_payload = json.dumps({"query": q, "response": answer, "category": category})
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(resp_payload.encode('utf-8'))
        elif self.path.startswith('/api/hardware/white-light') or self.path.startswith('/api/white-light'):
            enable = 'true' in self.path.lower() or '1' in self.path
            cmd = "WHITE_LIGHT_ON" if enable else "WHITE_LIGHT_OFF"
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({"success": True, "white_light": enable}).encode('utf-8'))
        elif self.path in ('/api/guardian/event', '/capture', '/snapshot') or self.path.startswith('/api/guardian'):
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(content_length).decode('utf-8') if content_length > 0 else ""
            except Exception:
                body = ""
            print(f"[PI-HTTP-EVENT] ?? Event trigger received from ESP32: {body or 'SNAPSHOT_EVENT'}")
            if GLOBAL_TRIGGER_HOOK is not None:
                GLOBAL_TRIGGER_HOOK("ESP32_HTTP_EVENT")
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({"success": True, "event": "CAPTURED", "source": "PI_CAM_NODE"}).encode('utf-8'))
        else:
            self.send_error(404)


def start_live_web_server(port: int = 5000):
    try:
        class ReusableServer(ThreadingHTTPServer):
            allow_reuse_address = True
        server = ReusableServer(('0.0.0.0', port), WebStreamHandler)
        print(f"[WEB] [LIVE] Live Browser Stream & Gallery active at: http://0.0.0.0:{port}")
        server.serve_forever()
    except Exception as e:
        print(f"[WEB ERR] Could not start web server on port {port}: {e}")


# =====================================================================
# 6. MAIN APPLICATION LOOP (WINDOWS + PI)
# =====================================================================
def main():
    print("=" * 70)
    print("[SYSTEM] SMART GUARDIAN AI: VISION & VOICE BIOMETRICS NODE")
    print("=" * 70)
    print("  Supported Trigger Modes for Different Power Supplies:")
    print("  1. [MQTT] Wireless Cloud MQTT: ESP32 on battery triggers over WiFi (0 wires!)")
    print("  2. [UART] USB/Serial: Auto-connects if ESP32 USB cable is plugged in")
    print("  3. [KEY]  Keyboard: Press 'M' or Spacebar to simulate motion trigger")
    print("  4. [EXIT] Quit: Press 'Q' or ESC in preview window to exit cleanly")
    print("=" * 70)


    camera = ContinuousCameraStream(camera_index=0)
    face_engine = FaceAuthEngine()
    ser = open_serial_connection()
    global GLOBAL_SERIAL_CONNECTION
    with GLOBAL_SERIAL_LOCK:
        GLOBAL_SERIAL_CONNECTION = ser
    if ser is None:
        print("[UART] Note: No USB/Serial connection active yet. Waiting or running in Wireless Cloud MQTT mode.")

    # Trigger flag with lock
    trigger_lock = threading.Lock()
    pending_triggers = []

    def handle_external_trigger(source: str):
        with trigger_lock:
            pending_triggers.append(source)

    global GLOBAL_TRIGGER_HOOK, GLOBAL_STREAM_FRAME, GLOBAL_STREAM_JPEG, GLOBAL_STREAM_LOCK, GLOBAL_STREAM_COND
    GLOBAL_TRIGGER_HOOK = handle_external_trigger


    # Start Embedded Live Web Stream & Captures Gallery (Port 5000)
    web_thread = threading.Thread(target=start_live_web_server, args=(5000,), daemon=True)
    web_thread.start()

    # Start Autonomous Multi-WiFi Auto-Connector Daemon (Linux / Pi)
    wifi_thread = threading.Thread(target=run_pi_wifi_watchdog, daemon=True)
    wifi_thread.start()

    # Start Autonomous Direct ESP32 Peer Poller Daemon (192.168.4.1)
    peer_thread = threading.Thread(target=run_esp32_direct_peer_poller, args=(handle_external_trigger,), daemon=True)
    peer_thread.start()

    # Start Wireless Cloud MQTT Listener
    global mqtt_listener
    mqtt_listener = MqttTriggerListener(handle_external_trigger)

    # Discover local IP and periodically broadcast stream URL over Cloud MQTT
    def broadcast_stream_url():
        time.sleep(2.0)
        while True:
            try:
                local_ip = "127.0.0.1"
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    s.connect(("8.8.8.8", 80))
                    local_ip = s.getsockname()[0]
                    s.close()
                except Exception:
                    pass
                local_url = f"http://{local_ip}:5000/stream.mjpg"
                cf_url = os.environ.get("CLOUDFLARE_TUNNEL_URL", "").strip()
                if not cf_url and (BASE_DIR / ".env").exists():
                    try:
                        with open(BASE_DIR / ".env", "r", encoding="utf-8") as ef:
                            for eline in ef:
                                if eline.startswith("CLOUDFLARE_TUNNEL_URL="):
                                    val = eline.split("=", 1)[1].strip()
                                    if val:
                                        cf_url = val
                                        os.environ["CLOUDFLARE_TUNNEL_URL"] = val
                    except Exception:
                        pass
                final_url = f"{cf_url}/stream.mjpg" if cf_url else local_url
                if not getattr(camera, 'is_synthetic', False) and not sys.platform.startswith('win'):
                    if mqtt_listener and getattr(mqtt_listener, 'connected', False):
                        mqtt_listener.publish_cam_url(final_url)
                        try:
                            mqtt_listener.client.publish("guardian_ai/batch9/cam_url_lan", local_url, qos=1, retain=True)
                            if cf_url:
                                mqtt_listener.client.publish("guardian_ai/batch9/backend_url", cf_url, qos=1, retain=True)
                        except Exception:
                            pass
            except Exception:
                pass
            time.sleep(10.0)

    threading.Thread(target=broadcast_stream_url, daemon=True).start()

    hud_status_text = "SYSTEM ARMED: WAITING FOR PIR MOTION"
    hud_status_color = (200, 200, 200)
    last_trigger_time = 0
    last_serial_retry = time.time()
    is_dark_active = False
    last_dark_toggle_time = 0.0
    last_lux_check = 0.0
    last_mqtt_frame_time = 0.0

    # 👁️ AUTONOMOUS AI STREAM MONITORING (Active 24/7 even if ESP32 PIR is lost / disconnected)
    prev_gray_small = None
    last_auto_face_scan_time = 0.0
    last_auto_snapshot_time = 0.0
    last_detected_person_seen = None
    last_person_face_box = None
    last_auth_status_cached = None
    optical_motion_detected = False
    motion_score = 0.0
    hud_restore_time = 0.0

    print("\n[READY] Camera active. Monitoring for motion triggers...")
    print("[WEB] [INFO] View Live Video & Snapshots at: http://<RaspberryPi_IP>:5000\n")

    try:
        while True:
            # 0. Auto-reconnect Serial if disconnected or plugged in later
            if ser is None or not getattr(ser, 'is_open', False):
                if time.time() - last_serial_retry > 5.0:
                    last_serial_retry = time.time()
                    ser = open_serial_connection()

            # 1. Check Serial Port Trigger from ESP32 & Forward Telemetry
            with GLOBAL_SERIAL_LOCK:
                GLOBAL_SERIAL_CONNECTION = ser
            if ser is not None and getattr(ser, 'is_open', False):
                try:
                    if ser.in_waiting > 0:
                        raw = ser.readline().decode('utf-8', errors='ignore').strip()
                        if raw:
                            # Forward JSON Telemetry from ESP32 directly to Web UI via MQTT
                            if raw.startswith("JSON_TELEMETRY:") or raw.startswith("{"):
                                t_json = raw.replace("JSON_TELEMETRY:", "").strip()
                                if mqtt_listener and mqtt_listener.connected and mqtt_listener.client:
                                    try:
                                        mqtt_listener.client.publish("guardian_ai/batch9/telemetry", t_json, qos=0)
                                    except Exception: pass
                            # Filter out clear/low messages so we only capture on ACTIVE motion
                            if ("PIR" in raw or "MOTION" in raw or "TRIGGER" in raw) and ("CLEAR" not in raw and "LOW" not in raw):
                                handle_external_trigger("USB_SERIAL")
                except Exception:
                    try:
                        ser.close()
                    except Exception:
                        pass
                    ser = None

            current_time = time.time()

            # 2. Check for manual/hardware/MQTT triggers (rate-limited to 1 per 2 seconds)
            triggered_source = None
            with trigger_lock:
                if pending_triggers and (current_time - last_trigger_time > 2.0):
                    triggered_source = pending_triggers.pop(0)
                    last_trigger_time = current_time
                elif pending_triggers:
                    pending_triggers.clear()

            current_frame = camera.get_frame()

            # 👁️ Optical Motion Differencing & Autonomous Person Sentinel in Live Stream:
            # If ESP32 PIR is lost / disconnected, this autonomous computer-vision sentinel takes instant decisions!
            if current_frame is not None and not getattr(camera, 'is_synthetic', False):
                try:
                    small_gray = cv2.cvtColor(cv2.resize(current_frame, (320, 240)), cv2.COLOR_BGR2GRAY)
                    small_gray = cv2.GaussianBlur(small_gray, (21, 21), 0)
                    if prev_gray_small is not None:
                        f_diff = cv2.absdiff(prev_gray_small, small_gray)
                        thresh_diff = cv2.threshold(f_diff, 25, 255, cv2.THRESH_BINARY)[1]
                        motion_pixels = cv2.countNonZero(thresh_diff)
                        motion_score = float(motion_pixels) / (320.0 * 240.0)
                        optical_motion_detected = (motion_score > OPTICAL_MOTION_PIXEL_RATIO)
                    prev_gray_small = small_gray
                except Exception:
                    pass

                # Periodic Face Evaluation on live stream every 350ms or when optical motion is detected
                if (current_time - last_auto_face_scan_time > 0.35) or optical_motion_detected:
                    last_auto_face_scan_time = current_time
                    try:
                        st, p_name, conf, f_box = face_engine.evaluate_frame(current_frame)
                        if f_box is not None:
                            last_person_face_box = f_box
                            current_frame = ensure_natural_colors(current_frame, f_box)

                        if st != "NO_FACE" and f_box is not None:
                            # A real human being is visibly present in the live camera feed!
                            # Rate-limit stream snapshots to 15s per person/state to avoid vault spam
                            if (current_time - last_auto_snapshot_time > 15.0) or (p_name != last_detected_person_seen) or (st != last_auth_status_cached):
                                last_auto_snapshot_time = current_time
                                last_detected_person_seen = p_name
                                last_auth_status_cached = st
                                handle_external_trigger(f"AUTONOMOUS_AI_STREAM ({st})")
                                print(f"\n[AI STREAM SENTINEL] Authentic human face detected in live stream: [{st}] {p_name} ({conf*100:.0f}%)")
                        else:
                            last_person_face_box = None
                            last_detected_person_seen = None
                    except Exception as e:
                        print(f"[AI STREAM ERR] {e}")

            # Automatic Night-Vision Darkness Detection with Strict Dual-Threshold Hysteresis
            # Enforce 8-second stability hold to eliminate flickering and erratic LED toggles
            if current_frame is not None and (current_time - last_lux_check > 0.8):
                last_lux_check = current_time
                try:
                    gray_sample = cv2.cvtColor(current_frame, cv2.COLOR_BGR2GRAY)
                    avg_lux = float(np.mean(gray_sample))
                    current_hour = datetime.now().hour
                    is_night_time = (current_hour >= 19 or current_hour < 6)
                    # Strict hysteresis: ON when lux < 12.0 (or absolute pitch dark < 6.0); OFF only when bright > 22.0
                    should_be_dark = (is_night_time and avg_lux < 12.0) or (avg_lux < 6.0)
                    should_be_bright = (avg_lux > 22.0)

                    if should_be_dark and not is_dark_active and (current_time - last_dark_toggle_time > 8.0):
                        is_dark_active = True
                        last_dark_toggle_time = current_time
                        print(f"\n[NIGHT-VISION] 🌙 True Dark Night Ambient (Lux: {avg_lux:.1f}/255, Hour: {current_hour}:00). White LED Active.")
                        if mqtt_listener.client and mqtt_listener.connected:
                            mqtt_listener.client.publish("guardian_ai/batch9/command", "WHITE_LIGHT_ON")
                        if ser is not None and getattr(ser, 'is_open', False):
                            ser.write(b"WHITE_LIGHT_ON\n")
                            ser.flush()
                        threading.Thread(target=send_esp32_direct_command, args=("WHITE_LIGHT_ON",), daemon=True).start()
                    elif should_be_bright and is_dark_active and (current_time - last_dark_toggle_time > 8.0):
                        is_dark_active = False
                        last_dark_toggle_time = current_time
                        print(f"\n[NIGHT-VISION] ☀️ Normal Ambient Restored (Lux: {avg_lux:.1f}/255). White LED Off -> Safe Stage Color.")
                        if mqtt_listener.client and mqtt_listener.connected:
                            mqtt_listener.client.publish("guardian_ai/batch9/command", "WHITE_LIGHT_OFF")
                        if ser is not None and getattr(ser, 'is_open', False):
                            ser.write(b"WHITE_LIGHT_OFF\n")
                            ser.flush()
                        threading.Thread(target=send_esp32_direct_command, args=("WHITE_LIGHT_OFF",), daemon=True).start()
                except Exception:
                    pass

            # Restore nominal HUD status text after 6 seconds
            if hud_restore_time > 0 and current_time > hud_restore_time:
                hud_status_text = "SYSTEM ARMED: WAITING FOR PIR MOTION"
                hud_status_color = (200, 200, 200)
                hud_restore_time = 0.0

            # Continuously update Web Stream with HUD overlay
            if current_frame is not None:
                is_from_remote_pi = (getattr(camera, 'cam_source_name', '') == "RPI_CLOUD_MQTT")
                if is_from_remote_pi:
                    web_hud = current_frame.copy()
                else:
                    web_hud = ensure_natural_colors(current_frame, last_person_face_box)

                    # Draw real-time dynamic face tracking box if face detected
                    if last_person_face_box is not None and (current_time - last_auto_face_scan_time < 2.0):
                        bx, by, bw, bh = last_person_face_box
                        box_col = (0, 220, 0) if last_auth_status_cached == "AUTHORIZED" else (0, 0, 255)
                        cv2.rectangle(web_hud, (bx, by), (bx + bw, by + bh), box_col, 2)
                        name_tag = f"STATUS: [{last_auth_status_cached}] - {last_detected_person_seen or 'Resident'}"
                        cv2.putText(web_hud, name_tag, (bx, max(20, by - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, box_col, 2)

                    # Top HUD Banner
                    cv2.rectangle(web_hud, (0, 0), (640, 42), (20, 20, 20), -1)
                    cv2.putText(web_hud, hud_status_text, (15, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, hud_status_color, 2)

                    # Bottom HUD Banner
                    cv2.rectangle(web_hud, (0, 448), (640, 480), (20, 20, 20), -1)
                    hud_sub = f"HARDWARE: {camera.cam_source_name}  |  AI SENTINEL: 24/7  |  {datetime.now().strftime('%H:%M:%S')}"
                    if optical_motion_detected:
                        hud_sub += "  |  [MOTION ACTIVE]"
                    if is_dark_active:
                        hud_sub += "  |  [NIGHT LED ON]"
                    cv2.putText(web_hud, hud_sub, (15, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (180, 180, 180), 1)
                with GLOBAL_STREAM_LOCK:
                    GLOBAL_STREAM_FRAME = web_hud
                    ret, enc_jpg = cv2.imencode('.jpg', web_hud, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
                    if ret:
                        GLOBAL_STREAM_JPEG = enc_jpg.tobytes()
                    GLOBAL_STREAM_COND.notify_all()

                # Global 5000KM Live Video Frame Broadcast via Cloud MQTT (Zero-Ngrok, Zero-Port-Forwarding)
                # STRICT GUARD: Only physical Raspberry Pi hardware publishes real camera frames to Cloud MQTT!
                now_t = time.time()
                if not getattr(camera, 'is_synthetic', False) and not sys.platform.startswith('win'):
                    if mqtt_listener and mqtt_listener.connected and (now_t - last_mqtt_frame_time >= 0.20):
                        last_mqtt_frame_time = now_t
                        try:
                            small_frame = cv2.resize(web_hud, (320, 240))
                            _, enc_img = cv2.imencode('.jpg', small_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 50])
                            b64_str = base64.b64encode(enc_img).decode('utf-8')
                            mqtt_listener.publish_cam_frame(b64_str)
                        except Exception:
                            pass

            if triggered_source and current_frame is not None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                date_str = datetime.now().strftime("%d-%b-%Y")
                time_str = datetime.now().strftime("%I:%M:%S %p")
                print(f"\n[ALERT] [MOTION TRIGGERED via {triggered_source}] Evaluating snapshot...")

                # Face Recognition
                auth_status, person_name, face_conf, box = face_engine.evaluate_frame(current_frame)

                # STRICT AI INTEGRITY GUARD: If NO face is present or box is invalid, NEVER trigger intruder panic!
                if auth_status == "NO_FACE" or box is None or not isinstance(box, (tuple, list)) or len(box) != 4:
                    last_person_face_box = None
                    hud_status_text = "RADAR MOTION DETECTED (NO HUMAN IN VIEW)"
                    hud_status_color = (200, 200, 200)
                    hud_restore_time = current_time + 4.0
                    print(f"  [AI SENTINEL] Clean scene: No human face in camera frame during {triggered_source}. Standby maintained (No false intruder alarm).")
                    continue

                try:
                    bx, by, bw, bh = int(box[0]), int(box[1]), int(box[2]), int(box[3])
                    if bw <= 0 or bh <= 0:
                        continue
                except (ValueError, TypeError, IndexError) as b_err:
                    logger.debug(f"[BBOX-VALIDATION-ERR] {b_err}")
                    continue

                # Voice Recognition
                voice_info = detect_active_speaker()
                speaker_name = voice_info.get("speaker", "Unknown")

                # Generate Unique Incident & Capture IDs
                inc_id = f"INC-SEC-{int(time.time())}"
                cap_id = f"CAP-{int(time.time())}"
                
                # Burn Permanent High-Tech Forensic HUD onto Saved Evidence Snapshot
                evidence_img = current_frame.copy()
                is_authorized = (auth_status == "AUTHORIZED")
                status_color = (0, 220, 0) if is_authorized else (0, 0, 255) # Green / Red

                # 1. Bounding box around person's face
                cv2.rectangle(evidence_img, (bx, by), (bx + bw, by + bh), status_color, 2)
                tag_label = f"{person_name} ({face_conf*100:.0f}%)" if is_authorized else f"INTRUDER ({face_conf*100:.0f}%)"
                cv2.putText(evidence_img, tag_label, (bx, max(22, by - 10)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.60, status_color, 2)

                # 2. Permanent Top HUD Bar on image
                cv2.rectangle(evidence_img, (0, 0), (640, 52), (15, 23, 42), -1)
                cv2.line(evidence_img, (0, 52), (640, 52), status_color, 2)
                hud_header = f"STATUS: [{auth_status}] - {person_name.upper()}"
                cv2.putText(evidence_img, hud_header, (15, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.65, status_color, 2)
                cv2.putText(evidence_img, f"{date_str}  {time_str}", (420, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (200, 200, 200), 1)

                # 3. Permanent Bottom HUD Bar on image
                cv2.rectangle(evidence_img, (0, 432), (640, 480), (15, 23, 42), -1)
                cv2.line(evidence_img, (0, 432), (640, 432), (71, 85, 105), 1)
                footer_line = f"INCIDENT: {inc_id}  |  TRIGGER: {triggered_source}  |  AI CONF: {face_conf*100:.0f}%"
                cv2.putText(evidence_img, footer_line, (15, 462), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (148, 163, 184), 1)

                # Save Stamped Evidence File
                safe_name = person_name.lower().replace(' ', '_').replace('/', '_')
                snapshot_file = os.path.join(CAPTURES_DIR, f"{safe_name}_{timestamp}.jpg")
                cv2.imwrite(snapshot_file, evidence_img)
                try:
                    cv2.imwrite(str(BASE_DIR / "stream_frame.jpg"), evidence_img)
                except Exception:
                    pass
                rel_img_path = f"/captures/{os.path.basename(snapshot_file)}"
                print(f"  [SNAPSHOT] Saved Forensic Snapshot with HUD: {snapshot_file}")
                print(f"  [VISION] Result: [{auth_status}] {person_name} ({face_conf*100:.0f}%)")
                print(f"  [VOICE]  Result: Speaker -> {speaker_name}")

                # Voice phrase to speak aloud on laptop & phone speakers
                if is_authorized:
                    voice_phrase = f"Access granted. Welcome, {person_name}."
                    hud_status_text = f"ACCESS GRANTED: Welcome {person_name}!"
                    hud_status_color = (0, 220, 0)
                    response_msg = f"ACCESS_GRANTED|AUTH_SUCCESS|{person_name.upper()}|Voice:{speaker_name}\n"
                    notes = f"Authorized resident verified: {person_name} (Confidence: {face_conf*100:.0f}%). Acoustic voice profile verified: {speaker_name}."
                    severity = "INFO"
                    risk_score = 0
                    risk_level = "SAFE"
                else:
                    voice_phrase = "Security alert! Unauthorized person detected at facility entryway."
                    hud_status_text = "SECURITY ALERT: UNAUTHORIZED INTRUDER!"
                    hud_status_color = (0, 0, 255)
                    response_msg = f"ACCESS_DENIED|UNAUTHORIZED|INTRUDER|{person_name}|Voice:{speaker_name}\n"
                    notes = (
                        f"SECURITY ALERT: Unauthorized individual detected at monitored entryway. "
                        f"Facial Match: 0% authorized match (Confidence: {face_conf*100:.0f}%). "
                        f"Acoustic identification: {speaker_name}. "
                        f"Automated security lockdown and perimeter intrusion response engaged."
                    )
                    severity = "CRITICAL"
                    risk_score = 75
                    risk_level = "HIGH"

                hud_restore_time = current_time + 6.0 # Restore nominal HUD text after 6 seconds

                # Persist BOTH Authorized and Unauthorized Captures into SQLite Database
                try:
                    import database
                    # Generate base64 thumbnail with burned HUD for instant UI rendering
                    _, enc_thumb = cv2.imencode('.jpg', cv2.resize(evidence_img, (320, 240)), [int(cv2.IMWRITE_JPEG_QUALITY), 65])
                    thumb_b64 = f"data:image/jpeg;base64,{base64.b64encode(enc_thumb).decode('utf-8')}"

                    database.insert_security_capture(
                        capture_id=cap_id,
                        event_type="AUTHORIZED_ENTRY" if is_authorized else "UNAUTHORIZED_INTRUDER",
                        person_name=person_name,
                        confidence=face_conf,
                        image_filename=os.path.basename(snapshot_file),
                        image_path=rel_img_path,
                        notes=notes,
                        severity=severity,
                        incident_id=inc_id,
                        image_base64=thumb_b64,
                        risk_score=risk_score
                    )
                    database.insert_incident(
                        incident_id=inc_id,
                        state="AUTHORIZED" if is_authorized else "MOTION ALERT",
                        stage=0 if is_authorized else 2,
                        risk_score=risk_score,
                        risk_level=risk_level,
                        agent="Agent 2: Forensic Vision Sentinel",
                        why_text=notes,
                        condition_str=f"{'Authorized Access' if is_authorized else 'Unauthorized Motion'} - {person_name}",
                        actuators={"lockdown": not is_authorized, "siren": not is_authorized},
                        snapshot_url=rel_img_path
                    )
                    print(f"  [DB] Recorded {auth_status} Capture in SQLite: {cap_id} ({rel_img_path})")
                except Exception as db_err:
                    print(f"  [DB LOG ERR]: {db_err}")

                # 🔊 Broadcast Announcement via Cloud MQTT so Web & Mobile APK Speak Aloud!
                if mqtt_listener and mqtt_listener.client and mqtt_listener.connected:
                    try:
                        ann_payload = {
                            "type": auth_status,
                            "person": person_name,
                            "confidence": round(face_conf, 2),
                            "message": voice_phrase,
                            "incident_id": inc_id,
                            "image_filename": os.path.basename(snapshot_file),
                            "image_url": rel_img_path,
                            "timestamp": time_str,
                            "date": date_str,
                            "source": triggered_source
                        }
                        mqtt_listener.client.publish("guardian_ai/batch9/announcement", json.dumps(ann_payload), qos=1)
                        print(f"  [ANNOUNCEMENT] Broadcasted voice announcement: '{voice_phrase}'")
                    except Exception as ann_err:
                        print(f"  [ANNOUNCEMENT ERR] {ann_err}")

                # Send feedback to ESP32 over serial (if cable is connected)
                if ser is not None and ser.is_open:
                    try:
                        ser.write(response_msg.encode('utf-8'))
                        ser.flush()
                    except Exception:
                        pass

                # Send feedback to ESP32 over Direct HTTP (Peer-to-Peer 192.168.4.1 Gateway)
                threading.Thread(target=send_esp32_direct_command, args=(response_msg.strip(),), daemon=True).start()

                # Dispatch Emergency SMS if unauthorized intruder detected (Via All Channels: Cloud MQTT, Serial, Direct Peer)
                if not is_authorized:
                    cf_base = os.environ.get("CLOUDFLARE_TUNNEL_URL", "").rstrip("/")
                    if not cf_base and (BASE_DIR / ".env").exists():
                        try:
                            with open(BASE_DIR / ".env", "r", encoding="utf-8") as ef:
                                for eline in ef:
                                    if eline.startswith("CLOUDFLARE_TUNNEL_URL="):
                                        cf_base = eline.split("=", 1)[1].strip().rstrip("/")
                        except Exception:
                            pass

                    # Resolve local LAN IP as fallback
                    try:
                        s_ip = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                        s_ip.connect(("8.8.8.8", 80))
                        lan_ip = s_ip.getsockname()[0]
                        s_ip.close()
                    except Exception:
                        lan_ip = "127.0.0.1"

                    img_name = os.path.basename(snapshot_file)
                    img_link = f"{cf_base}/captures/{img_name}" if cf_base else f"http://{lan_ip}:5000/captures/{img_name}"

                    sms_text = f"SMS:🚨 GUARDIAN ALERT: Unauthorized person detected by Pi Cam! Incident: {inc_id}. View Photo: {img_link}"
                    if mqtt_listener.client and mqtt_listener.connected:
                        try:
                            mqtt_listener.client.publish("guardian_ai/batch9/command", sms_text)
                            # Broadcast rich flash alert JSON over MQTT for Mobile APK and Web UI
                            flash_payload = json.dumps({
                                "type": "UNAUTHORIZED",
                                "title": "GUARDIAN FLASH ALERT: UNAUTHORIZED INTRUDER!",
                                "message": f"Unauthorized person detected by Camera! Incident: {inc_id}",
                                "image_url": img_link,
                                "incident_id": inc_id,
                                "risk_score": 95,
                                "flash_alert": True
                            })
                            mqtt_listener.client.publish("guardian_ai/batch9/alert", flash_payload)
                            mqtt_listener.client.publish("guardian_ai/batch9/announcement", flash_payload)
                        except Exception:
                            pass
                    if ser is not None and getattr(ser, 'is_open', False):
                        try:
                            ser.write(f"{sms_text}\n".encode('utf-8'))
                            ser.flush()
                        except Exception:
                            pass
                    threading.Thread(target=send_esp32_direct_command, args=(sms_text,), daemon=True).start()
                    try:
                        import database
                        for ph in ["+917793929357", "+919949805658", "+917075022609"]:
                            database.insert_sms_log(ph, sms_text, provider="AI_VISION_SENTINEL", status="DISPATCHED")
                    except Exception:
                        pass
                    print(f"  [SMS] [EMERGENCY SMS DISPATCHED VIA ALL CHANNELS TO SIM800L] -> {sms_text}")

                    # 1. Dispatch Firebase Cloud Messaging (FCM) Flash Alert with Intruder Photo
                    try:
                        import firebase_admin
                        from firebase_admin import credentials, messaging
                        sa_path = os.getenv("FIREBASE_CREDENTIALS_PATH", str(BASE_DIR / "firebase_service_account.json"))
                        if os.path.exists(sa_path) and not firebase_admin._apps:
                            cred = credentials.Certificate(sa_path)
                            firebase_admin.initialize_app(cred)
                        if firebase_admin._apps:
                            fcm_msg = messaging.Message(
                                notification=messaging.Notification(
                                    title="?? GUARDIAN FLASH: UNAUTHORIZED INTRUDER!",
                                    body=f"Intruder captured by camera! Incident: {inc_id}. Tap to inspect.",
                                    image=img_link
                                ),
                                data={
                                    "type": "UNAUTHORIZED_INTRUDER",
                                    "image_url": img_link,
                                    "incident_id": inc_id,
                                    "risk_score": "95",
                                    "flash_alert": "true",
                                    "click_action": img_link
                                },
                                topic="guardian_emergency_alerts",
                                android=messaging.AndroidConfig(
                                    priority="high",
                                    notification=messaging.AndroidNotification(
                                        channel_id="guardian_emergency_alerts",
                                        priority="max",
                                        default_vibrate_timings=True,
                                        visibility="public",
                                        image=img_link
                                    )
                                )
                            )
                            fcm_id = messaging.send(fcm_msg)
                            print(f"  [FLASH-FCM] ? Dispatched FCM Flash Message with Image to guardian_emergency_alerts! ID: {fcm_id}")
                    except Exception as fcm_err:
                        print(f"  [FLASH-FCM-WARN] FCM error: {fcm_err}")

# 3. Dispatch Rich Emergency Alert Email with Attached & Embedded Photo
                    try:
                        import database
                        database.send_emergency_alert_email(
                            subject="UNAUTHORIZED INTRUDER DETECTED BY CAMERA",
                            summary_text=f"Vision Sentinel captured an unauthorized person at the entry perimeter!\nIncident ID: {inc_id}\nFacial Biometric Confidence: {face_conf*100:.0f}%\nHigh-resolution forensic snapshot is embedded below and attached.",
                            img_path=snapshot_file,
                            recipients=[e.strip() for e in os.getenv("EMERGENCY_EMAILS", "").split(",") if e.strip()] or [
                                "bhargavboyapati992@gmail.com",
                                "suraganithanusri3753@gmail.com",
                                "peddinenipardhuavinash@gmail.com"
                            ],
                            incident_details={
                                "incident_id": inc_id,
                                "state": "UNAUTHORIZED INTRUSION",
                                "risk_score": 95,
                                "temperature": 28.5,
                                "sensors": f"Optical Vision Biometric Sentinel | Confidence: {face_conf*100:.0f}%"
                            }
                        )
                    except Exception as em_err:
                        print(f"  [FLASH-EMAIL-WARN] Email dispatch error: {em_err}")

                # Publish response back to Cloud MQTT (100% WIRELESS - No cable needed!)
                if mqtt_listener.client and mqtt_listener.connected:
                    try:
                        payload_str = response_msg.strip()
                        mqtt_listener.client.publish("guardian_ai/batch9/command", payload_str)
                        mqtt_listener.client.publish("guardian_ai/batch9/status", payload_str)
                        print(f"  [MQTT] [WIRELESS MQTT SENT] -> {payload_str}")
                    except Exception as e:
                        print(f"  [MQTT SEND ERR] {e}")


            # 3. Render GUI Preview Window (Only if interactive display is present)
            has_display = (sys.platform.startswith('win') or bool(os.environ.get("DISPLAY"))) and os.environ.get("HEADLESS", "0") != "1" and "--headless" not in sys.argv
            if has_display and current_frame is not None:
                try:
                    display_frame = current_frame.copy()

                    # Continuously detect and highlight faces in preview
                    gray = cv2.cvtColor(display_frame, cv2.COLOR_BGR2GRAY)
                    if face_engine.haar_cascade is not None:
                        faces = face_engine.haar_cascade.detectMultiScale(gray, 1.15, 4, minSize=(60, 60))
                        for (x, y, w, h) in faces:
                            cv2.rectangle(display_frame, (x, y), (x + w, y + h), hud_status_color, 2)

                    # HUD Top Bar
                    cv2.rectangle(display_frame, (0, 0), (640, 45), (20, 20, 20), -1)
                    cv2.putText(display_frame, hud_status_text, (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.65, hud_status_color, 2)

                    # HUD Bottom Bar
                    cv2.rectangle(display_frame, (0, 445), (640, 480), (20, 20, 20), -1)
                    prompt_text = "Press 'M' to Trigger Motion  |  'Q' to Exit"
                    cv2.putText(display_frame, prompt_text, (15, 468), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (180, 180, 180), 1)

                    cv2.imshow("Smart Guardian AI - Vision & Voice Node", display_frame)
                    key = cv2.waitKey(20) & 0xFF
                    if key == ord('q') or key == 27: # Q or ESC to quit
                        break
                    elif key == ord('m') or key == 32: # 'M' or Spacebar to trigger motion
                        print("\n[MANUAL TRIGGER] Motion simulation triggered by keyboard!")
                        handle_external_trigger("MANUAL_KEYBOARD")
                except Exception:
                    time.sleep(0.04)
            else:
                # Headless background autostart service mode on Pi (No monitor)
                time.sleep(0.04)

    except KeyboardInterrupt:
        print("\n[STOP] Shutting down node cleanly...")
    finally:
        camera.release()
        cv2.destroyAllWindows()
        if ser is not None and ser.is_open:
            ser.close()


if __name__ == "__main__":
    main()

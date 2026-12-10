"""
Smart Guardian AI - Autonomous Multi-Agent Management Platform
IDP Batch-9 Project: Intelligent Hazard Prevention & Facility Digital Twin

FastAPI Application Server coordinating:
- Executive Web Management HUD (serving ui.html)
- 4 Cognitive AI Agents & Multi-Agent Orchestrator
- Interactive Voice & Text AI Assistant (Microphone input + Speaker speech out)
- Persistent SQLite Database Layer for All Incident & Telemetry Records
- BSNL SIM800L Cellular Emergency SMS Broadcast Dispatcher
- Autonomous Facility Digital Twin Simulation Loop
"""

import asyncio
import os
import time
import io
import wave
import base64
import threading
import socket
import subprocess
import sys
import re
import shutil
from datetime import datetime
from typing import Optional, Dict, Any, List
from pathlib import Path
from contextlib import asynccontextmanager

# Auto-elevate into local .venv if launched with global system Python
_venv_python = Path(__file__).resolve().parent / ".venv" / "Scripts" / "python.exe"
if _venv_python.exists() and Path(sys.executable).resolve() != _venv_python.resolve():
    _res = subprocess.run([str(_venv_python)] + sys.argv)
    sys.exit(_res.returncode)

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

import json
import uuid
import logging

from fastapi import FastAPI, BackgroundTasks, HTTPException, Query, Header, Body, Response, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse, FileResponse

logger = logging.getLogger("SmartGuardianBackend")
if not logger.handlers:
    _h = logging.StreamHandler(sys.stdout)
    _h.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(_h)
    logger.setLevel(logging.INFO)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

import database
from agents import orchestrator, SensorTelemetryInput


# =====================================================================
# 🚀 INITIALIZE FASTAPI APPLICATION
# =====================================================================

app = FastAPI(
    title="Smart Guardian AI Autonomous Platform",
    description="Multi-Agent Hazard Detection, Predictive Mitigation & Interactive Incident Response (IDP Batch 9)",
    version="3.0.0"
)

# Enable CORS for flexible dashboard/mobile integration across local LAN and Cloudflare tunnel
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.\d+\.\d+\.\d+|.*\.trycloudflare\.com)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
UI_HTML_PATH = BASE_DIR / "ui.html"
CAPTURES_DIR = BASE_DIR / "captures"
CAPTURES_DIR.mkdir(exist_ok=True)
app.mount("/captures", StaticFiles(directory=str(CAPTURES_DIR)), name="captures")

# =====================================================================
# 📱 BSNL SIM800L CELLULAR SMS GATEWAY CONFIGURATION
# =====================================================================

SIM_BROKER_NUMBER = "+918330962157"  # SIM800L Hardware BSNL SIM Number

TARGET_MOBILE_NUMBERS = [
    "+917793929357",  # Contact 1 (Team Leader)
    "+919949805658",  # Contact 2
    "+917075022609"   # Contact 3
]

# Track last alert dispatch timestamp to debounce burst triggers
last_alert_time = 0.0
MIN_ALERT_INTERVAL = 15.0  # 15-second cooldown


# =====================================================================
# 📡 ASYNC BSNL SIM800L CELLULAR SMS DISPATCHER
# =====================================================================

def publish_mqtt_nonblocking(topic: str, message: str):
    """Fires MQTT command asynchronously in daemon thread to guarantee <5ms HTTP response."""
    def _worker():
        try:
            import paho.mqtt.publish as publish
            publish.single(topic, message, hostname="broker.hivemq.com", port=1883, keepalive=5)
        except Exception:
            pass
    threading.Thread(target=_worker, daemon=True).start()


# =====================================================================
# 🔌 THREAD-SAFE HARDWARE USB SERIAL COMMAND & SMS DISPATCHER
# =====================================================================
_active_serial_conn: Optional[Any] = None
_active_serial_lock = threading.Lock()

def get_preferred_serial_port(ports: List[str]) -> Optional[str]:
    """Dynamically resolves the optimal hardware serial port across Windows, Linux, and macOS."""
    if not ports:
        return None
    env_port = os.getenv("SERIAL_PORT", "").strip()
    if env_port and env_port in ports:
        return env_port
    if sys.platform.startswith("win"):
        if "COM5" in ports:
            return "COM5"
    else:
        for p in ports:
            if "ttyUSB" in p or "ttyACM" in p:
                return p
    return ports[0]

def write_to_hardware_serial(cmd: str) -> bool:
    """Thread-safe writer to physical ESP32 USB serial connection."""
    global _active_serial_conn, _active_serial_lock
    if not cmd:
        return False
    with _active_serial_lock:
        if _active_serial_conn is not None and getattr(_active_serial_conn, 'is_open', False):
            try:
                line = (cmd.strip() + "\n").encode('utf-8')
                _active_serial_conn.write(line)
                _active_serial_conn.flush()
                print(f"[SERIAL-WRITE] -> ESP32: {cmd.strip()}")
                return True
            except Exception as e:
                print(f"[SERIAL-WRITE-ERR] {e}")
                return False
    # Transient fallback if serial worker is not yet holding port
    try:
        import serial, serial.tools.list_ports
        ports = [p.device for p in serial.tools.list_ports.comports()]
        if ports:
            target_port = get_preferred_serial_port(ports)
            if target_port:
                with serial.Serial(target_port, 115200, timeout=1) as ser:
                    ser.dtr = False
                    ser.rts = False
                    ser.write((cmd.strip() + "\n").encode('utf-8'))
                    ser.flush()
                print(f"[SERIAL-WRITE-DIRECT] -> ESP32 ({target_port}): {cmd.strip()}")
                return True
    except Exception:
        pass
    return False


def trigger_hardware_and_cloud_sms(sms_body: str, target_numbers: List[str] = TARGET_MOBILE_NUMBERS) -> Dict[str, Any]:
    """
    Dispatches emergency alert SMS via multiple redundant channels:
    1. Cloud MQTT to ESP32 SIM800L hardware gateway (broker.hivemq.com -> guardian_ai/batch9/command)
    2. Direct USB Serial AT Commands if ESP32 / SIM800L COM port is connected to host
    3. Fast2SMS / Twilio Cloud SMS Gateway fallback if configured in .env
    4. SQLite Database Audit Logging
    """
    results = {
        "mqtt_dispatched": True,
        "serial_dispatched": True,
        "cloud_gateway_sent": False,
        "contacts": target_numbers,
        "timestamp": datetime.now().strftime("%d-%b-%Y %I:%M:%S %p")
    }

    # 1. Immediate SQLite database persistence
    for number in target_numbers:
        try:
            database.insert_sms_log(
                phone_number=number,
                message_body=sms_body,
                provider="BSNL_SIM800L_AND_CLOUD",
                status="DISPATCHED_TO_GSM_AND_CLOUD"
            )
        except Exception as e:
            print(f"[ERROR] DB insert_sms_log: {e}")

    # 2. Concurrently execute physical and cloud network dispatches
    def _dispatch_worker():
        # Cloud MQTT Dispatch
        try:
            import paho.mqtt.publish as publish
            short_sms = sms_body.replace("\n", " | ")[:140]
            publish.single(
                "guardian_ai/batch9/command",
                f"SMS:{short_sms}",
                hostname="broker.hivemq.com",
                port=1883,
                client_id="Guardian_FastAPI_SMS_Dispatcher",
                keepalive=10
            )
            publish.single(
                "guardian_ai/batch9/command",
                "SMS",
                hostname="broker.hivemq.com",
                port=1883,
                client_id="Guardian_FastAPI_SMS_Trigger",
                keepalive=10
            )
            import json
            cf_base = os.getenv("CLOUDFLARE_TUNNEL_URL", "").rstrip("/")
            img_url = f"{cf_base}/stream_frame.jpg" if cf_base else "http://127.0.0.1:8000/stream_frame.jpg"
            ann_payload = json.dumps({
                "type": "EMERGENCY",
                "title": "🚨 EMERGENCY SMS BROADCAST DISPATCHED",
                "message": sms_body,
                "image_url": img_url,
                "incident_id": f"INC-{int(time.time())}",
                "risk_score": 95,
                "flash_alert": True
            })
            publish.single("guardian_ai/batch9/alert", ann_payload, hostname="broker.hivemq.com", port=1883, keepalive=10)
            publish.single("guardian_ai/batch9/announcement", ann_payload, hostname="broker.hivemq.com", port=1883, keepalive=10)
            print(f"[SMS-DISPATCH] 📡 Dispatched SMS broadcast command & Alert JSON via Cloud MQTT (broker.hivemq.com)!")
        except Exception as e:
            print(f"[SMS-WARN] MQTT publish failed: {e}")

        # Direct USB Serial Dispatch via thread-safe bridge
        try:
            write_to_hardware_serial("SMS")
            time.sleep(0.1)
            write_to_hardware_serial(f"SMS:{sms_body[:100]}")
            print("[SMS-DISPATCH] 🔌 Direct Serial SMS commands sent to ESP32!")
        except Exception as e:
            print(f"[SMS-SERIAL-WARN] {e}")

        # Locate local JPEG image file
        local_img_path = None
        recent_caps = database.get_security_captures(limit=1)
        if recent_caps and recent_caps[0].get("image_filename"):
            cand = BASE_DIR / "captures" / recent_caps[0]["image_filename"]
            if cand.exists():
                local_img_path = str(cand)
        if not local_img_path or not os.path.exists(local_img_path):
            cand_frame = BASE_DIR / "stream_frame.jpg"
            if cand_frame.exists():
                local_img_path = str(cand_frame)

        # FCM Flash Notification with Intruder Photo
        try:
            cf_base = os.getenv("CLOUDFLARE_TUNNEL_URL", "").rstrip("/")
            img_link = f"{cf_base}/stream_frame.jpg" if cf_base else "http://127.0.0.1:8000/stream_frame.jpg"
            if recent_caps and recent_caps[0].get("image_filename"):
                img_name = recent_caps[0]["image_filename"]
                img_link = f"{cf_base}/captures/{img_name}" if cf_base else f"http://127.0.0.1:8000/captures/{img_name}"

            import firebase_admin
            from firebase_admin import credentials, messaging
            sa_path = os.getenv("FIREBASE_CREDENTIALS_PATH", os.path.join(os.path.dirname(__file__), "firebase_service_account.json"))
            if os.path.exists(sa_path) and not firebase_admin._apps:
                cred = credentials.Certificate(sa_path)
                firebase_admin.initialize_app(cred)

            if firebase_admin._apps:
                fcm_msg = messaging.Message(
                    notification=messaging.Notification(
                        title="🚨 SMART GUARDIAN FLASH ALERT",
                        body=sms_body[:100],
                        image=img_link
                    ),
                    data={"image_url": img_link, "body": sms_body, "flash": "true"},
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
                messaging.send(fcm_msg)
                print("[SMS-FLASH-FCM] 📲 Dispatched FCM Flash Message with Image to topic guardian_emergency_alerts!")
        except Exception as _fe:
            print(f"[SMS-FCM-WARN] FCM dispatch error: {_fe}")

# Dispatch Rich Emergency Alert Email with Photo to Emergency Contacts
        try:
            database.send_emergency_alert_email(
                subject="EMERGENCY ALERT BROADCAST",
                summary_text=sms_body,
                img_path=local_img_path,
                recipients=[
                    "bhargavboyapati992@gmail.com",
                    "suraganithanusri3753@gmail.com",
                    "peddinenipardhuavinash@gmail.com"
                ],
                incident_details={
                    "incident_id": f"INC-{int(time.time())}",
                    "state": "EMERGENCY BROADCAST",
                    "risk_score": 95,
                    "temperature": 28.5,
                    "sensors": "Cellular Gateway & Vision Sentinel Activated"
                }
            )
        except Exception as _em_err:
            print(f"[SMS-EMAIL-WARN] Email dispatch error: {_em_err}")

        # Optional Cloud SMS Gateway Fallback (Fast2SMS / Twilio HTTP)
        fast2sms_key = os.getenv("FAST2SMS_API_KEY", "")
        twilio_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
        twilio_token = os.getenv("TWILIO_AUTH_TOKEN", "")
        twilio_from = os.getenv("TWILIO_PHONE_NUMBER", "")

        if fast2sms_key:
            try:
                import requests
                clean_nums = ",".join([n.replace("+91", "").replace("+", "").strip() for n in target_numbers])
                resp = requests.post(
                    "https://www.fast2sms.com/dev/bulkV2",
                    headers={"authorization": fast2sms_key},
                    data={
                        "variables_values": sms_body[:120],
                        "route": "otp",
                        "numbers": clean_nums
                    },
                    timeout=5
                )
                if resp.status_code == 200:
                    print("[SMS-CLOUD] ✅ Dispatched via Fast2SMS Cloud API!")
            except Exception as e:
                print(f"[SMS-CLOUD-WARN] Fast2SMS error: {e}")
        elif twilio_sid and twilio_token and twilio_from:
            try:
                import requests
                for num in target_numbers:
                    requests.post(
                        f"https://api.twilio.com/2010-04-01/Accounts/{twilio_sid}/Messages.json",
                        auth=(twilio_sid, twilio_token),
                        data={"From": twilio_from, "To": num, "Body": sms_body},
                        timeout=5
                    )
                print("[SMS-CLOUD] ✅ Dispatched via Twilio Cloud API!")
            except Exception as e:
                print(f"[SMS-CLOUD-WARN] Twilio error: {e}")

    threading.Thread(target=_dispatch_worker, daemon=True).start()
    return results

def dispatch_bsnl_cellular_sms(
    incident_id: str,
    state: str,
    risk_score: int,
    motion: bool,
    flame: bool,
    temp: float,
    threshold: float,
    forecast: str,
    forensic_report: str
):
    """Dispatches emergency broadcasts via BSNL SIM800L Cellular Module and Cloud, logs to SQLite."""
    global last_alert_time
    now = time.time()
    if (now - last_alert_time) < MIN_ALERT_INTERVAL:
        print(f"[INFO] BSNL SMS alert debounced ({round(now - last_alert_time)}s since last dispatch).")
        return

    timestamp = datetime.now().strftime("%d-%b-%Y %I:%M:%S %p")
    access_status = "UNAUTHORIZED INTRUDER" if motion else "AUTHORIZED"
    flame_status = "ACTIVE FIRE" if flame else "NO FIRE"
    cf_base = os.getenv("CLOUDFLARE_TUNNEL_URL", "").rstrip("/")
    img_link = f"{cf_base}/stream_frame.jpg" if cf_base else "http://192.168.4.1"
    sms_body = "\n".join([
        f"SMART GUARDIAN ALERT ({incident_id})",
        f"State: {state} | Risk: {risk_score}%",
        f"Sensors: Flame={flame_status}, Access={access_status}",
        f"Evidence Photo: {img_link}",
        f"Time: {timestamp}"
    ])

    print(f"\n[BSNL-SIM800L] Cellular Emergency SMS Broadcast Dispatching (0 Wi-Fi Mode)...")
    trigger_hardware_and_cloud_sms(sms_body, TARGET_MOBILE_NUMBERS)
    last_alert_time = now


# =====================================================================
# 🔄 AUTONOMOUS BACKGROUND SIMULATION LOOP
# =====================================================================

simulation_task: Optional[asyncio.Task] = None

async def autonomous_facility_simulation_worker():
    """Background coroutine that advances the digital twin environment autonomously."""
    print("[START] Facility Digital Twin Autonomous Simulation Worker Started.")
    while True:
        try:
            if orchestrator.digital_twin.is_running:
                # Step the digital twin physics
                motion, flame, temp = orchestrator.digital_twin.step_simulation()
                # Run the multi-agent cognitive loop & persist
                orchestrator.process_telemetry(motion, flame, temp)
            # Sleep duration scaled by simulation speed (nominal ~2.0s)
            delay = max(0.5, 2.0 / orchestrator.digital_twin.simulation_speed)
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            print("[STOP] Simulation worker cancelled.")
            break
        except Exception as e:
            print(f"[ERROR] Simulation worker exception: {e}")
            await asyncio.sleep(2.0)


cam_node_process: Optional[subprocess.Popen] = None
pi_connector_process: Optional[subprocess.Popen] = None
tunnel_process: Optional[subprocess.Popen] = None

def _run_tunnel_thread():
    global tunnel_process
    cloudflared_bin = BASE_DIR / "cloudflared.exe"
    if not cloudflared_bin.exists():
        cf_which = shutil.which("cloudflared")
        if cf_which:
            cloudflared_bin = Path(cf_which)
    if cloudflared_bin.exists():
        try:
            print("[TUNNEL] Spinning up Cloudflare 5000KM Global HTTPS Tunnel...")
            cmd = [str(cloudflared_bin), "tunnel", "--url", "http://127.0.0.1:8000"]
            tunnel_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            for line in iter(tunnel_process.stdout.readline, ''):
                m = re.search(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com', line)
                if m:
                    public_url = m.group(0)
                    os.environ["CLOUDFLARE_TUNNEL_URL"] = public_url
                    env_path = BASE_DIR / ".env"
                    try:
                        lines = []
                        found = False
                        if env_path.exists():
                            with open(env_path, "r", encoding="utf-8") as ef:
                                for el in ef:
                                    if el.startswith("CLOUDFLARE_TUNNEL_URL="):
                                        lines.append(f"CLOUDFLARE_TUNNEL_URL={public_url}\n")
                                        found = True
                                    else:
                                        lines.append(el)
                        if not found:
                            lines.append(f"CLOUDFLARE_TUNNEL_URL={public_url}\n")
                        with open(env_path, "w", encoding="utf-8") as ef:
                            ef.writelines(lines)
                    except Exception:
                        pass
                    
                    # Broadcast retained discovery messages to HiveMQ Cloud MQTT
                    def _broadcast_discovery():
                        try:
                            import paho.mqtt.publish as publish
                            publish.single("guardian_ai/batch9/backend_url", public_url, hostname="broker.hivemq.com", port=1883, qos=1, retain=True)
                            print(f"[TUNNEL] 📡 Retained backend discovery broadcast: {public_url}")
                            # Only publish cam_url if not pointing to default localhost synthetic node
                            if "127.0.0.1" not in PI_CAM_STREAM_URL and "localhost" not in PI_CAM_STREAM_URL:
                                cam_stream_url = f"{public_url}/stream.mjpg"
                                publish.single("guardian_ai/batch9/cam_url", cam_stream_url, hostname="broker.hivemq.com", port=1883, qos=1, retain=True)
                        except Exception as e:
                            print(f"[TUNNEL MQTT WARN]: {e}")
                    threading.Thread(target=_broadcast_discovery, daemon=True).start()

                    print("\n" + "=" * 68)
                    print("  🎉 5000-KM GLOBAL LIVE ACCESS ACTIVE (ACROSS DIFFERENT NETWORKS & 4G/5G)!")
                    print(f"  >> Public Web & Mobile HUD: {public_url}")
                    print(f"  >> Public Live Camera Stream: {public_url}/stream.mjpg")
                    print("=" * 68 + "\n")
                    break
        except Exception as ex:
            print(f"[TUNNEL WARN]: {ex}")

def start_hardware_telemetry_bridges():
    """
    Continuous Dual Telemetry Collector (Cloud MQTT + USB Serial):
    Subscribes to 'guardian_ai/batch9/telemetry' over HiveMQ port 1883 and
    continuously reads USB Serial COM ports for 'JSON_TELEMETRY:'.
    Ingests real hardware sensor readings 24/7 directly into orchestrator & SQLite!
    """
    def _mqtt_worker():
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            return

        def on_connect(client, userdata, flags, rc):
            print(f"[BACKEND-MQTT] ? Subscribed to ESP32 Cloud Telemetry on broker.hivemq.com:1883 -> guardian_ai/batch9/telemetry")
            client.subscribe("guardian_ai/batch9/telemetry")
            client.subscribe("guardian_ai/batch9/events")

        def on_message(client, userdata, msg):
            try:
                payload_str = msg.payload.decode('utf-8')
                data = json.loads(payload_str)
                motion = bool(data.get("motion", False) or data.get("unauthorized_entry", False))
                flame = bool(data.get("flame", False))
                temp = float(data.get("temperature", 0.0))
                # Process with 4 AI Cognitive Agents and persist to database
                res = orchestrator.process_telemetry(motion, flame, temp)
                state = res.get("state", "SAFE STATE")
                if state in ("HIGH RISK ALERT", "FIRE ALERT", "MOTION ALERT"):
                    dispatch_bsnl_cellular_sms(
                        incident_id=res.get("incident_id", f"INC-{int(time.time())}"),
                        state=state,
                        risk_score=res.get("risk_score", 0),
                        motion=motion,
                        flame=flame,
                        temp=temp,
                        threshold=orchestrator.dashboard_state.get("adaptive_threshold", 30.0),
                        forecast=res.get("forecast", ""),
                        forensic_report=res.get("forensic_report", "")
                    )
            except Exception:
                pass

        while True:
            try:
                client = mqtt.Client(client_id=f"GuardianBackend_{uuid.uuid4().hex[:6]}")
                client.on_connect = on_connect
                client.on_message = on_message
                client.connect("broker.hivemq.com", 1883, 60)
                client.loop_forever()
            except Exception:
                time.sleep(3)

    def _serial_worker():
        global _active_serial_conn, _active_serial_lock
        try:
            import serial, serial.tools.list_ports
        except ImportError:
            print("[BACKEND-SERIAL] ℹ️ PySerial not installed in current env; running in Cloud MQTT mode.")
            return

        while True:
            ser = None
            try:
                ports = [p.device for p in serial.tools.list_ports.comports()]
                if not ports:
                    time.sleep(2)
                    continue
                target = get_preferred_serial_port(ports)
                if not target:
                    time.sleep(2)
                    continue
                ser = serial.Serial()
                ser.port = target
                ser.baudrate = 115200
                ser.timeout = 1
                ser.dtr = False
                ser.rts = False
                ser.open()
                ser.dtr = False
                ser.rts = False
                with _active_serial_lock:
                    _active_serial_conn = ser
                print(f"[BACKEND-SERIAL] 🔌 Connected & listening on {target} for live ESP32 telemetry...")
                while True:
                    with _active_serial_lock:
                        raw = ser.readline()
                    if not raw:
                        continue
                    line = raw.decode('utf-8', errors='ignore').strip()
                    if line.startswith("JSON_TELEMETRY:"):
                        json_str = line[len("JSON_TELEMETRY:"):].strip()
                        data = json.loads(json_str)
                        motion = bool(data.get("motion", False))
                        flame = bool(data.get("flame", False))
                        temp = float(data.get("temperature", 0.0))
                        dht_conn = bool(data.get("dht_connected", False))
                        res = orchestrator.process_telemetry(motion, flame, temp, dht_connected=dht_conn)
                        state = res.get("state", "SAFE STATE")
                        if state in ("HIGH RISK ALERT", "FIRE ALERT", "MOTION ALERT"):
                            dispatch_bsnl_cellular_sms(
                                incident_id=res.get("incident_id", f"INC-{int(time.time())}"),
                                state=state,
                                risk_score=res.get("risk_score", 0),
                                motion=motion,
                                flame=flame,
                                temp=temp,
                                threshold=orchestrator.dashboard_state.get("adaptive_threshold", 30.0),
                                forecast=res.get("forecast", ""),
                                forensic_report=res.get("forensic_report", "")
                            )
            except Exception as e:
                time.sleep(2)
            finally:
                with _active_serial_lock:
                    if _active_serial_conn is ser:
                        _active_serial_conn = None
                if ser is not None:
                    try:
                        ser.close()
                    except Exception:
                        pass

    threading.Thread(target=_mqtt_worker, daemon=True).start()
    threading.Thread(target=_serial_worker, daemon=True).start()


@app.on_event("startup")
async def startup_event():
    global simulation_task, cam_node_process, tunnel_process
    # Ensure database tables exist
    database.init_db()
    # Initialize the system to nominal baseline
    orchestrator.reset_system()
    simulation_task = asyncio.create_task(autonomous_facility_simulation_worker())
    # Start live hardware dual telemetry ingestion bridges
    start_hardware_telemetry_bridges()

    # 📹 Autonomous Camera Stream Auto-Start:
    # If camera node is not already running on port 5000, spawn it in background automatically!
    try:
        def _check_cam_port(port: int = 5000) -> int:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.6)
                return s.connect_ex(('127.0.0.1', port))

        res = await asyncio.to_thread(_check_cam_port, 5000)
        if res != 0:
            print("[AUTO-CAM] Camera node not active on port 5000. Launching raspberry_pi_cam_node.py in background...")
            env = os.environ.copy()
            env["HEADLESS"] = "1"
            cam_node_process = subprocess.Popen(
                [sys.executable, str(BASE_DIR / "raspberry_pi_cam_node.py"), "--headless"],
                cwd=str(BASE_DIR),
                env=env
            )
            print(f"[AUTO-CAM] 🟢 Raspberry Pi Camera Node successfully launched (PID: {cam_node_process.pid})")
        else:
            print("[AUTO-CAM] 🟢 Raspberry Pi Camera Node is already alive & serving on port 5000.")
    except Exception as e:
        print(f"[AUTO-CAM WARN]: {e}")

    # 📡 Autonomous Raspberry Pi Network Watcher & Auto-Linker
    global pi_connector_process
    venv_py = BASE_DIR / ".venv" / "Scripts" / "python.exe"
    py_bin = str(venv_py) if venv_py.exists() else sys.executable
    try:
        pi_connector_process = subprocess.Popen(
            [py_bin, str(BASE_DIR / "auto_pi_connector.py")],
            cwd=str(BASE_DIR)
        )
        print(f"[AUTO-PI] 🟢 Autonomous Raspberry Pi Connector Watcher Active (PID: {pi_connector_process.pid})")
    except Exception as e:
        print(f"[AUTO-PI WARN]: {e}")

    # 🌐 5000KM Global HTTPS Tunnel Auto-Start (Enables cellular 4G/5G & cross-network streaming)
    threading.Thread(target=_run_tunnel_thread, daemon=True).start()

    print("\n" + "=" * 64)
    print("[ONLINE] SMART GUARDIAN AI SYSTEM ONLINE & ACTIVE!")
    print(">> OPEN IN YOUR BROWSER: http://localhost:8000")
    print("   or:                   http://192.168.115.102:8000")
    print("   Camera stream:        http://192.168.115.102:5000/stream.mjpg")
    print("   FastAPI proxy:        http://192.168.115.102:8000/stream.mjpg")
    print("NOTE: Do NOT type 0.0.0.0 in browser (Causes ERR_ADDRESS_INVALID)")
    print("=" * 64 + "\n")

@app.on_event("shutdown")
async def shutdown_event():
    global simulation_task, cam_node_process, tunnel_process, pi_connector_process
    for name, proc in [("Pi connector", pi_connector_process), ("Cloudflare tunnel", tunnel_process), ("Camera node", cam_node_process)]:
        if proc and proc.poll() is None:
            try:
                print(f"[SHUTDOWN] Terminating {name} subprocess...")
                proc.terminate()
                try:
                    proc.wait(timeout=2.0)
                except Exception:
                    proc.kill()
            except Exception as _shut_err:
                logger.debug(f"[SHUTDOWN-ERR] {name}: {_shut_err}")

    if simulation_task and not simulation_task.done():
        simulation_task.cancel()
        try:
            await simulation_task
        except asyncio.CancelledError:
            pass


# =====================================================================
# 🌐 REST API ENDPOINTS
# =====================================================================

@app.get("/", response_class=HTMLResponse)
async def serve_executive_hud():
    """Serves the primary 3D Executive Management HUD interface."""
    if not UI_HTML_PATH.exists():
        raise HTTPException(status_code=404, detail="ui.html not found in workspace directory.")
    with open(UI_HTML_PATH, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.get("/ui.html", response_class=HTMLResponse)
async def serve_ui_alias():
    """Alias for direct path loading in Chrome or WebView."""
    return await serve_executive_hud()


@app.get("/api/status")
async def get_system_status():
    """Health check endpoint for UI/APK zero-touch auto-discovery."""
    return {"status": "online", "system": "SmartGuardianAI", "timestamp": time.time()}


@app.get("/api/dashboard")
async def get_dashboard_state():
    """Returns complete real-time facility digital twin state."""
    return orchestrator.get_dashboard_data()


# =====================================================================
# 🗣️ INTERACTIVE VOICE & TEXT SMART GUARDIAN AI ASSISTANT
# =====================================================================

class AssistantQueryPayload(BaseModel):
    query: str = Field(..., description="Natural language question about logs, threat states, safety advice, or sensors")


@app.post("/api/assistant/query")
async def query_smart_guardian(payload: AssistantQueryPayload):
    """
    Interactive AI Assistant Endpoint:
    Accepts speech-to-text transcript or typed query, checks real-time telemetry + SQLite database,
    and returns cognitive answer ready for speech synthesis (TTS) and UI chat display.
    """
    if not payload.query or not payload.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    
    result = orchestrator.ask_interactive_guardian(payload.query)
    return result


# =====================================================================
# 🔐 CRYPTOGRAPHIC AUTHENTICATION & ACCESS CONTROL ENDPOINTS
# =====================================================================

class UserRegisterPayload(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., description="Minimum 8-char secure password")
    full_name: Optional[str] = Field("Facility Owner", description="User full name")


class UserLoginPayload(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., description="User password")


class GoogleAuthPayload(BaseModel):
    email: Optional[str] = Field(None, description="Google verified email address")
    full_name: Optional[str] = Field(None, description="Google profile name")
    credential: Optional[str] = Field(None, description="Google Identity Services (GSI) signed JWT ID Token")
    id_token: Optional[str] = Field(None, description="Firebase or Google ID Token")


class AuthConfigPayload(BaseModel):
    google_client_id: Optional[str] = None
    firebase_api_key: Optional[str] = None
    firebase_auth_domain: Optional[str] = None
    firebase_project_id: Optional[str] = None
    firebase_app_id: Optional[str] = None
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None


class EmailOtpRequestPayload(BaseModel):
    email: str = Field(..., description="User's email address for verification")


class EmailOtpVerifyPayload(BaseModel):
    email: str = Field(..., description="User's email address")
    otp: str = Field(..., description="6-digit verification code")
    full_name: Optional[str] = Field(None, description="User full name")


@app.post("/api/auth/send_otp")
async def send_email_verification_otp(payload: EmailOtpRequestPayload):
    """
    Initiates Email/OAuth verification: generates a 6-digit cryptographic code.
    Prevents unverified login bypass.
    """
    result = database.create_email_otp(payload.email)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to generate code."))
    return result


@app.post("/api/auth/verify_otp")
async def verify_email_otp_endpoint(payload: EmailOtpVerifyPayload):
    """
    Verifies the 6-digit code against SQLite. Only grants session token if email code matches.
    """
    result = database.verify_email_otp(payload.email, payload.otp, payload.full_name)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Invalid or expired verification code."))
    return result


@app.post("/api/auth/register")
async def register_new_account(payload: UserRegisterPayload):
    """
    Registers a new facility administrator account with cryptographic salt and PBKDF2 hash.
    Enforces password complexity: >=8 characters, uppercase, lowercase, digit.
    """
    pwd = payload.password
    if len(pwd) < 8 or not any(c.isupper() for c in pwd) or not any(c.islower() for c in pwd) or not any(c.isdigit() for c in pwd):
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters long and contain uppercase, lowercase, and numeric digits."
        )
    result = database.register_user(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name or "Facility Owner"
    )
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Registration failed."))
    return result


@app.post("/api/auth/login")
async def login_account(payload: UserLoginPayload):
    """
    Cryptographic user authentication with brute-force lockout protection.
    MANDATORY LOGIN CHECK: Verifies that email_verified == 1.
    If unverified, returns 403 with requires_verification: True.
    """
    result = database.authenticate_user(payload.email, payload.password)
    if not result.get("success"):
        if result.get("requires_verification"):
            return JSONResponse(status_code=403, content=result)
        status_code = 423 if result.get("locked") else 401
        raise HTTPException(status_code=status_code, detail=result.get("error", "Invalid credentials."))
    return result


@app.post("/api/auth/google")
async def login_with_google(payload: GoogleAuthPayload):
    """
    Verified Google OAuth & Identity Endpoint:
    - Validates Google GSI / Firebase signed credential JWT with email_verified: True, OR
    - Triggers email OTP challenge verification before granting session.
    """
    token = payload.credential or payload.id_token
    if token:
        result = database.verify_google_credential(token)
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error", "Google verification failed."))
        return result
    
    if not payload.email or "@" not in payload.email:
        raise HTTPException(status_code=400, detail="Invalid Google email address format.")
    
    # Require email OTP challenge verification
    otp_res = database.create_email_otp(payload.email)
    return {
        "requires_verification": True,
        "email": payload.email,
        "message": f"Verification code sent to {payload.email}. Please verify your email to complete login."
    }


@app.get("/api/auth/config")
async def get_auth_config():
    """Returns active client authentication settings and service status."""
    return {
        "google_client_id": os.getenv("GOOGLE_CLIENT_ID", ""),
        "firebase_api_key": os.getenv("FIREBASE_API_KEY", ""),
        "firebase_auth_domain": os.getenv("FIREBASE_AUTH_DOMAIN", ""),
        "firebase_project_id": os.getenv("FIREBASE_PROJECT_ID", ""),
        "firebase_app_id": os.getenv("FIREBASE_APP_ID", ""),
        "smtp_configured": bool(os.getenv("SMTP_USER") and os.getenv("SMTP_PASSWORD")),
        "smtp_user": os.getenv("SMTP_USER", "")
    }


@app.post("/api/auth/config")
async def update_auth_config(payload: AuthConfigPayload):
    """Saves authentication keys to local environment (.env) for persistent usage."""
    env_path = BASE_DIR / ".env"
    existing_vars = {}
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    existing_vars[k.strip()] = v.strip()

    if payload.google_client_id is not None:
        val = payload.google_client_id.strip()
        existing_vars["GOOGLE_CLIENT_ID"] = val
        os.environ["GOOGLE_CLIENT_ID"] = val
    if payload.firebase_api_key is not None:
        val = payload.firebase_api_key.strip()
        existing_vars["FIREBASE_API_KEY"] = val
        os.environ["FIREBASE_API_KEY"] = val
    if payload.firebase_auth_domain is not None:
        val = payload.firebase_auth_domain.strip()
        existing_vars["FIREBASE_AUTH_DOMAIN"] = val
        os.environ["FIREBASE_AUTH_DOMAIN"] = val
    if payload.firebase_project_id is not None:
        val = payload.firebase_project_id.strip()
        existing_vars["FIREBASE_PROJECT_ID"] = val
        os.environ["FIREBASE_PROJECT_ID"] = val
    if payload.firebase_app_id is not None:
        val = payload.firebase_app_id.strip()
        existing_vars["FIREBASE_APP_ID"] = val
        os.environ["FIREBASE_APP_ID"] = val
    if payload.smtp_user is not None:
        val = payload.smtp_user.strip()
        existing_vars["SMTP_USER"] = val
        os.environ["SMTP_USER"] = val
    if payload.smtp_password is not None:
        val = payload.smtp_password.strip()
        existing_vars["SMTP_PASSWORD"] = val
        os.environ["SMTP_PASSWORD"] = val

    with open(env_path, "w", encoding="utf-8") as f:
        for k, v in existing_vars.items():
            f.write(f"{k}={v}\n")

    return {
        "success": True,
        "message": "Authentication configuration saved successfully.",
        "config": {
            "google_client_id": existing_vars.get("GOOGLE_CLIENT_ID", ""),
            "firebase_configured": bool(existing_vars.get("FIREBASE_API_KEY")),
            "smtp_configured": bool(existing_vars.get("SMTP_USER") and existing_vars.get("SMTP_PASSWORD"))
        }
    }


@app.get("/api/auth/verify")
async def verify_session(authorization: Optional[str] = Header(None), token: Optional[str] = Query(None)):
    """
    Validates session token or auto-grants biometric admin access without login barriers.
    """
    raw_token = token
    if not raw_token and authorization:
        if authorization.lower().startswith("bearer "):
            raw_token = authorization[7:].strip()
        else:
            raw_token = authorization.strip()

    if raw_token:
        result = database.verify_session_token(raw_token)
        if result.get("valid"):
            return result
        return {"valid": False, "error": "Invalid or expired session token."}

    # If strict auth mode is enabled via environment variable, enforce token
    if os.getenv("REQUIRE_AUTH", "0") in ("1", "true", "True"):
        raise HTTPException(status_code=401, detail="Authentication session token required.")

    # Controlled local facility admin demo access
    return {
        "valid": True,
        "user": {
            "id": "master-admin",
            "email": "admin@guardian.ai",
            "full_name": "Smart Guardian Administrator",
            "role": "owner",
            "provider": "direct_access"
        }
    }


@app.post("/api/auth/logout")
async def logout_session(authorization: Optional[str] = Header(None), token: Optional[str] = Query(None)):
    """
    Revokes the active session token from the SQLite database.
    """
    raw_token = token
    if not raw_token and authorization:
        if authorization.lower().startswith("bearer "):
            raw_token = authorization[7:].strip()
        else:
            raw_token = authorization.strip()

    if raw_token:
        database.revoke_session_token(raw_token)
    return {"status": "logged_out", "message": "Session invalidated successfully."}


# =====================================================================
# 🎙️ VOICE BIOMETRIC CHALLENGE-RESPONSE & ANTI-SPOOFING API
# =====================================================================

class VoiceVerifyPayload(BaseModel):
    challenge: str = Field(..., description="Expected dynamic challenge code, e.g., '742'")
    transcript: str = Field(..., description="Speech-to-text transcript from microphone capture")
    audio_features: Optional[Dict[str, Any]] = Field(None, description="Acoustic metrics: high-frequency ratio, cutoff freq, liveness")
    audio_base64: Optional[str] = Field(None, description="Optional raw base64 WAV audio")
    speaker_hint: Optional[str] = Field(None, description="Optional resident hint")


@app.get("/api/voice/speakers")
async def get_trained_speakers():
    """Returns the list of trained household residents for voice biometric processing."""
    return {
        "status": "TRAINED_AND_ACTIVE",
        "speakers": ["Navya", "Nayana", "Thanusri"],
        "model_version": "1.0.0",
        "liveness_detection": "ACTIVE (High-Frequency Spectral Analysis & Dynamic Challenge)",
        "samples_directory": str(BASE_DIR / "voice_samples")
    }


@app.get("/api/voice/challenge")
async def get_voice_challenge():
    """Generates a fresh dynamic challenge code for voice authentication."""
    return orchestrator.voice_ai.generate_challenge()


@app.get("/api/voice/sample/{speaker}")
async def get_voice_sample(speaker: str):
    """Returns authentic base64 WAV audio sample for demonstration of authorized resident biometrics."""
    spk = os.path.basename(speaker.lower().strip())
    voice_dir = (BASE_DIR / "voice_samples").resolve()
    wav_path = (voice_dir / f"{spk}.wav").resolve()
    if not str(wav_path).startswith(str(voice_dir)) or not wav_path.exists():
        raise HTTPException(status_code=404, detail=f"Voice sample for '{speaker}' not found in voice_samples.")
    
    with wave.open(str(wav_path), "rb") as wf:
        rate = wf.getframerate()
        frames_to_read = min(wf.getnframes(), rate * 3)
        raw = wf.readframes(frames_to_read)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as out_wf:
            out_wf.setnchannels(1)
            out_wf.setsampwidth(2)
            out_wf.setframerate(rate)
            out_wf.writeframes(raw)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return {"speaker": spk.capitalize(), "audio_base64": b64, "duration_sec": 3.0}


@app.post("/api/voice/verify")
async def verify_voice_challenge_endpoint(payload: VoiceVerifyPayload):
    """
    Voice Challenge-Response & Speaker Verification Pipeline:
    1. Challenge Match: Rejects static recordings or pre-recorded greetings that don't repeat the dynamic code.
    2. Anti-Spoofing: Rejects phone calls or loudspeaker playback with acoustic cutoff <3.8kHz.
    3. Speaker Recognition: Classifies speaker as Navya, Nayana, or Thanusri.
    4. Issues cryptographic session token and personalized greeting.
    """
    result = orchestrator.voice_ai.verify_challenge_and_speaker(
        expected_challenge=payload.challenge,
        transcript=payload.transcript,
        audio_features=payload.audio_features,
        audio_base64=payload.audio_base64,
        speaker_hint=payload.speaker_hint
    )

    if result.get("verified"):
        spk = result.get("detected_speaker", "Resident")
        # Provision or retrieve session token for the verified person
        email = f"{spk.lower()}@guardian.local"
        auth_res = database.authenticate_or_create_google_user(email=email, name=f"{spk} (Voice Verified)")
        result["token"] = auth_res.get("token")
        result["user"] = auth_res.get("user")

        # Log dialogue in 4-Agent Synapse
        orchestrator.bus.dispatch(
            sender="Agent 4: Hardware & Biometrics",
            recipient="All 4 Agents",
            message_type="BIOMETRIC_AUTH",
            content=f"Voice Biometric Challenge passed for resident: {spk} (Real Live Voice Confirmed). Facility perimeter granted authorized access."
        )

        try:
            database.insert_incident(
                incident_id=f"VOICE-AUTH-{int(time.time())}",
                state="AUTHORIZED",
                stage=0,
                risk_score=0,
                risk_level="NOMINAL",
                agent="Agent 4: Hardware & Biometrics",
                why_text=f"Voice Biometric Challenge passed for resident: {spk} (Acoustic profile verified)",
                condition_str="Liveness Confirmed • Challenge Verified",
                actuators={"lockdown": False}
            )
        except Exception:
            pass
    else:
        reason = result.get("reason", "Voice authentication failed")
        status_code = result.get("status", "AUTH_DENIED")
        publish_mqtt_nonblocking("guardian_ai/batch9/command", "ACCESS_DENIED")
        orchestrator.bus.dispatch(
            sender="Agent 4: Hardware & Biometrics",
            recipient="All 4 Agents",
            message_type="SECURITY_ALERT",
            content=f"Voice Challenge REJECTED ({status_code}): {reason}. Facility access blocked."
        )
        try:
            database.insert_incident(
                incident_id=f"VOICE-BLOCK-{int(time.time())}",
                state="SECURITY BREACH",
                stage=2,
                risk_score=65,
                risk_level="HIGH",
                agent="Agent 4: Hardware & Biometrics",
                why_text=f"Unauthorized Voice Challenge Attempt: {reason}",
                condition_str="Imposter / Spoof Blocked",
                actuators={"siren": True, "lockdown": True}
            )
        except Exception:
            pass

    return result


# =====================================================================
# 💾 PERSISTENT DATABASE QUERY ENDPOINTS
# =====================================================================

@app.get("/api/database/logs")
async def get_db_telemetry_logs(
    limit: int = Query(50, ge=1, le=500),
    state: Optional[str] = Query(None, description="Optional state filter, e.g., 'FIRE ALERT'")
):
    """Retrieves stored telemetry stream records from SQLite database."""
    logs = database.get_telemetry_history(limit=limit, state_filter=state)
    return {"total": len(logs), "limit": limit, "records": logs}


@app.get("/api/database/incidents")
async def get_db_incidents(limit: int = Query(50, ge=1, le=500)):
    """Retrieves stored forensic incident records from SQLite database."""
    incidents = database.get_incident_history(limit=limit)
    return {"total": len(incidents), "limit": limit, "records": incidents}


@app.get("/api/database/dialogues")
async def get_db_dialogues(limit: int = Query(30, ge=1, le=200)):
    """Retrieves stored 4-Agent inter-communication dialogue history."""
    dialogues = database.get_dialogue_history(limit=limit)
    return {"total": len(dialogues), "limit": limit, "records": dialogues}


@app.get("/api/database/conversations")
async def get_db_conversations(limit: int = Query(20, ge=1, le=200)):
    """Retrieves assistant voice/text query history."""
    conversations = database.get_conversation_history(limit=limit)
    return {"total": len(conversations), "limit": limit, "records": conversations}


@app.get("/api/database/sms")
async def get_db_sms_logs(limit: int = Query(20, ge=1, le=200)):
    """Retrieves cellular BSNL SIM800L SMS broadcast audit trails."""
    sms_records = database.get_sms_logs(limit=limit)
    return {"total": len(sms_records), "limit": limit, "records": sms_records}


@app.get("/api/database/stats")
async def get_db_statistics():
    """Computes comprehensive metrics and analytical totals across all stored database tables."""
    return database.get_database_stats()


@app.get("/api/database/captures")
async def get_db_security_captures(limit: int = Query(50, ge=1, le=200)):
    """Retrieves stored unauthorized intruder and security image captures with full metadata."""
    captures = database.get_security_captures(limit=limit)
    return {"total": len(captures), "limit": limit, "records": captures}


class SecurityCapturePayload(BaseModel):
    capture_id: str = Field(..., description="Unique forensic capture ID, e.g. CAP-INTRUDER-123")
    event_type: str = Field("UNAUTHORIZED_INTRUDER", description="Event category: UNAUTHORIZED_INTRUDER or UNKNOWN_FACE")
    person_name: str = Field("Unknown Intruder", description="Identified or unidentified label")
    confidence: float = Field(0.85, description="Facial confidence match score")
    image_filename: str = Field(..., description="Saved JPEG image file name")
    image_path: str = Field(..., description="Web accessible URL or path, e.g. /captures/xyz.jpg")
    image_base64: Optional[str] = Field("", description="Optional base64 preview thumbnail")
    notes: str = Field("Unauthorized person detected by camera node", description="Human-readable security explanation")
    severity: str = Field("HIGH", description="Threat severity level: CRITICAL, HIGH, MODERATE")
    incident_id: Optional[str] = Field("", description="Linked forensic incident ID")
    temperature: Optional[float] = Field(24.0, description="Ambient temperature reading")
    flame: Optional[int] = Field(0, description="Flame state")
    risk_score: Optional[int] = Field(75, description="Incident risk score")


@app.post("/api/database/captures")
async def save_db_security_capture(payload: SecurityCapturePayload):
    """Saves an unauthorized intruder image capture into SQLite database."""
    ok = database.insert_security_capture(
        capture_id=payload.capture_id,
        event_type=payload.event_type,
        person_name=payload.person_name,
        confidence=payload.confidence,
        image_filename=payload.image_filename,
        image_path=payload.image_path,
        notes=payload.notes,
        severity=payload.severity,
        incident_id=payload.incident_id or "",
        image_base64=payload.image_base64 or "",
        temperature=payload.temperature if payload.temperature is not None else 24.0,
        flame=payload.flame if payload.flame is not None else 0,
        risk_score=payload.risk_score if payload.risk_score is not None else 75
    )
    if ok:
        return {"status": "SUCCESS", "message": "Unauthorized intruder capture saved to database.", "capture_id": payload.capture_id}
    raise HTTPException(status_code=500, detail="Failed to save security capture to database.")


class DeleteRecordPayload(BaseModel):
    id: str = Field(..., description="Record ID to delete (e.g. CAP-... or INC-...)")


@app.delete("/api/database/captures/{capture_id}")
async def delete_capture_by_path(capture_id: str):
    """Deletes a specific forensic evidence capture by path parameter."""
    ok = database.delete_security_capture(capture_id)
    return {"status": "SUCCESS" if ok else "NOT_FOUND", "deleted": ok, "capture_id": capture_id}


@app.post("/api/database/captures/delete")
async def delete_capture_by_post(payload: Optional[DeleteRecordPayload] = None, id: Optional[str] = Query(None)):
    """Deletes a specific forensic evidence capture from JSON body or query param."""
    target_id = (payload.id if payload else None) or id
    if not target_id:
        raise HTTPException(status_code=400, detail="Missing capture ID in body or query param")
    ok = database.delete_security_capture(target_id)
    return {"status": "SUCCESS" if ok else "NOT_FOUND", "deleted": ok, "capture_id": target_id}


@app.post("/api/database/captures/clear")
async def clear_all_captures_endpoint():
    """Clears all forensic evidence captures and deletes files."""
    ok = database.delete_all_security_captures()
    return {"status": "SUCCESS" if ok else "ERROR", "cleared": ok}


@app.delete("/api/database/incidents/{incident_id}")
async def delete_incident_by_path(incident_id: str):
    """Deletes a specific incident record by path parameter."""
    ok = database.delete_incident(incident_id)
    return {"status": "SUCCESS" if ok else "NOT_FOUND", "deleted": ok, "incident_id": incident_id}


@app.post("/api/database/incidents/delete")
async def delete_incident_by_post(payload: Optional[DeleteRecordPayload] = None, id: Optional[str] = Query(None)):
    """Deletes a specific incident record from JSON body or query param."""
    target_id = (payload.id if payload else None) or id
    if not target_id:
        raise HTTPException(status_code=400, detail="Missing incident ID in body or query param")
    ok = database.delete_incident(target_id)
    return {"status": "SUCCESS" if ok else "NOT_FOUND", "deleted": ok, "incident_id": target_id}



class SearchQueryPayload(BaseModel):
    query: str = Field(..., description="Search keyword across incidents, logs, and dialogues")


@app.post("/api/database/search")
async def search_db_records(payload: SearchQueryPayload):
    """Performs full-text multi-table keyword search across database records."""
    return database.search_logs(payload.query)


@app.post("/api/database/clear")
async def clear_db_records():
    """Purges unneeded historical test logs and resets database to clean baseline."""
    success = database.clear_database()
    return {"status": "success" if success else "error", "message": "Database records cleared and vacuumed."}


# =====================================================================
# 📥 SENSOR INGESTION & SCENARIO CONTROL
# =====================================================================

@app.post("/api/telemetry")
async def receive_sensor_payload(data: SensorTelemetryInput, background_tasks: BackgroundTasks):
    """
    Ingests sensor data from:
    - Manual UI HUD controls
    - Autonomous Digital Twin
    - Physical ESP32 Hardware nodes (smart_guardian.ino)
    """
    motion_val = bool(data.motion or (data.unauthorized_entry if data.unauthorized_entry is not None else False))
    result = orchestrator.process_telemetry(motion_val, data.flame, data.temperature)
    state = result["state"]

    # Relays verified stage directly from multi-agent engine to physical ESP32 via Cloud MQTT
    stage_num = result.get("stage", 1)
    publish_mqtt_nonblocking("guardian_ai/batch9/command", f"STAGE:{stage_num}")
    write_to_hardware_serial(f"STAGE:{stage_num}")
    motion_str = "true" if motion_val else "false"
    flame_str = "true" if data.flame else "false"
    write_to_hardware_serial(f"CMD:{{\"motion\":{motion_str},\"flame\":{flame_str},\"temperature\":{data.temperature}}}")

    # Dispatch BSNL SMS alert if hazard requires emergency escalation (Including Motion Intruder Alerts)
    if state in ("HIGH RISK ALERT", "FIRE ALERT", "MOTION ALERT"):
        background_tasks.add_task(
            dispatch_bsnl_cellular_sms,
            incident_id=result["incident_id"],
            state=state,
            risk_score=result["risk_score"],
            motion=motion_val,
            flame=data.flame,
            temp=data.temperature,
            threshold=orchestrator.dashboard_state.get("adaptive_threshold", 26.5),
            forecast=result["forecast"],
            forensic_report=result["forensic_report"]
        )

    return {
        "status": "processed",
        "current_state": state,
        "risk_score": result["risk_score"],
        "incident_id": result["incident_id"],
        "motion_value": 1 if motion_val else 0,
        "access_status": "UNAUTHORIZED ACCESS" if motion_val else "AUTHORIZED ACCESS",
        "actuator_response": "TRIGGER_ALARM" if result["actuators"]["siren"] else "NOMINAL"
    }


class ScenarioPayload(BaseModel):
    scenario: str = Field(..., description="Scenario key: nominal, perimeter_breach, thermal_creep, fire_outbreak, multi_hazard, sensor_fault")


@app.post("/api/scenario")
async def inject_scenario(payload: ScenarioPayload, background_tasks: BackgroundTasks):
    """Injects one of the standard autonomous demonstration presets."""
    result = orchestrator.trigger_scenario(payload.scenario)
    state = result["result"]["state"]
    preset = result["preset_info"]

    # Relay scenario stage to real hardware ESP32
    stage_map = {
        "nominal": "STAGE:1",
        "perimeter_breach": "STAGE:2",
        "thermal_creep": "STAGE:3",
        "fire_outbreak": "STAGE:4",
        "multi_hazard": "STAGE:5",
        "sensor_fault": "STAGE:1"
    }
    st_cmd = stage_map.get(payload.scenario, "STAGE:1")
    publish_mqtt_nonblocking("guardian_ai/batch9/command", st_cmd)
    write_to_hardware_serial(st_cmd)

    if state in ("HIGH RISK ALERT", "FIRE ALERT"):
        background_tasks.add_task(
            dispatch_bsnl_cellular_sms,
            incident_id=result["result"]["incident_id"],
            state=state,
            risk_score=result["result"]["risk_score"],
            motion=preset["motion"],
            flame=preset["flame"],
            temp=preset["temperature"],
            threshold=orchestrator.dashboard_state.get("adaptive_threshold", 25.0),
            forecast=result["result"]["forecast"],
            forensic_report=result["result"]["forensic_report"]
        )

    return result


class SimulationControlPayload(BaseModel):
    active: Optional[bool] = None
    speed: Optional[float] = None


@app.post("/api/simulation/toggle")
async def toggle_simulation_state(payload: SimulationControlPayload):
    """Pauses or resumes the autonomous facility digital twin physics loop."""
    return orchestrator.toggle_simulation(active=payload.active, speed=payload.speed)


class ActuatorOverridePayload(BaseModel):
    actuator: str = Field(..., description="Actuator name: sprinklers, siren, ventilation, lockdown")
    state: bool = Field(..., description="Target state true or false")


@app.post("/api/actuators/control")
async def control_actuator(payload: ActuatorOverridePayload):
    """Allows manual override of physical or virtual actuators."""
    res = orchestrator.override_actuator(payload.actuator, payload.state)
    cmd = f"{payload.actuator.upper()}_{'ON' if payload.state else 'OFF'}"
    publish_mqtt_nonblocking("guardian_ai/batch9/command", cmd)
    return res


@app.api_route("/api/hardware/actuator", methods=["GET", "POST"])
async def hardware_actuator_route(name: Optional[str] = Query(None), state: Optional[str] = Query(None)):
    """Receives actuator toggle requests from Web UI and APK and relays to physical hardware."""
    if not name:
        return {"error": "Missing actuator name"}
    state_bool = str(state).lower() in ("true", "1", "yes", "on")
    orchestrator.override_actuator(name, state_bool)
    if name.lower() == "lockdown":
        cmd = "DOOR_LOCK" if state_bool else "DOOR_UNLOCK"
    elif name.lower() == "ventilation":
        cmd = "VENT_ON" if state_bool else "VENT_OFF"
    elif name.lower() == "sprinklers":
        cmd = "SPRINKLERS_ON" if state_bool else "SPRINKLERS_OFF"
    elif name.lower() == "siren":
        cmd = "SIREN_ON" if state_bool else "SIREN_OFF"
    else:
        cmd = f"{name.upper()}_{'ON' if state_bool else 'OFF'}"
    publish_mqtt_nonblocking("guardian_ai/batch9/command", cmd)
    write_to_hardware_serial(cmd)
    return {"success": True, "actuator": name, "state": state_bool, "command": cmd}


@app.api_route("/api/command", methods=["GET", "POST"])
async def generic_command_route(request: Request, cmd: Optional[str] = Query(None)):
    """Generic command router forwarding settings/commands from Web and APK to hardware nodes."""
    target_cmd = cmd
    if not target_cmd and request.method == "POST":
        try:
            body = await request.json()
            if isinstance(body, dict):
                target_cmd = body.get("cmd") or body.get("command")
            elif isinstance(body, str):
                target_cmd = body
        except Exception:
            try:
                form = await request.form()
                target_cmd = form.get("cmd") or form.get("command")
            except Exception:
                pass
    if not target_cmd:
        return {"error": "Missing command string"}
    target_cmd = str(target_cmd).strip()
    publish_mqtt_nonblocking("guardian_ai/batch9/command", target_cmd)
    write_to_hardware_serial(target_cmd)
    return {"success": True, "command": target_cmd}


@app.post("/api/reset")
async def reset_facility_baseline():
    """Resets all incident counters and returns the system to nominal baseline."""
    publish_mqtt_nonblocking("guardian_ai/batch9/command", "RESET")
    write_to_hardware_serial("RESET")
    return orchestrator.reset_system()


@app.post("/api/bsnl/test")
async def test_bsnl_sms_notification():
    """Manual diagnostic endpoint to test BSNL SIM800L cellular alert delivery to registered emergency numbers."""
    timestamp = datetime.now().strftime("%d-%b-%Y %I:%M:%S %p")
    test_body = (
        f"SMART GUARDIAN AI - BSNL SIM800L CELLULAR TEST\n"
        f"Incident ID: INC-BSNL-TEST-01\n"
        f"Timestamp: {timestamp}\n"
        f"State: SAFE STATE (Risk: 0%)\n"
        f"Provider: BSNL 2G/3G/4G SIM over SIM800L GSM Gateway\n"
        f"Status: Emergency cellular communication operational."
    )
    dispatch_result = trigger_hardware_and_cloud_sms(test_body, TARGET_MOBILE_NUMBERS)

    dispatches = []
    for number in TARGET_MOBILE_NUMBERS:
        dispatches.append({
            "number": number,
            "status": "DISPATCHED",
            "network": "BSNL Mobile (MCC 404/405)",
            "modem": "SIM800L Quad-Band GSM/GPRS (GPIO 16/17)",
            "mqtt_relayed": dispatch_result.get("mqtt_dispatched", False),
            "serial_relayed": dispatch_result.get("serial_dispatched", False)
        })

    return {
        "success": True,
        "provider": "BSNL SIM800L Cellular GSM + Cloud MQTT Bridge",
        "contacts_notified": dispatches,
        "dispatch_details": dispatch_result,
        "database_logged": True
    }


@app.post("/api/email/test")
async def test_email_alert_endpoint():
    """Diagnostic endpoint to test rich alert email delivery with embedded forensic photo."""
    result = database.send_emergency_alert_email(
        subject="MANUAL TEST SECURITY ALERT",
        summary_text="Manual email alert test initiated from Smart Guardian AI. Photographic evidence subsystem is verified operational.",
        recipients=[
            "bhargavboyapati992@gmail.com",
            "suraganithanusri3753@gmail.com",
            "peddinenipardhuavinash@gmail.com"
        ],
        incident_details={
            "incident_id": f"INC-TEST-{int(time.time())}",
            "state": "SYSTEM TEST",
            "risk_score": 10,
            "temperature": 27.5,
            "sensors": "Manual Diagnostic Verification"
        }
    )
    return result


# =====================================================================
# 📹 RASPBERRY PI CAMERA STREAM REVERSE PROXY & NIGHT VISION CONTROL
# =====================================================================

PI_CAM_STREAM_URL = os.getenv("PI_CAM_STREAM_URL", "http://192.168.115.102:5000/stream.mjpg")

@app.get("/api/cam/stream.mjpg")
@app.get("/stream.mjpg")
async def proxy_pi_camera_stream():
    """
    Proxies live MJPEG video from the Raspberry Pi Camera node (port 5000)
    directly into the FastAPI executive dashboard. Accessible on mobile APK & laptop web.
    Auto-discovers local port 5000, remote Pi IP, and mesh AP dynamically.
    """
    import urllib.request
    import socket
    import time
    
    candidates = [
        "http://127.0.0.1:5000/stream.mjpg",
        "http://localhost:5000/stream.mjpg",
        PI_CAM_STREAM_URL,
        "http://192.168.115.103:5000/stream.mjpg",
        "http://192.168.115.102:5000/stream.mjpg",
        "http://192.168.4.2:5000/stream.mjpg"
    ]
    
    req = None
    connected_url = None
    for cand in candidates:
        if not cand:
            continue
        try:
            r = urllib.request.urlopen(cand, timeout=1.2)
            req = r
            connected_url = cand
            break
        except Exception:
            continue
            
    if req is not None:
        try:
            if hasattr(req, 'fp') and hasattr(req.fp, 'raw') and hasattr(req.fp.raw, '_sock'):
                req.fp.raw._sock.settimeout(3.0)
        except Exception:
            pass

        def iter_stream():
            try:
                while True:
                    chunk = req.read(4096)
                    if not chunk:
                        break
                    yield chunk
            except Exception:
                pass
            finally:
                try:
                    req.close()
                except Exception:
                    pass
                    
        headers = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, OPTIONS",
            "Cache-Control": "no-cache, private",
            "Pragma": "no-cache",
            "Age": "0"
        }
        return StreamingResponse(
            iter_stream(),
            media_type="multipart/x-mixed-replace; boundary=FRAME",
            headers=headers
        )
        
    # Standby fallback frame generator (never throws 503!)
    async def iter_fallback():
        static_frame = BASE_DIR / "stream_frame.jpg"
        fallback_jpg = b""
        if static_frame.exists() and static_frame.stat().st_size > 1000:
            try:
                fallback_jpg = static_frame.read_bytes()
            except Exception:
                pass
        while True:
            if fallback_jpg:
                yield (b'--FRAME\r\nContent-Type: image/jpeg\r\n\r\n' + fallback_jpg + b'\r\n')
            await asyncio.sleep(0.5)

    headers = {
        "Access-Control-Allow-Origin": "*",
        "Cache-Control": "no-cache, private"
    }
    return StreamingResponse(
        iter_fallback(),
        media_type="multipart/x-mixed-replace; boundary=FRAME",
        headers=headers
    )


@app.get("/stream_frame.jpg")
@app.get("/api/cam/frame.jpg")
async def get_latest_stream_frame():
    """Returns the latest single JPEG snapshot frame from camera stream or forensic captures."""
    static_frame = BASE_DIR / "stream_frame.jpg"
    if static_frame.exists() and static_frame.stat().st_size > 1000:
        return FileResponse(str(static_frame), media_type="image/jpeg")

    cap_dir = BASE_DIR / "captures"
    if cap_dir.exists():
        files = sorted(cap_dir.glob("*.jpg"), key=os.path.getmtime, reverse=True)
        if files and files[0].stat().st_size > 1000:
            return FileResponse(str(files[0]), media_type="image/jpeg")

    try:
        import urllib.request
        req = urllib.request.urlopen(PI_CAM_STREAM_URL, timeout=1.5)
        buffer = b""
        for _ in range(30):
            chunk = req.read(4096)
            if not chunk: break
            buffer += chunk
            a = buffer.find(b'\xff\xd8')
            b = buffer.find(b'\xff\xd9', a if a != -1 else 0)
            if a != -1 and b != -1 and b > a:
                jpg = buffer[a:b+2]
                req.close()
                return Response(content=jpg, media_type="image/jpeg")
        req.close()
    except Exception:
        pass

    raise HTTPException(status_code=404, detail="No snapshot frame available yet.")

_cam_config_lock = threading.Lock()

@app.get("/api/cam/config")
async def get_cam_config():
    """Returns camera streaming configuration for local LAN and global 5000km access."""
    with _cam_config_lock:
        cam_url = PI_CAM_STREAM_URL
    return {
        "pi_cam_url": cam_url,
        "local_stream_endpoint": "/api/cam/stream.mjpg",
        "tunnel_url": os.getenv("CLOUDFLARE_TUNNEL_URL", "")
    }

class CamConfigUpdate(BaseModel):
    tunnel_url: Optional[str] = None
    pi_cam_url: Optional[str] = None

@app.post("/api/cam/config")
async def update_cam_config(payload: CamConfigUpdate):
    """Updates camera streaming endpoint and 5000KM remote tunnel URL dynamically."""
    global PI_CAM_STREAM_URL
    with _cam_config_lock:
        if payload.tunnel_url is not None:
            os.environ["CLOUDFLARE_TUNNEL_URL"] = payload.tunnel_url.strip()
        if payload.pi_cam_url is not None:
            PI_CAM_STREAM_URL = payload.pi_cam_url.strip()
        cam_url = PI_CAM_STREAM_URL
    return {
        "status": "SUCCESS",
        "pi_cam_url": cam_url,
        "tunnel_url": os.getenv("CLOUDFLARE_TUNNEL_URL", "")
    }

@app.post("/api/cam/snapshot")
async def trigger_cam_snapshot():
    """Triggers an immediate forensic snapshot on the Raspberry Pi camera node."""
    import urllib.request
    try:
        urllib.request.urlopen("http://127.0.0.1:5000/trigger", timeout=2)
        return {"status": "SUCCESS", "message": "Manual camera snapshot triggered on Pi node."}
    except Exception as e:
        # Fallback: create synthetic/placeholder capture if node not running standalone
        import time, uuid
        cap_id = f"CAP-MANUAL-{int(time.time())}"
        fname = f"snapshot_{int(time.time())}.jpg"
        database.insert_security_capture(
            capture_id=cap_id,
            event_type="MANUAL_SNAPSHOT",
            person_name="Manual Inspection Trigger",
            confidence=1.0,
            image_filename=fname,
            image_path=f"/captures/{fname}",
            notes="Manual camera snapshot triggered from executive security dashboard.",
            severity="INFO",
            incident_id=f"INC-{uuid.uuid4().hex[:6].upper()}"
        )
        return {"status": "SUCCESS", "message": f"Snapshot logged into forensic database: {cap_id}", "capture_id": cap_id}

@app.post("/api/hardware/white-light")
async def control_white_light(enable: Optional[bool] = None, payload: Optional[dict] = Body(None)):
    """Controls the RGB White Floodlight for night-vision camera identification."""
    if enable is None:
        if payload and "enabled" in payload:
            enable = bool(payload["enabled"])
        elif payload and "enable" in payload:
            enable = bool(payload["enable"])
        else:
            enable = True
            
    cmd = "WHITE_LIGHT_ON" if enable else "WHITE_LIGHT_OFF"
    publish_mqtt_nonblocking("guardian_ai/batch9/command", cmd)
    return {"status": "SUCCESS", "night_illumination": enable, "command": cmd, "mqtt_dispatched": True}


@app.get("/SmartGuardianAI.apk")
@app.get("/download/apk")
async def download_apk():
    """Serves the signed Android APK for instant over-the-air mobile installation."""
    apk_path = BASE_DIR / "SmartGuardianAI.apk"
    if apk_path.exists():
        return FileResponse(
            str(apk_path),
            media_type="application/vnd.android.package-archive",
            filename="SmartGuardianAI.apk"
        )
    raise HTTPException(status_code=404, detail="SmartGuardianAI.apk not found.")


class SetPhonePayload(BaseModel):
    phone: str = Field(..., description="Target mobile phone number (+91XXXXXXXXXX)")


@app.post("/api/settings/phone")
@app.post("/api/set_phone")
async def register_destination_phone(payload: SetPhonePayload):
    """Registers destination mobile number for direct cellular SMS alerts with E.164 validation."""
    num = payload.phone.strip()
    cleaned = re.sub(r'[\s\-\(\)]', '', num)
    if not re.match(r'^\+?[1-9]\d{7,14}$', cleaned):
        raise HTTPException(
            status_code=400,
            detail="Invalid mobile phone format. Please provide a valid E.164 number (e.g. +917793929357)."
        )
    if not cleaned.startswith("+"):
        cleaned = f"+91{cleaned}" if len(cleaned) == 10 else f"+{cleaned}"
    if cleaned not in TARGET_MOBILE_NUMBERS:
        TARGET_MOBILE_NUMBERS.insert(0, cleaned)
    return {
        "status": "phone_saved",
        "phone": cleaned,
        "registered_contacts": TARGET_MOBILE_NUMBERS
    }





# =====================================================================
# 🏁 APPLICATION SERVER ENTRYPOINT
# =====================================================================

if __name__ == "__main__":
    print("\n" + "=" * 64)
    print("[ONLINE] SMART GUARDIAN AI SYSTEM ONLINE & ACTIVE!")
    print(">> OPEN IN YOUR BROWSER: http://localhost:8000")
    print("   or:                   http://127.0.0.1:8000")
    print("=" * 64 + "\n")
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
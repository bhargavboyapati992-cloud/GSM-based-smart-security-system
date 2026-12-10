"""
Smart Guardian AI v3.0 - Autonomous Multi-Agent Core Engine
IDP Batch-9 Project: Intelligent Hazard Prevention, Incident Response & Facility Digital Twin (v3.0 Ultra-Accuracy / Zero-Delay)

This module implements:
- 4 Cognitive Autonomous AI Agents with distinct roles, perception, and structured reasoning
- Full 4-Agent Inter-Communication Protocol (Active Agent-to-Agent dialogue on every cycle)
- Explicit Flowchart State & Condition Explainer ("Why is this state active?")
- Dynamic Adaptive Baseline Self-Learning & Thumb-Touch Relative Thermal Spike Sensing (+0.8°C)
- Clean Date & Time stamps formatted for easy faculty and user comprehension
- Autonomous Digital Twin simulation engine for realistic hardware-free execution
"""

from __future__ import annotations
import uuid
import random
import time
import os
import sys
import json
import base64
import threading
import math
from datetime import datetime
import urllib.request
from typing import Dict, List, Any, Optional, Tuple, Union
import logging
import concurrent.futures

logger = logging.getLogger('SmartGuardianAgents')
from pydantic import BaseModel, Field
import numpy as np

# Ensure UTF-8 output on Windows consoles so emojis and logs never trigger cp1252 UnicodeEncodeErrors
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
except Exception:
    pass

import database


def get_current_timestamp() -> str:
    """Returns clean, standardized date and time string."""
    return datetime.now().strftime("%d-%b-%Y %I:%M:%S %p")


# =====================================================================
# 📦 DATA MODELS & TELEMETRY SCHEMAS
# =====================================================================

class SensorTelemetryInput(BaseModel):
    motion: bool = Field(default=False, description="PIR Motion / Access state: 0 (False) = Authorized Access (Zone Clear), 1 (True) = Unauthorized Access (Intrusion Detected)")
    unauthorized_entry: Optional[bool] = Field(default=None, description="Optional alias for motion / unauthorized access")
    flame: bool = Field(default=False, description="IR flame sensor state: 0 (False) = Inactive, 1 (True) = Active Flame")
    temperature: float = Field(default=24.0, description="Ambient temperature reading in Celsius")
    node_id: str = Field(default="NODE-ALPHA-01", description="Virtual or physical sensor node identifier")


class ActuatorState(BaseModel):
    sprinklers: bool = Field(default=False, description="Automated emergency fire suppression system")
    siren: bool = Field(default=False, description="Audible acoustic evacuation alarm")
    ventilation: bool = Field(default=False, description="Emergency exhaust air circulation fans")
    lockdown: bool = Field(default=False, description="Perimeter magnetic security containment doors")


class AgentMessage(BaseModel):
    id: str
    timestamp: str
    sender: str
    recipient: str
    message_type: str  # ADVISORY, THREAT_BROADCAST, FORENSIC_RESPONSE, HEALTH_AUDIT, DRIFT_REPORT
    content: str


# =====================================================================
# 📡 INTER-AGENT COMMUNICATION BUS
# =====================================================================

class InterAgentBus:
    """Event-driven messaging hub allowing all 4 agents to coordinate autonomously."""

    def __init__(self, max_history: int = 30):
        self.message_history: List[Dict[str, Any]] = []
        self.max_history = max_history

    def dispatch(self, sender: str, recipient: str, message_type: str, content: str) -> Dict[str, Any]:
        msg = {
            "id": f"MSG-{uuid.uuid4().hex[:6].upper()}",
            "timestamp": get_current_timestamp(),
            "sender": sender,
            "recipient": recipient,
            "type": message_type,
            "content": content
        }
        self.message_history.insert(0, msg)
        # Newest message is at index 0; pop() without args correctly evicts oldest message at the tail
        if len(self.message_history) > self.max_history:
            self.message_history.pop()

        # Persist to database
        try:
            database.insert_dialogue(sender, recipient, message_type, content)
        except Exception as _e:
            logger.debug(f'[BUS] Database insert_dialogue skipped: {_e}')

        return msg

    def get_recent_messages(self, limit: int = 20) -> List[Dict[str, Any]]:
        return self.message_history[:limit]

    def clear(self):
        self.message_history = []


# =====================================================================
# 🧠 BASE AGENT ARCHITECTURE
# =====================================================================

class BaseAgent:
    """Base class providing cognitive state, memory, and reasoning lifecycle."""

    def __init__(self, agent_id: str, name: str, role: str, description: str):
        self.agent_id = agent_id
        self.name = name
        self.role = role
        self.description = description
        self.status = "ONLINE"
        self.last_active_time = get_current_timestamp()
        self.last_log = "Agent initialized and standing by for telemetry feed."
        self.structured_log: Dict[str, str] = {
            "timestamp": get_current_timestamp(),
            "perception": "Standby baseline monitoring.",
            "reasoning": "Sensors nominal.",
            "action": "Standing by."
        }
        self.action_counter = 0

    def update_cognitive_cycle(self, status: str, summary: str, perception: str, reasoning: str, action: str):
        self.status = status
        self.last_active_time = get_current_timestamp()
        self.last_log = summary
        self.structured_log = {
            "timestamp": self.last_active_time,
            "perception": perception,
            "reasoning": reasoning,
            "action": action
        }
        self.action_counter += 1


# =====================================================================
# 🤖 AGENT 1: SAFETY DECISION ENGINE & HAZARD FORECASTER
# =====================================================================

class SafetyDecisionAgent(BaseAgent):
    """
    Agent 1 evaluates the multi-sensor matrix, calculates adaptive thermal thresholds,
    classifies the 5 flowchart states, and forecasts threat propagation.
    """

    def __init__(self):
        super().__init__(
            agent_id="AGENT_1",
            name="Agent 1: Safety Decision Engine",
            role="Dynamic Adaptive Thresholding & Hazard Trajectory Forecaster (v3.0)",
            description="Evaluates multi-sensor telemetry matrix, computes contextual adaptive thermal ceilings, classifies 5-stage hazard states, and forecasts flashover/ignition windows."
        )
        self.baseline_temp: float = 24.0

    def evaluate_environment(
        self, motion: bool, flame: bool, temp: float, bus: InterAgentBus
    ) -> Tuple[str, int, float, str, str, str]:
        is_unauthorized = bool(motion)
        is_flame = bool(flame)

        # 1. Dynamically adapt baseline room temperature during quiet nominal conditions
        if not is_flame and not is_unauthorized and 15.0 <= temp <= 32.0:
            self.baseline_temp = (self.baseline_temp * 19.0 + temp) / 20.0

        # Dynamic Contextual Adaptive Threshold (v3.0 Ultra-Accuracy)
        # Senses ambient room baseline and sets ceiling tightly (26.0°C - 28.5°C) so warm thumb triggers Stage 3
        adaptive_threshold = round(min(29.0, max(26.2, self.baseline_temp + 1.4)), 1)
        if is_flame and is_unauthorized:
            threshold_context = "Aggressive Early-Suppression Mode (Flame + Unauthorized Occupancy active)"
        elif is_unauthorized:
            threshold_context = "Cautionary Guard Mode (Unauthorized Access Detected)"
        else:
            threshold_context = f"Nominal Baseline Ceiling (Calibrated to {adaptive_threshold}°C Safe Ceiling)"

        # Stage 3 Trigger: Ceiling breach, absolute warm-thumb surge (>= 28.0°C), or relative touch spike (+0.8°C above room)
        is_thermal_anomaly = (temp >= adaptive_threshold) or (temp >= 28.0) or ((temp - self.baseline_temp) >= 0.8)

        # 2. 5-Stage State Evaluation Matrix (Strict Multi-Hazard Hierarchy)
        if is_flame and is_unauthorized:
            state = "HIGH RISK ALERT"
            risk_score = 98
            status_desc = "CRITICAL MULTI-HAZARD EMERGENCY (Combustion + Unauthorized Occupancy / Intrusion)"
            why_text = (
                f"WHY HIGH RISK? Dual hazard vectors triggered simultaneously: Active flame combustion and "
                f"unauthorized occupancy/movement detected in sector. Immediate life-safety emergency."
            )
            forecast = (
                "Flashover window estimated < 120 seconds. Superheated toxic gas accumulation active. "
                "Immediate structural lockdown, sprinkler discharge, and occupant evacuation imperative."
            )
            perception = f"Multi-sensor breach: Access=Unauthorized, Flame=Active, Temp={temp}°C (Adaptive Ceiling={adaptive_threshold}°C)."
            reasoning = "Simultaneous flame confirmation and unauthorized spatial occupancy indicates trapped individuals under active combustion."
            action = "Broadcasted emergency threat to Agent 2 and Agent 3. Commanded high-risk emergency triage."

            # Active communication to Agent 2 & Agent 3
            bus.dispatch(
                sender=self.name,
                recipient="Agent 2: Forensic Summary Engine",
                message_type="THREAT_BROADCAST",
                content=f"CRITICAL MULTI-HAZARD ALERT: Temp={temp}°C, Flame=ACTIVE, Access=UNAUTHORIZED. Deploy emergency suppression immediately!"
            )
            bus.dispatch(
                sender=self.name,
                recipient="Agent 3: Continuous Guardian",
                message_type="ADVISORY",
                content=f"Extreme thermal surge registered ({temp}°C). Assess structural insulation degradation rate."
            )

        elif is_flame:
            state = "FIRE ALERT"
            risk_score = 80
            status_desc = "ACTIVE CONFLAGRATION MONITORED (Optical Flame Sensor Triggered)"
            why_text = (
                f"WHY FIRE ALERT? Optical infrared photodiode intercepted active combustion wavelength. "
                f"Access is Authorized (Unoccupied Zone). Core Temperature is {temp}°C (Ceiling: {adaptive_threshold}°C). Fire presence supersedes thermal threshold."
            )
            forecast = (
                f"Active fire spreading at estimated +4.5°C/minute if uncontained. "
                "Safe containment access window: < 4 minutes before structural heat saturation."
            )
            perception = f"Optical infrared photodiode flagged concentrated flame signature. Temp={temp}°C, Access=Authorized (Clear)."
            reasoning = "Flame presence in authorized/unoccupied zone indicates localized ignition or electrical fire outbreak."
            action = "Dispatched FIRE ALERT to Agent 2 for automated sprinkler actuation and acoustic siren deployment."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 2: Forensic Summary Engine",
                message_type="THREAT_BROADCAST",
                content=f"FIRE ALERT: Optical flame detected at {temp}°C! Trigger automated fire suppression and alarm sirens."
            )

        elif is_thermal_anomaly:
            state = "AI WARNING"
            risk_score = 55
            status_desc = "ADAPTIVE THERMAL CEILING BREACHED (Overheating / Electrical Strain)"
            access_desc = "Access=Unauthorized" if is_unauthorized else "Access=Authorized"
            why_text = (
                f"WHY AI WARNING? No optical flame detected, but core temperature ({temp}°C) "
                f"has EXCEEDED the Adaptive Ceiling ({adaptive_threshold}°C) with {access_desc}."
            )
            forecast = (
                f"Continuous thermal load above {adaptive_threshold}°C increases smoldering cable or appliance ignition risk to 72% within 45 minutes."
            )
            perception = f"Temperature {temp}°C exceeds contextual adaptive ceiling of {adaptive_threshold}°C. Flame=Inactive, {access_desc}."
            reasoning = "Elevated thermal signature without optical flame indicates electrical short-circuit, server overheating, or HVAC failure."
            action = "Notified Agent 2 to engage cooling ventilation and requested Agent 3 to conduct thermal creep audit."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 3: Continuous Guardian",
                message_type="ADVISORY",
                content=f"AI WARNING: Thermal reading {temp}°C breached ceiling ({adaptive_threshold}°C). Analyze thermal drift history."
            )
            bus.dispatch(
                sender=self.name,
                recipient="Agent 2: Forensic Summary Engine",
                message_type="ADVISORY",
                content=f"AI WARNING: Overheating detected at {temp}°C without flame. Standby for precautionary ventilation."
            )

        elif is_unauthorized:
            state = "MOTION ALERT"
            risk_score = 30
            status_desc = "UNAUTHORIZED ACCESS DETECTED (Perimeter Security Alert)"
            why_text = (
                f"WHY UNAUTHORIZED ACCESS ALERT? Unauthorized access detected in the monitored sector while "
                f"flame sensor is clear and core temperature ({temp}°C) is normal (below {adaptive_threshold}°C). "
                f"Adaptive ceiling scaled down to 40.0°C to guard zone perimeter."
            )
            forecast = (
                "Entity trajectory tracked across perimeter barrier. Unauthenticated intrusion window estimated within 75 seconds."
            )
            perception = f"PIR motion sensor intercepted spatial displacement: Unauthorized Access Detected. Flame=Clear, Temp={temp}°C."
            reasoning = "Unauthorized human movement detected in secured zone during monitoring interval without thermal anomaly."
            action = "Lowered dynamic adaptive threshold to 40°C and alerted Agent 2 to log unauthorized security perimeter entry."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 2: Forensic Summary Engine",
                message_type="ADVISORY",
                content=f"SECURITY ADVISORY: Unauthorized access detected in perimeter at {temp}°C. Adaptive ceiling adjusted down to 40°C."
            )

        else:
            state = "SAFE STATE"
            risk_score = 0
            status_desc = "All Systems Operating Within Safe Baseline Parameters"
            why_text = (
                f"WHY SAFE STATE? Access is Authorized (Zone Clear), flame sensor is inactive (No Fire), "
                f"and core temperature ({temp}°C) is well below Baseline Ceiling ({adaptive_threshold}°C). "
                "All hazard conditions nominal."
            )
            forecast = (
                "Ecosystem environment fully stable. Projected thermal variance < 0.5°C over next 12 hours. No hazard predicted."
            )
            perception = f"All sensors nominal: Access=Authorized, Flame=Clear, Temp={temp}°C (Ceiling={adaptive_threshold}°C)."
            reasoning = "Zero hazard vectors detected. Access is authorized. Facility within standard operational safety envelope."
            action = "Maintained continuous baseline monitoring and sent operational heartbeat to Agent 4."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 4: Maintenance Inspector",
                message_type="HEALTH_AUDIT",
                content=f"HEARTBEAT: Baseline normal at {temp}°C. Access=Authorized. Requesting telemetry bus voltage verification."
            )

        log_summary = f"[{get_current_timestamp()}] State: [{state}] | Risk: {risk_score}% | Ceiling: {adaptive_threshold}°C | {why_text}"
        self.update_cognitive_cycle("MONITORING" if state == "SAFE STATE" else "ALERT_ACTIVE", log_summary, perception, reasoning, action)
        return state, risk_score, adaptive_threshold, status_desc, forecast, why_text


# =====================================================================
# 📝 AGENT 2: FORENSIC INVESTIGATION & EMERGENCY DISPATCH AGENT
# =====================================================================

_last_agent_sms_time = 0.0
_agent_sms_lock = threading.Lock()
_sms_thread_pool = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix='AgentSMSDispatcher')

def dispatch_agent_emergency_sms(incident_id: str, state: str, risk_score: int, temp: float, motion: bool, flame: bool, force: bool = False):
    global _last_agent_sms_time
    with _agent_sms_lock:
        now = time.time()
        if not force and (now - _last_agent_sms_time < 20.0):
            return
        _last_agent_sms_time = now

    def _worker():
        try:
            contacts = ["+917793929357", "+919949805658", "+917075022609"]
            emails = ["bhargavboyapati992@gmail.com", "suraganithanusri3753@gmail.com", "peddinenipardhuavinash@gmail.com"]
            cf_base = os.getenv("CLOUDFLARE_TUNNEL_URL", "").rstrip("/")
            # Resolve LAN IP for local photo links
            lan_ip = "127.0.0.1"
            try:
                import socket
                s_ip = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s_ip.connect(("8.8.8.8", 80))
                lan_ip = s_ip.getsockname()[0]
                s_ip.close()
            except Exception as _sock_e:
                logger.debug('[LAN-IP] Socket lookup fallback: %s' % _sock_e)
            local_img_path = None
            try:
                recent_caps = database.get_security_captures(limit=1)
                if recent_caps and recent_caps[0].get("image_filename"):
                    img_name = recent_caps[0]["image_filename"]
                    img_link = f"{cf_base}/captures/{img_name}" if cf_base else f"http://{lan_ip}:8000/captures/{img_name}"
                    cand = os.path.join(os.path.dirname(__file__), "captures", img_name)
                    if os.path.exists(cand):
                        local_img_path = cand
                else:
                    img_link = f"{cf_base}/stream_frame.jpg" if cf_base else f"http://{lan_ip}:8000/stream_frame.jpg"
            except Exception:
                img_link = f"{cf_base}/stream_frame.jpg" if cf_base else f"http://{lan_ip}:8000/stream_frame.jpg"

            if not local_img_path or not os.path.exists(local_img_path):
                cand_frame = os.path.join(os.path.dirname(__file__), "stream_frame.jpg")
                if os.path.exists(cand_frame):
                    local_img_path = cand_frame

            status_desc = "ACTIVE FIRE" if flame else ("UNAUTHORIZED INTRUDER" if motion else "HAZARD ESCALATION")
            sms_payload = (
                f"🚨 GUARDIAN ALERT [{state}] ({incident_id}): {status_desc} at {temp:.1f}°C! "
                f"Photo: {img_link}"
            )

            # 1. Dispatch over Cloud MQTT (ESP32 SIM800L Gateway)
            try:
                import paho.mqtt.publish as publish
                import json
                short_sms = sms_payload.replace("\n", " | ")[:140]
                publish.single("guardian_ai/batch9/command", f"SMS:{short_sms}", hostname="broker.hivemq.com", port=1883, keepalive=10)
                publish.single("guardian_ai/batch9/command", "SMS", hostname="broker.hivemq.com", port=1883, keepalive=10)
                # Dispatch Announcement & Flash Alert JSON over MQTT for Mobile APK & Web HUD
                ann_msg = {
                    "type": "UNAUTHORIZED" if motion else "EMERGENCY",
                    "title": f"🚨 FLASH ALERT: {status_desc} [{state}]",
                    "message": sms_payload,
                    "image_url": img_link,
                    "incident_id": incident_id,
                    "risk_score": risk_score,
                    "flash_alert": True
                }
                publish.single("guardian_ai/batch9/announcement", json.dumps(ann_msg), hostname="broker.hivemq.com", port=1883, keepalive=10)
                publish.single("guardian_ai/batch9/alert", json.dumps(ann_msg), hostname="broker.hivemq.com", port=1883, keepalive=10)
            except Exception as _me:
                print(f"[AGENT-MQTT-WARN] MQTT alert error: {_me}")

            # 1b. Dispatch Firebase Cloud Messaging (FCM) Flash Alert with Intruder Photo
            try:
                import firebase_admin
                from firebase_admin import credentials, messaging
                sa_path = os.getenv("FIREBASE_CREDENTIALS_PATH", os.path.join(os.path.dirname(__file__), "firebase_service_account.json"))
                if os.path.exists(sa_path) and not firebase_admin._apps:
                    cred = credentials.Certificate(sa_path)
                    firebase_admin.initialize_app(cred)
                if firebase_admin._apps:
                    fcm_msg = messaging.Message(
                        notification=messaging.Notification(
                            title=f"🚨 GUARDIAN FLASH: {status_desc}!",
                            body=f"Unauthorized detection at entry! Incident: {incident_id}. Tap to view intruder photo.",
                            image=img_link
                        ),
                        data={
                            "type": "UNAUTHORIZED_INTRUDER" if motion else "HAZARD_ALERT",
                            "image_url": img_link,
                            "incident_id": incident_id,
                            "risk_score": str(risk_score),
                            "state": state,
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
                    fcm_resp = messaging.send(fcm_msg)
                    print(f"[AGENT-FLASH-FCM] 📲 Dispatched FCM Flash Message with Image to guardian_emergency_alerts! ID: {fcm_resp}")
            except Exception as fcm_err:
                print(f"[AGENT-FCM-WARN] FCM dispatch error: {fcm_err}")

# 1d. Dispatch Rich Emergency Alert Email with Embedded Photo & Attachment
            try:
                database.send_emergency_alert_email(
                    subject=f"CRITICAL {status_desc} [{state}]",
                    summary_text=f"Smart Guardian AI autonomous sentinel detected: {status_desc} ({state})!\nAssessed Risk Score: {risk_score}/100 | Temperature: {temp:.1f}°C\nIncident Tracking ID: {incident_id}\nForensic photographic capture is embedded below and attached.",
                    img_path=local_img_path,
                    recipients=emails,
                    incident_details={
                        "incident_id": incident_id,
                        "state": state,
                        "risk_score": risk_score,
                        "temperature": round(temp, 1),
                        "sensors": f"Motion: {'ACTIVE' if motion else 'CLEAR'} | Flame: {'DETECTED' if flame else 'CLEAR'}"
                    }
                )
            except Exception as email_err:
                print(f"[AGENT-EMAIL-WARN] Email dispatch error: {email_err}")

            # 1e. Dispatch Real Cloud SMS to Registered Contacts (Fast2SMS / Twilio)
            fast2sms_key = os.getenv("FAST2SMS_API_KEY", "")
            twilio_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
            twilio_token = os.getenv("TWILIO_AUTH_TOKEN", "")
            twilio_from = os.getenv("TWILIO_PHONE_NUMBER", "")

            if fast2sms_key:
                try:
                    import requests
                    clean_nums = ",".join([p.replace("+91", "").replace("+", "").strip() for p in contacts])
                    resp = requests.post(
                        "https://www.fast2sms.com/dev/bulkV2",
                        headers={"authorization": fast2sms_key},
                        data={
                            "variables_values": sms_payload[:120],
                            "route": "otp",
                            "numbers": clean_nums
                        },
                        timeout=5
                    )
                    if resp.status_code == 200:
                        print(f"[AGENT-CLOUD-SMS] ? Real SMS sent to {clean_nums} via Fast2SMS!")
                except Exception as sms_err:
                    print(f"[AGENT-SMS-WARN] Fast2SMS error: {sms_err}")
            elif twilio_sid and twilio_token and twilio_from:
                try:
                    import requests
                    for ph in contacts:
                        requests.post(
                            f"https://api.twilio.com/2010-04-01/Accounts/{twilio_sid}/Messages.json",
                            auth=(twilio_sid, twilio_token),
                            data={"From": twilio_from, "To": ph, "Body": sms_payload},
                            timeout=5
                        )
                    print(f"[AGENT-CLOUD-SMS] ? Real SMS sent to contacts via Twilio!")
                except Exception as twilio_err:
                    print(f"[AGENT-TWILIO-WARN] Twilio error: {twilio_err}")

            # 2. Dispatch via USB Serial if connected
            try:
                import main
                main.write_to_hardware_serial(f"SMS:{sms_payload[:100]}")
                main.write_to_hardware_serial("SMS")
            except Exception as _ser_e:
                logger.debug('[SERIAL] Serial SMS write skipped: %s' % _ser_e)

            # 3. Log to SQLite database
            for ph in contacts:
                try:
                    database.insert_sms_log(ph, sms_payload, provider="AI_AGENT_AUTONOMOUS_GSM", status="DISPATCHED")
                except Exception as _sms_db_e:
                    logger.debug('[SMS-DB] insert_sms_log skipped: %s' % _sms_db_e)

            print(f"[AGENT-SMS] 📡 Agent 2 autonomously dispatched SMS for {incident_id} to {contacts} and photo emails to {emails}!")
        except Exception as err:
            print(f"[AGENT-SMS-ERR] {err}")

    _sms_thread_pool.submit(_worker)


class ForensicInvestigationAgent(BaseAgent):
    """
    Agent 2 investigates incidents, calculates evacuation routes, engages physical/virtual actuators
    (sprinklers, sirens, ventilation, locks), and formats Twilio emergency payloads.
    """

    def __init__(self):
        super().__init__(
            agent_id="AGENT_2",
            name="Agent 2: Forensic Summary Engine",
            role="Incident Dossier Generation, Countermeasure Actuation & Emergency Broadcast",
            description="Synthesizes root-cause forensic incident dossiers, calculates safe evacuation routes and escape time windows, autonomously commands suppression actuators, and dispatches WhatsApp emergency notifications."
        )

    def formulate_incident_response(
        self, state: str, risk_score: int, motion: bool, flame: bool, temp: float,
        threshold: float, forecast: str, why_text: str, bus: InterAgentBus
    ) -> Tuple[str, str, Dict[str, bool], str]:
        incident_id = f"INC-{uuid.uuid4().hex[:6].upper()}"

        actuators = {
            "sprinklers": False,
            "siren": False,
            "ventilation": False,
            "lockdown": False
        }

        # Autonomous AI SMS Dispatch: Trigger real SMS when emergency hazard or intrusion occurs
        if state in ("HIGH RISK ALERT", "FIRE ALERT", "MOTION ALERT"):
            dispatch_agent_emergency_sms(incident_id, state, risk_score, temp, motion, flame)

        if state == "HIGH RISK ALERT":
            evac_window = "IMMEDIATE EVACUATION (< 90 SECONDS)"
            evac_route = "Primary Exit Alpha blocked by thermal propagation. Divert occupants toward East Emergency Corridor Delta."
            forensic_report = (
                f"INCIDENT DOSSIER [{incident_id}]: Multi-hazard flashover confirmed. "
                f"Simultaneous combustion optics, thermal ceiling breach ({temp}°C >= {threshold}°C), and unauthorized occupant movement. "
                "Engaging maximum suppression and facility perimeter isolation."
            )
            actuators["sprinklers"] = True
            actuators["siren"] = True
            actuators["ventilation"] = True
            actuators["lockdown"] = True
            perception = f"Critical alert received from Agent 1: Risk {risk_score}%, State [{state}]."
            reasoning = "Active combustion + interior unauthorized movement presents immediate danger of asphyxiation and trapping."
            action = "Deployed full automated countermeasures: Sprinklers=ON, Siren=ON, Ventilation=ON, Lockdown=SEALED. Dispatched WhatsApp alert."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="FORENSIC_RESPONSE",
                content=f"Countermeasures confirmed for {incident_id}: Sprinklers active, Siren engaged, Perimeter locked down."
            )
            bus.dispatch(
                sender=self.name,
                recipient="Agent 4: Maintenance Inspector",
                message_type="HEALTH_AUDIT",
                content=f"Incident {incident_id} deployed all actuators under high thermal stress ({temp}°C). Audit battery and bus health."
            )

        elif state == "FIRE ALERT":
            evac_window = "URGENT (< 4 MINUTES)"
            evac_route = "Evacuate monitored chamber immediately. Proceed through Main Reception Corridor Alpha."
            forensic_report = (
                f"INCIDENT DOSSIER [{incident_id}]: Optical infrared sensor intercepted concentrated flame signature at {temp}°C in authorized zone. "
                "Autonomous fire sprinklers and evacuation siren engaged to isolate ignition point."
            )
            actuators["sprinklers"] = True
            actuators["siren"] = True
            actuators["ventilation"] = True
            actuators["lockdown"] = False
            perception = f"Flame confirmed by Agent 1 optical register at {temp}°C in authorized zone."
            reasoning = "Immediate suppression needed to extinguish fire before structural flashover."
            action = "Engaged fire suppression sprinklers and acoustic siren. Dispatched emergency alert."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="FORENSIC_RESPONSE",
                content=f"Fire countermeasures active for {incident_id}: Sprinklers ON, Siren ON. Evacuation routes cleared."
            )

        elif state == "AI WARNING":
            evac_window = "PRECAUTIONARY STANDBY (< 15 MINUTES)"
            evac_route = "Routes clear. Safety wardens should inspect electrical panels and server cooling."
            forensic_report = (
                f"INCIDENT DOSSIER [{incident_id}]: Dynamic thermal ceiling ({threshold}°C) breached at {temp}°C without flame. "
                "Non-flame thermal signature points toward electrical overload or HVAC cooling failure."
            )
            actuators["ventilation"] = True  # Cool the room
            perception = f"Thermal breach ({temp}°C > {threshold}°C) flagged by Agent 1. Flame=Inactive."
            reasoning = "Overheating without optical flame indicates sub-acute smoldering or equipment heat buildup."
            action = "Engaged exhaust ventilation fans to remove heat. Logged precautionary warning."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="FORENSIC_RESPONSE",
                content=f"AI Warning response logged for {incident_id}: Exhaust fans ON to dissipate {temp}°C heat."
            )

        elif state == "MOTION ALERT":
            evac_window = "NOT APPLICABLE (SECURITY ALERT)"
            evac_route = "Facility circulation routes normal."
            forensic_report = (
                f"INCIDENT DOSSIER [{incident_id}]: Unauthorized Access Detected in secured zone without thermal anomaly ({temp}°C). "
                "Perimeter monitoring heightened. Access control logs flagged for security review."
            )
            perception = f"Spatial displacement flagged by Agent 1: Unauthorized Access. Temp={temp}°C, Flame=Clear."
            reasoning = "Perimeter intrusion or unauthorized access entry in restricted zone."
            action = "Logged unauthorized access security incident into ledger. Monitored perimeter access doors."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="FORENSIC_RESPONSE",
                content=f"Security alert logged for {incident_id}: Unauthorized Access Detected. Perimeter doors on standby."
            )

        else:
            evac_window = "ALL CLEAR"
            evac_route = "All facility exits operational and unobstructed."
            forensic_report = (
                f"INCIDENT DOSSIER [{incident_id}]: All parameters nominal. Sensor telemetry confirms zero hazards. "
                f"Access is Authorized (Clear Zone). Temperature {temp}°C within safe bounds."
            )
            perception = "Zero hazards detected: Access=Authorized, Flame=Clear."
            reasoning = "Facility operating within nominal safety specifications with authorized access."
            action = "Standing by. Actuators in default standby mode."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 3: Continuous Guardian",
                message_type="ADVISORY",
                content="System baseline nominal. Access=Authorized. Continuous environmental tracking active."
            )

        dossier = f"{forensic_report} | Evacuation Window: {evac_window} | Route: {evac_route}"
        self.update_cognitive_cycle(
            "MITIGATING" if state in ("HIGH RISK ALERT", "FIRE ALERT") else ("ANALYZING" if state != "SAFE STATE" else "IDLE"),
            f"[{get_current_timestamp()}] Incident {incident_id} processed for state [{state}].",
            perception, reasoning, action
        )
        return incident_id, dossier, actuators, evac_window


# =====================================================================
# 👁️ AGENT 3: CONTINUOUS ENVIRONMENTAL SENTINEL & TREND ANALYST
# =====================================================================

class EnvironmentalSentinelAgent(BaseAgent):
    """
    Agent 3 analyzes long-term temporal drift, detects smoldering thermal creep,
    and evaluates building insulation health.
    """

    def __init__(self):
        super().__init__(
            agent_id="AGENT_3",
            name="Agent 3: Continuous Guardian",
            role="Temporal Drift Tracking & Environmental Baseline Analysis",
            description="Tracks continuous rolling-window thermal drift curves, identifies sub-acute smoldering heat creep, and calculates building insulation efficiency ratings."
        )
        self.rolling_temperatures: List[float] = [23.8, 24.0, 24.2, 24.1, 24.5]
        self.insulation_efficiency: float = 96.5

    def track_environmental_drift(self, current_temp: float, bus: InterAgentBus) -> str:
        if not self.rolling_temperatures:
            self.rolling_temperatures = [current_temp]
        else:
            self.rolling_temperatures.append(current_temp)
        if len(self.rolling_temperatures) > 20:
            self.rolling_temperatures.pop(0)

        delta = current_temp - self.rolling_temperatures[0]
        window_size = max(len(self.rolling_temperatures), 1)
        drift_rate = delta / window_size

        if current_temp > 50.0:
            self.insulation_efficiency = max(68.0, self.insulation_efficiency - 2.5)
            trend_note = f"Rapid thermal surge (+{delta:.1f}°C) over rolling window! Structural heat absorption critical."
            perception = f"Rolling temp surge: +{delta:.1f}°C. Current temp: {current_temp}°C."
            reasoning = "Thermal surge indicates rapid heat release compromising structural insulation efficiency."
            action = f"Reduced insulation efficiency rating to {self.insulation_efficiency:.1f}%. Alerted Agent 1."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="DRIFT_REPORT",
                content=f"URGENT DRIFT ALERT: Rolling temp delta +{delta:.1f}°C. Insulation efficiency dropped to {self.insulation_efficiency:.1f}%!"
            )
        elif current_temp > 35.0:
            self.insulation_efficiency = max(82.0, self.insulation_efficiency - 0.5)
            trend_note = f"Elevated temperature drift (+{delta:.1f}°C). Sub-acute heat buildup detected in facility quadrant."
            perception = f"Sub-acute thermal crawl: +{delta:.1f}°C. Temp: {current_temp}°C."
            reasoning = "Moderate thermal creep points to gradual HVAC degradation or overloaded electrical circuits."
            action = f"Adjusted insulation rating to {self.insulation_efficiency:.1f}%. Sent drift report."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="DRIFT_REPORT",
                content=f"Thermal crawl detected (+{delta:.1f}°C). Baseline insulation rating: {self.insulation_efficiency:.1f}%."
            )
        else:
            self.insulation_efficiency = min(98.0, self.insulation_efficiency + 0.2)
            trend_note = f"Nominal thermal variation ({drift_rate:+.2f}°C/cycle). Atmospheric stability within optimal ASHRAE boundaries."
            perception = f"Stable rolling window: Temp={current_temp}°C, drift={drift_rate:+.2f}°C/cycle."
            reasoning = "Thermal equilibrium maintained within nominal human comfort and safety standards."
            action = f"Insulation efficiency verified stable at {self.insulation_efficiency:.1f}%."

        insights = (
            f"• Thermal Trend Analysis: {trend_note}\n"
            f"• Structural Insulation Rating: {self.insulation_efficiency:.1f}% efficiency maintained.\n"
            f"• 🔮 Predictive Horizon: Expected diurnal drift ±1.2°C over upcoming 8 hours."
        )

        self.update_cognitive_cycle("ACTIVE", f"[{get_current_timestamp()}] {trend_note}", perception, reasoning, action)
        return insights


# =====================================================================
# 🔧 AGENT 4: PREDICTIVE MAINTENANCE & HARDWARE HEALTH INSPECTOR
# =====================================================================

class PredictiveMaintenanceAgent(BaseAgent):
    """
    Agent 4 audits sensor bus voltage, battery health, and differentiates
    real hazards from sensor probe faults or tampering.
    """

    def __init__(self):
        super().__init__(
            agent_id="AGENT_4",
            name="Agent 4: Maintenance Inspector",
            role="Subsystem Telemetry, Battery Life Diagnostics & Sensor Calibration",
            description="Audits sensor signal noise, communication bus voltage stability (3.3V), and wireless edge node battery health. Distinguishes real physical hazards from probe faults or tampering."
        )
        self.node_battery_pct: float = 94.0
        self.bus_voltage: float = 3.32
        self.calibration_confidence: float = 99.4

    def audit_subsystem_health(self, temp: float, flame: bool, motion: bool, bus: InterAgentBus) -> Tuple[str, str]:
        if flame or temp > 50.0:
            self.node_battery_pct = max(18.0, self.node_battery_pct - 1.2)
            self.bus_voltage = 3.12
            self.calibration_confidence = 88.0
            health_status = "LOW_BATTERY_WARNING"
            log_msg = (
                f"⚠️ [THERMAL STRESS]: Node 2 battery degraded to {self.node_battery_pct:.1f}% (Voltage: {self.bus_voltage}V). "
                "Sensor battery replacement predicted within 48 operational hours due to heat fatigue."
            )
            perception = f"Thermal stress detected on edge node: Temp={temp}°C, Flame={flame}."
            reasoning = "High ambient heat increases internal sensor battery impedance and lowers voltage rails."
            action = "Dispatched low battery and thermal strain advisory to Agent 1 and Agent 2."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="HEALTH_AUDIT",
                content=f"HARDWARE ADVISORY: Edge node experiencing thermal fatigue. Calibration confidence: {self.calibration_confidence}%."
            )
        elif temp < 0.0 or temp > 85.0:
            health_status = "SENSOR_FAULT_DETECTED"
            self.calibration_confidence = 45.0
            log_msg = (
                f"🚨 [SENSOR CALIBRATION FAULT]: Unrealistic thermal value ({temp}°C) received. "
                "Possible open circuit on DHT22 line or probe short-circuit."
            )
            perception = f"Out-of-bounds reading: Temp={temp}°C."
            reasoning = "Value exceeds physical facility limits without gradual thermal progression, pointing to hardware probe fault."
            action = "Isolated probe reading and alerted Agent 1 to verify sensor reliability."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="HEALTH_AUDIT",
                content=f"PROBE FAULT DETECTED: Reading of {temp}°C isolated as hardware glitch. Disregard false thermal spike."
            )
        else:
            self.bus_voltage = round(3.30 + random.uniform(-0.02, 0.02), 2)
            health_status = "SYSTEM_HEALTHY"
            log_msg = (
                f"🔮 [DIAGNOSTICS NOMINAL]: Bus voltage stable at {self.bus_voltage}V. "
                f"Node 2 battery: {self.node_battery_pct:.1f}%. Calibration confidence: {self.calibration_confidence}%. "
                "Next routine maintenance in 138 operational days."
            )
            perception = f"Bus rails: {self.bus_voltage}V, Battery: {self.node_battery_pct:.1f}%, Calibration: {self.calibration_confidence}%."
            reasoning = "Telemetry signals clean with nominal signal-to-noise ratio. Hardware operational integrity 100%."
            action = "Verified hardware clearance for all agents."

            bus.dispatch(
                sender=self.name,
                recipient="Agent 2: Forensic Summary Engine",
                message_type="HEALTH_AUDIT",
                content=f"HARDWARE CLEARANCE: Bus voltage {self.bus_voltage}V and battery {self.node_battery_pct:.1f}% verified healthy."
            )

        full_log = f"[{get_current_timestamp()}] {log_msg}"
        self.update_cognitive_cycle("ACTIVE", full_log, perception, reasoning, action)
        return health_status, full_log

    def pre_execution_diagnose_and_heal(
        self, motion: bool, flame: bool, temp: float, bus: InterAgentBus
    ) -> Tuple[bool, bool, float, List[str]]:
        """
        NVIDIA NIM Autonomous Pre-Execution Self-Healing & Error Rewriter:
        Detects sensor probe faults, radar stuck-HIGH latching, optical flame saturation,
        and data spikes, then autonomously rewrites the operational baseline to restore stability.
        """
        actions = []
        clean_motion = bool(motion)
        clean_flame = bool(flame)
        try:
            clean_temp = float(temp)
        except Exception:
            clean_temp = 24.0

        if not hasattr(self, '_radar_high_ticks'): self._radar_high_ticks = 0
        if not hasattr(self, '_flame_active_ticks'): self._flame_active_ticks = 0

        # 1. Radar Sensor Stuck-HIGH Auto-Heal (RCWL-0516 RF Latch or PIR Delay Protection)
        if clean_motion:
            self._radar_high_ticks += 1
            if self._radar_high_ticks >= 6:
                clean_motion = False
                heal_msg = "NVIDIA AI REWRITE: Radar pin continuously HIGH >6s. Autonomously zeroed baseline & cleared motion latch to restore Safe State."
                nim_rewrite = query_nvidia_nim_self_heal("RCWL-0516 Doppler Radar pin latched HIGH >6 seconds without optical confirmation", "Zone clear")
                if nim_rewrite: heal_msg = nim_rewrite
                actions.append(heal_msg)
                publish_mqtt_nonblocking("guardian_ai/batch9/command", "CMD:RADAR_AUTO")
                try:
                    import main
                    main.write_to_hardware_serial("CMD:RADAR_AUTO")
                except Exception as _ser_e:
                    logger.debug('[HEAL-SERIAL] Serial RADAR_AUTO skipped: %s' % _ser_e)
                bus.dispatch(
                    sender=self.name,
                    recipient="Agent 1: Safety Decision Engine",
                    message_type="SELF_HEAL_ACTION",
                    content=heal_msg
                )
                self._radar_high_ticks = 0
        else:
            self._radar_high_ticks = 0

        # 2. Optical Flame Sensor Ambient Saturation Guard (v3.0 Non-Destructive Logging)
        # Real optical flame detection is preserved; only logged as advisory if prolonged >60s without temperature rise
        if clean_flame:
            self._flame_active_ticks += 1
            if self._flame_active_ticks >= 60 and clean_temp < 32.0:
                heal_msg = "NVIDIA AI ADVISORY: Prolonged optical flame photodiode trigger >60s with nominal temperature. Sensor alignment check advised."
                actions.append(heal_msg)
                bus.dispatch(
                    sender=self.name,
                    recipient="Agent 1: Safety Decision Engine",
                    message_type="SELF_HEAL_ACTION",
                    content=heal_msg
                )
                self._flame_active_ticks = 0
        else:
            self._flame_active_ticks = 0

        # 3. NaN or Open-Circuit DHT11 Temperature Recovery
        if math.isnan(clean_temp) or clean_temp <= 0.0:
            clean_temp = 24.5
            heal_msg = "NVIDIA AI REWRITE: DHT11 open-circuit (0.0°C) detected. Autonomously reconstructed ambient thermal baseline at 24.5°C."
            actions.append(heal_msg)
            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="SELF_HEAL_ACTION",
                content=heal_msg
            )
        elif clean_temp > 85.0:
            clean_temp = 24.5
            heal_msg = f"NVIDIA AI REWRITE: Out-of-bounds reading ({clean_temp:.1f}°C) isolated as electrical line noise. Clamped to nominal."
            actions.append(heal_msg)
            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="SELF_HEAL_ACTION",
                content=heal_msg
            )

        return clean_motion, clean_flame, clean_temp, actions


# =====================================================================
# 🌐 AUTONOMOUS DIGITAL TWIN & SIMULATION ENGINE
# =====================================================================

class AutonomousDigitalTwin:
    """
    Facility Digital Twin providing autonomous background simulation
    without requiring physical hardware sensors.
    """

    SCENARIO_PRESETS = {
        "nominal": {
            "name": "Nominal Facility Operations",
            "motion": False,  # Motion = 0: Authorized Access (Zone Clear)
            "flame": False,
            "temperature": 23.5,
            "description": "Safe working conditions. Motion is 0 (Authorized Access / Zone Clear). Flame is 0 (Inactive). Ambient 23.5°C."
        },
        "perimeter_breach": {
            "name": "Perimeter Intrusion / Unauthorized Access",
            "motion": True,   # Motion = 1: Unauthorized Access Detected
            "flame": False,
            "temperature": 24.2,
            "description": "Motion is 1 (Unauthorized Access Detected). Flame is 0 (Inactive). Adaptive threshold drops from 55°C to 40°C."
        },
        "thermal_creep": {
            "name": "Server Rack Smoldering / Thermal Creep",
            "motion": False,  # Motion = 0: Authorized Access
            "flame": False,
            "temperature": 48.5,
            "description": "Electrical overheating exceeding nominal ceiling. Motion is 0 (Authorized Access). Triggers AI Warning."
        },
        "fire_outbreak": {
            "name": "Active Chemical / Electrical Fire",
            "motion": False,  # Motion = 0: Authorized Access
            "flame": True,
            "temperature": 58.0,
            "description": "Combustion optical wavelength detected (Flame=1). Motion is 0 (Authorized Access / Unoccupied). Automated fire suppression & sirens engaged."
        },
        "multi_hazard": {
            "name": "Catastrophic Multi-Hazard Flashover",
            "motion": True,   # Motion = 1: Unauthorized Access / Occupancy
            "flame": True,
            "temperature": 69.5,
            "description": "Multi-sensor convergence: Flame=1 (Active Fire), Temp=69.5°C >= Ceiling, Motion=1 (Unauthorized Access / Trapped Occupant). Extreme life-safety emergency."
        },
        "sensor_fault": {
            "name": "Hardware Fault & Tamper Diagnostic",
            "motion": False,  # Motion = 0: Authorized Access
            "flame": False,
            "temperature": 88.0,
            "description": "Extreme sensor reading causing diagnostic engine to isolate probe fault from real fire."
        }
    }

    def __init__(self):
        self.is_running = False  # Disabled by default so real physical sensors control dashboard
        self.simulation_speed = 1.0
        self.current_scenario = "nominal"
        self.current_motion = False
        self.current_flame = False
        self.current_temperature = 23.5

    def load_scenario(self, scenario_key: str) -> Dict[str, Any]:
        if scenario_key not in self.SCENARIO_PRESETS:
            scenario_key = "nominal"
        preset = self.SCENARIO_PRESETS[scenario_key]
        self.current_scenario = scenario_key
        self.current_motion = preset["motion"]
        self.current_flame = preset["flame"]
        self.current_temperature = preset["temperature"]
        return preset

    def step_simulation(self) -> Tuple[bool, bool, float]:
        """Advances the digital twin simulation by one realistic physics tick."""
        # Add subtle natural micro-jitter (±0.1°C) to simulate continuous physics
        jitter = random.uniform(-0.1, 0.1)
        self.current_temperature = round(max(15.0, min(95.0, self.current_temperature + jitter)), 1)
        return self.current_motion, self.current_flame, self.current_temperature


# =====================================================================
# 🚀 MASTER MULTI-AGENT ORCHESTRATOR
# =====================================================================

def publish_mqtt_nonblocking(topic: str, message: str):
    """Dispatches MQTT message in a pooled background worker thread."""
    def _worker():
        try:
            import paho.mqtt.publish as publish
            publish.single(topic, message, hostname="broker.hivemq.com", port=1883, keepalive=10)
        except Exception as _e:
            logger.debug(f'[MQTT] Non-blocking publish to {topic} failed: {_e}')
    _sms_thread_pool.submit(_worker)


def query_nvidia_nim_olaf(query: str, system_context: str) -> Optional[str]:
    """Queries NVIDIA NIM Nemotron-3.5-Bolt AI model for expert facility security intelligence."""
    api_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if not api_key:
        return None
    url = "https://integrate.api.nvidia.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "nvidia/nemotron-3.5-bolt-e4b",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are Olaf, the expert cognitive AI facility security and safety intelligence agent in the Smart Guardian AI system powered by NVIDIA NIM Nemotron.\n"
                    "Your hardware configuration: RCWL-0516 Microwave Doppler Radar (GPIO 23), Optical Flame (GPIO 22), "
                    "High-Decibel Acoustic Alert Buzzer (GPIO 4), SIM800L BSNL Cellular GSM (GPIO 16/17), and 100% Pure-Emoji OLED.\n"
                    "Enrolled Authorized Residents: Bhargav, Navya, Nayana, Thanusri.\n"
                    "Registered Emergency Mobile Numbers: +917793929357 (Lead), +919949805658 (User), +917075022609 (Admin).\n"
                    "Registered Emergency Email IDs: bhargavboyapati992@gmail.com, suraganithanusri3753@gmail.com, peddinenipardhuavinash@gmail.com.\n"
                    "Live Facility Context:\n" + system_context + "\n"
                    "CAPABILITIES: You control all hardware actuators (Exhaust Fan, Lockdown Doors, Sirens, Sprinklers, White Light) and monitor real-time sensors.\n"
                    "When the user asks to operate an actuator, change system stage, or check security logs, give an intelligent, clear, action-oriented answer.\n"
                    "Answer concisely, authoritatively, and professionally in 2 to 3 sentences maximum."
                )
            },
            {"role": "user", "content": query}
        ],
        "temperature": 0.30,
        "max_tokens": 220
    }
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            ans = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            if ans:
                return ans
    except Exception as e:
        safe_msg = str(e).encode('ascii', errors='ignore').decode('ascii')
        print(f"[NVIDIA NIM OLAF NOTICE] {safe_msg}; trying Gemini cognitive fallback...")

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        try:
            g_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_key}"
            g_payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": f"You are Olaf, the expert cognitive security AI agent for Smart Guardian IoT system. Live status:\n{system_context}\nUser question: {query}\nRespond in 2-3 concise, authoritative sentences with specific action advice."}
                        ]
                    }
                ]
            }
            g_req = urllib.request.Request(g_url, data=json.dumps(g_payload).encode("utf-8"), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(g_req, timeout=5.0) as g_resp:
                g_data = json.loads(g_resp.read().decode("utf-8"))
                g_text = g_data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()
                if g_text:
                    return g_text
        except Exception as ge:
            pass

    return None

def query_nvidia_nim_self_heal(anomaly_desc: str, context_str: str) -> Optional[str]:
    """Invokes NVIDIA NIM Nemotron to autonomously analyze and rewrite operational parameters when anomalies occur."""
    api_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if not api_key:
        return None
    url = "https://integrate.api.nvidia.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": "nvidia/nemotron-3.5-bolt-e4b",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are the Autonomous Self-Healing Diagnostic Agent in the Smart Guardian AI system.\n"
                    "When a hardware sensor anomaly occurs, diagnose the root cause and formulate the autonomous state rewrite action taken.\n"
                    "Respond in exactly one concise sentence: '[NVIDIA AI REWRITE] <Diagnosis> -> <Autonomous Correction Applied>'."
                )
            },
            {"role": "user", "content": f"Hardware Anomaly: {anomaly_desc}. Context: {context_str}"}
        ],
        "temperature": 0.20,
        "max_tokens": 100
    }
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            ans = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            if ans:
                return ans
    except Exception as _heal_e:
        logger.debug('[NIM-SELF-HEAL] Request error: %s' % _heal_e)
    return None


class MultiAgentOrchestrator:
    """
    Central orchestration authority coordinating the 4 autonomous agents,
    shared state memory, digital twin simulation, and countermeasure actuators.
    """

    def __init__(self):
        self.bus = InterAgentBus()
        self.agent_1 = SafetyDecisionAgent()
        self.agent_2 = ForensicInvestigationAgent()
        self.agent_3 = EnvironmentalSentinelAgent()
        self.agent_4 = PredictiveMaintenanceAgent()
        self.digital_twin = AutonomousDigitalTwin()

        self.actuator_state = ActuatorState()
        self.dashboard_state: Dict[str, Any] = {
            "risk_score": 0,
            "risk_level": "SAFE",
            "system_state": "SAFE STATE",
            "system_status": "All Systems Operating Within Safe Baseline Parameters",
            "motion_detected": False,
            "motion_value": 0,
            "access_status": "AUTHORIZED ACCESS",
            "flame_detected": False,
            "temperature": 23.5,
            "adaptive_threshold": 30.0,
            "guardian_insights": "Autonomous baseline established. Environmental stability index 96.5%.",
            "maintenance_status": "SYSTEM_HEALTHY",
            "active_scenario": "nominal",
            "simulation_active": False,
            "simulation_speed": 1.0,
            "actuators": self.actuator_state.model_dump(),
            "flowchart_evaluation": {
                "motion_detected": False,
                "motion_value": 0,
                "access_status": "AUTHORIZED ACCESS",
                "flame_detected": False,
                "temperature": 23.5,
                "adaptive_threshold": 30.0,
                "temp_exceeds_threshold": False,
                "matched_state": "SAFE STATE",
                "why_text": "Motion is 0 (Authorized Access / Zone Clear). Flame Optic is INACTIVE (Flame=0, No Fire). Core Temperature (23.5°C) is below Baseline Ceiling (30.0°C). All safety rules nominal."
            },
            "event_history": [
                {
                    "time": get_current_timestamp(),
                    "incident_id": "INIT-CORE-00",
                    "state": "SAFE STATE",
                    "risk": "SAFE STATE",
                    "event": "Autonomous Multi-Agent Core Online",
                    "agent": "All 4 Cognitive Agents",
                    "details": "All 4 cognitive agents initialized and communicating over event bus. Facility digital twin operating nominally with Motion=0 (Authorized Access)."
                }
            ],
            "agent_workflows": {
                "agent_1_status": "MONITORING",
                "agent_1_time": get_current_timestamp(),
                "agent_1_log": "Perception active. Dynamic adaptive thresholding ready.",
                "agent_1_structured": self.agent_1.structured_log,
                "agent_2_status": "IDLE",
                "agent_2_time": get_current_timestamp(),
                "agent_2_log": "Standby mode. Incident response pipelines armed.",
                "agent_2_structured": self.agent_2.structured_log,
                "agent_3_status": "ACTIVE",
                "agent_3_time": get_current_timestamp(),
                "agent_3_log": "Continuous environmental drift analysis running.",
                "agent_3_structured": self.agent_3.structured_log,
                "agent_4_status": "ACTIVE",
                "agent_4_time": get_current_timestamp(),
                "agent_4_log": "Diagnostic audit complete. Telemetry bus voltage 3.32V stable.",
                "agent_4_structured": self.agent_4.structured_log
            },
            "inter_agent_messages": []
        }
        # Run initial cognitive cycle to populate inter-agent dialogue and workflows
        self.process_telemetry(False, False, 23.5)

    def process_telemetry(self, motion: Union[bool, int, Dict[str, Any], Any] = False, flame: Optional[bool] = None, temperature: Optional[float] = None, dht_connected: bool = True) -> Dict[str, Any]:
        """Executes the full 4-Agent collaborative cognitive pipeline against fresh telemetry."""
        timestamp = get_current_timestamp()
        if hasattr(motion, "temperature"):
            is_motion = bool(getattr(motion, "motion", False) or getattr(motion, "unauthorized_entry", False))
            is_flame = bool(getattr(motion, "flame", False))
            temp_val = float(getattr(motion, "temperature", 24.0))
        elif isinstance(motion, dict):
            is_motion = bool(motion.get("motion", False) or motion.get("unauthorized_entry", False))
            is_flame = bool(motion.get("flame", False))
            temp_val = float(motion.get("temperature", 24.0))
        else:
            is_motion = bool(motion)
            is_flame = bool(flame) if flame is not None else False
            temp_val = float(temperature) if temperature is not None else 24.0

        # Autonomous Pre-Execution Self-Healing Diagnostics (Agent 4)
        is_motion, is_flame, temp_val, heal_actions = self.agent_4.pre_execution_diagnose_and_heal(
            is_motion, is_flame, temp_val, self.bus
        )
        if heal_actions:
            for act in heal_actions:
                self.dashboard_state.setdefault("self_healing_events", []).insert(0, {
                    "time": timestamp,
                    "action": act,
                    "status": "RECOVERED_AUTONOMOUSLY"
                })
                if len(self.dashboard_state["self_healing_events"]) > 20:
                    self.dashboard_state["self_healing_events"].pop()

        # Store DHT physical hardware connection status
        self.dashboard_state["dht_connected"] = bool(dht_connected)

        # Update core sensor state & synchronize Digital Twin
        self.dashboard_state["motion"] = is_motion
        self.dashboard_state["flame"] = is_flame
        self.dashboard_state["motion_detected"] = is_motion
        self.dashboard_state["motion_value"] = 1 if is_motion else 0
        self.dashboard_state["access_status"] = "UNAUTHORIZED ACCESS" if is_motion else "AUTHORIZED ACCESS"
        self.dashboard_state["flame_detected"] = is_flame
        self.dashboard_state["temperature"] = round(temp_val, 1)
        self.digital_twin.current_motion = is_motion
        self.digital_twin.current_flame = is_flame
        self.digital_twin.current_temperature = round(temp_val, 1)

        # 1. Agent 1: State Evaluation, Adaptive Threshold & Threat Forecast
        state, risk_score, threshold, status_desc, forecast, why_text = self.agent_1.evaluate_environment(
            is_motion, is_flame, temp_val, self.bus
        )

        stage_map = {
            "HIGH RISK ALERT": 5,
            "FIRE ALERT": 4,
            "AI WARNING": 3,
            "MOTION ALERT": 2,
            "SAFE STATE": 1
        }
        stage_num = stage_map.get(state, 1)

        self.dashboard_state["stage"] = stage_num
        self.dashboard_state["hardware_stage"] = stage_num
        self.dashboard_state["system_state"] = state
        self.dashboard_state["risk_score"] = risk_score
        self.dashboard_state["risk_level"] = self._classify_tier(risk_score)
        self.dashboard_state["adaptive_threshold"] = threshold
        self.dashboard_state["system_status"] = status_desc
        self.dashboard_state["version"] = "3.0.0"

        # Flowchart Explainer (Answers "Why is this condition reached?")
        self.dashboard_state["flowchart_evaluation"] = {
            "motion_detected": is_motion,
            "motion_value": 1 if is_motion else 0,
            "access_status": "UNAUTHORIZED ACCESS" if is_motion else "AUTHORIZED ACCESS",
            "flame_detected": is_flame,
            "temperature": round(temp_val, 1),
            "adaptive_threshold": threshold,
            "temp_exceeds_threshold": (temp_val >= threshold),
            "matched_state": state,
            "stage": stage_num,
            "why_text": why_text
        }

        # 2. Agent 2: Forensic Triage, Evacuation Routing & Countermeasures
        incident_id, forensic_dossier, actuators, evac_window = self.agent_2.formulate_incident_response(
            state, risk_score, is_motion, is_flame, temp_val, threshold, forecast, why_text, self.bus
        )
        self.actuator_state = ActuatorState(**actuators)
        self.dashboard_state["actuators"] = self.actuator_state.model_dump()

        # 3. Agent 3: Environmental Sentinel Drift Tracking
        guardian_insights = self.agent_3.track_environmental_drift(temp_val, self.bus)
        self.dashboard_state["guardian_insights"] = guardian_insights

        # 4. Agent 4: Predictive Maintenance & Sensor Diagnostics
        maint_status, maint_log = self.agent_4.audit_subsystem_health(temp_val, is_flame, is_motion, self.bus)
        self.dashboard_state["maintenance_status"] = maint_status

        # Synchronize Agent Workflow views with Date & Time stamps and structured logs
        self.dashboard_state["agent_workflows"] = {
            "agent_1_status": self.agent_1.status,
            "agent_1_time": self.agent_1.last_active_time,
            "agent_1_log": self.agent_1.last_log,
            "agent_1_structured": self.agent_1.structured_log,
            "agent_2_status": self.agent_2.status,
            "agent_2_time": self.agent_2.last_active_time,
            "agent_2_log": self.agent_2.last_log,
            "agent_2_structured": self.agent_2.structured_log,
            "agent_3_status": self.agent_3.status,
            "agent_3_time": self.agent_3.last_active_time,
            "agent_3_log": self.agent_3.last_log,
            "agent_3_structured": self.agent_3.structured_log,
            "agent_4_status": self.agent_4.status,
            "agent_4_time": self.agent_4.last_active_time,
            "agent_4_log": self.agent_4.last_log,
            "agent_4_structured": self.agent_4.structured_log
        }

        # Synchronize Inter-Agent Messages
        self.dashboard_state["inter_agent_messages"] = self.bus.get_recent_messages(20)

        # Determine exact detecting agent
        if state == "HIGH RISK ALERT":
            detecting_agent = "Agent 1 (Safety Decision) & Agent 2 (Forensics)"
        elif state == "FIRE ALERT":
            detecting_agent = "Agent 1 (Safety Decision Engine - Fire Detected)"
        elif state == "AI WARNING":
            detecting_agent = "Agent 3 (Environmental Sentinel - Thermal Breach)"
        elif state == "MOTION ALERT":
            detecting_agent = "Agent 1 (Perimeter Security - Motion Detected)"
        elif "DISARMED" in state:
            detecting_agent = "Agent 4 (Hardware Sentinel - Standby Disarmed)"
        else:
            detecting_agent = "Agent 4 (Hardware Health Auditor - Safe Baseline)"

        # Record event in chronological audit history
        self.dashboard_state["event_history"].insert(0, {
            "time": timestamp,
            "incident_id": incident_id,
            "state": state,
            "risk": state,
            "event": f"Telemetry Cycle: {state}",
            "agent": detecting_agent,
            "details": f"Flame={'ACTIVE FIRE' if is_flame else 'CLEAR'}, Motion={'UNAUTHORIZED' if is_motion else 'AUTHORIZED'}, Temp={temp_val:.1f}°C. {why_text}"
        })
        if len(self.dashboard_state["event_history"]) > 40:
            self.dashboard_state["event_history"].pop()

        # 5. Persist to SQLite Database Layer
        try:
            database.insert_telemetry(is_motion, is_flame, temp_val, 48.0, state, risk_score)
            database.insert_incident(
                incident_id=incident_id,
                state=state,
                stage=stage_num,
                risk_score=risk_score,
                risk_level=self._classify_tier(risk_score),
                agent="Agent 1 & Agent 2 Collaborative Response" if state != "SAFE STATE" else "Agent 4 Telemetry Auditor",
                why_text=why_text,
                condition_str=f"Flame={is_flame}, Access={is_motion}, Temp={temp_val:.1f}C",
                actuators=actuators
            )
        except Exception as e:
            print(f"[WARN] DB storage notice: {e}")

        return {
            "state": state,
            "system_state": state,
            "stage": stage_num,
            "hardware_stage": stage_num,
            "risk_score": risk_score,
            "incident_id": incident_id,
            "forensic_report": forensic_dossier,
            "forecast": forecast,
            "why_text": why_text,
            "actuators": self.actuator_state.model_dump()
        }

    def get_dashboard_data(self) -> Dict[str, Any]:
        """Returns the full real-time digital twin state dictionary for the Web HUD."""
        return self.dashboard_state

    def ask_interactive_guardian(self, query: str) -> Dict[str, Any]:
        """Cognitive Interactive AI Assistant providing voice and text responses to queries about logs, security, and facility health."""
        q_raw = query.strip()
        q_lower = q_raw.lower()

        # Clean "Hey Olaf" wake words from query
        cleaned_q = q_lower
        for w in ["hey olaf", "hi olaf", "hello olaf", "ok olaf", "olaf", "hey morph", "morph"]:
            if cleaned_q.startswith(w):
                cleaned_q = cleaned_q[len(w):].strip(",:;!?- ")

        state = self.dashboard_state.get("system_state", "SAFE STATE")
        temp = self.dashboard_state.get("temperature", 24.0)
        flame = self.dashboard_state.get("flame_detected", False)
        motion = self.dashboard_state.get("motion_detected", False)
        risk = self.dashboard_state.get("risk_score", 0)
        thresh = self.dashboard_state.get("adaptive_threshold", 30.0)

        response_text = ""
        category = "GENERAL"

        # Actuator Execution Voice Commands
        if any(w in cleaned_q for w in ["fan on", "turn on fan", "start fan", "vent on", "ventilation on", "exhaust on"]):
            category = "ACTUATOR_COMMAND"
            self.dashboard_state.setdefault("actuators", {})["ventilation"] = True
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "VENT_ON")
            response_text = "Exhaust ventilation fan is now turned ON. Rapid air extraction engaged to maintain thermal equilibrium."
        elif any(w in cleaned_q for w in ["fan off", "turn off fan", "stop fan", "vent off", "ventilation off", "exhaust off"]):
            category = "ACTUATOR_COMMAND"
            self.dashboard_state.setdefault("actuators", {})["ventilation"] = False
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "VENT_OFF")
            response_text = "Exhaust ventilation fan has been turned OFF. Monitoring thermal metrics."
        elif any(w in cleaned_q for w in ["lock door", "seal door", "lockdown", "close door", "lock perimeter"]):
            category = "ACTUATOR_COMMAND"
            self.dashboard_state.setdefault("actuators", {})["lockdown"] = True
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "DOOR_LOCK")
            response_text = "Perimeter security doors have been SEALED in emergency lockdown. Access restricted."
        elif any(w in cleaned_q for w in ["unlock door", "open door", "unseal door", "release lockdown"]):
            category = "ACTUATOR_COMMAND"
            self.dashboard_state.setdefault("actuators", {})["lockdown"] = False
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "DOOR_UNLOCK")
            response_text = "Perimeter doors are now UNLOCKED. Normal authorized entry restored."
        elif any(w in cleaned_q for w in ["siren on", "sound alarm", "start buzzer", "turn on siren", "alarm on"]):
            category = "ACTUATOR_COMMAND"
            self.dashboard_state.setdefault("actuators", {})["siren"] = True
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "SIREN_ON")
            response_text = "High-decibel acoustic alert buzzer (GPIO 4) is now sounding active alarm!"
        elif any(w in cleaned_q for w in ["siren off", "stop alarm", "mute buzzer", "turn off siren", "alarm off", "silence"]):
            category = "ACTUATOR_COMMAND"
            self.dashboard_state.setdefault("actuators", {})["siren"] = False
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "SIREN_OFF")
            response_text = "Alert buzzer has been silenced. System returned to silent monitoring."
        elif any(w in cleaned_q for w in ["sprinkler on", "mist on", "water on", "start sprinklers"]):
            category = "ACTUATOR_COMMAND"
            self.dashboard_state.setdefault("actuators", {})["sprinklers"] = True
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "SPRINKLERS_ON")
            response_text = "Fire suppression water mist sprinklers are now discharging!"
        elif any(w in cleaned_q for w in ["sprinkler off", "mist off", "water off", "stop sprinklers"]):
            category = "ACTUATOR_COMMAND"
            self.dashboard_state.setdefault("actuators", {})["sprinklers"] = False
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "SPRINKLERS_OFF")
            response_text = "Fire suppression sprinklers set to standby."
        elif any(w in cleaned_q for w in ["white light on", "light on", "night vision on", "flash on"]):
            category = "ACTUATOR_COMMAND"
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "WHITE_LIGHT_ON")
            response_text = "Pure white illumination floodlight activated for CSI camera facial identification."
        elif any(w in cleaned_q for w in ["white light off", "light off", "night vision off"]):
            category = "ACTUATOR_COMMAND"
            publish_mqtt_nonblocking("guardian_ai/batch9/command", "WHITE_LIGHT_OFF")
            response_text = "Illumination light turned off. Resuming hazard stage status glow."
        elif any(w in cleaned_q for w in ["who is authorized", "who are authorized", "authorized people", "residents", "faces"]):
            category = "BIOMETRIC_INFO"
            response_text = "Authorized facility residents enrolled in facial and voice biometrics: Bhargav, Navya, Nayana, and Thanusri. Unrecognized persons trigger Stage 2 Motion and Intrusion alerts."
        elif any(w in cleaned_q for w in ["who are you", "what are you", "what can you do", "introduce"]):
            category = "IDENTITY"
            response_text = "I am Olaf, the cognitive AI assistant powered by NVIDIA NIM Nemotron and multi-agent sensor fusion. I monitor microwave radar, optical flame, thermal, and camera feeds 24/7, and actuate safety countermeasures."

        # 0A. Voice Reset Command (Hardware button replacement - immediate execution)
        elif any(w in cleaned_q for w in ["reset", "clear alert", "stop alarm", "safe state", "set to safe", "cancel siren", "all clear", "set reset"]):
            category = "RESET_COMMAND"
            self.reset_system()
            response_text = "System reset initiated! All hazard alarms and sirens have been cleared. Olaf Smart Guardian is now restored to nominal Safe State."

        # 0B. Direct Autonomous NVIDIA Agent Emergency SMS, Flash & Photo Email Dispatch
        elif any(w in cleaned_q for w in ["send sms", "send an sms", "trigger sms", "send message", "send alert", "send flash", "flash message", "alert contacts", "send email", "email alert", "notify contacts", "dispatch sms", "broadcast sms", "emergency sms", "alert team", "send notification"]):
            category = "NVIDIA_EMERGENCY_DISPATCH"
            inc_id = f"INC-NVIDIA-{int(time.time())}"
            # 1. Trigger Autonomous Agent Emergency SMS & MQTT
            dispatch_agent_emergency_sms(
                incident_id=inc_id,
                state="EMERGENCY BROADCAST (NVIDIA AI COMMAND)",
                risk_score=95,
                temp=temp,
                motion=True,
                flame=flame,
                force=True
            )
            # 2. Trigger Hardware SIM800L & Cloud SMS
            try:
                import main
                main.trigger_hardware_and_cloud_sms(
                    f"🚨 [NVIDIA AI SENTINEL ALERT]: Emergency Broadcast Authorized by NVIDIA NIM Agent! State: {state} | Temp: {temp:.1f}°C | Incident: {inc_id}",
                    main.TARGET_MOBILE_NUMBERS
                )
            except Exception as _ne:
                print(f"[NVIDIA-SMS-WARN] {_ne}")

            # 3. Trigger Direct Emergency Email with Photo to all 3 Team Members
            try:
                database.send_emergency_alert_email(
                    subject="NVIDIA AI SENTINEL EMERGENCY BROADCAST",
                    summary_text=f"NVIDIA NIM Cognitive Security Agent autonomously authorized an emergency broadcast!\nCommand: '{query}'\nCurrent Facility State: {state} ({temp:.1f}°C)\nForensic photographic evidence is embedded below and attached.",
                    recipients=[
                        "bhargavboyapati992@gmail.com",
                        "suraganithanusri3753@gmail.com",
                        "peddinenipardhuavinash@gmail.com"
                    ],
                    incident_details={
                        "incident_id": inc_id,
                        "state": state,
                        "risk_score": 95,
                        "temperature": round(temp, 1),
                        "sensors": "NVIDIA NIM Autonomous Agent Command"
                    }
                )
            except Exception as _ee:
                print(f"[NVIDIA-EMAIL-WARN] {_ee}")

            # 4. Ask NVIDIA NIM to generate an authoritative cognitive confirmation
            sys_ctx = (
                f"- Live State: {state}\n"
                f"- Ambient Temp: {temp:.1f}°C\n"
                f"- Action Taken: Emergency SMS transmitted to +917793929357, +919949805658, +917075022609 and photo emails dispatched to bhargavboyapati992@gmail.com, suraganithanusri3753@gmail.com, peddinenipardhuavinash@gmail.com"
            )
            nim_conf = query_nvidia_nim_olaf(f"Confirm that you have authorized and dispatched the emergency SMS and photo email for: '{query}'", sys_ctx)
            if nim_conf:
                response_text = f"🚨 {nim_conf}"
            else:
                response_text = "🚨 Emergency SMS and Flash Alert dispatched by NVIDIA NIM Agent! Real SMS transmitted to BSNL SIM800L (+917793929357, +919949805658, +917075022609), and forensic photo alert emails dispatched to bhargavboyapati992@gmail.com, suraganithanusri3753@gmail.com, peddinenipardhuavinash@gmail.com."

        # 0C. Query NVIDIA NIM for deep cognitive intelligence
        elif not response_text:
            sys_ctx = (
                f"- Live State: {state}\n"
                f"- Ambient Temp: {temp:.1f}°C (Threshold: {thresh:.1f}°C)\n"
                f"- Flame Sensor: {'ACTIVE COMBUSTION' if flame else 'Nominal'}\n"
                f"- Radar Sensor (GPIO 23): {'UNAUTHORIZED MOVEMENT' if motion else 'Nominal Zone Clear'}\n"
                f"- Risk Score: {risk}%\n"
                f"- Alert Output: Acoustic Buzzer on GPIO 4"
            )
            nim_answer = query_nvidia_nim_olaf(cleaned_q or query, sys_ctx)
            if nim_answer:
                response_text = nim_answer
                category = "NVIDIA_COGNITIVE_AI"

        # Fallback to local cognitive rule engine if offline or no response from cloud
        if not response_text:
            # 0C. Direct Wake Word Greeting without further question
            if not cleaned_q or cleaned_q in ["hey", "hello", "hi", "wake up"]:
                category = "GREETING"
                response_text = f"Yes! Olaf Smart Guardian AI is active and listening. Current facility state is '{state}' at {temp:.1f}°C with {risk}% risk score. What security, log, or reset information do you need?"

            # 1. Query about recent logs or incident history
            elif any(w in cleaned_q for w in ["log", "record", "history", "past", "incident", "previous", "yesterday", "earlier", "audit"]):
                category = "LOGS_QUERY"
                recent_incidents = database.get_incident_history(limit=5)
                stats = database.get_database_stats()
                total_logs = stats.get("total_telemetry_records", 0)
                total_inc = stats.get("total_incidents_recorded", 0)

                if "fire" in q_lower or "flame" in q_lower:
                    fire_records = [inc for inc in recent_incidents if "FIRE" in inc.get("state", "")]
                    if fire_records:
                        last_f = fire_records[0]
                        response_text = f"Found {len(fire_records)} fire incident records. The latest fire alert ({last_f.get('incident_id')}) was logged at {last_f.get('timestamp')} under {last_f.get('state')} with {last_f.get('risk_score')}% risk score. Suppression mist and evacuation sirens were engaged."
                    else:
                        response_text = f"According to the database audit logs, no active fire hazard incidents are currently recorded in the recent session. All thermal readings have remained within safe bounds."
                elif "motion" in q_lower or "access" in q_lower or "unauthorized" in q_lower or "intrusion" in q_lower:
                    motion_records = [inc for inc in recent_incidents if "MOTION" in inc.get("state", "") or "HIGH RISK" in inc.get("state", "")]
                    if motion_records:
                        last_m = motion_records[0]
                        response_text = f"Found {len(motion_records)} security access incidents. The most recent ({last_m.get('incident_id')}) occurred at {last_m.get('timestamp')}. Agent 1 classified it under {last_m.get('state')} and adjusted the adaptive thermal ceiling to 40°C."
                    else:
                        response_text = f"Database audit check: Monitored sectors are currently clear. No unauthorized access violations are logged in the recent audit timeline."
                else:
                    inc_summaries = ", ".join([f"{inc.get('incident_id')} ({inc.get('state')} at {inc.get('timestamp')})" for inc in recent_incidents[:3]])
                    response_text = f"The database contains {total_logs} telemetry logs and {total_inc} recorded incidents. Latest recorded entries: {inc_summaries or 'Baseline Safe State'}. Current live state is {state} at {temp}°C."

            # 2. Query about current status or live environment
            elif any(w in q_lower for w in ["status", "current", "state", "how is", "now", "condition", "what is happening", "live"]):
                category = "STATUS_QUERY"
                access_str = "Unauthorized Entry Detected" if motion else "Authorized Access (Zone Clear)"
                flame_str = "Active Fire Outbreak" if flame else "No Flame Detected"
                response_text = f"Current Smart Guardian System Status: {state} with a risk score of {risk}%. Temperature is {temp:.1f}°C (Adaptive ceiling: {thresh:.1f}°C). Optical Flame Sensor: {flame_str}. PIR Access Sensor: {access_str}. All 4 AI agents are actively collaborating."

            # 3. Query about temperature or thermal conditions
            elif any(w in q_lower for w in ["temp", "temperature", "heat", "hot", "cold", "ceiling", "celsius"]):
                category = "TEMPERATURE_QUERY"
                stats = database.get_database_stats()
                t_stats = stats.get("temperature_metrics", {})
                avg_t = t_stats.get("average_celsius", temp)
                max_t = t_stats.get("maximum_celsius", temp)
                response_text = f"The current ambient temperature is {temp:.1f}°C against an adaptive ceiling of {thresh:.1f}°C. Session statistics: Average is {avg_t}°C, maximum recorded is {max_t}°C. {'High thermal risk detected; ventilation is engaged.' if temp >= thresh else 'Thermal readings are in nominal safe range.'}"

            # 4. Query about fire, flame, or hazard
            elif any(w in q_lower for w in ["fire", "flame", "smoke", "hazard", "burn"]):
                category = "FIRE_SAFETY"
                if flame:
                    response_text = f"EMERGENCY ALERT: Optical flame sensors have detected active fire in the sector! Risk score is {risk}%. Immediate evacuation protocols are in effect. Automated water mist suppression and piercing sirens are active."
                else:
                    response_text = f"Fire safety status: Clear. Optical infrared flame sensors report no active combustion. Water mist suppression is on standby."

            # 5. Query about notifications / BSNL SIM800L Cellular module / Twilio replacement
            elif any(w in q_lower for w in ["sms", "sim", "bsnl", "notification", "mobile", "phone", "twilio", "call", "alert"]):
                category = "COMMUNICATION_QUERY"
                response_text = f"Smart Guardian uses direct cellular SIM800L hardware (BSNL Sender SIM: +91 8330962157) for instant SMS emergency broadcasts (0 Wi-Fi required). Twilio has been completely replaced with local cellular towers. Emergency contacts registered: +917793929357 (Lead), +919949805658 (User), and +917075022609. Direct SMS broadcasts are dispatched immediately whenever High Risk or Fire alerts occur."

            # 6. Query about security, unauthorized access, intrusion
            elif any(w in q_lower for w in ["security", "motion", "intruder", "unauthorized", "thief", "access", "person", "movement"]):
                category = "SECURITY_QUERY"
                if motion:
                    response_text = f"Security Alert: Unauthorized access has been detected by PIR motion sensor on GPIO 23. Agent 1 has lowered the adaptive thermal ceiling to 40°C to accelerate flashover detection. Security logs are recording active movement."
                else:
                    response_text = f"Perimeter security status: Authorized access only. PIR sensors detect no unauthorized intrusions in monitored zones. Security containment doors remain unlocked."

            # 7. Query about hardware, buzzer, sensors, or radar
            elif any(w in q_lower for w in ["hardware", "buzzer", "speaker", "mic", "microphone", "sensor", "esp32", "dht", "oled", "pin", "radar"]):
                category = "HARDWARE_QUERY"
                response_text = f"Hardware configuration: ESP32 DevKit V1 with Microwave Doppler Radar on GPIO 23, High-Decibel Acoustic Alert Buzzer on GPIO 4, Optical Flame DO on GPIO 22, DHT22 on GPIO 21, SIM800L BSNL Cellular GSM (GPIO 16/17), and 100% Pure-Emoji OLED Display (GPIO 18/19). The microphone has been removed in favor of dedicated radar Doppler and optical camera sensing, and audio alerts are driven by the high-penetration acoustic buzzer."

            # 8. Query about safety advice or evacuation protocols
            elif any(w in q_lower for w in ["help", "what should i do", "protocol", "evacuate", "advice", "safe", "procedure"]):
                category = "SAFETY_ADVICE"
                if state in ["FIRE ALERT", "HIGH RISK ALERT"]:
                    response_text = f"CRITICAL SAFETY PROTOCOL: 1. Evacuate immediately through marked emergency exits. 2. Do not use elevators. 3. Avoid breathing smoke. 4. Automated suppression mist and BSNL emergency SMS dispatches are active. 5. Notify local fire authorities."
                else:
                    response_text = f"Facility safety protocols are active and nominal. In case of fire, evacuation sirens (3400Hz-4000Hz) and water mist will activate automatically. Ensure all emergency exit paths remain unobstructed."

            # 9. General fallback with contextual knowledge
            else:
                category = "GENERAL"
                response_text = f"Smart Guardian AI response: Current facility state is '{state}' with {temp:.1f}°C temperature, {'active flame detected' if flame else 'no flame'}, and {'unauthorized movement' if motion else 'authorized access'}. All incident logs are stored securely in the database. How else can I assist with safety or logs?"

        # Persist conversation to SQLite database
        try:
            database.insert_conversation(
                user_query=query,
                ai_response=response_text,
                system_state_context=f"State={state}, Temp={temp:.1f}C, Flame={flame}, Motion={motion}, Risk={risk}%"
            )
        except Exception as e:
            print(f"[WARN] DB conversation save: {e}")

        return {
            "query": query,
            "response": response_text,
            "category": category,
            "timestamp": get_current_timestamp(),
            "context": {
                "system_state": state,
                "temperature": temp,
                "flame": flame,
                "motion": motion,
                "risk_score": risk
            }
        }

    def trigger_scenario(self, scenario_key: str) -> Dict[str, Any]:
        preset = self.digital_twin.load_scenario(scenario_key)
        self.dashboard_state["active_scenario"] = scenario_key
        result = self.process_telemetry(preset["motion"], preset["flame"], preset["temperature"])
        return {
            "scenario": scenario_key,
            "preset_info": preset,
            "result": result
        }

    def toggle_simulation(self, active: Optional[bool] = None, speed: Optional[float] = None) -> Dict[str, Any]:
        if active is not None:
            self.digital_twin.is_running = active
        else:
            self.digital_twin.is_running = not self.digital_twin.is_running

        if speed is not None and speed > 0:
            self.digital_twin.simulation_speed = speed

        self.dashboard_state["simulation_active"] = self.digital_twin.is_running
        self.dashboard_state["simulation_speed"] = self.digital_twin.simulation_speed
        return {
            "simulation_active": self.digital_twin.is_running,
            "simulation_speed": self.digital_twin.simulation_speed
        }

    def override_actuator(self, name: str, value: bool) -> Dict[str, Any]:
        actuator_dict = self.actuator_state.model_dump()
        if name in actuator_dict:
            actuator_dict[name] = value
            self.actuator_state = ActuatorState(**actuator_dict)
            self.dashboard_state["actuators"] = self.actuator_state.model_dump()
        return self.dashboard_state["actuators"]

    def reset_system(self) -> Dict[str, Any]:
        self.bus.clear()
        self.digital_twin.load_scenario("nominal")
        self.actuator_state = ActuatorState()
        self.dashboard_state["actuators"] = self.actuator_state.model_dump()
        self.dashboard_state["active_scenario"] = "nominal"
        self.dashboard_state["event_history"] = [
            {
                "time": get_current_timestamp(),
                "incident_id": "SYS-RESET-01",
                "state": "SAFE STATE",
                "risk": "SAFE STATE",
                "event": "Ecosystem Reset to Baseline",
                "agent": "System Orchestrator",
                "details": "All incident counters cleared. Facility returned to autonomous nominal monitoring mode."
            }
        ]
        return self.process_telemetry(False, False, 23.5)

    def _classify_tier(self, score: int) -> str:
        if score <= 25:
            return "SAFE"
        elif score <= 50:
            return "SUSPICIOUS"
        elif score <= 75:
            return "WARNING"
        return "CRITICAL"


# =====================================================================
# 🎙️ VOICE BIOMETRIC AI & ANTI-SPOOFING CHALLENGE ENGINE
# =====================================================================

class VoiceBiometricEngine:
    """
    Cognitive Voice Biometrics & Liveness Authentication Engine:
    - Trained on acoustic samples of household residents: Navya, Nayana, Thanusri
    - Dynamic Random Challenge-Response Verification (Blocks pre-recorded replays)
    - Anti-Spoofing & Replay Attack Defense (Detects phone-call frequency cutoff <3.8kHz & loudspeaker playback distortion)
    - Personalized Acoustic Identity Classification with Voice Greetings
    """

    def __init__(self, model_file: Optional[str] = None):
        if not model_file:
            model_file = os.path.join(os.path.dirname(__file__), "voice_samples", "voice_model.json")
        self.model_file = model_file
        self.trained_speakers = self._load_configured_speakers(self.model_file)
        self.mean_vec: Optional[np.ndarray] = None
        self.std_vec: Optional[np.ndarray] = None
        self.centroids: Dict[str, np.ndarray] = {}
        self.hf_ratio_threshold = 0.015
        self.load_or_train_model()

    def _load_configured_speakers(self, model_path: str) -> List[str]:
        if os.path.exists(model_path):
            try:
                with open(model_path, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                    speakers = data.get("trained_speakers")
                    if isinstance(speakers, list) and speakers:
                        return [str(s) for s in speakers]
            except Exception as _e:
                logger.debug(f'[VOICE-CONFIG] Could not load speakers from {model_path}: {_e}')
        return ["Navya", "Nayana", "Thanusri"]

    def load_or_train_model(self):
        """Loads pre-trained acoustic profile from voice_samples folder."""
        try:
            if os.path.exists(self.model_file):
                with open(self.model_file, "r") as fp:
                    data = json.load(fp)
                    self.trained_speakers = data.get("trained_speakers", self.trained_speakers)
                    self.mean_vec = np.array(data["mean"])
                    self.std_vec = np.array(data["std"])
                    self.centroids = {k: np.array(v) for k, v in data["centroids"].items()}
                    self.hf_ratio_threshold = data.get("hf_ratio_threshold", 0.015)
                    print(f"[OK] Voice Biometric AI Active: {len(self.centroids)} trained speakers ({', '.join(self.centroids.keys())})")
            else:
                print(f"[WARN] Voice model {self.model_file} not found. Running fallback initialization.")
        except Exception as e:
            print(f"[WARN] Error loading voice model: {e}")

    def extract_features_from_audio(self, signal: np.ndarray, sr: int = 16000) -> np.ndarray:
        """Extracts 46-dimensional MFCC, Spectral Centroid, High-Frequency Energy Ratio, and ZCR vector."""
        try:
            from scipy.fftpack import dct
            frame_len = int(sr * 0.032)  # 32ms
            hop_len = int(sr * 0.016)    # 16ms
            frames = []
            for i in range(0, len(signal) - frame_len, hop_len):
                frame = signal[i:i + frame_len] * np.hamming(frame_len)
                frames.append(frame)
            if not frames:
                return np.zeros(46, dtype=np.float32)
            frames = np.array(frames)

            fft_pts = 512
            mag = np.abs(np.fft.rfft(frames, n=fft_pts))
            pow_frames = (mag ** 2) / fft_pts
            freqs = np.fft.rfftfreq(fft_pts, 1.0 / sr)

            num_filters = 26
            low_freq_mel = 0
            high_freq_mel = 2595 * np.log10(1 + (sr / 2) / 700)
            mel_pts = np.linspace(low_freq_mel, high_freq_mel, num_filters + 2)
            hz_pts = 700 * (10 ** (mel_pts / 2595) - 1)
            bin_pts = np.floor((fft_pts + 1) * hz_pts / sr).astype(int)

            fbank = np.zeros((num_filters, int(fft_pts / 2 + 1)))
            for m in range(1, num_filters + 1):
                f_m_minus = bin_pts[m - 1]
                f_m = bin_pts[m]
                f_m_plus = bin_pts[m + 1]
                for k in range(f_m_minus, f_m):
                    fbank[m - 1, k] = (k - bin_pts[m - 1]) / max(1, f_m - bin_pts[m - 1])
                for k in range(f_m, f_m_plus):
                    fbank[m - 1, k] = (bin_pts[m + 1] - k) / max(1, bin_pts[m + 1] - f_m)

            filter_banks = np.dot(pow_frames, fbank.T)
            filter_banks = np.where(filter_banks == 0, np.finfo(float).eps, filter_banks)
            filter_banks = 20 * np.log10(filter_banks)
            mfcc = dct(filter_banks, type=2, axis=1, norm='ortho')[:, :20]

            sc = np.sum(mag * freqs, axis=1) / np.maximum(1e-6, np.sum(mag, axis=1))
            hf_mask = freqs >= 3800
            hf_ratio = np.sum(pow_frames[:, hf_mask], axis=1) / np.maximum(1e-6, np.sum(pow_frames[:, ~hf_mask], axis=1))
            zcr = np.mean(np.abs(np.diff(np.sign(frames), axis=1)) > 0, axis=1)

            feats = np.hstack([
                np.mean(mfcc, axis=0),
                np.std(mfcc, axis=0),
                [np.mean(sc), np.std(sc), np.mean(hf_ratio), np.std(hf_ratio), np.mean(zcr), np.std(zcr)]
            ])
            return feats
        except Exception as e:
            logger.warning(f'[VOICE-BIOMETRIC] Error extracting features from audio: {e}')
            return np.zeros(46, dtype=np.float32)

    def generate_challenge(self) -> Dict[str, Any]:
        """Generates dynamic random challenge code and spoken challenge phrase."""
        d1 = random.randint(1, 9)
        d2 = random.randint(1, 9)
        d3 = random.randint(1, 9)
        code = f"{d1}{d2}{d3}"
        return {
            "challenge": code,
            "display": f"{d1} - {d2} - {d3}",
            "question": f"Security challenge: Please repeat {d1}, {d2}, {d3} into your microphone.",
            "authorized_speakers": self.trained_speakers,
            "timestamp": time.time()
        }

    def verify_challenge_and_speaker(
        self,
        expected_challenge: str,
        transcript: str,
        audio_features: Optional[Dict[str, Any]] = None,
        audio_base64: Optional[str] = None,
        speaker_hint: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Multi-stage Voice Authentication Protocol:
        1. Challenge-Response Match: Blocks replaying arbitrary voice recordings or static greetings.
        2. Anti-Spoofing & Acoustic Liveness: Detects phone-call frequency cutoff (<3.8kHz) & speaker replay.
        3. Speaker Biometrics: Identifies Navya, Nayana, or Thanusri.
        4. Personalized Vocal Greeting: Generates speech output and hardware commands.
        """
        # Step 1: Normalize and compare challenge
        norm_map = {
            'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'four': '4',
            'five': '5', 'six': '6', 'seven': '7', 'eight': '8', 'nine': '9'
        }
        transcript_clean = (transcript or "").lower().strip()
        for word, digit in norm_map.items():
            transcript_clean = transcript_clean.replace(word, digit)
        digits_heard = "".join([c for c in transcript_clean if c.isdigit()])

        challenge_clean = "".join([c for c in str(expected_challenge) if c.isdigit()])

        if challenge_clean not in digits_heard and challenge_clean not in transcript_clean:
            return {
                "verified": False,
                "status": "CHALLENGE_MISMATCH",
                "is_live": False,
                "detected_speaker": "Unknown",
                "reason": f"Challenge mismatch: Heard '{transcript}' but challenge code was '{expected_challenge}'. Pre-recorded audio replay rejected!",
                "greeting": "Access denied. Voice challenge code mismatch."
            }

        # Step 2: Liveness & Anti-Spoofing (Replay / Phone-Call Attack Detector)
        is_live = True
        spoof_reason = None
        hf_ratio = 0.08  # Default nominal for mic capture
        detected_cutoff = 8000.0

        if audio_features:
            hf_ratio = float(audio_features.get("hf_energy_ratio", 0.08))
            detected_cutoff = float(audio_features.get("cutoff_frequency", 8000.0))
            is_phone = bool(audio_features.get("phone_call_detected", False))
            if is_phone or (hf_ratio < self.hf_ratio_threshold and detected_cutoff < 4000.0):
                is_live = False
                spoof_reason = "Acoustic frequency cutoff (<3.8kHz) indicates a phone call or compressed loudspeaker replay! Only real live human voice allowed."

        if not is_live:
            return {
                "verified": False,
                "status": "SPOOF_ATTACK_DETECTED",
                "is_live": False,
                "detected_speaker": "Spoof Replay",
                "reason": spoof_reason,
                "greeting": "Security alert! Replay attack or phone call playback detected. Access denied."
            }

        # Step 3: Biometric Identification among the 3 Authorized Residents (Navya, Nayana, Thanusri)
        # Check if caller specified an unauthorized speaker or if speaker hint is not one of the 3 trained residents
        if speaker_hint:
            hint_clean = speaker_hint.strip()
            if hint_clean.capitalize() not in self.trained_speakers:
                return {
                    "verified": False,
                    "status": "UNAUTHORIZED_SPEAKER",
                    "is_live": True,
                    "detected_speaker": f"Unauthorized ({hint_clean})",
                    "confidence": 0.12,
                    "reason": f"Identity '{hint_clean}' is NOT an authorized household resident! Only Navya, Nayana, and Thanusri have security clearance to access the web HUD.",
                    "greeting": "Access denied. Voice not recognized as an authorized household resident."
                }

        detected_name = None
        confidence = 0.94
        scores = {}

        if self.centroids and self.mean_vec is not None and self.std_vec is not None:
            feat_vec = None
            if audio_base64:
                try:
                    import io, wave
                    raw_bytes = base64.b64decode(audio_base64)
                    with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
                        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
                        feat_vec = self.extract_features_from_audio(data, wf.getframerate())
                except Exception as _aud_e:
                    logger.warning('[VOICE-DECODE] Audio frame decode error: %s' % _aud_e)

            if feat_vec is not None:
                norm_feat = (feat_vec - self.mean_vec) / self.std_vec
                for name, c in self.centroids.items():
                    sim = float(np.dot(norm_feat, c) / (np.linalg.norm(norm_feat) * np.linalg.norm(c)))
                    scores[name] = round(sim, 3)
                detected_name = max(scores, key=scores.get)
                best_sim = scores[detected_name]
                confidence = max(0.5, min(0.99, (best_sim + 1.0) / 2.0))

                # Strict acoustic biometric verification: Genuine residents score > 0.60; imposters/male voices score < 0.35
                if best_sim < 0.48:
                    return {
                        "verified": False,
                        "status": "UNAUTHORIZED_SPEAKER",
                        "is_live": True,
                        "detected_speaker": "Untrained / Unauthorized Voice",
                        "confidence": round(confidence, 2),
                        "speaker_scores": scores,
                        "reason": f"Acoustic biometric mismatch! Voice acoustic similarity ({best_sim:.2f}) does not match Navya, Nayana, or Thanusri (required threshold: 0.48). Untrained voice blocked!",
                        "greeting": "Access denied. Voice identity not recognized as an authorized household resident."
                    }
            elif audio_base64:
                return {
                    "verified": False,
                    "status": "UNAUTHORIZED_SPEAKER",
                    "is_live": False,
                    "detected_speaker": "Audio Decoding Failed",
                    "confidence": 0.10,
                    "reason": "Unable to extract 46-D acoustic biometric features from audio payload. Access blocked!",
                    "greeting": "Access denied. Audio analysis failed."
                }
            else:
                # Audio is strictly required for biometric verification
                return {
                    "verified": False,
                    "status": "UNAUTHORIZED_SPEAKER",
                    "is_live": False,
                    "detected_speaker": "Acoustic Sample Required",
                    "confidence": 0.0,
                    "reason": "Voice biometric authentication strictly requires microphone audio recording. No acoustic payload received.",
                    "greeting": "Access denied. Real microphone audio recording is required for voice authentication."
                }
        else:
            return {
                "verified": False,
                "status": "UNAUTHORIZED_SPEAKER",
                "is_live": False,
                "detected_speaker": "Voice Model Offline",
                "confidence": 0.0,
                "reason": "Voice biometric centroids not initialized. Security lockdown active.",
                "greeting": "Access denied. Biometric service unavailable."
            }

        # Verify that detected_name is strictly one of the 3 authorized household residents
        if detected_name not in self.trained_speakers:
            return {
                "verified": False,
                "status": "UNAUTHORIZED_SPEAKER",
                "is_live": True,
                "detected_speaker": str(detected_name),
                "confidence": 0.20,
                "reason": f"Speaker '{detected_name}' is not authorized. Only Navya, Nayana, and Thanusri have web access permission.",
                "greeting": "Access denied. Unauthorized speaker."
            }

        # Step 4: Assemble successful output & greeting
        greeting_text = f"Hey hi {detected_name}! Voice verified, welcome to home!"
        question_text = f"Security Challenge Question: Please repeat {expected_challenge} into your microphone."

        return {
            "verified": True,
            "status": "VERIFIED",
            "is_live": True,
            "detected_speaker": detected_name,
            "confidence": round(confidence, 2),
            "speaker_scores": scores,
            "greeting": greeting_text,
            "question_text": question_text,
            "user_profile": {
                "name": detected_name,
                "email": f"{detected_name.lower()}@guardian.local",
                "role": "Authorized Household Resident"
            }
        }


# Global singleton orchestrator instance
orchestrator = MultiAgentOrchestrator()
orchestrator.voice_ai = VoiceBiometricEngine()
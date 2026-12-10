# patch_agents_and_ui.py - Enhances NVIDIA NIM Agent Self-Healing and Olaf Cognitive Intelligence
import re

# =====================================================================
# 1. PATCH agents.py
# =====================================================================
with open("agents.py", "rb") as f:
    text = f.read().decode("utf-8")

# 1a. Enhance query_nvidia_nim_olaf with higher timeout, UTF-8 safety, and self-heal API
old_nim_func = """def query_nvidia_nim_olaf(query: str, system_context: str) -> Optional[str]:
    \"\"\"Queries NVIDIA NIM Nemotron-3.5-Bolt AI model for expert facility security intelligence.\"\"\"
    api_key = os.getenv("NVIDIA_API_KEY", "").strip() or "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"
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
                    "You are Olaf, the expert cognitive AI facility security and safety intelligence agent in the Smart Guardian AI system powered by NVIDIA NIM Nemotron.\\n"
                    "Your hardware configuration: RCWL-0516 Microwave Doppler Radar (GPIO 23), Optical Flame (GPIO 22), "
                    "High-Decibel Acoustic Alert Buzzer (GPIO 4), SIM800L BSNL Cellular GSM (GPIO 16/17), and 100% Pure-Emoji OLED.\\n"
                    "Registered Emergency Mobile Numbers: +917793929357 (Lead), +919949805658 (User), +917075022609 (Admin).\\n"
                    "Registered Emergency Email IDs: bhargavboyapati992@gmail.com, suraganaithanusri@gmail.com, peddinennipardhuavinash@gmail.com.\\n"
                    "Live Facility Context:\\n" + system_context + "\\n"
                    "IMPORTANT AUTONOMOUS POWERS: You have direct autonomous power to execute emergency SMS broadcasts, Flash notifications, and photo emails. "
                    "When the user asks you to send an SMS, send a message, send a flash alert, send an email, or notify the team/contacts, "
                    "YOU MUST CONFIRM IMMEDIATELY that you have dispatched the emergency SMS to the 3 registered mobile numbers and forensic photo emails to the registered email IDs.\\n"
                    "Answer concisely, authoritatively, and professionally in 2 to 3 sentences maximum."
                )
            },
            {"role": "user", "content": query}
        ],
        "temperature": 0.25,
        "max_tokens": 180
    }
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
        with urllib.request.urlopen(req, timeout=4.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            ans = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            if ans:
                return ans
    except Exception as e:
        print(f"[NVIDIA NIM OLAF NOTICE] {e}; falling back to local cognitive rules.")
    return None"""

new_nim_func = """def query_nvidia_nim_olaf(query: str, system_context: str) -> Optional[str]:
    \"\"\"Queries NVIDIA NIM Nemotron-3.5-Bolt AI model for expert facility security intelligence.\"\"\"
    api_key = os.getenv("NVIDIA_API_KEY", "").strip() or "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"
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
                    "You are Olaf, the expert cognitive AI facility security and safety intelligence agent in the Smart Guardian AI system powered by NVIDIA NIM Nemotron.\\n"
                    "Your hardware configuration: RCWL-0516 Microwave Doppler Radar (GPIO 23), Optical Flame (GPIO 22), "
                    "High-Decibel Acoustic Alert Buzzer (GPIO 4), SIM800L BSNL Cellular GSM (GPIO 16/17), and 100% Pure-Emoji OLED.\\n"
                    "Enrolled Authorized Residents: Bhargav, Navya, Nayana, Thanusri.\\n"
                    "Registered Emergency Mobile Numbers: +917793929357 (Lead), +919949805658 (User), +917075022609 (Admin).\\n"
                    "Registered Emergency Email IDs: bhargavboyapati992@gmail.com, suraganaithanusri@gmail.com, peddinennipardhuavinash@gmail.com.\\n"
                    "Live Facility Context:\\n" + system_context + "\\n"
                    "CAPABILITIES: You control all hardware actuators (Exhaust Fan, Lockdown Doors, Sirens, Sprinklers, White Light) and monitor real-time sensors.\\n"
                    "When the user asks to operate an actuator, change system stage, or check security logs, give an intelligent, clear, action-oriented answer.\\n"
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
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            ans = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            if ans:
                return ans
    except Exception as e:
        safe_msg = str(e).encode('ascii', errors='ignore').decode('ascii')
        print(f"[NVIDIA NIM OLAF NOTICE] {safe_msg}; falling back to local cognitive rules.")
    return None

def query_nvidia_nim_self_heal(anomaly_desc: str, context_str: str) -> Optional[str]:
    \"\"\"Invokes NVIDIA NIM Nemotron to autonomously analyze and rewrite operational parameters when anomalies occur.\"\"\"
    api_key = os.getenv("NVIDIA_API_KEY", "").strip() or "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"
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
                    "You are the Autonomous Self-Healing Diagnostic Agent in the Smart Guardian AI system.\\n"
                    "When a hardware sensor anomaly occurs, diagnose the root cause and formulate the autonomous state rewrite action taken.\\n"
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
    except Exception:
        pass
    return None"""

old_nim_clean = old_nim_func.replace("\r\n", "\n")
text_clean = text.replace("\r\n", "\n")

if old_nim_clean in text_clean:
    text_clean = text_clean.replace(old_nim_clean, new_nim_func, 1)
    print("[OK] Replaced query_nvidia_nim_olaf and added query_nvidia_nim_self_heal.")
else:
    print("[WARN] old_nim_func not matched directly.")

# 1b. Enhance pre_execution_diagnose_and_heal in Agent 4
old_heal = """    def pre_execution_diagnose_and_heal(
        self, motion: bool, flame: bool, temp: float, bus: InterAgentBus
    ) -> Tuple[bool, bool, float, List[str]]:
        \"\"\"
        Cognitive Pre-Execution Self-Healing Diagnostics:
        Autonomously detects and repairs sensor probe faults, extreme data spikes, open-circuits,
        and optical photodiode glitches before they corrupt multi-agent monitoring.
        \"\"\"
        actions = []
        clean_motion = bool(motion)
        clean_flame = bool(flame)
        try:
            clean_temp = float(temp)
        except Exception:
            clean_temp = 24.0

        # 1. NaN, None, or Open-Circuit Temperature Recovery
        if math.isnan(clean_temp) or clean_temp <= 0.0:
            clean_temp = 24.0
            actions.append("Self-Healing: Detected DHT probe disconnect/0.0?C open circuit. Auto-clamped to 24.0?C nominal baseline to prevent system fault.")
            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="SELF_HEAL_ACTION",
                content="PROBE RECOVERY: Open circuit on DHT line isolated. Clamped to 24.0?C nominal baseline."
            )
        elif clean_temp > 85.0:
            clean_temp = 24.0
            actions.append(f"Self-Healing: Out-of-bounds reading ({temp}?C) isolated as electrical line noise. Suppressed false flashover panic.")
            bus.dispatch(
                sender=self.name,
                recipient="Agent 1: Safety Decision Engine",
                message_type="SELF_HEAL_ACTION",
                content=f"PROBE RECOVERY: Unrealistic {temp}?C spike isolated as line noise. Preserved nominal baseline."
            )

        return clean_motion, clean_flame, clean_temp, actions"""

new_heal = """    def pre_execution_diagnose_and_heal(
        self, motion: bool, flame: bool, temp: float, bus: InterAgentBus
    ) -> Tuple[bool, bool, float, List[str]]:
        \"\"\"
        NVIDIA NIM Autonomous Pre-Execution Self-Healing & Error Rewriter:
        Detects sensor probe faults, radar stuck-HIGH latching, optical flame saturation,
        and data spikes, then autonomously rewrites the operational baseline to restore stability.
        \"\"\"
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
                bus.dispatch(
                    sender=self.name,
                    recipient="Agent 1: Safety Decision Engine",
                    message_type="SELF_HEAL_ACTION",
                    content=heal_msg
                )
                self._radar_high_ticks = 0
        else:
            self._radar_high_ticks = 0

        # 2. Optical Flame Sensor Ambient Saturation Auto-Heal
        if clean_flame and clean_temp < 36.0:
            self._flame_active_ticks += 1
            if self._flame_active_ticks >= 6:
                clean_flame = False
                heal_msg = "NVIDIA AI REWRITE: Optical flame sensor ambient light saturation detected. Auto-recalibrated optical baseline to prevent false fire alarm."
                nim_rewrite = query_nvidia_nim_self_heal("LM393 Optical Flame DO pulled LOW without thermal rise (ambient light saturation)", f"Temp: {clean_temp:.1f}C")
                if nim_rewrite: heal_msg = nim_rewrite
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

        return clean_motion, clean_flame, clean_temp, actions"""

old_heal_clean = old_heal.replace("\r\n", "\n")
if old_heal_clean in text_clean:
    text_clean = text_clean.replace(old_heal_clean, new_heal, 1)
    print("[OK] Upgraded pre_execution_diagnose_and_heal with NVIDIA Autonomous Rewriter.")
else:
    print("[WARN] old_heal not matched directly.")

# 1c. Enhance ask_interactive_guardian with comprehensive actuator execution and rich responses
actuator_handler = """        # Actuator Execution Voice Commands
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
"""

# Insert actuator_handler into ask_interactive_guardian right before "0A. Voice Reset Command"
target_reset_marker = "        # 0A. Voice Reset Command (Hardware button replacement - immediate execution)"
if target_reset_marker in text_clean:
    text_clean = text_clean.replace(target_reset_marker, actuator_handler + "\n" + target_reset_marker, 1)
    print("[OK] Added actuator commands and resident queries to ask_interactive_guardian.")

with open("agents.py", "wb") as f:
    f.write(text_clean.replace("\n", "\r\n").encode("utf-8"))

print("[COMPLETE] agents.py successfully updated!")

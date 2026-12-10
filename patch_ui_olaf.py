# patch_ui_olaf.py - Upgrades browser-side Olaf assistant in ui.html
with open("ui.html", "rb") as f:
    text = f.read().decode("utf-8")

old_fallback = """        function generateEdgeAssistantFallback(query) {
            const q = query.toLowerCase();
            const state = localTwin.system_state;
            const temp = Number(localTwin.temperature).toFixed(1);
            const isFlame = !!localTwin.flame;
            const isMotion = !!localTwin.motion;

            if (q.includes('status') || q.includes('state')) {
                return `Smart Guardian Status: State is ${state} with ${temp}°C temperature. Flame: ${isFlame ? 'Active Fire' : 'Clear'}. Access: ${isMotion ? 'Unauthorized' : 'Authorized'}.`;
            } else if (q.includes('fire') || q.includes('flame')) {
                return isFlame ? `Active fire detected in monitored sector! Suppression mist and evacuation sirens are engaged.` : `Fire safety status is clear. Optical flame sensors register zero combustion.`;
            } else if (q.includes('temp')) {
                return `Current core temperature is ${temp}°C against an adaptive baseline ceiling of 30.0°C.`;
            } else if (q.includes('sms') || q.includes('send alert') || q.includes('flash') || q.includes('email') || q.includes('notify')) {
                dispatchEmergencySmsFromWeb();
                return `🚨 Emergency SMS and Flash Alert dispatched by Smart Guardian AI! Real SMS transmitted to BSNL SIM800L (+917793929357, +919949805658, +917075022609), and forensic photo alert emails dispatched to bhargavboyapati992@gmail.com, suraganaithanusri@gmail.com, peddinennipardhuavinash@gmail.com.`;
            } else if (q.includes('bsnl') || q.includes('sim')) {
                return `BSNL SIM800L Cellular Gateway is active. Emergency contacts: +91 7793929357, +91 9949805658, +91 7075022609. Registered Emails: bhargavboyapati992@gmail.com, suraganaithanusri@gmail.com, peddinennipardhuavinash@gmail.com.`;
            }
            return `Smart Guardian Autonomous response: Current facility state is ${state} at ${temp}°C. All sensors active. How can I assist with safety or incident logs?`;
        }"""

new_fallback = """        function generateEdgeAssistantFallback(query) {
            const q = query.toLowerCase();
            const state = localTwin.system_state || 'SAFE STATE';
            const temp = Number(localTwin.temperature || 24.0).toFixed(1);
            const isFlame = !!localTwin.flame;
            const isMotion = !!localTwin.motion;

            // 1. Actuator Voice Commands
            if (q.includes('fan on') || q.includes('vent on') || q.includes('exhaust on') || q.includes('start fan')) {
                if (typeof toggleActuator === 'function' && (!localTwin.actuators || !localTwin.actuators.ventilation)) toggleActuator('ventilation');
                return "Exhaust ventilation fan has been turned ON. Rapid air extraction engaged.";
            } else if (q.includes('fan off') || q.includes('vent off') || q.includes('exhaust off') || q.includes('stop fan')) {
                if (typeof toggleActuator === 'function' && localTwin.actuators && localTwin.actuators.ventilation) toggleActuator('ventilation');
                return "Exhaust ventilation fan has been turned OFF. Resuming quiet monitoring.";
            } else if (q.includes('lock door') || q.includes('lockdown') || q.includes('seal door')) {
                if (typeof toggleActuator === 'function' && (!localTwin.actuators || !localTwin.actuators.lockdown)) toggleActuator('lockdown');
                return "Perimeter security doors SEALED in emergency lockdown (0° servo active).";
            } else if (q.includes('unlock door') || q.includes('open door') || q.includes('unseal')) {
                if (typeof toggleActuator === 'function' && localTwin.actuators && localTwin.actuators.lockdown) toggleActuator('lockdown');
                return "Perimeter doors UNLOCKED for nominal authorized access (90° servo active).";
            } else if (q.includes('siren on') || q.includes('alarm on') || q.includes('sound alarm')) {
                if (typeof toggleActuator === 'function' && (!localTwin.actuators || !localTwin.actuators.siren)) toggleActuator('siren');
                return "High-decibel acoustic alert buzzer (GPIO 4) is now sounding active alarm!";
            } else if (q.includes('siren off') || q.includes('alarm off') || q.includes('mute') || q.includes('silence')) {
                if (typeof toggleActuator === 'function' && localTwin.actuators && localTwin.actuators.siren) toggleActuator('siren');
                return "Acoustic buzzer silenced. System returned to silent telemetry monitoring.";
            } else if (q.includes('sprinkler on') || q.includes('mist on') || q.includes('water on')) {
                if (typeof toggleActuator === 'function' && (!localTwin.actuators || !localTwin.actuators.sprinklers)) toggleActuator('sprinklers');
                return "Fire suppression water mist sprinklers are now DISCHARGING!";
            } else if (q.includes('sprinkler off') || q.includes('mist off') || q.includes('water off')) {
                if (typeof toggleActuator === 'function' && localTwin.actuators && localTwin.actuators.sprinklers) toggleActuator('sprinklers');
                return "Fire suppression sprinklers returned to standby.";
            } else if (q.includes('light on') || q.includes('white light on') || q.includes('night vision on')) {
                if (typeof toggleWhiteLight === 'function') toggleWhiteLight(true);
                return "Pure white illumination floodlight activated for camera identification.";
            } else if (q.includes('light off') || q.includes('white light off') || q.includes('night vision off')) {
                if (typeof toggleWhiteLight === 'function') toggleWhiteLight(false);
                return "Illumination light turned off. Resuming hazard status LED glow.";
            } else if (q.includes('reset') || q.includes('clear alert') || q.includes('safe state')) {
                if (typeof triggerSystemReset === 'function') triggerSystemReset();
                return "System reset initiated! All sirens muted, baseline restored to nominal Safe State (Emerald Green).";
            }

            // 2. Stage Commands
            if (q.includes('stage 1') || q.includes('safe')) {
                if (typeof triggerHardwareStage === 'function') triggerHardwareStage(1);
                return "Commanded Stage 1: Facility restored to Safe State (Emerald Green).";
            } else if (q.includes('stage 2') || q.includes('motion alert') || q.includes('unauthorized')) {
                if (typeof triggerHardwareStage === 'function') triggerHardwareStage(2);
                return "Commanded Stage 2: Unauthorized Motion Alert (Cyan / Blue).";
            } else if (q.includes('stage 3') || q.includes('warning') || q.includes('thermal creep')) {
                if (typeof triggerHardwareStage === 'function') triggerHardwareStage(3);
                return "Commanded Stage 3: AI Thermal Creep Warning (Warm Amber).";
            } else if (q.includes('stage 4') || q.includes('fire')) {
                if (typeof triggerHardwareStage === 'function') triggerHardwareStage(4);
                return "Commanded Stage 4: Critical Fire Alert (Crimson Red).";
            } else if (q.includes('stage 5') || q.includes('multi') || q.includes('high risk')) {
                if (typeof triggerHardwareStage === 'function') triggerHardwareStage(5);
                return "Commanded Stage 5: Multi-Hazard Critical Alert (Magenta / Purple).";
            }

            // 3. Information Queries
            if (q.includes('who is authorized') || q.includes('who are authorized') || q.includes('residents') || q.includes('faces')) {
                return "Authorized facility residents enrolled in facial and voice biometrics: Bhargav, Navya, Nayana, and Thanusri. Unrecognized persons trigger Stage 2 Motion and Intrusion alerts.";
            } else if (q.includes('who are you') || q.includes('what are you') || q.includes('introduce')) {
                return "I am Olaf, your cognitive facility safety assistant powered by NVIDIA NIM Nemotron and multi-agent sensor fusion. I monitor microwave radar, optical flame, thermal, and camera feeds 24/7.";
            } else if (q.includes('status') || q.includes('state')) {
                return `Smart Guardian Status: State is ${state} with ${temp}°C temperature. Flame: ${isFlame ? 'Active Fire' : 'Clear'}. Access: ${isMotion ? 'Unauthorized' : 'Authorized'}.`;
            } else if (q.includes('fire') || q.includes('flame')) {
                return isFlame ? `Active fire detected in monitored sector! Suppression mist and evacuation sirens are engaged.` : `Fire safety status is clear. Optical flame sensors register zero combustion.`;
            } else if (q.includes('temp') || q.includes('heat')) {
                return `Current core temperature is ${temp}°C against an adaptive baseline ceiling of 30.0°C.`;
            } else if (q.includes('sms') || q.includes('send alert') || q.includes('flash') || q.includes('email') || q.includes('notify')) {
                dispatchEmergencySmsFromWeb();
                return `🚨 Emergency SMS and Flash Alert dispatched by Smart Guardian AI! Real SMS transmitted to BSNL SIM800L (+917793929357, +919949805658, +917075022609), and forensic photo alert emails dispatched to bhargavboyapati992@gmail.com, suraganaithanusri@gmail.com, peddinennipardhuavinash@gmail.com.`;
            } else if (q.includes('bsnl') || q.includes('sim')) {
                return `BSNL SIM800L Cellular Gateway is active. Emergency contacts: +91 7793929357, +91 9949805658, +91 7075022609. Registered Emails: bhargavboyapati992@gmail.com, suraganaithanusri@gmail.com, peddinennipardhuavinash@gmail.com.`;
            }

            return `Smart Guardian Autonomous Sentinel: Facility is currently in ${state} at ${temp}°C. Microwave radar on GPIO 23 is ${isMotion ? 'detecting movement' : 'clear'}, optical flame on GPIO 22 is ${isFlame ? 'ACTIVE FIRE' : 'nominal'}, and CSI camera is streaming. I can toggle ventilation, lockdown doors, sirens, or explain security logs.`;
        }"""

old_fb_clean = old_fallback.replace("\r\n", "\n")
text_clean = text.replace("\r\n", "\n")

if old_fb_clean in text_clean:
    text_clean = text_clean.replace(old_fb_clean, new_fallback, 1)
    print("[OK] Replaced generateEdgeAssistantFallback in ui.html with comprehensive cognitive engine.")
else:
    print("[WARN] old_fallback not matched in ui.html directly.")

with open("ui.html", "wb") as f:
    f.write(text_clean.replace("\n", "\r\n").encode("utf-8"))

print("[COMPLETE] ui.html successfully updated!")

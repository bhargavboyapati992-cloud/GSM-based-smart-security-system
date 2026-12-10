import os
# patch_agents_and_ui_olaf.py - Updates agents.py and ui.html for robust Olaf assistant and self-healing
import re

# 1. Update agents.py
with open("agents.py", "r", encoding="utf-8") as f:
    agents_code = f.read()

# Add physical MQTT / Serial sync to self-healing radar stuck high in Agent 4
old_self_heal_radar = '''            if self._radar_high_ticks >= 6:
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
                self._radar_high_ticks = 0'''

new_self_heal_radar = '''            if self._radar_high_ticks >= 6:
                clean_motion = False
                heal_msg = "NVIDIA AI REWRITE: Radar pin continuously HIGH >6s. Autonomously zeroed baseline & cleared motion latch to restore Safe State."
                nim_rewrite = query_nvidia_nim_self_heal("RCWL-0516 Doppler Radar pin latched HIGH >6 seconds without optical confirmation", "Zone clear")
                if nim_rewrite: heal_msg = nim_rewrite
                actions.append(heal_msg)
                publish_mqtt_nonblocking("guardian_ai/batch9/command", "CMD:RADAR_AUTO")
                bus.dispatch(
                    sender=self.name,
                    recipient="Agent 1: Safety Decision Engine",
                    message_type="SELF_HEAL_ACTION",
                    content=heal_msg
                )
                self._radar_high_ticks = 0'''

if old_self_heal_radar in agents_code:
    agents_code = agents_code.replace(old_self_heal_radar, new_self_heal_radar)
    print("[agents.py] Added CMD:RADAR_AUTO MQTT broadcast to Agent 4 self-healing!")

# Add physical MQTT / Serial sync to flame saturation in Agent 4
old_self_heal_flame = '''            if self._flame_active_ticks >= 6:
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
                self._flame_active_ticks = 0'''

new_self_heal_flame = '''            if self._flame_active_ticks >= 6:
                clean_flame = False
                heal_msg = "NVIDIA AI REWRITE: Optical flame sensor ambient light saturation detected. Auto-recalibrated optical baseline to prevent false fire alarm."
                nim_rewrite = query_nvidia_nim_self_heal("LM393 Optical Flame DO pulled LOW without thermal rise (ambient light saturation)", f"Temp: {clean_temp:.1f}C")
                if nim_rewrite: heal_msg = nim_rewrite
                actions.append(heal_msg)
                publish_mqtt_nonblocking("guardian_ai/batch9/command", "CMD:CAL_FLAME")
                bus.dispatch(
                    sender=self.name,
                    recipient="Agent 1: Safety Decision Engine",
                    message_type="SELF_HEAL_ACTION",
                    content=heal_msg
                )
                self._flame_active_ticks = 0'''

if old_self_heal_flame in agents_code:
    agents_code = agents_code.replace(old_self_heal_flame, new_self_heal_flame)
    print("[agents.py] Added CMD:CAL_FLAME MQTT broadcast to Agent 4 self-healing!")

# Fix if/elif logic in ask_interactive_guardian
old_q_flow = '''        # 0A. Voice Reset Command (Hardware button replacement - immediate execution)
        if any(w in cleaned_q for w in ["reset", "clear alert", "stop alarm", "safe state", "set to safe", "cancel siren", "all clear", "set reset"]):'''

new_q_flow = '''        # 0A. Voice Reset Command (Hardware button replacement - immediate execution)
        elif any(w in cleaned_q for w in ["reset", "clear alert", "stop alarm", "safe state", "set to safe", "cancel siren", "all clear", "set reset"]):'''

if old_q_flow in agents_code:
    agents_code = agents_code.replace(old_q_flow, new_q_flow)
    print("[agents.py] Fixed if/elif flow in ask_interactive_guardian!")

old_nim_else = '''        # 0C. Query NVIDIA NIM for deep cognitive intelligence
        else:'''

new_nim_else = '''        # 0C. Query NVIDIA NIM for deep cognitive intelligence
        elif not response_text:'''

if old_nim_else in agents_code:
    agents_code = agents_code.replace(old_nim_else, new_nim_else)
    print("[agents.py] Protected response_text from being overwritten by NVIDIA NIM query!")

with open("agents.py", "w", encoding="utf-8") as f:
    f.write(agents_code)

# 2. Update ui.html
with open("ui.html", "r", encoding="utf-8") as f:
    ui_code = f.read()

# Enhance generateEdgeAssistantFallback in ui.html
old_fallback_func = '''        function generateEdgeAssistantFallback(query) {
            const q = query.toLowerCase();
            const state = localTwin.system_state || 'SAFE STATE';
            const temp = Number(localTwin.temperature || 24.0).toFixed(1);
            const isFlame = !!localTwin.flame;
            const isMotion = !!localTwin.motion;'''

new_fallback_func = '''        function generateEdgeAssistantFallback(query) {
            const q = query.toLowerCase();
            const state = localTwin.system_state || 'SAFE STATE';
            const temp = Number(localTwin.temperature || 24.0).toFixed(1);
            const isFlame = !!localTwin.flame;
            const isMotion = !!localTwin.motion;

            // Common greetings and casual interactions
            if (q.includes('hello') || q.includes('hi') || q.includes('hey') || q.includes('good morning') || q.includes('good evening') || q.includes('namaste')) {
                return `Hello! Olaf Smart Guardian AI is active and monitoring all systems. Current facility status is ${state} at ${temp}°C. How can I assist you with safety, sensors, or actuators?`;
            } else if (q.includes('how are you') || q.includes('how r u') || q.includes('feeling')) {
                return `I am operating at peak efficiency! All 4 autonomous AI agents are synchronized, microwave radar is calibrated, and the physical safety baseline is holding at ${temp}°C.`;
            } else if (q.includes('help') || q.includes('commands') || q.includes('what can i say')) {
                return "You can ask me to: 'Turn on fan', 'Lock/unlock doors', 'Sound/mute siren', 'Activate sprinklers', 'Check temperature', 'Who is authorized', 'Send emergency SMS', or 'System reset'.";
            }'''

if old_fallback_func in ui_code:
    ui_code = ui_code.replace(old_fallback_func, new_fallback_func)
    print("[ui.html] Enhanced edge fallback with rich greetings and command help!")

# Also update index.html if present
if os.path.exists("index.html"):
    with open("index.html", "r", encoding="utf-8") as f:
        idx_code = f.read()
    if old_fallback_func in idx_code:
        idx_code = idx_code.replace(old_fallback_func, new_fallback_func)
        with open("index.html", "w", encoding="utf-8") as f:
            f.write(idx_code)
        print("[index.html] Enhanced edge fallback with rich greetings!")

with open("ui.html", "w", encoding="utf-8") as f:
    f.write(ui_code)

print("[SUCCESS] Patched agents.py and ui.html for interactive Olaf assistant!")

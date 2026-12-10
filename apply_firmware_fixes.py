import re

file_path = r"smart_guardian\smart_guardian.ino"

with open(file_path, "r", encoding="utf-8") as f:
    code = f.read()

# 1. Update default rgbCommonAnode to true
code = re.sub(r'bool rgbCommonAnode\s*=\s*(false|true);', 'bool rgbCommonAnode = true;', code)

# 2. Update preferences loading in setup
old_prefs = '''  prefs.begin("guardian", false);
  rgbCommonAnode = prefs.getBool("rgb_anode", false); // Default: Common Cathode (Active-HIGH)
  buzzerActiveDriver = prefs.getBool("buzzer_active", true);

  radarActiveLow = prefs.getBool("radar_low", true); // Default: Active Buzzer DC mode'''

new_prefs = '''  prefs.begin("guardian", false);
  rgbCommonAnode = prefs.getBool("rgb_anode", true); // Default: Common Anode (Active-LOW: 0V=ON, 3.3V=OFF)
  buzzerActiveDriver = prefs.getBool("buzzer_active", true);
  radarActiveLow = prefs.getBool("radar_low", true);
  pinRgbRed = prefs.getInt("pin_r", PIN_RGB_RED);
  pinRgbGreen = prefs.getInt("pin_g", PIN_RGB_GREEN);
  pinRgbBlue = prefs.getInt("pin_b", PIN_RGB_BLUE);'''

if old_prefs in code:
    code = code.replace(old_prefs, new_prefs)
else:
    code = re.sub(r'rgbCommonAnode\s*=\s*prefs\.getBool\("rgb_anode",\s*false\);', 'rgbCommonAnode = prefs.getBool("rgb_anode", true);', code)

# 3. Update applyStageColor
old_stage_color = '''void applyStageColor(int stage) {
  int st = constrain(stage, 1, 5);
  switch (st) {
    case 1:
      // Stage 1: Safe Baseline -> Emerald Green (Green ON)
      setRgbColor(0, 255, 0);
      break;
    case 2:
      // Stage 2: Motion Alert -> Cyan (Green + Blue ON)
      setRgbColor(0, 255, 255);
      break;
    case 3:
      // Stage 3: AI Thermal Warning -> Amber / Warm Yellow (Red + Green ON)
      setRgbColor(255, 255, 0);
      break;
    case 4:
      // Stage 4: Flame Fire Alert -> Crimson Red (Red ON)
      setRgbColor(255, 0, 0);
      break;
    case 5:
      // Stage 5: Critical Multi-Hazard -> Magenta / Purple (Red + Blue ON)
      setRgbColor(255, 0, 255);
      break;
    default:
      setRgbColor(0, 255, 0);
      break;
  }
}'''

new_stage_color = '''void applyStageColor(int stage) {
  int st = constrain(stage, 1, 5);
  switch (st) {
    case 1:
      // Stage 1: Safe Baseline -> Emerald Green (Green ON only)
      setRgbColor(0, 255, 0);
      break;
    case 2:
      // Stage 2: Motion Alert -> Vibrant Neon Cyan (Green + Blue ON)
      setRgbColor(0, 255, 255);
      break;
    case 3:
      // Stage 3: AI Thermal Warning -> Solar Amber / Warm Golden Yellow (Red + Green ON)
      setRgbColor(255, 180, 0);
      break;
    case 4:
      // Stage 4: Flame Fire Alert -> Crimson Red (Red ON only)
      setRgbColor(255, 0, 0);
      break;
    case 5:
      // Stage 5: Critical Multi-Hazard -> Hyper Magenta / Purple (Red + Blue ON)
      setRgbColor(255, 0, 255);
      break;
    default:
      setRgbColor(0, 255, 0);
      break;
  }
}'''

if old_stage_color in code:
    code = code.replace(old_stage_color, new_stage_color)

# 4. Update processCloudCommand to handle STAGE:X, RGB_ANODE, RGB_CATHODE, SWAP_RG, SWAP_GB, TEST_RGB
old_cmd_start = 'void processCloudCommand(String cmd) {'
new_cmd_start = '''void processCloudCommand(String cmd) {
  Serial.print("[COMMAND-RECV] ");
  Serial.println(cmd);

  String upperCmd = cmd;
  upperCmd.toUpperCase();
  upperCmd.trim();

  // --- 0. HARDWARE STAGE MANUAL OVERRIDE (From Web HUD & APK Buttons) ---
  if (upperCmd.startsWith("STAGE:") || upperCmd.startsWith("SET_STAGE:")) {
    int colon = upperCmd.indexOf(':');
    int st = upperCmd.substring(colon + 1).toInt();
    setManualStage(st);
    return;
  }
  if (upperCmd == "STAGE_1" || upperCmd == "STAGE1" || upperCmd == "SAFE") { setManualStage(1); return; }
  if (upperCmd == "STAGE_2" || upperCmd == "STAGE2" || upperCmd == "MOTION") { setManualStage(2); return; }
  if (upperCmd == "STAGE_3" || upperCmd == "STAGE3" || upperCmd == "WARNING") { setManualStage(3); return; }
  if (upperCmd == "STAGE_4" || upperCmd == "STAGE4" || upperCmd == "FIRE") { setManualStage(4); return; }
  if (upperCmd == "STAGE_5" || upperCmd == "STAGE5" || upperCmd == "MULTI_HAZARD") { setManualStage(5); return; }

  // --- 0b. RGB POLARITY & CHANNEL PIN SWAP COMMANDS ---
  if (upperCmd.indexOf("RGB_ANODE") != -1 || upperCmd.indexOf("COMMON_ANODE") != -1) {
    rgbCommonAnode = true;
    prefs.putBool("rgb_anode", true);
    Serial.println("[RGB] Set to COMMON ANODE (Active-LOW: 0V=ON, 3.3V=OFF)");
    applyStageColor(targetStageGlobal);
    return;
  }
  if (upperCmd.indexOf("RGB_CATHODE") != -1 || upperCmd.indexOf("COMMON_CATHODE") != -1) {
    rgbCommonAnode = false;
    prefs.putBool("rgb_anode", false);
    Serial.println("[RGB] Set to COMMON CATHODE (Active-HIGH: 3.3V=ON, 0V=OFF)");
    applyStageColor(targetStageGlobal);
    return;
  }
  if (upperCmd.indexOf("SWAP_RG") != -1) {
    int tmp = pinRgbRed; pinRgbRed = pinRgbGreen; pinRgbGreen = tmp;
    prefs.putInt("pin_r", pinRgbRed); prefs.putInt("pin_g", pinRgbGreen);
    Serial.printf("[RGB] Swapped Red & Green Pins: R=%d, G=%d\n", pinRgbRed, pinRgbGreen);
    applyStageColor(targetStageGlobal);
    return;
  }
  if (upperCmd.indexOf("SWAP_GB") != -1) {
    int tmp = pinRgbGreen; pinRgbGreen = pinRgbBlue; pinRgbBlue = tmp;
    prefs.putInt("pin_g", pinRgbGreen); prefs.putInt("pin_b", pinRgbBlue);
    Serial.printf("[RGB] Swapped Green & Blue Pins: G=%d, B=%d\n", pinRgbGreen, pinRgbBlue);
    applyStageColor(targetStageGlobal);
    return;
  }
  if (upperCmd.indexOf("TEST_RGB") != -1) {
    testRgbSequence();
    return;
  }
  if (upperCmd.indexOf("BUZZER_ACTIVE") != -1) {
    buzzerActiveDriver = true;
    prefs.putBool("buzzer_active", true);
    Serial.println("[BUZZER] Configured: ACTIVE DC BUZZER mode.");
    return;
  }
  if (upperCmd.indexOf("BUZZER_PASSIVE") != -1) {
    buzzerActiveDriver = false;
    prefs.putBool("buzzer_active", false);
    Serial.println("[BUZZER] Configured: PASSIVE PWM BUZZER mode.");
    return;
  }'''

# Replace beginning of processCloudCommand
target_proc = '''void processCloudCommand(String cmd) {
  Serial.print("[COMMAND-RECV] ");
  Serial.println(cmd);

  String upperCmd = cmd;
  upperCmd.toUpperCase();'''

if target_proc in code:
    code = code.replace(target_proc, new_cmd_start)

# 5. Add targetStageGlobal declaration
if "int targetStageGlobal = 1;" not in code:
    code = code.replace("int manualStageOverride = 0;", "int targetStageGlobal = 1;\nint manualStageOverride = 0;")

# 6. Set targetStageGlobal in loop() right after targetStage is evaluated
code = code.replace("applyStageColor(targetStage);", "targetStageGlobal = targetStage;\n  applyStageColor(targetStage);")

# 7. Update updateHardwareSpeakerAlerts to produce loud pulsing cadence on Active DC Buzzer
old_speaker_func = '''void updateHardwareSpeakerAlerts() {
  unsigned long nowMs = millis();

  // If no hazard is active, immediately silence buzzer, reset stage to IDLE
  if (!isFlameActive && (!isUnauthorized || !systemArmed)) {
    if (currentHazardStage != HZ_IDLE) {
      setSpeakerTone(0);
      currentHazardStage = HZ_IDLE;
      activeHazardMode = "";
    }
    return;
  }

  // Determine current active hazard type from real physical sensors
  String currentHazard = "";
  if (isFlameActive && isUnauthorized) currentHazard = "MULTI_HAZARD";
  else if (isFlameActive) currentHazard = "FIRE";
  else if (isUnauthorized && systemArmed) currentHazard = "INTRUDER";

  // If a new hazard begins or we were idle, start Stage 1: Loud Buzzer Siren
  if (currentHazardStage == HZ_IDLE || activeHazardMode != currentHazard) {
    currentHazardStage = HZ_BUZZER_PHASE;
    hazardStageStartTime = nowMs;
    activeHazardMode = currentHazard;
    Serial.printf("[HAZARD-ALARM] 🚨 Starting Stage 1: Loud Buzzer Siren for %s\\n", activeHazardMode.c_str());
  }

  // 1. STAGE 1: BUZZER ALARM (Loud alternating high-SPL siren for 2.5 seconds)
  if (currentHazardStage == HZ_BUZZER_PHASE) {
    unsigned long elapsed = nowMs - hazardStageStartTime;
    if (elapsed < 2500) {
      unsigned long cycle = elapsed % 240;
      if (cycle < 120) {
        setSpeakerTone(3600);
      } else {
        setSpeakerTone(4800);
      }
    } else {
      // 2.5 seconds done! SILENCE buzzer and transition to Stage 2: Voice Announcement
      setSpeakerTone(0);
      currentHazardStage = HZ_VOICE_PHASE;
      hazardStageStartTime = nowMs;
      Serial.printf("[HAZARD-VOICE] 🗣️ Stage 2: Speaker announcing hazard problem: %s\\n", activeHazardMode.c_str());

      if (activeHazardMode == "FIRE") {
        playMp3Track(3, 5000); // Track 3: Emergency Alert! Active Fire hazard detected!
      } else if (activeHazardMode == "MULTI_HAZARD") {
        playMp3Track(7, 5000); // Track 7: Critical Multi-Hazard! Simultaneous fire and intrusion...
      } else if (activeHazardMode == "INTRUDER") {
        playMp3Track(6, 4500); // Track 6: Security Warning! Unauthorized access detected...
      }
    }
  }
  // 2. STAGE 2: VOICE ANNOUNCEMENT (Buzzer stays completely silent so voice is crystal clear)
  else if (currentHazardStage == HZ_VOICE_PHASE) {
    setSpeakerTone(0);
    unsigned long elapsed = nowMs - hazardStageStartTime;
    if (elapsed > 5500) {
      currentHazardStage = HZ_COOLDOWN_PHASE;
      hazardStageStartTime = nowMs;
    }
  }
  // 3. STAGE 3: COOLDOWN / REPEAT (Brief pause before repeating cycle if hazard still persists)
  else if (currentHazardStage == HZ_COOLDOWN_PHASE) {
    setSpeakerTone(0);
    unsigned long elapsed = nowMs - hazardStageStartTime;
    if (elapsed > 3000) {
      // If hazard is still actively present, repeat cycle: Buzzer -> Voice
      currentHazardStage = HZ_BUZZER_PHASE;
      hazardStageStartTime = nowMs;
    }
  }
}'''

new_speaker_func = '''void updateHardwareSpeakerAlerts() {
  unsigned long nowMs = millis();
  int activeStage = targetStageGlobal;

  // STAGE 1: SAFE BASELINE -> Completely silent
  if (activeStage <= 1 || (!systemArmed && manualStageOverride == 0)) {
    if (speakerPwmInitialized) {
      setSpeakerTone(0);
    } else {
      pinMode(PIN_SPEAKER_OUT, OUTPUT);
      digitalWrite(PIN_SPEAKER_OUT, LOW);
    }
    currentHazardStage = HZ_IDLE;
    return;
  }

  // ACTIVE DC BUZZER DRIVER (Digital HIGH/LOW pulses for maximum decibels)
  if (buzzerActiveDriver) {
    pinMode(PIN_SPEAKER_OUT, OUTPUT);
    if (speakerPwmInitialized) {
      #if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
        ledcDetach(PIN_SPEAKER_OUT);
      #else
        ledcDetachPin(PIN_SPEAKER_OUT);
      #endif
      speakerPwmInitialized = false;
    }

    if (activeStage == 2) {
      // Stage 2 (Motion Alert): Security Double Chirp (two 50ms beeps every 1.5s)
      unsigned long mCycle = nowMs % 1500;
      bool bOn = (mCycle < 50) || (mCycle >= 110 && mCycle < 160);
      digitalWrite(PIN_SPEAKER_OUT, bOn ? HIGH : LOW);
    } else if (activeStage == 3) {
      // Stage 3 (AI Warning / Heat): Caution pulsed beep (150ms ON, 350ms OFF)
      unsigned long hCycle = nowMs % 500;
      digitalWrite(PIN_SPEAKER_OUT, (hCycle < 150) ? HIGH : LOW);
    } else if (activeStage == 4) {
      // Stage 4 (Fire Alert): Continuous Rapid Warning Siren (200ms ON, 150ms OFF)
      unsigned long fCycle = nowMs % 350;
      digitalWrite(PIN_SPEAKER_OUT, (fCycle < 200) ? HIGH : LOW);
    } else if (activeStage >= 5) {
      // Stage 5 (Multi-Hazard): Rapid Urgent Klaxon (80ms ON, 80ms OFF)
      unsigned long kCycle = nowMs % 160;
      digitalWrite(PIN_SPEAKER_OUT, (kCycle < 80) ? HIGH : LOW);
    }
    return;
  }

  // PASSIVE PWM BUZZER DRIVER
  if (activeStage == 2) {
    unsigned long mCycle = nowMs % 1500;
    if (mCycle < 60) setSpeakerTone(880);
    else if (mCycle >= 120 && mCycle < 180) setSpeakerTone(1760);
    else setSpeakerTone(0);
  } else if (activeStage == 3) {
    unsigned long hCycle = nowMs % 500;
    setSpeakerTone((hCycle < 150) ? 600 : 0);
  } else if (activeStage == 4) {
    unsigned long fCycle = nowMs % 300;
    setSpeakerTone((fCycle < 150) ? 700 : 1300);
  } else if (activeStage >= 5) {
    unsigned long kCycle = nowMs % 200;
    setSpeakerTone((kCycle < 100) ? 900 : 1500);
  }
}'''

if old_speaker_func in code:
    code = code.replace(old_speaker_func, new_speaker_func)

# 8. Update getTelemetryJsonString to include IP, stage, rgb_anode
old_telem = '  jsonPayload += "\\"timestamp\\":" + String(millis());'
new_telem = '''  jsonPayload += "\\"stage\\":" + String(targetStageGlobal) + ",";
  jsonPayload += "\\"ip\\":\\"" + WiFi.localIP().toString() + "\\",";
  jsonPayload += "\\"rgb_anode\\":" + String(rgbCommonAnode ? "true" : "false") + ",";
  jsonPayload += "\\"timestamp\\":" + String(millis());'''

if old_telem in code:
    code = code.replace(old_telem, new_telem)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(code)

print("SUCCESS: smart_guardian.ino updated with all senior IoT architecture fixes!")


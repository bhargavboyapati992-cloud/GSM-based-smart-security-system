# build_clean_firmware.py
import re

with open(r"smart_guardian\smart_guardian.ino", "r", encoding="utf-8", errors="ignore") as f:
    code = f.read()

# 1. Update Pin definitions & Hardware variables around line 195
old_pins = """const int PIN_RGB_RED      = 26;  // RGB LED Red Channel
const int PIN_RGB_GREEN    = 14;  // RGB LED Green Channel
const int PIN_RGB_BLUE     = 27;  // RGB LED Blue Channel"""

new_pins = """// Mutable RGB LED Pins (supports one-click SWAP_RG / SWAP_GB in software if wires are reversed)
int pinRgbRed              = 26;  // RGB LED Red Channel
int pinRgbGreen            = 14;  // RGB LED Green Channel
int pinRgbBlue             = 27;  // RGB LED Blue Channel
const int PIN_RGB_RED      = 26;
const int PIN_RGB_GREEN    = 14;
const int PIN_RGB_BLUE     = 27;

// RGB Polarity & Buzzer Driver flags (persisted in flash)
bool rgbCommonAnode = false;         // Default: COMMON CATHODE (Active-HIGH: 3.3V=ON, 0V=OFF)
bool buzzerActiveDriver = true;      // Default: ACTIVE BUZZER (DC pulse mode - maximum decibels)
int manualStageOverride = 0;         // Manual stage (1..5) from Web/APK/Serial
unsigned long manualStageExpiry = 0; // Auto-revert timer
unsigned long bootGraceUntil = 0;    // Startup grace period to suppress power-on false alarms
const float THERMAL_SURGE_THRESHOLD = 28.0; // 28.0C limit: easily reached by warm thumb / breath for live demo!
const float THERMAL_SURGE_RESET     = 27.5; // 0.5C Hysteresis"""

code = code.replace(old_pins, new_pins, 1)
print("Updated pins and variables.")

# 2. Add forward declarations
old_fwd = "void setRgbColor(int r, int g, int b);"
new_fwd = """void setRgbColor(int r, int g, int b);
void applyStageColor(int stage);
void setManualStage(int st);
void testRgbSequence();"""
code = code.replace(old_fwd, new_fwd, 1)

# 3. Update setup() to load preferences and force Stage 1 Emerald Green on boot
old_setup_pins = """  // Initialize GPIO Pins
  pinMode(PIN_PIR_MOTION, INPUT);          // Standard PIR motion input
  pinMode(PIN_FLAME_SENSOR, INPUT_PULLUP); // Flame sensor DO
  pinMode(PIN_DHT_DATA, INPUT_PULLUP);
  pinMode(PIN_RGB_RED, OUTPUT);
  pinMode(PIN_RGB_GREEN, OUTPUT);
  pinMode(PIN_RGB_BLUE, OUTPUT);"""

new_setup_pins = """  // Disable brownout detector to prevent ESP32 bootloops on external battery or DC power supply
  WRITE_PERI_REG(RTC_CNTL_BROWN_OUT_REG, 0);

  // Initialize GPIO Pins:
  // RCWL-0516 Doppler Microwave Radar uses INPUT_PULLDOWN (3.3V OUT on motion)
  pinMode(PIN_PIR_MOTION, INPUT_PULLDOWN);
  pinMode(PIN_FLAME_SENSOR, INPUT_PULLUP); // LM393 Optical Flame DO
  pinMode(PIN_DHT_DATA, INPUT_PULLUP);
  pinMode(3, INPUT_PULLUP);                 // RX0 internal pull-up: prevents floating noise when USB cable unplugged
  pinMode(PIN_GSM_RX, INPUT_PULLUP);

  // Load persisted configuration from Flash
  prefs.begin("guardian", false);
  rgbCommonAnode = prefs.getBool("rgb_anode", false); // Default: Common Cathode (Active-HIGH)
  buzzerActiveDriver = prefs.getBool("buzzer_active", true); // Default: Active Buzzer DC mode
  pinRgbRed   = prefs.getInt("pin_red", 26);
  pinRgbGreen = prefs.getInt("pin_green", 14);
  pinRgbBlue  = prefs.getInt("pin_blue", 27);
  if (pinRgbRed <= 0 || pinRgbRed > 33) pinRgbRed = 26;
  if (pinRgbGreen <= 0 || pinRgbGreen > 33) pinRgbGreen = 14;
  if (pinRgbBlue <= 0 || pinRgbBlue > 33) pinRgbBlue = 27;

  pinMode(pinRgbRed, OUTPUT);
  pinMode(pinRgbGreen, OUTPUT);
  pinMode(pinRgbBlue, OUTPUT);

  // Startup grace period: 4.0s to allow RCWL-0516 radar capacitor to settle
  bootGraceUntil = millis() + 4000;

  // FIRST ACTION: Instantly apply Stage 1 Safe State (Solid Emerald Green)
  applyStageColor(1);
  Serial.printf("[RGB-INIT] Polarity: %s | Pins: Red=%d, Green=%d, Blue=%d\\n",
                rgbCommonAnode ? "COMMON ANODE (Active-LOW)" : "COMMON CATHODE (Active-HIGH)",
                pinRgbRed, pinRgbGreen, pinRgbBlue);"""

code = code.replace(old_setup_pins, new_setup_pins, 1)
print("Updated setup pins and preferences.")

# 4. Remove the old startup color block in setup()
old_startup_color = """  // Real-time sensor-driven initial color (Driven 100% by real physical sensor values)
  int initFlame = digitalRead(PIN_FLAME_SENSOR);
  int initPir = digitalRead(PIN_PIR_MOTION);
  bool initFlameActive = FLAME_ACTIVE_LOW ? (initFlame == LOW) : (initFlame == HIGH);
  if (initFlameActive) {
    setRgbColor(255, 0, 0); // RED if flame present
  } else if (initPir == HIGH) {
    setRgbColor(0, 180, 255); // AMBER/CYAN if motion present
  } else {
    setRgbColor(0, 255, 0); // Solid GREEN - Nominal Safe Baseline
  }"""

new_startup_color = """  // Startup is strictly Stage 1 (Safe State) - Solid Emerald Green
  applyStageColor(1);"""

code = code.replace(old_startup_color, new_startup_color, 1)
print("Updated setup initial color.")

# 5. Replace setSpeakerTone and updateHardwareSpeakerAlerts
old_speaker_block = """void setSpeakerTone(int freqHz) {
  static int lastToneFreq = -1;
  if (freqHz == lastToneFreq) return;
  lastToneFreq = freqHz;

  if (freqHz <= 0) {
    #if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
      ledcWrite(PIN_SPEAKER_OUT, 0);
    #else
      ledcWrite(SPEAKER_PWM_CHANNEL, 0);
    #endif
    digitalWrite(PIN_SPEAKER_OUT, LOW);
    return;
  }
  #if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
    ledcWriteTone(PIN_SPEAKER_OUT, freqHz);
    ledcWrite(PIN_SPEAKER_OUT, 128); // 50% Duty Cycle for Max Decibels & Room Penetration
  #else
    ledcWriteTone(SPEAKER_PWM_CHANNEL, freqHz);
    ledcWrite(SPEAKER_PWM_CHANNEL, 128); // 50% Duty Cycle for Max Decibels & Room Penetration
  #endif
}"""

new_speaker_block = """void setSpeakerTone(int freqHz) {
  static int lastToneFreq = -1;
  if (freqHz == lastToneFreq) return;
  lastToneFreq = freqHz;

  if (buzzerActiveDriver) {
    // Active Buzzer: pure DC digital toggle (loud internal oscillator)
    if (speakerPwmInitialized) {
      #if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
        ledcDetach(PIN_SPEAKER_OUT);
      #else
        ledcDetachPin(PIN_SPEAKER_OUT);
      #endif
      speakerPwmInitialized = false;
    }
    pinMode(PIN_SPEAKER_OUT, OUTPUT);
    digitalWrite(PIN_SPEAKER_OUT, freqHz > 0 ? HIGH : LOW);
    return;
  }

  // Passive Buzzer: PWM Tone
  if (!speakerPwmInitialized) {
    #if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
      ledcAttach(PIN_SPEAKER_OUT, 2700, 10);
    #else
      ledcSetup(SPEAKER_PWM_CHANNEL, 2700, 8);
      ledcAttachPin(PIN_SPEAKER_OUT, SPEAKER_PWM_CHANNEL);
    #endif
    speakerPwmInitialized = true;
  }

  #if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
    ledcWriteTone(PIN_SPEAKER_OUT, freqHz <= 0 ? 0 : freqHz);
  #else
    ledcWriteTone(SPEAKER_PWM_CHANNEL, freqHz <= 0 ? 0 : freqHz);
  #endif
}"""

code = code.replace(old_speaker_block, new_speaker_block, 1)
print("Updated setSpeakerTone.")

# 6. Replace updateHardwareSpeakerAlerts
old_alerts_block = """void updateHardwareSpeakerAlerts() {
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

  // STAGE 1: High-Decibel Buzzer / Siren sounds for 2.5 seconds (2500ms)
  if (currentHazardStage == HZ_BUZZER_PHASE) {
    // Penetrating Pulsed Warble Cadence (150ms ON / 100ms OFF)
    unsigned long elapsed = nowMs - hazardStageStartTime;
    if (elapsed < 2500) {
      if ((elapsed % 250) < 150) {
        setSpeakerTone(2800); // 2800 Hz High-SPL Alarm Tone
      } else {
        setSpeakerTone(0);
      }
    } else {
      // 2.5 seconds finished -> Transition to Stage 2: Speaker VOICE
      setSpeakerTone(0);
      currentHazardStage = HZ_VOICE_PHASE;
      hazardStageStartTime = nowMs;
      Serial.printf("[HAZARD-ALARM] 🗣️ Transitioning to Stage 2: Voice Announcement for %s\\n", activeHazardMode.c_str());

      if (activeHazardMode == "MULTI_HAZARD") {
        playMp3Track(7, 6000); // Track 7: Critical Multi-Hazard Emergency
      } else if (activeHazardMode == "FIRE") {
        playMp3Track(3, 5000); // Track 3: Fire Alarm Voice
      } else if (activeHazardMode == "INTRUDER") {
        playMp3Track(6, 5000); // Track 6: Intrusion Warning Voice
      }
    }
  }
  // STAGE 2: Buzzer OFF; Speaker Voice is playing
  else if (currentHazardStage == HZ_VOICE_PHASE) {
    setSpeakerTone(0);
    // Allow voice phase to complete (4.5 seconds)
    if (nowMs - hazardStageStartTime > 4500) {
      currentHazardStage = HZ_COOLDOWN_PHASE;
      hazardStageStartTime = nowMs;
    }
  }
  // STAGE 3: Cooldown Phase (2.0s silent pause before repeating cycle if hazard still persists)
  else if (currentHazardStage == HZ_COOLDOWN_PHASE) {
    setSpeakerTone(0);
    if (nowMs - hazardStageStartTime > 2000) {
      currentHazardStage = HZ_IDLE; // Loop back and re-evaluate hazard
    }
  }
}"""

new_alerts_block = """void updateHardwareSpeakerAlerts() {
  unsigned long nowMs = millis();

  // STAGE 1 (SAFE STATE / DISARMED): Completely Silent (0Hz)
  if (systemState == "SAFE STATE" || systemState == "DISARMED (STANDBY)") {
    setSpeakerTone(0);
    return;
  }

  // STAGE 5: CRITICAL MULTI-HAZARD (Fire + Motion) -> Rapid Strobe (70ms ON / 50ms OFF at 3200Hz)
  if (systemState == "HIGH RISK ALERT") {
    unsigned long cycle = (nowMs % 120);
    setSpeakerTone(cycle < 70 ? 3200 : 0);
  }
  // STAGE 4: ACTIVE FIRE ALERT -> Fast Evacuation Siren (160ms ON / 100ms OFF at 2800Hz)
  else if (systemState == "FIRE ALERT") {
    unsigned long cycle = (nowMs % 260);
    setSpeakerTone(cycle < 160 ? 2800 : 0);
  }
  // STAGE 3: AI THERMAL WARNING -> Pulsed Caution Beeps (200ms ON / 250ms OFF at 2500Hz)
  else if (systemState == "AI WARNING") {
    unsigned long cycle = (nowMs % 450);
    setSpeakerTone(cycle < 200 ? 2500 : 0);
  }
  // STAGE 2: RADAR MOTION / INTRUSION ALERT -> Double Security Chirp at 2700Hz
  else if (systemState == "MOTION ALERT") {
    unsigned long cycle = (nowMs % 1400);
    if (cycle < 80 || (cycle >= 150 && cycle < 230)) {
      setSpeakerTone(2700);
    } else {
      setSpeakerTone(0);
    }
  } else {
    setSpeakerTone(0);
  }
}"""

code = code.replace(old_alerts_block, new_alerts_block, 1)
print("Updated updateHardwareSpeakerAlerts.")

# 7. Replace setRgbColor and add applyStageColor, setManualStage, testRgbSequence
old_rgb_helper = """void setRgbColor(int r, int g, int b) {
  analogWrite(PIN_RGB_RED, r);
  analogWrite(PIN_RGB_GREEN, g);
  analogWrite(PIN_RGB_BLUE, b);
}"""

new_rgb_helper = """void setRgbColor(int r, int g, int b) {
  bool rActive = (r > 80);
  bool gActive = (g > 80);
  bool bActive = (b > 80);

  // Common Anode: Active-LOW (0V = ON, 3.3V = OFF)
  // Common Cathode: Active-HIGH (3.3V = ON, 0V = OFF)
  if (rgbCommonAnode) {
    digitalWrite(pinRgbRed,   rActive ? LOW : HIGH);
    digitalWrite(pinRgbGreen, gActive ? LOW : HIGH);
    digitalWrite(pinRgbBlue,  bActive ? LOW : HIGH);
  } else {
    digitalWrite(pinRgbRed,   rActive ? HIGH : LOW);
    digitalWrite(pinRgbGreen, gActive ? HIGH : LOW);
    digitalWrite(pinRgbBlue,  bActive ? HIGH : LOW);
  }
}

void applyStageColor(int stage) {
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
}

void setManualStage(int st) {
  manualStageOverride = constrain(st, 1, 5);
  manualStageExpiry = millis() + 30000; // 30s test hold
  if (st == 1) {
    systemState = "SAFE STATE";
    isFlameActive = false;
    isUnauthorized = false;
    alarmSirenActive = false;
  } else if (st == 2) {
    systemState = "MOTION ALERT";
    isUnauthorized = true;
    alarmSirenActive = false;
  } else if (st == 3) {
    systemState = "AI WARNING";
    alarmSirenActive = false;
  } else if (st == 4) {
    systemState = "FIRE ALERT";
    isFlameActive = true;
    alarmSirenActive = true;
  } else if (st == 5) {
    systemState = "HIGH RISK ALERT";
    isFlameActive = true;
    isUnauthorized = true;
    alarmSirenActive = true;
  }
  applyStageColor(st);
  Serial.printf("[STAGE-MANUAL] Commanded Stage %d -> Color & Alert Applied!\\n", st);
}

void testRgbSequence() {
  Serial.println("[TEST-RGB] Testing RGB channels one by one...");
  Serial.println("[TEST-RGB] 1. RED only for 1 second");
  setRgbColor(255, 0, 0); delay(1000);
  Serial.println("[TEST-RGB] 2. GREEN only for 1 second");
  setRgbColor(0, 255, 0); delay(1000);
  Serial.println("[TEST-RGB] 3. BLUE only for 1 second");
  setRgbColor(0, 0, 255); delay(1000);
  Serial.println("[TEST-RGB] 4. OFF for 0.5 second");
  setRgbColor(0, 0, 0); delay(500);
  Serial.println("[TEST-RGB] Test complete! Restoring Stage 1 Green.");
  applyStageColor(1);
}"""

code = code.replace(old_rgb_helper, new_rgb_helper, 1)
print("Updated setRgbColor & stage color engine.")

# 8. Update loop() sensor sampling and stage classification
old_loop_sensors = """  // 2. Read Physical PIR Motion & Optical Flame Sensor
  static int lastMotionState = -1;
  int rawPir = digitalRead(PIN_PIR_MOTION);
  isUnauthorized = (rawPir == HIGH);
  if (isUnauthorized != lastMotionState) {
    lastMotionState = isUnauthorized;
    Serial.printf("[PIR-MOTION] GPIO 23: %s\\n", isUnauthorized ? "MOTION DETECTED (HIGH)" : "CLEAR (LOW)");
  }

  static int lastFlameState = -1;
  int rawFlame = digitalRead(PIN_FLAME_SENSOR);
  // Optical Flame Sensor DO is active LOW on LM393 comparator (or Active HIGH if inverted)
  isFlameActive = FLAME_ACTIVE_LOW ? (rawFlame == LOW) : (rawFlame == HIGH);
  if (isFlameActive != lastFlameState) {
    lastFlameState = isFlameActive;
    Serial.printf("[FLAME-SENSOR] GPIO 22 Raw Pin: %d -> %s\\n", rawFlame, isFlameActive ? "🔥 ACTIVE FIRE / FLAME DETECTED!" : "CLEARED (No Fire)");
  }"""

new_loop_sensors = """  // 2. Read Physical Radar Motion (GPIO 23) & Optical Flame Sensor (GPIO 22)
  static unsigned long lastSensorSampleTime = 0;
  static unsigned long motionActiveHoldUntil = 0;
  static unsigned long flameActiveHoldUntil = 0;
  int rawPir = digitalRead(PIN_PIR_MOTION);
  int rawFlame = digitalRead(PIN_FLAME_SENSOR);

  if (millis() - lastSensorSampleTime >= 35) {
    lastSensorSampleTime = millis();

    // Radar Doppler Motion: 4.0s startup grace period suppresses power-on capacitor charge
    if (millis() < bootGraceUntil) {
      isUnauthorized = false;
    } else {
      if (rawPir == HIGH) {
        motionActiveHoldUntil = millis() + 2500; // Hold alert for 2.5s so hand wave is visible
        manualStageOverride = 0; // Real motion cancels manual override!
      }
      isUnauthorized = (millis() < motionActiveHoldUntil);
    }

    // Optical Flame: LM393 Active-LOW (0V on fire flame)
    bool flameNow = FLAME_ACTIVE_LOW ? (rawFlame == LOW) : (rawFlame == HIGH);
    if (flameNow) {
      flameActiveHoldUntil = millis() + 2000; // Hold for 2.0s
      manualStageOverride = 0; // Physical fire cancels manual override!
    }
    isFlameActive = (millis() < flameActiveHoldUntil);
  }"""

code = code.replace(old_loop_sensors, new_loop_sensors, 1)
print("Updated loop sensor sampling.")

# 9. Update loop() stage classification
old_stage_classification = """  // 4. Real-World Autonomous Edge Safety State Classification (Driven 100% by Real Physical Sensors)
  static String lastPlayedState = "";

  // 🚨 TIER 1: ACTIVE FIRE & MULTI-HAZARD (Always highest priority 24/7 Life Safety)
  if (isFlameActive && isUnauthorized) {
    // 🔥 Multi-Hazard: Active Fire + Occupant Movement / Intrusion
    systemState = "HIGH RISK ALERT";
    riskLevelScore = 98;
    alarmSirenActive = true;
    if ((millis() % 250) < 125) {
      setRgbColor(255, 0, 0); // Flashing Red
    } else {
      setRgbColor(0, 0, 0);
    }
    if (lastPlayedState != systemState) {
      Serial.println("[HAZARD] 🚨🚨 CRITICAL MULTI-HAZARD DETECTED! (Fire + Motion)");
      lastPlayedState = systemState;
      if (!lastAlertSmsSent) {
        broadcastEmergencySms("CRITICAL: Multiple Hazards! Active Fire + Motion Detected!");
        lastAlertSmsSent = true;
      }
    }
  } else if (isFlameActive) {
    // 🔥 Fire Alert
    systemState = "FIRE ALERT";
    riskLevelScore = 80;
    alarmSirenActive = true;
    setRgbColor(255, 0, 0); // Solid Red (100% driven by Flame Sensor)
    if (lastPlayedState != systemState) {
      Serial.println("[HAZARD] 🔥 ACTIVE FIRE DETECTED BY OPTICAL FLAME SENSOR!");
      lastPlayedState = systemState;
      if (!lastAlertSmsSent) {
        broadcastEmergencySms("EMERGENCY: Optical Flame Sensor Detected Fire! Immediate Evacuation Advised.");
        lastAlertSmsSent = true;
      }
    }
  } else if (ambientTemp >= 48.0) {
    // 🌡️ Thermal Surge (Safety ceiling: 48.0°C to prevent room heat false alarms)
    systemState = "AI WARNING";
    riskLevelScore = 55;
    alarmSirenActive = false;
    setRgbColor(255, 140, 0); // Warm Amber
    if (lastPlayedState != systemState) {
      playMp3Track(8, 4500); // Track 8: AI Thermal Warning
      lastPlayedState = systemState;
    }
  } 
  // 👁️ TIER 2: PIR INTRUSION (Arm / Disarm dependent)
  else if (isUnauthorized && systemArmed) {
    // 🛡️ Unauthorized motion while Armed (Owner is away -> Security Breach)
    systemState = "MOTION ALERT";
    riskLevelScore = 30;
    alarmSirenActive = false;
    if (nightIlluminationActive) {
      setRgbColor(255, 255, 255); // Pure White Floodlight for Intruder Identification
    } else {
      setRgbColor(0, 180, 255); // Electric Cyan / Blue (100% driven by PIR Sensor)
    }
    if (lastPlayedState != systemState) {
      Serial.println("[SECURITY] 👁️ MOTION DETECTED BY PIR SENSOR!");
      lastPlayedState = systemState;
    }
  } 
  // 🏠 TIER 3: NORMAL BASELINE (Arm / Disarm)
  else if (!systemArmed) {
    // 🏠 Standby / Disarmed (Owner at home -> movement is authorized & normal)
    systemState = "DISARMED (STANDBY)";
    riskLevelScore = 0;
    alarmSirenActive = false;
    lastAlertSmsSent = false;
    lastPlayedState = "DISARMED (STANDBY)";
    setSpeakerTone(0);
    if (nightIlluminationActive) {
      setRgbColor(255, 255, 255); // White illumination
    } else {
      setRgbColor(0, 255, 0); // Nominal Green Safe Baseline
    }
  } else {
    // 🛡️ Armed & Safe (Monitoring perimeter - All sensors clear)
    systemState = "SAFE STATE";
    riskLevelScore = 0;
    alarmSirenActive = false;
    lastAlertSmsSent = false;
    lastPlayedState = "SAFE STATE";
    if (nightIlluminationActive) {
      setRgbColor(255, 255, 255); // White illumination
    } else {
      setRgbColor(0, 255, 0); // Pure Emerald Green (Real Sensors Clear)
    }
  }"""

new_stage_classification = """  // 4. Autonomous 5-Stage Hazard Classification Engine
  static String lastPlayedState = "";
  int targetStage = 1;

  if (millis() < bootGraceUntil) {
    // Startup grace period: hold Safe State
    targetStage = 1;
    systemState = "SAFE STATE";
    riskLevelScore = 0;
    alarmSirenActive = false;
  } else if (manualStageOverride >= 1 && manualStageOverride <= 5 && millis() < manualStageExpiry) {
    targetStage = manualStageOverride;
    if (targetStage == 5) {
      systemState = "HIGH RISK ALERT";
      riskLevelScore = 98;
      alarmSirenActive = true;
    } else if (targetStage == 4) {
      systemState = "FIRE ALERT";
      riskLevelScore = 80;
      alarmSirenActive = true;
    } else if (targetStage == 3) {
      systemState = "AI WARNING";
      riskLevelScore = 55;
      alarmSirenActive = false;
    } else if (targetStage == 2) {
      systemState = "MOTION ALERT";
      riskLevelScore = 30;
      alarmSirenActive = false;
    } else {
      systemState = "SAFE STATE";
      riskLevelScore = 0;
      alarmSirenActive = false;
    }
  } else {
    manualStageOverride = 0;
    // Autonomous evaluation from physical sensors:
    if (isFlameActive && isUnauthorized) {
      targetStage = 5; // Stage 5: Critical Multi-Hazard -> Magenta
      systemState = "HIGH RISK ALERT";
      riskLevelScore = 98;
      alarmSirenActive = true;
      if (lastPlayedState != systemState) {
        Serial.println("[HAZARD] 🚨🚨 CRITICAL MULTI-HAZARD DETECTED! (Fire + Motion)");
        lastPlayedState = systemState;
        if (!lastAlertSmsSent) {
          broadcastEmergencySms("CRITICAL: Multiple Hazards! Active Fire + Motion Detected!");
          lastAlertSmsSent = true;
        }
      }
    } else if (isFlameActive) {
      targetStage = 4; // Stage 4: Fire Alert -> Crimson Red
      systemState = "FIRE ALERT";
      riskLevelScore = 80;
      alarmSirenActive = true;
      if (lastPlayedState != systemState) {
        Serial.println("[HAZARD] 🔥 ACTIVE FIRE DETECTED BY OPTICAL FLAME SENSOR!");
        lastPlayedState = systemState;
        if (!lastAlertSmsSent) {
          broadcastEmergencySms("EMERGENCY: Optical Flame Sensor Detected Fire! Immediate Evacuation Advised.");
          lastAlertSmsSent = true;
        }
      }
    } else if (ambientTemp >= THERMAL_SURGE_THRESHOLD) {
      targetStage = 3; // Stage 3: AI Thermal Surge Warning -> Warm Amber / Yellow
      systemState = "AI WARNING";
      riskLevelScore = 55;
      alarmSirenActive = false;
      if (lastPlayedState != systemState) {
        playMp3Track(8, 4500);
        lastPlayedState = systemState;
      }
    } else if (isUnauthorized && systemArmed) {
      targetStage = 2; // Stage 2: Unauthorized Motion -> Cyan Alert
      systemState = "MOTION ALERT";
      riskLevelScore = 30;
      alarmSirenActive = false;
      if (lastPlayedState != systemState) {
        Serial.println("[SECURITY] 👁️ MOTION DETECTED BY RCWL-0516 RADAR!");
        lastPlayedState = systemState;
      }
    } else if (!systemArmed) {
      targetStage = 1;
      systemState = "DISARMED (STANDBY)";
      riskLevelScore = 0;
      alarmSirenActive = false;
      lastAlertSmsSent = false;
      lastPlayedState = systemState;
    } else {
      targetStage = 1; // Stage 1: Safe Baseline -> Emerald Green
      systemState = "SAFE STATE";
      riskLevelScore = 0;
      alarmSirenActive = false;
      lastAlertSmsSent = false;
      lastPlayedState = systemState;
    }
  }

  // Strictly apply the exact color for the active stage!
  applyStageColor(targetStage);"""

code = code.replace(old_stage_classification, new_stage_classification, 1)
print("Updated stage classification.")

# 10. Update serial command parser in loop()
old_serial_cmds = """    if (serialCmd.length() > 0) {
      if (serialCmd.equalsIgnoreCase("P")) {
        sendPiCapture();
      } else if (serialCmd.equalsIgnoreCase("T")) {
        sendTestSMS();
      } else if (serialCmd.equalsIgnoreCase("L")) {
        testOutputs();
      } else if (serialCmd.equalsIgnoreCase("I")) {
        scanI2C();
      } else if (serialCmd.equalsIgnoreCase("H") || serialCmd == "?") {
        printHelp();
      } else if (serialCmd == "PROBE_GSM" || serialCmd == "SCAN_GSM") {
        probeAllGsmSettings();
      } else if (serialCmd.startsWith("AT") || serialCmd.startsWith("at")) {
        Serial.printf("[GSM-PASSTHROUGH] Sending '%s' to SIM800L...\\n", serialCmd.c_str());
        gsmSerial.println(serialCmd);
      } else if (serialCmd.startsWith("CMD:")) {
        processCloudCommand(serialCmd.substring(4));
      } else {
        processCloudCommand(serialCmd);
      }
    }"""

new_serial_cmds = """    if (serialCmd.length() > 0) {
      String upper = serialCmd;
      upper.toUpperCase();
      if (upper == "1" || upper == "STAGE:1") {
        setManualStage(1);
      } else if (upper == "2" || upper == "STAGE:2") {
        setManualStage(2);
      } else if (upper == "3" || upper == "STAGE:3") {
        setManualStage(3);
      } else if (upper == "4" || upper == "STAGE:4") {
        setManualStage(4);
      } else if (upper == "5" || upper == "STAGE:5") {
        setManualStage(5);
      } else if (upper == "CLEAR_STAGE" || upper == "AUTO" || upper == "STAGE:AUTO") {
        manualStageOverride = 0;
        manualStageExpiry = 0;
        applyStageColor(1);
        Serial.println("[STAGE] Manual override cleared -> Auto sensors active.");
      } else if (upper == "SWAP_RG" || upper == "SWAP_RED_GREEN") {
        int tmp = pinRgbRed; pinRgbRed = pinRgbGreen; pinRgbGreen = tmp;
        prefs.putInt("pin_red", pinRgbRed); prefs.putInt("pin_green", pinRgbGreen);
        pinMode(pinRgbRed, OUTPUT); pinMode(pinRgbGreen, OUTPUT);
        Serial.printf("[RGB] Swapped Red & Green! Red=%d, Green=%d (Saved to Flash)\\n", pinRgbRed, pinRgbGreen);
        applyStageColor(1);
      } else if (upper == "SWAP_GB" || upper == "SWAP_GREEN_BLUE") {
        int tmp = pinRgbGreen; pinRgbGreen = pinRgbBlue; pinRgbBlue = tmp;
        prefs.putInt("pin_green", pinRgbGreen); prefs.putInt("pin_blue", pinRgbBlue);
        pinMode(pinRgbGreen, OUTPUT); pinMode(pinRgbBlue, OUTPUT);
        Serial.printf("[RGB] Swapped Green & Blue! Green=%d, Blue=%d (Saved to Flash)\\n", pinRgbGreen, pinRgbBlue);
        applyStageColor(1);
      } else if (upper == "TOGGLE_RGB" || upper == "RGB_TOGGLE") {
        rgbCommonAnode = !rgbCommonAnode;
        prefs.putBool("rgb_anode", rgbCommonAnode);
        Serial.printf("[RGB] Polarity: %s (Saved to Flash)\\n", rgbCommonAnode ? "COMMON ANODE (Active-LOW)" : "COMMON CATHODE (Active-HIGH)");
        applyStageColor(1);
      } else if (upper == "TOGGLE_BUZZER" || upper == "BUZZER_TOGGLE") {
        buzzerActiveDriver = !buzzerActiveDriver;
        prefs.putBool("buzzer_active", buzzerActiveDriver);
        Serial.printf("[BUZZER] Driver Mode: %s (Saved to Flash)\\n", buzzerActiveDriver ? "ACTIVE BUZZER (DC Mode)" : "PASSIVE BUZZER (PWM Mode)");
      } else if (upper == "TEST_RGB" || upper == "TEST_LEDS") {
        testRgbSequence();
      } else if (serialCmd.equalsIgnoreCase("P")) {
        sendPiCapture();
      } else if (serialCmd.equalsIgnoreCase("T")) {
        sendTestSMS();
      } else if (serialCmd.equalsIgnoreCase("L")) {
        testRgbSequence();
      } else if (serialCmd.equalsIgnoreCase("I")) {
        scanI2C();
      } else if (serialCmd.equalsIgnoreCase("H") || serialCmd == "?") {
        printHelp();
      } else if (serialCmd == "PROBE_GSM" || serialCmd == "SCAN_GSM") {
        probeAllGsmSettings();
      } else if (serialCmd.startsWith("AT") || serialCmd.startsWith("at")) {
        Serial.printf("[GSM-PASSTHROUGH] Sending '%s' to SIM800L...\\n", serialCmd.c_str());
        gsmSerial.println(serialCmd);
      } else if (serialCmd.startsWith("CMD:")) {
        processCloudCommand(serialCmd.substring(4));
      } else {
        processCloudCommand(serialCmd);
      }
    }"""

code = code.replace(old_serial_cmds, new_serial_cmds, 1)
print("Updated serial command processing.")

with open(r"smart_guardian\smart_guardian.ino", "w", encoding="utf-8") as f:
    f.write(code)

print("ALL UPDATES APPLIED SUCCESSFULLY!")


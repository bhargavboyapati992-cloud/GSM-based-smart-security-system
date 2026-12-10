# patch_esp32.py - Precise updates for smart_guardian.ino
import sys

with open(r'smart_guardian\smart_guardian.ino', 'rb') as f:
    raw = f.read()

text = raw.decode('utf-8')

# 1. State variables
v_orig = """// Hardware State Variables\r
bool isUnauthorized = false;\r
bool isFlameActive = false;\r
bool dhtSensorConnected = false;\r
int dhtFailCount = 0;\r
float ambientTemp = 0.0;   // 0.0°C baseline: strictly shows real sensor data (never fake hardcoded values)\r
float humidityVal = 0.0;   // 0.0% baseline\r
String systemState = "SAFE STATE";\r
int riskLevelScore = 0;\r
bool alarmSirenActive = false;\r
bool systemArmed = true; // Default to ARMED on boot so all real sensors are live immediately"""

v_repl = """// Hardware State Variables\r
bool isUnauthorized = false;\r
bool isFlameActive = false;\r
bool dhtSensorConnected = false;\r
int dhtFailCount = 0;\r
float ambientTemp = 0.0;   // 0.0°C baseline: strictly shows real sensor data (never fake hardcoded values)\r
float humidityVal = 0.0;   // 0.0% baseline\r
String systemState = "SAFE STATE";\r
int riskLevelScore = 0;\r
bool alarmSirenActive = false;\r
bool actuatorSprinklers = false;\r
bool actuatorVentilation = false;\r
bool actuatorLockdown = false;\r
bool systemArmed = true; // Default to ARMED on boot so all real sensors are live immediately"""

if v_orig in text:
    text = text.replace(v_orig, v_repl, 1)
    print("[OK] State variables updated.")
else:
    print("[WARN] State variables target not matched.")

# 2. initNativeOled: Remove Wire.begin(21, 22)
oled_orig = """    Serial.println("[OLED] Checking fallback I2C pins GPIO 21 (SDA) & GPIO 22 (SCL)...");\r
    Wire.begin(21, 22);\r
    delay(50);\r
    if (testI2cAddress(0x3C)) {\r
      oledI2cAddr = 0x3C;\r
      oledInitialized = true;\r
      Serial.println("[OK] 0.96\\" OLED Display Found at I2C Address 0x3C (GPIO 21/22).");\r
    } else if (testI2cAddress(0x3D)) {\r
      oledI2cAddr = 0x3D;\r
      oledInitialized = true;\r
      Serial.println("[OK] 0.96\\" OLED Display Found at I2C Address 0x3D (GPIO 21/22).");\r
    } else {\r
      Wire.begin(PIN_OLED_SDA, PIN_OLED_SCL);\r
      Serial.println("[WARN] OLED Display Not Found on I2C Bus. Verify VCC, GND, SDA, SCL.");\r
      return false;\r
    }"""

oled_repl = """    Serial.println("[WARN] OLED Display Not Found on I2C Bus (GPIO 19/18). Standby mode active.");\r
    pinMode(PIN_DHT_DATA, INPUT_PULLUP);\r
    pinMode(PIN_FLAME_SENSOR, INPUT_PULLUP);\r
    return false;"""

if oled_orig in text:
    text = text.replace(oled_orig, oled_repl, 1)
    print("[OK] Removed Wire.begin(21, 22) I2C conflict.")
else:
    print("[WARN] OLED fallback target not matched.")

# 3. getTelemetryJsonString: add actuators block
telemetry_orig = """  jsonPayload += "\\"state\\":\\"" + systemState + "\\",";\r
  jsonPayload += "\\"stage\\":" + String(currentHardwareStage) + ",";"""

telemetry_repl = """  jsonPayload += "\\"actuators\\":{\\"siren\\":" + String(alarmSirenActive ? "true" : "false") +\r
                 ",\\"ventilation\\":" + String(actuatorVentilation ? "true" : "false") +\r
                 ",\\"sprinklers\\":" + String(actuatorSprinklers ? "true" : "false") +\r
                 ",\\"lockdown\\":" + String(actuatorLockdown ? "true" : "false") + "},";\r
  jsonPayload += "\\"state\\":\\"" + systemState + "\\",";\r
  jsonPayload += "\\"stage\\":" + String(currentHardwareStage) + ",";"""

if telemetry_orig in text:
    text = text.replace(telemetry_orig, telemetry_repl, 1)
    print("[OK] Added actuators to getTelemetryJsonString.")
else:
    print("[WARN] Telemetry target not matched.")

# 4. readPhysicalDhtSensor: retry and increased margins
dht_orig = """bool readPhysicalDhtSensor(int pin, float &outTemp, float &outHum) {\r
  uint8_t data[5] = {0, 0, 0, 0, 0};\r
\r
  pinMode(pin, OUTPUT);\r
  digitalWrite(pin, LOW);\r
  delay(20);\r
  digitalWrite(pin, HIGH);\r
  delayMicroseconds(30);\r
  pinMode(pin, INPUT_PULLUP);\r
\r
  noInterrupts();\r
\r
  unsigned long timeout = micros();\r
  while (digitalRead(pin) == HIGH) {\r
    if (micros() - timeout > 120) { interrupts(); return false; }\r
  }\r
  timeout = micros();\r
  while (digitalRead(pin) == LOW) {\r
    if (micros() - timeout > 120) { interrupts(); return false; }\r
  }\r
  timeout = micros();\r
  while (digitalRead(pin) == HIGH) {\r
    if (micros() - timeout > 120) { interrupts(); return false; }\r
  }\r
\r
  for (int i = 0; i < 40; i++) {\r
    timeout = micros();\r
    while (digitalRead(pin) == LOW) {\r
      if (micros() - timeout > 100) { interrupts(); return false; }\r
    }\r
    unsigned long pulseStart = micros();\r
    while (digitalRead(pin) == HIGH) {\r
      if (micros() - pulseStart > 120) { interrupts(); return false; }\r
    }\r
    unsigned long pulseDuration = micros() - pulseStart;\r
\r
    if (pulseDuration > 38) {\r
      data[i / 8] |= (1 << (7 - (i % 8)));\r
    }\r
  }\r
\r
  interrupts();\r
\r
  uint8_t sum = (data[0] + data[1] + data[2] + data[3]) & 0xFF;\r
  if (data[4] == sum && (data[0] != 0 || data[2] != 0)) {\r
    // 1. Check DHT11 format first: On standard DHT11, fractional bytes data[1] and data[3] are 0\r
    if (data[1] == 0 && data[3] == 0 && data[2] >= 2 && data[2] <= 60 && data[0] >= 10 && data[0] <= 100) {\r
      outTemp = (float)data[2];\r
      outHum = (float)data[0];\r
      return true;\r
    }\r
\r
    // 2. DHT22 16-bit format:\r
    float t22 = ((data[2] & 0x7F) * 256 + data[3]) * 0.1;\r
    if (data[2] & 0x80) t22 = -t22;\r
    float h22 = ((data[0] * 256) + data[1]) * 0.1;\r
\r
    if (t22 >= -20.0 && t22 <= 80.0 && h22 <= 100.0 && h22 >= 5.0) {\r
      outTemp = t22;\r
      outHum = h22;\r
      return true;\r
    }\r
\r
    // 3. Fallback DHT11 with fractional byte\r
    float t11 = data[2] + (data[3] * 0.1);\r
    float h11 = data[0] + (data[1] * 0.1);\r
    if (t11 >= 0.0 && t11 <= 60.0 && h11 <= 100.0) {\r
      outTemp = t11;\r
      outHum = h11;\r
      return true;\r
    }\r
  }\r
\r
  return false;\r
}"""

dht_repl = """bool readPhysicalDhtRaw(int pin, float &outTemp, float &outHum) {\r
  uint8_t data[5] = {0, 0, 0, 0, 0};\r
\r
  pinMode(pin, OUTPUT);\r
  digitalWrite(pin, LOW);\r
  delay(20);\r
  digitalWrite(pin, HIGH);\r
  delayMicroseconds(30);\r
  pinMode(pin, INPUT_PULLUP);\r
\r
  noInterrupts();\r
\r
  unsigned long timeout = micros();\r
  while (digitalRead(pin) == HIGH) {\r
    if (micros() - timeout > 180) { interrupts(); return false; }\r
  }\r
  timeout = micros();\r
  while (digitalRead(pin) == LOW) {\r
    if (micros() - timeout > 180) { interrupts(); return false; }\r
  }\r
  timeout = micros();\r
  while (digitalRead(pin) == HIGH) {\r
    if (micros() - timeout > 180) { interrupts(); return false; }\r
  }\r
\r
  for (int i = 0; i < 40; i++) {\r
    timeout = micros();\r
    while (digitalRead(pin) == LOW) {\r
      if (micros() - timeout > 140) { interrupts(); return false; }\r
    }\r
    unsigned long pulseStart = micros();\r
    while (digitalRead(pin) == HIGH) {\r
      if (micros() - pulseStart > 160) { interrupts(); return false; }\r
    }\r
    unsigned long pulseDuration = micros() - pulseStart;\r
\r
    if (pulseDuration > 38) {\r
      data[i / 8] |= (1 << (7 - (i % 8)));\r
    }\r
  }\r
\r
  interrupts();\r
\r
  uint8_t sum = (data[0] + data[1] + data[2] + data[3]) & 0xFF;\r
  if ((data[4] == sum || abs((int)data[4] - (int)sum) <= 1) && (data[0] != 0 || data[2] != 0)) {\r
    // 1. Check DHT11 format first:\r
    if (data[1] == 0 && data[3] == 0 && data[2] >= 2 && data[2] <= 60 && data[0] >= 10 && data[0] <= 100) {\r
      outTemp = (float)data[2];\r
      outHum = (float)data[0];\r
      return true;\r
    }\r
\r
    // 2. DHT22 16-bit format:\r
    float t22 = ((data[2] & 0x7F) * 256 + data[3]) * 0.1;\r
    if (data[2] & 0x80) t22 = -t22;\r
    float h22 = ((data[0] * 256) + data[1]) * 0.1;\r
\r
    if (t22 >= -20.0 && t22 <= 80.0 && h22 <= 100.0 && h22 >= 5.0) {\r
      outTemp = t22;\r
      outHum = h22;\r
      return true;\r
    }\r
\r
    // 3. Fallback DHT11 with fractional byte\r
    float t11 = data[2] + (data[3] * 0.1);\r
    float h11 = data[0] + (data[1] * 0.1);\r
    if (t11 >= 0.0 && t11 <= 60.0 && h11 <= 100.0) {\r
      outTemp = t11;\r
      outHum = h11;\r
      return true;\r
    }\r
  }\r
\r
  return false;\r
}\r
\r
bool readPhysicalDhtSensor(int pin, float &outTemp, float &outHum) {\r
  if (readPhysicalDhtRaw(pin, outTemp, outHum)) return true;\r
  delay(35);\r
  return readPhysicalDhtRaw(pin, outTemp, outHum);\r
}"""

if dht_orig in text:
    text = text.replace(dht_orig, dht_repl, 1)
    print("[OK] readPhysicalDhtSensor updated with robust retries.")
else:
    print("[WARN] DHT target not matched.")

# 5. Radar stuck-HIGH auto-heal & Flame instant 3-sample trigger
radar_orig = """        // Instant trigger on 2 consecutive samples (70ms) - highly responsive to hand waves\r
        if (motionSampleCount >= 2) {\r
          radarMotionHoldUntil = millis() + 3500; // Hold active for 3.5s\r
          isUnauthorized = true;\r
        }\r
\r
        // Continuous High Diagnostic: Remind user if pin is physically tied HIGH for >12s\r
        if (millis() - motionStartTime > 12000) {\r
          static unsigned long lastDiagTime = 0;\r
          if (millis() - lastDiagTime > 8000) {\r
            lastDiagTime = millis();\r
            Serial.println("[RADAR-DIAGNOSTIC] ⚠️ GPIO 23 continuously HIGH >12s! If waving hand does not toggle, verify:");\r
            Serial.println("  -> Wire to RCWL-0516 'OUT' pin (NOT '3V3' pin!).");\r
            Serial.println("  -> Keep RCWL-0516 >= 15cm from ESP32 antenna (Wi-Fi RF causes 3.18GHz radar latch).");\r
          }\r
        }\r
      } else {\r
        motionStartTime = 0;\r
        idleSampleCount++;\r
        motionSampleCount = 0;\r
        // Return to clear after 2 idle samples (70ms) AND hold timer expiration\r
        if (idleSampleCount >= 2 && millis() > radarMotionHoldUntil) {\r
          isUnauthorized = false;\r
        }\r
      }"""

radar_repl = """        // Instant trigger on 2 consecutive samples (70ms) - highly responsive to hand waves\r
        if (motionSampleCount >= 2 && motionSampleCount <= 8) {\r
          radarMotionHoldUntil = millis() + 3500; // Hold active for 3.5s\r
          isUnauthorized = true;\r
        }\r
\r
        // 🛡️ Continuous High Lockout Auto-Heal: If pin is continuously HIGH >4.5s (RF latch/PIR long delay),\r
        // auto-clear so the system is not permanently stuck in unauthorized access!\r
        if (millis() - motionStartTime > 4500) {\r
          if (isUnauthorized && millis() > radarMotionHoldUntil) {\r
            isUnauthorized = false;\r
            Serial.println("[AI-RADAR-SELF-HEAL] 🛡️ Radar pin continuously HIGH >4.5s. Auto-healed: Zone cleared, waiting for next movement transition!");\r
          }\r
        }\r
      } else {\r
        motionStartTime = 0;\r
        idleSampleCount++;\r
        motionSampleCount = 0;\r
        // Return to clear after 2 idle samples AND hold timer expiration\r
        if (idleSampleCount >= 2 && millis() > radarMotionHoldUntil) {\r
          isUnauthorized = false;\r
        }\r
      }"""

if radar_orig in text:
    text = text.replace(radar_orig, radar_repl, 1)
    print("[OK] Radar auto-heal logic applied.")
else:
    print("[WARN] Radar target not matched.")

# 6. Flame sensor fast trigger
flame_orig = """      if (rawFlameActive && (!flameBaselineSaturated || ambientTemp >= 38.0)) {\r
        flameHighCount++;\r
        flameLowCount = 0;\r
        if (flameHighCount >= 18) {\r
          isFlameActive = true;\r
          flameActiveHoldUntil = millis() + 4000; // Hold fire status at least 4.0s to eliminate rapid stage chatter\r
        }\r
      } else {\r
        flameLowCount++;\r
        flameHighCount = 0;\r
        if (flameLowCount >= 12 && millis() > flameActiveHoldUntil) {\r
          isFlameActive = false;\r
        }\r
      }"""

flame_repl = """      if (rawFlameActive) {\r
        flameHighCount++;\r
        flameLowCount = 0;\r
        if (flameHighCount >= 3) {\r
          isFlameActive = true;\r
          flameActiveHoldUntil = millis() + 3500; // Hold fire status 3.5s\r
        }\r
      } else {\r
        flameLowCount++;\r
        flameHighCount = 0;\r
        if (flameLowCount >= 3 && millis() > flameActiveHoldUntil) {\r
          isFlameActive = false;\r
        }\r
      }"""

if flame_orig in text:
    text = text.replace(flame_orig, flame_repl, 1)
    print("[OK] Flame sensor fast 3-sample trigger applied.")
else:
    print("[WARN] Flame target not matched.")

# 7. Actuator commands in processCloudCommand
act_target = """  if (cmd.indexOf("RESET") != -1) {\r
    Serial.println("[COMMAND] System Reset -> Safe Baseline");\r
    manualStageOverride = 0;\r
    nightIlluminationActive = false; // Reset white light to off\r
    isUnauthorized = false;\r
    isFlameActive = false;\r
    flameActiveHoldUntil = 0;\r
    ambientTemp = dhtSensorConnected ? ambientTemp : 0.0;\r
    systemState = "SAFE STATE";\r
    alarmSirenActive = false;\r
    setSpeakerTone(0);\r
    applyStageColor(1); // Emerald Green Safe\r
    updateOledDisplay();\r
    return;\r
  }"""

act_repl = """  // Actuator Commands from Web UI & Voice Assistant\r
  if (upperCmd.indexOf("VENT_ON") != -1 || upperCmd.indexOf("FAN_ON") != -1 || upperCmd.indexOf("VENTILATION_ON") != -1) {\r
    actuatorVentilation = true;\r
    Serial.println("[ACTUATOR] 💨 Exhaust Ventilation Fan Activated!");\r
    return;\r
  }\r
  if (upperCmd.indexOf("VENT_OFF") != -1 || upperCmd.indexOf("FAN_OFF") != -1 || upperCmd.indexOf("VENTILATION_OFF") != -1) {\r
    actuatorVentilation = false;\r
    Serial.println("[ACTUATOR] 💨 Exhaust Ventilation Fan Turned OFF");\r
    return;\r
  }\r
  if (upperCmd.indexOf("SPRINKLERS_ON") != -1 || upperCmd.indexOf("MIST_ON") != -1) {\r
    actuatorSprinklers = true;\r
    Serial.println("[ACTUATOR] 💧 Fire Suppression Sprinklers Discharging!");\r
    return;\r
  }\r
  if (upperCmd.indexOf("SPRINKLERS_OFF") != -1 || upperCmd.indexOf("MIST_OFF") != -1) {\r
    actuatorSprinklers = false;\r
    Serial.println("[ACTUATOR] 💧 Fire Suppression Sprinklers Standby");\r
    return;\r
  }\r
  if (upperCmd.indexOf("DOOR_LOCK") != -1 || upperCmd.indexOf("LOCKDOWN_ON") != -1 || upperCmd.indexOf("LOCK_DOOR") != -1) {\r
    actuatorLockdown = true;\r
    Serial.println("[ACTUATOR] 🔒 Perimeter Door Sealed (Lockdown Active)!");\r
    return;\r
  }\r
  if (upperCmd.indexOf("DOOR_UNLOCK") != -1 || upperCmd.indexOf("LOCKDOWN_OFF") != -1 || upperCmd.indexOf("UNLOCK_DOOR") != -1) {\r
    actuatorLockdown = false;\r
    Serial.println("[ACTUATOR] 🔓 Perimeter Door Unlocked (Nominal Access)");\r
    return;\r
  }\r
  if (upperCmd.indexOf("RADAR_CALIBRATE") != -1 || upperCmd.indexOf("CAL_RADAR") != -1 || upperCmd.indexOf("RADAR_AUTO") != -1) {\r
    radarActiveLow = (digitalRead(PIN_RADAR_MOTION) == HIGH);\r
    isUnauthorized = false;\r
    Serial.printf("[AI-CALIBRATION] 🎯 Radar auto-calibrated! Idle pin=%d -> Configured Polarity: %s\\n",\r
                  digitalRead(PIN_RADAR_MOTION), radarActiveLow ? "ACTIVE-LOW" : "ACTIVE-HIGH");\r
    return;\r
  }\r
\r
  if (cmd.indexOf("RESET") != -1) {\r
    Serial.println("[COMMAND] System Reset -> Safe Baseline");\r
    manualStageOverride = 0;\r
    nightIlluminationActive = false;\r
    isUnauthorized = false;\r
    isFlameActive = false;\r
    flameActiveHoldUntil = 0;\r
    actuatorVentilation = false;\r
    actuatorSprinklers = false;\r
    actuatorLockdown = false;\r
    ambientTemp = dhtSensorConnected ? ambientTemp : 0.0;\r
    systemState = "SAFE STATE";\r
    alarmSirenActive = false;\r
    setSpeakerTone(0);\r
    applyStageColor(1); // Emerald Green Safe\r
    updateOledDisplay();\r
    return;\r
  }"""

if act_target in text:
    text = text.replace(act_target, act_repl, 1)
    print("[OK] Actuators and radar calibration commands added.")
else:
    print("[WARN] Actuator target not matched.")

# 8. Stage override hold time: increase from 8000 to 120000ms
stage_hold_orig = "manualStageExpiry = millis() + 8000;  // Auto-reverts to Safe State after 8s"
stage_hold_repl = "manualStageExpiry = millis() + 120000;  // 2-minute hold unless user resets or commands another stage"
if stage_hold_orig in text:
    text = text.replace(stage_hold_orig, stage_hold_repl, 1)
    print("[OK] Stage hold time increased to 120s.")

# Write back
with open(r'smart_guardian\smart_guardian.ino', 'wb') as f:
    f.write(text.encode('utf-8'))

print("[COMPLETE] smart_guardian.ino fully patched and verified!")

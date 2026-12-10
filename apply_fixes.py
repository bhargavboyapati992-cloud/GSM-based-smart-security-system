import re

filepath = r"smart_guardian\smart_guardian.ino"
with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
    content = f.read()

# 1. Thermal Surge Thresholds
content = re.sub(
    r"const float THERMAL_SURGE_THRESHOLD\s*=\s*[0-9.]+;[^\n]*",
    "const float THERMAL_SURGE_THRESHOLD = 28.0; // 28.0C limit: easily reached by warm thumb / breath for live demo!",
    content
)
content = re.sub(
    r"const float THERMAL_SURGE_RESET\s*=\s*[0-9.]+;[^\n]*",
    "const float THERMAL_SURGE_RESET     = 27.5; // 0.5C Hysteresis to eliminate bouncing",
    content
)

# 2. rgbCommonAnode default
content = re.sub(
    r"bool rgbCommonAnode\s*=\s*true;[^\n]*",
    "bool rgbCommonAnode = false;         // Default: COMMON CATHODE (Active-HIGH: 3.3V=ON, 0V=OFF)",
    content
)

# 3. In setup(): Polarity and Buzzer driver
old_setup_block = """  // Load persisted RGB configuration from Flash (verified Common Anode hardware)
  prefs.begin("guardian", false);
  // dY' VERIFIED HARDWARE: STRICT COMMON ANODE (Active-LOW: 0V=ON, 3.3V=OFF)
  // Force Common Anode in flash to overwrite any legacy inverted settings!
  rgbCommonAnode = true;
  prefs.putBool("rgb_anode", true);
  buzzerActiveDriver = prefs.getBool("buzzer_active", false); // Default: Passive buzzer PWM mode (produces loud siren)

  // Verify and load RGB LED pins (Default: Red=26, Green=14, Blue=27)
  pinRgbRed   = prefs.getInt("pin_red", 26);
  pinRgbGreen = prefs.getInt("pin_green", 14);
  pinRgbBlue  = prefs.getInt("pin_blue", 27);
  pinMode(pinRgbRed, OUTPUT);
  pinMode(pinRgbGreen, OUTPUT);
  pinMode(pinRgbBlue, OUTPUT);

  // Immediately apply Stage 1 (Safe State: Solid Emerald Green)
  applyStageColor(1);
  Serial.printf("[RGB-INIT] Polarity: COMMON ANODE (Active-LOW) | Pins: Red=%d, Green=%d, Blue=%d\\n",
                pinRgbRed, pinRgbGreen, pinRgbBlue);"""

new_setup_block = """  // Load persisted RGB configuration from Flash
  prefs.begin("guardian", false);
  rgbCommonAnode = prefs.getBool("rgb_anode", false); // Default: COMMON CATHODE (Active-HIGH)
  buzzerActiveDriver = prefs.getBool("buzzer_active", true); // Default: Active Buzzer DC pulse mode

  // Verify and load RGB LED pins (Default: Red=26, Green=14, Blue=27)
  pinRgbRed   = prefs.getInt("pin_red", 26);
  pinRgbGreen = prefs.getInt("pin_green", 14);
  pinRgbBlue  = prefs.getInt("pin_blue", 27);
  if (pinRgbRed <= 0 || pinRgbRed > 33) pinRgbRed = 26;
  if (pinRgbGreen <= 0 || pinRgbGreen > 33) pinRgbGreen = 14;
  if (pinRgbBlue <= 0 || pinRgbBlue > 33) pinRgbBlue = 27;

  pinMode(pinRgbRed, OUTPUT);
  pinMode(pinRgbGreen, OUTPUT);
  pinMode(pinRgbBlue, OUTPUT);

  // Immediately apply Stage 1 (Safe State: Solid Emerald Green)
  applyStageColor(1);
  Serial.printf("[RGB-INIT] Polarity: %s | Pins: Red=%d, Green=%d, Blue=%d\\n",
                rgbCommonAnode ? "COMMON ANODE (Active-LOW)" : "COMMON CATHODE (Active-HIGH)",
                pinRgbRed, pinRgbGreen, pinRgbBlue);"""

if "Load persisted RGB configuration from Flash" in content:
    # Use regex to find and replace the setup block
    pattern = r"// Load persisted RGB configuration from Flash.*?(?=// Validate flame sensor polarity)"
    replacement = new_setup_block + "\n  "
    content = re.sub(pattern, replacement, content, flags=re.DOTALL)
    print("Replaced setup block successfully.")
else:
    print("Setup block pattern not matched!")

# 4. Radar auto-baseline fix
radar_old_pattern = r"bool isPhysicalMotionActive = radarActiveLow \? \(rawRadar == LOW\) : \(rawRadar == HIGH\);.*?if \(millis\(\) - systemBootTime < 4000\) \{.*?\} else \{.*?\}"
radar_new_code = """// 1. Physical Motion Sensing (Active-HIGH Standard for RCWL-0516 & PIR sensors)
    // OUT = HIGH (1 / 3.3V) -> Motion Detected!
    // OUT = LOW  (0 / 0V)   -> Idle / Nominal Zone Clear
    bool isPhysicalMotionActive = false;
    if (millis() - systemBootTime < 4500) {
      // 4.5s Boot Grace Period: capacitor charges and settles on power-up
      isPhysicalMotionActive = false;
      isUnauthorized = false;
    } else {
      isPhysicalMotionActive = radarActiveLow ? (rawRadar == LOW) : (rawRadar == HIGH);
    }"""

content = re.sub(radar_old_pattern, radar_new_code, content, flags=re.DOTALL)
print("Replaced radar sensing logic.")

# 5. Flame active samples fix (from 3 to 2 for instant response)
content = re.sub(
    r"if \(flameActiveSamples >= 3\)",
    "if (flameActiveSamples >= 2)",
    content
)

# 6. Apply stage colors for Stage 3 & 5
content = re.sub(
    r"case 3:\s*// Stage 3: AI Thermal Warning -> Amber \(255, 140, 0\)\s*setRgbColor\(255, 140, 0\);",
    "case 3:\n      // Stage 3: AI Thermal Warning -> Amber / Warm Yellow (Red + Green ON)\n      setRgbColor(255, 255, 0);",
    content
)
content = re.sub(
    r"case 5:\s*// Stage 5: Critical Multi-Hazard -> Magenta \(255, 0, 140\)\s*setRgbColor\(255, 0, 140\);",
    "case 5:\n      // Stage 5: Critical Multi-Hazard -> Magenta / Purple (Red + Blue ON)\n      setRgbColor(255, 0, 255);",
    content
)

with open(filepath, "w", encoding="utf-8") as f:
    f.write(content)

print("Updated smart_guardian.ino successfully!")


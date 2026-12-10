# update_firmware_perfection.py
import re

with open(r"smart_guardian\smart_guardian.ino", "r", encoding="utf-8", errors="ignore") as f:
    code = f.read()

# 1. Update radarActiveLow default to true (since resting pin 23 is 1 = CLEAR)
code = re.sub(
    r"bool radarActiveLow\s*=\s*(false|true);",
    "bool radarActiveLow = true; // Default: Active-LOW (Pin 23 Idle=1 is CLEAR, Hand Movement=0 is MOTION)",
    code
)

# 2. In setup(), read radar_low with default true
code = re.sub(
    r'radarActiveLow\s*=\s*prefs\.getBool\("radar_low",\s*(false|true)\);',
    'radarActiveLow = prefs.getBool("radar_low", true);',
    code
)

# 3. Add radarActiveLow to preferences load if not present
if 'radarActiveLow = prefs.getBool("radar_low"' not in code:
    code = code.replace(
        'buzzerActiveDriver = prefs.getBool("buzzer_active", true);',
        'buzzerActiveDriver = prefs.getBool("buzzer_active", true);\r\n  radarActiveLow = prefs.getBool("radar_low", true);'
    )

# 4. In loop(), fix radar sensing logic using radarActiveLow
radar_loop_old = """    // Radar Doppler Motion: 4.0s startup grace period suppresses power-on capacitor charge
    if (millis() < bootGraceUntil) {
      isUnauthorized = false;
    } else {
      if (rawPir == HIGH) {
        motionActiveHoldUntil = millis() + 2500; // Hold alert for 2.5s so hand wave is visible
        manualStageOverride = 0; // Real motion cancels manual override!
      }
      isUnauthorized = (millis() < motionActiveHoldUntil);
    }"""

radar_loop_new = """    // Radar Doppler Motion: Active-LOW by default (Pin 23: 1 = Clear, 0 = Motion)
    bool motionNow = radarActiveLow ? (rawPir == LOW) : (rawPir == HIGH);
    if (millis() < bootGraceUntil) {
      isUnauthorized = false;
    } else {
      if (motionNow) {
        motionActiveHoldUntil = millis() + 2500; // Hold alert for 2.5s so hand wave is visible
        if (manualStageOverride != 0) {
          manualStageOverride = 0; // Real motion cancels manual override!
        }
      }
      isUnauthorized = (millis() < motionActiveHoldUntil);
    }"""

if radar_loop_old in code:
    code = code.replace(radar_loop_old, radar_loop_new, 1)
    print("Updated radar loop logic.")
else:
    print("radar_loop_old not found!")

# 5. Fix telemetry transmission throttling (strict timer, no stateChanged flooding)
telemetry_old_pattern = r"static bool lastSentMotion = false;.*?if \(stateChanged \|\| \(millis\(\) - lastTelemetryTime > 400\)\) \{"
telemetry_new = """// Strictly throttled telemetry (every 400ms - zero serial flooding)
  if (millis() - lastTelemetryTime >= 400) {"""

code = re.sub(telemetry_old_pattern, telemetry_new, code, flags=re.DOTALL)
print("Throttled telemetry transmission.")

# 6. Add TOGGLE_RADAR and SWAP commands in serial parser
serial_hook = 'else if (upper == "TOGGLE_BUZZER" || upper == "BUZZER_TOGGLE") {'
serial_addition = """else if (upper == "TOGGLE_RADAR" || upper == "RADAR_TOGGLE") {
        radarActiveLow = !radarActiveLow;
        prefs.putBool("radar_low", radarActiveLow);
        Serial.printf("[RADAR] Polarity Toggled -> Now: %s (Pin 23: 1 is %s)\\n",
                      radarActiveLow ? "ACTIVE-LOW (Default: 1=Clear, 0=Motion)" : "ACTIVE-HIGH (1=Motion, 0=Clear)",
                      radarActiveLow ? "CLEAR" : "MOTION");
      } """

if serial_hook in code and "TOGGLE_RADAR" not in code:
    code = code.replace(serial_hook, serial_addition + serial_hook, 1)
    print("Added TOGGLE_RADAR serial command.")

with open(r"smart_guardian\smart_guardian.ino", "w", encoding="utf-8") as f:
    f.write(code)

print("Firmware perfected successfully!")


with open(r'smart_guardian\smart_guardian.ino', 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Fix radarActiveLow default to false
text = text.replace('bool radarActiveLow = true;         // Default: COMMON CATHODE (Active-HIGH: 3.3V=ON, 0V=OFF)', 
                    'bool radarActiveLow = false;        // Default: Active-HIGH (3.3V=Motion, 0V=Standby Clear)')

# 2. Fix prefs read
text = text.replace('radarActiveLow = prefs.getBool("radar_low", true);',
                    'radarActiveLow = prefs.getBool("radar_low", false);')

# 3. Prevent real sensors from clearing manualStageOverride while active
old_motion_block = '''      if (motionNow) {
        motionActiveHoldUntil = millis() + 2500; // Hold alert for 2.5s so hand wave is visible
        if (manualStageOverride != 0) {
          manualStageOverride = 0; // Real motion cancels manual override!
        }
      }'''

new_motion_block = '''      if (motionNow) {
        motionActiveHoldUntil = millis() + 2500; // Hold alert for 2.5s so hand wave is visible
      }'''

if old_motion_block in text:
    text = text.replace(old_motion_block, new_motion_block)

old_flame_block = '''    if (flameNow) {
      flameActiveHoldUntil = millis() + 2000; // Hold for 2.0s
      manualStageOverride = 0; // Physical fire cancels manual override!
    }'''

new_flame_block = '''    if (flameNow) {
      flameActiveHoldUntil = millis() + 2000; // Hold for 2.0s
    }'''

if old_flame_block in text:
    text = text.replace(old_flame_block, new_flame_block)

# 4. Add STAGE:AUTO, RADAR_HIGH, RADAR_LOW to processCloudCommand
target_str = 'if (upperCmd == "STAGE_5" || upperCmd == "STAGE5" || upperCmd == "MULTI_HAZARD") { setManualStage(5); return; }'
new_cmds = '''if (upperCmd == "STAGE_5" || upperCmd == "STAGE5" || upperCmd == "MULTI_HAZARD") { setManualStage(5); return; }
  if (upperCmd == "STAGE:AUTO" || upperCmd == "STAGE_AUTO" || upperCmd == "AUTO" || upperCmd == "STAGE:0") {
    manualStageOverride = 0;
    manualStageExpiry = 0;
    Serial.println("[STAGE] Resumed 100% Autonomous Sensor Mode!");
    return;
  }
  if (upperCmd.indexOf("RADAR_HIGH") != -1) {
    radarActiveLow = false;
    prefs.putBool("radar_low", false);
    Serial.println("[RADAR] Set to ACTIVE-HIGH (3.3V = Motion, 0V = Clear)");
    return;
  }
  if (upperCmd.indexOf("RADAR_LOW") != -1) {
    radarActiveLow = true;
    prefs.putBool("radar_low", true);
    Serial.println("[RADAR] Set to ACTIVE-LOW (0V = Motion, 3.3V = Clear)");
    return;
  }'''

if target_str in text:
    text = text.replace(target_str, new_cmds)

with open(r'smart_guardian\smart_guardian.ino', 'w', encoding='utf-8') as f:
    f.write(text)

print("SUCCESS: Updated smart_guardian.ino with clean radar polarity & bulletproof stage override!")


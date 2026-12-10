with open(r'smart_guardian\smart_guardian.ino', 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Add float baselineRoomTemp = 0.0; near ambientTemp declaration
if 'float baselineRoomTemp = 0.0;' not in text:
    text = text.replace('float ambientTemp = 24.2;', 'float ambientTemp = 24.2;\nfloat baselineRoomTemp = 0.0;')

# 2. Update DHT reading block to learn baseline room temperature
old_dht = '''    if (readPhysicalDhtSensor(PIN_DHT_DATA, readT, readH)) {
      ambientTemp = readT;
      humidityVal = readH;
      Serial.printf("[DHT-LIVE] Real Sensor -> Temp: %.1f°C | Hum: %.1f%%\\n", ambientTemp, humidityVal);
    }'''

new_dht = '''    if (readPhysicalDhtSensor(PIN_DHT_DATA, readT, readH)) {
      ambientTemp = readT;
      humidityVal = readH;
      if (baselineRoomTemp <= 0.0 && ambientTemp > 10.0) {
        baselineRoomTemp = ambientTemp; // Learn room temperature baseline on boot!
      }
      Serial.printf("[DHT-LIVE] Temp: %.1f°C (Base: %.1f°C) | Hum: %.1f%%\\n", ambientTemp, baselineRoomTemp, humidityVal);
    }'''

if old_dht in text:
    text = text.replace(old_dht, new_dht)

# 3. Update Stage 3 condition to trigger on relative spike (+0.8C above baseline) OR threshold
old_stage3 = '''    } else if (ambientTemp >= THERMAL_SURGE_THRESHOLD) {
      targetStage = 3; // Stage 3: AI Thermal Surge Warning -> Warm Amber / Yellow'''

new_stage3 = '''    } else if (ambientTemp >= THERMAL_SURGE_THRESHOLD || (baselineRoomTemp > 10.0 && (ambientTemp - baselineRoomTemp >= 0.8))) {
      targetStage = 3; // Stage 3: AI Thermal Surge Warning -> Warm Amber / Yellow (Absolute or Thumb Touch Spike)'''

if old_stage3 in text:
    text = text.replace(old_stage3, new_stage3)

with open(r'smart_guardian\smart_guardian.ino', 'w', encoding='utf-8') as f:
    f.write(text)

print("SUCCESS: Relative thermal spike detection added to smart_guardian.ino!")


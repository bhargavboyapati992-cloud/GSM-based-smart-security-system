with open(r"smart_guardian\smart_guardian.ino", "r", encoding="utf-8") as f:
    text = f.read()

# 1. Declare radarActiveLow globally
if "bool radarActiveLow" not in text:
    text = text.replace("bool rgbCommonAnode = false;", "bool rgbCommonAnode = false;\nbool radarActiveLow = true;")

# 2. Declare static bool lastSentMotion in telemetry block
old_telemetry = """// Strictly throttled telemetry (every 400ms - zero serial flooding)
  if (millis() - lastTelemetryTime >= 400) {
    lastTelemetryTime = millis();
    lastSentMotion = isUnauthorized;
    lastSentFlame = isFlameActive;"""

new_telemetry = """// Strictly throttled telemetry (every 400ms - zero serial flooding)
  if (millis() - lastTelemetryTime >= 400) {
    lastTelemetryTime = millis();
    static bool lastSentMotion = false;
    static bool lastSentFlame = false;
    lastSentMotion = isUnauthorized;
    lastSentFlame = isFlameActive;"""

text = text.replace(old_telemetry, new_telemetry)

with open(r"smart_guardian\smart_guardian.ino", "w", encoding="utf-8") as f:
    f.write(text)

print("Variables fixed successfully!")


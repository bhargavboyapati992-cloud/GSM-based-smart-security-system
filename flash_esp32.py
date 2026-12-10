import sys
import time
import subprocess
import serial.tools.list_ports

ARDUINO_CLI = r"C:\Users\bhargav boyapati\AppData\Local\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
SKETCH = r"smart_guardian\smart_guardian.ino"

def get_ports():
    return [p.device for p in serial.tools.list_ports.comports() if p.device not in ['COM7']]

print("=" * 60)
print("  🛡️ SMART GUARDIAN AI - BULLETPROOF ESP32 FLASHER")
print("=" * 60)

if "--compile-only" in sys.argv:
    print("[COMPILE-ONLY] Compiling sketch without uploading...")
    cmd = [
        ARDUINO_CLI,
        "compile",
        "--fqbn", "esp32:esp32:esp32",
        SKETCH
    ]
    res = subprocess.run(cmd)
    sys.exit(res.returncode)

ports = get_ports()
if not ports:
    print("⏳ Waiting for ESP32 USB cable to be connected to laptop...")
    print("   (Plug in the white micro-USB cable from the ESP32 into your laptop)")
    while not ports:
        time.sleep(0.5)
        ports = get_ports()

target_port = ports[0]
print(f"\n[FOUND] Detected ESP32 on port: {target_port}")
print("=" * 60)
print("⚠️  CRITICAL FLASHING INSTRUCTION:")
print("   When you see 'Connecting...' below:")
print("   👉 PRESS AND HOLD the physical 'BOOT' (IO0) button on the ESP32")
print("   👉 Release it after 2 seconds when percentage starts showing!")
print("=" * 60)
time.sleep(1.0)

cmd = [
    ARDUINO_CLI,
    "compile",
    "--upload",
    "-p", target_port,
    "--fqbn", "esp32:esp32:esp32:UploadSpeed=115200",
    SKETCH
]

print(f"\n🚀 Running upload command on {target_port} at 115200 baud...\n")
res = subprocess.run(cmd)

if res.returncode == 0:
    print("\n" + "=" * 60)
    print("🎉 SUCCESS: ESP32 FIRMWARE FLASHED 100% CLEANLY!")
    print("   - Safe State is now EMERALD GREEN (RGB Common Anode Active-LOW)")
    print("   - Radar polarity is ACTIVE-HIGH (0=Standby, 1=Motion)")
    print("   - Buzzer active cadences are ENABLED")
    print("   - Thumb touch relative thermal spike (+0.8°C) is LIVE")
    print("   - Web HUD buttons STAGE:1 to STAGE:5 hold for 30 seconds")
    print("=" * 60)
else:
    print("\n❌ Upload failed. Please check cable connection and try again.")
    print("   Remember to hold the BOOT button when 'Connecting...' appears.")


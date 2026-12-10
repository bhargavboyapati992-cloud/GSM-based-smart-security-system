"""
Smart Guardian AI - Interactive Physical Microphone & Speaker Tester
IDP Batch-9 Project

Features:
1. Opens COM5 and connects to ESP32 hardware.
2. Displays real-time audio volume & voice activity meter from GPIO 34 microphone.
3. When you speak or play audio near the microphone:
   - Detects acoustic voice waves in real time.
   - Triggers Olaf to speak on the DFPlayer / 8002D speaker.
   - Updates OLED display with winking Kannukotey ;) and live speech subtitles!
"""

import sys
import time
import os

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    print("[ERROR] pyserial is required: pip install pyserial")
    sys.exit(1)

def main():
    print("=" * 65)
    print("🎙️  SMART GUARDIAN AI: REAL-TIME PHYSICAL MICROPHONE & VOICE TESTER")
    print("=" * 65)

    ports = [p.device for p in serial.tools.list_ports.comports()]
    target_port = 'COM5' if 'COM5' in ports else (ports[0] if ports else 'COM5')
    print(f"[PORT] Connecting to ESP32 on {target_port} at 115200 baud...")

    try:
        ser = serial.Serial()
        ser.port = target_port
        ser.baudrate = 115200
        ser.dtr = False
        ser.rts = False
        ser.timeout = 0.5
        ser.open()
    except Exception as e:
        print(f"[ERROR] Could not open {target_port}: {e}")
        print("Please ensure Arduino IDE Serial Monitor is closed.")
        sys.exit(1)

    print("✅ Connected to ESP32 successfully!")
    print("\n-----------------------------------------------------------------")
    print("📢 INSTRUCTIONS:")
    print("1. Speak into the microphone OR play any sound/music from your phone.")
    print("2. Watch the live volume level jump below.")
    print("3. As soon as sound is detected, Olaf will speak out on the speaker")
    print("   and display the speech subtitles with the winking emoji on the OLED!")
    print("-----------------------------------------------------------------\n")

    # Send command to ESP32 to activate mic test mode
    time.sleep(0.5)
    ser.write(b"CMD:TEST_MIC\n")
    ser.flush()

    print("[LISTENING] Continuous physical microphone stream active (Press Ctrl+C to stop):\n")

    try:
        while True:
            if ser.in_waiting > 0:
                raw = ser.readline()
                if raw:
                    line = raw.decode('utf-8', errors='replace').rstrip()
                    if line:
                        if "[MIC-LIVE]" in line or "[MIC-VOICE]" in line or "[SPEECH-SYNC]" in line or "[MP3-SD]" in line:
                            print(f"  {line}")
                        elif "[MIC-MONITOR]" in line:
                            print(f"  --> {line}")
            time.sleep(0.02)
    except KeyboardInterrupt:
        print("\n[STOPPED] Exiting microphone test.")
    finally:
        ser.close()

if __name__ == "__main__":
    main()

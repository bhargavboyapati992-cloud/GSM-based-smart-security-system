import serial
import time
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

print("=" * 60)
print("  📡 LIVE SIM800L GSM SMS TRIGGER & REAL-TIME HARDWARE MONITOR")
print("==============================================================")

try:
    ser = serial.Serial()
    ser.port = 'COM5'
    ser.baudrate = 115200
    ser.dtr = False
    ser.rts = False
    ser.timeout = 0.5
    ser.open()
    print("✅ Successfully opened COM5. Listening for ESP32 boot/loop output...")

    # Drain initial buffer / wait for loop
    t0 = time.time()
    while time.time() - t0 < 4.0:
        raw = ser.readline()
        if raw:
            line = raw.decode('utf-8', errors='replace').rstrip()
            if line:
                print(f"  [BOOT] {line}")

    ser.reset_input_buffer()
    time.sleep(0.5)

    # 1. Test direct passthrough AT
    print("\n--------------------------------------------------------------")
    print(">>> 1. Testing SIM800L Serial Passthrough (Sending 'AT')...")
    print("--------------------------------------------------------------")
    ser.write(b"AT\r\n")
    ser.flush()
    time.sleep(1.2)
    while ser.in_waiting > 0:
        line = ser.readline().decode('utf-8', errors='replace').rstrip()
        if line:
            print(f"  {line}")

    # 2. Test AT+CPIN? (SIM Card Status)
    print("\n--------------------------------------------------------------")
    print(">>> 2. Checking SIM Card (Sending 'AT+CPIN?')...")
    print("--------------------------------------------------------------")
    ser.write(b"AT+CPIN?\r\n")
    ser.flush()
    time.sleep(1.2)
    while ser.in_waiting > 0:
        line = ser.readline().decode('utf-8', errors='replace').rstrip()
        if line:
            print(f"  {line}")

    # 3. Test AT+CSQ (Signal Quality)
    print("\n--------------------------------------------------------------")
    print(">>> 3. Checking Signal Quality (Sending 'AT+CSQ')...")
    print("--------------------------------------------------------------")
    ser.write(b"AT+CSQ\r\n")
    ser.flush()
    time.sleep(1.2)
    while ser.in_waiting > 0:
        line = ser.readline().decode('utf-8', errors='replace').rstrip()
        if line:
            print(f"  {line}")

    # 4. Test AT+CREG? (Network Registration)
    print("\n--------------------------------------------------------------")
    print(">>> 4. Checking Cellular Tower Registration (Sending 'AT+CREG?')...")
    print("--------------------------------------------------------------")
    ser.write(b"AT+CREG?\r\n")
    ser.flush()
    time.sleep(1.2)
    while ser.in_waiting > 0:
        line = ser.readline().decode('utf-8', errors='replace').rstrip()
        if line:
            print(f"  {line}")

    # 5. Check SIM Recharge & Balance (BSNL USSD *123#)
    print("\n--------------------------------------------------------------")
    print(">>> 5. Checking BSNL SIM Balance & Recharge (Sending 'AT+CUSD=1,\"*123#\",15')...")
    print("--------------------------------------------------------------")
    ser.write(b"AT+CUSD=1,\"*123#\",15\r\n")
    ser.flush()
    time.sleep(3.0)
    while ser.in_waiting > 0:
        line = ser.readline().decode('utf-8', errors='replace').rstrip()
        if line:
            print(f"  {line}")

    # 6. Trigger the Emergency SMS Broadcast
    print("\n==============================================================")
    print(">>> 6. TRIGGERING LIVE EMERGENCY SMS BROADCAST (Sending 'SMS')...")
    print("==============================================================")
    ser.write(b"SMS:Smart Guardian AI Test SMS from SIM800L!\n")
    ser.flush()

    print("Listening to live GSM SMS State Machine for 30 seconds...\n")
    t0 = time.time()
    while time.time() - t0 < 30.0:
        if ser.in_waiting > 0:
            raw = ser.readline()
            if raw:
                line = raw.decode('utf-8', errors='replace').rstrip()
                if line:
                    print(f"  {line}")
        time.sleep(0.04)

    ser.close()
    print("\n==============================================================")
    print("✅ GSM SMS trigger and monitoring run complete.")
    print("==============================================================")

except Exception as e:
    print(f"\n❌ Error connecting to COM5: {e}")

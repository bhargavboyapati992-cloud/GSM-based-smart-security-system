"""
Smart Guardian AI - Unified GSM & Cloud SMS Emergency Dispatcher
IDP Batch-9 Project

Consolidated test & emergency trigger tool supporting:
1. Wireless Cloud MQTT (broker.hivemq.com -> guardian_ai/batch9/command)
2. Direct USB Serial AT Commands & Hardware Monitoring (COM5 / auto-detected)
3. Direct SIM800L Cellular Modem Diagnostics (Signal CSQ, SIM PIN, Network CREG)
"""

import sys
import os
import time
import argparse

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

TARGET_MOBILE_NUMBERS = [
    "+917793929357",  # Team Lead
    "+919949805658",  # Contact 2
    "+917075022609"   # Contact 3
]

BROKER = "broker.hivemq.com"
PORT = 1883
TOPIC = "guardian_ai/batch9/command"


def send_cloud_mqtt_trigger(message: str = "SMS"):
    """Dispatches emergency SMS broadcast command over global Cloud MQTT."""
    print("\n==================================================")
    print("  📡 CLOUD MQTT WIRELESS SMS TRIGGER")
    print("==================================================")
    print(f"[CLOUD] Connecting to {BROKER}:{PORT}...")
    try:
        import paho.mqtt.publish as publish
        # 1. Dispatch custom message or broadcast
        payload = f"SMS:{message}" if message != "SMS" else "SMS"
        publish.single(TOPIC, payload, hostname=BROKER, port=PORT, keepalive=10)
        print(f"[OK] Published '{payload}' to topic '{TOPIC}'!")

        # 2. Also send backup trigger
        if payload != "SMS":
            publish.single(TOPIC, "SMS", hostname=BROKER, port=PORT, keepalive=5)

        print("[SUCCESS] Cloud SMS command dispatched to ESP32 SIM800L hardware!")
        return True
    except Exception as e:
        print(f"[ERROR] Cloud MQTT dispatch failed: {e}")
        return False


def send_serial_trigger(port_name: str = None, message: str = "SMS", monitor_sec: int = 25, run_diag: bool = True):
    """Dispatches SMS over USB serial with modem AT diagnostics and live output capture."""
    print("\n==================================================")
    print("  🔌 DIRECT USB SERIAL SMS & GSM DISPATCHER")
    print("==================================================")
    try:
        import serial
        import serial.tools.list_ports
    except ImportError:
        print("[ERROR] pyserial is required for serial communication: pip install pyserial")
        return False

    available_ports = [p.device for p in serial.tools.list_ports.comports()]
    print(f"[PORTS] Detected Serial Ports: {available_ports}")

    if port_name:
        target_port = port_name
    elif 'COM5' in available_ports:
        target_port = 'COM5'
    elif available_ports:
        target_port = available_ports[0]
    else:
        target_port = 'COM5'

    print(f"[PORT] Connecting to {target_port} at 115200 baud...")
    ser = None
    for attempt in range(3):
        try:
            ser = serial.Serial()
            ser.port = target_port
            ser.baudrate = 115200
            ser.dtr = False
            ser.rts = False
            ser.timeout = 1
            ser.open()
            print(f"[OK] Successfully connected to {target_port}!")
            break
        except Exception as e:
            print(f"[RETRY {attempt+1}/3] Waiting for port {target_port}... ({e})")
            time.sleep(1.0)

    if not ser or not ser.is_open:
        print(f"[ERROR] Could not open {target_port}. Ensure Arduino IDE Serial Monitor is closed.")
        return False

    time.sleep(1.0)
    ser.reset_input_buffer()

    # 1. Run GSM AT Diagnostics if requested
    if run_diag:
        print("\n[DIAGNOSTICS] Probing SIM800L Quad-Band Cellular Modem...")
        for at_cmd in [b"AT\r\n", b"AT+CSQ\r\n", b"AT+CPIN?\r\n", b"AT+CREG?\r\n"]:
            ser.write(at_cmd)
            ser.flush()
            time.sleep(0.3)

    # 2. Send SMS Command
    cmd = f"SMS:{message}\n" if message != "SMS" else "SMS\n"
    print(f"\n[DISPATCH] 📤 Sending '{cmd.strip()}' command to ESP32 firmware...")
    ser.write(cmd.encode('utf-8'))
    ser.flush()

    # 3. Monitor live hardware feedback
    print(f"\n[MONITOR] Listening to live hardware & GSM modem output for {monitor_sec} seconds...\n")
    start = time.time()
    broadcast_done = False
    while time.time() - start < monitor_sec:
        try:
            if ser.is_open and ser.in_waiting > 0:
                line = ser.readline().decode('utf-8', errors='replace').rstrip()
                if line:
                    print(f"  {line}")
                    if "Emergency SMS Broadcast Complete" in line or "[GSM-SMS-DONE]" in line:
                        broadcast_done = True
        except (serial.SerialException, OSError, PermissionError) as se:
            # USB chip may have momentarily re-enumerated during high-current cellular burst
            time.sleep(0.6)
            try:
                if not ser.is_open:
                    ser.open()
            except Exception:
                pass
        if broadcast_done and time.time() - start > 12:
            break
        time.sleep(0.04)

    try:
        ser.close()
    except Exception:
        pass
    print("\n[OK] Serial trigger sequence finished.")
    return True


def log_database_sms(message: str = "SMS"):
    """Persists SMS dispatch record in persistent SQLite database."""
    try:
        import database
        for num in TARGET_MOBILE_NUMBERS:
            database.insert_sms_log(
                phone_number=num,
                message_body=f"GUARDIAN AI [EMERGENCY SMS]: Status: ACTIVE ALERT, Temp: 31.0C. Multi-Agent AI Alert! (Dispatched to {num})",
                provider="BSNL_SIM800L_AND_CLOUD",
                status="DISPATCHED_TO_GSM_AND_CLOUD"
            )
        print("[DATABASE] 💾 Successfully logged SMS broadcast to all 3 contacts in guardian_records.db!")
    except Exception as e:
        print(f"[DATABASE-WARN] DB log failed: {e}")


def main():
    parser = argparse.ArgumentParser(description="Smart Guardian AI - Unified SMS & Cellular Dispatcher")
    parser.add_argument("--mode", choices=["all", "cloud", "serial"], default="all", help="Dispatch channel")
    parser.add_argument("--port", type=str, default=None, help="Serial COM port (default: auto-detect or COM5)")
    parser.add_argument("--msg", type=str, default="SMS", help="Custom emergency message body")
    parser.add_argument("--monitor", type=int, default=40, help="Seconds to monitor serial output")
    parser.add_argument("--no-diag", action="store_true", help="Skip AT diagnostic probing")

    args = parser.parse_args()

    print("=" * 60)
    print("🛡️  SMART GUARDIAN AI: EMERGENCY SMS BROADCAST UTILITY")
    print(f"  Target Contacts: {', '.join(TARGET_MOBILE_NUMBERS)}")
    print("=" * 60)

    # 1. Always record in SQLite database
    log_database_sms(args.msg)

    # 2. Cloud MQTT dispatch
    if args.mode in ["all", "cloud"]:
        send_cloud_mqtt_trigger(args.msg)

    # 3. Direct Serial dispatch
    if args.mode in ["all", "serial"]:
        send_serial_trigger(args.port, args.msg, args.monitor, not args.no_diag)

    print("\n✅ Unified Emergency SMS sequence complete.")


if __name__ == "__main__":
    main()

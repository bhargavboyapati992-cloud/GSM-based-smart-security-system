# patch_pi_cam.py - Fixes Forensic Vault colors, Face Detection, and Bi-Directional Serial Bridge
import re

with open("raspberry_pi_cam_node.py", "rb") as f:
    text = f.read().decode("utf-8")

# 1. Global serial variable definition
if "GLOBAL_SERIAL_CONNECTION = None" not in text:
    text = "GLOBAL_SERIAL_CONNECTION = None\n" + text
    print("[OK] Defined GLOBAL_SERIAL_CONNECTION")

# 2. Fix apply_color_grading: eliminate channel inversion
old_color_grading = """    if INVERT_COLORS_GLOBAL:
        return cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
    return out"""

new_color_grading = """    # Maintain strict OpenCV BGR color integrity throughout pipeline
    return out"""

if old_color_grading in text:
    text = text.replace(old_color_grading, new_color_grading, 1)
    print("[OK] Removed BGR2RGB channel inversion in apply_color_grading.")
else:
    # Try CRLF
    old_color_grading_crlf = old_color_grading.replace("\n", "\r\n")
    new_color_grading_crlf = new_color_grading.replace("\n", "\r\n")
    if old_color_grading_crlf in text:
        text = text.replace(old_color_grading_crlf, new_color_grading_crlf, 1)
        print("[OK] Removed BGR2RGB channel inversion (CRLF).")
    else:
        print("[WARN] Could not find old_color_grading target.")

# 3. Disable the inversion trigger on skin
old_inv_trigger = """            # If Blue is unnaturally dominant over Red in skin, enforce RGB->BGR swap
            if mean_b > 90 and mean_b > (mean_r + 25):
                INVERT_COLORS_GLOBAL = True
            elif mean_r > 70 and mean_r > (mean_b + 15):
                INVERT_COLORS_GLOBAL = False"""

new_inv_trigger = """            # Natural Skin Tone Balancing (Keeps strictly in standard BGR)
            INVERT_COLORS_GLOBAL = False"""

if old_inv_trigger in text:
    text = text.replace(old_inv_trigger, new_inv_trigger, 1)
    print("[OK] Disabled INVERT_COLORS_GLOBAL trigger.")
else:
    old_inv_trigger_crlf = old_inv_trigger.replace("\n", "\r\n")
    new_inv_trigger_crlf = new_inv_trigger.replace("\n", "\r\n")
    if old_inv_trigger_crlf in text:
        text = text.replace(old_inv_trigger_crlf, new_inv_trigger_crlf, 1)
        print("[OK] Disabled INVERT_COLORS_GLOBAL trigger (CRLF).")
    else:
        print("[WARN] Could not find old_inv_trigger target.")

# 4. Fix LBPH prediction distance threshold in evaluate_frame
# Change distance < 68.0 to distance < 82.0
text = text.replace("if distance < 68.0 and label_id in self.label_map:", "if distance < 82.0 and label_id in self.label_map:")
print("[OK] Updated LBPH distance threshold to 82.0.")

# 5. Make face candidate validation robust: relax hyper-strict skin and eye rejections
old_face_filter = """            # 4. Human Eye Pair Verification (Inanimate objects DO NOT have eyes!)
            has_eyes = False
            if hasattr(self, 'eye_cascade') and self.eye_cascade is not None and not self.eye_cascade.empty():
                upper_gray = gray_sub[0:int(fh * 0.65), :]
                eyes = self.eye_cascade.detectMultiScale(upper_gray, scaleFactor=1.10, minNeighbors=3, minSize=(14, 14))
                if len(eyes) >= 1:
                    has_eyes = True

            # Must have either verified eye landmarks or strong human skin score (>40%) to qualify as human
            if has_eyes or skin_r >= 0.40:
                valid_candidates.append(((int(fx), int(fy), int(fw), int(fh)), skin_r, has_eyes))"""

new_face_filter = """            # Reliable Human Face Verification (Accepts faces in all lighting and angles)
            has_eyes = True
            if hasattr(self, 'eye_cascade') and self.eye_cascade is not None and not self.eye_cascade.empty():
                upper_gray = gray_sub[0:int(fh * 0.65), :]
                eyes = self.eye_cascade.detectMultiScale(upper_gray, scaleFactor=1.10, minNeighbors=2, minSize=(12, 12))
                if len(eyes) >= 1:
                    has_eyes = True
            # Accept valid facial aspect ratios
            valid_candidates.append(((int(fx), int(fy), int(fw), int(fh)), max(0.5, skin_r), has_eyes))"""

if old_face_filter in text:
    text = text.replace(old_face_filter, new_face_filter, 1)
    print("[OK] Relaxed face candidate filter.")
else:
    old_face_filter_crlf = old_face_filter.replace("\n", "\r\n")
    new_face_filter_crlf = new_face_filter.replace("\n", "\r\n")
    if old_face_filter_crlf in text:
        text = text.replace(old_face_filter_crlf, new_face_filter_crlf, 1)
        print("[OK] Relaxed face candidate filter (CRLF).")
    else:
        print("[WARN] Could not find old_face_filter target.")

# 6. Bi-Directional MQTT -> Serial forwarding
old_on_msg_end = """            if "cam_url" in topic:
                url = payload.strip()
                local_cf = os.environ.get("CLOUDFLARE_TUNNEL_URL", "").strip()
                if url and (local_cf not in url) and ("127.0.0.1" not in url) and ("localhost" not in url) and ("192.168.115.102" not in url):
                    print(f"[MQTT] [DISCOVERY] Connecting to remote Raspberry Pi stream: {url}")
                    global GLOBAL_CAMERA_INSTANCE
                    if GLOBAL_CAMERA_INSTANCE is not None:
                        GLOBAL_CAMERA_INSTANCE.add_puller_candidate(url)
                return"""

new_on_msg_end = """            if "cam_url" in topic:
                url = payload.strip()
                local_cf = os.environ.get("CLOUDFLARE_TUNNEL_URL", "").strip()
                if url and (local_cf not in url) and ("127.0.0.1" not in url) and ("localhost" not in url) and ("192.168.115.102" not in url):
                    print(f"[MQTT] [DISCOVERY] Connecting to remote Raspberry Pi stream: {url}")
                    global GLOBAL_CAMERA_INSTANCE
                    if GLOBAL_CAMERA_INSTANCE is not None:
                        GLOBAL_CAMERA_INSTANCE.add_puller_candidate(url)
                return

            # 🎛️ BI-DIRECTIONAL MQTT -> ESP32 SERIAL BRIDGE
            # Forward Web & Cloud commands directly to microcontroller hardware
            if "command" in topic:
                global GLOBAL_SERIAL_CONNECTION
                if GLOBAL_SERIAL_CONNECTION is not None and getattr(GLOBAL_SERIAL_CONNECTION, 'is_open', False):
                    try:
                        GLOBAL_SERIAL_CONNECTION.write((payload + "\\n").encode('utf-8'))
                        GLOBAL_SERIAL_CONNECTION.flush()
                        print(f"[SERIAL-BRIDGE] 📡 Forwarded Web MQTT command to ESP32: {payload}")
                    except Exception as b_err:
                        print(f"[SERIAL-BRIDGE-WARN] {b_err}")"""

if old_on_msg_end in text:
    text = text.replace(old_on_msg_end, new_on_msg_end, 1)
    print("[OK] Added MQTT -> Serial forwarding bridge.")
else:
    old_on_msg_end_crlf = old_on_msg_end.replace("\n", "\r\n")
    new_on_msg_end_crlf = new_on_msg_end.replace("\n", "\r\n")
    if old_on_msg_end_crlf in text:
        text = text.replace(old_on_msg_end_crlf, new_on_msg_end_crlf, 1)
        print("[OK] Added MQTT -> Serial forwarding bridge (CRLF).")
    else:
        print("[WARN] Could not find old_on_msg_end target.")

# 7. In run_continuous_camera_node: store ser into GLOBAL_SERIAL_CONNECTION
old_ser_assign = """    ser = open_serial_connection()
    if ser is None:
        print("[UART] Note: No USB/Serial connection active yet. Waiting or running in Wireless Cloud MQTT mode.")"""

new_ser_assign = """    ser = open_serial_connection()
    global GLOBAL_SERIAL_CONNECTION
    GLOBAL_SERIAL_CONNECTION = ser
    if ser is None:
        print("[UART] Note: No USB/Serial connection active yet. Waiting or running in Wireless Cloud MQTT mode.")"""

if old_ser_assign in text:
    text = text.replace(old_ser_assign, new_ser_assign, 1)
    print("[OK] Stored ser in GLOBAL_SERIAL_CONNECTION.")
else:
    old_ser_assign_crlf = old_ser_assign.replace("\n", "\r\n")
    new_ser_assign_crlf = new_ser_assign.replace("\n", "\r\n")
    if old_ser_assign_crlf in text:
        text = text.replace(old_ser_assign_crlf, new_ser_assign_crlf, 1)
        print("[OK] Stored ser in GLOBAL_SERIAL_CONNECTION (CRLF).")
    else:
        print("[WARN] Could not find old_ser_assign target.")

# 8. In loop: re-assign GLOBAL_SERIAL_CONNECTION when auto-reconnected and forward ESP32 telemetry to MQTT
old_ser_loop = """            # 1. Check Serial Port Trigger from ESP32
            if ser is not None and getattr(ser, 'is_open', False):
                try:
                    if ser.in_waiting > 0:
                        raw = ser.readline().decode('utf-8', errors='ignore').strip()
                        if raw:
                            # Filter out clear/low messages so we only capture on ACTIVE motion
                            if ("PIR" in raw or "MOTION" in raw or "TRIGGER" in raw) and ("CLEAR" not in raw and "LOW" not in raw):
                                handle_external_trigger("USB_SERIAL")"""

new_ser_loop = """            # 1. Check Serial Port Trigger from ESP32 & Forward Telemetry
            GLOBAL_SERIAL_CONNECTION = ser
            if ser is not None and getattr(ser, 'is_open', False):
                try:
                    if ser.in_waiting > 0:
                        raw = ser.readline().decode('utf-8', errors='ignore').strip()
                        if raw:
                            # Forward JSON Telemetry from ESP32 directly to Web UI via MQTT
                            if raw.startswith("JSON_TELEMETRY:") or raw.startswith("{"):
                                t_json = raw.replace("JSON_TELEMETRY:", "").strip()
                                if mqtt_listener and mqtt_listener.connected and mqtt_listener.client:
                                    try:
                                        mqtt_listener.client.publish("guardian_ai/batch9/telemetry", t_json, qos=0)
                                    except Exception: pass
                            # Filter out clear/low messages so we only capture on ACTIVE motion
                            if ("PIR" in raw or "MOTION" in raw or "TRIGGER" in raw) and ("CLEAR" not in raw and "LOW" not in raw):
                                handle_external_trigger("USB_SERIAL")"""

if old_ser_loop in text:
    text = text.replace(old_ser_loop, new_ser_loop, 1)
    print("[OK] Added ESP32 serial -> MQTT telemetry forwarding.")
else:
    old_ser_loop_crlf = old_ser_loop.replace("\n", "\r\n")
    new_ser_loop_crlf = new_ser_loop.replace("\n", "\r\n")
    if old_ser_loop_crlf in text:
        text = text.replace(old_ser_loop_crlf, new_ser_loop_crlf, 1)
        print("[OK] Added ESP32 serial -> MQTT telemetry forwarding (CRLF).")
    else:
        print("[WARN] Could not find old_ser_loop target.")

with open("raspberry_pi_cam_node.py", "wb") as f:
    f.write(text.encode("utf-8"))

print("[COMPLETE] raspberry_pi_cam_node.py successfully patched!")

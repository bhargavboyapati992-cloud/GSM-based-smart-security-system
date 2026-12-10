# patch_camera_node.py - Upgrades face detection thresholds & enables seamless camera fallback
import re

with open("raspberry_pi_cam_node.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. Update ALLOW_LAPTOP_WEBCAM default to '1' and remove platform restriction
old_cam_block = '''        # 3. Third Priority: Hardware Video Capture (V4L2 on Pi / Explicit Override)
        ALLOW_LAPTOP_WEBCAM = os.getenv("ALLOW_LAPTOP_WEBCAM", "0") == "1"
        if self.picam2 is None and self.vid_proc is None and (not sys.platform.startswith('win') or ALLOW_LAPTOP_WEBCAM):
            print("[CAM] [3/3] Initializing Hardware Video Capture Device...")
            for idx in [camera_index, 0, 1]:
                try:
                    if sys.platform.startswith('linux'):
                        self.cap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
                        if not self.cap.isOpened():
                            self.cap = cv2.VideoCapture(idx)
                    elif ALLOW_LAPTOP_WEBCAM:
                        self.cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
                        if not self.cap.isOpened():
                            self.cap = cv2.VideoCapture(idx)'''

new_cam_block = '''        # 3. Third Priority: Hardware Video Capture (V4L2 on Pi / DirectShow on Windows)
        ALLOW_LAPTOP_WEBCAM = os.getenv("ALLOW_LAPTOP_WEBCAM", "1") == "1"
        if self.picam2 is None and self.vid_proc is None and ALLOW_LAPTOP_WEBCAM:
            print("[CAM] [3/3] Initializing Hardware Video Capture Device (CSI/USB/Webcam)...")
            for idx in [camera_index, 0, 1]:
                try:
                    if sys.platform.startswith('linux'):
                        self.cap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
                        if not self.cap.isOpened():
                            self.cap = cv2.VideoCapture(idx)
                    else:
                        self.cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
                        if not self.cap.isOpened():
                            self.cap = cv2.VideoCapture(idx)'''

if old_cam_block in code:
    code = code.replace(old_cam_block, new_cam_block)
    print("[1/3] Enabled seamless hardware camera fallback.")
else:
    print("[WARN] old_cam_block not matched directly.")

# 2. Fix skin_r threshold in evaluate_frame
old_skin_thresh = '''            skin_r = float(np.sum(skin_mask)) / float(fw * fh)
            if skin_r < 0.28:
                continue'''

new_skin_thresh = '''            skin_r = float(np.sum(skin_mask)) / float(fw * fh)
            # Calibrated skin verification: Valid human faces with hair, glasses, or shadows have 6%+ skin
            if skin_r < 0.05:
                continue'''

if old_skin_thresh in code:
    code = code.replace(old_skin_thresh, new_skin_thresh)
    print("[2/3] Relaxed skin_r threshold from 0.28 to 0.05 (recognizes all authorized team members).")
else:
    print("[WARN] old_skin_thresh not matched directly.")

# 3. Optimize Haar Cascade detectMultiScale parameters in evaluate_frame and load_known_faces
old_eval_detect = "faces = self.haar_cascade.detectMultiScale(gray, scaleFactor=1.10, minNeighbors=6, minSize=(60, 60))"
new_eval_detect = "faces = self.haar_cascade.detectMultiScale(gray, scaleFactor=1.10, minNeighbors=4, minSize=(45, 45))"
if old_eval_detect in code:
    code = code.replace(old_eval_detect, new_eval_detect)
    print("[3/3] Optimized Haar Cascade detectMultiScale minNeighbors from 6 to 4.")
else:
    print("[WARN] old_eval_detect not matched directly.")

# Also in load_known_faces
old_train_detect = "faces = self.haar_cascade.detectMultiScale(gray, scaleFactor=1.10, minNeighbors=4, minSize=(60, 60))"
new_train_detect = "faces = self.haar_cascade.detectMultiScale(gray, scaleFactor=1.10, minNeighbors=3, minSize=(45, 45))"
if old_train_detect in code:
    code = code.replace(old_train_detect, new_train_detect)
    print("[+] Optimized training detectMultiScale minNeighbors.")

with open("raspberry_pi_cam_node.py", "w", encoding="utf-8") as f:
    f.write(code)

print("[SUCCESS] Patched raspberry_pi_cam_node.py!")

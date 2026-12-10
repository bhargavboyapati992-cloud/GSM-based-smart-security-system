# patch_training_selector.py
with open("raspberry_pi_cam_node.py", "r", encoding="utf-8") as f:
    code = f.read()

target = '''                        if self.haar_cascade and not self.haar_cascade.empty():
                            for mn in (3, 2, 1):
                                fcs = self.haar_cascade.detectMultiScale(gray_w, scaleFactor=1.05, minNeighbors=mn, minSize=(30, 30))
                                if len(fcs) > 0:
                                    best_face = max(fcs, key=lambda fc: fc[2] * fc[3])
                                    best_working_gray = gray_w
                                    break'''

replacement = '''                        if self.haar_cascade and not self.haar_cascade.empty():
                            for mn in (4, 3, 2):
                                fcs = self.haar_cascade.detectMultiScale(gray_w, scaleFactor=1.08, minNeighbors=mn, minSize=(45, 45))
                                if len(fcs) > 0:
                                    valid_fcs = []
                                    ycrcb_w = cv2.cvtColor(working, cv2.COLOR_BGR2YCrCb)
                                    for fc in fcs:
                                        fx, fy, fw, fh = fc
                                        sub_y = ycrcb_w[fy:fy+fh, fx:fx+fw]
                                        sub_b = working[fy:fy+fh, fx:fx+fw]
                                        cr_c, cb_c, y_c = sub_y[:, :, 1], sub_y[:, :, 2], sub_y[:, :, 0]
                                        r_c = sub_b[:, :, 2].astype(int)
                                        mask = ((cr_c >= 130) & (cr_c <= 175) & (cb_c >= 75) & (cb_c <= 130) & (y_c >= 35) & (r_c > 45))
                                        sr = float(np.sum(mask)) / float(fw * fh)
                                        if sr >= 0.10:
                                            valid_fcs.append((fc, sr))
                                    if valid_fcs:
                                        best_face = max(valid_fcs, key=lambda v: v[1] * np.sqrt(v[0][2] * v[0][3]))[0]
                                        best_working_gray = gray_w
                                        break
                                    else:
                                        best_face = max(fcs, key=lambda fc: fc[2] * fc[3])
                                        best_working_gray = gray_w
                                        break'''

if target in code:
    code = code.replace(target, replacement)
    with open("raspberry_pi_cam_node.py", "w", encoding="utf-8") as f:
        f.write(code)
    print("[SUCCESS] Patched training selector with skin-aware face extraction!")
else:
    print("[WARN] Target not found in raspberry_pi_cam_node.py")

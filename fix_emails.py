# fix_emails.py - Replaces misspelled emails project-wide
import glob
import os

files_to_check = [
    "database.py",
    "agents.py",
    "main.py",
    "raspberry_pi_cam_node.py",
    "ui.html",
    "index.html",
    "send_sms_now.py",
    "sync_to_pi.py"
]

wrong1 = "suraganaithanusri@gmail.com"
right1 = "suraganithanusri3753@gmail.com"

wrong2 = "peddinennipardhuavinash@gmail.com"
right2 = "peddinenipardhuavinash@gmail.com"

for fname in files_to_check:
    if os.path.exists(fname):
        with open(fname, "rb") as f:
            content = f.read().decode("utf-8")
        
        c1 = content.count(wrong1)
        c2 = content.count(wrong2)
        if c1 > 0 or c2 > 0:
            content = content.replace(wrong1, right1)
            content = content.replace(wrong2, right2)
            with open(fname, "wb") as f:
                f.write(content.encode("utf-8"))
            print(f"[OK] {fname}: Replaced {c1} of email 1, {c2} of email 2.")
        else:
            print(f"[SKIP] {fname}: No occurrences found.")

print("[COMPLETE] All email addresses corrected project-wide!")

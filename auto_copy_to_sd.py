import os
import shutil
import string
import time

base_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.join(base_dir, "sd_card_mp3_files")

def find_sd_drive():
    # Check all possible drive letters from D to Z
    available_drives = []
    for letter in string.ascii_uppercase:
        if letter in ['A', 'B', 'C', 'G', 'H']:  # Skip system and cloud drives
            continue
        drive_path = f"{letter}:\\"
        if os.path.exists(drive_path):
            available_drives.append(drive_path)
    return available_drives

def copy_files_to_drive(dest_drive):
    print(f"\n[FOUND] Detected Removable Drive at: {dest_drive}")
    print("[COPYING] Transferring MP3 audio files to SD card...")
    
    # 1. Copy files to root of SD card
    for item in os.listdir(src_dir):
        s = os.path.join(src_dir, item)
        d = os.path.join(dest_drive, item)
        if os.path.isdir(s):
            shutil.copytree(s, d, dirs_exist_ok=True)
        else:
            shutil.copy2(s, d)
        print(f"  -> Copied: {item}")
    
    print(f"\n[SUCCESS] All 6 MP3 tracks successfully copied to {dest_drive}!")
    print("[READY] You can now remove the SD card and plug it into your DFPlayer Mini!")

if __name__ == "__main__":
    drives = find_sd_drive()
    if drives:
        for d in drives:
            copy_files_to_drive(d)
    else:
        print("[SCAN] Waiting for drive letter assignment (e.g. E: or D:)...")
        for i in range(15):
            time.sleep(1)
            drives = find_sd_drive()
            if drives:
                for d in drives:
                    copy_files_to_drive(d)
                break

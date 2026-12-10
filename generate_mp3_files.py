import os
from gtts import gTTS

base_dir = os.path.dirname(os.path.abspath(__file__))
out_dir = os.path.join(base_dir, "sd_card_mp3_files")
mp3_sub_dir = os.path.join(out_dir, "MP3")

os.makedirs(out_dir, exist_ok=True)
os.makedirs(mp3_sub_dir, exist_ok=True)

tracks = {
    "0001.mp3": "Welcome to Home! Smart Guardian AI is online and monitoring all sectors.",
    "0002.mp3": "Hey hi! What do you want today? Olaf is listening! How can I assist with safety today?",
    "0003.mp3": "Emergency Alert! Active Fire hazard detected! Automatic suppression mist and evacuation sirens are engaged.",
    "0004.mp3": "System reset confirmed! All alarms and sirens cleared. Olaf is restored to nominal safe state.",
    "0005.mp3": "Current facility status is nominal safe state. Temperature is normal, flame sensor is clear, and access is authorized.",
    "0006.mp3": "Security Warning! Unauthorized access detected by PIR motion sensor. Adaptive thermal ceiling lowered to 40 degrees.",
    "0007.mp3": "Critical Multi-Hazard! Simultaneous fire outbreak and unauthorized access detected! Emergency protocols activated.",
    "0008.mp3": "AI Thermal Warning! Ambient temperature is rising toward the baseline ceiling. Exhaust ventilation active.",
    "0009.mp3": "Agent 1 Safety Decision report: Real-time multi-sensor fusion classifies facility risk index at nominal baseline.",
    "0010.mp3": "Agent 2 Forensic Auditor report: Evacuation pathways verified. Incident dossier recorded in SQLite database.",
    "0011.mp3": "Agent 3 Environmental Sentinel report: Thermal drift tracking nominal at plus 0.01 degrees per minute.",
    "0012.mp3": "Agent 4 Hardware Health report: All sensor GPIO buses, SIM800L modem, and OLED displays are healthy.",
    "0013.mp3": "Core temperature is within safe limits against the adaptive ceiling. All thermal envelopes are stable.",
    "0014.mp3": "Optical infrared flame sensors report zero combustion. Monitored zones are clear of fire hazards.",
    "0015.mp3": "Perimeter security status: Authorized access only. Containment magnetic doors remain unlocked.",
    "0016.mp3": "BSNL SIM800L Cellular Modem is online. Direct emergency SMS dispatch is ready over local cellular towers.",
    "0017.mp3": "Emergency contacts registered: Batch-9 Project Lead, User mobile, and backup emergency services.",
    "0018.mp3": "Safety protocol: Please remain calm and proceed toward the designated primary emergency exit route.",
    "0019.mp3": "System self-diagnostic complete. All four AI agents and edge hardware gateways are synchronized.",
    "0020.mp3": "Facility is secure. Have a great and safe day!",
    "0021.mp3": "Hey hi Navya! Voice verified, welcome to home! System authorized.",
    "0022.mp3": "Hey hi Nayana! Voice verified, welcome to home! System authorized.",
    "0023.mp3": "Hey hi Thanusri! Voice verified, welcome to home! System authorized.",
    "0024.mp3": "Access Denied! Voice identity not recognized. Unauthorized access blocked.",
    "0025.mp3": "Security voice challenge active. Please speak your random code into the microphone now."
}

print("[START] Generating complete 25-track multi-agent voice and hazard audio library...")
for filename, speech_text in tracks.items():
    tts = gTTS(text=speech_text, lang='en', tld='co.in', slow=False)
    p1 = os.path.join(out_dir, filename)
    p2 = os.path.join(mp3_sub_dir, filename)
    tts.save(p1)
    tts.save(p2)
    print(f"  [OK] Created {filename} -> \"{speech_text}\"")

print(f"\n[DONE] All 25 MP3 audio files generated successfully in: {out_dir}")

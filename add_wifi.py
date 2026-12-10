with open(r'smart_guardian\smart_guardian.ino', 'r', encoding='utf-8') as f:
    text = f.read()

old_str = 'wifiMulti.addAP("PALNADU 408_5G", "palnadu408");'
new_str = 'wifiMulti.addAP("Prakash", "7981288383");\n  wifiMulti.addAP("PALNADU 408_2G", "palnadu408");\n  wifiMulti.addAP("PALNADU 408_5G", "palnadu408");'

if old_str in text:
    text = text.replace(old_str, new_str, 1)
    with open(r'smart_guardian\smart_guardian.ino', 'w', encoding='utf-8') as f:
        f.write(text)
    print("SUCCESS: PALNADU 408_2G and Prakash added to ESP32 Wi-Fi!")
else:
    print("WARNING: Pattern not found in smart_guardian.ino")


with open(r'smart_guardian\smart_guardian.ino', 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
for i, line in enumerate(lines):
    if '[RGB] Swapped Red' in line:
        new_lines.append('    Serial.printf("[RGB] Swapped Red and Green Pins: R=%d, G=%d\\n", pinRgbRed, pinRgbGreen);\n')
    elif '[RGB] Swapped Green' in line:
        new_lines.append('    Serial.printf("[RGB] Swapped Green and Blue Pins: G=%d, B=%d\\n", pinRgbGreen, pinRgbBlue);\n')
    elif '", pinRgbRed, pinRgbGreen);' in line or '", pinRgbGreen, pinRgbBlue);' in line:
        continue # skip the stray closing line
    else:
        new_lines.append(line)

with open(r'smart_guardian\smart_guardian.ino', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Syntax fix successfully applied!")


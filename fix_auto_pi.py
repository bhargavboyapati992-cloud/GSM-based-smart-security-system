with open("auto_pi_connector.py", "rb") as f:
    content = f.read()

target = b"import subprocess\r\nfrom pathlib import Path"
if target not in content:
    target = b"import subprocess\nfrom pathlib import Path"

replacement = b"import sys\r\nimport subprocess\r\nfrom pathlib import Path"

if target in content:
    content = content.replace(target, replacement, 1)
    with open("auto_pi_connector.py", "wb") as f:
        f.write(content)
    print("Fixed import sys in auto_pi_connector.py!")
else:
    print("Target not found!")


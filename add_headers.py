with open(r"smart_guardian\smart_guardian.ino", "rb") as f:
    raw = f.read()

hdr_target = b"#include <Wire.h>"
hdr_replace = b"#include <Wire.h>\r\n#include \"soc/soc.h\"\r\n#include \"soc/rtc_cntl_reg.h\""

if hdr_target in raw:
    raw = raw.replace(hdr_target, hdr_replace, 1)
    with open(r"smart_guardian\smart_guardian.ino", "wb") as f:
        f.write(raw)
    print("Added soc/soc.h and soc/rtc_cntl_reg.h successfully!")
else:
    print("hdr_target not found!")


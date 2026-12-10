# update_email_delivery.py
import re

with open("database.py", "r", encoding="utf-8") as f:
    content = f.read()

target = """    if smtp_user and smtp_pass:
        try:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as s:
                s.ehlo()
                s.starttls()
                s.ehlo()
                s.login(smtp_user, smtp_pass)
                s.sendmail(smtp_user, recipients, msg.as_string())
            status = "DISPATCHED"
            print(f"[EMERGENCY-EMAIL-SENT] Alert email with photo sent to {recipients} via {smtp_host}!")"""

replacement = """    if smtp_user and smtp_pass:
        try:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as s:
                s.ehlo()
                s.starttls()
                s.ehlo()
                s.login(smtp_user, smtp_pass)
                # Dispatch individual dedicated messages so each recipient receives directly in primary inbox
                for r in recipients:
                    try:
                        del msg["To"]
                    except Exception:
                        pass
                    msg["To"] = r
                    s.sendmail(smtp_user, [r], msg.as_string())
                    print(f"[EMERGENCY-EMAIL-SENT] Dedicated alert email with photo delivered to {r}!")
            status = "DISPATCHED"
            print(f"[EMERGENCY-EMAIL-SENT] All {len(recipients)} emergency contacts successfully notified via {smtp_host}!")"""

if target in content:
    content = content.replace(target, replacement)
    with open("database.py", "w", encoding="utf-8") as f:
        f.write(content)
    print("[SUCCESS] Successfully updated database.py for guaranteed individual recipient delivery!")
else:
    print("[WARN] Target not found in database.py")

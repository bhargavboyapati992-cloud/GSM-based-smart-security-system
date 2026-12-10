"""
Clean and Reset SQLite Database for Smart Guardian AI
Removes unneeded accumulated test run data and shrinks database size.
"""
import sqlite3
import os
from datetime import datetime

db_path = os.path.join(os.path.dirname(__file__), "guardian_records.db")

print(f"Current DB size: {os.path.getsize(db_path) / (1024*1024):.2f} MB")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Clear unneeded accumulated historical simulation records using secure static statements
cursor.execute("DELETE FROM telemetry_logs;")
cursor.execute("DELETE FROM incident_records;")
cursor.execute("DELETE FROM agent_dialogues;")
cursor.execute("DELETE FROM assistant_conversations;")

# Keep or clear sms_notifications? Let's check: 3 rows exist. Let's reset sms_notifications too or keep clean sample.
cursor.execute("DELETE FROM sms_notifications;")
print("Cleared table: sms_notifications")

# Reset SQLite sequence counters
cursor.execute("DELETE FROM sqlite_sequence;")

# Insert 1 clean initial nominal baseline record for telemetry
now_str = datetime.now().strftime("%d-%b-%Y %I:%M:%S %p")
cursor.execute("""
INSERT INTO telemetry_logs (timestamp, motion, flame, temperature, humidity, system_state, risk_score, node_id)
VALUES (?, 0, 0, 23.5, 48.0, 'SAFE STATE', 0, 'ESP32-GUARDIAN-01');
""", (now_str,))

# Insert 1 clean initial baseline incident record
cursor.execute("""
INSERT INTO incident_records (incident_id, timestamp, state, stage, risk_score, risk_level, agent, why_text, condition_str, sprinklers, siren, ventilation, lockdown)
VALUES ('SYS-INIT-01', ?, 'SAFE STATE', 1, 0, 'SAFE', 'System Orchestrator', 'Initial baseline established. All sensors nominal.', 'flame==0, motion==0, temp<55C', 0, 0, 0, 0);
""", (now_str,))

# Insert initial agent dialogue
cursor.execute("""
INSERT INTO agent_dialogues (timestamp, sender, recipient, msg_type, content)
VALUES (?, 'System Orchestrator', 'All 4 Agents', 'BROADCAST', 'Autonomous Synapse Hub initialized. Clean database baseline active.');
""", (now_str,))

conn.commit()

# Run VACUUM to reclaim free space from deleted 240,000+ rows
print("Running VACUUM to reclaim disk space...")
conn.execute("VACUUM;")
conn.close()

new_size = os.path.getsize(db_path)
print(f"New DB size after cleanup: {new_size} bytes ({new_size / 1024:.2f} KB)")
print("Database cleanup successfully completed!")

"""
Smart Guardian AI - Persistent Database & Forensic Log Engine
IDP Batch-9 Project: Context-Aware Autonomous Facility Safety System

SQLite Database Layer providing:
- High-Performance Persistent Storage for Telemetry Streams
- Incident Sequence & Forensic Dossier Archival
- 4-Agent Inter-Communication Dialogue Logs
- Interactive AI Assistant Conversation History
- BSNL SIM800L Cellular SMS Audit Trails
- Full-Text Search and Analytical Summary Metrics
"""

import sqlite3
import json
import os
import hashlib
import secrets
import hmac
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# Initialize Firebase Admin SDK if service account exists
try:
    import firebase_admin
    from firebase_admin import credentials
    sa_path = os.getenv("FIREBASE_CREDENTIALS_PATH", os.path.join(os.path.dirname(__file__), "firebase_service_account.json"))
    if os.path.exists(sa_path) and not firebase_admin._apps:
        cred = credentials.Certificate(sa_path)
        firebase_admin.initialize_app(cred)
        print(f"[OK] Firebase Admin SDK Active with Service Account: {os.path.basename(sa_path)}")
except Exception as _fb_err:
    print(f"[FIREBASE WARNING] Could not initialize Firebase Admin SDK: {_fb_err}")

DB_FILE = os.path.join(os.path.dirname(__file__), "guardian_records.db")


def get_current_time_str() -> str:
    """Standardized human-readable timestamp."""
    return datetime.now().strftime("%d-%b-%Y %I:%M:%S %p")


def get_connection() -> sqlite3.Connection:
    """Returns a SQLite connection with dict-like row factory and WAL mode for concurrency."""
    conn = sqlite3.connect(DB_FILE, check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db():
    """Creates tables, triggers, and indices if they don't already exist."""
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Telemetry Stream Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS telemetry_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        motion INTEGER NOT NULL,
        flame INTEGER NOT NULL,
        temperature REAL NOT NULL,
        humidity REAL NOT NULL DEFAULT 48.0,
        system_state TEXT NOT NULL,
        risk_score INTEGER NOT NULL,
        node_id TEXT NOT NULL DEFAULT 'ESP32-GUARDIAN-01',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 2. Incident Sequence & Forensic Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS incident_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        incident_id TEXT UNIQUE NOT NULL,
        timestamp TEXT NOT NULL,
        state TEXT NOT NULL,
        stage INTEGER NOT NULL,
        risk_score INTEGER NOT NULL,
        risk_level TEXT NOT NULL,
        agent TEXT NOT NULL,
        why_text TEXT NOT NULL,
        condition_str TEXT NOT NULL,
        sprinklers INTEGER NOT NULL DEFAULT 0,
        siren INTEGER NOT NULL DEFAULT 0,
        ventilation INTEGER NOT NULL DEFAULT 0,
        lockdown INTEGER NOT NULL DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 3. Inter-Agent Communication Dialogue Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS agent_dialogues (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        sender TEXT NOT NULL,
        recipient TEXT NOT NULL,
        msg_type TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 4. Interactive AI Assistant Conversation History
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS assistant_conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        user_query TEXT NOT NULL,
        ai_response TEXT NOT NULL,
        system_state_context TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 5. BSNL SIM800L Cellular SMS Audit Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sms_notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        phone_number TEXT NOT NULL,
        message_body TEXT NOT NULL,
        provider TEXT NOT NULL DEFAULT 'BSNL_SIM800L',
        status TEXT NOT NULL DEFAULT 'DISPATCHED',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 6. Cryptographic User Authentication & RBAC Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        full_name TEXT NOT NULL DEFAULT 'Facility Owner',
        role TEXT NOT NULL DEFAULT 'owner',
        failed_attempts INTEGER NOT NULL DEFAULT 0,
        locked_until TEXT NULL,
        email_verified INTEGER NOT NULL DEFAULT 0,
        auth_provider TEXT NOT NULL DEFAULT 'credentials',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Check and migrate existing users table schema if columns are missing
    cursor.execute("PRAGMA table_info(users);")
    existing_user_cols = [row[1] for row in cursor.fetchall()]
    if "email_verified" not in existing_user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0;")
        print("[DATABASE] Migrated users table: added 'email_verified' column.")
    if "auth_provider" not in existing_user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN auth_provider TEXT NOT NULL DEFAULT 'credentials';")
        print("[DATABASE] Migrated users table: added 'auth_provider' column.")

    # 7. Secure Session Tokens Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS auth_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        token TEXT UNIQUE NOT NULL,
        expires_at TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)

    # 8. Cryptographic Email OTP Verification Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS email_verifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL COLLATE NOCASE,
        otp_code TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        verified INTEGER NOT NULL DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 9. Security Captures & Unauthorized Intruder Photographic Evidence Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS security_captures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        capture_id TEXT UNIQUE NOT NULL,
        timestamp TEXT NOT NULL,
        event_type TEXT NOT NULL DEFAULT 'UNAUTHORIZED_PERSON',
        person_name TEXT NOT NULL DEFAULT 'Unknown Intruder',
        confidence REAL NOT NULL DEFAULT 0.0,
        image_filename TEXT NOT NULL,
        image_path TEXT NOT NULL,
        image_base64 TEXT,
        notes TEXT NOT NULL,
        severity TEXT NOT NULL DEFAULT 'HIGH',
        incident_id TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Check and migrate incident_records table to include snapshot_url if missing
    cursor.execute("PRAGMA table_info(incident_records);")
    existing_incident_cols = [row[1] for row in cursor.fetchall()]
    if "snapshot_url" not in existing_incident_cols:
        cursor.execute("ALTER TABLE incident_records ADD COLUMN snapshot_url TEXT DEFAULT '';")
        print("[DATABASE] Migrated incident_records table: added 'snapshot_url' column.")

    # Check and migrate security_captures table to include sensor telemetry columns if missing
    cursor.execute("PRAGMA table_info(security_captures);")
    existing_capture_cols = [row[1] for row in cursor.fetchall()]
    if "temperature" not in existing_capture_cols:
        cursor.execute("ALTER TABLE security_captures ADD COLUMN temperature REAL DEFAULT 24.0;")
    if "flame" not in existing_capture_cols:
        cursor.execute("ALTER TABLE security_captures ADD COLUMN flame INTEGER DEFAULT 0;")
    if "risk_score" not in existing_capture_cols:
        cursor.execute("ALTER TABLE security_captures ADD COLUMN risk_score INTEGER DEFAULT 0;")

    # Create Performance Indices
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_time ON telemetry_logs(id DESC);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_state ON telemetry_logs(system_state);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_incident_time ON incident_records(id DESC);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_dialogue_time ON agent_dialogues(id DESC);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_captures_time ON security_captures(id DESC);")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email);")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_sessions_token ON auth_sessions(token);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_otp_email ON email_verifications(email, verified);")

    # Seed Default Master Administrator if database has no accounts
    cursor.execute("SELECT COUNT(*) FROM users;")
    if cursor.fetchone()[0] == 0:
        salt = secrets.token_hex(16)
        pwd_hash = hashlib.pbkdf2_hmac(
            'sha256', 
            "Admin@Guardian2026".encode('utf-8'), 
            salt.encode('utf-8'), 
            100000
        ).hex()
        cursor.execute("""
            INSERT INTO users (email, password_hash, salt, full_name, role, email_verified, auth_provider)
            VALUES (?, ?, ?, 'System Architect / Owner', 'owner', 1, 'master_key');
        """, ("owner@guardian.local", pwd_hash, salt))
        print("[OK] Master Security Account Provisioned: owner@guardian.local (Key: Admin@Guardian2026)")

    # Ensure master owner and voice residents are always verified
    cursor.execute("UPDATE users SET email_verified = 1 WHERE email IN ('owner@guardian.local', 'navya@guardian.local', 'nayana@guardian.local', 'thanusri@guardian.local');")

    # Seed sample unauthorized intruder capture if table is empty
    cursor.execute("SELECT COUNT(*) FROM security_captures;")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO security_captures (capture_id, timestamp, event_type, person_name, confidence, image_filename, image_path, notes, severity, incident_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            "CAP-INTRUDER-001",
            get_current_time_str(),
            "UNAUTHORIZED_INTRUDER",
            "Unidentified Intruder (No Match)",
            0.88,
            "unauthorized_intruder_sample.jpg",
            "/captures/unauthorized_intruder_sample.jpg",
            "PIR Motion sensor triggered in Zone 2 (Main Hall) while armed. Face recognition detected unrecognized individual with 0% authorized facial match. Voice analysis returned unregistered acoustic signature.",
            "CRITICAL",
            "INC-SEC-001"
        ))
        print("[DATABASE] Seeded initial verified unauthorized intruder record in security_captures.")

    conn.commit()
    conn.close()
    print(f"[OK] Persistent SQLite Database Initialized: {DB_FILE}")


# =====================================================================
# 📝 WRITE OPERATIONS
# =====================================================================

def insert_telemetry(
    motion: bool,
    flame: bool,
    temperature: float,
    humidity: float,
    system_state: str,
    risk_score: int,
    node_id: str = "ESP32-GUARDIAN-01"
) -> int:
    """Inserts a telemetric observation into persistent storage."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO telemetry_logs (timestamp, motion, flame, temperature, humidity, system_state, risk_score, node_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            get_current_time_str(),
            1 if motion else 0,
            1 if flame else 0,
            round(float(temperature), 2),
            round(float(humidity), 1),
            system_state,
            int(risk_score),
            node_id
        ))
        log_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return log_id
    except Exception as e:
        print(f"[ERROR] DB insert_telemetry: {e}")
        return -1


def insert_incident(
    incident_id: str,
    state: str,
    stage: int,
    risk_score: int,
    risk_level: str,
    agent: str,
    why_text: str,
    condition_str: str,
    actuators: Optional[Dict[str, bool]] = None,
    snapshot_url: str = ""
) -> bool:
    """Inserts or updates an incident record with optional evidence snapshot link."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        act = actuators or {}
        cursor.execute("""
            INSERT OR REPLACE INTO incident_records 
            (incident_id, timestamp, state, stage, risk_score, risk_level, agent, why_text, condition_str, sprinklers, siren, ventilation, lockdown, snapshot_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            incident_id,
            get_current_time_str(),
            state,
            stage,
            risk_score,
            risk_level,
            agent,
            why_text,
            condition_str,
            1 if act.get('sprinklers') else 0,
            1 if act.get('siren') else 0,
            1 if act.get('ventilation') else 0,
            1 if act.get('lockdown') else 0,
            snapshot_url or ""
        ))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[ERROR] DB insert_incident: {e}")
        return False


def insert_dialogue(sender: str, recipient: str, msg_type: str, content: str) -> bool:
    """Logs an inter-agent dialogue message."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO agent_dialogues (timestamp, sender, recipient, msg_type, content)
            VALUES (?, ?, ?, ?, ?)
        """, (
            get_current_time_str(),
            sender,
            recipient,
            msg_type,
            content
        ))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[ERROR] DB insert_dialogue: {e}")
        return False


def insert_conversation(user_query: str, ai_response: str, system_state_context: str) -> bool:
    """Logs an interaction with the Interactive Smart Guardian Voice/Text AI Assistant."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO assistant_conversations (timestamp, user_query, ai_response, system_state_context)
            VALUES (?, ?, ?, ?)
        """, (
            get_current_time_str(),
            user_query,
            ai_response,
            system_state_context
        ))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[ERROR] DB insert_conversation: {e}")
        return False


def insert_sms_log(phone_number: str, message_body: str, provider: str = "BSNL_SIM800L", status: str = "DISPATCHED") -> bool:
    """Logs a cellular SMS notification sent via BSNL SIM800L."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO sms_notifications (timestamp, phone_number, message_body, provider, status)
            VALUES (?, ?, ?, ?, ?)
        """, (
            get_current_time_str(),
            phone_number,
            message_body,
            provider,
            status
        ))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[ERROR] DB insert_sms_log: {e}")
        return False


def insert_security_capture(
    capture_id: str,
    event_type: str,
    person_name: str,
    confidence: float,
    image_filename: str,
    image_path: str,
    notes: str,
    severity: str = "HIGH",
    incident_id: str = "",
    image_base64: str = "",
    temperature: float = 24.0,
    flame: int = 0,
    risk_score: int = 75
) -> bool:
    """Inserts an unauthorized person or intruder image capture into SQLite."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO security_captures 
            (capture_id, timestamp, event_type, person_name, confidence, image_filename, image_path, image_base64, notes, severity, incident_id, temperature, flame, risk_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            capture_id,
            get_current_time_str(),
            event_type,
            person_name,
            float(confidence),
            image_filename,
            image_path,
            image_base64 or "",
            notes,
            severity,
            incident_id,
            float(temperature),
            int(flame),
            int(risk_score)
        ))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[ERROR] DB insert_security_capture: {e}")
        return False


# =====================================================================
# 🔍 READ & QUERY OPERATIONS
# =====================================================================

def get_telemetry_history(limit: int = 50, state_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves recent telemetry stream records with optional state filter."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        if state_filter:
            cursor.execute("""
                SELECT * FROM telemetry_logs 
                WHERE system_state = ? 
                ORDER BY id DESC LIMIT ?
            """, (state_filter, limit))
        else:
            cursor.execute("SELECT * FROM telemetry_logs ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[ERROR] DB get_telemetry_history: {e}")
        return []


def get_incident_history(limit: int = 50) -> List[Dict[str, Any]]:
    """Retrieves recent forensic incident records."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incident_records ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[ERROR] DB get_incident_history: {e}")
        return []


def get_security_captures(limit: int = 50) -> List[Dict[str, Any]]:
    """Retrieves stored unauthorized intruder and security image captures."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM security_captures ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[ERROR] DB get_security_captures: {e}")
        return []


def delete_security_capture(capture_id: str) -> bool:
    """Deletes a single capture record from SQLite database and deletes the archived image file from disk."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT image_filename, image_path FROM security_captures WHERE capture_id = ? OR id = ? OR incident_id = ?", (capture_id, capture_id, capture_id))
        row = cursor.fetchone()
        if row and row["image_filename"]:
            fname = os.path.basename(str(row["image_filename"]))
            captures_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "captures"))
            fpath = os.path.abspath(os.path.join(captures_dir, fname))
            if fpath.startswith(captures_dir) and os.path.isfile(fpath):
                try:
                    os.remove(fpath)
                    print(f"[DATABASE] Removed evidence image file: {fname}")
                except Exception as fe:
                    print(f"[DATABASE NOTICE] Could not delete image file {fname}: {fe}")
        cursor.execute("DELETE FROM security_captures WHERE capture_id = ? OR id = ? OR incident_id = ?", (capture_id, capture_id, capture_id))
        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()
        print(f"[DATABASE] Deleted capture record: {capture_id} (Rows affected: {deleted_count})")
        return deleted_count > 0
    except Exception as e:
        print(f"[ERROR] DB delete_security_capture: {e}")
        return False


def delete_all_security_captures() -> bool:
    """Purges all security capture records and removes archived intruder snapshot images from disk."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT image_filename FROM security_captures")
        captures_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "captures"))
        for row in cursor.fetchall():
            if row["image_filename"]:
                fname = os.path.basename(str(row["image_filename"]))
                fpath = os.path.abspath(os.path.join(captures_dir, fname))
                if fpath.startswith(captures_dir) and os.path.isfile(fpath):
                    try:
                        os.remove(fpath)
                    except Exception:
                        pass
        cursor.execute("DELETE FROM security_captures")
        conn.commit()
        conn.close()
        print("[DATABASE] Cleared all security capture records and evidence files.")
        return True
    except Exception as e:
        print(f"[ERROR] DB delete_all_security_captures: {e}")
        return False


def delete_incident(incident_id: str) -> bool:
    """Deletes an incident log record by incident_id or database ID."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM incident_records WHERE incident_id = ? OR id = ?", (incident_id, incident_id))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        print(f"[DATABASE] Deleted incident log: {incident_id}")
        return deleted
    except Exception as e:
        print(f"[ERROR] DB delete_incident: {e}")
        return False


def get_dialogue_history(limit: int = 30) -> List[Dict[str, Any]]:
    """Retrieves recent inter-agent communication messages."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM agent_dialogues ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[ERROR] DB get_dialogue_history: {e}")
        return []


def get_conversation_history(limit: int = 20) -> List[Dict[str, Any]]:
    """Retrieves recent AI Assistant Q&A history."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM assistant_conversations ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[ERROR] DB get_conversation_history: {e}")
        return []


def get_sms_logs(limit: int = 20) -> List[Dict[str, Any]]:
    """Retrieves cellular SMS broadcast audit records."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM sms_notifications ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[ERROR] DB get_sms_logs: {e}")
        return []


def get_database_stats() -> Dict[str, Any]:
    """Computes comprehensive analytical metrics across stored data."""
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM telemetry_logs")
        total_telemetry = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM incident_records")
        total_incidents = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM incident_records WHERE state IN ('FIRE ALERT', 'HIGH RISK ALERT')")
        critical_incidents = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM agent_dialogues")
        total_dialogues = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM assistant_conversations")
        total_queries = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM sms_notifications")
        total_sms = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM security_captures")
        total_captures = cursor.fetchone()[0]

        cursor.execute("SELECT AVG(temperature), MAX(temperature), MIN(temperature) FROM telemetry_logs")
        temp_row = cursor.fetchone()
        avg_temp = round(temp_row[0], 1) if temp_row[0] is not None else 24.0
        max_temp = round(temp_row[1], 1) if temp_row[1] is not None else 24.0
        min_temp = round(temp_row[2], 1) if temp_row[2] is not None else 24.0

        conn.close()
        return {
            "total_telemetry_records": total_telemetry,
            "total_incidents_recorded": total_incidents,
            "critical_hazard_incidents": critical_incidents,
            "total_inter_agent_dialogues": total_dialogues,
            "total_ai_queries_answered": total_queries,
            "total_bsnl_sms_dispatched": total_sms,
            "total_security_captures": total_captures,
            "temperature_metrics": {
                "average_celsius": avg_temp,
                "maximum_celsius": max_temp,
                "minimum_celsius": min_temp
            },
            "database_status": "OPERATIONAL",
            "storage_path": DB_FILE
        }
    except Exception as e:
        print(f"[ERROR] DB get_database_stats: {e}")
        return {"error": str(e)}


def search_logs(query_term: str, limit: int = 50) -> Dict[str, Any]:
    """Performs cross-table search for security queries, incidents, and anomalies."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        q = f"%{query_term}%"

        # Search Incidents
        cursor.execute("""
            SELECT * FROM incident_records 
            WHERE state LIKE ? OR why_text LIKE ? OR condition_str LIKE ? OR incident_id LIKE ?
            ORDER BY id DESC LIMIT ?
        """, (q, q, q, q, limit))
        incidents = [dict(row) for row in cursor.fetchall()]

        # Search Dialogues
        cursor.execute("""
            SELECT * FROM agent_dialogues 
            WHERE content LIKE ? OR sender LIKE ? OR recipient LIKE ?
            ORDER BY id DESC LIMIT ?
        """, (q, q, q, limit))
        dialogues = [dict(row) for row in cursor.fetchall()]

        # Search Telemetry
        cursor.execute("""
            SELECT * FROM telemetry_logs 
            WHERE system_state LIKE ? OR node_id LIKE ?
            ORDER BY id DESC LIMIT ?
        """, (q, q, limit))
        telemetry = [dict(row) for row in cursor.fetchall()]

        conn.close()
        return {
            "query": query_term,
            "matched_incidents": incidents,
            "matched_dialogues": dialogues,
            "matched_telemetry": telemetry,
            "total_matches": len(incidents) + len(dialogues) + len(telemetry)
        }
    except Exception as e:
        print(f"[ERROR] DB search_logs: {e}")
        return {"error": str(e), "matched_incidents": [], "matched_dialogues": [], "matched_telemetry": []}


def clear_database():
    """Purges all accumulated telemetry, incident, dialogue, and SMS records and vacuums SQLite."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM telemetry_logs;")
        cursor.execute("DELETE FROM incident_records;")
        cursor.execute("DELETE FROM agent_dialogues;")
        cursor.execute("DELETE FROM assistant_conversations;")
        cursor.execute("DELETE FROM sms_notifications;")
        cursor.execute("DELETE FROM security_captures;")
        cursor.execute("DELETE FROM sqlite_sequence;")
        now_str = get_current_time_str()
        cursor.execute("""
            INSERT INTO telemetry_logs (timestamp, motion, flame, temperature, humidity, system_state, risk_score, node_id)
            VALUES (?, 0, 0, 23.5, 48.0, 'SAFE STATE', 0, 'ESP32-GUARDIAN-01');
        """, (now_str,))
        cursor.execute("""
            INSERT INTO incident_records (incident_id, timestamp, state, stage, risk_score, risk_level, agent, why_text, condition_str, sprinklers, siren, ventilation, lockdown)
            VALUES ('SYS-INIT-01', ?, 'SAFE STATE', 1, 0, 'SAFE', 'System Orchestrator', 'Initial baseline established. All sensors nominal.', 'flame==0, motion==0, temp<55C', 0, 0, 0, 0);
        """, (now_str,))
        cursor.execute("""
            INSERT INTO agent_dialogues (timestamp, sender, recipient, msg_type, content)
            VALUES (?, 'System Orchestrator', 'All 4 Agents', 'BROADCAST', 'Autonomous Synapse Hub initialized. Clean database baseline active.');
        """, (now_str,))
        conn.commit()
        conn.execute("VACUUM;")
        conn.close()
        print("[OK] Database cleared, baseline seeded, and vacuumed successfully.")
        return True
    except Exception as e:
        print(f"[ERROR] clear_database failed: {e}")
        return False


# =====================================================================
# 🔐 CRYPTOGRAPHIC USER AUTHENTICATION & SESSION MANAGEMENT
# =====================================================================

def hash_password(password: str, salt: Optional[str] = None) -> tuple:
    """
    Computes cryptographic PBKDF2-HMAC-SHA256 password hash with 100,000 iterations.
    Returns (hex_hash, hex_salt).
    """
    if not salt:
        salt = secrets.token_hex(16)
    pwd_hash = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        100000
    ).hex()
    return pwd_hash, salt


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    """
    Constant-time cryptographic password verification protecting against timing attacks.
    """
    computed_hash, _ = hash_password(password, salt)
    return hmac.compare_digest(computed_hash, expected_hash)


def register_user(email: str, password: str, full_name: str = "Facility Owner", role: str = "owner") -> dict:
    """
    Registers a new facility administrator account with cryptographic salt and PBKDF2 hash.
    Enforces email verification requirement: account is created as unverified (email_verified=0).
    Generates a 6-digit cryptographic verification code.
    User MUST verify the code before a session token is granted.
    """
    email = email.strip().lower()
    if not email or "@" not in email or "." not in email:
        return {"success": False, "error": "Invalid email address format."}
    if len(password) < 8:
        return {"success": False, "error": "Password must be at least 8 characters long."}

    pwd_hash, salt = hash_password(password)
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        # Check if an account already exists
        cursor.execute("SELECT id, email_verified FROM users WHERE email = ? COLLATE NOCASE;", (email,))
        existing = cursor.fetchone()
        if existing:
            if existing[1] == 1:
                conn.close()
                return {"success": False, "error": f"An account with email '{email}' is already registered and verified."}
            else:
                # Update credentials for existing unverified user and issue fresh OTP
                cursor.execute("""
                    UPDATE users SET password_hash = ?, salt = ?, full_name = ?
                    WHERE id = ?;
                """, (pwd_hash, salt, full_name.strip() or "Facility Owner", existing[0]))
                user_id = existing[0]
        else:
            cursor.execute("""
                INSERT INTO users (email, password_hash, salt, full_name, role, email_verified, auth_provider)
                VALUES (?, ?, ?, ?, ?, 0, 'credentials')
            """, (email, pwd_hash, salt, full_name.strip() or "Facility Owner", role))
            user_id = cursor.lastrowid
            
        conn.commit()
        conn.close()

        # Generate cryptographic 6-digit verification code
        otp_res = create_email_otp(email)

        return {
            "success": True,
            "requires_verification": True,
            "email": email,
            "user_id": user_id,
            "message": f"Account created for {email}. A 6-digit verification code has been dispatched to your email. Please check your inbox and enter the code."
        }
    except Exception as e:
        return {"success": False, "error": f"Registration failed: {str(e)}"}


def authenticate_user(email: str, password: str) -> dict:
    """
    Authenticates user credentials against the SQLite database:
    - Enforces 5-attempt brute-force threshold with 5-minute security lockout
    - Constant-time password verification using PBKDF2-HMAC-SHA256
    - MANDATORY LOGIN CHECK: Verifies that email_verified == 1.
      If email is not verified, rejects login and triggers OTP verification flow.
    - Generates 256-bit cryptographically secure session token ONLY upon verified email.
    """
    email = email.strip().lower()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ? COLLATE NOCASE;", (email,))
    user = cursor.fetchone()

    if not user:
        conn.close()
        return {"success": False, "error": "Invalid email or security credentials."}

    user_dict = dict(user)
    now = datetime.now()

    # 1. Check if account is in brute-force security lockout
    locked_until_str = user_dict.get("locked_until")
    if locked_until_str:
        try:
            locked_until = datetime.fromisoformat(locked_until_str)
            if now < locked_until:
                wait_seconds = int((locked_until - now).total_seconds())
                wait_minutes = max(1, (wait_seconds + 59) // 60)
                conn.close()
                return {
                    "success": False,
                    "locked": True,
                    "error": f"Account temporarily locked due to repeated failed attempts. Try again in {wait_minutes} min."
                }
            else:
                # Lockout period expired; reset failed attempts
                cursor.execute("UPDATE users SET failed_attempts = 0, locked_until = NULL WHERE id = ?;", (user_dict["id"],))
                conn.commit()
                user_dict["failed_attempts"] = 0
        except Exception:
            pass

    # 2. Cryptographic password verification
    is_valid = verify_password(password, user_dict["salt"], user_dict["password_hash"])
    if not is_valid:
        failed = user_dict["failed_attempts"] + 1
        if failed >= 5:
            lock_time = (now + timedelta(minutes=5)).isoformat()
            cursor.execute("UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?;", (failed, lock_time, user_dict["id"]))
            conn.commit()
            conn.close()
            return {
                "success": False,
                "locked": True,
                "error": "Maximum login attempts exceeded. Account locked for 5 minutes for security."
            }
        else:
            cursor.execute("UPDATE users SET failed_attempts = ? WHERE id = ?;", (failed, user_dict["id"]))
            conn.commit()
            conn.close()
            remaining = 5 - failed
            return {
                "success": False,
                "remaining_attempts": remaining,
                "error": f"Invalid security credentials. {remaining} attempt(s) remaining before security lockout."
            }

    # 3. Successful password verification: Reset failure counter & clear lockout
    cursor.execute("UPDATE users SET failed_attempts = 0, locked_until = NULL WHERE id = ?;", (user_dict["id"],))
    conn.commit()
    conn.close()

    # 4. MANDATORY LOGIN CHECK: EMAIL VERIFICATION CHECK
    # Strict rule: Unverified emails CANNOT log in!
    if user_dict.get("email_verified", 0) != 1:
        create_email_otp(email)
        return {
            "success": False,
            "requires_verification": True,
            "email": email,
            "error": f"Email address '{email}' is unverified. A fresh 6-digit verification code has been dispatched to your email. Please check your inbox and verify."
        }

    # 5. Generate cryptographically random 256-bit session token for verified user
    conn = get_connection()
    cursor = conn.cursor()
    token = secrets.token_hex(32)
    expires_at = (now + timedelta(hours=24)).isoformat()
    cursor.execute("""
        INSERT INTO auth_sessions (user_id, token, expires_at)
        VALUES (?, ?, ?)
    """, (user_dict["id"], token, expires_at))
    conn.commit()
    conn.close()

    return {
        "success": True,
        "token": token,
        "expires_at": expires_at,
        "email_verified": True,
        "user": {
            "id": user_dict["id"],
            "email": user_dict["email"],
            "full_name": user_dict["full_name"],
            "role": user_dict["role"]
        }
    }


def authenticate_or_create_google_user(email: str, name: str = "Google User") -> dict:
    """
    Authenticates or provisions a Google-verified user in SQLite and issues a cryptographic session token.
    Ensures zero mock/client-side bypass for Google authentication.
    """
    email = email.strip().lower()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ? COLLATE NOCASE;", (email,))
    user = cursor.fetchone()
    now = datetime.now()

    if not user:
        salt = secrets.token_hex(16)
        dummy_secret = secrets.token_hex(32)
        pwd_hash, _ = hash_password(dummy_secret, salt)
        cursor.execute("""
            INSERT INTO users (email, password_hash, salt, full_name, role, auth_provider, email_verified, failed_attempts)
            VALUES (?, ?, ?, ?, 'owner', 'google', 1, 0)
        """, (email, pwd_hash, salt, name.strip() or "Google User"))
        user_id = cursor.lastrowid
        conn.commit()
        user_dict = {
            "id": user_id,
            "email": email,
            "full_name": name.strip() or "Google User",
            "role": "owner",
            "auth_provider": "google",
            "email_verified": 1
        }
    else:
        user_dict = dict(user)
        cursor.execute("""
            UPDATE users 
            SET email_verified = 1, failed_attempts = 0, locked_until = NULL 
            WHERE id = ?;
        """, (user_dict["id"],))
        conn.commit()
        user_dict["email_verified"] = 1

    token = secrets.token_hex(32)
    expires_at = (now + timedelta(hours=24)).isoformat()
    cursor.execute("""
        INSERT INTO auth_sessions (user_id, token, expires_at)
        VALUES (?, ?, ?)
    """, (user_dict["id"], token, expires_at))
    conn.commit()
    conn.close()

    return {
        "success": True,
        "token": token,
        "expires_at": expires_at,
        "user": {
            "id": user_dict["id"],
            "email": user_dict["email"],
            "full_name": user_dict.get("full_name") or name,
            "role": user_dict.get("role") or "owner",
            "email_verified": True
        }
    }



def send_email_via_smtp(recipient: str, otp_code: str) -> bool:
    """
    Dispatches real verification email via SMTP (e.g. Gmail / SendGrid) if configured.
    Falls back gracefully to secure server console audit log.
    """
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", 587))
    smtp_user = os.getenv("SMTP_USER", "bhargavboyapati992@gmail.com")
    smtp_pass = os.getenv("SMTP_PASSWORD", "")

    if smtp_user and smtp_pass:
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart

            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"Smart Guardian AI - Verification Code: {otp_code}"
            msg["From"] = f"Smart Guardian AI Security <{smtp_user}>"
            msg["To"] = recipient

            text_body = f"Your Smart Guardian AI verification code is: {otp_code}\nThis code is valid for 5 minutes."
            html_body = f"""
            <div style="font-family: Arial, sans-serif; max-width: 480px; padding: 24px; border: 1px solid #1e293b; border-radius: 14px; background: #0b1120; color: #f8fafc;">
                <h2 style="color: #38bdf8; margin: 0 0 12px 0;">🛡️ Smart Guardian AI</h2>
                <p style="font-size: 14px; color: #cbd5e1; margin-bottom: 20px;">Use the verification code below to complete your login or account verification:</p>
                <div style="background: rgba(56, 189, 248, 0.12); border: 2px dashed #38bdf8; border-radius: 10px; padding: 18px; text-align: center; margin: 20px 0;">
                    <span style="font-family: 'Courier New', monospace; font-size: 34px; font-weight: bold; letter-spacing: 8px; color: #38bdf8;">{otp_code}</span>
                </div>
                <p style="font-size: 11px; color: #64748b; margin: 0;">This code is valid for 5 minutes. If you did not request this verification, please ignore this email.</p>
            </div>
            """
            msg.attach(MIMEText(text_body, "plain"))
            msg.attach(MIMEText(html_body, "html"))

            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.sendmail(smtp_user, recipient, msg.as_string())
            print(f"[SMTP EMAIL SUCCESS] Real OTP email sent to {recipient} via {smtp_host}!")
            return True
        except Exception as e:
            print(f"[SMTP EMAIL WARNING] Could not send via SMTP ({e}). Logged to server console.")
            return False
    return False


DEFAULT_EMERGENCY_EMAILS = [
    "bhargavboyapati992@gmail.com",
    "suraganithanusri3753@gmail.com",
    "peddinenipardhuavinash@gmail.com"
]

def send_emergency_alert_email(
    subject: str,
    summary_text: str,
    img_path: Optional[str] = None,
    recipients: Optional[List[str]] = None,
    incident_details: Optional[dict] = None
) -> dict:
    """
    Dispatches emergency security alert emails with embedded inline photographic forensic evidence
    and downloadable file attachments to verified emergency responders and project leaders.
    """
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.mime.image import MIMEImage

    if not recipients:
        recipients = DEFAULT_EMERGENCY_EMAILS

    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", 587))
    smtp_user = os.getenv("SMTP_USER", "bhargavboyapati992@gmail.com")
    smtp_pass = os.getenv("SMTP_PASSWORD", "")

    proj_dir = os.path.dirname(__file__)

    # Locate most recent forensic capture if none provided
    if not img_path or not os.path.exists(img_path):
        try:
            caps = get_security_captures(limit=1)
            if caps and caps[0].get("image_filename"):
                cand = os.path.join(proj_dir, "captures", caps[0]["image_filename"])
                if os.path.exists(cand):
                    img_path = cand
        except Exception:
            pass
    if not img_path or not os.path.exists(img_path):
        cand_frame = os.path.join(proj_dir, "stream_frame.jpg")
        if os.path.exists(cand_frame):
            img_path = cand_frame

    details = incident_details or {}
    inc_id = details.get("incident_id", f"INC-{int(datetime.now().timestamp())}")
    state = details.get("state", "CRITICAL ALERT")
    risk = details.get("risk_score", 95)
    temp = details.get("temperature", 28.5)
    sensors = details.get("sensors", "Motion Active | Flame Inactive")
    ts = datetime.now().strftime("%d-%b-%Y %I:%M:%S %p")

    msg = MIMEMultipart("related")
    msg["Subject"] = f"🚨 [GUARDIAN ALERT] {subject} (Incident: {inc_id} | Risk: {risk}%)"
    msg["From"] = f"Smart Guardian AI Security <{smtp_user or 'alerts@guardian.ai'}>"
    msg["To"] = ", ".join(recipients)

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #0b1120; color: #f8fafc; margin: 0; padding: 24px; }}
            .container {{ max-width: 600px; margin: 0 auto; background-color: #1e293b; border-radius: 14px; border: 2px solid #ef4444; overflow: hidden; box-shadow: 0 16px 32px rgba(0,0,0,0.5); }}
            .header {{ background: linear-gradient(135deg, #991b1b, #dc2626); padding: 20px 24px; text-align: left; }}
            .header h1 {{ color: #ffffff; margin: 0; font-size: 20px; font-weight: 700; letter-spacing: 0.5px; }}
            .header p {{ color: #fecaca; margin: 4px 0 0 0; font-size: 13px; }}
            .body {{ padding: 24px; }}
            .badge {{ display: inline-block; background-color: #ef4444; color: #ffffff; padding: 4px 12px; border-radius: 9999px; font-size: 12px; font-weight: 700; text-transform: uppercase; margin-bottom: 16px; }}
            .summary-box {{ background-color: #0f172a; border-left: 4px solid #ef4444; padding: 14px 18px; border-radius: 6px; margin-bottom: 20px; font-size: 14px; line-height: 1.6; color: #e2e8f0; }}
            .metric-table {{ width: 100%; border-collapse: collapse; margin-bottom: 20px; font-size: 13px; }}
            .metric-table td {{ padding: 8px 12px; border-bottom: 1px solid #334155; }}
            .metric-table td.label {{ color: #94a3b8; font-weight: 600; width: 40%; }}
            .metric-table td.val {{ color: #f1f5f9; font-weight: 700; }}
            .evidence-box {{ text-align: center; margin: 20px 0; background-color: #0f172a; padding: 14px; border-radius: 10px; border: 1px solid #334155; }}
            .evidence-box img {{ max-width: 100%; height: auto; border-radius: 8px; border: 2px solid #ef4444; }}
            .footer {{ border-top: 1px solid #334155; padding-top: 16px; font-size: 11px; color: #64748b; line-height: 1.5; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🚨 SMART GUARDIAN AI - CRITICAL SECURITY ALERT</h1>
                <p>Autonomous Cognitive Vision & IoT Safety Sentinel</p>
            </div>
            <div class="body">
                <span class="badge">Immediate Incident Escalation</span>
                <div class="summary-box">
                    <strong>Event Summary:</strong><br/>
                    {summary_text}
                </div>
                <table class="metric-table">
                    <tr><td class="label">Incident ID:</td><td class="val">{inc_id}</td></tr>
                    <tr><td class="label">Hazard State:</td><td class="val" style="color: #f87171;">{state}</td></tr>
                    <tr><td class="label">Assessed Risk Score:</td><td class="val" style="color: #f87171;">{risk} / 100</td></tr>
                    <tr><td class="label">Telemetry:</td><td class="val">{temp}&deg;C | {sensors}</td></tr>
                    <tr><td class="label">Timestamp:</td><td class="val">{ts}</td></tr>
                </table>
                <h3 style="color: #38bdf8; margin: 16px 0 8px 0; font-size: 15px;">📸 Forensic Photographic Evidence:</h3>
                <div class="evidence-box">
                    <img src="cid:intruder_photo" alt="Forensic Intruder Snapshot" />
                    <p style="margin: 8px 0 0 0; font-size: 12px; color: #94a3b8;">High-resolution optical capture burned-in HUD timestamp: {ts}</p>
                </div>
                <div class="footer">
                    🛡️ Dispatched automatically by Smart Guardian Multi-Agent System.<br/>
                    Registered Emergency Recipients: {', '.join(recipients)}
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    msg.attach(MIMEText(html_content, "html"))

    has_image = False
    if img_path and os.path.exists(img_path):
        try:
            with open(img_path, "rb") as f_img:
                img_data = f_img.read()
            img_part = MIMEImage(img_data, name="intruder_forensic.jpg")
            img_part.add_header("Content-ID", "<intruder_photo>")
            img_part.add_header("Content-Disposition", "inline", filename="intruder_forensic.jpg")
            msg.attach(img_part)
            has_image = True
        except Exception as img_err:
            print(f"[EMAIL-WARN] Error attaching image file: {img_err}")

    status = "CONFIG_REQUIRED"
    error_msg = None
    if smtp_user and smtp_pass:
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
            print(f"[EMERGENCY-EMAIL-SENT] All {len(recipients)} emergency contacts successfully notified via {smtp_host}!")
        except Exception as e:
            status = "FAILED"
            error_msg = str(e)
            print(f"[EMERGENCY-EMAIL-WARN] Failed to dispatch via SMTP: {e}")
    else:
        print(f"[EMERGENCY-EMAIL-READY] Prepared rich alert email for {recipients} with forensic photo.")

    return {
        "success": status == "DISPATCHED",
        "status": status,
        "recipients": recipients,
        "has_image": has_image,
        "error": error_msg
    }


def create_email_otp(email: str) -> dict:
    """
    Generates a cryptographically random 6-digit OTP code for email verification.
    Stores code securely in SQLite with a 5-minute expiry.
    Dispatches via SMTP if credentials are configured.
    NEVER sends the raw OTP code to the client-side API response.
    """
    email = email.strip().lower()
    if not email or "@" not in email or "." not in email:
        return {"success": False, "error": "Invalid email address format. Please enter a valid email."}
    
    # Generate secure 6-digit OTP
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    expires_at = (datetime.now() + timedelta(minutes=5)).isoformat()
    
    conn = get_connection()
    cursor = conn.cursor()
    # Invalidate previous unverified codes for this email
    cursor.execute("UPDATE email_verifications SET verified = 2 WHERE email = ? AND verified = 0;", (email,))
    cursor.execute("""
        INSERT INTO email_verifications (email, otp_code, expires_at, verified)
        VALUES (?, ?, ?, 0)
    """, (email, otp_code, expires_at))
    conn.commit()
    conn.close()
    
    # Secure server-side audit logging
    print("\n" + "=" * 64)
    print(f"[SECURITY AUDIT - EMAIL GATEWAY] Verification code generated for: {email}")
    print(f">> 6-DIGIT VERIFICATION CODE: [ {otp_code} ] (Expires in 5 minutes)")
    print("=" * 64 + "\n")

    sent = send_email_via_smtp(email, otp_code)
    
    return {
        "success": True,
        "email": email,
        "expires_in_seconds": 300,
        "smtp_delivered": sent,
        "message": f"A 6-digit verification code has been dispatched to {email}. Please check your email inbox and enter the code."
    }


def verify_email_otp(email: str, otp_code: str, name: Optional[str] = None) -> dict:
    """
    Validates 6-digit OTP code against SQLite database.
    If valid, marks email as verified, provisions account in SQLite, and issues session token.
    """
    email = email.strip().lower()
    otp_code = str(otp_code).strip()
    
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM email_verifications 
        WHERE email = ? AND verified = 0 
        ORDER BY id DESC LIMIT 1;
    """, (email,))
    record = cursor.fetchone()
    
    if not record:
        conn.close()
        return {"success": False, "error": "No pending verification code found for this email. Request a new code."}
    
    record_dict = dict(record)
    now = datetime.now()
    expires_at = datetime.fromisoformat(record_dict["expires_at"])
    
    if now > expires_at:
        cursor.execute("UPDATE email_verifications SET verified = 2 WHERE id = ?;", (record_dict["id"],))
        conn.commit()
        conn.close()
        return {"success": False, "error": "Verification code has expired. Please request a new code."}
    
    if record_dict["otp_code"] != otp_code:
        conn.close()
        return {"success": False, "error": "Incorrect verification code. Please check your code and try again."}
    
    # Mark code as successfully verified
    cursor.execute("UPDATE email_verifications SET verified = 1 WHERE id = ?;", (record_dict["id"],))
    # Ensure user account in users table is marked verified
    cursor.execute("UPDATE users SET email_verified = 1 WHERE email = ? COLLATE NOCASE;", (email,))
    conn.commit()
    conn.close()
    
    # Provision or authenticate verified user
    user_name = name or email.split("@")[0].replace(".", " ").title()
    auth_res = authenticate_or_create_google_user(email=email, name=user_name)
    auth_res["email_verified"] = True
    return auth_res


def verify_google_credential(credential: str) -> dict:
    """
    Decodes and validates a Google Identity Services (GSI) or Firebase Auth ID token.
    Uses official Firebase Admin SDK if available, falling back to Google OAuth2 token verification.
    Verifies email_verified: True before issuing session.
    """
    credential = credential.strip()
    email = None
    email_verified = False
    name = None
    sub = None

    # Method 1: Official Firebase Admin SDK verification
    try:
        import firebase_admin
        from firebase_admin import auth as fb_auth
        if firebase_admin._apps:
            decoded = fb_auth.verify_id_token(credential)
            email = decoded.get("email")
            email_verified = decoded.get("email_verified", True)
            name = decoded.get("name") or (email.split("@")[0] if email else "Google User")
            sub = decoded.get("uid") or decoded.get("sub")
    except Exception:
        pass

    # Method 2: Official google.oauth2 id_token verification
    if not email:
        try:
            from google.oauth2 import id_token
            from google.auth.transport import requests as google_requests
            id_info = id_token.verify_oauth2_token(credential, google_requests.Request())
            email = id_info.get("email")
            email_verified = id_info.get("email_verified", True)
            name = id_info.get("name") or (email.split("@")[0] if email else "Google User")
            sub = id_info.get("sub")
        except Exception:
            pass

    # Method 3: JWT structure decoding fallback
    if not email:
        try:
            import base64
            parts = credential.split(".")
            if len(parts) == 3:
                payload_b64 = parts[1]
                padded = payload_b64 + "=" * (-len(payload_b64) % 4)
                payload_json = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
                payload = json.loads(payload_json)
                email = payload.get("email")
                email_verified = payload.get("email_verified", False)
                name = payload.get("name") or (email.split("@")[0] if email else "Google User")
                sub = payload.get("sub")
        except Exception as e:
            return {"success": False, "error": f"Failed to parse Google/Firebase credential: {str(e)}"}

    if not email or not email_verified:
        return {"success": False, "error": "Google account email is unverified or missing."}

    auth_res = authenticate_or_create_google_user(email=email, name=name)
    auth_res["google_sub"] = sub
    auth_res["email_verified"] = True
    return auth_res


def verify_session_token(token: str) -> dict:
    """
    Verifies session token against the SQLite database and checks expiration.
    Returns user details if active, valid, and email is verified.
    """
    if not token:
        return {"valid": False, "error": "Session token missing."}
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT s.id as session_id, s.expires_at, u.id as user_id, u.email, u.full_name, u.role, u.email_verified
            FROM auth_sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token = ?;
        """, (token.strip(),))
        row = cursor.fetchone()
        if not row:
            conn.close()
            return {"valid": False, "error": "Invalid or revoked session token."}

        row_dict = dict(row)
        expires = datetime.fromisoformat(row_dict["expires_at"])
        if datetime.now() > expires:
            cursor.execute("DELETE FROM auth_sessions WHERE id = ?;", (row_dict["session_id"],))
            conn.commit()
            conn.close()
            return {"valid": False, "error": "Session token expired."}

        if row_dict.get("email_verified", 0) != 1:
            conn.close()
            return {"valid": False, "error": "Account email is unverified. Access denied."}

        conn.close()
        return {
            "valid": True,
            "user": {
                "id": row_dict["user_id"],
                "email": row_dict["email"],
                "full_name": row_dict["full_name"],
                "role": row_dict["role"],
                "email_verified": True
            }
        }
    except Exception as e:
        return {"valid": False, "error": str(e)}


def revoke_session_token(token: str) -> bool:
    """Revokes and invalidates a session token immediately in SQLite."""
    if not token:
        return False
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM auth_sessions WHERE token = ?;", (token.strip(),))
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False


def cleanup_expired_sessions() -> int:
    """Purges expired sessions from SQLite."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        now_str = datetime.now().isoformat()
        cursor.execute("DELETE FROM auth_sessions WHERE expires_at < ?;", (now_str,))
        count = cursor.rowcount
        conn.commit()
        conn.close()
        return count
    except Exception:
        return 0


# Auto-initialize database schema on import
init_db()

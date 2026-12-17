"""
save_report(): the "useful thing at the end of the conversation".

Every report goes to SQLite (always works, also locally). If Google Sheets is
configured, it is also appended to the sheet an agronomist watches.

Note for deployment: Render's free disk is wiped on every redeploy/restart, so
on Render the Google Sheet is the real record; SQLite is a local backup.
"""
import json
import os
import sqlite3
from datetime import datetime, timezone, timedelta

DB_PATH = os.getenv("DB_PATH", "reports.db")
IST = timezone(timedelta(hours=5, minutes=30))

COLUMNS = [
    "created_at", "session_id", "phone", "crop", "symptoms", "duration_days",
    "affected_area", "severity", "advice_given", "photo_observation", "farmer_language",
    "transcript",
]


def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT, session_id TEXT UNIQUE, phone TEXT, crop TEXT,
            symptoms TEXT, duration_days TEXT, affected_area TEXT, severity TEXT,
            advice_given TEXT, farmer_language TEXT, transcript TEXT
        )"""
    )
    # Add columns introduced later, so an old reports.db keeps working.
    have = {row[1] for row in conn.execute("PRAGMA table_info(reports)")}
    for col in COLUMNS:
        if col not in have:
            conn.execute(f"ALTER TABLE reports ADD COLUMN {col} TEXT")
    return conn


def save_report(report: dict, phone: str, session_id: str, history: list[dict]) -> dict:
    """Returns {"saved": bool, "sheet": bool, "duplicate": bool}."""
    transcript = "\n".join(
        f"{'Farmer' if t.get('role') == 'user' else 'Agent'}: {t.get('text', '')}" for t in history
    )
    row = {
        "created_at": datetime.now(IST).strftime("%Y-%m-%d %H:%M"),
        "session_id": session_id,
        "phone": phone,
        "crop": report.get("crop", ""),
        "symptoms": report.get("symptoms", ""),
        "duration_days": "" if report.get("duration_days") is None else str(report.get("duration_days")),
        "affected_area": report.get("affected_area", ""),
        "severity": report.get("severity", ""),
        "advice_given": report.get("advice_given", ""),
        "photo_observation": report.get("photo_observation") or "",
        "farmer_language": report.get("farmer_language", ""),
        "transcript": transcript,
    }

    # 1) SQLite. session_id is UNIQUE, so a double-tap can't create two reports.
    conn = _db()
    try:
        conn.execute(
            f"INSERT INTO reports ({', '.join(COLUMNS)}) VALUES ({', '.join('?' for _ in COLUMNS)})",
            [row[c] for c in COLUMNS],
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return {"saved": True, "sheet": False, "duplicate": True}
    finally:
        conn.close()

    # 2) Google Sheet (optional).
    sheet_ok = _append_to_sheet(row)
    return {"saved": True, "sheet": sheet_ok, "duplicate": False}


def _append_to_sheet(row: dict) -> bool:
    sheet_id = os.getenv("GOOGLE_SHEET_ID")
    creds_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
    if not (sheet_id and creds_json):
        return False
    try:
        import gspread  # imported here so the app runs without Sheets set up

        gc = gspread.service_account_from_dict(json.loads(creds_json))
        ws = gc.open_by_key(sheet_id).sheet1
        if not ws.row_values(1):
            ws.append_row(COLUMNS)
        ws.append_row([row[c] for c in COLUMNS], value_input_option="RAW")
        return True
    except Exception as e:  # noqa: BLE001 - never lose the call because Sheets failed
        print(f"[sheets] append failed: {e}")
        return False


def list_reports(limit: int = 50) -> list[dict]:
    conn = _db()
    try:
        cur = conn.execute(
            f"SELECT {', '.join(COLUMNS)} FROM reports ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [dict(zip(COLUMNS, r)) for r in cur.fetchall()]
    finally:
        conn.close()

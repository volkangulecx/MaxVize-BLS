"""
SQLite veritabanı — profiller ve global ayarlar.
Railway'de kalıcı disk (volume) DB_PATH dizinine bağlanmalı, yoksa
her deploy'da veriler sıfırlanır.
"""
import os
import json
import uuid
import sqlite3
import threading
from contextlib import contextmanager

from config import settings

_lock = threading.Lock()


def _ensure_dir():
    d = os.path.dirname(settings.DB_PATH)
    if d:
        os.makedirs(d, exist_ok=True)


@contextmanager
def _conn():
    _ensure_dir()
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    """Tabloları oluştur."""
    with _conn() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                id TEXT PRIMARY KEY,
                name TEXT,
                active INTEGER DEFAULT 1,
                data TEXT,            -- profil alanları JSON
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
    # Varsayılan ayarları yaz (yoksa)
    defaults = {
        "check_interval_seconds": str(settings.CHECK_INTERVAL_SECONDS),
        "target_city": "Istanbul",
        "auto_book": "true",
        "max_retries": str(settings.MAX_RETRIES),
        "notification_sound": "false",
    }
    for k, v in defaults.items():
        if get_setting(k) is None:
            set_setting(k, v)


# ---------------- Profiller ----------------

def _row_to_profile(row):
    data = json.loads(row["data"] or "{}")
    data["id"] = row["id"]
    data["name"] = row["name"]
    data["active"] = bool(row["active"])
    return data


def get_all_profiles():
    with _conn() as c:
        rows = c.execute("SELECT * FROM profiles ORDER BY created_at").fetchall()
        return [_row_to_profile(r) for r in rows]


def get_active_profiles():
    return [p for p in get_all_profiles() if p.get("active", True)]


def get_profile(profile_id):
    with _conn() as c:
        row = c.execute("SELECT * FROM profiles WHERE id=?", (profile_id,)).fetchone()
        return _row_to_profile(row) if row else None


def add_profile(profile_data):
    pid = str(uuid.uuid4())[:8]
    name = profile_data.get("name") or profile_data.get("first_name", "İsimsiz")
    payload = {k: v for k, v in profile_data.items() if k not in ("id", "name", "active")}
    with _lock, _conn() as c:
        c.execute(
            "INSERT INTO profiles (id, name, active, data) VALUES (?,?,1,?)",
            (pid, name, json.dumps(payload, ensure_ascii=False)),
        )
    return get_profile(pid)


def update_profile(profile_id, profile_data):
    name = profile_data.get("name") or profile_data.get("first_name", "İsimsiz")
    active = 1 if profile_data.get("active", True) else 0
    payload = {k: v for k, v in profile_data.items() if k not in ("id", "name", "active")}
    with _lock, _conn() as c:
        cur = c.execute(
            "UPDATE profiles SET name=?, active=?, data=? WHERE id=?",
            (name, active, json.dumps(payload, ensure_ascii=False), profile_id),
        )
        return cur.rowcount > 0


def delete_profile(profile_id):
    with _lock, _conn() as c:
        c.execute("DELETE FROM profiles WHERE id=?", (profile_id,))


def toggle_profile(profile_id):
    p = get_profile(profile_id)
    if not p:
        return None
    new_active = not p.get("active", True)
    with _lock, _conn() as c:
        c.execute("UPDATE profiles SET active=? WHERE id=?", (1 if new_active else 0, profile_id))
    return new_active


# ---------------- Ayarlar ----------------

def get_setting(key, default=None):
    with _conn() as c:
        row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key, value):
    with _lock, _conn() as c:
        c.execute(
            "INSERT INTO settings (key, value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )


def get_all_settings():
    with _conn() as c:
        rows = c.execute("SELECT key, value FROM settings").fetchall()
        return {r["key"]: r["value"] for r in rows}


def get_config_dict():
    """Bot'un beklediği config sözlüğünü üret (env + DB birleşimi)."""
    s = get_all_settings()

    def as_bool(v, d=False):
        if v is None:
            return d
        return str(v).strip().lower() in ("1", "true", "yes", "on", "evet")

    return {
        "capsolver_api_key": settings.CAPSOLVER_API_KEY,
        "check_interval_seconds": int(s.get("check_interval_seconds", settings.CHECK_INTERVAL_SECONDS)),
        "target_city": s.get("target_city", "Istanbul"),
        "auto_book": as_bool(s.get("auto_book"), True),
        "max_retries": int(s.get("max_retries", settings.MAX_RETRIES)),
        "notification_sound": False,  # sunucuda ses yok
    }

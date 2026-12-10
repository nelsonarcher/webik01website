import os
import sqlite3
from datetime import datetime, timezone

from flask import current_app, g

TS_FMT = "%Y-%m-%d %H:%M:%S"


def utcnow():
    """Current UTC time; tests can override via app.config['NOW']."""
    try:
        override = current_app.config.get("NOW")
    except RuntimeError:
        override = None
    if override:
        return override
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def ts(dt):
    return dt.strftime(TS_FMT)


def parse_ts(value):
    value = value.replace("T", " ")
    if len(value) == 16:
        value += ":00"
    return datetime.strptime(value, TS_FMT)


def connect(path):
    conn = sqlite3.connect(path, detect_types=0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


MIGRATIONS = [  # (table, column, DDL) for databases created by older versions
    ("users", "email_verified_at", "ALTER TABLE users ADD COLUMN email_verified_at TEXT"),
    ("clinics", "email_verified_at", "ALTER TABLE clinics ADD COLUMN email_verified_at TEXT; "
     "UPDATE clinics SET email_verified_at=created_at"),  # existing clinics count as verified
    ("clinics", "logo_url", "ALTER TABLE clinics ADD COLUMN logo_url TEXT NOT NULL DEFAULT ''"),
    ("doctors", "email_verified_at", "ALTER TABLE doctors ADD COLUMN email_verified_at TEXT"),
    ("clinics", "analytics_addon", "ALTER TABLE clinics ADD COLUMN analytics_addon INTEGER NOT NULL DEFAULT 0"),
    ("clinics", "featured_until", "ALTER TABLE clinics ADD COLUMN featured_until TEXT"),
    ("doctors", "email", "ALTER TABLE doctors ADD COLUMN email TEXT"),
    ("doctors", "password_hash", "ALTER TABLE doctors ADD COLUMN password_hash TEXT"),
    ("appointments", "manage_token", "ALTER TABLE appointments ADD COLUMN manage_token TEXT"),
    ("reviews", "clinic_reply", "ALTER TABLE reviews ADD COLUMN clinic_reply TEXT NOT NULL DEFAULT ''"),
    ("reviews", "report_count", "ALTER TABLE reviews ADD COLUMN report_count INTEGER NOT NULL DEFAULT 0"),
]


def migrate(conn):
    for table, column, ddl in MIGRATIONS:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
        if cols and column not in cols:
            for stmt in ddl.split("; "):
                conn.execute(stmt)


def init_db(conn):
    migrate(conn)
    schema = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema, encoding="utf-8") as fh:
        conn.executescript(fh.read())
    conn.commit()


def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid

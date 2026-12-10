"""WSGI entry point: gunicorn wsgi:app"""
import os
import sqlite3

from cosmediate import create_app
from cosmediate.db import connect
from cosmediate.seed import seed

app = create_app()

if os.environ.get("COSMEDIATE_SEED_DEMO") == "1":  # demo data only when explicitly asked
    _conn = connect(app.config["DATABASE"])
    try:
        seed(_conn)
    except sqlite3.IntegrityError:  # another process seeded concurrently
        pass
    finally:
        _conn.close()

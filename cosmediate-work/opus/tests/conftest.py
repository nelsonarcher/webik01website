import os
import sys
from datetime import datetime

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cosmediate import create_app  # noqa: E402
from cosmediate.db import connect  # noqa: E402
from cosmediate.seed import seed  # noqa: E402


@pytest.fixture
def app(tmp_path):
    db = str(tmp_path / "test.db")
    app = create_app({"DATABASE": db, "TESTING": True, "ADMIN_PASSWORD": "pw",
                      "BASE_URL": "http://test", "CSRF_ENABLED": False,
                      "REQUIRE_EMAIL_VERIFICATION": False,
                      "TRACKING_REQUIRES_CONSENT": False, "REQUIRE_AGE_CONFIRMATION": False, "UPLOAD_FOLDER": str(tmp_path / "uploads")})
    conn = connect(db)
    seed(conn)
    conn.close()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    conn = connect(app.config["DATABASE"])
    yield conn
    conn.close()


@pytest.fixture
def admin(client):
    client.post("/admin/login", data={"password": "pw"})
    return client


def set_now(app, s):
    app.config["NOW"] = datetime.strptime(s, "%Y-%m-%d %H:%M:%S")

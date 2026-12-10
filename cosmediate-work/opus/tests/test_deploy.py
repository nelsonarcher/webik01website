"""Deploy setup: wsgi entry point, gunicorn config, Docker files reference real paths."""
import importlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_wsgi_app_with_env(tmp_path, monkeypatch):
    monkeypatch.setenv("COSMEDIATE_DB", str(tmp_path / "w.db"))
    monkeypatch.setenv("COSMEDIATE_UPLOADS", str(tmp_path / "up"))
    monkeypatch.setenv("COSMEDIATE_SEED_DEMO", "1")
    monkeypatch.setenv("COSMEDIATE_PAYMENT_PROVIDER", "fake")
    sys.path.insert(0, ROOT)
    sys.modules.pop("wsgi", None)
    wsgi = importlib.import_module("wsgi")
    assert wsgi.app.config["DATABASE"] == str(tmp_path / "w.db")
    c = wsgi.app.test_client()
    assert c.get("/healthz").status_code == 200
    assert "Demo Kliniek Amstel" in c.get("/").get_data(as_text=True)


def test_docker_files_reference_existing_paths():
    docker = open(os.path.join(ROOT, "Dockerfile")).read()
    for path in ("requirements.txt", "cosmediate", "wsgi.py", "gunicorn.conf.py"):
        assert path in docker and os.path.exists(os.path.join(ROOT, path))
    assert "gunicorn" in open(os.path.join(ROOT, "requirements.txt")).read()
    assert "/healthz" in docker and "USER app" in docker
    env = open(os.path.join(ROOT, ".env.example")).read()
    for var in ("COSMEDIATE_SECRET", "COSMEDIATE_ADMIN_PASSWORD", "COSMEDIATE_PAYMENT_PROVIDER",
                "COSMEDIATE_SECURE_COOKIES"):
        assert var in env

"""Cross-cutting: CSRF protection on all POST forms."""
import re


def test_csrf_blocks_post_without_token(app, client, db):
    app.config["CSRF_ENABLED"] = True
    r = client.post("/clinic/demo-kliniek-amstel/capture", data={"email": "x@example.com"})
    assert r.status_code == 400
    html = client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    r = client.post("/clinic/demo-kliniek-amstel/capture", data={"email": "x@example.com", "csrf_token": token})
    assert r.status_code == 302
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    r = client.post("/admin/login", data={"password": "pw", "csrf_token": "forged"})
    assert r.status_code == 400


def test_every_post_form_has_csrf_field():
    import glob
    import os
    tpl = os.path.join(os.path.dirname(__file__), "..", "cosmediate", "templates", "*.html")
    for f in glob.glob(tpl):
        for form in re.findall(r'<form[^>]*method="post"[^>]*>(.{0,20})', open(f).read()):
            assert form.startswith("{{ csrf_field() }}"), f


def test_login_throttle(client):
    for _ in range(5):
        assert client.post("/admin/login", data={"password": "wrong"}).status_code == 200
    assert client.post("/admin/login", data={"password": "pw"}).status_code == 429
    assert client.post("/clinic-login", data={"email": "a@example.com", "password": "x"}).status_code == 200


def test_successful_login_resets_counter(client):
    for _ in range(4):
        client.post("/admin/login", data={"password": "wrong"})
    assert client.post("/admin/login", data={"password": "pw"}).status_code == 302
    for _ in range(4):
        assert client.post("/admin/login", data={"password": "wrong"}).status_code == 200


def test_templates_have_clean_title_blocks():
    import glob
    import os
    tpl = os.path.join(os.path.dirname(__file__), "..", "cosmediate", "templates", "*.html")
    for f in glob.glob(tpl):
        m = re.search(r"{% block title %}(.*?){% endblock %}", open(f).read(), re.S)
        if m:
            assert "<" not in m.group(1), f


def test_password_reset_flow(app, client, db):
    from conftest import set_now
    set_now(app, "2026-02-01 10:00:00")
    assert "Wachtwoord vergeten" in client.get("/clinic-login").get_data(as_text=True)
    r = client.post("/forgot/clinic", data={"email": "kliniek1@example.com"})
    assert r.headers["Location"].endswith("/clinic-login")
    client.post("/forgot/clinic", data={"email": "onbekend@example.com"})  # no mail, same response
    mails = db.execute("SELECT body FROM outbox WHERE subject='Wachtwoord opnieuw instellen'").fetchall()
    assert len(mails) == 1
    path = mails[0][0].split("http://test", 1)[1]
    client.post(path, data={"password": "nieuwwachtwoord"})
    r = client.post("/clinic-login", data={"email": "kliniek1@example.com", "password": "nieuwwachtwoord"})
    assert r.status_code == 302
    # token is single use
    assert client.post(path, data={"password": "nogeenkeer1"}).headers["Location"].endswith("/")
    # expiry
    client.post("/forgot/clinic", data={"email": "kliniek1@example.com"})
    path2 = db.execute("SELECT body FROM outbox ORDER BY id DESC").fetchone()[0].split("http://test", 1)[1]
    set_now(app, "2026-02-01 11:30:00")
    client.post(path2, data={"password": "teLaatWachtwoord"})
    assert client.post("/clinic-login", data={"email": "kliniek1@example.com",
                                              "password": "teLaatWachtwoord"}).status_code == 200
    assert client.get("/forgot/hacker").status_code == 404

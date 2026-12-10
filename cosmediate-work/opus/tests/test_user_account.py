"""Ticket 1205154325034102 - email capture / registration when opening a clinic."""


def test_capture_shown_then_hidden(client, db):
    html = client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    assert 'id="capture"' in html
    client.post("/clinic/demo-kliniek-amstel/capture", data={"email": "Bezoeker@Example.com", "opt_in": "1"})
    u = db.execute("SELECT * FROM users").fetchone()
    assert u["email"] == "bezoeker@example.com" and u["source"] == "clinic_capture"
    assert u["source_clinic_id"] == 1 and u["marketing_opt_in"] == 1 and u["password_hash"] is None
    html = client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    assert 'id="capture"' not in html and "bezoeker@example.com" in html  # prefilled request form


def test_capture_invalid_email(client, db):
    client.post("/clinic/demo-kliniek-amstel/capture", data={"email": "geen-email"})
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def test_register_upgrades_capture_and_login(client, db):
    client.post("/clinic/demo-kliniek-amstel/capture", data={"email": "a@example.com"})
    r = client.post("/register?next=/clinic/demo-kliniek-amstel",
                    data={"email": "a@example.com", "password": "wachtwoord1"})
    assert r.headers["Location"].endswith("/clinic/demo-kliniek-amstel")
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    assert db.execute("SELECT password_hash FROM users").fetchone()[0]
    client.get("/logout")
    assert client.post("/login", data={"email": "a@example.com", "password": "fout"}).status_code == 200
    r = client.post("/login", data={"email": "a@example.com", "password": "wachtwoord1"})
    assert r.headers["Location"].endswith("/account")
    assert client.get("/account").status_code == 200


def test_register_duplicate_and_short_password(client, db):
    client.post("/register", data={"email": "b@example.com", "password": "short"})
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    client.post("/register", data={"email": "b@example.com", "password": "longenough"})
    client.get("/logout")
    r = client.post("/register", data={"email": "b@example.com", "password": "otherpass1"})
    assert "bestaat al" in r.get_data(as_text=True)


def test_registered_user_skips_capture(client):
    client.post("/register", data={"email": "c@example.com", "password": "longenough"})
    assert 'id="capture"' not in client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)


def test_price_gate(app, client):
    app.config["CAPTURE_GATES_PRICES"] = True
    html = client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    assert "€ 299,00" not in html and "prijs na e-mail" in html
    assert "vanaf" not in client.get("/").get_data(as_text=True)
    client.post("/clinic/demo-kliniek-amstel/capture", data={"email": "g@example.com"})
    assert "€ 299,00" in client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)


def test_account_only_shows_own_logged_in_appointments(app, client, db):
    # someone requests an appointment anonymously with an email ...
    app.test_client().post("/clinic/demo-kliniek-amstel/request", data={"name": "Echt", "email": "v@example.com"})
    # ... another person registers that (unverified) email: must not see it
    client.post("/register", data={"email": "v@example.com", "password": "longenough"})
    assert "Demo Kliniek Amstel" not in client.get("/account").get_data(as_text=True).split("Mijn afspraken")[1]
    # appointments made while logged in are shown
    client.post("/clinic/testkliniek-maas/request", data={"name": "Ik", "email": "v@example.com"})
    assert "Testkliniek Maas" in client.get("/account").get_data(as_text=True)


def test_account_delete_anonymises(client, db):
    client.post("/register", data={"email": "weg@example.com", "password": "longenough"})
    client.post("/clinic/testkliniek-maas/review",
                data={"email": "weg@example.com", "rating": "4", "body": "Prima ervaring gehad hier."})
    client.post("/account/delete")
    assert db.execute("SELECT COUNT(*) FROM users WHERE email='weg@example.com'").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM reviews WHERE email='weg@example.com'").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM reviews WHERE email LIKE 'deleted-%@invalid'").fetchone()[0] == 1
    assert client.get("/account").status_code == 302

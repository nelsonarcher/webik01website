"""Production readiness: email verification, uploads, health, production config check."""
import io
import os

import pytest

from cosmediate import create_app
from cosmediate.prod import production_problems

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def verify_link(db, email):
    body = db.execute("SELECT body FROM outbox WHERE to_email=? AND subject='Bevestig je e-mailadres' "
                      "ORDER BY id DESC", (email,)).fetchone()[0]
    return body.split("http://test", 1)[1]


def test_customer_must_verify_before_review_and_booking(app, client, db):
    app.config["REQUIRE_EMAIL_VERIFICATION"] = True
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (900, 1, '2099-01-01 09:00:00')")
    db.commit()
    review = {"email": "v@example.com", "rating": "5", "body": "Heel goede behandeling gehad hier."}
    # anonymous: must log in
    assert client.post("/clinic/demo-kliniek-amstel/review", data=review).headers["Location"].endswith("/login")
    client.post("/register", data={"email": "v@example.com", "password": "longenough"})
    # registered but unverified: blocked
    r = client.post("/clinic/demo-kliniek-amstel/review", data=review)
    assert r.headers["Location"].endswith("/account")
    client.post("/slots/900/book", data={"name": "V", "email": "v@example.com"})
    assert db.execute("SELECT COUNT(*) FROM reviews WHERE email='v@example.com'").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 0
    assert "niet bevestigd" in client.get("/account").get_data(as_text=True)
    # verify via outbox link
    path = verify_link(db, "v@example.com")
    client.get(path)
    assert db.execute("SELECT email_verified_at FROM users WHERE email='v@example.com'").fetchone()[0]
    client.post("/clinic/demo-kliniek-amstel/review", data=review)
    client.post("/slots/900/book", data={"name": "V", "email": "v@example.com"})
    assert db.execute("SELECT COUNT(*) FROM reviews WHERE email='v@example.com'").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 1
    # token is single-use
    assert client.get(path).headers["Location"].endswith("/")


def test_invite_reviews_and_requests_still_work_without_account(app, client, db):
    app.config["REQUIRE_EMAIL_VERIFICATION"] = True
    client.post("/clinic/demo-kliniek-amstel/request", data={"name": "A", "email": "a@example.com"})
    assert db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 1


def test_unverified_clinic_not_listed_until_verified(app, client, db):
    app.config["REQUIRE_EMAIL_VERIFICATION"] = True
    client.post("/clinic-register", data={"name": "Nieuw Verify", "email": "nv@example.com",
                                          "password": "geheim123", "tier": "1", "billing_model": "free"})
    assert "nog niet bevestigd" in client.get("/dashboard", follow_redirects=True).get_data(as_text=True)
    assert "Nieuw Verify" not in client.get("/").get_data(as_text=True)
    client.get(verify_link(db, "nv@example.com"))
    assert "Nieuw Verify" in client.get("/").get_data(as_text=True)


def test_doctor_verification_and_resend(app, client, db):
    app.config["REQUIRE_EMAIL_VERIFICATION"] = True
    client.post("/doctor-register", data={"name": "Dr. V", "email": "drv@example.com", "password": "geheim123"})
    client.post("/verify/resend")
    assert db.execute("SELECT COUNT(*) FROM email_verifications WHERE kind='doctor'").fetchone()[0] == 2
    client.get(verify_link(db, "drv@example.com"))
    assert db.execute("SELECT email_verified_at FROM doctors WHERE email='drv@example.com'").fetchone()[0]


def test_expired_verification_link(app, client, db):
    from conftest import set_now
    app.config["REQUIRE_EMAIL_VERIFICATION"] = True
    set_now(app, "2026-01-01 10:00:00")
    client.post("/register", data={"email": "e@example.com", "password": "longenough"})
    set_now(app, "2026-01-05 10:00:00")
    client.get(verify_link(db, "e@example.com"))
    assert db.execute("SELECT email_verified_at FROM users").fetchone()[0] is None


def login1(client):
    client.post("/clinic-login", data={"email": "kliniek1@example.com", "password": "demo-password"})


def test_treatment_image_upload(app, client, db):
    login1(client)
    client.post("/manage/1/treatments", data={"name": "Met foto", "image_file": (io.BytesIO(PNG), "foto.png")},
                content_type="multipart/form-data")
    url = db.execute("SELECT image_url FROM treatments WHERE name='Met foto'").fetchone()[0]
    assert url.startswith("/uploads/t1-") and url.endswith(".png")
    r = client.get(url)
    assert r.status_code == 200 and r.data == PNG and r.headers["X-Content-Type-Options"] == "nosniff"
    # editing other fields keeps the uploaded image (relative /uploads URL accepted for its own treatment)
    tid = db.execute("SELECT id FROM treatments WHERE name='Met foto'").fetchone()[0]
    client.post(f"/manage/1/treatments/{tid}", data={"name": "Met foto 2", "image_url": url, "active": "1"})
    assert db.execute("SELECT image_url FROM treatments WHERE id=?", (tid,)).fetchone()[0] == url
    # URL support kept
    client.post("/manage/1/treatments", data={"name": "Met url", "image_url": "https://example.com/a.jpg"})
    assert db.execute("SELECT image_url FROM treatments WHERE name='Met url'").fetchone()[0] == "https://example.com/a.jpg"
    # an arbitrary /uploads path cannot be set by URL
    client.post("/manage/1/treatments", data={"name": "Fake", "image_url": "/uploads/other.png"})
    assert db.execute("SELECT COUNT(*) FROM treatments WHERE name='Fake'").fetchone()[0] == 0


@pytest.mark.parametrize("name,data,msg", [
    ("evil.svg", b"<svg onload=alert(1)>", "Alleen PNG"),
    ("fake.png", b"<html>not an image</html>", "geen geldige afbeelding"),
    ("big.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * (3 * 1024 * 1024), "te groot"),
])
def test_upload_validation(app, client, db, name, data, msg):
    login1(client)
    r = client.post("/manage/1/treatments", data={"name": "X", "image_file": (io.BytesIO(data), name)},
                    content_type="multipart/form-data", follow_redirects=True)
    assert msg in r.get_data(as_text=True)
    assert db.execute("SELECT COUNT(*) FROM treatments WHERE name='X'").fetchone()[0] == 0
    assert not os.listdir(app.config["UPLOAD_FOLDER"]) if os.path.isdir(app.config["UPLOAD_FOLDER"]) else True


def test_clinic_logo_upload_and_url(client, db):
    login1(client)
    client.post("/manage/1/logo", data={"logo_file": (io.BytesIO(PNG), "logo.png")},
                content_type="multipart/form-data")
    logo = db.execute("SELECT logo_url FROM clinics WHERE id=1").fetchone()[0]
    assert logo.startswith("/uploads/logo1-")
    assert logo in client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    client.post("/manage/1/logo", data={"logo_url": "javascript:alert(1)"})
    assert db.execute("SELECT logo_url FROM clinics WHERE id=1").fetchone()[0] == logo
    client.post("/manage/1/logo", data={"logo_url": "https://example.com/logo.png"})
    assert db.execute("SELECT logo_url FROM clinics WHERE id=1").fetchone()[0] == "https://example.com/logo.png"
    assert client.post("/manage/2/logo", data={"logo_url": "https://x.example"}).status_code == 403


def test_uploads_path_traversal(client):
    assert client.get("/uploads/../cosmediate.db").status_code == 404
    assert client.get("/uploads/.hidden").status_code == 404


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.get_json() == {"status": "ok", "db": "ok"}


def test_production_config_check(tmp_path):
    base = {"SECRET_KEY": "x" * 40, "ADMIN_PASSWORD": "a-strong-admin-pw", "SESSION_COOKIE_SECURE": True,
            "CSRF_ENABLED": True, "PAYMENT_PROVIDER": "fake", "BASE_URL": "https://cosmediate.nl"}
    assert production_problems(base) == []
    assert any("ADMIN_PASSWORD" in p for p in production_problems({**base, "ADMIN_PASSWORD": "admin"}))
    assert any("SECRET" in p for p in production_problems({**base, "SECRET_KEY": "dev-secret-change-me"}))
    assert any("SECURE" in p for p in production_problems({**base, "SESSION_COOKIE_SECURE": False}))
    assert any("MOLLIE" in p for p in production_problems({**base, "PAYMENT_PROVIDER": "mollie"}))
    assert any("https" in p for p in production_problems({**base, "BASE_URL": "http://x"}))
    with pytest.raises(RuntimeError, match="Refusing to start"):
        create_app({"ENV_NAME": "production", "DATABASE": str(tmp_path / "p.db")})
    app = create_app({**base, "ENV_NAME": "production", "DATABASE": str(tmp_path / "p.db")})
    assert app.config["SESSION_COOKIE_SECURE"]


def test_secure_tracking_cookie(app, client):
    app.config["SESSION_COOKIE_SECURE"] = True
    r = client.get("/")
    assert "Secure" in r.headers.get("Set-Cookie", "")


def test_review_fixes_disclosure_and_privacy(client, db):
    html = client.get("/").get_data(as_text=True)
    assert "gesponsord" in html and "/hoe-wij-rangschikken" in html
    assert client.get("/hoe-wij-rangschikken").status_code == 200
    profile = client.get("/clinic/voorbeeld-huidcentrum").get_data(as_text=True)
    assert "Type 2" not in profile and "geen medische gegevens" in profile
    cmp_html = client.get("/compare?c=1&c=2").get_data(as_text=True)
    assert "Type 1" not in cmp_html and "geen invloed op deze vergelijking" in cmp_html


def test_delete_blanks_appointment_pii(client, db):
    client.post("/register", data={"email": "pii@example.com", "password": "longenough"})
    client.post("/clinic/demo-kliniek-amstel/request", data={"name": "Echte Naam", "email": "pii@example.com",
                                                              "phone": "0600000000", "message": "info"})
    client.post("/account/delete")
    a = db.execute("SELECT name, email, phone, message FROM appointments").fetchone()
    assert a["name"] == "" and a["phone"] == "" and a["message"] == "" and a["email"].endswith("@invalid")


def test_tracking_is_opt_in_by_default(tmp_path):
    app = create_app({"DATABASE": str(tmp_path / "c.db")})
    assert app.config["TRACKING_REQUIRES_CONSENT"] is True
    assert "cm_cid=" not in app.test_client().get("/").headers.get("Set-Cookie", "")


def test_retention_purge(app, client, db):
    from conftest import set_now

    from cosmediate import logic
    set_now(app, "2025-01-01 10:00:00")
    client.get("/go/request?clinic=1")
    client.get("/clinic/demo-kliniek-amstel")
    client.post("/clinic/demo-kliniek-amstel/capture", data={"email": "oud@example.com"})
    client.post("/clinic/testkliniek-maas/review", data={"email": "r@example.com", "rating": "4",
                                                         "body": "Prima behandeling, aanrader."})
    set_now(app, "2025-03-01 10:00:00")
    client.post("/register", data={"email": "account@example.com", "password": "longenough"})
    with app.app_context():
        set_now(app, "2026-03-01 10:00:00")
        assert logic.run_due_jobs("http://test") == 0
    assert db.execute("SELECT COUNT(*) FROM clicks").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM page_views").fetchone()[0] == 0
    assert db.execute("SELECT ip FROM reviews WHERE email='r@example.com'").fetchone()[0] == ""
    assert db.execute("SELECT COUNT(*) FROM users WHERE email='oud@example.com'").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM users WHERE email='account@example.com'").fetchone()[0] == 1


def test_privacy_page_and_footer(client):
    assert "Privacyverklaring" in client.get("/privacy").get_data(as_text=True)
    html = client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    assert 'href="/privacy"' in html and "worden gedeeld met Demo Kliniek Amstel" in html


def test_age_confirmation(app, client, db):
    app.config["REQUIRE_AGE_CONFIRMATION"] = True
    assert 'name="age_18"' in client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    r = client.post("/clinic/demo-kliniek-amstel/request", data={"name": "J", "email": "j@example.com"})
    assert r.headers["Location"].endswith("/clinic/demo-kliniek-amstel#request")
    client.post("/clinic/demo-kliniek-amstel/review", data={"email": "j@example.com", "rating": "5",
                                                            "body": "Goede behandeling gehad hier."})
    assert db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM reviews WHERE email='j@example.com'").fetchone()[0] == 0
    client.post("/clinic/demo-kliniek-amstel/request", data={"name": "J", "email": "j@example.com", "age_18": "1"})
    assert db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 1


def test_unverified_doctor_cannot_request_clinic_link(app, client, db):
    app.config["REQUIRE_EMAIL_VERIFICATION"] = True
    client.post("/doctor-register", data={"name": "Dr. U", "email": "dru@example.com", "password": "geheim123"})
    assert "nog niet bevestigd" in client.get("/doctor-dashboard").get_data(as_text=True)
    client.post("/doctor-dashboard", data={"action": "request_link", "clinic_id": "1"})
    assert db.execute("SELECT COUNT(*) FROM doctor_link_requests").fetchone()[0] == 0
    client.get(verify_link(db, "dru@example.com"))
    client.post("/doctor-dashboard", data={"action": "request_link", "clinic_id": "1"})
    assert db.execute("SELECT COUNT(*) FROM doctor_link_requests").fetchone()[0] == 1


@pytest.mark.parametrize("name,data", [
    ("a.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 32),
    ("a.jpeg", b"\xff\xd8\xff\xe1" + b"\x00" * 32),
    ("a.gif", b"GIF89a" + b"\x00" * 32),
    ("a.webp", b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 32),
])
def test_upload_accepts_valid_types(client, db, name, data):
    login1(client)
    client.post("/manage/1/treatments", data={"name": "Ok " + name, "image_file": (io.BytesIO(data), name)},
                content_type="multipart/form-data")
    url = db.execute("SELECT image_url FROM treatments WHERE name=?", ("Ok " + name,)).fetchone()[0]
    assert url.startswith("/uploads/t1-") and url.rsplit(".", 1)[1] in ("jpg", "gif", "webp")
    assert client.get(url).status_code == 200


def test_webp_without_webp_marker_rejected(client, db):
    login1(client)
    r = client.post("/manage/1/treatments", data={"name": "W", "image_file": (io.BytesIO(b"RIFF\x00\x00\x00\x00WAVE"),
                                                                                "a.webp")},
                    content_type="multipart/form-data", follow_redirects=True)
    assert "geen geldige afbeelding" in r.get_data(as_text=True)


def test_request_body_too_large(app, client):
    app.config["MAX_CONTENT_LENGTH"] = 1024
    login1(client)
    r = client.post("/manage/1/treatments", data={"name": "Big", "image_file": (io.BytesIO(b"x" * 4096), "a.png")},
                    content_type="multipart/form-data")
    assert r.status_code == 413

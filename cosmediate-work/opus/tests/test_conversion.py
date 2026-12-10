"""Ticket 1205154325535067 - CTA click tracking with source attribution + report."""


def test_cookie_id_set_and_stable(client, db):
    r = client.get("/")
    assert "cm_cid=" in r.headers.get("Set-Cookie", "")
    client.get("/go/request?clinic=1")
    client.get("/go/book?clinic=1&doctor=1")
    ids = {r[0] for r in db.execute("SELECT cookie_id FROM clicks")}
    assert len(ids) == 1


def test_utm_first_touch_attribution(client, db):
    client.get("/?utm_source=instagram&utm_medium=social&utm_campaign=winter")
    client.get("/clinic/demo-kliniek-amstel")
    client.get("/go/request?clinic=1")
    k = db.execute("SELECT * FROM clicks").fetchone()
    assert (k["utm_source"], k["utm_medium"], k["utm_campaign"]) == ("instagram", "social", "winter")


def test_referrer_attribution(client, db):
    client.get("/clinic/demo-kliniek-amstel", headers={"Referer": "https://www.google.com/search?q=botox"})
    client.get("/go/website?clinic=1")
    k = db.execute("SELECT * FROM clicks").fetchone()
    assert k["referrer"].startswith("https://www.google.com") and k["cta"] == "website"


def test_website_cta_redirects_to_clinic_site(client):
    r = client.get("/go/website?clinic=1")
    assert r.headers["Location"] == "https://example.com/kliniek1"


def test_report_with_conversions(admin, db):
    admin.get("/?utm_source=google")
    admin.get("/go/request?clinic=1")
    admin.post("/clinic/demo-kliniek-amstel/request", data={"name": "A", "email": "a@example.com"})
    other = admin.application.test_client()
    other.get("/go/book?clinic=2&doctor=2")
    html = admin.get("/admin/report").get_data(as_text=True)
    assert "google" in html and "direct" in html and "100.0%" in html
    assert "Dr. B. Demo" in html


def test_bad_cta_name(client):
    assert client.get("/go/<script>").status_code in (400, 404)


def test_report_window_and_csv(app, admin, db):
    from conftest import set_now
    set_now(app, "2026-01-01 10:00:00")
    admin.get("/go/request?clinic=1&page=/old")
    set_now(app, "2026-03-01 10:00:00")
    admin.get("/go/request?clinic=2&page=/new")
    html = admin.get("/admin/report?days=7").get_data(as_text=True)
    assert "Totaal CTA-clicks: <strong>1</strong>" in html
    html = admin.get("/admin/report").get_data(as_text=True)
    assert "Totaal CTA-clicks: <strong>2</strong>" in html
    r = admin.get("/admin/report/clicks.csv")
    assert r.mimetype == "text/csv"
    lines = r.get_data(as_text=True).strip().splitlines()
    assert lines[0].startswith("id,created_at,cta") and len(lines) == 3


def test_consent_decline_disables_tracking_cookies(client, db):
    assert 'id="consent"' in client.get("/").get_data(as_text=True)
    r = client.post("/consent", data={"choice": "no"})
    assert r.status_code == 302
    r = client.get("/?utm_source=fb")
    assert "cm_cid=" not in r.headers.get("Set-Cookie", "") and 'id="consent"' not in r.get_data(as_text=True)
    client.get("/go/request?clinic=1&utm_source=fb")
    k = db.execute("SELECT cookie_id, utm_source FROM clicks").fetchone()
    assert tuple(k) == ("", "fb")  # anonymous click, current-request utm only


def test_opt_in_mode(app, client, db):
    app.config["TRACKING_REQUIRES_CONSENT"] = True
    r = client.get("/")
    assert "cm_cid=" not in r.headers.get("Set-Cookie", "")
    client.post("/consent", data={"choice": "yes"})
    r = client.get("/")
    assert "cm_cid=" in r.headers.get("Set-Cookie", "")

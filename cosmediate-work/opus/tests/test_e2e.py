"""End-to-end journey with CSRF enabled, scraping tokens from the real forms."""
import re

from conftest import set_now

from cosmediate import logic


def token(html):
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def post(client, page, url, data):
    html = client.get(page).get_data(as_text=True)
    return client.post(url, data={**data, "csrf_token": token(html)}, follow_redirects=True)


def test_full_journey(app, db):
    app.config["CSRF_ENABLED"] = True
    set_now(app, "2026-04-01 09:00:00")
    clinic = app.test_client()
    customer = app.test_client()
    admin = app.test_client()

    # clinic registers, adds a treatment, a doctor and slots
    post(clinic, "/clinic-register", "/clinic-register",
         {"name": "E2E Kliniek", "email": "e2e@example.com", "password": "geheim123", "city": "Delft",
          "tier": "1", "billing_model": "free", "website": "https://example.com/e2e"})
    cid = db.execute("SELECT id FROM clinics WHERE email='e2e@example.com'").fetchone()[0]
    post(clinic, f"/manage/{cid}", f"/manage/{cid}/treatments", {"name": "Botox E2E", "price": "199"})
    post(clinic, f"/manage/{cid}", f"/manage/{cid}/doctors", {"name": "Dr. E2E", "certificates": "NVCG"})
    did = db.execute("SELECT id FROM doctors WHERE name='Dr. E2E'").fetchone()[0]
    post(clinic, f"/manage/{cid}", f"/manage/{cid}/slots",
         {"start_at": "2026-04-03T10:00", "count": "2", "duration_min": "30", "doctor_id": str(did)})
    assert db.execute("SELECT COUNT(*) FROM slots WHERE clinic_id=?", (cid,)).fetchone()[0] == 2

    # customer arrives via campaign, leaves email, clicks book CTA on doctor page, books a slot
    customer.get("/?utm_source=newsletter&utm_campaign=april")
    post(customer, "/clinic/e2e-kliniek", "/clinic/e2e-kliniek/capture", {"email": "klant@example.com"})
    customer.get(f"/go/book?clinic={cid}&doctor={did}")
    slot = db.execute("SELECT id FROM slots WHERE clinic_id=? ORDER BY start_at", (cid,)).fetchone()[0]
    r = post(customer, f"/slots/{slot}/book", f"/slots/{slot}/book", {"name": "Klant", "email": "klant@example.com"})
    assert "Geboekt" in r.get_data(as_text=True)

    # two weeks later the invite goes out; customer reviews
    with app.app_context():
        set_now(app, "2026-04-17 10:00:00")
        assert logic.run_due_jobs("http://test") == 2  # reminder (24h before) + review invite
    link = db.execute("SELECT body FROM outbox WHERE subject LIKE 'Hoe was%'").fetchone()[0]
    path = link.split("http://test", 1)[1]
    post(customer, path, path, {"rating": "5", "body": "Heel tevreden, prima nazorg en uitleg."})

    # admin approves review, sees conversion from newsletter
    post(admin, "/admin/login", "/admin/login", {"password": "pw"})
    rid = db.execute("SELECT id FROM reviews WHERE email='klant@example.com'").fetchone()[0]
    post(admin, "/admin/reviews", f"/admin/reviews/{rid}", {"action": "approve"})
    assert "Heel tevreden" in customer.get("/clinic/e2e-kliniek").get_data(as_text=True)
    report = admin.get("/admin/report").get_data(as_text=True)
    assert "newsletter" in report and "100.0%" in report
    home = admin.get("/admin").get_data(as_text=True)
    assert "billable: booking (1)" in home

"""Ticket 1205154513158859 - supply and demand platform + clinic tiers."""
from cosmediate import logic


def test_browse_lists_clinics(client):
    r = client.get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    for name in ("Demo Kliniek Amstel", "Voorbeeld Huidcentrum", "Testkliniek Maas"):
        assert name in html
    assert "vanaf € 125,00" in html  # cheapest active treatment of Demo Kliniek Amstel


def test_filter_by_service_and_city(client, db):
    lip = db.execute("SELECT id FROM services WHERE name='Lipfillers'").fetchone()[0]
    html = client.get(f"/?service={lip}").get_data(as_text=True)
    assert "Demo Kliniek Amstel" in html and "Testkliniek Maas" not in html
    inj = db.execute("SELECT id FROM services WHERE name='Injectables'").fetchone()[0]
    html = client.get(f"/?service={inj}").get_data(as_text=True)  # category matches sub-services
    assert "Voorbeeld Huidcentrum" in html and "Testkliniek Maas" not in html
    html = client.get("/?city=Rotterdam").get_data(as_text=True)
    assert "Testkliniek Maas" in html and "Demo Kliniek Amstel" not in html
    html = client.get("/?q=Cryolipolyse").get_data(as_text=True)
    assert "Testkliniek Maas" in html and "Demo Kliniek Amstel" not in html


def test_request_appointment(client, db):
    r = client.post("/clinic/demo-kliniek-amstel/request",
                    data={"name": "Test Klant", "email": "Klant@Example.com", "treatment_id": "1",
                          "message": "Graag info"}, follow_redirects=True)
    assert "aanvraag is verstuurd" in r.get_data(as_text=True)
    a = db.execute("SELECT * FROM appointments").fetchone()
    assert a["email"] == "klant@example.com" and a["status"] == "requested" and a["treatment_id"] == 1
    assert a["cookie_id"]
    assert db.execute("SELECT COUNT(*) FROM outbox WHERE to_email='kliniek1@example.com'").fetchone()[0] == 1


def test_request_rejects_foreign_treatment_and_bad_email(client, db):
    client.post("/clinic/demo-kliniek-amstel/request", data={"name": "X", "email": "nope"})
    assert db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 0
    client.post("/clinic/demo-kliniek-amstel/request",
                data={"name": "X", "email": "x@example.com", "treatment_id": "7"})  # belongs to clinic 3
    assert db.execute("SELECT treatment_id FROM appointments").fetchone()[0] is None


def test_tier_validation():
    assert logic.validate_tier(1, "free") is None
    assert logic.validate_tier(1, "subscription")
    assert logic.validate_tier(2, "free")
    assert logic.validate_tier(3, "pay_per_customer") is None
    assert logic.validate_tier(4, "free")


def test_billing_status():
    assert logic.billing_status({"tier": 1, "uses_booking": 0, "billing_model": "free"}) == "free"
    assert logic.billing_status({"tier": 1, "uses_booking": 1, "billing_model": "free"}) == "billable: booking"
    assert logic.billing_status({"tier": 2, "uses_booking": 0, "billing_model": "subscription"}) \
        == "billable: subscription"


def test_admin_updates_tier(admin, db):
    admin.post("/admin/clinic/1", data={"tier": "2", "billing_model": "free"})
    assert db.execute("SELECT tier FROM clinics WHERE id=1").fetchone()[0] == 1  # rejected
    admin.post("/admin/clinic/1", data={"tier": "2", "billing_model": "pay_per_customer"})
    row = db.execute("SELECT tier, billing_model FROM clinics WHERE id=1").fetchone()
    assert tuple(row) == (2, "pay_per_customer")


def test_admin_requires_login(client):
    assert client.get("/admin").status_code == 302
    assert client.get("/admin/report").status_code == 302
    assert client.post("/admin/login", data={"password": "wrong"}).status_code == 200
    assert client.get("/admin").status_code == 302


def test_billable_customers(app, client, db):
    from conftest import set_now
    set_now(app, "2026-05-10 10:00:00")
    for slug in ("demo-kliniek-amstel", "voorbeeld-huidcentrum", "testkliniek-maas"):
        client.post(f"/clinic/{slug}/request", data={"name": "A", "email": "a@example.com"})
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (55, 1, '2026-05-20 10:00:00')")
    db.commit()
    client.post("/slots/55/book", data={"name": "B", "email": "b@example.com"})
    with app.test_request_context():
        rows = {r["id"]: r for r in db.execute("SELECT * FROM clinics")}
        assert logic.billable_customers(rows[1], "2026-05") == 1   # tier 1: only the booking
        assert logic.billable_customers(rows[2], "2026-05") == 0   # subscription
        assert logic.billable_customers(rows[3], "2026-05") == 1   # pay per customer
        assert logic.billable_customers(rows[3], "2026-04") == 0

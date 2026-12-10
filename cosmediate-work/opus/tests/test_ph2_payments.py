"""Ticket 1205154325034096 - payment abstraction, fake provider, Mollie skeleton, webhook."""
import pytest

from cosmediate import payments


def login(client, n=1):
    client.post("/clinic-login", data={"email": f"kliniek{n}@example.com", "password": "demo-password"})


def buy(client, product, clinic=1):
    r = client.post(f"/manage/{clinic}/buy/{product}")
    assert r.status_code == 302 and "/payments/fake-checkout/" in r.headers["Location"]
    return r.headers["Location"].rsplit("/", 1)[-1]


def test_featured_purchase_via_fake_checkout(app, client, db):
    from conftest import set_now
    set_now(app, "2026-05-01 10:00:00")
    login(client)
    ref = buy(client, "featured")
    pay = db.execute("SELECT * FROM payments WHERE provider_ref=?", (ref,)).fetchone()
    assert pay["status"] == "open" and pay["amount_cents"] == 9900 and pay["kind"] == "featured"
    assert "Betaal" in client.get(f"/payments/fake-checkout/{ref}").get_data(as_text=True)
    r = client.post(f"/payments/fake-checkout/{ref}", data={"outcome": "paid"}, follow_redirects=True)
    assert "Betaling ontvangen" in r.get_data(as_text=True)
    c = db.execute("SELECT featured, featured_until FROM clinics WHERE id=1").fetchone()
    assert tuple(c) == (1, "2026-05-31")


def test_webhook_fetches_status_and_is_idempotent(app, client, db):
    login(client)
    ref = buy(client, "analytics")
    # webhook before payment: still open, nothing unlocked
    assert client.post("/payments/webhook", data={"id": ref}).status_code == 200
    assert db.execute("SELECT analytics_addon FROM clinics WHERE id=1").fetchone()[0] == 0
    with app.app_context():
        payments.FakeProvider.set_status(ref, "paid")
    anon = app.test_client()  # PSP call: no session, no CSRF token
    assert anon.post("/payments/webhook", data={"id": ref}).status_code == 200
    assert anon.post("/payments/webhook", data={"id": ref}).status_code == 200
    assert db.execute("SELECT analytics_addon FROM clinics WHERE id=1").fetchone()[0] == 1
    assert db.execute("SELECT status FROM payments WHERE provider_ref=?", (ref,)).fetchone()[0] == "paid"
    # a paid payment is never downgraded
    with app.app_context():
        payments.FakeProvider.set_status(ref, "failed")
    anon.post("/payments/webhook", data={"id": ref})
    assert db.execute("SELECT status FROM payments WHERE provider_ref=?", (ref,)).fetchone()[0] == "paid"


def test_webhook_rejects_unknown_and_bad_ids(client):
    assert client.post("/payments/webhook", data={"id": "tr_doesnotexist"}).status_code == 404
    assert client.post("/payments/webhook", data={"id": "../etc"}).status_code == 400
    assert client.post("/payments/webhook").status_code == 400


def test_webhook_works_with_csrf_enabled(app, client, db):
    login(client)
    ref = buy(client, "featured")
    app.config["CSRF_ENABLED"] = True
    with app.app_context():
        payments.FakeProvider.set_status(ref, "paid")
    assert app.test_client().post("/payments/webhook", data={"id": ref}).status_code == 200


def test_subscription_purchase_activates_and_upgrades_tier(client, db):
    login(client)
    ref = buy(client, "subscription")
    client.post(f"/payments/fake-checkout/{ref}", data={"outcome": "paid"})
    sub = db.execute("SELECT * FROM clinic_subscriptions WHERE clinic_id=1").fetchone()
    assert sub["status"] == "active" and sub["current_period_end"]
    c = db.execute("SELECT tier, billing_model FROM clinics WHERE id=1").fetchone()
    assert tuple(c) == (2, "subscription")
    assert client.get("/manage/1/analytics").status_code == 200  # tier 2 includes analytics


def test_failed_payment_changes_nothing(client, db):
    login(client)
    ref = buy(client, "featured", clinic=1)
    r = client.post(f"/payments/fake-checkout/{ref}", data={"outcome": "failed"}, follow_redirects=True)
    assert "niet gelukt" in r.get_data(as_text=True)
    assert db.execute("SELECT featured FROM clinics WHERE id=1").fetchone()[0] == 0


def test_buy_access_control(client):
    login(client, 2)
    assert client.post("/manage/1/buy/featured").status_code == 403
    assert client.post("/manage/2/buy/diamonds").status_code == 404


def test_booking_commission_lifecycle(app, client, admin, db):
    from conftest import set_now
    set_now(app, "2026-03-01 08:00:00")
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (500, 2, '2026-03-05 09:00:00')")
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (501, 2, '2026-03-06 09:00:00')")
    db.commit()
    client.post("/slots/500/book", data={"name": "A", "email": "a@example.com"})
    client.post("/slots/501/book", data={"name": "B", "email": "b@example.com"})
    rows = db.execute("SELECT * FROM commissions ORDER BY id").fetchall()
    assert len(rows) == 2 and all(r["status"] == "pending" and r["amount_cents"] == 1500 for r in rows)
    # cancelled booking voids its commission
    token = db.execute("SELECT manage_token FROM appointments WHERE email='b@example.com'").fetchone()[0]
    client.post(f"/appointment/{token}")
    assert db.execute("SELECT status FROM commissions WHERE id=?", (rows[1]["id"],)).fetchone()[0] == "void"
    # admin invoices pending commissions -> one payment; paying it marks commissions paid
    assert "Boekingscommissies" in admin.get("/admin/payments").get_data(as_text=True)
    admin.post("/admin/payments", data={"clinic_id": "2"})
    pay = db.execute("SELECT * FROM payments WHERE kind='commission'").fetchone()
    assert pay["amount_cents"] == 1500
    assert db.execute("SELECT status FROM commissions WHERE id=?", (rows[0]["id"],)).fetchone()[0] == "invoiced"
    with app.app_context():
        payments.FakeProvider.set_status(pay["provider_ref"], "paid")
    admin.post("/payments/webhook", data={"id": pay["provider_ref"]})
    assert db.execute("SELECT status FROM commissions WHERE id=?", (rows[0]["id"],)).fetchone()[0] == "paid"


def test_failed_commission_payment_reopens(app, admin, client, db):
    from conftest import set_now
    set_now(app, "2026-03-01 08:00:00")
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (600, 2, '2026-03-05 09:00:00')")
    db.commit()
    client.post("/slots/600/book", data={"name": "A", "email": "a@example.com"})
    admin.post("/admin/payments", data={"clinic_id": "2"})
    ref = db.execute("SELECT provider_ref FROM payments").fetchone()[0]
    with app.app_context():
        payments.FakeProvider.set_status(ref, "expired")
    admin.post("/payments/webhook", data={"id": ref})
    assert db.execute("SELECT status, payment_id FROM commissions").fetchone()[:] == ("pending", None)


class StubTransport:
    def __init__(self, status="paid"):
        self.calls, self.status = [], status

    def __call__(self, method, url, payload, headers):
        self.calls.append((method, url, payload, headers))
        if method == "POST":
            return {"id": "tr_mollie123", "_links": {"checkout": {"href": "https://www.mollie.com/checkout/x"}}}
        return {"id": url.rsplit("/", 1)[-1], "status": self.status}


def test_mollie_adapter_payload_and_status():
    t = StubTransport()
    m = payments.MollieProvider("test_dummy", transport=t)
    ref, url = m.create_payment(9900, "Featured", "https://x/return", "https://x/webhook", {"payment_id": 1})
    assert ref == "tr_mollie123" and url.startswith("https://www.mollie.com/")
    method, endpoint, payload, headers = t.calls[0]
    assert method == "POST" and endpoint == "https://api.mollie.com/v2/payments"
    assert payload["amount"] == {"currency": "EUR", "value": "99.00"} and payload["webhookUrl"] == "https://x/webhook"
    assert headers["Authorization"] == "Bearer test_dummy"
    assert m.get_status("tr_mollie123") == "paid"
    assert payments.MollieProvider("k", StubTransport("pending")).get_status("tr_1") == "open"


def test_mollie_requires_key_and_transport():
    with pytest.raises(ValueError):
        payments.MollieProvider("")
    with pytest.raises(RuntimeError):
        payments.MollieProvider("test_dummy").get_status("tr_1")


def test_mollie_end_to_end_with_stub(app, client, db):
    t = StubTransport()
    app.config.update(PAYMENT_PROVIDER="mollie", MOLLIE_API_KEY="test_dummy", MOLLIE_TRANSPORT=t)
    login(client)
    r = client.post("/manage/1/buy/featured")
    assert r.headers["Location"] == "https://www.mollie.com/checkout/x"
    assert client.get("/payments/fake-checkout/tr_mollie123").status_code == 404  # fake checkout disabled
    assert app.test_client().post("/payments/webhook", data={"id": "tr_mollie123"}).status_code == 200
    assert db.execute("SELECT featured FROM clinics WHERE id=1").fetchone()[0] == 1
    assert db.execute("SELECT provider FROM payments").fetchone()[0] == "mollie"


def test_subscription_renewal_and_lapse(app, client, db):
    from conftest import set_now

    from cosmediate import logic
    set_now(app, "2026-05-01 10:00:00")
    login(client)
    ref = buy(client, "subscription")
    client.post(f"/payments/fake-checkout/{ref}", data={"outcome": "paid"})
    assert db.execute("SELECT current_period_end FROM clinic_subscriptions").fetchone()[0] == "2026-05-31 10:00:00"
    with app.app_context():
        set_now(app, "2026-05-31 10:00:00")
        logic.run_due_jobs("http://test")
        logic.run_due_jobs("http://test")  # no duplicate renewal payment
    renew = db.execute("SELECT * FROM payments WHERE json_extract(metadata,'$.renews') IS NOT NULL").fetchall()
    assert len(renew) == 1
    assert db.execute("SELECT COUNT(*) FROM outbox WHERE subject LIKE '%verlengen'").fetchone()[0] == 1
    # paying the renewal extends the period by 30 days from the old end
    client.post(f"/payments/fake-checkout/{renew[0]['provider_ref']}", data={"outcome": "paid"})
    assert db.execute("SELECT current_period_end FROM clinic_subscriptions").fetchone()[0] == "2026-06-30 10:00:00"
    # unpaid renewal for >14 days -> canceled
    with app.app_context():
        set_now(app, "2026-07-15 10:00:00")
        logic.run_due_jobs("http://test")
    assert db.execute("SELECT status FROM clinic_subscriptions").fetchone()[0] == "canceled"


def test_clinic_cancels_subscription(client, db):
    login(client)
    ref = buy(client, "subscription")
    client.post(f"/payments/fake-checkout/{ref}", data={"outcome": "paid"})
    client.post("/manage/1/subscription/cancel")
    assert db.execute("SELECT status FROM clinic_subscriptions").fetchone()[0] == "canceled"
    login(client, 2)
    assert client.post("/manage/1/subscription/cancel").status_code == 403

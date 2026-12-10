"""Ticket 1205162330668016 - customer subscription for repeat treatments."""
from conftest import set_now

from cosmediate import logic


def test_repeat_subscription_flow(app, client, db):
    set_now(app, "2026-01-01 10:00:00")
    r = client.post("/clinic/demo-kliniek-amstel/repeat", data={"treatment_id": "1", "interval_weeks": "16"})
    assert r.headers["Location"].endswith("/login")  # account needed
    client.post("/register", data={"email": "herhaal@example.com", "password": "longenough"})
    client.post("/clinic/demo-kliniek-amstel/repeat", data={"treatment_id": "7", "interval_weeks": "16"})  # other clinic
    client.post("/clinic/demo-kliniek-amstel/repeat", data={"treatment_id": "1", "interval_weeks": "0"})
    assert db.execute("SELECT COUNT(*) FROM user_subscriptions").fetchone()[0] == 0
    client.post("/clinic/demo-kliniek-amstel/repeat", data={"treatment_id": "1", "interval_weeks": "16"})
    sub = db.execute("SELECT * FROM user_subscriptions").fetchone()
    assert sub["next_due_at"] == "2026-04-23 10:00:00" and sub["status"] == "active"
    assert "Botox voorhoofd" in client.get("/account/repeat").get_data(as_text=True)
    with app.app_context():
        set_now(app, "2026-04-23 10:00:00")
        assert logic.run_due_jobs("http://test") == 1
        assert logic.run_due_jobs("http://test") == 0
    assert db.execute("SELECT next_due_at FROM user_subscriptions").fetchone()[0] == "2026-08-13 10:00:00"
    mail = db.execute("SELECT subject, body FROM outbox WHERE to_email='herhaal@example.com'").fetchone()
    assert "Botox voorhoofd" in mail[0] and "/clinic/demo-kliniek-amstel" in mail[1]
    # pause stops reminders; cancel ends it
    client.post("/account/repeat", data={"sub_id": sub["id"], "action": "pause"})
    with app.app_context():
        set_now(app, "2026-09-01 10:00:00")
        assert logic.run_due_jobs("http://test") == 0
    client.post("/account/repeat", data={"sub_id": sub["id"], "action": "cancel"})
    assert db.execute("SELECT status FROM user_subscriptions").fetchone()[0] == "canceled"


def test_cannot_modify_other_users_subscription(app, client, db):
    client.post("/register", data={"email": "a@example.com", "password": "longenough"})
    client.post("/clinic/demo-kliniek-amstel/repeat", data={"treatment_id": "1", "interval_weeks": "8"})
    sid = db.execute("SELECT id FROM user_subscriptions").fetchone()[0]
    other = app.test_client()
    other.post("/register", data={"email": "b@example.com", "password": "longenough"})
    other.post("/account/repeat", data={"sub_id": sid, "action": "cancel"})
    assert db.execute("SELECT status FROM user_subscriptions").fetchone()[0] == "active"


def test_clinic_sees_repeat_subscribers_in_analytics(app, client, db):
    client.post("/register", data={"email": "s@example.com", "password": "longenough"})
    client.post("/clinic/voorbeeld-huidcentrum/repeat", data={"treatment_id": "5", "interval_weeks": "6"})
    clinic = app.test_client()
    clinic.post("/clinic-login", data={"email": "kliniek2@example.com", "password": "demo-password"})
    html = clinic.get("/manage/2/analytics").get_data(as_text=True)
    assert "Actieve herhaalabonnementen" in html and "<td>Microneedling gezicht</td><td>1</td>" in html

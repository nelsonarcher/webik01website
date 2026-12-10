"""Ticket 1205154515257705 - reviews with email only + invite 2 weeks after appointment."""
from conftest import set_now

from cosmediate import logic


def login_clinic(client, n=1):
    client.post("/clinic-login", data={"email": f"kliniek{n}@example.com", "password": "demo-password"})


def test_review_with_email_only_goes_to_queue(client, db):
    r = client.post("/clinic/demo-kliniek-amstel/review",
                    data={"email": "r@example.com", "rating": "4", "body": "Fijne behandeling en goede uitleg."},
                    follow_redirects=True)
    assert "Na controle" in r.get_data(as_text=True)
    rv = db.execute("SELECT * FROM reviews WHERE email='r@example.com'").fetchone()
    assert rv["status"] == "pending" and rv["rating"] == 4 and rv["verified"] == 0
    # not public until approved
    assert "Fijne behandeling" not in client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)


def test_review_validation(client, db):
    client.post("/clinic/demo-kliniek-amstel/review", data={"email": "bad", "rating": "4", "body": "x" * 20})
    client.post("/clinic/demo-kliniek-amstel/review", data={"email": "a@example.com", "rating": "9"})
    assert db.execute("SELECT COUNT(*) FROM reviews WHERE status='pending'").fetchone()[0] == 0


def test_invite_scheduled_14_days_after_appointment_and_sent(app, client, db):
    set_now(app, "2026-01-01 10:00:00")
    client.post("/clinic/demo-kliniek-amstel/request", data={"name": "K", "email": "k@example.com"})
    aid = db.execute("SELECT id FROM appointments").fetchone()[0]
    login_clinic(client)
    client.post(f"/manage/1/appointments/{aid}", data={"status": "confirmed",
                                                       "appointment_at": "2026-01-05T14:30"})
    job = db.execute("SELECT * FROM jobs WHERE kind='review_invite'").fetchone()
    assert job["run_at"] == "2026-01-19 14:30:00" and job["status"] == "pending"
    # rescheduling moves the same job (idempotent)
    client.post(f"/manage/1/appointments/{aid}", data={"status": "completed",
                                                       "appointment_at": "2026-01-06T09:00"})
    jobs = db.execute("SELECT * FROM jobs WHERE kind='review_invite'").fetchall()
    assert len(jobs) == 1 and jobs[0]["run_at"] == "2026-01-20 09:00:00"
    with app.app_context():
        set_now(app, "2026-01-19 23:00:00")
        logic.run_due_jobs("http://test")
        assert db.execute("SELECT status FROM jobs WHERE kind='review_invite'").fetchone()[0] == "pending"
        set_now(app, "2026-01-20 09:00:00")
        logic.run_due_jobs("http://test")
        assert db.execute("SELECT status FROM jobs WHERE kind='review_invite'").fetchone()[0] == "done"
    mail = db.execute("SELECT * FROM outbox WHERE to_email='k@example.com'").fetchone()
    assert "/review/invite/" in mail["body"]
    token = mail["body"].rsplit("/", 1)[-1]
    # invite link: verified review without typing email
    assert client.get(f"/review/invite/{token}").status_code == 200
    client.post(f"/review/invite/{token}", data={"rating": "5", "body": "Super resultaat, zeer professioneel!"})
    rv = db.execute("SELECT * FROM reviews WHERE email='k@example.com'").fetchone()
    assert rv["verified"] == 1 and rv["appointment_id"] == aid
    assert db.execute("SELECT used FROM review_invites").fetchone()[0] == 1
    r = client.post(f"/review/invite/{token}", data={"rating": "1", "body": "again again again"})
    assert r.status_code == 302
    assert db.execute("SELECT COUNT(*) FROM reviews WHERE email='k@example.com'").fetchone()[0] == 1


def test_cancel_cancels_invite(app, client, db):
    client.post("/clinic/demo-kliniek-amstel/request", data={"name": "K", "email": "k@example.com"})
    aid = db.execute("SELECT id FROM appointments").fetchone()[0]
    login_clinic(client)
    client.post(f"/manage/1/appointments/{aid}", data={"status": "confirmed", "appointment_at": "2026-01-05T14:30"})
    client.post(f"/manage/1/appointments/{aid}", data={"status": "cancelled"})
    assert {r[0] for r in db.execute("SELECT status FROM jobs")} == {"cancelled"}


def test_admin_runs_jobs_via_ui(app, admin, db):
    with app.app_context():
        from datetime import datetime
        logic.enqueue("unknown_kind", {}, datetime(2020, 1, 1))
    admin.post("/admin/jobs")
    j = db.execute("SELECT * FROM jobs").fetchone()
    assert j["status"] == "failed" and "unknown" in j["error"]
    assert admin.get("/admin/jobs").status_code == 200

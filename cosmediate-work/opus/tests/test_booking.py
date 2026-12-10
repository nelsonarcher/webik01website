"""Ticket 1205154515286766 - basic appointment slots and scheduling."""
from conftest import set_now


def login_clinic(client, n=1):
    client.post("/clinic-login", data={"email": f"kliniek{n}@example.com", "password": "demo-password"})


def test_clinic_creates_slots(app, client, db):
    set_now(app, "2026-03-01 08:00:00")
    login_clinic(client)
    client.post("/manage/1/slots", data={"start_at": "2026-03-02T09:00", "count": "3",
                                         "duration_min": "45", "doctor_id": "1"})
    rows = db.execute("SELECT start_at, doctor_id FROM slots WHERE clinic_id=1 ORDER BY start_at").fetchall()
    assert [r[0] for r in rows] == ["2026-03-02 09:00:00", "2026-03-02 09:45:00", "2026-03-02 10:30:00"]
    html = client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    assert "2026-03-02 09:45" in html


def test_book_slot_flow(app, client, db):
    set_now(app, "2026-03-01 08:00:00")
    db.execute("INSERT INTO slots (id, clinic_id, doctor_id, start_at) VALUES (100, 1, 1, '2026-03-02 09:00:00')")
    db.commit()
    assert db.execute("SELECT uses_booking FROM clinics WHERE id=1").fetchone()[0] == 0
    r = client.post("/slots/100/book", data={"name": "B", "email": "b@example.com", "treatment_id": "1"},
                    follow_redirects=True)
    assert "Geboekt" in r.get_data(as_text=True)
    a = db.execute("SELECT * FROM appointments").fetchone()
    assert a["status"] == "confirmed" and a["appointment_at"] == "2026-03-02 09:00:00" and a["slot_id"] == 100
    assert db.execute("SELECT booked FROM slots WHERE id=100").fetchone()[0] == 1
    # tier 1 clinic becomes billable when booking is used
    assert db.execute("SELECT uses_booking FROM clinics WHERE id=1").fetchone()[0] == 1
    # review invite scheduled 14 days later
    assert db.execute("SELECT run_at FROM jobs WHERE kind='review_invite'").fetchone()[0] == "2026-03-16 09:00:00"
    # double booking prevented
    other = app.test_client()
    r = other.post("/slots/100/book", data={"name": "C", "email": "c@example.com"}, follow_redirects=True)
    assert "al geboekt" in r.get_data(as_text=True)
    assert db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 1


def test_cancel_frees_slot(app, client, db):
    set_now(app, "2026-03-01 08:00:00")
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (101, 1, '2026-03-02 09:00:00')")
    db.commit()
    client.post("/slots/101/book", data={"name": "B", "email": "b@example.com"})
    aid = db.execute("SELECT id FROM appointments").fetchone()[0]
    login_clinic(client)
    client.post(f"/manage/1/appointments/{aid}", data={"status": "cancelled"})
    assert db.execute("SELECT booked FROM slots WHERE id=101").fetchone()[0] == 0
    assert {r[0] for r in db.execute("SELECT status FROM jobs")} == {"cancelled"}


def test_past_slots_hidden_and_other_clinic_forbidden(app, client, db):
    set_now(app, "2026-03-05 08:00:00")
    db.execute("INSERT INTO slots (clinic_id, start_at) VALUES (1, '2026-03-02 09:00:00')")
    db.commit()
    assert "2026-03-02 09:00" not in client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    login_clinic(client, 2)
    assert client.post("/manage/1/slots", data={"start_at": "2026-03-06T09:00"}).status_code == 403


def test_overlapping_slots_skipped(app, client, db):
    set_now(app, "2026-03-01 08:00:00")
    login_clinic(client)
    client.post("/manage/1/slots", data={"start_at": "2026-03-02T09:00", "count": "2", "duration_min": "30",
                                         "doctor_id": "1"})
    client.post("/manage/1/slots", data={"start_at": "2026-03-02T09:15", "count": "3", "duration_min": "30",
                                         "doctor_id": "1"})
    starts = [r[0] for r in db.execute("SELECT start_at FROM slots WHERE clinic_id=1 ORDER BY start_at")]
    # 09:15 and 09:45 overlap existing 09:00/09:30; 10:15 is free
    assert starts == ["2026-03-02 09:00:00", "2026-03-02 09:30:00", "2026-03-02 10:15:00"]
    # a different doctor may have parallel slots
    client.post("/manage/1/doctors", data={"name": "Dr. Parallel"})
    did = db.execute("SELECT id FROM doctors WHERE name='Dr. Parallel'").fetchone()[0]
    client.post("/manage/1/slots", data={"start_at": "2026-03-02T09:00", "count": "1", "doctor_id": str(did)})
    assert db.execute("SELECT COUNT(*) FROM slots WHERE clinic_id=1").fetchone()[0] == 4


def test_confirmation_mail_and_customer_cancel(app, client, db):
    set_now(app, "2026-03-01 08:00:00")
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (200, 1, '2026-03-05 09:00:00')")
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (201, 1, '2026-03-01 20:00:00')")
    db.commit()
    client.post("/slots/200/book", data={"name": "B", "email": "b@example.com"})
    mail = db.execute("SELECT body FROM outbox WHERE to_email='b@example.com'").fetchone()[0]
    token = mail.rsplit("/", 1)[-1]
    assert db.execute("SELECT COUNT(*) FROM outbox WHERE to_email='kliniek1@example.com'").fetchone()[0] == 1
    assert "confirmed" in client.get(f"/appointment/{token}").get_data(as_text=True)
    r = client.post(f"/appointment/{token}", follow_redirects=True)
    assert "geannuleerd" in r.get_data(as_text=True)
    assert db.execute("SELECT booked FROM slots WHERE id=200").fetchone()[0] == 0
    assert {r[0] for r in db.execute("SELECT status FROM jobs")} == {"cancelled"}
    # within 24h: customer cannot cancel
    client.post("/slots/201/book", data={"name": "C", "email": "c@example.com"})
    token2 = db.execute("SELECT manage_token FROM appointments WHERE email='c@example.com'").fetchone()[0]
    r = client.post(f"/appointment/{token2}", follow_redirects=True)
    assert "24 uur" in r.get_data(as_text=True)
    assert db.execute("SELECT status FROM appointments WHERE email='c@example.com'").fetchone()[0] == "confirmed"
    assert client.get("/appointment/nonexistent").status_code == 404


def test_reminder_24h_before(app, client, db):
    from cosmediate import logic
    set_now(app, "2026-03-01 08:00:00")
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (300, 1, '2026-03-04 09:00:00')")
    db.commit()
    client.post("/slots/300/book", data={"name": "R", "email": "r@example.com"})
    job = db.execute("SELECT * FROM jobs WHERE kind='appointment_reminder'").fetchone()
    assert job["run_at"] == "2026-03-03 09:00:00"
    with app.app_context():
        set_now(app, "2026-03-03 09:00:00")
        assert logic.run_due_jobs("http://test") == 1
    subj = [r[0] for r in db.execute("SELECT subject FROM outbox WHERE to_email='r@example.com'")]
    assert any(x.startswith("Herinnering") for x in subj)


def test_weekly_recurring_slots(app, client, db):
    set_now(app, "2026-03-01 08:00:00")
    login_clinic(client)
    client.post("/manage/1/slots", data={"start_at": "2026-03-02T09:00", "count": "2", "duration_min": "30",
                                         "repeat_weeks": "3"})
    starts = [r[0] for r in db.execute("SELECT start_at FROM slots WHERE clinic_id=1 ORDER BY start_at")]
    assert starts == ["2026-03-02 09:00:00", "2026-03-02 09:30:00", "2026-03-09 09:00:00",
                      "2026-03-09 09:30:00", "2026-03-16 09:00:00", "2026-03-16 09:30:00"]


def test_cannot_book_past_slot(app, client, db):
    set_now(app, "2026-03-05 08:00:00")
    db.execute("INSERT INTO slots (id, clinic_id, start_at) VALUES (400, 1, '2026-03-02 09:00:00')")
    db.commit()
    r = client.post("/slots/400/book", data={"name": "P", "email": "p@example.com"}, follow_redirects=True)
    assert "verleden" in r.get_data(as_text=True)
    assert db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 0

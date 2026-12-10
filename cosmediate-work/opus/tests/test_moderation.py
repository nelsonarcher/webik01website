"""Ticket 1205154323826022 - moderation queue + abuse heuristics."""
from cosmediate import logic


def flags(app, **kw):
    args = dict(clinic_id=1, email="ok@example.com", rating=4,
                body="Een normale review van redelijke lengte.", ip="1.2.3.4")
    args.update(kw)
    with app.test_request_context():
        return logic.abuse_flags(**args)


def test_heuristics(app):
    assert flags(app) == []
    assert "contains_link" in flags(app, body="Kijk op https://spam.example.com voor meer info")
    assert "banned_word" in flags(app, body="Deze kliniek is echt een scam, blijf weg!!")
    assert "shouting" in flags(app, body="SLECHTSTE KLINIEK OOIT NOOIT MEER")
    assert "too_short" in flags(app, body="ok")
    assert "repeated_chars" in flags(app, body="Geweldiggggggg resultaat echt waar")
    assert "disposable_email" in flags(app, email="x@mailinator.com")
    assert "duplicate_email" in flags(app, email="reviewer0@example.com")  # seeded approved review
    assert "extreme_low_effort" in flags(app, rating=1, body="Slecht, echt slecht.")


def test_ip_burst_auto_rejects(app, client, db):
    for i in range(4):
        client.post("/clinic/testkliniek-maas/review",
                    data={"email": f"u{i}@example.com", "rating": "3", "body": "Gemiddelde ervaring gehad hier."})
    statuses = [r[0] for r in db.execute("SELECT status FROM reviews WHERE clinic_id=3 ORDER BY id")]
    assert statuses == ["pending", "pending", "pending", "rejected"]
    assert "ip_burst" in db.execute("SELECT reject_reason FROM reviews WHERE clinic_id=3 ORDER BY id DESC").fetchone()[0]


def test_banned_word_auto_rejected(client, db):
    client.post("/clinic/testkliniek-maas/review",
                data={"email": "x@example.com", "rating": "1", "body": "Oplichter! Nooit doen deze kliniek."})
    assert db.execute("SELECT status FROM reviews WHERE email='x@example.com'").fetchone()[0] == "rejected"


def test_admin_queue_approve_reject(admin, client, db):
    client.post("/clinic/testkliniek-maas/review",
                data={"email": "a@example.com", "rating": "5", "body": "Uitstekende zorg en nazorg gehad."})
    client.post("/clinic/testkliniek-maas/review",
                data={"email": "b@example.com", "rating": "2", "body": "Kijk www.concurrent.example voor beter"})
    html = admin.get("/admin/reviews").get_data(as_text=True)
    assert "Uitstekende zorg" in html and "contains_link" in html
    # flagged reviews are listed first
    assert html.index("concurrent") < html.index("Uitstekende zorg")
    a = db.execute("SELECT id FROM reviews WHERE email='a@example.com'").fetchone()[0]
    b = db.execute("SELECT id FROM reviews WHERE email='b@example.com'").fetchone()[0]
    admin.post(f"/admin/reviews/{a}", data={"action": "approve"})
    admin.post(f"/admin/reviews/{b}", data={"action": "reject", "reason": "reclame"})
    assert db.execute("SELECT status FROM reviews WHERE id=?", (a,)).fetchone()[0] == "approved"
    row = db.execute("SELECT status, reject_reason FROM reviews WHERE id=?", (b,)).fetchone()
    assert tuple(row) == ("rejected", "reclame")
    public = client.get("/clinic/testkliniek-maas").get_data(as_text=True)
    assert "Uitstekende zorg" in public and "concurrent" not in public
    assert admin.post(f"/admin/reviews/{a}", data={"action": "nuke"}).status_code == 400


def test_moderation_requires_admin(client):
    assert client.post("/admin/reviews/1", data={"action": "approve"}).status_code == 302


def test_user_reports_send_review_back_to_queue(app, db):
    rid = db.execute("SELECT id FROM reviews WHERE status='approved' LIMIT 1").fetchone()[0]
    clients = [app.test_client() for _ in range(3)]
    clients[0].post(f"/reviews/{rid}/report")
    clients[0].post(f"/reviews/{rid}/report")  # same visitor counted once
    assert db.execute("SELECT report_count, status FROM reviews WHERE id=?", (rid,)).fetchone()[:] == (1, "approved")
    clients[1].post(f"/reviews/{rid}/report")
    clients[2].post(f"/reviews/{rid}/report")
    row = db.execute("SELECT report_count, status, flags FROM reviews WHERE id=?", (rid,)).fetchone()
    assert row["status"] == "pending" and "user_reports" in row["flags"]


def test_clinic_right_of_reply(client, db):
    client.post("/clinic-login", data={"email": "kliniek1@example.com", "password": "demo-password"})
    rid = db.execute("SELECT id FROM reviews WHERE clinic_id=1 AND status='approved'").fetchone()[0]
    client.post(f"/manage/1/reviews/{rid}/reply", data={"reply": "Dank voor uw feedback!"})
    assert "Dank voor uw feedback!" in client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    other = db.execute("SELECT id FROM reviews WHERE clinic_id=2").fetchone()[0]
    assert client.post(f"/manage/2/reviews/{other}/reply", data={"reply": "x"}).status_code == 403
    client.post(f"/manage/1/reviews/{other}/reply", data={"reply": "hijack"})  # review of another clinic
    assert db.execute("SELECT clinic_reply FROM reviews WHERE id=?", (other,)).fetchone()[0] == ""

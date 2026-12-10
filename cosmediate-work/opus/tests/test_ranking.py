"""Ticket 1205154515257699 - ranking by reviews and clicks + paid featured flag."""
from cosmediate import logic


def order(client):
    html = client.get("/").get_data(as_text=True)
    names = ["Demo Kliniek Amstel", "Voorbeeld Huidcentrum", "Testkliniek Maas"]
    return sorted(names, key=html.index)


def test_rank_score_properties():
    assert logic.rank_score(0, None, 0) == logic.PRIOR_MEAN
    assert logic.rank_score(10, 5, 0) > logic.rank_score(1, 5, 0)  # more evidence wins
    assert logic.rank_score(5, 4, 100) > logic.rank_score(5, 4, 0)
    assert logic.rank_score(20, 2, 0) < logic.PRIOR_MEAN


def test_featured_pinned_first(client, db):
    assert order(client)[0] == "Voorbeeld Huidcentrum"  # seeded as featured
    db.execute("UPDATE clinics SET featured=0")
    db.commit()
    assert order(client)[0] == "Demo Kliniek Amstel"  # best reviews organically


def test_clicks_raise_rank(client, db):
    db.execute("UPDATE clinics SET featured=0")
    db.commit()
    assert order(client)[-1] == "Testkliniek Maas"
    for _ in range(30):
        client.get("/go/request?clinic=3")  # same visitor: counts once per day
    assert order(client)[0] != "Testkliniek Maas"
    for _ in range(30):
        client.application.test_client().get("/go/request?clinic=3")  # 30 distinct visitors
    assert order(client)[0] == "Testkliniek Maas"


def test_only_approved_reviews_count(app, client, db):
    db.execute("UPDATE clinics SET featured=0")
    for i in range(10):
        db.execute("INSERT INTO reviews (clinic_id, email, rating, body, status) VALUES (3,?,5,'x','pending')",
                   (f"p{i}@example.com",))
    db.commit()
    assert order(client)[-1] == "Testkliniek Maas"
    db.execute("UPDATE reviews SET status='approved' WHERE clinic_id=3")
    db.commit()
    assert order(client)[0] == "Testkliniek Maas"


def test_admin_sets_featured(admin, db):
    admin.post("/admin/clinic/3", data={"tier": "3", "billing_model": "pay_per_customer", "featured": "1"})
    assert db.execute("SELECT featured FROM clinics WHERE id=3").fetchone()[0] == 1


def test_doctor_ranking_by_book_clicks(client):
    html = client.get("/doctors").get_data(as_text=True)
    assert "Dr. A. Voorbeeld" in html and "Dr. C. Test" in html
    for _ in range(5):
        client.application.test_client().get("/go/book?clinic=3&doctor=3")
    html = client.get("/doctors").get_data(as_text=True)
    assert html.index("Dr. C. Test") < html.index("Dr. A. Voorbeeld")
    assert "Dr. B. Demo" not in client.get("/doctors?q=Lichaam").get_data(as_text=True)


def test_clinic_dashboard_shows_stats(client):
    client.post("/clinic-login", data={"email": "kliniek1@example.com", "password": "demo-password"})
    client.get("/go/request?clinic=1")
    html = client.get("/manage/1").get_data(as_text=True)
    assert "rankingscore" in html and "CTA-clicks (30d): <strong>1</strong>" in html


def test_featured_expires(app, admin, client, db):
    from conftest import set_now
    set_now(app, "2026-06-01 12:00:00")
    admin.post("/admin/clinic/2", data={"tier": "2", "billing_model": "subscription", "featured": "1",
                                        "featured_until": "2026-06-30"})
    assert order(client)[0] == "Voorbeeld Huidcentrum"
    set_now(app, "2026-07-01 00:00:00")
    assert order(client)[0] == "Demo Kliniek Amstel"
    assert "Uitgelicht" not in client.get("/clinic/voorbeeld-huidcentrum").get_data(as_text=True)

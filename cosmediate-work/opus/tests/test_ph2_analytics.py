"""Ticket 1205154256420907 - per-clinic analytics dashboard, gated to paid tiers / add-on."""


def login(client, n):
    client.post("/clinic-login", data={"email": f"kliniek{n}@example.com", "password": "demo-password"})


def test_tier1_sees_upsell(client):
    login(client, 1)  # tier 1, no add-on
    r = client.get("/manage/1/analytics")
    assert r.status_code == 402 and "Activeer analytics" in r.get_data(as_text=True)


def test_paid_tier_sees_dashboard(app, client, db):
    visitor = app.test_client()
    visitor.get("/clinic/voorbeeld-huidcentrum?utm_source=instagram")
    visitor.get("/clinic/voorbeeld-huidcentrum")
    app.test_client().get("/clinic/voorbeeld-huidcentrum", headers={"Referer": "https://www.google.com/"})
    visitor.get("/go/request?clinic=2")
    visitor.post("/clinic/voorbeeld-huidcentrum/request",
                 data={"name": "A", "email": "a@example.com", "treatment_id": "4"})
    login(client, 2)  # tier 2
    client.get("/clinic/voorbeeld-huidcentrum")  # own view not counted
    html = client.get("/manage/2/analytics").get_data(as_text=True)
    assert '<strong class="kpi-views">3</strong>' in html
    assert '<strong class="kpi-conv">1</strong>' in html and "50.0%" in html
    assert "Laser pigmentvlekken" in html and "instagram" in html and "ref:www.google.com" in html
    assert client.get("/manage/2/analytics?days=7").status_code == 200


def test_addon_unlocks_and_access_control(app, client, db):
    login(client, 1)
    assert client.get("/manage/2/analytics").status_code == 403
    db.execute("UPDATE clinics SET analytics_addon=1 WHERE id=1")
    db.commit()
    assert client.get("/manage/1/analytics").status_code == 200


def test_admin_always_allowed(admin):
    assert admin.get("/manage/1/analytics").status_code == 200


def test_rank_position_and_csv(client):
    login(client, 2)  # featured -> position 1
    html = client.get("/manage/2/analytics").get_data(as_text=True)
    assert '<strong class="kpi-rank">1</strong> van 3' in html
    r = client.get("/manage/2/analytics.csv?days=7")
    assert r.mimetype == "text/csv" and r.get_data(as_text=True).startswith("metric,value\nviews,")
    login(client, 1)
    assert client.get("/manage/1/analytics.csv").status_code == 402

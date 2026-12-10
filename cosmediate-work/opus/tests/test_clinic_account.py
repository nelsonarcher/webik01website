"""Ticket 1205154513158865 - clinic account, services, treatment admin, support."""


def register(client, email="nieuw@example.com", tier="1", billing="free"):
    return client.post("/clinic-register", data={
        "name": "Nieuwe Kliniek", "email": email, "password": "geheim123", "city": "Leiden",
        "tier": tier, "billing_model": billing}, follow_redirects=True)


def test_register_and_login(client, db):
    r = register(client)
    assert "Beheer: Nieuwe Kliniek" in r.get_data(as_text=True)
    c = db.execute("SELECT * FROM clinics WHERE email='nieuw@example.com'").fetchone()
    assert c["slug"] == "nieuwe-kliniek" and c["tier"] == 1 and c["password_hash"] != "geheim123"
    client.get("/logout")
    r = client.post("/clinic-login", data={"email": "nieuw@example.com", "password": "geheim123"},
                    follow_redirects=True)
    assert "Beheer: Nieuwe Kliniek" in r.get_data(as_text=True)


def test_register_rejects_invalid_tier_combo_and_duplicates(client, db):
    register(client, tier="2", billing="free")
    assert db.execute("SELECT COUNT(*) FROM clinics WHERE email='nieuw@example.com'").fetchone()[0] == 0
    register(client, email="kliniek1@example.com")
    assert db.execute("SELECT COUNT(*) FROM clinics WHERE email='kliniek1@example.com'").fetchone()[0] == 1


def test_profile_groups_services_and_subservices(client):
    html = client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    assert "Injectables" in html and "Lipfillers" in html and "Lipfiller 1ml" in html
    assert "€ 299,00" in html and "Huidbehandelingen" in html


def test_clinic_manages_treatments(client, db):
    register(client)
    cid = db.execute("SELECT id FROM clinics WHERE email='nieuw@example.com'").fetchone()[0]
    sub = db.execute("SELECT id FROM services WHERE name='Botox'").fetchone()[0]
    client.post(f"/manage/{cid}/treatments", data={
        "name": "Botox kraaienpootjes", "service_id": sub, "description": "Rond de ogen",
        "image_url": "https://example.com/img.jpg", "price": "149,50"})
    t = db.execute("SELECT * FROM treatments WHERE clinic_id=?", (cid,)).fetchone()
    assert t["price_cents"] == 14950 and t["image_url"].endswith("img.jpg") and t["service_id"] == sub
    client.post(f"/manage/{cid}/treatments/{t['id']}", data={"name": "Botox ogen", "price": "",
                                                              "image_url": "", "active": "1"})
    t = db.execute("SELECT * FROM treatments WHERE id=?", (t["id"],)).fetchone()
    assert t["name"] == "Botox ogen" and t["price_cents"] is None
    client.post(f"/manage/{cid}/treatments", data={"name": "Bad", "image_url": "javascript:alert(1)"})
    assert db.execute("SELECT COUNT(*) FROM treatments WHERE name='Bad'").fetchone()[0] == 0
    client.post(f"/manage/{cid}/treatments/{t['id']}", data={"delete": "1"})
    assert db.execute("SELECT COUNT(*) FROM treatments WHERE clinic_id=?", (cid,)).fetchone()[0] == 0


def test_clinic_cannot_manage_other_clinic(client):
    register(client)
    assert client.get("/manage/1").status_code == 403
    assert client.post("/manage/1/treatments", data={"name": "x"}).status_code == 403


def test_admin_can_manage_any_clinic(admin, db):
    assert admin.get("/manage/1").status_code == 200
    admin.post("/manage/1/treatments", data={"name": "Admin treatment", "price": "10"})
    assert db.execute("SELECT clinic_id FROM treatments WHERE name='Admin treatment'").fetchone()[0] == 1


def test_contact_support(client, db):
    register(client)
    assert "Contact support" in client.get("/dashboard", follow_redirects=True).get_data(as_text=True)
    client.post("/support", data={"subject": "Hulp", "message": "Hoe voeg ik foto's toe?"})
    s = db.execute("SELECT * FROM support_requests").fetchone()
    assert s["email"] == "nieuw@example.com" and s["clinic_id"] is not None
    assert db.execute("SELECT COUNT(*) FROM outbox WHERE subject LIKE 'Supportverzoek%'").fetchone()[0] == 1


def test_website_must_be_http(client, db):
    client.post("/clinic-register", data={"name": "XSS Kliniek", "email": "xss@example.com",
                                          "password": "geheim123", "tier": "1", "billing_model": "free",
                                          "website": "javascript:alert(1)"})
    assert db.execute("SELECT website FROM clinics WHERE email='xss@example.com'").fetchone()[0] == ""


def test_admin_closes_support(admin, db):
    admin.post("/support", data={"email": "s@example.com", "message": "help"})
    sid = db.execute("SELECT id FROM support_requests").fetchone()[0]
    admin.post(f"/admin/support/{sid}/close")
    assert db.execute("SELECT status FROM support_requests").fetchone()[0] == "closed"


def test_clinic_team_members(app, client, db):
    client.post("/clinic-login", data={"email": "kliniek1@example.com", "password": "demo-password"})
    client.post("/manage/1/team", data={"email": "staff@example.com", "password": "geheim123", "role": "staff"})
    client.post("/manage/1/team", data={"email": "kliniek2@example.com", "password": "geheim123"})  # taken
    assert db.execute("SELECT COUNT(*) FROM clinic_users").fetchone()[0] == 1
    staff = app.test_client()
    staff.post("/clinic-login", data={"email": "staff@example.com", "password": "geheim123"})
    # staff can manage treatments but not the team, and not other clinics
    staff.post("/manage/1/treatments", data={"name": "Door staff"})
    assert db.execute("SELECT clinic_id FROM treatments WHERE name='Door staff'").fetchone()[0] == 1
    assert staff.post("/manage/1/team", data={"email": "x@example.com", "password": "geheim123"}).status_code == 403
    assert "Team (beheerders)" not in staff.get("/manage/1").get_data(as_text=True)
    assert staff.get("/manage/2").status_code == 403
    uid = db.execute("SELECT id FROM clinic_users").fetchone()[0]
    client.post(f"/manage/1/team/{uid}/delete")
    assert db.execute("SELECT COUNT(*) FROM clinic_users").fetchone()[0] == 0
    assert staff.get("/manage/1").status_code == 403  # removed member loses access immediately

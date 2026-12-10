"""Ticket 1205173239196828 - doctor accounts, clinics, certificates, book CTA clicks."""


def login_clinic(client, n=1):
    client.post("/clinic-login", data={"email": f"kliniek{n}@example.com", "password": "demo-password"})


def test_doctor_profile_shows_clinics_and_certificates(client):
    html = client.get("/doctor/dr-a-voorbeeld").get_data(as_text=True)
    assert "NVCG" in html and "KNMG Cosmetisch arts" in html
    assert "Demo Kliniek Amstel" in html and "Voorbeeld Huidcentrum" in html  # linked to 2 clinics
    assert "/go/book?" in html


def test_book_cta_tracks_click(client, db):
    r = client.get("/go/book?clinic=1&doctor=1&page=/doctor/dr-a-voorbeeld")
    assert r.status_code == 302 and "/clinic/demo-kliniek-amstel" in r.headers["Location"]
    k = db.execute("SELECT * FROM clicks").fetchone()
    assert k["cta"] == "book" and k["doctor_id"] == 1 and k["clinic_id"] == 1 and k["cookie_id"]
    assert "1 keer" in client.get("/doctor/dr-a-voorbeeld").get_data(as_text=True)


def test_clinic_adds_doctor_with_certificates_and_links_existing(client, db):
    login_clinic(client, 3)
    client.post("/manage/3/doctors", data={"name": "Dr. Nieuw", "expertise": "Fillers",
                                           "certificates": "NVCG, BIG"})
    d = db.execute("SELECT * FROM doctors WHERE name='Dr. Nieuw'").fetchone()
    certs = {r[0] for r in db.execute("SELECT name FROM certificates WHERE doctor_id=?", (d["id"],))}
    assert certs == {"NVCG", "BIG"}
    client.post("/manage/3/doctors", data={"existing_slug": "dr-b-demo"})
    linked = db.execute("SELECT COUNT(*) FROM doctor_clinics WHERE doctor_id=2").fetchone()[0]
    assert linked == 2  # now at clinic 2 and 3
    client.post(f"/manage/3/doctors/{d['id']}/certificates", data={"name": "NVCG Fillers", "year": "2024"})
    assert db.execute("SELECT year FROM certificates WHERE name='NVCG Fillers'").fetchone()[0] == 2024
    # cannot add certificate to a doctor not linked to own clinic
    assert client.post("/manage/3/doctors/1/certificates", data={"name": "x"}).status_code == 403
    client.post("/manage/3/doctors/2/unlink")
    assert db.execute("SELECT COUNT(*) FROM doctor_clinics WHERE doctor_id=2").fetchone()[0] == 1


def test_go_rejects_open_redirect(client):
    r = client.get("/go/book?to=//evil.example.com")
    assert "evil" not in r.headers["Location"]
    r = client.get("/go/request?to=/clinic/demo-kliniek-amstel")
    assert r.headers["Location"].endswith("/clinic/demo-kliniek-amstel")
    assert client.get("/go/book?clinic=999").status_code == 404


def test_doctor_self_registration_and_clinic_approval(client, db):
    r = client.post("/doctor-register", data={"name": "Dr. Eigen Account", "email": "arts@example.com",
                                              "password": "geheim123", "expertise": "Botox"},
                    follow_redirects=True)
    assert "Dr. Eigen Account" in r.get_data(as_text=True)
    did = db.execute("SELECT id FROM doctors WHERE email='arts@example.com'").fetchone()[0]
    client.post("/doctor-dashboard", data={"action": "add_cert", "name": "NVCG", "year": "2022"})
    client.post("/doctor-dashboard", data={"action": "profile", "name": "Dr. Eigen Account",
                                           "expertise": "Botox & fillers", "bio": "Demo"})
    assert db.execute("SELECT expertise FROM doctors WHERE id=?", (did,)).fetchone()[0] == "Botox & fillers"
    client.post("/doctor-dashboard", data={"action": "request_link", "clinic_id": "1"})
    client.post("/doctor-dashboard", data={"action": "request_link", "clinic_id": "2"})
    # not public until clinic approves
    assert "Dr. Eigen Account" not in client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)
    client.get("/logout")
    # other clinic cannot approve a request for clinic 1
    login_clinic(client, 2)
    assert client.post(f"/manage/1/link-requests/{did}", data={"action": "approve"}).status_code == 403
    client.post(f"/manage/2/link-requests/{did}", data={"action": "reject"})
    client.get("/logout")
    login_clinic(client, 1)
    assert "Koppelverzoek van" in client.get("/manage/1").get_data(as_text=True)
    client.post(f"/manage/1/link-requests/{did}", data={"action": "approve"})
    links = {r[0] for r in db.execute("SELECT clinic_id FROM doctor_clinics WHERE doctor_id=?", (did,))}
    assert links == {1}
    assert db.execute("SELECT COUNT(*) FROM doctor_link_requests").fetchone()[0] == 0
    html = client.get("/doctor/dr-eigen-account").get_data(as_text=True)
    assert "NVCG" in html and "Demo Kliniek Amstel" in html


def test_doctor_login(client):
    client.post("/doctor-register", data={"name": "Dr. L", "email": "l@example.com", "password": "geheim123"})
    client.get("/logout")
    assert client.get("/doctor-dashboard").status_code == 302
    assert client.post("/doctor-login", data={"email": "l@example.com", "password": "fout"}).status_code == 200
    r = client.post("/doctor-login", data={"email": "l@example.com", "password": "geheim123"})
    assert r.headers["Location"].endswith("/doctor-dashboard")
    assert client.get("/doctor-dashboard").status_code == 200

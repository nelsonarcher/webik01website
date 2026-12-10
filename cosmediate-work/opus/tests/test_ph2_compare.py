"""Ticket 1205154509100538 - compare clinics side by side."""


def test_compare_two_clinics(client):
    html = client.get("/compare?c=1&c=2").get_data(as_text=True)
    for s in ("Demo Kliniek Amstel", "Voorbeeld Huidcentrum", "Injectables", "Huidbehandelingen",
              "€ 125,00 - € 299,00", "4.5 / 5", "Dr. A. Voorbeeld", "KNMG Cosmetisch arts", "Uitgelicht"):
        assert s in html, s
    assert "/go/book?" in html and "clinic=1" in html and "clinic=2" in html


def test_compare_book_cta_tracks_and_redirects(client, db):
    r = client.get("/go/book?clinic=2&to=/clinic/voorbeeld-huidcentrum%23request&page=/compare")
    assert r.status_code == 302 and "/clinic/voorbeeld-huidcentrum" in r.headers["Location"]
    k = db.execute("SELECT cta, clinic_id, page FROM clicks").fetchone()
    assert tuple(k) == ("book", 2, "/compare")


def test_compare_requires_two_distinct(client):
    html = client.get("/compare?c=1").get_data(as_text=True)
    assert "precies 2" in html and "Prijsrange" not in html
    assert "precies 2" in client.get("/compare?c=1&c=1").get_data(as_text=True)
    assert client.get("/compare").status_code == 200
    assert client.get("/compare?c=1&c=999").status_code == 404


def test_index_has_compare_form(client):
    html = client.get("/").get_data(as_text=True)
    assert 'id="compare-form"' in html and 'form="compare-form" name="c"' in html

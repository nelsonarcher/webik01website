"""Dutch default UI with a simple NL/EN string table."""
from cosmediate.i18n import STRINGS


def test_dutch_is_default(client):
    html = client.get("/").get_data(as_text=True)
    assert '<html lang="nl">' in html and "Vind een cosmetische kliniek" in html and ">EN</a>" in html


def test_switch_to_english_and_remember(client):
    r = client.get("/?lang=en")
    html = r.get_data(as_text=True)
    assert '<html lang="en">' in html and "Find a cosmetic clinic" in html and "Request appointment" in html
    assert "lang=en" in "".join(r.headers.getlist("Set-Cookie"))
    html = client.get("/clinic/demo-kliniek-amstel").get_data(as_text=True)  # remembered via cookie
    assert "Treatments" in html and "Send request" in html
    assert "Vind een" in client.get("/?lang=nl").get_data(as_text=True)


def test_unknown_language_falls_back(client):
    assert "Vind een cosmetische kliniek" in client.get("/?lang=xx").get_data(as_text=True)


def test_string_table_complete():
    for key, entry in STRINGS.items():
        assert entry.get("nl") and entry.get("en"), key

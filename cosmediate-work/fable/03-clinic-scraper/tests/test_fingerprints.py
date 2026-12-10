import pytest

from conftest import load
from cosmediate_scraper import fingerprints as fp

# fixture, page url, expected primary system, expected category, minimum score
CASES = [
    ("salonized_widget.html", "https://huidkliniekvoorbeeld.example/", "salonized", "salon_software", fp.SCORE_EMBED),
    ("treatwell_link.html", "https://beautyskin.example/", "treatwell", "marketplace", fp.SCORE_LINK),
    ("clinicminds_iframe.html", "https://kliniekvoorbeeld.example/afspraak-maken/", "clinicminds", "practice_software", fp.SCORE_EMBED),
    ("calendly_popup.html", "https://drvoorbeeld.example/", "calendly", "generic_scheduler", fp.SCORE_EMBED),
    ("wp_amelia.html", "https://tandartsvoorbeeld.example/", "wp_amelia", "wp_plugin", fp.SCORE_EMBED),
    ("pabau_lazy_iframe.html", "https://aesthetic.example/", "pabau", "practice_software", fp.SCORE_EMBED),
]


@pytest.mark.parametrize("fixture,url,system,category,min_score", CASES)
def test_primary_system(fixture, url, system, category, min_score):
    detections = fp.detect(load(fixture), url)
    assert detections, f"nothing detected in {fixture}"
    assert detections[0].system == system
    assert detections[0].category == category
    assert detections[0].score >= min_score
    assert detections[0].evidence


def test_contact_only_site_is_not_attributed_to_a_vendor():
    html = load("contact_only.html")
    detections = fp.detect(html, "https://praktijkvoorbeeld.example/")
    # "Treatwell" appears in body text only: a weak mention, not a detection.
    assert [d.system for d in detections] == ["treatwell"]
    assert detections[0].score == fp.SCORE_MENTION
    summary = fp.summarise(detections, fp.extract_signals(html).contact_channels)
    assert summary["booking_system"] == "none_detected"
    assert summary["booking_category"] == "contact_only"
    assert summary["booking_other"] == "treatwell"
    assert "phone" in summary["booking_evidence"] and "form" in summary["booking_evidence"]


def test_no_signals_at_all_is_unknown():
    summary = fp.summarise(fp.detect("<html><body><p>Hallo</p></body></html>"), [])
    assert summary["booking_system"] == "none_detected"
    assert summary["booking_category"] == "unknown"


def test_multiple_systems_agenda_software_wins_tie():
    detections = fp.detect(load("multi_system.html"), "https://salonvoorbeeld.example/")
    assert [d.system for d in detections] == ["salonized", "fresha", "treatwell"]
    summary = fp.summarise(detections, [])
    assert summary["booking_system"] == "salonized"
    assert summary["booking_other"] == "fresha;treatwell"


def test_embed_beats_link():
    html = ('<a href="https://www.treatwell.nl/salon/x/">Boek</a>'
            '<iframe src="https://x.clinicminds.com/booking"></iframe>')
    assert fp.detect(html, "https://x.example/")[0].system == "clinicminds"


@pytest.mark.parametrize("url,system", [
    ("https://widget.treatwell.nl/place/123", "treatwell"),
    ("https://salon.salonized.com/widget_bookings/new", "salonized"),
    ("https://www.fresha.com/a/some-clinic", "fresha"),
    ("https://booksy.com/nl-nl/12345_kliniek", "booksy"),
    ("https://widget.onlineafspraken.nl/", "onlineafspraken"),
    ("https://outlook.office365.com/owa/calendar/Kliniek@x.nl/bookings/", "microsoft_bookings"),
    ("https://calendar.app.google/abc", "google_appointments"),
    ("https://www.phorest.com/book/salons/kliniek", "phorest"),
    ("https://app.acuityscheduling.com/schedule.php?owner=1", "acuity"),
])
def test_match_url_known_vendors(url, system):
    sig = fp.match_url(url)
    assert sig is not None and sig.system == system


@pytest.mark.parametrize("url", [
    "https://nottreatwell.nl/",              # host must end at a label boundary
    "https://treatwell.nl.evil.example/",    # vendor name as a subdomain of another site
    "https://example.com/blog/calendly.com",  # vendor name only in the path
    "https://www.instagram.com/kliniek",
    "mailto:info@salonized.com",
])
def test_match_url_rejects_lookalikes(url):
    assert fp.match_url(url) is None


def test_internal_links_are_not_vendor_evidence():
    # A site whose own host contains a vendor-like path must not match itself.
    html = '<a href="/calendly.com-review">Blog</a>'
    assert fp.detect(html, "https://kliniek.example/") == []


def test_signals_extraction():
    s = fp.extract_signals(load("home_with_booking_page.html"), "https://kliniekvoorbeeld.example/")
    assert s.booking_links == ["https://kliniekvoorbeeld.example/afspraak-maken/"]
    s2 = fp.extract_signals(load("calendly_popup.html"), "https://drvoorbeeld.example/")
    assert "whatsapp" in s2.contact_channels
    s3 = fp.extract_signals(load("pabau_lazy_iframe.html"), "https://aesthetic.example/")
    assert "https://connect.pabau.com/bookings.php?compid=1234" in s3.embed_urls


def test_merge_keeps_best_score_across_pages():
    weak = fp.detect("<p>Wij werken met Clinicminds.</p>")
    strong = fp.detect('<iframe src="https://x.clinicminds.com/booking"></iframe>')
    merged = fp.merge([weak, strong])
    assert len(merged) == 1 and merged[0].score == fp.SCORE_EMBED
    assert any(e.startswith("mention:") for e in merged[0].evidence)


def test_signature_names_are_unique_and_patterns_compile():
    import re
    names = [s.system for s in fp.SIGNATURES]
    assert len(names) == len(set(names))
    for s in fp.SIGNATURES:
        assert s.category in fp.CATEGORY_PRIORITY
        for p in s.url_patterns + s.marker_patterns + s.mention_patterns:
            re.compile(p)


def test_salonized_documented_popup_snippet():
    # Pattern from Salonized's help article: loader script plus a custom link to #sz-booking-toggle.
    html = ('<a href="#sz-booking-toggle">Afspraak maken</a>'
            '<script src="https://static-widget.salonized.com/loader.js" data-name="salonized"></script>')
    det = fp.detect(html, "https://salon.example/")[0]
    assert det.system == "salonized" and det.score == fp.SCORE_EMBED
    only_anchor = fp.detect('<a href="#sz-booking-toggle">Boek</a>', "https://salon.example/")[0]
    assert only_anchor.system == "salonized" and only_anchor.score == fp.SCORE_MARKER


def test_treatwell_legacy_wahanda_host():
    assert fp.match_url("https://www.wahanda.com/widget/123").system == "treatwell"

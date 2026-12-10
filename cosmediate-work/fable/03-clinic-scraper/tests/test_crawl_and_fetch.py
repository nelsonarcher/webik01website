import json

from conftest import FIXTURES, load
from cosmediate_scraper import sources
from cosmediate_scraper.crawl import OUTPUT_FIELDS, crawl_site
from cosmediate_scraper.extract import extract_clinic_info, normalise_phone
from cosmediate_scraper.fetcher import FetchResult, PoliteFetcher, RateLimiter
from cosmediate_scraper.sources import Seed


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    def fetch(self, url):
        self.requested.append(url)
        if url not in self.pages:
            return FetchResult(url, 404, error="HTTP 404")
        page = self.pages[url]
        return page if isinstance(page, FetchResult) else FetchResult(url, 200, page)


def test_crawl_follows_internal_booking_page_and_finds_system():
    fetcher = FakeFetcher({
        "https://kliniekvoorbeeld.example/": load("home_with_booking_page.html"),
        "https://kliniekvoorbeeld.example/afspraak-maken/": load("clinicminds_iframe.html"),
    })
    row = crawl_site(Seed("", "https://kliniekvoorbeeld.example/", source="test"), fetcher)
    assert set(row) == set(OUTPUT_FIELDS)
    assert row["status"] == "ok"
    assert row["booking_system"] == "clinicminds"
    assert row["booking_url"].startswith("https://kliniekvoorbeeld.clinicminds.com/")
    assert row["pages_fetched"] == 2
    assert row["name"] == "Kliniek Voorbeeld"
    assert row["kvk_number"] == "87654321"
    assert row["phone"] == "+31101234567"
    assert row["location_count_hint"] == 2
    assert row["categories"].split(";")[0] == "cosmetic_injectables"
    # Only the clinic's own host was requested; the vendor iframe was never fetched.
    assert all(u.startswith("https://kliniekvoorbeeld.example/") for u in fetcher.requested)


def test_crawl_external_booking_link_not_fetched():
    fetcher = FakeFetcher({"https://beautyskin.example/": load("treatwell_link.html")})
    row = crawl_site(Seed("Beauty", "https://beautyskin.example/"), fetcher)
    assert row["booking_system"] == "treatwell"
    assert row["booking_url"] == "https://www.treatwell.nl/salon/beauty-skin-studio-voorbeeld/"
    assert fetcher.requested == ["https://beautyskin.example/"]
    assert row["postcode"] == "1015AA"


def test_crawl_respects_max_pages():
    links = "".join(f'<a href="/afspraak-{i}">Afspraak {i}</a>' for i in range(10))
    fetcher = FakeFetcher({"https://x.example/": f"<html><body>{links}</body></html>"})
    crawl_site(Seed("x", "https://x.example/"), fetcher, max_pages=3)
    assert len(fetcher.requested) == 3


def test_crawl_reports_robots_block_and_missing_site():
    fetcher = FakeFetcher({"https://x.example/": FetchResult("https://x.example/", -1, error="robots")})
    assert crawl_site(Seed("x", "https://x.example/"), fetcher)["status"] == "robots_blocked"
    assert crawl_site(Seed("x", ""), fetcher)["status"] == "no_website"


def test_extract_from_json_ld():
    info = extract_clinic_info(load("salonized_widget.html"))
    assert info["name"] == "Huidkliniek Voorbeeld"
    assert info["phone"] == "+31301234567"
    assert (info["street"], info["postcode"], info["city"]) == ("Voorbeeldstraat 1", "3511AB", "Utrecht")
    assert info["kvk_number"] == "12345678"


def test_normalise_phone():
    assert normalise_phone("020 123 45 67") == "+31201234567"
    assert normalise_phone("+31 (0)20-1234567") == "+31201234567"
    assert normalise_phone("0031 6 12345678") == "+31612345678"


def test_overpass_parsing_and_dedupe():
    payload = json.loads((FIXTURES / "overpass_sample.json").read_text())
    seeds = sources.parse_overpass(payload)
    # two OSM objects share one website host -> one seed; unnamed element dropped
    assert [s.name for s in seeds] == ["Cosmetische Kliniek Voorbeeld", "Huidkliniek Zonder Site"]
    assert seeds[0].website == "https://www.kliniekvoorbeeld.example/nl"
    assert seeds[0].postcode == "3011AD" and seeds[0].street == "Coolsingel 1"
    assert seeds[0].source == "osm:node/1"


def test_normalise_website():
    assert sources.normalise_website("Kliniek.NL") == "https://kliniek.nl/"
    assert sources.normalise_website("http://Kliniek.nl:8080/a") == "http://kliniek.nl:8080/a"
    assert sources.normalise_website("not a url") == ""
    assert sources.normalise_website("") == ""


def test_rate_limiter_spaces_requests_per_host():
    now = [100.0]
    slept = []

    def sleep(s):
        slept.append(s)
        now[0] += s

    limiter = RateLimiter(delay=5.0, clock=lambda: now[0], sleep=sleep)
    assert limiter.wait("a.example") == 0.0
    now[0] += 2.0
    assert limiter.wait("a.example") == 3.0      # 2s passed, wait the remaining 3s
    assert limiter.wait("b.example") == 0.0      # other host is independent
    now[0] += 1.0
    assert limiter.wait("a.example", delay=10.0) == 9.0  # robots Crawl-delay larger than ours
    assert slept == [3.0, 9.0]


class FakeResponse:
    def __init__(self, status, text="", ctype="text/html; charset=utf-8"):
        self.status_code = status
        self.text = text
        self.url = ""
        self.headers = {"Content-Type": ctype}
        self.encoding = "utf-8"
        self.raw = self

    def read(self, n, decode_content=True):
        return self.text.encode()


class FakeSession:
    def __init__(self, routes):
        self.routes = routes
        self.headers = {}
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(url)
        resp = self.routes.get(url, FakeResponse(404))
        resp.url = url
        return resp


def make_fetcher(routes):
    session = FakeSession(routes)
    limiter = RateLimiter(delay=0, clock=lambda: 0.0, sleep=lambda s: None)
    return PoliteFetcher(user_agent="CosmediateResearchBot/0.1", session=session, limiter=limiter), session


def test_fetcher_obeys_robots_disallow():
    fetcher, session = make_fetcher({
        "https://x.example/robots.txt": FakeResponse(200, "User-agent: *\nDisallow: /prive/\n"),
        "https://x.example/": FakeResponse(200, "<html>ok</html>"),
        "https://x.example/prive/a": FakeResponse(200, "<html>secret</html>"),
    })
    assert fetcher.fetch("https://x.example/").ok
    blocked = fetcher.fetch("https://x.example/prive/a")
    assert blocked.status == -1
    assert "https://x.example/prive/a" not in session.calls
    assert session.calls.count("https://x.example/robots.txt") == 1  # cached per host


def test_fetcher_robots_status_handling():
    fetcher, _ = make_fetcher({"https://none.example/": FakeResponse(200, "<html>ok</html>")})
    assert fetcher.fetch("https://none.example/").ok  # robots.txt 404 -> allowed

    fetcher, session = make_fetcher({
        "https://forbidden.example/robots.txt": FakeResponse(403),
        "https://forbidden.example/": FakeResponse(200, "<html>ok</html>"),
    })
    assert fetcher.fetch("https://forbidden.example/").status == -1  # robots.txt 403 -> disallowed
    assert "https://forbidden.example/" not in session.calls

    fetcher, _ = make_fetcher({
        "https://bot.example/robots.txt": FakeResponse(200, "User-agent: CosmediateResearchBot\nDisallow: /\n"),
        "https://bot.example/": FakeResponse(200, "<html>ok</html>"),
    })
    assert fetcher.fetch("https://bot.example/").status == -1  # named in robots.txt


def test_fetcher_rejects_non_http_and_non_html():
    fetcher, _ = make_fetcher({"https://x.example/a.pdf": FakeResponse(200, "%PDF", "application/pdf")})
    assert fetcher.fetch("ftp://x.example/").status == -1
    assert not fetcher.fetch("https://x.example/a.pdf").ok


def test_fetcher_checks_robots_of_redirect_target():
    class RedirectingSession(FakeSession):
        def get(self, url, **kwargs):
            resp = super().get(url, **kwargs)
            if url == "https://old.example/":
                resp.url = "https://new.example/"   # simulate a followed cross-host redirect
            return resp

    session = RedirectingSession({
        "https://old.example/": FakeResponse(200, "<html>moved</html>"),
        "https://new.example/robots.txt": FakeResponse(200, "User-agent: *\nDisallow: /\n"),
    })
    limiter = RateLimiter(delay=0, clock=lambda: 0.0, sleep=lambda s: None)
    fetcher = PoliteFetcher(user_agent="CosmediateResearchBot/0.1", session=session, limiter=limiter)
    result = fetcher.fetch("https://old.example/")
    assert result.status == -1 and not result.ok


def test_load_seeds_csv_roundtrip(tmp_path):
    path = tmp_path / "seeds.csv"
    path.write_text("name,website,city,street,postcode,phone,source\n"
                    "Kliniek A,kliniek-a.example,Utrecht,Straat 1,3511 AB,030-1234567,osm:node/1\n"
                    "Kliniek A dubbel,https://www.kliniek-a.example/contact,,,,,manual\n"
                    ",,,,,,\n", encoding="utf-8")
    seeds = sources.load_seeds_csv(str(path))
    assert len(seeds) == 1
    assert seeds[0].website == "https://kliniek-a.example/" and seeds[0].postcode == "3511AB"
    assert seeds[0].street == "Straat 1" and seeds[0].source == "osm:node/1"


def test_evaluate_against_truth():
    from cosmediate_scraper.__main__ import evaluate

    rows = [
        {"website": "https://www.a.example/", "status": "ok", "booking_system": "salonized", "booking_evidence": "e"},
        {"website": "https://b.example/", "status": "ok", "booking_system": "none_detected", "booking_evidence": ""},
        {"website": "https://c.example/", "status": "robots_blocked", "booking_system": ""},
        {"website": "https://d.example/", "status": "ok", "booking_system": "treatwell"},
    ]
    truth = [
        {"website": "a.example", "booking_system": "salonized"},
        {"website": "https://b.example/afspraak", "booking_system": "clinicminds"},
        {"website": "c.example", "booking_system": "pabau"},
    ]
    result = evaluate(rows, truth)
    assert result["compared"] == 2 and result["correct"] == 1 and result["accuracy"] == 0.5
    assert result["per_system"]["clinicminds"]["fn"] == 1
    assert result["per_system"]["none_detected"]["fp"] == 1
    assert result["mismatches"][0]["website"] == "https://b.example/"

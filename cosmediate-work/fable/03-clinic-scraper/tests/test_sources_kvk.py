"""Parser tests on hand-written payloads shaped like the KVK API documentation (not live responses)."""

from cosmediate_scraper import sources_kvk as kvk
from cosmediate_scraper.fetcher import RateLimiter

ZOEKEN = {"pagina": 1, "resultatenPerPagina": 100, "totaal": 3, "resultaten": [
    {"kvkNummer": "12345678", "vestigingsnummer": "000012345678", "naam": "Cosmetische Kliniek Voorbeeld B.V.",
     "adres": {"binnenlandsAdres": {"type": "bezoekadres", "straatnaam": "Coolsingel", "plaats": "Rotterdam"}},
     "type": "hoofdvestiging"},
    {"kvkNummer": "12345678", "naam": "Cosmetische Kliniek Voorbeeld B.V.", "type": "rechtspersoon"},
    {"kvkNummer": "87654321", "naam": "Botox Bakkerij (grap)", "type": "hoofdvestiging",
     "adres": {"binnenlandsAdres": {"plaats": "Utrecht"}}},
]}

PROFILE_CLINIC = {"kvkNummer": "12345678", "naam": "Cosmetische Kliniek Voorbeeld B.V.", "indNonMailing": "Ja",
                  "formeleRegistratiedatum": "20150301", "totaalWerkzamePersonen": 6,
                  "sbiActiviteiten": [{"sbiCode": "86221", "indHoofdactiviteit": "Ja"}],
                  "_embedded": {"hoofdvestiging": {
                      "eersteHandelsnaam": "Kliniek Voorbeeld", "websites": ["www.kliniekvoorbeeld.example"],
                      "adressen": [{"type": "postadres", "postcode": "3000AA"},
                                   {"type": "bezoekadres", "straatnaam": "Coolsingel", "huisnummer": 1,
                                    "postcode": "3011AD", "plaats": "Rotterdam"}]}}}
PROFILE_BAKERY = {"kvkNummer": "87654321", "naam": "Botox Bakkerij", "sbiActiviteiten": [{"sbiCode": "1071"}],
                  "_embedded": {"hoofdvestiging": {"websites": []}}}


def test_parse_zoeken_skips_legal_entity_rows():
    rows = kvk.parse_zoeken(ZOEKEN)
    assert [r["kvk_number"] for r in rows] == ["12345678", "87654321"]
    assert rows[0]["city"] == "Rotterdam" and rows[0]["street"] == "Coolsingel"


def test_parse_basisprofiel():
    p = kvk.parse_basisprofiel(PROFILE_CLINIC)
    assert p["name"] == "Kliniek Voorbeeld"
    assert p["website"] == "https://www.kliniekvoorbeeld.example/"
    assert (p["street"], p["postcode"], p["city"]) == ("Coolsingel 1", "3011AD", "Rotterdam")
    assert p["employees"] == 6 and p["non_mailing"] is True and p["sbi_relevant"] is True
    assert kvk.parse_basisprofiel(PROFILE_BAKERY)["sbi_relevant"] is False
    assert kvk.parse_basisprofiel({})["kvk_number"] == ""


class FakeResp:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status

    def json(self):
        return self._payload

    def raise_for_status(self):
        assert self.status_code < 400


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((url, dict(params or {}), dict(headers or {})))
        if url.endswith("/v2/zoeken"):
            return FakeResp(ZOEKEN if params["pagina"] == 1 else {"resultaten": []})
        if url.endswith("/12345678"):
            return FakeResp(PROFILE_CLINIC)
        if url.endswith("/87654321"):
            return FakeResp(PROFILE_BAKERY)
        return FakeResp({}, 404)


def test_discover_filters_on_sbi_and_sends_api_key():
    session = FakeSession()
    client = kvk.KvkClient(api_key="test-key", session=session,
                           limiter=RateLimiter(delay=0, clock=lambda: 0.0, sleep=lambda s: None))
    seeds, profiles = kvk.discover(client, keywords=("botox",))
    assert [s.name for s in seeds] == ["Kliniek Voorbeeld"]          # bakery dropped by SBI code
    assert seeds[0].source == "kvk:12345678" and seeds[0].website.endswith("kliniekvoorbeeld.example/")
    assert profiles[0]["non_mailing"] is True
    assert all(h.get("apikey") == "test-key" for _, _, h in session.calls)
    assert sum(1 for u, _, _ in session.calls if "/basisprofielen/" in u) == 2


def test_client_requires_key(monkeypatch):
    monkeypatch.delenv("KVK_API_KEY", raising=False)
    try:
        kvk.KvkClient()
    except RuntimeError as exc:
        assert "KVK_API_KEY" in str(exc)
    else:
        raise AssertionError("expected RuntimeError")

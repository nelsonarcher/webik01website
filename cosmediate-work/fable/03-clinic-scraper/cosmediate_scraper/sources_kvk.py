"""Clinic discovery through the KVK (Chamber of Commerce) Handelsregister APIs.

  Zoeken        name search, free of charge per request (monthly subscription per API key applies)
  Basisprofiel  one company: SBI codes, staff count, websites, non-mailing indicator (about EUR 0.02 per request)

Needs an API key from developers.kvk.nl in the environment variable KVK_API_KEY.

NOT TESTED AGAINST THE LIVE API. Field names follow the public v1/v2 documentation as remembered;
check them against developers.kvk.nl with the KVK test environment before relying on this module.
The Zoeken API cannot filter on SBI code, so discovery is by name keyword; SBI codes from the
Basisprofiel are then used to drop non-clinics.
"""

from __future__ import annotations

import os

import requests

from .fetcher import RateLimiter
from .sources import Seed, dedupe, normalise_website

BASE = "https://api.kvk.nl/api"
NAME_KEYWORDS = ("cosmetisch", "cosmetische kliniek", "botox", "injectables", "fillers", "huidkliniek",
                 "esthetische", "aesthetic", "plastische chirurgie", "laserkliniek", "skin clinic")
# SBI prefixes that fit a clinic: 86 = human health care, 9602 = hairdressing and beauty treatment.
RELEVANT_SBI_PREFIXES = ("86", "9602")


def parse_zoeken(payload: dict) -> list[dict]:
    out = []
    for r in payload.get("resultaten", []) or []:
        if r.get("type") not in (None, "hoofdvestiging", "nevenvestiging"):
            continue  # skip 'rechtspersoon' rows: no visiting address
        addr = (r.get("adres") or {}).get("binnenlandsAdres") or {}
        out.append({"kvk_number": str(r.get("kvkNummer") or ""), "name": r.get("naam") or "",
                    "city": addr.get("plaats") or "", "street": addr.get("straatnaam") or "",
                    "branch_type": r.get("type") or ""})
    return [r for r in out if r["kvk_number"]]


def parse_basisprofiel(payload: dict) -> dict:
    main = (payload.get("_embedded") or {}).get("hoofdvestiging") or {}
    visit = next((a for a in main.get("adressen") or [] if a.get("type") == "bezoekadres"), {})
    sbi = [str(a.get("sbiCode") or "") for a in payload.get("sbiActiviteiten") or []]
    street = " ".join(str(x) for x in (visit.get("straatnaam"), visit.get("huisnummer"),
                                       visit.get("huisnummerToevoeging")) if x)
    return {
        "kvk_number": str(payload.get("kvkNummer") or ""),
        "name": main.get("eersteHandelsnaam") or payload.get("naam") or "",
        "website": normalise_website((main.get("websites") or [""])[0]),
        "street": street, "postcode": (visit.get("postcode") or "").replace(" ", ""),
        "city": visit.get("plaats") or "",
        "sbi_codes": sbi,
        "employees": payload.get("totaalWerkzamePersonen", main.get("totaalWerkzamePersonen")),
        "registered": payload.get("formeleRegistratiedatum") or "",
        # "Ja" means the company opted out of unsolicited mail and door-to-door sales: do not cold-approach by post or visit.
        "non_mailing": (payload.get("indNonMailing") or main.get("indNonMailing") or "") == "Ja",
        "sbi_relevant": any(code.startswith(RELEVANT_SBI_PREFIXES) for code in sbi),
    }


class KvkClient:
    def __init__(self, api_key: str | None = None, session: requests.Session | None = None,
                 limiter: RateLimiter | None = None):
        self.api_key = api_key or os.environ.get("KVK_API_KEY", "")
        if not self.api_key:
            raise RuntimeError("Set KVK_API_KEY (get a key at developers.kvk.nl)")
        self.session = session or requests.Session()
        self.limiter = limiter or RateLimiter(delay=0.5)

    def _get(self, path: str, params: dict | None = None) -> dict:
        self.limiter.wait("api.kvk.nl")
        resp = self.session.get(f"{BASE}{path}", params=params or {},
                                headers={"apikey": self.api_key}, timeout=20)
        if resp.status_code == 404:
            return {}
        resp.raise_for_status()
        return resp.json()

    def search(self, name: str, max_pages: int = 10, page_size: int = 100) -> list[dict]:
        rows: list[dict] = []
        for page in range(1, max_pages + 1):
            payload = self._get("/v2/zoeken", {"naam": name, "pagina": page, "resultatenPerPagina": page_size})
            batch = parse_zoeken(payload)
            rows.extend(batch)
            if not payload.get("resultaten") or page * page_size >= int(payload.get("totaal") or 0):
                break
        return rows

    def basisprofiel(self, kvk_number: str) -> dict:
        payload = self._get(f"/v1/basisprofielen/{kvk_number}")
        return parse_basisprofiel(payload) if payload else {}


def discover(client: KvkClient, keywords: tuple[str, ...] = NAME_KEYWORDS,
             max_profiles: int = 500) -> tuple[list[Seed], list[dict]]:
    """Return (seeds, profiles). `max_profiles` caps paid Basisprofiel requests (500 is about EUR 10)."""
    seen: dict[str, dict] = {}
    for kw in keywords:
        for row in client.search(kw):
            seen.setdefault(row["kvk_number"], row)
    profiles = []
    for kvk_number in list(seen)[:max_profiles]:
        prof = client.basisprofiel(kvk_number)
        if prof and prof["sbi_relevant"]:
            profiles.append(prof)
    seeds = [Seed(name=p["name"], website=p["website"], city=p["city"], street=p["street"],
                  postcode=p["postcode"], source=f"kvk:{p['kvk_number']}") for p in profiles]
    return dedupe(seeds), profiles

"""Where the clinic list comes from.

1. seeds CSV          - manual list (columns: name,website[,city,source]). Always works.
2. OpenStreetMap      - Overpass API query for NL clinics/doctors/beauty POIs whose tags or
                        names look cosmetic. Free, ODbL licence (attribute "© OpenStreetMap contributors").

Sources that need a key or a manual step are described in README.md (KvK API, Google Places,
professional registers) and are not automated here.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, asdict
from urllib.parse import urlparse

import requests

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

NAME_REGEX = ("cosmet|kosmet|botox|injectable|filler|esthetisch|aesthetic|huidkliniek|"
              "plastische|laserkliniek|skin ?clinic|kliniek")

OVERPASS_QUERY = f"""
[out:json][timeout:120];
area["ISO3166-1"="NL"][admin_level=2]->.nl;
(
  nwr(area.nl)["healthcare:speciality"~"plastic_surgery|dermatology|cosmetic"];
  nwr(area.nl)["healthcare"~"clinic|doctor"]["name"~"{NAME_REGEX}",i];
  nwr(area.nl)["amenity"~"clinic|doctors"]["name"~"{NAME_REGEX}",i];
  nwr(area.nl)["shop"="beauty"]["name"~"cosmet|botox|injectable|filler|esthetisch|aesthetic|huidkliniek",i];
  nwr(area.nl)["beauty"~"cosmetic|skin_care"]["name"~"kliniek|clinic",i];
);
out center tags;
"""


@dataclass
class Seed:
    name: str
    website: str
    city: str = ""
    street: str = ""
    postcode: str = ""
    phone: str = ""
    source: str = "manual"

    def as_dict(self) -> dict:
        return asdict(self)


def normalise_website(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url
    parsed = urlparse(url)
    if not parsed.hostname or "." not in parsed.hostname:
        return ""
    port = f":{parsed.port}" if parsed.port else ""
    return f"{parsed.scheme.lower()}://{parsed.hostname.lower()}{port}{parsed.path or '/'}"


def site_key(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def dedupe(seeds: list[Seed]) -> list[Seed]:
    """One row per website host; rows without a website are kept (keyed by name+postcode)."""
    seen: dict[str, Seed] = {}
    for s in seeds:
        key = site_key(s.website) or f"{s.name.lower()}|{s.postcode}"
        if key not in seen:
            seen[key] = s
    return list(seen.values())


def load_seeds_csv(path: str) -> list[Seed]:
    seeds = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            website = normalise_website(row.get("website", ""))
            name = (row.get("name") or "").strip()
            if not (website or name):
                continue
            seeds.append(Seed(name=name, website=website, city=(row.get("city") or "").strip(),
                              street=(row.get("street") or "").strip(),
                              postcode=(row.get("postcode") or "").replace(" ", ""),
                              phone=(row.get("phone") or "").strip(),
                              source=(row.get("source") or "manual").strip()))
    return dedupe(seeds)


def parse_overpass(payload: dict) -> list[Seed]:
    seeds = []
    for el in payload.get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name", "").strip()
        if not name:
            continue
        website = normalise_website(tags.get("website") or tags.get("contact:website") or tags.get("url") or "")
        street = " ".join(x for x in (tags.get("addr:street", ""), tags.get("addr:housenumber", "")) if x)
        seeds.append(Seed(
            name=name, website=website, city=tags.get("addr:city", ""), street=street,
            postcode=tags.get("addr:postcode", "").replace(" ", ""),
            phone=tags.get("phone") or tags.get("contact:phone") or "",
            source=f"osm:{el.get('type', '')}/{el.get('id', '')}",
        ))
    return dedupe(seeds)


def fetch_osm_seeds(user_agent: str, session: requests.Session | None = None) -> list[Seed]:
    """One request to the public Overpass API. Do not run this more than a few times a day."""
    session = session or requests.Session()
    resp = session.post(OVERPASS_URL, data={"data": OVERPASS_QUERY},
                        headers={"User-Agent": user_agent}, timeout=180)
    resp.raise_for_status()
    return parse_overpass(resp.json())

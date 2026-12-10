"""Visit one clinic site (home page + a few booking-related pages) and build one output row."""

from __future__ import annotations

from typing import Protocol
from urllib.parse import urlparse

from . import fingerprints as fp
from .extract import extract_clinic_info
from .fetcher import FetchResult
from .sources import Seed, site_key

OUTPUT_FIELDS = [
    "name", "website", "city", "street", "postcode", "phone", "kvk_number", "categories",
    "location_count_hint", "booking_system", "booking_category", "booking_confidence",
    "booking_other", "booking_evidence", "booking_url", "contact_channels",
    "pages_fetched", "status", "source",
]


class Fetcher(Protocol):
    def fetch(self, url: str) -> FetchResult: ...


def crawl_site(seed: Seed, fetcher: Fetcher, max_pages: int = 4) -> dict:
    row = {f: "" for f in OUTPUT_FIELDS}
    row.update(name=seed.name, website=seed.website, city=seed.city, street=seed.street,
               postcode=seed.postcode, phone=seed.phone, source=seed.source, pages_fetched=0)
    if not seed.website:
        row["status"] = "no_website"
        return row

    home = fetcher.fetch(seed.website)
    if not home.ok:
        row["status"] = "robots_blocked" if home.status == -1 else f"fetch_failed:{home.error}"
        return row

    own = site_key(home.url)
    signals = fp.extract_signals(home.html, home.url)
    per_page = [fp.detect(home.html, home.url)]
    channels = set(signals.contact_channels)
    pages = 1
    booking_url = ""

    # External booking links are fingerprinted from the URL alone; we never crawl vendor sites.
    internal: list[str] = []
    for link in signals.booking_links:
        if site_key(link) == own:
            if link.split("#")[0] not in (home.url, *internal):
                internal.append(link.split("#")[0])
        elif fp.match_url(link) and not booking_url:
            booking_url = link

    for link in internal[: max_pages - 1]:
        res = fetcher.fetch(link)
        if not res.ok:
            continue
        pages += 1
        sub = fp.extract_signals(res.html, res.url)
        per_page.append(fp.detect(res.html, res.url))
        channels.update(sub.contact_channels)
        if not booking_url:
            for u in sub.embed_urls + sub.booking_links:
                if site_key(u) != own and fp.match_url(u):
                    booking_url = u
                    break

    detections = fp.merge(per_page)
    row.update(fp.summarise(detections, sorted(channels)))
    if not booking_url and detections:
        for ev in detections[0].evidence:
            kind, _, value = ev.partition(":")
            if kind in ("embed", "link") and urlparse(value).hostname:
                booking_url = value
                break

    info = extract_clinic_info(home.html)
    for key in ("name", "phone", "street", "postcode", "city"):
        row[key] = row[key] or info[key]
    row.update(kvk_number=info["kvk_number"], categories=info["categories"],
               location_count_hint=info["location_count_hint"], booking_url=booking_url,
               contact_channels=",".join(sorted(channels)), pages_fetched=pages, status="ok")
    return row

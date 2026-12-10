"""Detect which booking system a clinic website uses.

Detection works on static HTML only (no JavaScript execution). Evidence types, strongest first:

  embed   script/iframe/form pointing at the vendor       score 0.95
  link    <a href> pointing at the vendor                  score 0.80
  marker  vendor-specific class/id/attribute in the HTML   score 0.60
  mention vendor name in visible text only                 score 0.30

The signature list is a starting point written from vendor knowledge, not from a
live crawl (the build environment had no outbound access to clinic sites).
Run the scraper on 20 known sites per vendor and tune the patterns before trusting
market-share numbers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

SCORE_EMBED = 0.95
SCORE_LINK = 0.80
SCORE_MARKER = 0.60
SCORE_MENTION = 0.30

# Tie-break order when two systems have the same score: the system that holds the
# clinic's agenda wins over a marketplace or a generic scheduler.
CATEGORY_PRIORITY = {
    "practice_software": 0,
    "salon_software": 1,
    "marketplace": 2,
    "generic_scheduler": 3,
    "wp_plugin": 4,
}


@dataclass(frozen=True)
class Signature:
    system: str
    category: str
    url_patterns: tuple[str, ...]
    marker_patterns: tuple[str, ...] = ()
    mention_patterns: tuple[str, ...] = ()


SIGNATURES: tuple[Signature, ...] = (
    # --- practice software for (medical) aesthetic clinics ---
    Signature("clinicminds", "practice_software", (r"(^|\.)clinicminds\.(com|nl)$",),
              (r"clinicminds[-_](widget|booking|embed)",), (r"\bclinicminds\b",)),
    Signature("pabau", "practice_software", (r"(^|\.)pabau\.(com|me)$",),
              (r"pabau[-_]?(connect|booking|widget)",), (r"\bpabau\b",)),
    Signature("cliniko", "practice_software", (r"(^|\.)cliniko\.com$",)),
    # Dutch practice/EPD software. Host names below are guesses; verify on a live run.
    Signature("medicore", "practice_software", (r"(^|\.)medicore\.(nl|online)$",)),
    Signature("skinadmin", "practice_software", (r"(^|\.)skinadmin\.(nl|com)$",)),
    Signature("clinic_pro", "practice_software", (r"(^|\.)clinic-pro\.(nl|com)$",)),
    Signature("the_clinic_organizers", "practice_software", (r"(^|\.)theclinicorganizers\.(nl|com)$",)),
    Signature("wio_clinic", "practice_software", (r"(^|\.)wio\.clinic$", r"(^|\.)wioclinic\.com$")),
    Signature("crossuite", "practice_software", (r"(^|\.)crossuite\.com$",)),
    Signature("aesthetic_record", "practice_software", (r"(^|\.)aestheticrecord\.com$",)),
    Signature("consentz", "practice_software", (r"(^|\.)consentz\.com$",)),
    Signature("jane", "practice_software", (r"(^|\.)janeapp\.com$",)),
    Signature("doctolib", "practice_software", (r"(^|\.)doctolib\.(nl|de|fr|it)$",)),
    Signature("zenoti", "practice_software", (r"(^|\.)zenoti\.com$",)),
    # --- salon software ---
    Signature("salonized", "salon_software", (r"(^|\.)salonized\.com$",),
              # loader.js host and the #sz-booking-toggle anchor are documented in Salonized's help centre
              (r"salonized[-_](booking|widget|loader)", r"class=[\"'][^\"']*salonized", r"#sz-booking-toggle"),
              (r"\bsalonized\b",)),
    Signature("phorest", "salon_software", (r"(^|\.)phorest\.com$",)),
    Signature("onlineafspraken", "salon_software", (r"(^|\.)onlineafspraken\.nl$",),
              (r"onlineafspraken\.nl",)),
    Signature("planobook", "salon_software", (r"(^|\.)planobook\.(com|nl|app)$",)),
    Signature("mijnsalon", "salon_software", (r"(^|\.)mijnsalon\.nl$",)),
    Signature("salonnet", "salon_software", (r"(^|\.)salonnet\.nl$",)),
    Signature("salonhub", "salon_software", (r"(^|\.)salonhub\.nl$",)),
    Signature("salonkee", "salon_software", (r"(^|\.)salonkee\.(nl|be|lu|com|de)$",)),
    Signature("timely", "salon_software", (r"(^|\.)gettimely\.com$",)),
    Signature("mindbody", "salon_software", (r"(^|\.)mindbodyonline\.com$", r"(^|\.)healcode\.com$")),
    Signature("vagaro", "salon_software", (r"(^|\.)vagaro\.com$",)),
    Signature("square_appointments", "salon_software",
              (r"^book\.squareup\.com$", r"(^|\.)squareup\.com/appointments")),
    # --- marketplaces (usually come with their own agenda software) ---
    Signature("treatwell", "marketplace",
              (r"(^|\.)treatwell\.(nl|be|de|co\.uk|com|fr|es|it|ie)$", r"(^|\.)wahanda\.com$"),  # Wahanda = former name
              (r"treatwell[-_]?(widget|booking)",), (r"\btreatwell\b",)),
    Signature("fresha", "marketplace", (r"(^|\.)fresha\.com$", r"(^|\.)shedul\.com$"),
              (), (r"\bfresha\b",)),
    Signature("booksy", "marketplace", (r"(^|\.)booksy\.com$",), (), (r"\bbooksy\b",)),
    Signature("planity", "marketplace", (r"(^|\.)planity\.com$",)),
    # --- generic schedulers ---
    Signature("calendly", "generic_scheduler", (r"(^|\.)calendly\.com$",),
              (r"calendly-inline-widget", r"Calendly\.init(Popup|Inline|Badge)Widget")),
    Signature("simplybook", "generic_scheduler", (r"(^|\.)simplybook\.(me|it|cc|pro|asia)$",)),
    Signature("setmore", "generic_scheduler", (r"(^|\.)setmore\.com$",)),
    Signature("acuity", "generic_scheduler",
              (r"(^|\.)acuityscheduling\.com$", r"(^|\.)as\.me$", r"(^|\.)squarespacescheduling\.com$")),
    Signature("cal_com", "generic_scheduler", (r"(^|\.)cal\.com$",)),
    Signature("reservio", "generic_scheduler", (r"(^|\.)reservio\.com$",)),
    Signature("planway", "generic_scheduler", (r"(^|\.)planway\.com$",)),
    Signature("microsoft_bookings", "generic_scheduler",
              (r"outlook\.office(365)?\.com/(owa/calendar|book|bookwithme)",)),
    Signature("google_appointments", "generic_scheduler",
              (r"calendar\.google\.com/calendar/(u/\d+/)?appointments", r"^calendar\.app\.google$")),
    Signature("hubspot_meetings", "generic_scheduler", (r"^meetings(-eu1)?\.hubspot\.com$",)),
    # --- WordPress booking plugins (self-hosted, no vendor host to match) ---
    Signature("wp_amelia", "wp_plugin", (r"/wp-content/plugins/ameliabooking/",),
              (r"amelia-app-booking", r"ameliabooking", r"\[ameliabooking")),
    Signature("wp_bookly", "wp_plugin", (r"/wp-content/plugins/bookly",),
              (r"bookly-form", r"bookly-js")),
    Signature("wp_latepoint", "wp_plugin", (r"/wp-content/plugins/latepoint",),
              (r"latepoint-book-button", r"latepoint_")),
    Signature("wp_simply_schedule", "wp_plugin", (r"/wp-content/plugins/simply-schedule-appointments",),
              (r"ssa_booking",)),
    Signature("wp_woocommerce_bookings", "wp_plugin", (r"/wp-content/plugins/woocommerce-bookings",),
              (r"wc-bookings-booking-form",)),
)

BOOKING_LINK_RE = re.compile(
    r"afspraak|afspraken|boek|book|reserveer|reserveren|inplannen|plan\s+(een|je|uw)|"
    r"online[\s-]?agenda|consult|intake|schedule|appointment",
    re.IGNORECASE,
)


@dataclass
class Detection:
    system: str
    category: str
    score: float
    evidence: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"system": self.system, "category": self.category,
                "score": self.score, "evidence": self.evidence}


@dataclass
class PageSignals:
    """URLs and raw material pulled out of one HTML page."""

    embed_urls: list[str]
    link_urls: list[str]
    booking_links: list[str]  # links whose text or URL looks like "book an appointment"
    contact_channels: list[str]  # phone / email / whatsapp / form
    html: str
    text: str


def extract_signals(html: str, base_url: str = "") -> PageSignals:
    soup = BeautifulSoup(html, "html.parser")
    embed_urls: list[str] = []
    link_urls: list[str] = []
    booking_links: list[str] = []
    channels: set[str] = set()

    def absolute(u: str) -> str:
        u = (u or "").strip()
        if u.startswith("//"):
            return "https:" + u
        return urljoin(base_url, u) if base_url else u

    for tag, attr in (("script", "src"), ("iframe", "src"), ("iframe", "data-src"),
                      ("form", "action"), ("link", "href"), ("embed", "src"), ("object", "data")):
        for el in soup.find_all(tag):
            val = el.get(attr)
            if val:
                embed_urls.append(absolute(val))
    # Vendors often pass the booking URL in a data- attribute of a widget <div>.
    for el in soup.find_all(True):
        for name, val in el.attrs.items():
            if name.startswith("data-") and isinstance(val, str) and val.startswith(("http", "//")):
                embed_urls.append(absolute(val))

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        low = href.lower()
        if low.startswith("tel:"):
            channels.add("phone")
            continue
        if low.startswith("mailto:"):
            channels.add("email")
            continue
        if "wa.me/" in low or "api.whatsapp.com" in low or low.startswith("whatsapp:"):
            channels.add("whatsapp")
            continue
        if low.startswith(("javascript:", "#")):
            continue
        url = absolute(href)
        link_urls.append(url)
        label = " ".join(a.get_text(" ", strip=True).split())
        if BOOKING_LINK_RE.search(label) or BOOKING_LINK_RE.search(urlparse(url).path):
            booking_links.append(url)

    for form in soup.find_all("form"):
        if form.find(["textarea", "input"]):
            channels.add("form")

    for el in soup(["script", "style", "noscript"]):
        el.extract()
    text = " ".join(soup.get_text(" ", strip=True).split())
    return PageSignals(embed_urls, link_urls, booking_links, sorted(channels), html, text)


def _url_matches(pattern: str, url: str) -> bool:
    """Patterns ending in `$` or starting with `^`/`(^|\\.)` are host patterns; others match host+path."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not host and not parsed.path:
        return False
    if pattern.startswith(("(^|\\.)", "^")) and pattern.endswith("$"):
        return re.search(pattern, host) is not None
    return re.search(pattern, host + parsed.path, re.IGNORECASE) is not None


def match_url(url: str) -> Signature | None:
    """Return the signature whose vendor host/path matches this URL, if any."""
    for sig in SIGNATURES:
        if any(_url_matches(p, url) for p in sig.url_patterns):
            return sig
    return None


def detect(html: str, base_url: str = "") -> list[Detection]:
    """Return all booking systems found on a page, best first."""
    signals = extract_signals(html, base_url)
    own_host = (urlparse(base_url).hostname or "").lower()
    found: dict[str, Detection] = {}

    def add(sig: Signature, score: float, evidence: str) -> None:
        det = found.get(sig.system)
        if det is None:
            det = found[sig.system] = Detection(sig.system, sig.category, score)
        det.score = max(det.score, score)
        if evidence not in det.evidence and len(det.evidence) < 5:
            det.evidence.append(evidence)

    for sig in SIGNATURES:
        for url in signals.embed_urls:
            if any(_url_matches(p, url) for p in sig.url_patterns):
                add(sig, SCORE_EMBED, f"embed:{url[:200]}")
        for url in signals.link_urls:
            host = (urlparse(url).hostname or "").lower()
            if host == own_host and sig.category != "wp_plugin":
                continue  # an internal link cannot point at an external vendor
            if any(_url_matches(p, url) for p in sig.url_patterns):
                add(sig, SCORE_LINK, f"link:{url[:200]}")
        for pat in sig.marker_patterns:
            m = re.search(pat, signals.html, re.IGNORECASE)
            if m:
                add(sig, SCORE_MARKER, f"marker:{m.group(0)[:80]}")
        for pat in sig.mention_patterns:
            m = re.search(pat, signals.text, re.IGNORECASE)
            if m:
                add(sig, SCORE_MENTION, f"mention:{m.group(0)[:80]}")

    return sorted(found.values(),
                  key=lambda d: (-d.score, CATEGORY_PRIORITY.get(d.category, 9), d.system))


def merge(detections_per_page: list[list[Detection]]) -> list[Detection]:
    """Combine detections from several pages of one site."""
    merged: dict[str, Detection] = {}
    for dets in detections_per_page:
        for d in dets:
            cur = merged.get(d.system)
            if cur is None:
                merged[d.system] = Detection(d.system, d.category, d.score, list(d.evidence))
            else:
                cur.score = max(cur.score, d.score)
                for e in d.evidence:
                    if e not in cur.evidence and len(cur.evidence) < 5:
                        cur.evidence.append(e)
    return sorted(merged.values(),
                  key=lambda d: (-d.score, CATEGORY_PRIORITY.get(d.category, 9), d.system))


def summarise(detections: list[Detection], contact_channels: list[str],
              min_score: float = SCORE_MARKER) -> dict:
    """Reduce detections to the columns we store per clinic."""
    confident = [d for d in detections if d.score >= min_score]
    if confident:
        primary = confident[0]
        return {
            "booking_system": primary.system,
            "booking_category": primary.category,
            "booking_confidence": primary.score,
            "booking_other": ";".join(d.system for d in confident[1:]),
            "booking_evidence": " | ".join(primary.evidence[:2]),
        }
    weak = ";".join(d.system for d in detections)
    return {
        "booking_system": "none_detected",
        "booking_category": "contact_only" if contact_channels else "unknown",
        "booking_confidence": 0.0,
        "booking_other": weak,  # weak mentions, for manual review
        "booking_evidence": "channels:" + ",".join(contact_channels),
    }

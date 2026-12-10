"""Pull clinic datapoints (name, phone, address, KvK number, category) out of HTML."""

from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup

POSTCODE_RE = re.compile(r"\b([1-9][0-9]{3})\s?([A-Z]{2})\b")
KVK_RE = re.compile(r"k\.?v\.?k\.?[\s\-:.]*(?:nummer|nr\.?|no\.?)?[\s\-:.]*([0-9]{8})\b", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<![\d+])(?:\+31|0031|0)[\s\-.]{0,3}(?:\(0\))?[\s\-.]{0,3}[1-9](?:[\s\-.]{0,3}[0-9]){8}(?!\d)")

CATEGORY_KEYWORDS = {
    "plastic_surgery": ("plastische chirurgie", "plastisch chirurg", "borstvergroting", "ooglidcorrectie",
                        "facelift", "liposuctie", "buikwandcorrectie", "neuscorrectie"),
    "cosmetic_injectables": ("botox", "botuline", "filler", "injectables", "rimpelbehandeling",
                             "cosmetisch arts", "lipfiller", "profhilo", "skinbooster"),
    "dermatology": ("dermatolog", "huidtherap", "huidkliniek", "laserontharing", "acne", "peeling"),
    "dentistry": ("tandarts", "facings", "veneers", "tanden bleken", "orthodont", "implantolog"),
    "hair": ("haartransplantatie", "prp haar", "haarkliniek"),
}

LD_TYPES = {"LocalBusiness", "MedicalClinic", "MedicalBusiness", "Physician", "BeautySalon",
            "HealthAndBeautyBusiness", "Organization", "Dentist", "DaySpa", "MedicalOrganization"}


def _iter_ld(node):
    if isinstance(node, list):
        for item in node:
            yield from _iter_ld(item)
    elif isinstance(node, dict):
        yield node
        for key in ("@graph", "department", "subOrganization", "location"):
            if key in node:
                yield from _iter_ld(node[key])


def _ld_objects(soup: BeautifulSoup) -> list[dict]:
    out = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or tag.get_text() or "")
        except (ValueError, TypeError):
            continue
        for obj in _iter_ld(data):
            types = obj.get("@type", [])
            types = [types] if isinstance(types, str) else types
            if LD_TYPES.intersection(types):
                out.append(obj)
    return out


def normalise_phone(raw: str) -> str:
    digits = re.sub(r"[^\d+]", "", raw.replace("(0)", ""))
    if digits.startswith("0031"):
        digits = "+31" + digits[4:]
    elif digits.startswith("0"):
        digits = "+31" + digits[1:]
    return digits


def classify(text: str) -> list[str]:
    low = text.lower()
    scores = {cat: sum(low.count(k) for k in kws) for cat, kws in CATEGORY_KEYWORDS.items()}
    return [c for c, n in sorted(scores.items(), key=lambda kv: -kv[1]) if n > 0]


def extract_clinic_info(html: str) -> dict:
    """Best-effort extraction. Empty strings mean "not found", never a guess."""
    soup = BeautifulSoup(html, "html.parser")
    info = {"name": "", "phone": "", "street": "", "postcode": "", "city": "",
            "kvk_number": "", "categories": "", "location_count_hint": 0}

    ld = _ld_objects(soup)
    for obj in ld:
        info["name"] = info["name"] or str(obj.get("name") or "")
        info["phone"] = info["phone"] or normalise_phone(str(obj.get("telephone") or ""))
        addr = obj.get("address")
        addr = addr[0] if isinstance(addr, list) and addr else addr
        if isinstance(addr, dict) and not info["postcode"]:
            info["street"] = str(addr.get("streetAddress") or "")
            info["postcode"] = str(addr.get("postalCode") or "").replace(" ", "")
            info["city"] = str(addr.get("addressLocality") or "")

    if not info["name"]:
        og = soup.find("meta", property="og:site_name")
        if og and og.get("content"):
            info["name"] = og["content"].strip()
        elif soup.title and soup.title.string:
            info["name"] = re.split(r"\s[|\-–—]\s", soup.title.string.strip())[0]

    if not info["phone"]:
        tel = soup.find("a", href=re.compile(r"^tel:", re.IGNORECASE))
        if tel:
            info["phone"] = normalise_phone(tel["href"][4:])

    for el in soup(["script", "style", "noscript"]):
        el.extract()
    text = " ".join(soup.get_text(" ", strip=True).split())

    if not info["phone"]:
        m = PHONE_RE.search(text)
        if m:
            info["phone"] = normalise_phone(m.group(0))

    postcodes = {a + b for a, b in POSTCODE_RE.findall(text)}
    if not info["postcode"] and postcodes:
        info["postcode"] = sorted(postcodes)[0] if len(postcodes) == 1 else ""
    # Several distinct postcodes on the home page usually means several locations.
    info["location_count_hint"] = max(len(postcodes), len([o for o in ld if o.get("address")]), 0)

    m = KVK_RE.search(text)
    if m:
        info["kvk_number"] = m.group(1)

    info["categories"] = ";".join(classify(text))
    return info

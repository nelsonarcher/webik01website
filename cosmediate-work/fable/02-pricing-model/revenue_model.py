"""Cosmediate revenue scenarios. Edit the numbers, run: python revenue_model.py

Prices come from ../02-pricing-strategy.md. Volumes are assumptions, not measurements.
"""

from __future__ import annotations

from dataclasses import dataclass

PRICES = {  # EUR excl. VAT
    "groei_month": 99, "groei_included": 10, "groei_extra": 15,
    "pro_month": 199,
    "per_klant": 35,
    "type1_per_appointment": 25, "type1_cap": 250,
    "featured_slot": 149, "featured_slot_big_city": 249,
    "analytics_addon": 49,
}


@dataclass
class Scenario:
    name: str
    groei_clinics: int
    pro_clinics: int
    per_klant_clinics: int
    type1_module_clinics: int
    confirmed_per_clinic: float          # confirmed new-client appointments per month: Groei and Per klant clinics
    confirmed_type1: float               # same, for type 1 clinics using the booking module
    featured_slots: int
    featured_slots_big_city: int
    analytics_addons: int


def mrr(s: Scenario, p: dict = PRICES) -> dict:
    groei_extra = max(s.confirmed_per_clinic - p["groei_included"], 0) * p["groei_extra"]
    lines = {
        "Groei": s.groei_clinics * (p["groei_month"] + groei_extra),
        "Pro": s.pro_clinics * p["pro_month"],
        "Per klant": s.per_klant_clinics * s.confirmed_per_clinic * p["per_klant"],
        "Type 1 module": s.type1_module_clinics * min(s.confirmed_type1 * p["type1_per_appointment"], p["type1_cap"]),
        "Featured": s.featured_slots * p["featured_slot"] + s.featured_slots_big_city * p["featured_slot_big_city"],
        "Analytics Pro": s.analytics_addons * p["analytics_addon"],
    }
    lines["Total MRR"] = sum(lines.values())
    return lines


def breakeven_confirmed_for_groei(p: dict = PRICES) -> float:
    """Confirmed appointments per month above which Groei is cheaper for the clinic than Per klant."""
    return p["groei_month"] / p["per_klant"]


SCENARIOS = [
    Scenario("Low (2 confirmed/clinic)", 6, 1, 10, 8, 2, 2, 2, 0, 2),
    Scenario("Month 12 base case", 12, 4, 10, 8, 6, 5, 6, 0, 5),
    Scenario("High (8 confirmed/clinic)", 25, 8, 15, 15, 8, 8, 8, 4, 12),
]

if __name__ == "__main__":
    for s in SCENARIOS:
        print(f"\n{s.name}")
        for line, value in mrr(s).items():
            print(f"  {line:14s} EUR {value:9,.0f}")
    print(f"\nGroei beats Per klant for the clinic above {breakeven_confirmed_for_groei():.1f} confirmed new clients/month")

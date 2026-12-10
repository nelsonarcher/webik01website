"""Reference implementation of the ranking described in
../../02-pricing-model/hoe-wij-rangschikken-draft-nl.md and the review policy.

Pure functions, no database. Weights are a starting proposal to tune with real data.
Deliberately absent: clicks, subscription plan, use of the booking module, analytics add-on.
Simplification: relevance is a yes/no filter and distance only breaks ties. The public draft lists
distance as part of the first factor, so a real implementation needs a distance term or distance
bands (for example within 10 km, 25 km, further) before this order is described publicly.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_REVIEWS_FOR_PUBLIC_SCORE = 5
PRIOR_MEAN, PRIOR_WEIGHT = 3.8, 5
MAX_SPONSORED = 3

WEIGHTS = {"verified": 0.25, "reviews": 0.40, "response": 0.20, "freshness": 0.15}


@dataclass(frozen=True)
class Clinic:
    id: int
    name: str
    verified: bool                         # BIG check done and profile complete
    verified_ratings: tuple[int, ...] = () # only reviews tied to a confirmed appointment
    median_response_hours: float | None = None   # None below 10 requests
    days_since_profile_update: int = 0
    sponsored: bool = False
    distance_km: float | None = None
    matches_query: bool = True


def public_average(c: Clinic) -> float | None:
    """Plain average of verified reviews; hidden below the minimum."""
    if len(c.verified_ratings) < MIN_REVIEWS_FOR_PUBLIC_SCORE:
        return None
    return round(sum(c.verified_ratings) / len(c.verified_ratings), 1)


def review_component(c: Clinic) -> float:
    """Bayesian average on a 0..1 scale, so few reviews weigh less."""
    n = len(c.verified_ratings)
    bayes = (PRIOR_MEAN * PRIOR_WEIGHT + sum(c.verified_ratings)) / (PRIOR_WEIGHT + n)
    return (bayes - 1) / 4


def response_component(c: Clinic) -> float:
    """1.0 within 2 hours, falling to 0 at 72 hours; neutral 0.5 when unknown."""
    if c.median_response_hours is None:
        return 0.5
    h = max(c.median_response_hours, 2.0)
    return max(0.0, 1 - math.log(h / 2) / math.log(36))


def freshness_component(c: Clinic) -> float:
    """1.0 if updated within 90 days, falling to 0 at one year."""
    d = c.days_since_profile_update
    return 1.0 if d <= 90 else max(0.0, 1 - (d - 90) / 275)


def organic_score(c: Clinic) -> float:
    return round(WEIGHTS["verified"] * (1.0 if c.verified else 0.0)
                 + WEIGHTS["reviews"] * review_component(c)
                 + WEIGHTS["response"] * response_component(c)
                 + WEIGHTS["freshness"] * freshness_component(c), 4)


def rank(clinics: list[Clinic]) -> dict[str, list[Clinic]]:
    """Returns {'sponsored': up to 3 labelled slots, 'organic': everything, in organic order}.

    Sponsored clinics also keep their normal place in the organic list, so paying never moves a
    clinic within the ordinary results. Only verified clinics can hold a sponsored slot.
    """
    pool = [c for c in clinics if c.matches_query]

    def key(c: Clinic):
        return (-organic_score(c), c.distance_km if c.distance_km is not None else 1e9, c.name)

    organic = sorted(pool, key=key)
    sponsored = [c for c in organic if c.sponsored and c.verified][:MAX_SPONSORED]
    return {"sponsored": sponsored, "organic": organic}

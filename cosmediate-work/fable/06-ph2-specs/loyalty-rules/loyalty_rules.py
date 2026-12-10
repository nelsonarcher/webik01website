"""Reference implementation of the loyalty rules in ../loyalty-program-spec.md.

Pure functions over an in-memory ledger so the rules can be tested and ported.
Not connected to any database. Point values are the spec's proposals, not decisions.
Simplification: spending is subtracted from the total of unexpired points, not matched to the
oldest points first, so a balance can drop when old points expire after a redemption. A real
implementation should consume the oldest points first.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

POINTS_APPOINTMENT = 500
POINTS_REVIEW = 200
PENDING_DAYS = 14
EXPIRY_DAYS = 730            # 24 months
MAX_EARNING_APPOINTMENTS_PER_YEAR = 4
MAX_TREATMENT_VOUCHER_CENTS = 2500
WEBSHOP_MAX_SHARE = 0.30
CENTS_PER_POINT = 1


class LoyaltyError(Exception):
    pass


@dataclass
class Entry:
    kind: str                      # earn_appointment, earn_review, redeem_webshop, redeem_treatment, clawback
    points: int                    # positive = earned, negative = spent
    created_at: datetime
    status: str = "pending"        # pending, available, void
    available_at: datetime | None = None
    expires_at: datetime | None = None
    appointment_id: int | None = None
    funded_by: str = "cosmediate"


@dataclass
class Ledger:
    entries: list[Entry] = field(default_factory=list)

    def _has(self, kind: str, appointment_id: int) -> bool:
        return any(e.kind == kind and e.appointment_id == appointment_id and e.status != "void"
                   for e in self.entries)

    def settle(self, now: datetime) -> None:
        """Move pending entries to available once their waiting period has passed."""
        for e in self.entries:
            if e.status == "pending" and e.available_at and e.available_at <= now:
                e.status = "available"

    def balance(self, now: datetime) -> int:
        """Available, unexpired earned points minus everything spent."""
        self.settle(now)
        earned = sum(e.points for e in self.entries
                     if e.points > 0 and e.status == "available" and (not e.expires_at or e.expires_at > now))
        spent = sum(e.points for e in self.entries if e.points < 0 and e.status != "void")
        return max(earned + spent, 0)

    def earn_appointment(self, appointment_id: int, completed_at: datetime, adult: bool = True) -> Entry | None:
        """One earning row per appointment; None when the yearly cap is reached."""
        if not adult:
            raise LoyaltyError("program is 18+")
        if self._has("earn_appointment", appointment_id):
            return next(e for e in self.entries
                        if e.kind == "earn_appointment" and e.appointment_id == appointment_id and e.status != "void")
        year_ago = completed_at - timedelta(days=365)
        recent = [e for e in self.entries
                  if e.kind == "earn_appointment" and e.status != "void" and e.created_at > year_ago]
        if len(recent) >= MAX_EARNING_APPOINTMENTS_PER_YEAR:
            return None
        e = Entry("earn_appointment", POINTS_APPOINTMENT, completed_at,
                  available_at=completed_at + timedelta(days=PENDING_DAYS),
                  expires_at=completed_at + timedelta(days=EXPIRY_DAYS), appointment_id=appointment_id)
        self.entries.append(e)
        return e

    def earn_review(self, appointment_id: int, published_at: datetime, rating: int) -> Entry:
        """Same points for every rating; only for an appointment that earned, once."""
        del rating  # deliberately unused: the reward must not depend on the score
        if not self._has("earn_appointment", appointment_id):
            raise LoyaltyError("review points need a completed appointment")
        if self._has("earn_review", appointment_id):
            raise LoyaltyError("review already rewarded")
        e = Entry("earn_review", POINTS_REVIEW, published_at, status="available", available_at=published_at,
                  expires_at=published_at + timedelta(days=EXPIRY_DAYS), appointment_id=appointment_id)
        self.entries.append(e)
        return e

    def cancel_appointment(self, appointment_id: int, now: datetime) -> None:
        """Void pending points; claw back points that were already available."""
        for e in list(self.entries):
            if e.appointment_id != appointment_id or e.points <= 0 or e.status == "void":
                continue
            if e.status == "pending" and not (e.available_at and e.available_at <= now):
                e.status = "void"
            else:
                e.status = "available"
                self.entries.append(Entry("clawback", -e.points, now, status="available",
                                          appointment_id=appointment_id))

    def redeem_treatment(self, points: int, now: datetime, medical_cosmetic: bool,
                         involves_prescription_medicine: bool = False) -> int:
        """Returns the voucher value in cents. Refused for medical cosmetic treatments."""
        if medical_cosmetic or involves_prescription_medicine:
            raise LoyaltyError("no redemption on medical cosmetic or prescription treatments")
        return self._redeem("redeem_treatment", points, now, MAX_TREATMENT_VOUCHER_CENTS)

    def redeem_webshop(self, points: int, now: datetime, basket_cents: int) -> int:
        return self._redeem("redeem_webshop", points, now, int(basket_cents * WEBSHOP_MAX_SHARE))

    def _redeem(self, kind: str, points: int, now: datetime, max_cents: int) -> int:
        if points <= 0:
            raise LoyaltyError("points must be positive")
        if points > self.balance(now):
            raise LoyaltyError("not enough points")
        if points * CENTS_PER_POINT > max_cents:
            raise LoyaltyError("above the redemption limit")
        self.entries.append(Entry(kind, -points, now, status="available"))
        return points * CENTS_PER_POINT


def expected_cost_per_appointment(review_rate: float = 0.3, breakage: float = 0.2) -> float:
    """Expected redemption cost in EUR for one earning appointment."""
    return round((POINTS_APPOINTMENT + review_rate * POINTS_REVIEW) * CENTS_PER_POINT / 100 * (1 - breakage), 2)

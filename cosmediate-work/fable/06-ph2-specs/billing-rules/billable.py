"""Reference implementation of the "billable booking" rule.

Sources: ../../01c-own-booking-module-v1-spec.md (section 3), ../../02-pricing-strategy.md and
../api-integration-design.md (section 6). Pure functions, no database. Amounts are the pricing
proposal's figures, not decisions.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

FEE_CENTS = {"type1_booking": 2500, "per_client": 3500}
TYPE1_MONTHLY_CAP_CENTS = 25000
GROEI_INCLUDED = 10
GROEI_OVERAGE_CENTS = 1500
AUTO_COMPLETE_DAYS = 3        # no cancel or no-show reported this long after the appointment
DISPUTE_DAYS = 14


@dataclass(frozen=True)
class Booking:
    id: int
    clinic_id: int
    contact_hash: str             # hash of normalised e-mail or phone
    status: str                   # requested, confirmed, completed, cancelled, no_show, declined, expired
    appointment_at: datetime | None
    created_at: datetime
    marked_existing_client: bool = False


def is_new_client(b: Booking, earlier: list[Booking]) -> bool:
    """New when the clinic did not flag the client and no earlier attended booking exists there."""
    if b.marked_existing_client:
        return False
    return not any(e.clinic_id == b.clinic_id and e.contact_hash == b.contact_hash and e.id != b.id
                   and e.created_at < b.created_at and e.status in ("confirmed", "completed")
                   for e in earlier)


def billable_state(b: Booking, earlier: list[Booking], now: datetime) -> str:
    """Returns 'void', 'pending' or 'billable'."""
    if b.status in ("requested", "cancelled", "no_show", "declined", "expired"):
        return "void" if b.status != "requested" else "pending"
    if not is_new_client(b, earlier):
        return "void"
    if b.status == "completed":
        return "billable"
    # confirmed: wait until the appointment has passed without a cancel or no-show report
    if b.appointment_at and now >= b.appointment_at + timedelta(days=AUTO_COMPLETE_DAYS):
        return "billable"
    return "pending"


def monthly_fee_cents(plan: str, billable_count: int) -> int:
    """Per-client charges on top of any subscription price.

    plan: 'type1_booking' (capped), 'per_client', 'groei' (10 included, then EUR 15 each),
    anything else (for example 'pro' or 'basis'): no per-client fee.
    """
    if plan == "groei":
        return max(billable_count - GROEI_INCLUDED, 0) * GROEI_OVERAGE_CENTS
    if plan not in FEE_CENTS:
        return 0
    total = FEE_CENTS[plan] * billable_count
    return min(total, TYPE1_MONTHLY_CAP_CENTS) if plan == "type1_booking" else total


def can_dispute(billable_since: datetime, now: datetime) -> bool:
    return now <= billable_since + timedelta(days=DISPUTE_DAYS)

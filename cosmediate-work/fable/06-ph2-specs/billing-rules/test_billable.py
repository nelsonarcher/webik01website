from datetime import datetime, timedelta

from billable import Booking, billable_state, can_dispute, is_new_client, monthly_fee_cents

T0 = datetime(2027, 3, 1, 10, 0)
DAY = timedelta(days=1)


def mk(i, status, contact="a", clinic=1, at=T0 + 7 * DAY, created=T0, existing=False):
    return Booking(i, clinic, contact, status, at, created, existing)


def test_unanswered_request_is_never_billable():
    assert billable_state(mk(1, "requested"), [], T0 + 60 * DAY) == "pending"
    assert billable_state(mk(1, "expired"), [], T0 + 60 * DAY) == "void"
    assert billable_state(mk(1, "declined"), [], T0 + 60 * DAY) == "void"


def test_cancelled_and_no_show_are_void():
    assert billable_state(mk(1, "cancelled"), [], T0 + 30 * DAY) == "void"
    assert billable_state(mk(1, "no_show"), [], T0 + 30 * DAY) == "void"


def test_confirmed_becomes_billable_three_days_after_appointment():
    b = mk(1, "confirmed")
    assert billable_state(b, [], T0 + 9 * DAY) == "pending"
    assert billable_state(b, [], T0 + 10 * DAY) == "billable"


def test_completed_is_billable_at_once():
    assert billable_state(mk(1, "completed"), [], T0 + 7 * DAY) == "billable"


def test_repeat_client_is_free():
    first = mk(1, "completed", created=T0 - 90 * DAY, at=T0 - 80 * DAY)
    second = mk(2, "completed")
    assert not is_new_client(second, [first, second])
    assert billable_state(second, [first, second], T0 + 30 * DAY) == "void"


def test_earlier_cancelled_booking_does_not_make_client_existing():
    first = mk(1, "cancelled", created=T0 - 90 * DAY)
    assert billable_state(mk(2, "completed"), [first], T0 + 30 * DAY) == "billable"


def test_same_person_at_another_clinic_is_new_there():
    other = mk(1, "completed", clinic=2, created=T0 - 90 * DAY)
    assert is_new_client(mk(2, "completed"), [other])


def test_clinic_flag_existing_client():
    assert billable_state(mk(1, "completed", existing=True), [], T0 + 30 * DAY) == "void"


def test_fees_and_type1_cap():
    assert monthly_fee_cents("per_client", 3) == 10500
    assert monthly_fee_cents("type1_booking", 4) == 10000
    assert monthly_fee_cents("type1_booking", 14) == 25000
    assert monthly_fee_cents("groei", 10) == 0
    assert monthly_fee_cents("groei", 14) == 6000
    assert monthly_fee_cents("pro", 14) == 0


def test_dispute_window():
    assert can_dispute(T0, T0 + 14 * DAY)
    assert not can_dispute(T0, T0 + 15 * DAY)

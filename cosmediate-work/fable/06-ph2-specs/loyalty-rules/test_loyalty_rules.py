from datetime import datetime, timedelta

import pytest

from loyalty_rules import Ledger, LoyaltyError, expected_cost_per_appointment

T0 = datetime(2027, 1, 10, 12, 0)
DAY = timedelta(days=1)


def test_appointment_points_pending_then_available():
    l = Ledger()
    l.earn_appointment(1, T0)
    assert l.balance(T0 + 13 * DAY) == 0
    assert l.balance(T0 + 14 * DAY) == 500


def test_one_earning_row_per_appointment():
    l = Ledger()
    a = l.earn_appointment(1, T0)
    b = l.earn_appointment(1, T0 + DAY)
    assert a is b and len(l.entries) == 1


def test_cancel_in_pending_period_voids():
    l = Ledger()
    l.earn_appointment(1, T0)
    l.cancel_appointment(1, T0 + 3 * DAY)
    assert l.balance(T0 + 30 * DAY) == 0


def test_cancel_after_available_claws_back():
    l = Ledger()
    l.earn_appointment(1, T0)
    l.earn_appointment(2, T0 + DAY)
    l.cancel_appointment(1, T0 + 20 * DAY)
    assert l.balance(T0 + 20 * DAY) == 500


def test_review_same_points_for_any_rating_and_only_once():
    l1, l2 = Ledger(), Ledger()
    for l, rating in ((l1, 1), (l2, 5)):
        l.earn_appointment(1, T0)
        l.earn_review(1, T0 + 15 * DAY, rating)
    assert l1.balance(T0 + 15 * DAY) == l2.balance(T0 + 15 * DAY) == 700
    with pytest.raises(LoyaltyError):
        l1.earn_review(1, T0 + 16 * DAY, 5)


def test_review_needs_appointment():
    with pytest.raises(LoyaltyError):
        Ledger().earn_review(9, T0, 5)


def test_yearly_cap_of_four_earning_appointments():
    l = Ledger()
    for i in range(4):
        assert l.earn_appointment(i, T0 + i * 30 * DAY) is not None
    assert l.earn_appointment(99, T0 + 150 * DAY) is None
    assert l.earn_appointment(100, T0 + 366 * DAY) is not None   # first one fell out of the window


def test_expiry_after_24_months():
    l = Ledger()
    l.earn_appointment(1, T0)
    assert l.balance(T0 + 729 * DAY) == 500
    assert l.balance(T0 + 731 * DAY) == 0


def test_redemption_refused_on_medical_and_prescription_treatments():
    l = Ledger()
    l.earn_appointment(1, T0)
    now = T0 + 20 * DAY
    with pytest.raises(LoyaltyError):
        l.redeem_treatment(300, now, medical_cosmetic=True)
    with pytest.raises(LoyaltyError):
        l.redeem_treatment(300, now, medical_cosmetic=False, involves_prescription_medicine=True)
    assert l.redeem_treatment(300, now, medical_cosmetic=False) == 300
    assert l.balance(now) == 200


def test_redemption_limits_and_balance():
    l = Ledger()
    for i in range(4):
        l.earn_appointment(i, T0 + i * DAY)
    now = T0 + 30 * DAY
    assert l.balance(now) == 2000
    with pytest.raises(LoyaltyError):
        l.redeem_treatment(2600, now, medical_cosmetic=False)      # more than the balance
    with pytest.raises(LoyaltyError):
        l.redeem_webshop(1000, now, basket_cents=2000)             # above 30% of the basket
    assert l.redeem_webshop(600, now, basket_cents=2000) == 600
    with pytest.raises(LoyaltyError):
        l.redeem_webshop(0, now, basket_cents=2000)


def test_minors_excluded():
    with pytest.raises(LoyaltyError):
        Ledger().earn_appointment(1, T0, adult=False)


def test_expected_cost_matches_spec():
    assert expected_cost_per_appointment() == 4.48

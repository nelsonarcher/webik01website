from dataclasses import replace

from ranking import Clinic, organic_score, public_average, rank, response_component

BASE = Clinic(1, "A", verified=True, verified_ratings=(5, 5, 4, 5, 4, 5), median_response_hours=4,
              days_since_profile_update=10)


def test_public_average_hidden_below_five_reviews():
    assert public_average(replace(BASE, verified_ratings=(5, 5, 5, 5))) is None
    assert public_average(BASE) == 4.7


def test_few_reviews_weigh_less():
    one_five = replace(BASE, verified_ratings=(5,))
    many_good = replace(BASE, verified_ratings=(5, 4) * 20)
    assert organic_score(many_good) > organic_score(one_five)


def test_verification_matters():
    assert organic_score(BASE) > organic_score(replace(BASE, verified=False))


def test_response_time_scale():
    assert response_component(replace(BASE, median_response_hours=1)) == 1.0
    assert response_component(replace(BASE, median_response_hours=72)) == 0.0
    assert response_component(replace(BASE, median_response_hours=None)) == 0.5


def test_paying_does_not_change_organic_order():
    a = replace(BASE, id=1, name="A")
    b = replace(BASE, id=2, name="B", verified_ratings=(3, 3, 3, 3, 3))
    plain = [c.id for c in rank([a, b])["organic"]]
    paid = [c.id for c in rank([a, replace(b, sponsored=True)])["organic"]]
    assert plain == paid == [1, 2]


def test_sponsored_max_three_verified_only_and_still_in_organic():
    cs = [replace(BASE, id=i, name=f"C{i}", sponsored=True) for i in range(5)]
    cs.append(replace(BASE, id=9, name="U", verified=False, sponsored=True))
    out = rank(cs)
    assert len(out["sponsored"]) == 3
    assert all(c.verified for c in out["sponsored"])
    assert len(out["organic"]) == 6


def test_non_matching_clinics_left_out_and_distance_breaks_ties():
    near = replace(BASE, id=1, name="Near", distance_km=2)
    far = replace(BASE, id=2, name="Far", distance_km=20)
    other = replace(BASE, id=3, name="Other", matches_query=False)
    assert [c.id for c in rank([far, other, near])["organic"]] == [1, 2]

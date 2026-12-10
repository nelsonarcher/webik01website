import revenue_model as rm


def test_base_case_matches_strategy_document():
    base = rm.mrr(rm.SCENARIOS[1])
    # same numbers as the month-12 table in ../02-pricing-strategy.md
    assert base == {"Groei": 1188, "Pro": 796, "Per klant": 2100, "Type 1 module": 1000,
                    "Featured": 894, "Analytics Pro": 245, "Total MRR": 6223}


def test_type1_cap_and_groei_overage():
    s = rm.Scenario("x", 1, 0, 0, 1, 20, 20, 0, 0, 0)
    out = rm.mrr(s)
    assert out["Type 1 module"] == 250           # capped
    assert out["Groei"] == 99 + 10 * 15          # 10 above the included 10


def test_breakeven():
    assert 2.8 < rm.breakeven_confirmed_for_groei() < 2.9

"""Property-based tests (hypothesis): invariants that must hold for ANY valid input, not just examples."""
import math

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from agrisetu_ml.agronomy import plot_adjustment, suitability
from agrisetu_ml.economics import COST_HEADS, economics, estimate_costs
from agrisetu_ml.farm_plan import FarmPlanError, farm_plan
from agrisetu_ml.fertilizer import fertiliser_plan
from agrisetu_ml.predictors import yield_predictor
from agrisetu_ml.reference import CROPS, IRRIGATION, SEASONS, SOIL_TYPES
from agrisetu_ml.sharing import TEMPLATES, sharing_analysis

crops = st.sampled_from(sorted(CROPS))
acres = st.floats(min_value=0.1, max_value=500, allow_nan=False)
money = st.floats(min_value=0, max_value=5e6, allow_nan=False)
opt = lambda s: st.one_of(st.none(), s)  # noqa: E731
FAST = settings(max_examples=150, deadline=None, suppress_health_check=[HealthCheck.too_slow])


# ------------------------------------------------------------------ fertiliser
@FAST
@given(crop=crops, a=acres, n1=st.floats(50, 900), n2=st.floats(50, 900), p=st.floats(1, 80), k=st.floats(30, 600))
def test_more_soil_nitrogen_never_means_more_nitrogen_fertiliser(crop, a, n1, n2, p, k):
    lo, hi = sorted([n1, n2])
    f_lo = fertiliser_plan(crop, a, lo, p, k)
    f_hi = fertiliser_plan(crop, a, hi, p, k)
    assert f_hi["nitrogen_requirement_kg_per_ha"] <= f_lo["nitrogen_requirement_kg_per_ha"]


@FAST
@given(crop=crops, a=acres, n=opt(st.floats(50, 900)), p=opt(st.floats(1, 80)), k=opt(st.floats(30, 600)))
def test_fertiliser_quantities_scale_with_area_and_bags_cover_quantity(crop, a, n, p, k):
    f1 = fertiliser_plan(crop, a, n, p, k)
    f2 = fertiliser_plan(crop, a * 2, n, p, k)
    for x1, x2 in zip(f1["fertilizer_recommendations"], f2["fertilizer_recommendations"]):
        assert x2["quantity_kg"] == pytest.approx(2 * x1["quantity_kg"], rel=0.01, abs=0.2)
        assert x1["bags"] * x1["bag_size_kg"] >= x1["quantity_kg"] - 1e-6
        assert x1["quantity_kg"] >= 0 and x1["cost_rs"] >= 0
    # nutrient balance: N supplied by DAP + urea equals the requirement (unless DAP alone exceeds it)
    per_ha = {x["fertilizer"]: x["quantity_kg"] / (a * 0.4047) for x in f1["fertilizer_recommendations"]}
    n_supplied = per_ha["DAP"] * 0.18 + per_ha["UREA"] * 0.46
    assert n_supplied == pytest.approx(max(f1["nitrogen_requirement_kg_per_ha"], per_ha["DAP"] * 0.18), rel=0.02, abs=1)


# ------------------------------------------------------------------ economics
@FAST
@given(crop=crops, a=acres, y=st.floats(0.5, 1500), price=opt(st.floats(100, 20000)),
       irr=st.sampled_from(IRRIGATION))
def test_profit_identity_and_linearity(crop, a, y, price, irr):
    ref = yield_predictor().reference_yield.get(crop, 10)
    fert = fertiliser_plan(crop, a)["total_cost_rs"]
    c = estimate_costs(crop, a, irr, fert, ref)
    assert c["total_cost_rs"] == sum(c["cost_breakdown_rs"].values())
    assert set(c["cost_breakdown_rs"]) == set(COST_HEADS)
    if irr == "none":
        assert c["cost_breakdown_rs"]["irrigation"] == 0
    e = economics(crop, a, y, y * 0.8, y * 1.2, c, price)
    rev, pe = e["revenue_estimation"]["gross_revenue_rs"], e["profit_estimation"]
    assert abs(rev - c["total_cost_rs"] - pe["net_profit_rs"]) <= 1
    assert pe["bad_year_profit_rs"] <= pe["net_profit_rs"] <= pe["good_year_profit_rs"] + 1
    if pe["break_even_price_per_quintal_rs"]:
        # at the break-even price, revenue ~= cost
        prod = y * a * 0.4047          # break-even price is shown rounded to the rupee
        assert abs(prod * pe["break_even_price_per_quintal_rs"] - c["total_cost_rs"]) <= prod * 0.5 + 1


@FAST
@given(o=st.fixed_dictionaries({h: money for h in COST_HEADS}))
def test_cost_overrides_are_used_verbatim(o):
    c = estimate_costs("wheat", 2, "canal", 1000, 35, o)
    for h, v in o.items():
        assert c["cost_breakdown_rs"][h] == round(v * 2)
        assert c["cost_sources"][h] == "USER_INPUT"


# ------------------------------------------------------------------ sharing
costs_st = st.fixed_dictionaries({h: st.floats(0, 3e5) for h in COST_HEADS})


@FAST
@given(rev=money, costs=costs_st, land=st.floats(0, 5e5), pct=opt(st.integers(10, 90)),
       custom=opt(st.fixed_dictionaries({h: st.floats(0, 1) for h in COST_HEADS})))
def test_sharing_money_is_conserved(rev, costs, land, pct, custom):
    r = sharing_analysis(rev, costs, land, pct, custom, bad_revenue=rev * 0.6)
    total_cost = sum(costs.values())
    for s in r["scenarios"] + [r["selected"]]:
        ps, pf = s["produce_share_mode"], s["profit_share_mode"]
        assert abs(ps["owner_gross_income_rs"] + ps["farmer_gross_income_rs"] - rev) <= 2
        assert abs(s["owner_expenses_rs"] + s["farmer_expenses_rs"] - total_cost) <= len(COST_HEADS) + 1
        assert abs(pf["owner_final_settlement_rs"] + pf["farmer_final_settlement_rs"] - rev) <= 3
        assert s["farmer_share_pct"] + s["owner_share_pct"] == 100
        for h, a in s["cost_allocation"].items():
            assert a["owner_rs"] >= 0 and a["farmer_rs"] >= 0
    if pct:
        assert r["selected"]["farmer_share_pct"] == pct
    assert r["recommended_farmer_share_pct"] in TEMPLATES
    assert r["viable"] == (rev - total_cost > 0)


@FAST
@given(rev=st.floats(1e5, 5e6), costs=costs_st)
def test_more_farmer_inputs_never_lower_farmer_share_in_templates(rev, costs):
    """Templates are ordered: a higher farmer % never makes the owner pay MORE for any cost head."""
    pcts = sorted(TEMPLATES)
    for a, b in zip(pcts, pcts[1:]):
        for h in COST_HEADS:
            assert TEMPLATES[b]["owner_pays"][h] <= TEMPLATES[a]["owner_pays"][h]


# ------------------------------------------------------------------ agronomy
@FAST
@given(crop=crops, t=st.floats(-5, 50), r=st.floats(0, 5000), irr=st.sampled_from(IRRIGATION),
       ph=st.floats(3, 10), soil=st.sampled_from(SOIL_TYPES), season=st.sampled_from(SEASONS))
def test_suitability_bounded(crop, t, r, irr, ph, soil, season):
    s = suitability(crop, t, r, irr, ph, soil, season)
    assert 0 <= s["score"] <= 100
    assert all(0 <= v <= 1 for v in s["factors"].values())
    assert 0.5 <= plot_adjustment(s["score"]) <= 1.10


@FAST
@given(crop=crops, r=st.floats(0, 3000), soil=st.sampled_from(SOIL_TYPES))
def test_irrigation_never_hurts_suitability(crop, r, soil):
    rain = suitability(crop, 25, r, "none", 7, soil)["score"]
    irrigated = suitability(crop, 25, r, "borewell", 7, soil)["score"]
    assert irrigated >= rain - 1e-9


# ------------------------------------------------------------------ whole pipeline fuzz
STATES = ["Madhya Pradesh", "Punjab", "Uttar Pradesh", "Maharashtra", "Rajasthan", "Karnataka", "Bihar",
          "West Bengal", "Gujarat", "Tamil Nadu", "Odisha", "Assam", "Haryana", "Telangana", "Kerala"]


@settings(max_examples=120, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(state=st.sampled_from(STATES), season=st.sampled_from(SEASONS), a=st.floats(0.1, 200),
       soil=st.sampled_from(SOIL_TYPES), irr=st.sampled_from(IRRIGATION), t=st.floats(5, 45),
       rain=opt(st.floats(0, 4000)), ph=opt(st.floats(3.5, 9.5)), n=opt(st.floats(0, 900)),
       share=opt(st.sampled_from([0.4, 0.5, 60, 67, 75, 33])), hum=opt(st.floats(10, 100)))
def test_farm_plan_never_crashes_and_is_consistent(state, season, a, soil, irr, t, rain, ph, n, share, hum):
    x = dict(state=state, season=season, land_size_acres=a, soil_type=soil, irrigation=irr, temperature=t,
             rainfall_mm=rain, ph=ph, nitrogen=n, farmer_share=share, humidity=hum)
    try:
        p = farm_plan(x)
    except FarmPlanError:
        return                                       # a clear validation error is an acceptable outcome
    cr, y, pe = p["crop_recommendation"], p["yield_prediction"], p["profit_estimation"]
    assert season in CROPS[cr["recommended_crop"]]["seasons"] or cr["recommended_crop"] == "sugarcane"
    assert y["range_total_quintal"][0] <= y["total_production_quintal"] <= y["range_total_quintal"][1] + 0.1
    assert y["total_production_quintal"] == pytest.approx(y["expected_yield_q_per_ha"] * a * 0.4047, rel=0.01, abs=0.2)
    assert abs(p["revenue_estimation"]["gross_revenue_rs"] - p["cost_estimation"]["total_cost_rs"] - pe["net_profit_rs"]) <= 2
    for v in (pe["net_profit_rs"], pe["bad_year_profit_rs"], p["revenue_estimation"]["gross_revenue_rs"]):
        assert math.isfinite(v)
    assert cr["confidence"] is None or 0 <= cr["confidence"] <= 1
    assert p["value_sources"]["profit"] == "CALCULATED"
    if share is not None:
        exp = int(round(share * 100 if share <= 1 else share))
        assert p["profit_sharing"]["selected"]["farmer_share_pct"] == exp

"""Tests for the AI engine.   cd ml && python -m pytest -q"""
import os
import sys

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agrisetu_ml.datasets import add_history_features  # noqa: E402
from agrisetu_ml.farm_plan import FarmPlanError, farm_plan  # noqa: E402
from agrisetu_ml.fertilizer import fertiliser_plan  # noqa: E402
from agrisetu_ml.predictors import crop_recommender, yield_predictor  # noqa: E402
from agrisetu_ml.reference import CROPS  # noqa: E402
from api import app  # noqa: E402

client = TestClient(app)
PLAN = dict(state="Madhya Pradesh", district="Sehore", season="kharif", land_size_acres=5, soil_type="black",
            irrigation="borewell", temperature=27.5, humidity=78, rainfall_mm=950, ph=7.6,
            nitrogen=240, phosphorus=14, potassium=320, organic_carbon=0.45)


# ---------------------------------------------------------------- data / leakage
def test_history_features_use_only_past_years():
    d = pd.DataFrame({"state": "S", "district": "D", "crop": "wheat", "season": "Rabi",
                      "year": [2001, 2002, 2003], "area": [100.0] * 3, "production": [100.0, 200.0, 400.0]})
    d["log_yield"] = np.log(d.production / d.area)
    out = add_history_features(d).sort_values("year")
    assert np.isnan(out.lag1.iloc[0])                              # first year has no history
    assert out.lag1.iloc[2] == pytest.approx(np.log(2.0))          # 2003 sees 2002 only
    assert out.hist_mean.iloc[2] == pytest.approx(np.mean([0, np.log(2.0)]))


def test_units_rice_is_paddy_and_cotton_is_kapas():
    assert CROPS["rice"]["q_per_unit"] == pytest.approx(10 / 0.67, rel=1e-3)
    assert CROPS["cotton"]["q_per_unit"] == 5


# ---------------------------------------------------------------- Model 1
def test_crop_model_on_a_dataset_row():
    r = crop_recommender("full").predict(dict(N=90, P=42, K=43, temperature=20.9, humidity=82, ph=6.5, rainfall=203))
    assert r["recommended_crop"] == "rice" and r["confidence"] > 0.8


def test_crop_model_warns_outside_training_range():
    r = crop_recommender("full").predict(dict(N=500, P=42, K=43, temperature=20.9, humidity=82, ph=6.5, rainfall=203))
    assert any("outside the training data" in w for w in r["warnings"])


# ---------------------------------------------------------------- Model 2
@pytest.mark.parametrize("crop,state,season,lo,hi", [
    ("wheat", "Punjab", "rabi", 40, 60),            # Punjab wheat ~ 45-50 q/ha
    ("wheat", "Madhya Pradesh", "rabi", 22, 42),
    ("rice", "Punjab", "kharif", 50, 75),           # paddy ~ 6 t/ha
    ("soybean", "Madhya Pradesh", "kharif", 6, 16),
])
def test_yield_in_realistic_range(crop, state, season, lo, hi):
    r = yield_predictor().predict(crop, state, season)
    assert lo <= r["yield_q_per_ha"] <= hi
    assert r["yield_q_per_ha_low"] <= r["yield_q_per_ha"] <= r["yield_q_per_ha_high"]


def test_unknown_state_falls_back_to_national():
    r = yield_predictor().predict("wheat", "Atlantis", "rabi")
    assert r["level"] == "national average" and r["warnings"]


# ---------------------------------------------------------------- fertiliser
def test_fertiliser_high_soil_n_needs_less_urea():
    low = fertiliser_plan("wheat", 1, soil_n=200, soil_p=15, soil_k=200)
    high = fertiliser_plan("wheat", 1, soil_n=600, soil_p=15, soil_k=200)
    urea = lambda p: next(x for x in p["fertilizer_recommendations"] if x["fertilizer"] == "UREA")["quantity_kg"]
    assert urea(high) < urea(low)


def test_legume_all_basal():
    assert "sowing" in fertiliser_plan("gram", 1)["schedule"][0]


# ---------------------------------------------------------------- farm plan
@pytest.fixture(scope="module")
def plan():
    return farm_plan(PLAN)


def test_profit_equals_revenue_minus_cost(plan):
    assert abs(plan["revenue_estimation"]["gross_revenue_rs"] - plan["cost_estimation"]["total_cost_rs"]
               - plan["profit_estimation"]["net_profit_rs"]) <= 2


def test_every_scenario_balances(plan):
    rev = plan["revenue_estimation"]["gross_revenue_rs"]
    cost = plan["cost_estimation"]["total_cost_rs"]
    for s in plan["profit_sharing"]["scenarios"]:
        assert abs(s["owner_expenses_rs"] + s["farmer_expenses_rs"] - cost) <= 7
        ps, pf = s["produce_share_mode"], s["profit_share_mode"]
        assert abs(ps["owner_gross_income_rs"] + ps["farmer_gross_income_rs"] - rev) <= 2
        assert abs(pf["owner_final_settlement_rs"] + pf["farmer_final_settlement_rs"] - rev) <= 2


def test_75_percent_farmer_means_owner_gives_land_only(plan):
    s = next(x for x in plan["profit_sharing"]["scenarios"] if x["farmer_share_pct"] == 75)
    assert s["owner_expenses_rs"] == 0 and s["responsibility_allocation"]["owner"] == ["Land"]


def test_production_scales_with_land():
    a = farm_plan({**PLAN, "crop": "soybean", "land_size_acres": 2})["yield_prediction"]["total_production_quintal"]
    b = farm_plan({**PLAN, "crop": "soybean", "land_size_acres": 4})["yield_prediction"]["total_production_quintal"]
    assert b == pytest.approx(2 * a, rel=0.01)


def test_value_sources_present(plan):
    assert plan["value_sources"]["profit"] == "CALCULATED"
    assert plan["value_sources"]["area_yield"] == "MODEL_PREDICTION"


def test_bad_inputs():
    with pytest.raises(FarmPlanError):
        farm_plan({**PLAN, "crop": "wheat"})             # wheat is rabi
    with pytest.raises(FarmPlanError):
        farm_plan({**PLAN, "state": "Atlantis"})
    with pytest.raises(FarmPlanError):
        farm_plan({k: v for k, v in PLAN.items() if k != "soil_type"})


# ---------------------------------------------------------------- API
def test_api_endpoints():
    assert client.post("/api/farm-plan", json=PLAN).status_code == 200
    assert client.post("/api/farm-plan", json={**PLAN, "farmer_share": 0.6}).json()["profit_sharing"]["selected"][
        "farmer_share_pct"] == 60
    assert client.post("/api/predict/yield", json=dict(crop="wheat", state="Punjab", season="rabi")).status_code == 200
    assert client.post("/api/predict/crop", json=dict(N=90, P=42, K=43, temperature=21, humidity=82, ph=6.5,
                                                      rainfall=203)).json()["recommended_crop"] == "rice"
    assert client.post("/api/predict/fertilizer", json=dict(crop="wheat", land_size_acres=2)).status_code == 200
    r = client.post("/api/calculate/share", json=dict(gross_revenue_rs=100000, land_value_rs=10000, farmer_share=0.75,
                                                      costs_rs={"seeds": 5000, "labour": 20000}))
    assert r.json()["selected"]["farmer_share_pct"] == 75
    assert client.post("/api/farm-plan", json={**PLAN, "season": "monsoon"}).status_code == 422
    assert "Madhya Pradesh" in client.get("/api/meta/states").json()


# ---------------------------------------------------------------- real-world regression cases
USER_CASE = dict(state="Madhya Pradesh", district="Sehore", season="kharif", land_size_acres=5, soil_type="black",
                 irrigation="borewell", temperature=30, rainfall_mm=75, ph=7.2, nitrogen=80, phosphorus=40,
                 potassium=50, organic_carbon=0.8, crop="soybean", market_price=4500, farmer_share=75)


def test_disaster_last_record_is_not_the_base():
    """Sehore's last soybean record is the 2013 excess-rain failure (4.8 q/ha); a 2026 plan must not anchor on it.
    SOPA 2024: MP soybean ~10.6 q/ha."""
    r = yield_predictor().predict("soybean", "Madhya Pradesh", "kharif", "Sehore", irrigation="none")
    assert r["history"]["uses_normal_year_model"] and 8 <= r["yield_q_per_ha"] <= 14
    state = yield_predictor().predict("soybean", "Madhya Pradesh", "kharif")
    assert abs(state["yield_q_per_ha"] - 10.65) / 10.65 < 0.2


def test_user_case_warnings_and_forced_crop():
    p = farm_plan(USER_CASE)
    text = " ".join(p["warnings"])
    assert "of the normal here" in text and "IMD district normal (Sehore)" in text and "Kaggle" in text
    cr = p["crop_recommendation"]
    assert cr["chosen_by_user"] and cr["confidence"] is not None and cr["confidence"] < 1
    assert cr["alternatives"]                                          # other local crops still compared
    assert 3 <= p["yield_prediction"]["expected_yield_q_per_acre"] <= 6
    assert p["revenue_estimation"]["price_source"] == "USER_INPUT"


def test_top_pick_is_established_locally():
    p = farm_plan(dict(state="Madhya Pradesh", district="Sehore", season="kharif", land_size_acres=5,
                       soil_type="black", irrigation="none", temperature=27, rainfall_mm=950, ph=7.6))
    cr = p["crop_recommendation"]
    assert cr["grown_locally_area_share_pct"] >= 5                     # never a rare crop as the top pick
    assert cr["recommended_crop"] in ("soybean", "rice")               # Sehore's established kharif crops
    assert any(o["crop"] == "jowar" for o in cr["opportunities"])      # rare but profitable -> opportunity
    wb = farm_plan(dict(state="West Bengal", season="kharif", land_size_acres=2, soil_type="alluvial",
                        irrigation="limited", temperature=29, rainfall_mm=1400, ph=6.3))
    assert wb["crop_recommendation"]["recommended_crop"] == "rice"


def test_loss_case_says_no_fair_split():
    p = farm_plan({**PLAN, "crop": "soybean", "market_price": 1500})
    assert p["profit_estimation"]["net_profit_rs"] < 0
    assert p["profit_sharing"]["viable"] is False and "LOSS" in p["profit_sharing"]["recommendation_reason"]


def test_soybean_default_price_is_mandi_adjusted():
    p = farm_plan({**PLAN, "crop": "soybean"})
    assert p["revenue_estimation"]["price_per_quintal_rs"] < p["revenue_estimation"]["msp_rs"]


# type-confusion regressions (full fuzzing: tests/test_type_confusion.py). Each of these used to crash with
# AttributeError / TypeError / ValueError instead of a clean FarmPlanError (-> HTTP 422).
@pytest.mark.parametrize("field,value", [("farmer_share", "abc"), ("state", 123), ("district", 7),
                                         ("market_prices", [4500]), ("custom_owner_pays", {"labour": "half"}),
                                         ("cost_overrides_per_acre", {"seed": 1000}), ("crop", ["soybean"]),
                                         ("land_size_acres", True)])
def test_type_confusion_is_a_clean_error(field, value):
    with pytest.raises(FarmPlanError):
        farm_plan({**PLAN, field: value})


# ---- Purnia (Bihar) kharif maize user test, Oct 2026 ----------------------------------------------------------
PURNIA = dict(state="Bihar", district="Purnia", season="kharif", land_size_acres=6, soil_type="alluvial",
              irrigation="borewell", temperature=29, ph=6.8, nitrogen=85, phosphorus=45, potassium=55,
              organic_carbon=1.2)


def test_trend_factor_is_season_specific_for_multi_season_crops():
    """Bihar maize: rabi yields boomed (38 -> 74 q/ha) while kharif fell (26 -> 22 q/ha). The all-season factor
    (1.334) used to inflate kharif maize by a third."""
    from agrisetu_ml.trend import lookup_trend
    t = yield_predictor().trend
    assert lookup_trend(t, "Bihar", "maize", "kharif")[0] < 1.0
    assert lookup_trend(t, "Bihar", "maize", "rabi")[0] > 1.2


def test_purnia_kharif_maize_yield_is_realistic():
    """Recorded Bihar kharif maize 2016-19: 20.8-25.9 q/ha; Purnia 2010-14 median 27 q/ha."""
    p = farm_plan({**PURNIA, "crop": "maize"})
    assert 20 <= p["yield_prediction"]["expected_yield_q_per_ha"] <= 32


def test_crop_seasons_that_stopped_long_ago_are_not_local_crops():
    """Purnia sunflower: kharif records end in 2005, rabi only since 2006."""
    yp = yield_predictor()
    assert "sunflower" not in yp.locally_grown("Bihar", "Purnia", "kharif")
    assert "sunflower" in yp.locally_grown("Bihar", "Purnia", "rabi")
    p = farm_plan(PURNIA)
    assert p["crop_recommendation"]["recommended_crop"] == "rice"      # Seemanchal kharif = paddy, maize in rabi
    assert all(a["crop"] != "sunflower" for a in p["crop_recommendation"]["alternatives"])


# ---- all-India sweep findings, Oct 2026 ------------------------------------------------------------------------
def test_winter_rice_is_kharif_rice():
    """'Winter' rice in the data is aman/aghani paddy (kharif). It was treated as rabi and dropped, so eastern
    India's kharif paddy came only from the small, low-yield 'Autumn' (aus) crop."""
    from agrisetu_ml.datasets import load_district_production
    d = load_district_production()
    assert "Winter" not in set(d[d.crop == "rice"].season)
    yp = yield_predictor()
    for st, lo, hi in (("Odisha", 25, 42), ("Bihar", 28, 45), ("West Bengal", 35, 55), ("Assam", 25, 42)):
        y = yp.predict("rice", st, "kharif")["yield_q_per_ha"]
        assert lo <= y <= hi, (st, y)


def test_long_duration_crops_get_rain_of_their_whole_season():
    """Spring sugarcane (330 days) lives through the monsoon; it used to be judged on Mar-May rain only
    (suitability 28 with canal water -> plot yield halved)."""
    from agrisetu_ml.agronomy import suitability
    from agrisetu_ml.climate_normals import rain_after_season
    extra, months = rain_after_season("Uttar Pradesh", "Muzaffarnagar", "zaid", 330)
    assert "JUL" in months and extra > 500
    assert suitability("sugarcane", 31, 40, "canal", 7.0, "alluvial", "zaid", extra)["score"] >= 80
    assert rain_after_season("Uttar Pradesh", "Muzaffarnagar", "kharif", 120) == (0.0, [])


def test_costs_scale_with_productivity():
    from agrisetu_ml.economics import estimate_costs
    lo = estimate_costs("maize", 1, "canal", 0, 33.6, expected_yield_q_ha=17)["total_cost_rs"]
    mid = estimate_costs("maize", 1, "canal", 0, 33.6, expected_yield_q_ha=33.6)["total_cost_rs"]
    hi = estimate_costs("maize", 1, "canal", 0, 33.6, expected_yield_q_ha=67)["total_cost_rs"]
    assert lo < mid < hi and hi / lo < 67 / 17          # less than proportional (elasticity 0.5)


def test_implausible_unit_errors_removed():
    from agrisetu_ml.datasets import load_district_production
    d = load_district_production()
    cg = d[(d.state == "Chhattisgarh") & (d.crop == "sugarcane")]
    assert cg.empty or cg.yield_q_ha.median() >= 200


def test_post_2015_factor_matches_recent_state_record():
    """Calibrated against the model's own state prediction: Bihar kharif paddy recorded 2016-20 ~35 q/ha."""
    yp = yield_predictor()
    assert 31 <= yp.predict("rice", "Bihar", "kharif")["yield_q_per_ha"] <= 39
    assert 9.5 <= yp.predict("soybean", "Madhya Pradesh", "kharif")["yield_q_per_ha"] <= 11.8   # SOPA 2024: 10.65

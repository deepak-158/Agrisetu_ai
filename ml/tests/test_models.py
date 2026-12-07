"""Model artefacts, reported metrics, determinism, uncertainty bands, horizon logic."""
import json
import os

import numpy as np
import pytest

from agrisetu_ml.datasets import MODELS, REPORTS
from agrisetu_ml.predictors import crop_recommender, yield_predictor
from agrisetu_ml.reference import CROPS


def report(name):
    with open(os.path.join(REPORTS, name)) as f:
        return json.load(f)


@pytest.mark.parametrize("f", ["crop_model_full.joblib", "crop_model_climate_only.joblib", "yield_model.joblib"])
def test_artefacts_exist(f):
    assert os.path.getsize(os.path.join(MODELS, f)) > 1000


def test_crop_model_report():
    r = report("crop_model_report.json")
    assert r["dataset_audit"]["missing_values"] == 0 and r["dataset_audit"]["classes"] == 22
    assert r["full"]["test"]["accuracy"] >= 0.97 and r["climate_only"]["test"]["accuracy"] >= 0.90
    assert len(r["full"]["cv_comparison"]) == 7                      # 7 algorithms compared


def test_yield_model_beats_naive_baselines():
    r = report("yield_model_report.json")
    mc = r["model_comparison"]
    best = mc[r["selected_model"]]["test"]
    for naive in ("naive_last_year", "naive_3yr_average"):
        assert best["median_abs_pct_error"] <= mc[naive]["test"]["median_abs_pct_error"]
        assert best["rmse_log"] <= mc[naive]["test"]["rmse_log"]
    assert r["uncertainty_band_p10_p90_coverage_on_test_pct"] >= 70


def test_long_horizon_model_is_better_after_bad_years():
    lh = report("yield_model_report.json")["long_horizon_test"]
    bad = lh["last_record_was_a_bad_year"]
    assert bad["normal_year_model"]["median_abs_pct_error"] < bad["next_season_model"]["median_abs_pct_error"]
    assert bad["normal_year_model"]["median_abs_pct_error"] < bad["naive_last_record"]["median_abs_pct_error"]


def test_real_world_backtests():
    bt = report("real_world_backtest.json")
    assert bt["pairs"] >= 50 and bt["median_abs_pct_error"] <= 15 and bt["within_20pct"] >= 60
    tv = report("trend_validation.json")
    assert tv["pairs"] >= 100
    assert tv["with_trend"]["median_abs_pct_error"] < tv["no_trend"]["median_abs_pct_error"]
    assert abs(tv["with_trend"]["median_bias_pct"]) < abs(tv["no_trend"]["median_bias_pct"])


def test_predictions_are_deterministic():
    yp = yield_predictor()
    a = yp.predict("wheat", "Punjab", "rabi", "Ludhiana", 60)
    b = yp.predict("wheat", "Punjab", "rabi", "Ludhiana", 60)
    assert a == b


@pytest.mark.parametrize("crop", sorted(CROPS))
def test_every_crop_predicts_with_ordered_band(crop):
    yp = yield_predictor()
    state = {"sugarcane": "Uttar Pradesh", "cotton": "Gujarat", "ragi": "Karnataka", "potato": "Uttar Pradesh",
             "onion": "Maharashtra", "soybean": "Madhya Pradesh", "groundnut": "Gujarat", "sunflower": "Karnataka",
             "masoor": "Madhya Pradesh", "barley": "Rajasthan", "mustard": "Rajasthan", "bajra": "Rajasthan",
             "jowar": "Maharashtra", "sesamum": "Rajasthan"}.get(crop, "Uttar Pradesh")
    r = yp.predict(crop, state, CROPS[crop]["seasons"][0])
    assert r["yield_q_per_ha_low"] <= r["yield_q_per_ha"] <= r["yield_q_per_ha_high"]
    assert np.isfinite(r["yield_q_per_ha"]) and r["yield_q_per_ha"] > 0


def test_horizon_switch():
    yp = yield_predictor()
    last = yp.predict("wheat", "Punjab", "rabi", "Ludhiana")["history"]["last_recorded_year"]
    near = yp.predict("wheat", "Punjab", "rabi", "Ludhiana", target_year=last + 1)
    far = yp.predict("wheat", "Punjab", "rabi", "Ludhiana", target_year=last + 10)
    assert not near["history"]["uses_normal_year_model"] and far["history"]["uses_normal_year_model"]


def test_rain_response_direction():
    """Severe drought must not raise rainfed yield; normal rain must beat a 45 % deficit."""
    yp = yield_predictor()
    normal = yp.predict("soybean", "Madhya Pradesh", "kharif", "Sehore", 1067.5)["yield_q_per_ha"]
    drought = yp.predict("soybean", "Madhya Pradesh", "kharif", "Sehore", 590)["yield_q_per_ha"]
    assert drought < normal


def test_anomaly_is_measured_against_district_normal():
    yp = yield_predictor()
    h = yp.predict("soybean", "Maharashtra", "kharif", "Latur", 752.5)["history"]
    assert abs(h["rain_anomaly_vs_local_normal_pct"]) < 1 and "Latur" in h["local_rain_normal_source"]


def test_rain_anomaly_is_capped():
    yp = yield_predictor()
    r = yp.predict("rice", "Punjab", "kharif", "Ludhiana", 5000)
    assert any("capped" in w for w in r["warnings"])
    assert np.isfinite(r["yield_q_per_ha"])


def test_crop_classifier_warns_outside_range_and_low_confidence():
    r = crop_recommender("full").predict(dict(N=500, P=42, K=43, temperature=20.9, humidity=82, ph=6.5, rainfall=203))
    assert any("outside the training data" in w for w in r["warnings"])
    with pytest.raises(ValueError):
        crop_recommender("full").predict(dict(N=90, temperature=20))

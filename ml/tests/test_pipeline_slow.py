"""Full offline pipeline: retrain both models from the raw data, re-run the back-tests and the reference audit,
and check the results. Slow (~5 min), so it only runs with:  python -m pytest -m slow tests"""
import json
import os

import pytest

from agrisetu_ml import audit_reference, backtest, train_crop_model, train_yield_model
from agrisetu_ml.datasets import MODELS, REPORTS

pytestmark = pytest.mark.slow


def _load(name):
    with open(os.path.join(REPORTS, name)) as f:
        return json.load(f)


def test_retrain_crop_model():
    train_crop_model.main()
    r = _load("crop_model_report.json")
    assert r["full"]["test"]["accuracy"] >= 0.97
    assert os.path.exists(os.path.join(MODELS, "crop_model_full.joblib"))


def test_retrain_yield_model():
    train_yield_model.main()
    r = _load("yield_model_report.json")
    mc = r["model_comparison"]
    assert mc[r["selected_model"]]["test"]["median_abs_pct_error"] <= mc["naive_last_year"]["test"]["median_abs_pct_error"]
    assert "long_horizon_test" in r and "normal_year_model" in r


def test_backtests_after_retraining():
    from agrisetu_ml.predictors import yield_predictor
    yield_predictor.cache_clear()
    s, _ = backtest.main()
    assert s["median_abs_pct_error"] <= 15
    tv = backtest.trend_validation()
    assert tv["with_trend"]["median_abs_pct_error"] < tv["no_trend"]["median_abs_pct_error"]


def test_reference_audit_runs():
    out = audit_reference.main()
    assert all(v["ok"] for v in out["msp"].values())
    assert all(v["ok"] for v in out["fertiliser"].values())
    assert out["rainfall"]["districts_where_state_value_off_by_more_than_20pct"] > 0   # the problem that was fixed

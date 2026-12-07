"""
Real-world back-test: the deployed model (history up to 2015) predicts STATE yields for 2016-2019, which are
compared with the actual recorded state yields (Kaggle state file, government statistics) that the model never
saw. No trend factor is applied here (it is computed from these same years, so using it would be circular).

Run from ml/src:  python -m agrisetu_ml.backtest
"""
import json
import os

import numpy as np
import pandas as pd

from .datasets import REPORTS, load_state_production
from .predictors import yield_predictor
from .reference import CROPS
from .trend import _user_season, calibration_factors, compute_trend, lookup_trend

SEASON_OF = {"Kharif": "kharif", "Autumn": "kharif", "Rabi": "rabi", "Winter": "rabi", "Summer": "zaid",
             "Whole Year": "kharif"}


def main(top_n=60):
    yp = yield_predictor()
    s = load_state_production()
    s["season"] = s.Season.str.strip()
    s = s[s.season.isin(SEASON_OF)]
    recent = s[(s.year >= 2016) & (s.year <= 2019)]
    # biggest state-crop-season combinations by area (what matters in practice)
    key = ["state", "crop", "season"]
    area = recent.groupby(key).area.sum().sort_values(ascending=False)
    rows = []
    for (st, crop, season), _ in area.head(top_n * 2).items():
        us = SEASON_OF[season]
        if us not in CROPS[crop]["seasons"] and not (crop == "sugarcane"):
            continue
        g = recent[(recent.state == st) & (recent.crop == crop) & (recent.season == season)]
        actual = g.production.sum() / g.area.sum() * CROPS[crop]["q_per_unit"]
        try:
            pred = yp.predict(crop, st, us if us in CROPS[crop]["seasons"] else CROPS[crop]["seasons"][0],
                              target_year=2018)
        except ValueError:
            continue
        if pred["level"] == "national average":
            continue
        trend = pred["history"]["trend_factor_to_2020"]
        rows.append({"state": st, "crop": crop, "season": season, "actual_2016_19_q_ha": round(actual, 2),
                     "predicted_q_ha": round(pred["yield_q_per_ha"] / trend, 2)})
        if len(rows) >= top_n:
            break
    df = pd.DataFrame(rows)
    df["pct_error"] = ((df.predicted_q_ha / df.actual_2016_19_q_ha - 1) * 100).round(1)
    summary = {
        "setup": "history <= 2015 -> predict 2016-2019 state yields (no trend factor); largest state-crop pairs by area",
        "pairs": int(len(df)),
        "median_abs_pct_error": round(float(df.pct_error.abs().median()), 1),
        "within_20pct": round(float((df.pct_error.abs() <= 20).mean() * 100), 1),
        "median_bias_pct": round(float(df.pct_error.median()), 1),
        "note": "Negative bias = model is below actual, mostly because yields kept rising after 2015 (the trend "
                "factor used in deployment corrects this).",
    }
    os.makedirs(REPORTS, exist_ok=True)
    df.to_csv(os.path.join(REPORTS, "real_world_backtest_2016_2019.csv"), index=False)
    with open(os.path.join(REPORTS, "real_world_backtest.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    print(df.sort_values("pct_error").to_string(index=False))
    return summary, df


def trend_validation(min_area_ha=50000):
    """Is the post-2015 trend factor right? Build it from 2016-18 only and test on the recorded 2019 yield
    (held out) of every state x crop x SEASON with >= 50,000 ha. Compares no trend, the old all-season factor
    and the season-specific factor that is deployed."""
    yp = yield_predictor()
    s = load_state_production()
    s["useason"] = [_user_season(ds, c) for ds, c in zip(s.Season, s.crop)]
    t = compute_trend(s[s.year <= 2018], new_years=(2016, 2018))
    calib = calibration_factors(yp, s[s.year <= 2018], years=(2016, 2018))
    rows = []
    for (st, c, us), r in s[(s.year == 2019) & s.useason.notna()].groupby(["state", "crop", "useason"])[
            ["production", "area"]].sum().iterrows():
        if r.area < min_area_ha:
            continue
        season = CROPS[c]["seasons"][0] if us == "all" else us
        if season not in CROPS[c]["seasons"]:
            continue
        try:
            p = yp.predict(c, st, season, target_year=2019)
        except ValueError:
            continue
        if p["level"] == "national average":
            continue
        base = yp.predict(c, st, season, target_year=2019, apply_trend=False)["yield_q_per_ha"]
        f_season, _ = lookup_trend(t, st, c, season)
        f_cal = calib.get(f"{st}|{c}|{us}", f_season)
        f_all = t["state"].get(f"{st}|{c}", t["national"].get(c, 1.0))
        actual = r.production / r.area * CROPS[c]["q_per_unit"]
        rows.append({"state": st, "crop": c, "season": season, "actual_2019": actual, "no_trend": base,
                     "all_season_trend": base * f_all, "season_ratio_trend": base * f_season,
                     "with_trend": base * f_cal})
    d = pd.DataFrame(rows)
    d.to_csv(os.path.join(REPORTS, "trend_validation_2019.csv"), index=False)
    res = {"pairs": int(len(d)), "setup": "trend factors built from 2016-18 only; target = recorded 2019 yield of "
                                          "each state x crop x season with >= 50,000 ha"}
    for k in ("no_trend", "all_season_trend", "season_ratio_trend", "with_trend"):
        e = d[k] / d.actual_2019 - 1
        res[k] = {"median_abs_pct_error": round(float(e.abs().median() * 100), 1),
                  "median_bias_pct": round(float(e.median() * 100), 1),
                  "within_20pct": round(float((e.abs() <= 0.2).mean() * 100), 1)}
    res["note"] = ("with_trend = deployed factor: calibrated against the model's own state-level prediction "
                   "(recorded 2016-18 / model), else the season-aware ratio; season_ratio_trend = ratio of recorded "
                   "yields 2016-18 / 2009-14 per season; all_season_trend = the first version (mixed seasons)")
    with open(os.path.join(REPORTS, "trend_validation.json"), "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))
    return res


if __name__ == "__main__":
    main()
    trend_validation()

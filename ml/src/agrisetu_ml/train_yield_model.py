"""
Yield model trained on REAL district-level government data (data.gov.in, 1997-2015)
joined with REAL IMD rainfall.

Validation is TIME-BASED (the honest way for forecasting):
    train      : 1998-2010
    validation : 2011-2012   -> choose the model, calibrate uncertainty bands
    test       : 2013-2015   -> final numbers reported in the viva, never touched before
Every history feature uses only years BEFORE the row's year (see datasets.add_history_features).

Models compared: 2 naive baselines ("same as last year", "3-year average"), Ridge regression,
Random Forest, HistGradientBoosting and XGBoost.
Target: log(yield) - ref (ref = last recorded yield), i.e. the ML models learn how this season will
DIFFER from the last one. Gradient boosting models use absolute-error loss (robust to the many
recording errors in district statistics). Metrics are reported back in quintal/ha.

Run from ml/src:   python -m agrisetu_ml.train_yield_model
"""
import json
import os
import time

import joblib
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from sklearn.compose import ColumnTransformer  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402
from sklearn.linear_model import Ridge  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler  # noqa: E402
from xgboost import XGBRegressor  # noqa: E402

from .datasets import (FEATURES, FEATURES_CAT, FEATURES_NORMAL, FEATURES_NUM, FEATURES_NUM_NORMAL, GROUP, MODELS,
                       PROCESSED, REPORTS, _slope,
                       build_yield_dataset, load_district_production, load_state_production)
from .reference import CROPS
from .trend import calibration_factors, compute_trend

TRAIN_END, VAL_END = 2010, 2012


# ----------------------------------------------------------------- models -----------------
def ridge():
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), FEATURES_CAT),
        ("num", Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True)),
                          ("sc", StandardScaler())]), FEATURES_NUM)])
    return Pipeline([("pre", pre), ("m", Ridge(alpha=1.0))])  # noqa


def random_forest():
    pre = ColumnTransformer([
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), FEATURES_CAT),
        ("num", SimpleImputer(strategy="median", add_indicator=True), FEATURES_NUM)])
    return Pipeline([("pre", pre), ("m", RandomForestRegressor(n_estimators=250, min_samples_leaf=3,
                                                              max_features=0.5, n_jobs=-1, random_state=0))])


def hist_gb():
    pre = ColumnTransformer([
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), FEATURES_CAT),
        ("num", "passthrough", FEATURES_NUM)])
    m = HistGradientBoostingRegressor(loss="absolute_error", max_iter=700, learning_rate=0.05, max_leaf_nodes=63,
                                      min_samples_leaf=30,
                                      l2_regularization=1.0, categorical_features=[0, 1, 2], random_state=0)
    return Pipeline([("pre", pre), ("m", m)])


def xgboost():
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), FEATURES_CAT),
        ("num", "passthrough", FEATURES_NUM)])
    m = XGBRegressor(objective="reg:absoluteerror", n_estimators=700, learning_rate=0.05, max_depth=7,
                     subsample=0.8, colsample_bytree=0.8,
                     min_child_weight=5, reg_lambda=1.0, n_jobs=-1, random_state=0)
    return Pipeline([("pre", pre), ("m", m)])


def normal_year_model():
    """Same algorithm family, but without the single last record (see datasets.FEATURES_NORMAL)."""
    pre = ColumnTransformer([
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), FEATURES_CAT),
        ("num", "passthrough", FEATURES_NUM_NORMAL)])
    m = HistGradientBoostingRegressor(loss="absolute_error", max_iter=700, learning_rate=0.05, max_leaf_nodes=63,
                                      min_samples_leaf=30, l2_regularization=1.0, categorical_features=[0, 1, 2],
                                      random_state=0)
    return Pipeline([("pre", pre), ("m", m)])


def predict_normal(model, df):
    return model.predict(df[FEATURES_NORMAL]) + df.ref_med.values


# Seasons at least this many years after a district's last record use the normal-year model
NORMAL_MODEL_MIN_GAP = 3
LONG_HORIZON_HISTORY_END = 2008     # long-horizon test: history up to 2008, forecast 2013-2015


CANDIDATES = {"ridge": ridge, "random_forest": random_forest, "hist_gradient_boosting": hist_gb,
              "xgboost": xgboost}


def naive_last_year(df):
    """'This year = last recorded year' (with fallbacks) - this is exactly `ref`."""
    return df.ref.values


def naive_mean3(df):
    """'This year = average of the last 3 recorded years'."""
    return df.lag_mean3.fillna(df.ref).values


# ----------------------------------------------------------------- metrics ----------------
def predict_log(model, df):
    return model.predict(df[FEATURES]) + df.ref.values


def metrics(df, pred_log):
    q = df.crop.map(lambda c: CROPS[c]["q_per_unit"]).values
    true_q, pred_q = np.exp(df.log_yield.values) * q, np.exp(pred_log) * q
    err = pred_log - df.log_yield.values
    ss_res = np.sum(err ** 2)
    ss_tot = np.sum((df.log_yield.values - df.log_yield.values.mean()) ** 2)
    return {
        "rmse_log": round(float(np.sqrt(np.mean(err ** 2))), 4),
        "r2_log": round(float(1 - ss_res / ss_tot), 4),
        "mae_q_per_ha": round(float(np.mean(np.abs(pred_q - true_q))), 2),
        "median_abs_pct_error": round(float(np.median(np.abs(pred_q - true_q) / true_q) * 100), 1),
        "within_20pct": round(float(np.mean(np.abs(pred_q - true_q) / true_q <= 0.2) * 100), 1),
    }


def per_crop(df, pred_log):
    out = {}
    for c in sorted(df.crop.unique()):
        m = (df.crop == c).values
        out[c] = metrics(df[m], pred_log[m])
    return out


# ----------------------------------------------------------------- artefacts for inference --
def district_profiles(d):
    """Latest history of every district-crop-season -> the feature values for predicting the NEXT season.
    Rainfall features are filled in at prediction time from the user's input."""
    d = d.sort_values(GROUP + ["year"])
    g = d.groupby(GROUP)
    prof = g.agg(hist_mean=("log_yield", "mean"), hist_std=("log_yield", "std"), n_hist=("log_yield", "size"),
                 lag1=("log_yield", "last"), last_year=("year", "max"), area_last=("area", "last"),
                 yield_q_ha_recent=("yield_q_ha", lambda s: s.tail(3).mean())).reset_index()
    prof["lag2"] = g.log_yield.apply(lambda s: s.iloc[-2] if len(s) >= 2 else np.nan).values
    prof["lag_mean3"] = g.log_yield.apply(lambda s: s.tail(3).mean()).values
    prof["slope5"] = g.log_yield.apply(lambda s: _slope(s.tail(5).values) if len(s) >= 3 else np.nan).values
    prof["years_since_last"] = 1.0
    prof["log_area"] = np.log(prof.area_last)
    prof["ref"] = prof.lag1
    prof["med5"] = g.log_yield.apply(lambda s: s.tail(5).median()).values
    prof["ref_med"] = prof.med5
    st = d.groupby(["state", "crop", "season", "year"], as_index=False)[["production", "area"]].sum()
    st["st"] = np.log(st.production / st.area)
    st = st.sort_values(["state", "crop", "season", "year"])
    st_prof = st.groupby(["state", "crop", "season"]).agg(state_hist_mean=("st", "mean"),
                                                          state_lag1=("st", "last")).reset_index()
    prof = prof.merge(st_prof, on=["state", "crop", "season"], how="left")
    # share of the district's seasonal crop area (last 5 recorded years) -> "is it grown here?"
    recent = d[d.year >= d.year.max() - 5]
    tot = recent.groupby(["state", "district", "season"]).area.sum().rename("season_area")
    crop_area = recent.groupby(GROUP).area.sum().rename("crop_area").reset_index()
    crop_area = crop_area.merge(tot.reset_index(), on=["state", "district", "season"])
    crop_area["area_share"] = crop_area.crop_area / crop_area.season_area
    prof = prof.merge(crop_area[GROUP + ["area_share"]], on=GROUP, how="left").fillna({"area_share": 0.0})
    return prof


def trend_factors():
    """How much yields changed after the district data ends (state data runs to ~2020)."""
    return compute_trend(load_state_production())


def national_reference_yield():
    """Area-weighted all-India yield 2018-2020 in q/ha - used to turn official Rs/quintal cost into Rs/ha."""
    s = load_state_production()
    p = s[(s.year >= 2018) & (s.year <= 2020)].groupby("crop")[["production", "area"]].sum()
    return {c: round(float(r.production / r.area * CROPS[c]["q_per_unit"]), 2) for c, r in p.iterrows()}


def yield_bounds():
    """Plausible yield range per crop (q/ha): 0.5th-99.5th percentile of every district record 1998-2015; the upper
    bound is raised to 1.15 x the best recorded STATE yield of 2016-20 where yields have since grown (Tamil Nadu
    maize reached 92 q/ha in 2017, above any 1998-2015 district record)."""
    d = load_district_production()
    d = d[d.year >= 1998]
    s = load_state_production()
    s = s[s.year >= 2016].groupby(["state", "crop", "Season", "year"])[["production", "area"]].sum().reset_index()
    s = s[s.area >= 20000]
    s["y"] = s.production / s.area * s.crop.map(lambda c: CROPS[c]["q_per_unit"])
    recent_max = s.groupby("crop").y.max().to_dict()
    return {c: (round(float(g.yield_q_ha.quantile(0.005)), 2),
                round(max(float(g.yield_q_ha.quantile(0.995)), 1.15 * recent_max.get(c, 0.0)), 2))
            for c, g in d.groupby("crop")}


def add_calibration():
    """Post-2015 calibration of the saved bundle against its own predictions (see trend.calibration_factors),
    plus the plausible yield bounds."""
    from .predictors import YieldPredictor
    path = os.path.join(MODELS, "yield_model.joblib")
    bundle = joblib.load(path)
    bundle["yield_bounds_q_ha"] = yield_bounds()
    bundle["trend"].pop("calibrated", None)
    joblib.dump(bundle, path, compress=3)
    bundle["trend"]["calibrated"] = calibration_factors(YieldPredictor(), load_state_production())
    joblib.dump(bundle, path, compress=3)
    return len(bundle["trend"]["calibrated"])


# ----------------------------------------------------------------- main -------------------
def main():
    t0 = time.time()
    os.makedirs(MODELS, exist_ok=True), os.makedirs(REPORTS, exist_ok=True), os.makedirs(PROCESSED, exist_ok=True)
    d = build_yield_dataset()
    d = d[d.year >= 1998]           # 1997 rows have no history at all
    d.to_csv(os.path.join(PROCESSED, "yield_model_dataset.csv.gz"), index=False)
    tr, va, te = d[d.year <= TRAIN_END], d[(d.year > TRAIN_END) & (d.year <= VAL_END)], d[d.year > VAL_END]
    print(f"rows train={len(tr)} val={len(va)} test={len(te)}")

    results = {"naive_last_year": {"val": metrics(va, naive_last_year(va)), "test": metrics(te, naive_last_year(te))},
               "naive_3yr_average": {"val": metrics(va, naive_mean3(va)), "test": metrics(te, naive_mean3(te))}}
    fitted = {}
    for name, make in CANDIDATES.items():
        t = time.time()
        m = make().fit(tr[FEATURES], tr.log_yield - tr.ref)
        fitted[name] = m
        results[name] = {"val": metrics(va, predict_log(m, va)), "test": metrics(te, predict_log(m, te)),
                         "train_seconds": round(time.time() - t, 1)}
        print(name, results[name])

    best = min(CANDIDATES, key=lambda n: results[n]["val"]["rmse_log"])
    model = fitted[best]
    print("best on validation:", best)

    # conformal bands per crop from validation residuals (log space)
    res_val = va.log_yield.values - predict_log(model, va)
    bands = {}
    for c in CROPS:
        r = res_val[(va.crop == c).values]
        bands[c] = (float(np.quantile(r, 0.10)), float(np.quantile(r, 0.90))) if len(r) >= 30 else (-0.25, 0.2)
    pred_te = predict_log(model, te)
    lo = pred_te + np.array([bands[c][0] for c in te.crop])
    hi = pred_te + np.array([bands[c][1] for c in te.crop])
    coverage = float(np.mean((te.log_yield.values >= lo) & (te.log_yield.values <= hi)) * 100)

    # permutation importance on a test sample (grouped by original feature)
    samp = te.sample(min(6000, len(te)), random_state=0)
    pi = permutation_importance(model, samp[FEATURES], samp.log_yield - samp.ref, n_repeats=5, random_state=0,
                                scoring="neg_root_mean_squared_error", n_jobs=-1)
    importance = dict(sorted({f: round(float(v), 4) for f, v in zip(FEATURES, pi.importances_mean)}.items(),
                             key=lambda kv: -kv[1]))

    report = {
        "dataset": {"rows": int(len(d)), "train_rows": int(len(tr)), "val_rows": int(len(va)), "test_rows": int(len(te)),
                    "districts": int(d.district.nunique()), "states": int(d.state.nunique()),
                    "crops": sorted(d.crop.unique().tolist()),
                    "split": f"train 1998-{TRAIN_END}, validation {TRAIN_END+1}-{VAL_END}, test {VAL_END+1}-2015"},
        "model_comparison": results,
        "selected_model": best,
        "test_per_crop": per_crop(te, pred_te),
        "uncertainty_band_p10_p90_coverage_on_test_pct": round(coverage, 1),
        "permutation_importance_test": importance,
    }

    # ---------------- normal-year model (used when planning several years after the last record)
    normal = normal_year_model().fit(tr[FEATURES_NORMAL], tr.log_yield - tr.ref_med)
    res_val_n = va.log_yield.values - predict_normal(normal, va)
    bands_n = {}
    for c in CROPS:
        r = res_val_n[(va.crop == c).values]
        bands_n[c] = (float(np.quantile(r, 0.10)), float(np.quantile(r, 0.90))) if len(r) >= 30 else (-0.3, 0.25)
    report["normal_year_model"] = {"val": metrics(va, predict_normal(normal, va)),
                                   "test": metrics(te, predict_normal(normal, te))}

    # ---------------- long-horizon test: what deployment really does (forecast years after the data ends)
    prof_h = district_profiles(d[d.year <= LONG_HORIZON_HISTORY_END])
    hist_cols = [c for c in prof_h.columns if c not in GROUP]
    lt = te.drop(columns=[c for c in hist_cols if c in te.columns and not c.startswith("rain_")]).merge(
        prof_h[GROUP + [c for c in hist_cols if not c.startswith("rain_")]], on=GROUP, how="inner")
    bad = np.exp(lt.lag1 - lt.med5) < 0.6
    def block(df):
        return {"rows": int(len(df)),
                "naive_last_record": metrics(df, df.lag1.values),
                "naive_median_last5": metrics(df, df.med5.values),
                "next_season_model": metrics(df, predict_log(model, df)),
                "normal_year_model": metrics(df, predict_normal(normal, df))}
    report["long_horizon_test"] = {
        "setup": f"features from history up to {LONG_HORIZON_HISTORY_END}, targets 2013-2015 (gap >= 5 years)",
        "all": block(lt), "last_record_was_a_bad_year": block(lt[bad]),
        "decision": (f"Deployment forecasts are >= {NORMAL_MODEL_MIN_GAP} years after the last record, so the "
                     "normal-year model is used; the next-season model is kept for next-season validation.")}
    print(json.dumps(report["long_horizon_test"], indent=1)[:3000])

    # final models: refit on ALL years for deployment
    final = CANDIDATES[best]().fit(d[FEATURES], d.log_yield - d.ref)
    final_normal = normal_year_model().fit(d[FEATURES_NORMAL], d.log_yield - d.ref_med)
    bundle = {"model": final, "model_name": best, "features": FEATURES, "bands_log": bands,
              "normal_model": final_normal, "normal_features": FEATURES_NORMAL, "bands_normal_log": bands_n,
              "normal_min_gap": NORMAL_MODEL_MIN_GAP,
              "profiles": district_profiles(d), "trend": trend_factors(),
              "reference_yield_q_ha": national_reference_yield(), "trained_on_years": [1998, 2015]}
    joblib.dump(bundle, os.path.join(MODELS, "yield_model.joblib"), compress=3)
    add_calibration()
    with open(os.path.join(REPORTS, "yield_model_report.json"), "w") as f:
        json.dump(report, f, indent=2)

    # plots
    q = te.crop.map(lambda c: CROPS[c]["q_per_unit"]).values
    plt.figure(figsize=(6, 6))
    plt.scatter(np.exp(te.log_yield) * q, np.exp(pred_te) * q, s=2, alpha=0.3)
    lim = [1, 2000]
    plt.plot(lim, lim, "r--", lw=1)
    plt.xscale("log"), plt.yscale("log"), plt.xlim(lim), plt.ylim(lim)
    plt.xlabel("Actual yield (q/ha)"), plt.ylabel("Predicted yield (q/ha)")
    plt.title(f"Yield model ({best}) - test years 2013-2015")
    plt.tight_layout(), plt.savefig(os.path.join(REPORTS, "yield_pred_vs_actual.png"), dpi=130), plt.close()

    names = list(results)
    vals = [results[n]["test"]["median_abs_pct_error"] for n in names]
    plt.figure(figsize=(8, 4))
    plt.bar(names, vals, color=["#bbb", "#bbb"] + ["#4a8" if n == best else "#6a9fd4" for n in names[2:]])
    plt.axhline(min(vals[:2]), color="#999", ls="--", lw=1, label="best naive baseline"), plt.legend()
    plt.ylabel("Median abs % error (test)"), plt.xticks(rotation=20)
    plt.title("Yield model comparison on unseen years 2013-2015")
    plt.tight_layout(), plt.savefig(os.path.join(REPORTS, "yield_model_comparison.png"), dpi=130), plt.close()

    imp = pd.Series(importance).sort_values()
    plt.figure(figsize=(7, 5)), imp.plot.barh(color="#6a9fd4")
    plt.xlabel("Increase in error when feature is shuffled")
    plt.title("What drives the predicted change from last season (test)")
    plt.tight_layout(), plt.savefig(os.path.join(REPORTS, "yield_feature_importance.png"), dpi=130), plt.close()
    print(json.dumps({k: v for k, v in report.items() if k != "test_per_crop"}, indent=2))
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()

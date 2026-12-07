"""
Inference for the two ML models (loaded once, cached).

  CropRecommender.predict(...)  -> Model 1, crop probabilities + "why" (feature vs crop's typical range)
  YieldPredictor.predict(...)   -> Model 2, district-level yield for the next season + uncertainty + history
"""
import os
from datetime import date
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from .climate_normals import district_rain_normal, state_rain_normal
from .datasets import FEATURES, MODELS, SEASON_RAIN_COLS, season_rainfall_table
from .trend import lookup_trend
from .reference import CROPS, DATA_SEASONS, IRRIGATION_CAPACITY_MM, IRRIGATION_EFFICIENCY, WHOLE_YEAR_CROPS

# 1st-99th percentile of rainfall anomalies seen in training; inputs outside are clipped (no extrapolation)
ANOM_RANGE = {"season_kharif": (-0.60, 0.50), "season_other": (-0.97, 1.45), "monsoon": (-0.56, 0.50)}


class ModelNotTrained(RuntimeError):
    pass


def _load(name):
    path = os.path.join(MODELS, name)
    if not os.path.exists(path):
        raise ModelNotTrained(f"{name} not found - run the training scripts (see ml/README.md)")
    return joblib.load(path)


# ================================================================ Model 1 =====================
class CropRecommender:
    def __init__(self, variant="full"):
        b = _load(f"crop_model_{variant}.joblib")
        self.variant, self.model, self.features = variant, b["model"], b["features"]
        self.labels, self.profile, self.ranges, self.algorithm = b["labels"], b["class_profile"], b["feature_ranges"], b["algorithm"]

    def predict(self, values, top_k=3):
        missing = [f for f in self.features if values.get(f) is None]
        if missing:
            raise ValueError(f"missing inputs for crop model: {missing}")
        X = pd.DataFrame([{f: float(values[f]) for f in self.features}])
        proba = self.model.predict_proba(X)[0]
        order = np.argsort(proba)[::-1][:top_k]
        best = self.labels[order[0]]
        why = []
        for f in self.features:
            p = self.profile[best][f]
            v = float(values[f])
            z = (v - p["mean"]) / p["std"] if p["std"] else 0.0
            why.append({"feature": f, "your_value": v, f"typical_for_{best}": f"{p['mean']} ± {p['std']}",
                        "match": "good" if abs(z) <= 1 else ("fair" if abs(z) <= 2 else "poor")})
        warnings = [f"{f}={values[f]} is outside the training data range {self.ranges[f]} - prediction is an extrapolation"
                    for f in self.features if not (self.ranges[f][0] <= float(values[f]) <= self.ranges[f][1])]
        if proba[order[0]] < 0.5:
            warnings.append("Low confidence: the inputs fit several crops similarly.")
        return {"recommended_crop": best, "confidence": round(float(proba[order[0]]), 3),
                "alternatives": [{"crop": self.labels[i], "confidence": round(float(proba[i]), 3)} for i in order[1:]],
                "model": f"{self.algorithm} ({self.variant} features)", "why": why, "warnings": warnings,
                "source": "MODEL_PREDICTION",
                "caution": ("Trained on the Kaggle Crop Recommendation dataset. Confidence is the model's probability, "
                            "not a guarantee.")}


@lru_cache(maxsize=2)
def crop_recommender(variant="full"):
    return CropRecommender(variant)


# ================================================================ Model 2 =====================
# The normal-year model forecasts ONE season ahead; applied 10+ years later its change vs the 5-record median is
# limited to +/-30 % (long-horizon test: median error unchanged at 20.4 %; it stops extrapolations such as
# Coimbatore maize +60 % that, with the post-2015 factor, gave 132 q/ha vs a record maximum of 75).
NORMAL_CHANGE_LOG_LIMITS = (float(np.log(0.7)), float(np.log(1.3)))
STALE_SERIES_YEARS = 5   # years without records (vs the district's latest) after which a crop-season is 'not grown'


class YieldPredictor:
    def __init__(self):
        b = _load("yield_model.joblib")
        self.model, self.bands, self.profiles = b["model"], b["bands_log"], b["profiles"]
        self.normal_model, self.normal_features = b["normal_model"], b["normal_features"]
        self.bands_normal, self.normal_min_gap = b["bands_normal_log"], b["normal_min_gap"]
        self.trend, self.reference_yield, self.model_name = b["trend"], b["reference_yield_q_ha"], b["model_name"]
        self.yield_bounds = b.get("yield_bounds_q_ha", {})
        _, self.normals = season_rainfall_table()
        self.profiles["state_l"] = self.profiles.state.str.lower()
        self.profiles["district_l"] = self.profiles.district.str.lower()

    # ---------------------------------------------------------------- lookups
    def states(self):
        return sorted(self.profiles.state.unique())

    def districts(self, state):
        p = self.profiles[self.profiles.state_l == state.lower()]
        return sorted(p.district.unique())

    def canonical_state(self, state):
        m = {s.lower(): s for s in self.profiles.state.unique()}
        return m.get((state or "").strip().lower())

    def data_season(self, crop, season, rows):
        """Pick the government-data season label for this crop: the one with the most recent records
        (labels changed over the years in some states), then the largest area."""
        options = DATA_SEASONS[season] + (["Whole Year"] if crop in WHOLE_YEAR_CROPS else [])
        present = [s for s in options if s in set(rows.season)]
        if not present:
            return None
        return max(present, key=lambda s: (rows[rows.season == s].last_year.max(), rows[rows.season == s].area_last.sum()))

    def locally_grown(self, state, district, season):
        """Crops with recorded area in this district (or state) and season -> {crop: area share}."""
        p = self.profiles[self.profiles.state_l == state.lower()]
        if district:
            pd_ = p[p.district_l == district.lower()]
            if len(pd_):
                p = pd_
        # a crop-season whose records stopped long before the district's latest data is no longer grown there
        # (e.g. Purnia sunflower: kharif until 2005, only rabi since 2006)
        p = p[p.last_year >= p.groupby("district").last_year.transform("max") - STALE_SERIES_YEARS]
        out = {}
        # share of the season's cropped area (latest records); 'Whole Year' crops such as sugarcane are
        # compared with the same season's area too, otherwise they would look like 100 % of their own season
        # (area-weighted over districts, so small districts do not dominate a state-level answer)
        season_rows = p[p.season.isin(DATA_SEASONS[season])]
        season_area = float(season_rows.area_last.sum())
        for crop in CROPS:
            ds = DATA_SEASONS[season] + (["Whole Year"] if crop in WHOLE_YEAR_CROPS else [])
            rows = p[(p.crop == crop) & (p.season.isin(ds))]
            if not len(rows):
                continue
            crop_area = float(rows.area_last.sum())
            whole_year_part = float(rows[rows.season == "Whole Year"].area_last.sum())
            out[crop] = round(crop_area / (season_area + whole_year_part), 4) if season_area + whole_year_part else 0.0
        return out

    # ---------------------------------------------------------------- prediction
    def local_rain_normal(self, state, district, season):
        """(normal mm, source) for the user's season at the most local level available (IMD district normal,
        else cropped-area-weighted mean of the state's district normals, else the IMD sub-division normal)."""
        n = district_rain_normal(state, district, season) if district else None
        if n is not None:
            return n, f"IMD district normal ({district.title()})"
        weights = self.profiles[self.profiles.state == state].groupby("district").area_last.sum().to_dict()
        n = state_rain_normal(state, season, weights)
        if n is not None:
            return n, f"IMD district normals of {state}, weighted by cropped area"
        dseason = {"kharif": "Kharif", "rabi": "Rabi", "zaid": "Summer"}[season]
        if state in self.normals.index:
            return float(self.normals.loc[state, f"rain_{dseason}"]), f"IMD sub-division normal ({state})"
        return None, None

    def _rain_features(self, state, dseason, rainfall_mm, monsoon_mm, irrigation=None, district=None, season=None):
        """The model was trained on STATE rainfall (IMD sub-divisions) and its anomaly from the state normal.
        A user gives rainfall for a PLOT, so the plot's anomaly is measured against the local (district) normal,
        and that same anomaly is applied to the state normal before it reaches the model."""
        n = self.normals.loc[state] if state in self.normals.index else None
        season_normal = float(n[f"rain_{dseason}"]) if n is not None else np.nan
        monsoon_normal = float(n["rain_monsoon"]) if n is not None else np.nan
        notes = []
        local, local_src = self.local_rain_normal(state, district, season) if season else (None, None)
        if rainfall_mm is None or not local:
            s_anom = 0.0 if rainfall_mm is None or not season_normal else rainfall_mm / season_normal - 1
            rain_eff = rainfall_mm
        else:
            rain_eff = float(rainfall_mm)
            # The district model learnt how RAIN affects the area's (mostly rainfed) average yield. On an irrigated
            # plot a rain deficit is largely made up by irrigation, so the model sees rain + irrigation, up to normal.
            cap = IRRIGATION_CAPACITY_MM.get(irrigation or "none", 0) * IRRIGATION_EFFICIENCY.get(irrigation or "none", 1)
            if cap and rain_eff < local:
                added = min(cap, local - rain_eff)
                rain_eff += added
                notes.append(f"{irrigation} irrigation assumed to supply ~{added:.0f} mm of the rain deficit.")
            s_anom = rain_eff / local - 1
        m_anom = s_anom if dseason in ("Kharif", "Autumn", "Whole Year") else 0.0
        if monsoon_mm is not None and monsoon_normal:
            m_anom = monsoon_mm / monsoon_normal - 1
        lo, hi = ANOM_RANGE["season_kharif" if dseason in ("Kharif", "Autumn") else "season_other"]
        if s_anom == s_anom and not lo <= s_anom <= hi:
            notes.append(f"Rainfall anomaly {s_anom:+.0%} is outside what the model saw in training "
                         f"({lo:+.0%} to {hi:+.0%}); it was capped instead of extrapolated.")
            s_anom = min(max(s_anom, lo), hi)
        mlo, mhi = ANOM_RANGE["monsoon"]
        m_anom = min(max(m_anom, mlo), mhi)
        return {"rain_season": season_normal * (1 + s_anom), "rain_monsoon": monsoon_normal * (1 + m_anom),
                "rain_season_anom": s_anom, "rain_monsoon_anom": m_anom, "notes": notes,
                "plot_rain_with_irrigation_mm": round(rain_eff, 1) if rain_eff is not None else None,
                "local_normal_mm": round(local, 1) if local else None, "local_normal_source": local_src,
                "season_normal_mm": round(season_normal, 1) if season_normal == season_normal else None}

    def predict(self, crop, state, season, district=None, rainfall_mm=None, monsoon_rainfall_mm=None, target_year=None,
                irrigation=None, apply_trend=True):
        cs = self.canonical_state(state)
        q = CROPS[crop]["q_per_unit"]
        warnings = []
        if cs is None:
            ref = self.reference_yield.get(crop)
            if ref is None:
                raise ValueError(f"No yield data for {crop}")
            warnings.append(f"State '{state}' not in the training data - using the all-India average yield.")
            return {"crop": crop, "yield_q_per_ha": ref, "yield_q_per_ha_low": ref * 0.7, "yield_q_per_ha_high": ref * 1.2,
                    "level": "national average", "source": "EXTERNAL_DATA", "warnings": warnings, "history": None}
        p = self.profiles[(self.profiles.state == cs) & (self.profiles.crop == crop)]
        dseason = self.data_season(crop, season, p) if len(p) else None
        if dseason is None:
            ref = self.reference_yield.get(crop)
            warnings.append(f"No record of {crop} in {cs} for this season - using the all-India average yield.")
            return {"crop": crop, "yield_q_per_ha": ref, "yield_q_per_ha_low": ref * 0.7, "yield_q_per_ha_high": ref * 1.2,
                    "level": "national average", "source": "EXTERNAL_DATA", "warnings": warnings, "history": None}
        p = p[p.season == dseason]
        level = "state (area-weighted over districts)"
        if district:
            pdist = p[p.district_l == district.strip().lower()]
            if len(pdist):
                p, level = pdist, f"district: {pdist.district.iloc[0]}"
            else:
                warnings.append(f"No {crop} record for district '{district}' - using the state average.")
        rain = self._rain_features(cs, dseason, rainfall_mm, monsoon_rainfall_mm, irrigation, district, season)
        warnings += rain["notes"]
        X = p.copy()
        for k in ("rain_season", "rain_monsoon", "rain_season_anom", "rain_monsoon_anom"):
            X[k] = rain[k]
        X["season"] = dseason
        gap = (target_year or date.today().year) - int(X.last_year.max())
        use_normal = gap >= self.normal_min_gap
        if use_normal:   # planning years after the last record: don't anchor on one (possibly disaster) year
            change = np.clip(self.normal_model.predict(X[self.normal_features]), *NORMAL_CHANGE_LOG_LIMITS)
            log_pred = change + X.ref_med.values
            lo_b, hi_b = self.bands_normal[crop]
        else:
            log_pred = self.model.predict(X[FEATURES]) + X.ref.values
            lo_b, hi_b = self.bands[crop]
        w = X.area_last.values
        agg = lambda v: float(np.average(np.exp(v), weights=w))
        trend, trend_level = lookup_trend(self.trend, cs, crop, season) if apply_trend else (1.0, "not applied")
        y, y_lo, y_hi = (agg(log_pred) * q * trend, agg(log_pred + lo_b) * q * trend, agg(log_pred + hi_b) * q * trend)
        cap = self.yield_bounds.get(crop, (0, float("inf")))[1]
        if y > cap:   # never above the highest yield recorded for this crop in any district (99.5th percentile)
            warnings.append(f"Expected {crop} yield capped at {cap:.1f} q/ha, the highest level recorded in Indian "
                            f"district data (model gave {y:.1f}).")
            y_lo, y_hi, y = min(y_lo, cap), min(y_hi, cap * 1.15), cap
        last = float(np.average(np.exp(X.lag1.values), weights=w)) * q
        mean3 = float(np.average(np.exp(X.lag_mean3.values), weights=w)) * q
        med5 = float(np.average(np.exp(X.med5.values), weights=w)) * q
        base = med5 if use_normal else last
        return {
            "crop": crop, "yield_q_per_ha": round(y, 2), "yield_q_per_ha_low": round(y_lo, 2),
            "yield_q_per_ha_high": round(y_hi, 2), "level": level, "source": "MODEL_PREDICTION",
            "model": ("normal-year model (HistGB, median of last 5 records)" if use_normal
                      else f"next-season model ({self.model_name})"),
            "data_season": dseason, "warnings": warnings,
            "history": {"last_recorded_yield_q_per_ha": round(last, 2), "last_recorded_year": int(X.last_year.max()),
                        "avg_last_3_records_q_per_ha": round(mean3, 2),
                        "median_last_5_records_q_per_ha": round(med5, 2),
                        "years_since_last_record": gap, "uses_normal_year_model": use_normal,
                        "ml_change_vs_base_pct": round((agg(log_pred) * q / base - 1) * 100, 1),
                        "trend_factor_to_2020": trend, "trend_factor_level": trend_level,
                        "plot_rain_incl_irrigation_mm": rain["plot_rain_with_irrigation_mm"],
                        "local_rain_normal_mm": rain["local_normal_mm"], "local_rain_normal_source": rain["local_normal_source"],
                        "rain_anomaly_vs_local_normal_pct": round(rain["rain_season_anom"] * 100, 1)},
        }


@lru_cache(maxsize=1)
def yield_predictor():
    return YieldPredictor()


SEASON_MONTHS = {"kharif": 4, "rabi": 4, "zaid": 3}
_ = SEASON_RAIN_COLS  # (documented mapping of seasons to months lives in datasets.py)

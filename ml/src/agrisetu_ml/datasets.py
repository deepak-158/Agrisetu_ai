"""
Loading, cleaning and feature building for the REAL datasets in ml/datasets/raw/.
See ml/datasets/DATASETS.md for provenance and limitations of each file.
"""
import os

import numpy as np
import pandas as pd

from .reference import CROPS, DATA_SEASONS, WHOLE_YEAR_CROPS

# ml/ folder (override with AGRISETU_ML_ROOT when the package is installed elsewhere, e.g. in Docker)
ROOT = os.getenv("AGRISETU_ML_ROOT") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "datasets", "raw")
PROCESSED = os.path.join(ROOT, "datasets", "processed")
MODELS = os.path.join(ROOT, "models")
REPORTS = os.path.join(ROOT, "reports")

# ---------------------------------------------------------------- IMD rainfall ------------
# A state's rainfall = mean of the IMD meteorological sub-divisions that cover it.
STATE_TO_SUBDIVISIONS = {
    "Andaman and Nicobar Islands": ["ANDAMAN & NICOBAR ISLANDS"],
    "Andhra Pradesh": ["COASTAL ANDHRA PRADESH", "RAYALSEEMA"],
    "Arunachal Pradesh": ["ARUNACHAL PRADESH"],
    "Assam": ["ASSAM & MEGHALAYA"], "Meghalaya": ["ASSAM & MEGHALAYA"],
    "Bihar": ["BIHAR"], "Chhattisgarh": ["CHHATTISGARH"], "Jharkhand": ["JHARKHAND"],
    "Chandigarh": ["HARYANA DELHI & CHANDIGARH"], "Haryana": ["HARYANA DELHI & CHANDIGARH"],
    "Delhi": ["HARYANA DELHI & CHANDIGARH"],
    "Dadra and Nagar Haveli": ["GUJARAT REGION"],
    "Goa": ["KONKAN & GOA"],
    "Gujarat": ["GUJARAT REGION", "SAURASHTRA & KUTCH"],
    "Himachal Pradesh": ["HIMACHAL PRADESH"], "Jammu and Kashmir": ["JAMMU & KASHMIR"],
    "Karnataka": ["COASTAL KARNATAKA", "NORTH INTERIOR KARNATAKA", "SOUTH INTERIOR KARNATAKA"],
    "Kerala": ["KERALA"],
    "Madhya Pradesh": ["EAST MADHYA PRADESH", "WEST MADHYA PRADESH"],
    "Maharashtra": ["KONKAN & GOA", "MADHYA MAHARASHTRA", "MATATHWADA", "VIDARBHA"],
    "Manipur": ["NAGA MANI MIZO TRIPURA"], "Mizoram": ["NAGA MANI MIZO TRIPURA"],
    "Nagaland": ["NAGA MANI MIZO TRIPURA"], "Tripura": ["NAGA MANI MIZO TRIPURA"],
    "Odisha": ["ORISSA"], "Puducherry": ["TAMIL NADU"], "Tamil Nadu": ["TAMIL NADU"],
    "Punjab": ["PUNJAB"],
    "Rajasthan": ["EAST RAJASTHAN", "WEST RAJASTHAN"],
    "Sikkim": ["SUB HIMALAYAN WEST BENGAL & SIKKIM"],
    "Telangana": ["TELANGANA"],
    "Uttar Pradesh": ["EAST UTTAR PRADESH", "WEST UTTAR PRADESH"],
    "Uttarakhand": ["UTTARAKHAND"],
    "West Bengal": ["GANGETIC WEST BENGAL", "SUB HIMALAYAN WEST BENGAL & SIKKIM"],
}

# which months count as "season rainfall" for each data season
SEASON_RAIN_COLS = {
    "Kharif": ["JUN", "JUL", "AUG", "SEP"], "Autumn": ["JUN", "JUL", "AUG", "SEP"],
    "Rabi": ["OCT", "NOV", "DEC"], "Winter": ["OCT", "NOV", "DEC"],
    "Summer": ["MAR", "APR", "MAY"],
    "Whole Year": ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"],
}
NORMAL_YEARS = (1961, 2010)   # IMD uses 1961-2010 as the current normal period


def load_state_rainfall():
    """State x year x month rainfall (mm) from IMD sub-division series."""
    r = pd.read_csv(os.path.join(RAW, "imd_subdivision_rainfall_1901_2015.csv"))
    months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    rows = []
    for state, subs in STATE_TO_SUBDIVISIONS.items():
        part = r[r.SUBDIVISION.isin(subs)].groupby("YEAR")[months].mean()
        part["state"] = state
        rows.append(part.reset_index())
    out = pd.concat(rows, ignore_index=True).rename(columns={"YEAR": "year"})
    return out


def season_rainfall_table():
    """Per state-year: rainfall in each data season + monsoon (Jun-Sep), and the 1961-2010 normals."""
    rain = load_state_rainfall()
    out = rain[["state", "year"]].copy()
    out["rain_monsoon"] = rain[["JUN", "JUL", "AUG", "SEP"]].sum(axis=1, min_count=4)
    for season, cols in SEASON_RAIN_COLS.items():
        out[f"rain_{season}"] = rain[cols].sum(axis=1, min_count=len(cols))
    base = out[(out.year >= NORMAL_YEARS[0]) & (out.year <= NORMAL_YEARS[1])]
    normals = base.groupby("state").mean(numeric_only=True).drop(columns="year")
    return out, normals


# ---------------------------------------------------------------- production data ---------
# 'Winter' rice in the government data is aman / aghani paddy: transplanted Jun-Aug, harvested Nov-Dec, i.e. the
# KHARIF crop (73-80 % of rice area in Assam, Bihar, Odisha, West Bengal). For other crops 'Winter' means rabi.
SEASON_RELABEL = {("rice", "Winter"): "Kharif"}
# median yields below these are not agronomically possible -> recording / unit errors (q/ha, our units)
YIELD_FLOOR_Q_HA = {"sugarcane": 200, "potato": 50}


def relabel_seasons(crops, seasons):
    return [SEASON_RELABEL.get((c, s), s) for c, s in zip(crops, seasons)]


def load_district_production(min_area_ha=20):
    """data.gov.in district-wise crop production, restricted to our crops, with yield computed."""
    d = pd.read_csv(os.path.join(RAW, "district_crop_production_1997_2015.csv"))
    for c in ("State_Name", "District_Name", "Season", "Crop"):
        d[c] = d[c].astype(str).str.strip()
    d = d.rename(columns={"State_Name": "state", "District_Name": "district", "Crop_Year": "year",
                          "Season": "season", "Crop": "data_crop", "Area": "area", "Production": "production"})
    name_to_crop = {v["data_name"]: k for k, v in CROPS.items()}
    d = d[d.data_crop.isin(name_to_crop)].copy()
    d["crop"] = d.data_crop.map(name_to_crop)
    d = d.dropna(subset=["production"])
    d = d[(d.area >= min_area_ha) & (d.production > 0)]
    d["season"] = relabel_seasons(d.crop, d.season)
    # keep seasons that belong to the crop (e.g. sugarcane = Whole Year)
    ok = []
    for crop, season in zip(d.crop, d.season):
        allowed = {s for us in CROPS[crop]["seasons"] for s in DATA_SEASONS[us]}
        if crop in WHOLE_YEAR_CROPS:
            allowed.add("Whole Year")
        ok.append(season in allowed)
    d = d[np.array(ok)]
    # aggregate duplicates (same district/crop/season/year)
    d = d.groupby(["state", "district", "crop", "season", "year"], as_index=False)[["area", "production"]].sum()
    d["yield"] = d.production / d.area                                   # native unit per ha
    d["yield_q_ha"] = d["yield"] * d.crop.map(lambda c: CROPS[c]["q_per_unit"])
    # remove recording errors: per-crop 0.5th / 99.5th percentile of yield
    lo = d.groupby("crop")["yield"].transform(lambda s: s.quantile(0.005))
    hi = d.groupby("crop")["yield"].transform(lambda s: s.quantile(0.995))
    d = d[(d["yield"] >= lo) & (d["yield"] <= hi)].copy()
    # whole series that are physically impossible (unit errors, e.g. Chhattisgarh sugarcane at 2-3 t/ha)
    med = d.groupby(["state", "district", "crop", "season"]).yield_q_ha.transform("median")
    d = d[~(med < d.crop.map(YIELD_FLOOR_Q_HA).fillna(0))].copy()
    d["log_yield"] = np.log(d["yield"])
    return d.sort_values(["state", "district", "crop", "season", "year"]).reset_index(drop=True)


def load_state_production():
    """Kaggle 'Crop Yield in Indian States' (state level, 1997-2020). Used ONLY for recent trend.
    Its Fertilizer/Pesticide columns are area x a national constant per year, so they are NOT used."""
    s = pd.read_csv(os.path.join(RAW, "state_crop_yield_1997_2020.csv"))
    for c in ("Crop", "Season", "State"):
        s[c] = s[c].astype(str).str.strip()
    name_to_crop = {v["data_name"]: k for k, v in CROPS.items()}
    s = s[s.Crop.isin(name_to_crop)].copy()
    s["crop"] = s.Crop.map(name_to_crop)
    s = s[(s.Area > 0) & (s.Production > 0)]
    s["Season"] = relabel_seasons(s.crop, s.Season)
    return s.rename(columns={"State": "state", "Crop_Year": "year", "Area": "area", "Production": "production"})


# ---------------------------------------------------------------- feature building --------
GROUP = ["state", "district", "crop", "season"]
FEATURES_CAT = ["crop", "season", "state"]
FEATURES_NUM = ["hist_mean", "hist_std", "lag1", "lag2", "lag_mean3", "slope5", "n_hist", "years_since_last",
                "state_hist_mean", "state_lag1", "log_area", "rain_season", "rain_monsoon",
                "rain_season_anom", "rain_monsoon_anom", "ref"]
# The model predicts log_yield - ref, where ref = last recorded yield of this district/crop/season
# (falling back to district history, then state history, then the crop's national median).
# This "residual" set-up is what finally beat the naive persistence baselines on unseen years.
FALLBACK_YEARS = (1997, 2010)   # crop medians for the last-resort fallback use training years only

# "Normal-year" model: used when the season to plan is several years after the last record (always the
# case in deployment - district data ends in 2015). It ignores the single last record (which may be a
# disaster year such as the 2013 excess-rain soybean failure in MP) and works from the median of the
# last 5 records instead.
FEATURES_NUM_NORMAL = ["hist_mean", "hist_std", "med5", "slope5", "n_hist", "state_hist_mean", "log_area",
                       "rain_season", "rain_monsoon", "rain_season_anom", "rain_monsoon_anom", "ref_med"]
FEATURES_NORMAL = FEATURES_CAT + FEATURES_NUM_NORMAL
FEATURES = FEATURES_CAT + FEATURES_NUM


def add_history_features(d):
    """Only PAST years are used for every row (shift before rolling) -> no target leakage."""
    d = d.sort_values(GROUP + ["year"]).copy()
    g = d.groupby(GROUP, sort=False)
    d["lag1"] = g.log_yield.shift(1)
    d["years_since_last"] = d.year - g.year.shift(1)
    d["hist_mean"] = g.log_yield.transform(lambda s: s.shift(1).expanding().mean())
    d["hist_std"] = g.log_yield.transform(lambda s: s.shift(1).expanding().std())
    d["lag_mean3"] = g.log_yield.transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    d["lag2"] = g.log_yield.shift(2)
    d["med5"] = g.log_yield.transform(lambda s: s.shift(1).rolling(5, min_periods=1).median())
    d["slope5"] = g.log_yield.transform(lambda s: s.shift(1).rolling(5, min_periods=3).apply(_slope, raw=True))
    d["n_hist"] = g.cumcount()
    d["log_area"] = np.log(d.area)

    # state-level prior (area-weighted yield of the state in previous years)
    st = d.groupby(["state", "crop", "season", "year"], as_index=False)[["production", "area"]].sum()
    st["st_log_yield"] = np.log(st.production / st.area)
    st = st.sort_values(["state", "crop", "season", "year"])
    sg = st.groupby(["state", "crop", "season"])
    st["state_hist_mean"] = sg.st_log_yield.transform(lambda s: s.shift(1).expanding().mean())
    st["state_lag1"] = sg.st_log_yield.shift(1)
    d = d.merge(st[["state", "crop", "season", "year", "state_hist_mean", "state_lag1"]],
                on=["state", "crop", "season", "year"], how="left")
    crop_median = d[(d.year >= FALLBACK_YEARS[0]) & (d.year <= FALLBACK_YEARS[1])].groupby("crop").log_yield.median()
    d["ref"] = reference(d, crop_median)
    d["ref_med"] = d.med5.fillna(d.state_hist_mean).fillna(d.crop.map(crop_median)).values
    return d


def _slope(v):
    return np.polyfit(np.arange(len(v)), v, 1)[0]


def reference(df, crop_median):
    return (df.lag1.fillna(df.hist_mean).fillna(df.state_hist_mean)
            .fillna(df.crop.map(crop_median))).values


def add_rain_features(d):
    rain, normals = season_rainfall_table()
    d = d.merge(rain, on=["state", "year"], how="left")
    d["rain_season"] = _pick_season_rain(d)
    d["rain_season_normal"] = [normals.loc[s, f"rain_{se}"] if s in normals.index else np.nan
                               for s, se in zip(d.state, d.season)]
    d["rain_monsoon_normal"] = [normals.loc[s, "rain_monsoon"] if s in normals.index else np.nan for s in d.state]
    d["rain_season_anom"] = d.rain_season / d.rain_season_normal - 1
    d["rain_monsoon_anom"] = d.rain_monsoon / d.rain_monsoon_normal - 1
    drop = [c for c in d.columns if c.startswith("rain_") and c not in
            ("rain_season", "rain_monsoon", "rain_season_anom", "rain_monsoon_anom",
             "rain_season_normal", "rain_monsoon_normal")]
    return d.drop(columns=drop)


def _pick_season_rain(d):
    out = np.full(len(d), np.nan)
    for season in SEASON_RAIN_COLS:
        m = (d.season == season).values
        out[m] = d.loc[m, f"rain_{season}"].values
    return out


def build_yield_dataset():
    d = load_district_production()
    d = add_history_features(d)
    d = add_rain_features(d)
    return d

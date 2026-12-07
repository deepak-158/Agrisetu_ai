"""Post-2015 trend factors (state x crop x season) and their lookup. Light: numpy only."""
import numpy as np

from .reference import DATA_SEASONS, WHOLE_YEAR_CROPS


def _user_season(data_season, crop):
    """Kaggle season label -> kharif / rabi / zaid ('all' for whole-year crops such as sugarcane)."""
    if crop in WHOLE_YEAR_CROPS:
        return "all"
    for us, labels in DATA_SEASONS.items():
        if data_season in labels:
            return us
    return None


MIXED_SEASON_SHARE = 0.8   # a season with < 80 % of the crop's area means the crop is grown in several seasons


def compute_trend(s, new_years=(2016, 2020), old_years=(2009, 2014), min_area_ha=5000):
    """Trend factor = median yearly yield in `new_years` / median in `old_years`, per state x crop x SEASON.

    Season matters: Bihar maize rose +39 % overall because RABI maize boomed (38 -> 74 q/ha) while KHARIF maize
    fell (26 -> 22 q/ha); an all-season factor wrongly added +33 % to kharif maize. Factors are clipped to 0.8-1.4
    and kept within +/-0.2 of the national factor of the same crop and season (a state factor far from the
    national one is usually a composition effect, e.g. MP jowar area shrinking to its best fields).

    A season-specific factor is used only where the crop is really grown in several seasons (the season has
    < 80 % of the crop's area): there the all-season factor mixes different trends. Where one season dominates,
    the all-season factor is the same thing measured on more data, and season-only series are noisier.
    Held-out 2019 check (backtest.trend_validation): median error 12.4 % (all-season) -> 11.6 % (this rule)."""
    s = s.copy()
    s["useason"] = [_user_season(ds, c) for ds, c in zip(s.Season, s.crop)]

    def ratio(df):
        df = df.groupby("year")[["production", "area"]].sum()
        df = df[df.area >= min_area_ha]
        y = (df.production / df.area)
        old = y[(y.index >= old_years[0]) & (y.index <= old_years[1])]
        new = y[(y.index >= new_years[0]) & (y.index <= new_years[1])]
        return (new.median() / old.median()) if len(old) >= 3 and len(new) >= 2 else np.nan

    clip = lambda f, lo=0.8, hi=1.4: float(min(max(f, lo), hi))
    national = {c: round(clip(ratio(g)), 3) for c, g in s.groupby("crop") if ratio(g) == ratio(g)}
    seasonal = s[s.useason.notna()]
    win = seasonal[(seasonal.year >= old_years[0]) & (seasonal.year <= new_years[1])]
    a = win.groupby(["state", "crop", "useason"]).area.sum()
    st_share = (a / a.groupby(level=[0, 1]).transform("sum")).to_dict()
    a = win.groupby(["crop", "useason"]).area.sum()
    nat_share = (a / a.groupby(level=0).transform("sum")).to_dict()
    national_season = {}
    for (c, us), g in seasonal.groupby(["crop", "useason"]):
        f = ratio(g)
        if f == f and nat_share.get((c, us), 1) < MIXED_SEASON_SHARE:
            national_season[f"{c}|{us}"] = round(clip(f), 3)
    state_season = {}
    for (st, c, us), g in seasonal.groupby(["state", "crop", "useason"]):
        f = ratio(g)
        if f == f and st_share.get((st, c, us), 1) < MIXED_SEASON_SHARE:
            n = national_season.get(f"{c}|{us}", national.get(c, 1.0))
            state_season[f"{st}|{c}|{us}"] = round(clip(f, max(0.8, n - 0.2), min(1.4, n + 0.2)), 3)
    state = {}
    for (st, c), g in s.groupby(["state", "crop"]):
        f = ratio(g)
        if f == f:
            n = national.get(c, 1.0)
            state[f"{st}|{c}"] = round(clip(f, max(0.8, n - 0.2), min(1.4, n + 0.2)), 3)
    return {"state_season": state_season, "national_season": national_season, "state": state,
            "national": national,
            "source": "Kaggle 'Crop Yield in Indian States' (Area/Production only): median yield "
                      f"{new_years[0]}-{str(new_years[1])[2:]} / {old_years[0]}-{str(old_years[1])[2:]}; "
                      "per season where a crop is grown in several seasons"}


CALIB_CLIP = (0.6, 1.6)


def calibration_factors(yp, s, years=(2016, 2020), min_area_ha=20000):
    """Post-2015 factor calibrated against the MODEL itself: recorded state yield (median of `years`, same crop and
    season) / the model's state-level normal-year prediction without any factor.

    Why not a ratio of recorded yields: the model's base is the median of each district's last 5 records and the
    normal-year model already carries part of the recent slope; a ratio of 2016-20 to 2009-14 yields then counts
    trend twice and uses a different window (Odisha kharif rice: x1.34 on top of a 2011-15 base -> 43.9 vs 32.1 q/ha
    recorded). Only where the crop-season covers >= 20,000 ha a year in the state (small series are noisy, e.g.
    Gujarat summer urad on 1,000-13,000 ha); the factor is clipped to 0.6-1.6.
    Held-out 2019 check in backtest.trend_validation."""
    from .reference import CROPS
    s = s.copy()
    s["useason"] = [_user_season(ds, c) for ds, c in zip(s.Season, s.crop)]
    g = s[s.useason.notna() & (s.year >= years[0]) & (s.year <= years[1])]
    g = g.groupby(["state", "crop", "useason", "year"])[["production", "area"]].sum().reset_index()
    g = g[g.area >= min_area_ha]
    g["y"] = g.production / g.area * g.crop.map(lambda c: CROPS[c]["q_per_unit"])
    out = {}
    for (st, c, us), r in g.groupby(["state", "crop", "useason"]):
        if len(r) < 2:
            continue
        season = CROPS[c]["seasons"][0] if us == "all" else us
        if season not in CROPS[c]["seasons"]:
            continue
        try:
            p = yp.predict(c, st, season, apply_trend=False)
        except ValueError:
            continue
        if p["level"] == "national average" or not p["yield_q_per_ha"]:
            continue
        f = float(np.median(r.y)) / p["yield_q_per_ha"]
        out[f"{st}|{c}|{us}"] = round(min(max(f, CALIB_CLIP[0]), CALIB_CLIP[1]), 3)
    return out


def lookup_trend(trend, state, crop, season):
    """calibrated (state+season) -> state+season ratio (multi-season crops) -> state -> national+season -> national
    -> 1.0. Returns (factor, level)."""
    us = "all" if crop in WHOLE_YEAR_CROPS else season
    for key, table, level in ((f"{state}|{crop}|{us}", "calibrated", "calibrated to recorded 2016-20 state yield"),
                              (f"{state}|{crop}|{us}", "state_season", "state, same season"),
                              (f"{state}|{crop}", "state", "state, all seasons"),
                              (f"{crop}|{us}", "national_season", "national, same season"),
                              (crop, "national", "national, all seasons")):
        if key in trend.get(table, {}):
            return trend[table][key], level
    return 1.0, "none"

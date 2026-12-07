"""Data pipeline: raw files, cleaning rules, units, leakage, IMD normal matching."""
import os

import numpy as np
import pandas as pd
import pytest

from agrisetu_ml.climate_normals import district_rain_normal, seasonal_temperature, state_rain_normal
from agrisetu_ml.datasets import (FEATURES, FEATURES_NORMAL, RAW, add_history_features, load_district_production,
                                  season_rainfall_table)
from agrisetu_ml.reference import CROPS, PRICE_REALISATION

RAW_FILES = {"district_crop_production_1997_2015.csv": 246_092, "imd_subdivision_rainfall_1901_2015.csv": 4_117,
             "state_crop_yield_1997_2020.csv": 19_690, "crop_recommendation.csv": 2_201,
             "imd_district_rainfall_normal.csv": 642}


@pytest.fixture(scope="module")
def prod():
    return load_district_production()


@pytest.mark.parametrize("name,lines", RAW_FILES.items())
def test_raw_files_present_and_complete(name, lines):
    path = os.path.join(RAW, name)
    assert os.path.exists(path)
    with open(path, encoding="utf-8", errors="ignore") as f:
        assert sum(1 for _ in f) == lines


def test_cleaning_rules(prod):
    assert prod.production.gt(0).all() and prod.area.ge(20).all()
    assert set(prod.crop) <= set(CROPS)
    assert not prod.duplicated(["state", "district", "crop", "season", "year"]).any()
    for c in ("state", "district", "season"):
        assert (prod[c] == prod[c].str.strip()).all()          # no padded labels left
    # outliers removed per crop: nothing beyond the 0.5-99.5 pct band of the raw data remains extreme
    ratio = prod.groupby("crop")["yield"].agg(lambda s: s.max() / s.median())
    assert ratio.max() < 20


def test_units_are_marketable_produce(prod):
    med = prod.groupby("crop").yield_q_ha.median()
    assert 25 <= med["rice"] <= 45          # paddy, not milled rice (~20)
    assert 5 <= med["cotton"] <= 15         # kapas q/ha, not lint bales
    assert 300 <= med["sugarcane"] <= 900   # cane
    assert CROPS["rice"]["q_per_unit"] == pytest.approx(10 / 0.67, rel=1e-3)


def test_history_features_have_no_future_leakage():
    d = pd.DataFrame({"state": "S", "district": "D", "crop": "wheat", "season": "Rabi", "year": [2001, 2002, 2003, 2004],
                      "area": [100.0] * 4, "production": [100.0, 200.0, 400.0, 800.0]})
    d["log_yield"] = np.log(d.production / d.area)
    out = add_history_features(d).sort_values("year").reset_index(drop=True)
    for i in range(len(out)):
        past = out.log_yield.iloc[:i]
        if len(past):
            assert out.hist_mean.iloc[i] == pytest.approx(past.mean())
            assert out.lag1.iloc[i] == pytest.approx(past.iloc[-1])
            assert out.med5.iloc[i] == pytest.approx(past.tail(5).median())
        else:
            assert np.isnan(out.lag1.iloc[i])


def test_feature_lists_do_not_contain_target():
    for f in FEATURES + FEATURES_NORMAL:
        assert f not in ("log_yield", "yield", "yield_q_ha", "production")


def test_imd_normals_are_sane():
    rain, normals = season_rainfall_table()
    assert normals.rain_Kharif.between(100, 3500).all()
    assert rain.year.min() == 1901 and rain.year.max() == 2015


@pytest.mark.parametrize("state,district,season,expected", [
    ("Madhya Pradesh", "Sehore", "kharif", 1067.5), ("Maharashtra", "Latur", "kharif", 752.5),
    ("Rajasthan", "Jaisalmer", "kharif", 158.4), ("Karnataka", "Mandya", "kharif", 285.1),
    ("Telangana", "Nizamabad", "kharif", 920.1),         # listed under Andhra Pradesh in the IMD file
    ("Rajasthan", "Ganganagar", "kharif", None),         # truncated IMD name 'SRI GANGANAGA' -> must match
    ("Uttar Pradesh", "Balrampur", "kharif", None),      # must not collide with Chhattisgarh's alias
])
def test_district_normal_matching(state, district, season, expected):
    v = district_rain_normal(state, district, season)
    assert v is not None
    if expected:
        assert v == pytest.approx(expected, abs=0.1)
    if state == "Uttar Pradesh":
        assert v != district_rain_normal("Chhattisgarh", "Balrampur", season)


def test_district_normals_cover_99pct_of_cropped_area(prod):
    area = prod[prod.year >= 2010].groupby(["state", "district"]).area.sum().reset_index()
    hit = [district_rain_normal(s, d, "kharif") is not None for s, d in zip(area.state, area.district)]
    assert area[np.array(hit)].area.sum() / area.area.sum() >= 0.99


def test_state_normal_is_farm_weighted_not_coastal():
    # Maharashtra's sub-division mean (1,303 mm) is inflated by the Konkan coast; the farm-weighted value must not be
    assert 650 <= state_rain_normal("Maharashtra", "kharif") <= 950


@pytest.mark.parametrize("state,season,lo,hi", [("Punjab", "zaid", 26, 29), ("Madhya Pradesh", "kharif", 26, 28.5),
                                                 ("Punjab", "rabi", 15, 17.5), ("Kerala", "kharif", 26.5, 28)])
def test_temperature_normals_from_imd(state, season, lo, hi):
    v, src = seasonal_temperature(state, season)
    assert lo <= v <= hi and "IMD" in src


def test_price_realisation_documented():
    for crop, (f, src) in PRICE_REALISATION.items():
        assert 0.5 < f <= 1 and src

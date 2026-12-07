"""
Reference-value audit: compares every "normal"/default the system uses with a published real value.

    cd ml/src && python -m agrisetu_ml.audit_reference

Writes reports/reference_audit.json and prints a table. The same checks are asserted in tests/test_reference_audit.py.
"""
import json
import os

import numpy as np

from .climate_normals import (district_rain_normal, seasonal_temperature, state_rain_normal,
                              station_temperature_normals)
from .datasets import REPORTS
from .predictors import yield_predictor
from .reference import CROPS, FERTILISER
from .sharing import LAND_RENT_PER_ACRE_YEAR, STATE_RENT_PER_ACRE_YEAR

# ------------------------------------------------------------------ published values (with sources)
PUBLISHED = {
    "msp_2026_27": {  # Rs/quintal. PIB CCEA 13 May 2026 (kharif), 1 Oct 2025 (rabi), FRP 2026-27
        "rice": 2441, "jowar": 4023, "bajra": 2900, "ragi": 5205, "maize": 2410, "arhar": 8450, "moong": 8780,
        "urad": 8200, "groundnut": 7517, "sunflower": 8343, "soybean": 5708, "sesamum": 10346, "cotton": 8267,
        "wheat": 2585, "barley": 2150, "gram": 5875, "masoor": 7000, "mustard": 6200, "sugarcane": 365},
    "a2fl_cost_2026_27": {  # Rs/quintal, PIB kharif table; rabi = MSP / (1 + official margin)
        "rice": 1627, "jowar": 2682, "bajra": 1858, "ragi": 3470, "maize": 1544, "arhar": 5496, "moong": 5438,
        "urad": 5418, "groundnut": 5011, "sunflower": 5562, "soybean": 3805, "sesamum": 6897, "cotton": 5511,
        "sugarcane": 182, "wheat": round(2585 / 2.09), "gram": round(5875 / 1.59), "mustard": round(6200 / 1.93),
        "masoor": round(7000 / 1.89), "barley": round(2150 / 1.58)},
    "fertiliser_rs_per_bag": {"urea": (266.50, 45, "IFFCO price list, 1 Jan 2025"),
                              "dap": (1350, 50, "IFFCO price list, 1 Jan 2025"),
                              "mop": (1700, 50, "farmer.in fertiliser price list, Jun 2026")},
    "yield_q_per_ha": [  # (crop, scope, value, source)
        ("soybean", "Madhya Pradesh", 10.65, "SOPA 2024: 55.40 lakh t / 52 lakh ha"),
        ("soybean", "India", 10.63, "SOPA 2024: 125.82 lakh t / 118.32 lakh ha"),
        ("mustard", "India", 12.71, "SEA 2025-26 estimate: 1,271 kg/ha"),
    ],
    "rent_range_rs_acre_year": {"rainfed": (5000, 20000), "irrigated_high_rent_regions": (30000, 80000),
                                "source": "Swasya 2025; Punjab Rs 45,000-65,000 (Tribune 2023)"},
}
OLD_TEMPERATURE_ASSUMPTION = {  # the hand-typed table used before this audit (state: kharif, rabi, zaid)
    "Punjab": (30, 16, 32), "Haryana": (30, 17, 32), "Uttar Pradesh": (30, 18, 32), "Uttarakhand": (24, 14, 24),
    "Rajasthan": (30, 19, 33), "Madhya Pradesh": (27.5, 20, 32), "Chhattisgarh": (28, 22, 32), "Gujarat": (29, 23, 31),
    "Maharashtra": (27, 23, 30), "Karnataka": (25, 23, 28), "Telangana": (28, 24, 32), "Tamil Nadu": (29, 26, 30),
    "Kerala": (27, 27, 29), "Bihar": (29, 19, 31), "Jharkhand": (27, 20, 30), "West Bengal": (29, 21, 30),
    "Odisha": (28, 23, 31), "Assam": (28, 19, 26)}


def national_yield(crop, season):
    """Area-weighted all-India yield from the deployed model (state predictions x latest state area)."""
    yp = yield_predictor()
    tot, acc = 0.0, 0.0
    for st in yp.states():
        p = yp.profiles[(yp.profiles.state == st) & (yp.profiles.crop == crop)]
        if not len(p):
            continue
        try:
            r = yp.predict(crop, st, season)
        except ValueError:
            continue
        if r["level"] == "national average":
            continue
        area = float(p[p.season == r["data_season"]].area_last.sum())
        tot += area
        acc += area * r["yield_q_per_ha"]
    return acc / tot if tot else None


def rainfall_audit():
    yp = yield_predictor()
    rows = []
    for st in yp.states():
        if st not in yp.normals.index:
            continue
        old = float(yp.normals.loc[st, "rain_Kharif"])
        weights = yp.profiles[yp.profiles.state == st].groupby("district").area_last.sum().to_dict()
        new = state_rain_normal(st, "kharif", weights)
        if new:
            rows.append({"state": st, "old_state_normal_mm": round(old), "farm_weighted_imd_district_normal_mm": round(new),
                         "diff_pct": round((old / new - 1) * 100, 1)})
    d = yp.profiles.groupby(["state", "district"]).area_last.sum().reset_index()
    diffs = []
    for st, dist in zip(d.state, d.district):
        if st not in yp.normals.index:
            continue
        dn = district_rain_normal(st, dist, "kharif")
        if dn:
            diffs.append(float(yp.normals.loc[st, "rain_Kharif"]) / dn - 1)
    diffs = np.abs(np.array(diffs))
    examples = {f"{s}/{x}": {"district_normal": district_rain_normal(s, x, "kharif"),
                             "old_state_value": round(float(yp.normals.loc[s, "rain_Kharif"]))}
                for s, x in [("Madhya Pradesh", "Sehore"), ("Maharashtra", "Latur"), ("Rajasthan", "Jaisalmer"),
                             ("Karnataka", "Mandya"), ("Punjab", "Ludhiana")]}
    return {"states": sorted(rows, key=lambda r: -abs(r["diff_pct"])),
            "districts_checked": int(len(diffs)),
            "districts_where_state_value_off_by_more_than_20pct": round(float((diffs > 0.2).mean() * 100), 1),
            "districts_where_state_value_off_by_more_than_40pct": round(float((diffs > 0.4).mean() * 100), 1),
            "examples": examples,
            "fix": "Plot rainfall is now compared with the IMD DISTRICT normal (fallback: cropped-area-weighted state "
                   "normal); the resulting anomaly is what the yield model sees."}


def temperature_audit():
    t = station_temperature_normals()
    rows = []
    for st, (k, r, z) in OLD_TEMPERATURE_ASSUMPTION.items():
        if st not in set(t.state):
            continue
        new = {s: seasonal_temperature(st, s)[0] for s in ("kharif", "rabi", "zaid")}
        rows.append({"state": st, "old": {"kharif": k, "rabi": r, "zaid": z}, "imd_1991_2020": new,
                     "max_abs_diff_c": round(max(abs(k - new["kharif"]), abs(r - new["rabi"]), abs(z - new["zaid"])), 1)})
    return {"states": sorted(rows, key=lambda r: -r["max_abs_diff_c"]),
            "fix": "Replaced by IMD 1991-2020 station normals (one representative station per state)."}


def main():
    out = {}
    # prices & costs
    out["msp"] = {c: {"system": CROPS[c]["price"], "published": v, "ok": CROPS[c]["price"] == v}
                  for c, v in PUBLISHED["msp_2026_27"].items()}
    out["a2fl_cost"] = {c: {"system": CROPS[c]["cost_q"], "published": v, "ok": abs(CROPS[c]["cost_q"] - v) <= 1}
                        for c, v in PUBLISHED["a2fl_cost_2026_27"].items()}
    out["fertiliser"] = {k: {"system_rs_per_bag": round(FERTILISER[k]["price_per_kg"] * bag, 2), "published": price,
                             "source": src, "ok": abs(FERTILISER[k]["price_per_kg"] * bag - price) < 1}
                         for k, (price, bag, src) in PUBLISHED["fertiliser_rs_per_bag"].items()}
    # rent
    lo_r, hi_r = PUBLISHED["rent_range_rs_acre_year"]["rainfed"]
    out["rent"] = {"defaults": LAND_RENT_PER_ACRE_YEAR, "state_defaults": STATE_RENT_PER_ACRE_YEAR,
                   "rainfed_default_in_published_range": lo_r <= LAND_RENT_PER_ACRE_YEAR["none"] <= hi_r,
                   "note": "Irrigated defaults outside Punjab are ASSUMPTIONS (no state survey found); the farm plan "
                           "warns and asks for the local rent."}
    # yields
    yp = yield_predictor()
    ychecks = []
    for crop, scope, val, src in PUBLISHED["yield_q_per_ha"]:
        season = CROPS[crop]["seasons"][0]
        pred = national_yield(crop, season) if scope == "India" else yp.predict(crop, scope, season)["yield_q_per_ha"]
        ychecks.append({"crop": crop, "scope": scope, "system": round(pred, 2), "published": val, "source": src,
                        "diff_pct": round((pred / val - 1) * 100, 1)})
    out["yield"] = ychecks
    bt = os.path.join(REPORTS, "real_world_backtest.json")
    if os.path.exists(bt):
        out["yield_backtest_2016_19"] = json.load(open(bt))
    out["rainfall"] = rainfall_audit()
    out["temperature"] = temperature_audit()
    os.makedirs(REPORTS, exist_ok=True)
    with open(os.path.join(REPORTS, "reference_audit.json"), "w") as f:
        json.dump(out, f, indent=2, default=str)
    print(json.dumps({k: v for k, v in out.items() if k not in ("msp", "a2fl_cost")}, indent=1, default=str)[:6000])
    print("MSP all match:", all(v["ok"] for v in out["msp"].values()),
          "| A2+FL all match:", all(v["ok"] for v in out["a2fl_cost"].values()))
    return out


if __name__ == "__main__":
    main()

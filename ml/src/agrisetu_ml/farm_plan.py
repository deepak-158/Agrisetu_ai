"""
AI Farm Plan - the single end-to-end pipeline.

 FARM INPUT -> candidate crops (grown locally, suitable for the season)
            -> YIELD (ML, real district data) x plot adjustment (agronomic rules)
            -> FERTILIZER (soil-test rules) -> COST (official A2+FL) -> REVENUE (MSP/FRP) -> PROFIT
            -> rank crops by risk-adjusted profit -> PROFIT SHARING + RESPONSIBILITIES -> FINAL PLAN

Every number in the output is tagged in `value_sources` as USER_INPUT, MODEL_PREDICTION, CALCULATED,
EXTERNAL_DATA or ASSUMPTION.
"""
import math

from .agronomy import plot_adjustment, suitability
from .climate_normals import rain_after_season, seasonal_temperature
from .economics import COST_HEADS, economics, estimate_costs
from .fertilizer import fertiliser_plan
from .predictors import SEASON_MONTHS, crop_recommender, yield_predictor
from .reference import CROPS, HA_PER_ACRE, IRRIGATION, SEASONS, SOIL_TYPES
from .sharing import default_rent, land_value, sharing_analysis

SEASON_DAYS = 120
MIN_SUITABILITY = 30.0     # crops below this agronomic score are not recommended
MIN_LOCAL_SHARE = 0.003    # crop must cover >= 0.3 % of the district's seasonal area to count as "grown here"
RARE_CROP_SHARE = 0.05     # below 5 % local area share: thin local market / procurement / know-how ->
# Top pick is chosen only among crops that are ESTABLISHED locally (>= 5 % of the season's area): what farmers
# actually grow reflects markets, buyers and local know-how that no model sees. More profitable rare crops
# are reported as "opportunities" with a caution instead of being recommended.
RARE_CROP_EXTRA_RISK = 0.10  # +10 % price-fall risk in the bad year (ASSUMPTION)


class FarmPlanError(ValueError):
    pass


def c_duration(crop):
    return CROPS[crop]["duration"]


def _prob_better(a, b):
    """P(a is the better choice than b). Scores ~ Normal; sd from each crop's P10 bad year (P10 = mean - 1.28 sd),
    scaled like the score (per 120 days of land use)."""
    def sd(e):
        pe = e["eco"]["profit_estimation"]
        return max((pe["net_profit_rs"] - pe["bad_year_profit_rs"]) / 1.28, 1.0) / max(1.0, c_duration(e["crop"]) / SEASON_DAYS)
    z = (a["score"] - b["score"]) / math.sqrt(sd(a) ** 2 + sd(b) ** 2)
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _num(k, v, lo, hi, unit=""):
    """Strict number: int/float or a numeric string. Rejects bool (True is not 1 acre), NaN, inf, lists, dicts ..."""
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise FarmPlanError(f"{k} must be a number")
    try:
        v = float(v.strip() if isinstance(v, str) else v)
    except (ValueError, OverflowError):
        raise FarmPlanError(f"{k} must be a number")
    if not math.isfinite(v) or not lo <= v <= hi:
        raise FarmPlanError(f"{k} must be between {lo:g} and {hi:g} {unit}".strip())
    return v


def _text(k, v, required=False):
    if v is None or (isinstance(v, str) and not v.strip()):
        if required:
            raise FarmPlanError(f"missing required inputs: ['{k}']")
        return None
    if not isinstance(v, str):
        raise FarmPlanError(f"{k} must be text")
    if len(v) > 100:
        raise FarmPlanError(f"{k} is too long")
    return v.strip()


def _num_map(k, v, allowed, lo, hi, unit, allow_none=False):
    """Dict of {name: number}; names must be known (a typo such as 'seed' would otherwise be ignored silently)."""
    if v is None:
        return None
    if not isinstance(v, dict):
        raise FarmPlanError(f"{k} must be an object like {{name: number}}")
    out = {}
    for name, val in v.items():
        key = name.strip().lower() if isinstance(name, str) else None
        if key not in allowed:
            raise FarmPlanError(f"{k}: unknown key {name!r}; allowed: {sorted(allowed)}")
        if val is None and allow_none:
            continue
        out[key] = _num(f"{k}[{key}]", val, lo, hi, unit)
    return out


def _validate(x):
    if not isinstance(x, dict):
        raise FarmPlanError("input must be an object")
    req = ["state", "season", "land_size_acres", "soil_type", "temperature"]
    missing = [k for k in req if x.get(k) is None or (isinstance(x.get(k), str) and not x[k].strip())]
    if missing:
        raise FarmPlanError(f"missing required inputs: {missing}")
    x["state"] = _text("state", x["state"], required=True)
    x["district"] = _text("district", x.get("district"))
    for k, allowed, default in (("season", SEASONS, None), ("soil_type", SOIL_TYPES, None),
                                ("irrigation", IRRIGATION, "none")):
        v = x.get(k)
        if v is None or v == "":
            v = default
        if not isinstance(v, str) or v.strip().lower() not in allowed:
            raise FarmPlanError(f"{k} must be one of {list(allowed)}")
        x[k] = v.strip().lower()
    x["land_size_acres"] = _num("land_size_acres", x["land_size_acres"], 0, 1000, "acres")
    if x["land_size_acres"] <= 0:
        raise FarmPlanError("land_size_acres must be between 0 and 1000")
    crop = _text("crop", x.get("crop"))
    if crop is not None:
        crop = crop.lower()
        if crop not in CROPS:
            raise FarmPlanError(f"crop must be one of {sorted(CROPS)}")
        if x["season"] not in CROPS[crop]["seasons"]:
            raise FarmPlanError(f"{crop} is grown in {CROPS[crop]['seasons']}, not {x['season']}")
    x["crop"] = crop
    # numeric ranges (physically possible values; anything outside is a typing / unit error)
    bounds = {"temperature": (-5, 50, "deg C"), "rainfall_mm": (0, 5000, "mm per season"),
              "monsoon_rainfall_mm": (0, 5000, "mm"), "humidity": (0, 100, "%"), "ph": (3, 10, ""),
              "nitrogen": (0, 2000, "kg/ha"), "phosphorus": (0, 500, "kg/ha"), "potassium": (0, 2000, "kg/ha"),
              "organic_carbon": (0, 10, "%"), "market_price": (1, 100000, "Rs/quintal"),
              "land_rent_per_acre_year": (0, 500000, "Rs")}
    for k, (lo, hi, unit) in bounds.items():
        v = x.get(k)
        x[k] = None if v is None or (isinstance(v, str) and not v.strip()) else _num(k, v, lo, hi, unit)
    x["market_prices"] = _num_map("market_prices", x.get("market_prices"), set(CROPS), 1, 100000, "Rs/quintal")
    x["cost_overrides_per_acre"] = _num_map("cost_overrides_per_acre", x.get("cost_overrides_per_acre"),
                                            set(COST_HEADS), 0, 1e6, "Rs/acre", allow_none=True)
    x["custom_owner_pays"] = _num_map("custom_owner_pays", x.get("custom_owner_pays"), set(COST_HEADS), 0, 1,
                                      "(fraction)")
    fs = x.get("farmer_share")
    if fs is not None and not (isinstance(fs, str) and not fs.strip()):
        fs = _num("farmer_share", fs, 0, 100, "(%)")
        if fs <= 0:
            raise FarmPlanError("farmer_share must be between 10 and 90 (%)")
        fs = fs * 100 if fs <= 1 else fs          # accept 0.75 or 75
        if not 10 <= fs <= 90:
            raise FarmPlanError("farmer_share must be between 10 and 90 (%)")
        x["farmer_share"] = int(round(fs))
    else:
        x["farmer_share"] = None
    return x


NPK_TYPICAL = {"nitrogen": (120, 800), "phosphorus": (3, 120), "potassium": (60, 900)}   # kg/ha, Soil Health Card


def input_checks(x, yp):
    """Plausibility checks on user inputs against the LOCAL normals - catch unit mix-ups before they turn into a
    wrong plan."""
    w = []
    normal, src = yp.local_rain_normal(x["state"], x.get("district"), x["season"])
    r = x.get("rainfall_mm")
    months = {"kharif": "Jun-Sep", "rabi": "Oct-Dec", "zaid": "Mar-May"}[x["season"]]
    if r is not None and normal and x["season"] == "kharif" and r < 0.4 * normal:
        w.append(f"Rainfall {r:.0f} mm is only {r / normal:.0%} of the normal here ({normal:.0f} mm, {months}; {src}). "
                 "Enter the SEASONAL total, not a monthly value - otherwise the plan assumes a severe drought.")
    if r is not None and normal and normal > 50 and r > 2.5 * normal:
        w.append(f"Rainfall {r:.0f} mm is {r / normal:.1f}x the normal here ({normal:.0f} mm, {months}; {src}) - "
                 "please check.")
    t = float(x["temperature"])
    t_norm, t_src = seasonal_temperature(x["state"], x["season"])
    if not 5 <= t <= 42:
        w.append(f"Average season temperature {t} C is unusual - enter the season's AVERAGE, not a daily maximum.")
    elif abs(t - t_norm) > 5:
        w.append(f"Average temperature {t} C differs by {t - t_norm:+.1f} C from the {x['season']} normal "
                 f"({t_norm} C, {t_src}). Enter the season's average (not today's or the daily maximum).")
    low = [k for k, (lo, hi) in NPK_TYPICAL.items() if x.get(k) is not None and not lo <= float(x[k]) <= hi]
    n = x.get("nitrogen")
    if n is not None and float(n) < 150:
        w.append(f"Soil N = {n} kg/ha is far below normal Soil Health Card values (usually 150-600 kg/ha). If you "
                 "copied N/P/K from the Kaggle crop dataset (a 0-140 scale), leave them empty instead - the "
                 "fertiliser dose is being raised by 25% because N looks 'low'.")
    elif low:
        w.append(f"Check the soil test values for {', '.join(low)} (units must be kg/ha from the Soil Health Card).")
    return w


def evaluate_crop(x, crop, yp, rainfall, local_share=None):
    """Full economics for one crop on this plot."""
    extra_rain, _ = rain_after_season(x["state"], x.get("district"), x["season"], CROPS[crop]["duration"])
    suit = suitability(crop, float(x["temperature"]), rainfall, x["irrigation"], float(x.get("ph") or 7.0),
                       x["soil_type"], x["season"], extra_rain)
    yld = yp.predict(crop, x["state"], x["season"], x.get("district"), x.get("rainfall_mm"),
                     x.get("monsoon_rainfall_mm"), irrigation=x["irrigation"])
    adj = plot_adjustment(suit["score"])
    y, y_lo, y_hi = (yld["yield_q_per_ha"] * adj, yld["yield_q_per_ha_low"] * adj, yld["yield_q_per_ha_high"] * adj)
    acres = float(x["land_size_acres"])
    fert = fertiliser_plan(crop, acres, x.get("nitrogen"), x.get("phosphorus"), x.get("potassium"),
                           x.get("ph"), x.get("organic_carbon"))
    ref_y = yp.reference_yield.get(crop) or yld["yield_q_per_ha"]
    costs = estimate_costs(crop, acres, x["irrigation"], fert["total_cost_rs"], ref_y, x.get("cost_overrides_per_acre"),
                           expected_yield_q_ha=y)
    prices = x.get("market_prices") or {}
    price = prices.get(crop) or (x.get("market_price") if x.get("crop") == crop else None)
    rare = local_share is not None and local_share < RARE_CROP_SHARE
    eco = economics(crop, acres, y, y_lo, y_hi, costs, price, RARE_CROP_EXTRA_RISK if rare else 0.0)
    pe = eco["profit_estimation"]
    # risk-adjusted profit, per season-equivalent: a 330-day sugarcane crop blocks ~3 seasons, so its
    # profit is compared per 120 days of land use with 4-month crops
    season_equiv = max(1.0, c_duration(crop) / SEASON_DAYS)
    score = (0.5 * pe["net_profit_rs"] + 0.5 * pe["bad_year_profit_rs"]) / season_equiv
    pe["profit_per_month_rs"] = round(pe["net_profit_rs"] / (c_duration(crop) / 30))
    return {"crop": crop, "suitability": suit, "yield": yld, "plot_adjustment": adj, "rare_locally": rare,
            "yield_q_ha": (y, y_lo, y_hi), "fertilizer": fert, "costs": costs, "eco": eco, "score": score}


def farm_plan(inputs):
    if not isinstance(inputs, dict):
        raise FarmPlanError("input must be an object")
    x = _validate(dict(inputs))
    yp = yield_predictor()
    if yp.canonical_state(x["state"]) is None:
        raise FarmPlanError(f"unknown state '{x['state']}'. Known: {yp.states()}")
    x["state"] = yp.canonical_state(x["state"])
    warnings, acres = [], float(x["land_size_acres"])

    # rainfall: user value, else IMD normal for the state/season (via the yield predictor)
    rainfall = x.get("rainfall_mm")
    rain_normal, rain_src = yp.local_rain_normal(x["state"], x.get("district"), x["season"])
    if rainfall is None:
        rainfall = rain_normal
        warnings.append(f"No rainfall given - normal used: {rainfall:.0f} mm ({rain_src}).")
    warnings += input_checks(x, yp)

    # ---- 1. candidate crops ------------------------------------------------------------------
    local = yp.locally_grown(x["state"], x.get("district"), x["season"])
    forced = x.get("crop")
    candidates = [c for c, sh in local.items() if x["season"] in CROPS[c]["seasons"] and sh >= MIN_LOCAL_SHARE]
    if not candidates:
        candidates = [c for c in CROPS if x["season"] in CROPS[c]["seasons"]]
        warnings.append("No local production records found - all crops of the season were considered.")
    if forced:
        # the user's crop is the plan; the other local crops are still evaluated for comparison
        candidates = [forced] + [c for c in candidates if c != forced]
        if forced not in local:
            warnings.append(f"{forced} has no production record in this area/season - yield uses a fallback.")

    evaluated = [evaluate_crop(x, c, yp, float(rainfall), local.get(c, 0.0)) for c in candidates]
    suitable = [e for e in evaluated if e["suitability"]["score"] >= MIN_SUITABILITY]
    if not suitable:
        suitable = evaluated
        warnings.append(f"No crop reaches the minimum suitability ({MIN_SUITABILITY}) on this plot this season - "
                        "the best of the unsuitable options is shown. Irrigation or another season is advised.")
    if x.get("crop") is None and len(suitable) < len(evaluated) and suitable is not evaluated:
        dropped = [e["crop"] for e in evaluated if e not in suitable]
        warnings.append(f"Not suitable for this plot (agronomic score < {MIN_SUITABILITY}): {', '.join(dropped)}")
    suitable.sort(key=lambda e: e["score"], reverse=True)
    if forced:
        best = next(e for e in evaluated if e["crop"] == forced)
        suitable = [best] + [e for e in suitable if e is not best]
        better = [e for e in suitable[1:] if e["score"] > best["score"]]
        if better:
            alt = better[0]["crop"]
            rare = (f" - but {alt} covers only {local.get(alt, 0) * 100:.1f}% of the local area, so check its "
                    "local market first") if local.get(alt, 0) < RARE_CROP_SHARE else ""
            warnings.append(f"You chose {forced}; {alt} looks more profitable here (risk-adjusted){rare}. "
                            "See alternatives.")
    else:
        established = [e for e in suitable if not e["rare_locally"]]
        best = (established or suitable)[0]
        suitable = [best] + [e for e in suitable if e is not best]
    opportunities = [e for e in suitable[1:] if e["rare_locally"] and e["score"] > best["score"]]
    crop, c = best["crop"], CROPS[best["crop"]]

    # ---- 2. benchmark classifier opinion (Kaggle model, climate-only) -------------------------
    clf = None
    try:
        rc = crop_recommender("climate_only").predict({
            "temperature": float(x["temperature"]), "humidity": float(x.get("humidity") or 65),
            "ph": float(x.get("ph") or 7.0), "rainfall": float(rainfall) / SEASON_MONTHS[x["season"]]})
        clf = {**rc, "note": ("Benchmark classifier trained on the Kaggle crop-recommendation dataset (22 crops, "
                              "climate + pH features, rainfall fed as monthly average). Shown as a second opinion; "
                              "the ranking above uses real district production data and economics.")}
    except Exception as e:  # classifier is optional for the plan
        warnings.append(f"Crop classifier unavailable: {e}")
    label_to_crop = {v["clf_label"]: k for k, v in CROPS.items() if v["clf_label"]}
    clf_prob = None
    if clf:
        probs = {clf["recommended_crop"]: clf["confidence"], **{a["crop"]: a["confidence"] for a in clf["alternatives"]}}
        clf_prob = next((p for lbl, p in probs.items() if label_to_crop.get(lbl) == crop), None)
        clf["top_class_is_a_plan_crop"] = clf["recommended_crop"] in label_to_crop
    if len(suitable) > 1:
        rival = max(suitable[1:], key=lambda e: e["score"])
        conf = round(_prob_better(best, rival), 3)
    else:
        conf = None    # nothing to compare against

    # ---- 3. sharing ---------------------------------------------------------------------------
    eco = best["eco"]
    lv, lv_src = land_value(x["irrigation"], acres, c["duration"], x.get("land_rent_per_acre_year"), x["state"])
    if not x.get("land_rent_per_acre_year"):
        rent, _, rent_src = default_rent(x["irrigation"], x["state"])
        warnings.append(f"Land rent not given - Rs {rent:,}/acre/year assumed ({rent_src}). Enter the local rent: it "
                        "decides the fair split.")
    share = sharing_analysis(eco["_revenue"], best["costs"]["cost_breakdown_rs"], lv, x.get("farmer_share"),
                             x.get("custom_owner_pays"), bad_revenue=eco["_bad_revenue"])
    if best["rare_locally"]:
        warnings.append(f"{crop} covers only {round(local.get(crop, 0)*100, 1)}% of the local area - check the local "
                        "market / procurement before choosing it (extra price risk included).")
    if eco["profit_estimation"]["net_profit_rs"] < 0:
        warnings.append("Expected profit is NEGATIVE for the best crop - reconsider leasing this season.")
    y, y_lo, y_hi = best["yield_q_ha"]
    for w in best["yield"]["warnings"] + best["fertilizer"]["warnings"]:
        warnings.append(w)
    if not x.get("ph"):
        warnings.append("No soil pH given - neutral pH 7.0 assumed.")

    total_prod = eco["production"]["total_quintal"]
    return {
        "crop_recommendation": {
            "recommended_crop": crop, "hindi_name": c["hindi"], "season": x["season"],
            "duration_days": c["duration"],
            "confidence": conf,
            "confidence_note": ("Estimated probability that this crop is a better choice than the best other local "
                                "option, from each crop's expected and bad-year profit. Not a guarantee."
                                + (" You chose this crop; the number says how it compares." if forced else "")),
            "chosen_by_user": bool(forced),
            "classifier_probability": clf_prob,
            "suitability_score": best["suitability"]["score"],
            "grown_locally_area_share_pct": round(local.get(crop, 0) * 100, 2),
            "alternatives": [{"crop": e["crop"], "hindi_name": CROPS[e["crop"]]["hindi"],
                              "suitability_score": e["suitability"]["score"],
                              "expected_yield_q_per_acre": round(e["yield_q_ha"][0] * HA_PER_ACRE, 2),
                              "net_profit_rs": e["eco"]["profit_estimation"]["net_profit_rs"],
                              "bad_year_profit_rs": e["eco"]["profit_estimation"]["bad_year_profit_rs"],
                              "profit_per_month_rs": e["eco"]["profit_estimation"]["profit_per_month_rs"],
                              "duration_days": CROPS[e["crop"]]["duration"]}
                             for e in suitable[1:6]],
            "opportunities": [{"crop": e["crop"], "local_area_share_pct": round(local.get(e["crop"], 0) * 100, 2),
                               "net_profit_rs": e["eco"]["profit_estimation"]["net_profit_rs"],
                               "note": "Looks more profitable but is rarely grown here - verify buyers, mandi price "
                                       "and local experience before switching."} for e in opportunities],
            "ranking_method": ("Crops grown in this area and season, ranked by (0.5 x expected profit + 0.5 x bad-year "
                               "profit) per 120 days of land use; the top pick must be established locally "
                               f"(>= {RARE_CROP_SHARE:.0%} of the season's area)"),
            "benchmark_classifier": clf,
        },
        "yield_prediction": {
            "expected_yield_q_per_ha": round(y, 2), "expected_yield_q_per_acre": round(y * HA_PER_ACRE, 2),
            "total_production_quintal": total_prod,
            "range_total_quintal": eco["production"]["range_total_quintal"],
            "range_meaning": "P10-P90: about 8 in 10 seasons should fall inside this range",
            "area_yield_from_model_q_per_ha": best["yield"]["yield_q_per_ha"],
            "plot_adjustment_factor": best["plot_adjustment"],
            "model_level": best["yield"]["level"], "model": best["yield"].get("model"),
            "history": best["yield"]["history"],
        },
        "fertilizer_recommendation": best["fertilizer"],
        "cost_estimation": best["costs"],
        "revenue_estimation": eco["revenue_estimation"],
        "profit_estimation": eco["profit_estimation"],
        "profit_sharing": share,
        "responsibility_allocation": share["selected"]["responsibility_allocation"],
        "explainability": {
            "why_this_crop": [
                f"{crop} is grown on {round(local.get(crop, 0)*100, 1)}% of the {x['season']} area in this "
                f"{'district' if x.get('district') else 'state'} (government records).",
                f"Agronomic suitability of your plot for {crop}: {best['suitability']['score']}/100.",
                (f"You chose {crop}: it ranks #{sorted(suitable, key=lambda e: -e['score']).index(best) + 1} of "
                 f"{len(suitable)} suitable local crops on risk-adjusted profit." if forced else
                 f"Highest risk-adjusted profit (per 120 days of land use) among the {len(suitable)} suitable local "
                 f"crops that are established here."),
            ],
            "suitability_factors": best["suitability"]["factors"],
            "limiting_factors": best["suitability"]["limiting_factors"],
            "yield_reasoning": _yield_reason(best),
        },
        "value_sources": {
            "inputs": "USER_INPUT", "rainfall_mm": "USER_INPUT" if x.get("rainfall_mm") is not None else "EXTERNAL_DATA",
            "area_yield": best["yield"]["source"], "plot_adjustment_factor": "ASSUMPTION",
            "fertilizer_quantities": "CALCULATED", "fertilizer_prices": "EXTERNAL_DATA",
            "cost_estimation": "CALCULATED (from EXTERNAL_DATA A2+FL; head split is ASSUMPTION)",
            "market_price": eco["revenue_estimation"]["price_source"], "revenue": "CALCULATED", "profit": "CALCULATED",
            "land_value": lv_src, "sharing_templates": "ASSUMPTION (configurable)", "shares": "CALCULATED",
            "confidence": "MODEL_PREDICTION",
        },
        "assumptions": [
            "Yield model trained on district data up to 2015, brought to 2018-20 level with a state trend factor.",
            "Plot adjustment scales the district average by the plot's agronomic suitability (0.5x-1.10x).",
            "Costs are CACP A2+FL (paid-out + family labour); land rent is excluded and handled in sharing.",
            "Prices are MSP/FRP 2026-27; market prices may differ - enter your local price to override.",
            "Recommended fertiliser is assumed to be applied as per the plan.",
        ],
        "warnings": warnings,
        "disclaimer": "Estimates for planning only - not a guarantee of yield, price or profit.",
    }


def _yield_reason(e):
    h = e["yield"]["history"]
    if not h:
        return "No local history - all-India average yield used."
    if h["uses_normal_year_model"]:
        start = (f"Local {e['crop']} records: median of the last 5 = {h['median_last_5_records_q_per_ha']} q/ha "
                 f"(last record {h['last_recorded_yield_q_per_ha']} q/ha in {h['last_recorded_year']}, "
                 f"{h['years_since_last_record']} years ago, so it is not used as the base). ")
    else:
        start = (f"Last recorded {e['crop']} yield here: {h['last_recorded_yield_q_per_ha']} q/ha "
                 f"({h['last_recorded_year']}). ")
    return (start + f"The ML model expects {h['ml_change_vs_base_pct']:+}% vs that base for your rainfall, a trend factor "
            f"of {h['trend_factor_to_2020']} brings it to recent levels, and your plot's conditions give a "
            f"x{e['plot_adjustment']} adjustment.")

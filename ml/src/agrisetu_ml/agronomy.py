"""
Rule-based agronomic suitability (explainable, sourced from ICAR/SAU package-of-practices ranges).
Used for: (1) crop suitability score of a specific plot, (2) adjusting the district-average yield
to the plot, (3) the land-suitability score in the marketplace.
"""
import math

from .climate_normals import LONG_CROP_DAYS
from .reference import CROPS, IRRIGATION_CAPACITY_MM, IRRIGATION_EFFICIENCY

ADVICE = {
    "temperature": "Temperature is outside this crop's comfortable range - change sowing date or crop.",
    "water": "Water is the limiting factor - add irrigation (drip / protective irrigation) or choose a less thirsty crop.",
    "excess_water": "Too much water for this crop - ensure drainage (raised beds / ridges) or choose rice.",
    "ph": "Soil pH is not ideal - lime for acidic soil, gypsum for alkaline soil (as per soil test).",
    "soil_type": "This soil type is not typical for the crop - expect lower yield.",
}


def _band(x, lo, hi, width, floor):
    if lo <= x <= hi:
        return 1.0
    d = (lo - x) if x < lo else (x - hi)
    return max(floor, math.exp(-((d / width) ** 2)))


# Plant-available water stored in the soil profile after the monsoon (mm, approximate). Rabi crops on
# black / clay soils (e.g. rainfed chickpea) live largely on this residual moisture.
RESIDUAL_MOISTURE_MM = {"black": 150, "clay": 130, "alluvial": 100, "loamy": 100, "red": 60, "laterite": 60, "sandy": 40}


def effective_water(crop, rainfall_mm, irrigation, soil_type=None, season=None, extra_rain_mm=0.0):
    """Seasonal rain (+ residual soil moisture for rabi) + irrigation. Farmers irrigate only to fill the deficit
    up to the crop's optimum. Long-duration crops (> 150 days) also get the normal rain of the months they stay
    in the field after the season (extra_rain_mm), and irrigation over their whole duration."""
    cap = IRRIGATION_CAPACITY_MM.get(irrigation, 0) * IRRIGATION_EFFICIENCY.get(irrigation, 1.0)
    duration = CROPS[crop]["duration"]
    if duration > LONG_CROP_DAYS:
        cap *= duration / 120
    wmin, wmax = CROPS[crop]["water"]
    natural = rainfall_mm + extra_rain_mm + (RESIDUAL_MOISTURE_MM.get(soil_type, 80) if season == "rabi" else 0)
    target = (wmin + wmax) / 2
    return natural + min(cap, max(0.0, target - natural))


def factors(crop, temperature, rainfall_mm, irrigation, ph, soil_type, season=None, extra_rain_mm=0.0):
    c = CROPS[crop]
    f = {"temperature": _band(temperature, *c["temp"], width=6.0, floor=0.15)}
    w = effective_water(crop, rainfall_mm, irrigation, soil_type, season, extra_rain_mm)
    wmin, wmax = c["water"]
    if w < wmin:
        f["water"] = max(0.1, (w / wmin) ** 1.2)
    elif w > wmax:
        tol = 1.2 if crop == "rice" else (0.5 if soil_type == "clay" else 0.8)
        f["water"] = max(0.35, math.exp(-(((w - wmax) / (wmax * tol)) ** 2)))
    else:
        f["water"] = 1.0
    f["ph"] = _band(ph, *c["ph"], width=1.2, floor=0.35)
    f["soil_type"] = 1.0 if soil_type in c["soils"] else 0.8
    return f, w


def suitability(crop, temperature, rainfall_mm, irrigation, ph, soil_type, season=None, extra_rain_mm=0.0):
    f, w = factors(crop, temperature, rainfall_mm, irrigation, ph, soil_type, season, extra_rain_mm)
    score = 1.0
    for v in f.values():
        score *= v
    limiting = []
    for k, v in sorted(f.items(), key=lambda kv: kv[1]):
        if v < 0.9:
            key = "excess_water" if (k == "water" and w > CROPS[crop]["water"][1]) else k
            limiting.append({"factor": k, "score": round(v, 2), "advice": ADVICE[key]})
    return {"score": round(score * 100, 1), "factors": {k: round(v, 2) for k, v in f.items()},
            "effective_water_mm": round(w), "limiting_factors": limiting}


# District yields are averages over many farms (mixed irrigation, soils). A typical farm scores ~0.85
# on these factors, so a plot's yield = district yield x (plot score / 0.85), kept within 0.5-1.10.
TYPICAL_FARM_SCORE = 0.85


def plot_adjustment(score_pct):
    return round(min(max((score_pct / 100) / TYPICAL_FARM_SCORE, 0.5), 1.10), 3)

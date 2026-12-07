"""
AI land recommendation: how well does a land listing fit a farmer's profile?

Score 0-100 = weighted sum of explainable factors (weights below). Crop suitability comes from the AI
farm plan for the land (real-data yield model + agronomy). This is a matching aid, NOT a guarantee.
"""
from .geo import haversine_km

WEIGHTS = {"location": 25, "crop_suitability": 20, "area": 15, "irrigation": 15, "budget": 10, "soil": 10,
           "agreement": 5}


def _area(land, p):
    lo, hi = p.desired_area_min, p.desired_area_max
    a = land.area_acres
    if lo is None and hi is None:
        return 1.0, "No area preference"
    if (lo is None or a >= lo) and (hi is None or a <= hi):
        return 1.0, f"{a} acres is within your range"
    target = lo if (lo is not None and a < lo) else hi
    return max(0.0, 1 - abs(a - target) / max(target, 1)), f"{a} acres vs your range {lo or 0}-{hi or 'any'}"


def _location(land, p):
    if p.lat is not None and land.lat is not None:
        d = haversine_km(p.lat, p.lng, land.lat, land.lng)
        maxd = p.max_distance_km or 50
        s = 1.0 if d <= maxd * 0.5 else max(0.0, 1 - (d - maxd * 0.5) / (maxd * 1.5))
        return s, f"{d} km away (your limit {maxd:.0f} km)", d
    if p.preferred_district and land.district and p.preferred_district.lower() == land.district.lower():
        return 1.0, "In your preferred district", None
    if p.preferred_state and p.preferred_state.lower() == land.state.lower():
        return 0.6, "In your preferred state", None
    if not p.preferred_state:
        return 0.5, "No location preference set", None
    return 0.0, f"Outside your preferred state ({p.preferred_state})", None


def _irrigation(land, p):
    if p.irrigation_required:
        s = {"none": 0.0, "limited": 0.5}.get(land.irrigation, 1.0)
        return s, f"Irrigation: {land.irrigation} (you need irrigation)"
    return 1.0, f"Irrigation: {land.irrigation}"


def _budget(land, p):
    rent, cap = land.expected_rent_per_acre_year, p.budget_max_rent_per_acre
    if rent is None or cap is None:
        return 1.0, "No rent/budget constraint"
    if rent <= cap:
        return 1.0, f"Rent Rs {rent:,.0f}/acre within budget Rs {cap:,.0f}"
    return max(0.0, cap / rent), f"Rent Rs {rent:,.0f}/acre above budget Rs {cap:,.0f}"


def _soil(land, p):
    if not p.soil_preference:
        return 1.0, f"{land.soil_type} soil (no preference)"
    if land.soil_type in p.soil_preference:
        return 1.0, f"{land.soil_type} soil matches your preference"
    return 0.4, f"{land.soil_type} soil is not in your preference {p.soil_preference}"


def _agreement(land, p):
    a, b = land.preferred_farmer_share, p.preferred_farmer_share
    if a is None or b is None:
        return 1.0, "Share ratio open to negotiation"
    diff = abs(a - b)
    return max(0.0, 1 - diff / 30), f"Owner prefers {a}% farmer share, you prefer {b}%"


def _crop(plan_result, p):
    if not plan_result:
        return 0.5, "AI crop plan unavailable", None
    cr = plan_result["crop_recommendation"]
    options = [{"crop": cr["recommended_crop"], "suitability_score": cr["suitability_score"],
                "net_profit_rs": plan_result["profit_estimation"]["net_profit_rs"]}] + cr["alternatives"]
    prefs = [c.lower() for c in (p.preferred_crops or [])]
    chosen = [o for o in options if o["crop"] in prefs] if prefs else []
    best = max(chosen or options[:1], key=lambda o: o["suitability_score"])
    note = (f"Your crop {best['crop']} suits this land {best['suitability_score']:.0f}/100"
            if chosen else f"AI best crop here: {best['crop']} (suitability {best['suitability_score']:.0f}/100)")
    if prefs and not chosen:
        note += f"; your preferred crops {p.preferred_crops} are not among the suitable local crops"
        return best["suitability_score"] / 100 * 0.6, note, best
    return best["suitability_score"] / 100, note, best


def match(land, profile, plan_result=None):
    parts = {}
    s, why, dist = _location(land, profile)
    parts["location"] = (s, why)
    parts["crop_suitability"] = _crop(plan_result, profile)[:2]
    parts["area"] = _area(land, profile)
    parts["irrigation"] = _irrigation(land, profile)
    parts["budget"] = _budget(land, profile)
    parts["soil"] = _soil(land, profile)
    parts["agreement"] = _agreement(land, profile)
    total = sum(WEIGHTS[k] * v[0] for k, v in parts.items())
    breakdown = [{"factor": k, "weight": WEIGHTS[k], "score": round(v[0] * 100), "explanation": v[1]}
                 for k, v in parts.items()]
    out = {"land_id": land.id, "suitability_score": round(total, 1), "distance_km": dist, "breakdown": breakdown,
           "note": "Matching score to help you shortlist - not a guarantee of results."}
    if plan_result:
        out["ai_crop"] = plan_result["crop_recommendation"]["recommended_crop"]
        out["expected_profit_rs"] = plan_result["profit_estimation"]["net_profit_rs"]
    return out

"""
Economic engine - deterministic, no ML.

  production  = predicted yield (q/ha) x land (ha)                                  [CALCULATED]
  revenue     = production x price (MSP/FRP 2026-27, or the user's price)          [CALCULATED]
  cost        = official A2+FL cost per hectare split into heads, with fertiliser
                taken from the fertiliser plan; any head can be overridden by user  [CALCULATED]
  net profit  = revenue - cost                                                       [CALCULATED]

A2+FL = all paid-out costs + imputed family labour (CACP definition). It EXCLUDES land rent, which
is exactly right here: land is the owner's contribution and is handled in the sharing engine.
"""
from .reference import (COST_SHARES, CROPS, FERTILISER_SHARE_OF_A2FL, HA_PER_ACRE, PRICE_AT_MSP, PRICE_REALISATION, PRICE_RISK)

COST_HEADS = ["seeds", "fertilizer", "pesticide", "labour", "irrigation", "machinery", "other"]


def cost_per_ha(crop, reference_yield_q_ha):
    """Official A2+FL cost per hectare = (Rs/quintal) x all-India average yield (q/ha)."""
    c = CROPS[crop]
    if c.get("cost_q"):
        return c["cost_q"] * reference_yield_q_ha, "EXTERNAL_DATA", (
            f"A2+FL Rs {c['cost_q']}/q x all-India yield {reference_yield_q_ha} q/ha (2018-20). {c['price_src']}")
    return c["cost_ha_assumed"], "ASSUMPTION", "Typical cost of cultivation - no official CACP figure; override it"


# Costs per hectare rise with productivity, but less than proportionally: CACP state data give an elasticity of
# about 0.5 (maize 2016-17: Jharkhand Rs 24.7k/ha vs Bihar Rs 32.3k/ha at ~20 vs 36 q/ha -> 0.45; paddy 2019-20:
# UP Rs 58k/ha vs Punjab Rs 76k/ha at ~40 vs 65 q/ha -> 0.56; Gaon Connection, citing CACP). Using the all-India
# cost everywhere made low-yield rain-fed districts look loss-making and high-yield ones implausibly profitable.
COST_YIELD_ELASTICITY = 0.5
COST_SCALE_LIMITS = (0.6, 1.4)


def cost_yield_scale(expected_yield_q_ha, reference_yield_q_ha):
    if not expected_yield_q_ha or not reference_yield_q_ha:
        return 1.0
    f = (expected_yield_q_ha / reference_yield_q_ha) ** COST_YIELD_ELASTICITY
    return min(max(f, COST_SCALE_LIMITS[0]), COST_SCALE_LIMITS[1])


def estimate_costs(crop, land_acres, irrigation, fertilizer_cost_rs, reference_yield_q_ha, overrides_per_acre=None,
                   expected_yield_q_ha=None):
    ha = land_acres * HA_PER_ACRE
    a2fl_ha, src_type, src = cost_per_ha(crop, reference_yield_q_ha)
    scale = cost_yield_scale(expected_yield_q_ha, reference_yield_q_ha)
    non_fert_ha = a2fl_ha * (1 - FERTILISER_SHARE_OF_A2FL) * scale
    share_total = sum(COST_SHARES.values())
    heads, sources = {}, {}
    for h, sh in COST_SHARES.items():
        heads[h] = non_fert_ha * sh / share_total * ha
        sources[h] = "ASSUMPTION" if src_type == "ASSUMPTION" else "CALCULATED"
    if irrigation == "none":
        heads["irrigation"] = 0.0
    heads["fertilizer"] = float(fertilizer_cost_rs)
    sources["fertilizer"] = "CALCULATED"
    for h, v in (overrides_per_acre or {}).items():
        if h in COST_HEADS and v is not None:
            heads[h] = float(v) * land_acres
            sources[h] = "USER_INPUT"
    heads = {h: round(heads.get(h, 0.0)) for h in COST_HEADS}
    total = sum(heads.values())
    return {"cost_breakdown_rs": heads, "cost_sources": sources, "total_cost_rs": total,
            "cost_per_acre_rs": round(total / land_acres), "cost_per_ha_rs": round(total / ha),
            "method": ("Official A2+FL cost of cultivation split into heads by typical CACP cost shares "
                       "(split is an ASSUMPTION); non-fertiliser heads scaled by (expected / all-India yield)^0.5 "
                       "(CACP state costs); fertiliser from the fertiliser plan"),
            "yield_cost_scale": round(scale, 3), "a2fl_source": src}


def economics(crop, land_acres, yield_q_ha, yield_q_ha_low, yield_q_ha_high, costs, price_override=None,
              extra_price_risk=0.0):
    c = CROPS[crop]
    ha = land_acres * HA_PER_ACRE
    realisation, real_src = PRICE_REALISATION.get(crop, (1.0, None))
    if price_override:
        price, price_src, price_note = float(price_override), "USER_INPUT", "Your price"
    elif c["price_src"].startswith("ASSUMPTION"):
        price, price_src, price_note = c["price"], "ASSUMPTION", "Typical mandi price - enter your local price"
    elif realisation < 1:
        price, price_src = round(c["price"] * realisation), "EXTERNAL_DATA (adjusted)"
        price_note = f"MSP Rs {c['price']} x {realisation} - mandi prices are below MSP: {real_src}"
    else:
        price, price_src = c["price"], "EXTERNAL_DATA"
        price_note = f"MSP/FRP 2026-27 - {PRICE_AT_MSP[crop]}" if crop in PRICE_AT_MSP else "MSP/FRP 2026-27"
    prod = yield_q_ha * ha
    revenue = prod * price
    risk = min(PRICE_RISK[crop] + extra_price_risk, 0.8)
    bad_revenue = yield_q_ha_low * ha * price * (1 - risk)
    good_revenue = yield_q_ha_high * ha * price
    total = costs["total_cost_rs"]
    return {
        "production": {"total_quintal": round(prod, 2), "per_acre_quintal": round(yield_q_ha * HA_PER_ACRE, 2),
                       "range_total_quintal": [round(yield_q_ha_low * ha, 2), round(yield_q_ha_high * ha, 2)]},
        "revenue_estimation": {"price_per_quintal_rs": price, "price_source": price_src, "price_note": price_note,
                               "msp_rs": c["price"], "price_reference": c["price_src"],
                               "gross_revenue_rs": round(revenue), "revenue_per_acre_rs": round(revenue / land_acres),
                               "note": "By-products (straw, stalks) not counted."},
        "profit_estimation": {"net_profit_rs": round(revenue - total),
                              "profit_per_acre_rs": round((revenue - total) / land_acres),
                              "profit_per_ha_rs": round((revenue - total) / ha),
                              "roi_pct": round((revenue - total) / total * 100, 1) if total else None,
                              "bad_year_profit_rs": round(bad_revenue - total),
                              "good_year_profit_rs": round(good_revenue - total),
                              "bad_year_definition": f"P10 yield and a {round(risk*100)}% price fall",
                              "break_even_yield_q_per_acre": round(total / price / land_acres, 2) if price else None,
                              "break_even_price_per_quintal_rs": round(total / prod) if prod else None},
        "_revenue": revenue, "_bad_revenue": bad_revenue,
    }

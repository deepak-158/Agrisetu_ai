"""
Profit-sharing & responsibility engine.

* Scenario templates (40/60, 50/50, 60/40, 67/33, 75/25 farmer/owner) say, for every cost head, what
  FRACTION the OWNER pays. They follow common Indian share-cropping (bataidari) customs, but they are
  CONFIGURABLE agreement templates - not legal or universal rules. A custom allocation can be passed.

* Two settlement modes are calculated for every scenario:
  1. produce_share  (traditional bataidari) : the gross produce/revenue is split by the ratio;
                                             each side bears the expenses it paid.
  2. profit_share   (cost-adjusted settlement): revenue first reimburses every expense to whoever
                                             paid it; only the NET profit is split by the ratio.
  Expenses are never hidden inside a percentage - every head shows who paid how much.
"""
from .economics import COST_HEADS

HEAD_LABEL = {"seeds": "Seeds", "fertilizer": "Fertilizer", "pesticide": "Pesticides",
              "labour": "Labour", "irrigation": "Irrigation running cost (diesel/electricity/water)",
              "machinery": "Machinery (tractor, sowing, harvesting)", "other": "Other (transport, storage, misc.)"}

TEMPLATES = {
    40: {"name": "Owner-financed - farmer gives labour only",
         "owner_pays": {"seeds": 1, "fertilizer": 1, "pesticide": 1, "labour": 0, "irrigation": 1, "machinery": 1, "other": 1}},
    50: {"name": "Adhiya (half-half)",
         "owner_pays": {"seeds": .5, "fertilizer": .5, "pesticide": .5, "labour": 0, "irrigation": 1, "machinery": 0, "other": .5}},
    60: {"name": "60:40 - owner gives water and half the fertilizer",
         "owner_pays": {"seeds": 0, "fertilizer": .5, "pesticide": 0, "labour": 0, "irrigation": 1, "machinery": 0, "other": 0}},
    67: {"name": "Tihai (2/3 farmer) - owner gives land and water",
         "owner_pays": {"seeds": 0, "fertilizer": 0, "pesticide": 0, "labour": 0, "irrigation": 1, "machinery": 0, "other": 0}},
    75: {"name": "75:25 - owner gives land only, farmer invests everything",
         "owner_pays": {h: 0 for h in COST_HEADS}},
}

# Typical annual cash lease rent per acre (Rs) - ASSUMPTION, user/owner can override
# Typical annual cash lease rent per acre (Rs). ASSUMPTION inside the published ranges (rain-fed Rs 5,000-20,000;
# fertile irrigated land Rs 30,000-80,000 in high-rent regions - Swasya 2025). Always better: the listing's own rent.
LAND_RENT_PER_ACRE_YEAR = {"none": 7000, "limited": 10000, "canal": 15000, "borewell": 16000, "drip": 18000}
# State figures where a published number exists (irrigated land)
STATE_RENT_PER_ACRE_YEAR = {
    "Punjab": (55000, "Tribune, Jul 2023: Rs 45,000-65,000 per acre, highest in Malwa"),
}
RENT_SOURCE_GENERIC = "Swasya 2025: rain-fed Rs 5,000-20,000, fertile irrigated Rs 30,000-80,000 per acre per year"

DISCLAIMER = ("Sharing ratios and responsibility splits are configurable agreement templates based on common "
              "practice. They are not legal requirements; the final arrangement is subject to agreement between "
              "the parties and the applicable state tenancy / land-leasing law.")


def default_rent(irrigation, state=None):
    """(Rs per acre per year, source type, source text)"""
    if state in STATE_RENT_PER_ACRE_YEAR and irrigation != "none":
        v, src = STATE_RENT_PER_ACRE_YEAR[state]
        return v, "EXTERNAL_DATA", src
    return LAND_RENT_PER_ACRE_YEAR.get(irrigation, 10000), "ASSUMPTION", RENT_SOURCE_GENERIC


def land_value(irrigation, acres, duration_days, rent_override=None, state=None):
    frac = 1.0 if duration_days > 240 else 0.5
    if rent_override:
        return rent_override * frac * acres, "USER_INPUT"
    annual, src_type, _ = default_rent(irrigation, state)
    return annual * frac * acres, src_type


def _responsibilities(owner_pays):
    owner, farmer = ["Land"], []
    for h in COST_HEADS:
        f = owner_pays.get(h, 0)
        if f >= 1:
            owner.append(HEAD_LABEL[h])
        elif f <= 0:
            farmer.append(HEAD_LABEL[h])
        else:
            owner.append(f"{HEAD_LABEL[h]} ({round(f*100)}%)")
            farmer.append(f"{HEAD_LABEL[h]} ({round((1-f)*100)}%)")
    return {"owner": owner, "farmer": farmer}


def scenario(farmer_pct, revenue, costs, land_val, owner_pays=None, name=None, bad_revenue=None):
    owner_pays = owner_pays or TEMPLATES[farmer_pct]["owner_pays"]
    s = farmer_pct / 100
    alloc = {h: {"owner_rs": round(costs[h] * owner_pays.get(h, 0)),
                 "farmer_rs": round(costs[h] * (1 - owner_pays.get(h, 0)))} for h in COST_HEADS}
    owner_exp = sum(a["owner_rs"] for a in alloc.values())
    farmer_exp = sum(a["farmer_rs"] for a in alloc.values())
    total_exp = owner_exp + farmer_exp

    def produce(rev):
        o_inc, f_inc = (1 - s) * rev, s * rev
        return {"owner_gross_income_rs": round(o_inc), "farmer_gross_income_rs": round(f_inc),
                "owner_net_rs": round(o_inc - owner_exp), "farmer_net_rs": round(f_inc - farmer_exp),
                "owner_net_after_land_value_rs": round(o_inc - owner_exp - land_val),
                "farmer_take_home_if_own_labour_rs": round(f_inc - farmer_exp + alloc["labour"]["farmer_rs"])}

    def profit(rev):
        net = rev - total_exp
        return {"net_distributable_profit_rs": round(net),
                "owner_reimbursed_rs": owner_exp, "farmer_reimbursed_rs": farmer_exp,
                "owner_profit_share_rs": round((1 - s) * net), "farmer_profit_share_rs": round(s * net),
                "owner_final_settlement_rs": round(owner_exp + (1 - s) * net),
                "farmer_final_settlement_rs": round(farmer_exp + s * net),
                "owner_net_after_land_value_rs": round((1 - s) * net - land_val)}

    ps = produce(revenue)
    owner_contrib = owner_exp + land_val
    out = {
        "farmer_share_pct": farmer_pct, "owner_share_pct": 100 - farmer_pct,
        "template": name or TEMPLATES.get(farmer_pct, {}).get("name", "Custom"),
        "responsibility_allocation": _responsibilities(owner_pays),
        "cost_allocation": alloc,
        "owner_expenses_rs": owner_exp, "farmer_expenses_rs": farmer_exp,
        "produce_share_mode": ps,
        "profit_share_mode": profit(revenue),
        "return_on_contribution_pct": {
            "owner": round((ps["owner_gross_income_rs"] - owner_contrib) / owner_contrib * 100, 1) if owner_contrib else None,
            "farmer": round(ps["farmer_net_rs"] / farmer_exp * 100, 1) if farmer_exp else None},
    }
    if bad_revenue is not None:
        b, bp = produce(bad_revenue), profit(bad_revenue)
        out["bad_year"] = {"produce_share_mode": {"owner_net_rs": b["owner_net_rs"], "farmer_net_rs": b["farmer_net_rs"]},
                           "profit_share_mode": {"owner_profit_share_rs": bp["owner_profit_share_rs"],
                                                 "farmer_profit_share_rs": bp["farmer_profit_share_rs"]}}
    return out


def sharing_analysis(revenue, costs, land_val, requested_pct=None, custom_owner_pays=None, bad_revenue=None):
    scenarios = [scenario(p, revenue, costs, land_val, bad_revenue=bad_revenue) for p in TEMPLATES]
    viable = [x for x in scenarios if x["produce_share_mode"]["owner_net_rs"] > 0
              and x["produce_share_mode"]["farmer_net_rs"] > 0] or scenarios
    fair = min(viable, key=lambda x: abs((x["return_on_contribution_pct"]["owner"] or 0)
                                         - (x["return_on_contribution_pct"]["farmer"] or 0)))
    result = {"scenarios": scenarios,
              "recommended_farmer_share_pct": fair["farmer_share_pct"],
              "recommendation_reason": ("In this split both sides earn the most similar return on what they put in "
                                        "(land counted at local lease-rent value, farmer's labour at wage value)."),
              "land_value_this_season_rs": round(land_val),
              "disclaimer": DISCLAIMER}
    net = revenue - sum(costs[h] for h in COST_HEADS)
    result["viable"] = net > 0
    if net <= 0:
        result["recommendation_reason"] = (
            "Expected result is a LOSS, so no split can give both sides a profit - the scenarios only show how the "
            "loss would fall. Options: a different crop, a better selling price, lower costs, or a fixed cash rent "
            "agreed in advance.")
    if net > 0:
        result["profit_share_owner_breakeven_pct"] = round(min(land_val / net, 1) * 100, 1)
        result["profit_share_note"] = ("In profit-share mode, the owner needs at least this % of net profit to earn "
                                       "as much as simply leasing the land out.")
    if custom_owner_pays is not None:
        pct = requested_pct or fair["farmer_share_pct"]
        result["selected"] = scenario(pct, revenue, costs, land_val, owner_pays=custom_owner_pays,
                                      name="Custom agreement", bad_revenue=bad_revenue)
    else:
        pct = requested_pct if requested_pct in TEMPLATES else fair["farmer_share_pct"]
        if requested_pct and requested_pct not in TEMPLATES:
            # any ratio is allowed; responsibilities default to the nearest template
            nearest = min(TEMPLATES, key=lambda t: abs(t - requested_pct))
            result["selected"] = scenario(requested_pct, revenue, costs, land_val,
                                          owner_pays=TEMPLATES[nearest]["owner_pays"],
                                          name=f"{requested_pct}:{100-requested_pct} (responsibilities of the "
                                               f"{nearest}% template)", bad_revenue=bad_revenue)
        else:
            result["selected"] = next(x for x in scenarios if x["farmer_share_pct"] == pct)
    return result

"""
Test the AI engine from the terminal.

  python demo.py                                   # 3 sample farms
  python demo.py --state "Madhya Pradesh" --district Sehore --season rabi --acres 5 \
                 --soil black --irrigation borewell --temp 19 --rain 40 --ph 7.6 --share 75
  python demo.py ... --json                        # full JSON output
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from agrisetu_ml.farm_plan import FarmPlanError, farm_plan  # noqa: E402

SAMPLES = [
    dict(state="Madhya Pradesh", district="Sehore", season="kharif", land_size_acres=5, soil_type="black",
         irrigation="none", temperature=27.5, humidity=78, rainfall_mm=950, ph=7.6, nitrogen=240, phosphorus=14,
         potassium=320, organic_carbon=0.45),
    dict(state="Punjab", district="Ludhiana", season="rabi", land_size_acres=10, soil_type="alluvial", irrigation="canal",
         temperature=17, humidity=60, rainfall_mm=60, ph=7.8, farmer_share=75),
    dict(state="Maharashtra", district="Latur", season="kharif", land_size_acres=4, soil_type="black",
         irrigation="none", temperature=27, humidity=75, rainfall_mm=700, ph=7.9),
]


def rs(v):
    return f"Rs {v:,.0f}" if v is not None else "-"


def show(p):
    cr, y, pe = p["crop_recommendation"], p["yield_prediction"], p["profit_estimation"]
    sel, sh = p["profit_sharing"]["selected"], p["profit_sharing"]
    line = "=" * 88
    print(line)
    print(f" RECOMMENDED CROP: {cr['recommended_crop'].upper()} ({cr['hindi_name']})   confidence {cr['confidence']}"
          f"   suitability {cr['suitability_score']}/100   grown on {cr['grown_locally_area_share_pct']}% of local area")
    print(line)
    print(f" Yield       : {y['expected_yield_q_per_acre']} q/acre -> {y['total_production_quintal']} q total "
          f"(range {y['range_total_quintal'][0]}-{y['range_total_quintal'][1]})")
    print(f" Why         : {p['explainability']['yield_reasoning']}")
    print(f" Revenue     : {rs(p['revenue_estimation']['gross_revenue_rs'])} @ {rs(p['revenue_estimation']['price_per_quintal_rs'])}/q "
          f"[{p['revenue_estimation']['price_source']}]")
    print(f" Cost        : {rs(p['cost_estimation']['total_cost_rs'])}  {p['cost_estimation']['cost_breakdown_rs']}")
    print(f" NET PROFIT  : {rs(pe['net_profit_rs'])}  ({rs(pe['profit_per_acre_rs'])}/acre, ROI {pe['roi_pct']}%)  "
          f"bad year {rs(pe['bad_year_profit_rs'])}")
    print(f" Break-even : price {rs(pe['break_even_price_per_quintal_rs'])}/q  or  yield {pe['break_even_yield_q_per_acre']} q/acre")
    if cr.get("chosen_by_user"):
        print(" (crop chosen by you - confidence = chance it beats the best other local crop)")
    print(" Fertilizer  :", ", ".join(f"{f['fertilizer']} {f['quantity_kg']} kg ({f['bags']} bags)"
                                    for f in p["fertilizer_recommendation"]["fertilizer_recommendations"]))
    for s in p["fertilizer_recommendation"]["schedule"]:
        print("               -", s)
    print(f"\n SPLIT {sel['farmer_share_pct']}:{sel['owner_share_pct']} (farmer:owner) - {sel['template']}" +
          (f"   [AI-recommended: {sh['recommended_farmer_share_pct']}% farmer]" if sh.get("viable", True)
           else "   [loss expected - no split is profitable for both]"))
    print("   Owner provides :", ", ".join(sel["responsibility_allocation"]["owner"]))
    print("   Farmer provides:", ", ".join(sel["responsibility_allocation"]["farmer"]))
    ps, pf = sel["produce_share_mode"], sel["profit_share_mode"]
    print(f"   Produce-share : owner pays {rs(sel['owner_expenses_rs'])}, nets {rs(ps['owner_net_rs'])} | "
          f"farmer pays {rs(sel['farmer_expenses_rs'])}, nets {rs(ps['farmer_net_rs'])}")
    print(f"   Profit-share  : net profit {rs(pf['net_distributable_profit_rs'])} -> owner settlement "
          f"{rs(pf['owner_final_settlement_rs'])}, farmer settlement {rs(pf['farmer_final_settlement_rs'])}")
    print("\n   All scenarios (produce-share net):  " + " | ".join(
        f"{s['farmer_share_pct']}:{s['owner_share_pct']} O {rs(s['produce_share_mode']['owner_net_rs'])} "
        f"F {rs(s['produce_share_mode']['farmer_net_rs'])}" for s in sh["scenarios"]))
    print("\n Alternatives:", ", ".join(f"{a['crop']} {a['expected_yield_q_per_acre']} q/acre ({rs(a['net_profit_rs'])})"
                                       for a in cr["alternatives"]))
    for o in cr.get("opportunities", []):
        print(f" Opportunity: {o['crop']} ({rs(o['net_profit_rs'])}, {o['local_area_share_pct']}% of local area) - {o['note']}")
    for w in p["warnings"]:
        print(" ! ", w)
    print()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state"), ap.add_argument("--district"), ap.add_argument("--season")
    ap.add_argument("--acres", type=float), ap.add_argument("--soil"), ap.add_argument("--irrigation", default="none")
    ap.add_argument("--temp", type=float), ap.add_argument("--humidity", type=float), ap.add_argument("--rain", type=float)
    ap.add_argument("--ph", type=float), ap.add_argument("--n", type=float), ap.add_argument("--p", type=float)
    ap.add_argument("--k", type=float), ap.add_argument("--oc", type=float), ap.add_argument("--crop")
    ap.add_argument("--price", type=float), ap.add_argument("--share", type=float), ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.state:
        cases = [dict(state=a.state, district=a.district, season=a.season, land_size_acres=a.acres, soil_type=a.soil,
                      irrigation=a.irrigation, temperature=a.temp, humidity=a.humidity, rainfall_mm=a.rain, ph=a.ph,
                      nitrogen=a.n, phosphorus=a.p, potassium=a.k, organic_carbon=a.oc, crop=a.crop,
                      market_price=a.price, farmer_share=a.share)]
    else:
        cases = SAMPLES
    for c in cases:
        try:
            p = farm_plan(c)
        except FarmPlanError as e:
            sys.exit(f"Input error: {e}")
        print(json.dumps(p, indent=2, default=str)) if a.json else show(p)


if __name__ == "__main__":
    main()

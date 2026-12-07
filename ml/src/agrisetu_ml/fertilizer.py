"""
Fertiliser recommendation - transparent agronomic rules (not ML, on purpose).

Method (standard Indian practice, Soil Health Card based):
 1. Start from the crop's general ICAR recommended dose (N, P2O5, K2O kg/ha, medium fertility soil).
 2. Adjust by soil-test class: low +25 %, medium 0, high -25 % (per nutrient).
 3. Supply P2O5 from DAP (also gives N), remaining N from Urea, K2O from MOP.
 4. Split N: basal + top dressings; legumes get everything at sowing (+ Rhizobium).
If no soil test is given, the medium class (full recommended dose) is assumed and a warning is raised.
"""
import math

from .reference import CROPS, FERTILISER, FERTILISER_SRC, HA_PER_ACRE, NPK_SRC, SOIL_TEST_CLASSES

ADJUST = {"low": 1.25, "medium": 1.0, "high": 0.75}
LEGUMES = {"arhar", "moong", "urad", "gram", "masoor", "soybean", "groundnut"}


def fertility_class(value, nutrient):
    if value is None:
        return "medium"
    lo, hi = SOIL_TEST_CLASSES[nutrient]
    return "low" if value < lo else ("high" if value > hi else "medium")


def fertiliser_plan(crop, land_acres, soil_n=None, soil_p=None, soil_k=None, ph=None, organic_carbon=None):
    n_ha, p_ha, k_ha = CROPS[crop]["npk"]
    cls = {"N": fertility_class(soil_n, "N"), "P": fertility_class(soil_p, "P"), "K": fertility_class(soil_k, "K")}
    need_ha = {"N": n_ha * ADJUST[cls["N"]], "P2O5": p_ha * ADJUST[cls["P"]], "K2O": k_ha * ADJUST[cls["K"]]}

    dap = need_ha["P2O5"] / FERTILISER["dap"]["P"]
    urea = max(0.0, need_ha["N"] - dap * FERTILISER["dap"]["N"]) / FERTILISER["urea"]["N"]
    mop = need_ha["K2O"] / FERTILISER["mop"]["K"]
    per_ha = {"urea": urea, "dap": dap, "mop": mop}

    ha = land_acres * HA_PER_ACRE
    products, total = [], 0.0
    for name, kg_ha in per_ha.items():
        kg = kg_ha * ha
        cost = kg * FERTILISER[name]["price_per_kg"]
        total += cost
        products.append({"fertilizer": name.upper(), "kg_per_acre": round(kg_ha * HA_PER_ACRE, 1),
                         "quantity_kg": round(kg, 1), "unit": "kg",
                         "bags": math.ceil(kg / FERTILISER[name]["bag_kg"]) if kg > 0 else 0,
                         "bag_size_kg": FERTILISER[name]["bag_kg"], "cost_rs": round(cost)})

    if crop in LEGUMES:
        schedule = ["All DAP, MOP and Urea at sowing (basal). Treat seed with Rhizobium + PSB culture."]
    elif crop == "sugarcane":
        schedule = ["All DAP + MOP at planting with 1/3 Urea.", "1/3 Urea at ~60 days.", "1/3 Urea at ~90-120 days."]
    else:
        schedule = ["At sowing (basal): all DAP + all MOP + 1/3 of Urea.",
                    "Top dressing 1: 1/3 Urea at ~25-30 days (tillering / knee-high).",
                    "Top dressing 2: last 1/3 Urea at ~45-60 days (before flowering)."]
    advice, warnings = [], []
    if soil_n is None or soil_p is None or soil_k is None:
        warnings.append("No complete soil test given - full general dose assumed. Get a Soil Health Card test.")
    if organic_carbon is not None and organic_carbon < 0.5:
        advice.append("Organic carbon is low: add 4-5 t/acre FYM or compost before sowing.")
    if ph is not None and ph < 5.5:
        advice.append("Acidic soil: apply agricultural lime (dose as per soil test) 2-3 weeks before sowing.")
    elif ph is not None and ph > 8.2:
        advice.append("Alkaline soil: apply gypsum as per soil test; prefer ammonium-based N.")
    if crop in ("soybean", "mustard", "groundnut", "sesamum", "sunflower"):
        advice.append("Oilseed: add ~20 kg/ha sulphur (e.g. SSP or bentonite-S).")
    if crop in ("rice", "wheat", "maize"):
        advice.append("Apply zinc sulphate ~25 kg/ha if the soil test shows zinc deficiency.")

    return {"crop": crop,
            "nitrogen_requirement_kg_per_ha": round(need_ha["N"], 1),
            "phosphorus_requirement_kg_per_ha": round(need_ha["P2O5"], 1),
            "potassium_requirement_kg_per_ha": round(need_ha["K2O"], 1),
            "soil_fertility_class": cls,
            "fertilizer_recommendations": products,
            "total_cost_rs": round(total), "cost_per_acre_rs": round(total / land_acres),
            "schedule": schedule, "additional_advice": advice, "warnings": warnings,
            "sources": [NPK_SRC, "Soil Health Card fertility classes (low/medium/high)", FERTILISER_SRC]}

"""
Crop master reference: names across datasets, units, prices, costs, agronomy.

Every number carries a source tag so the app can show where it came from:
  EXTERNAL_DATA -> official published figure (source string given)
  ASSUMPTION    -> typical value used when no official figure exists; user can override
"""

PIB_KHARIF = "PIB press release, CCEA, 13 May 2026 - MSP for Kharif crops, marketing season 2026-27 (cost = A2+FL projected by CACP)"
PIB_RABI = ("PIB press release, CCEA, 1 Oct 2025 - MSP for Rabi crops, marketing season 2026-27 "
            "(cost derived as MSP / (1 + official margin over A2+FL))")
PIB_FRP = "PIB press release, 2026 - FRP of sugarcane Rs 365/q for sugar season 2026-27 at 10.25% recovery; A2+FL cost Rs 182/q"
AGRONOMY_SRC = ("Approximate optimum ranges compiled from ICAR / State Agricultural University package-of-practices "
                "and FAO ECOCROP; general all-India values, not location-specific")
NPK_SRC = "General ICAR recommended dose (kg/ha, N-P2O5-K2O) for medium-fertility soil; varies by state"

# ---------------------------------------------------------------------------------------------
# key: our internal crop id
#   data_name   : name in data.gov.in district/state production data
#   clf_label   : label in Kaggle crop-recommendation dataset (None if absent)
#   seasons     : user seasons in which the crop is grown
#   data_seasons: season labels used in the government data for those seasons
#   q_per_unit  : quintals of MARKETED produce per unit of 'production' in the data
#                 (data is tonnes -> 10 q; cotton is bales of 170 kg LINT -> kapas q = 170/0.34/100 = 5;
#                  rice is recorded as MILLED rice -> paddy q = 10 / 0.67 since MSP is paid on paddy)
#   price       : Rs/quintal (MSP/FRP 2026-27), price_src
#   cost_q      : A2+FL cost Rs/quintal (official) ... cost_ha_assumed used when not official
#   temp, water, ph, soils : agronomic suitability ranges
#   npk         : recommended N, P2O5, K2O kg/ha
# ---------------------------------------------------------------------------------------------
K, R, Z = "kharif", "rabi", "zaid"

CROPS = {
    "rice":      dict(hindi="Dhaan", data_name="Rice", clf_label="rice", seasons=[K], q_per_unit=round(10 / 0.67, 3),
                      price=2441, cost_q=1627, price_src=PIB_KHARIF, duration=120,
                      temp=(22, 32), water=(1200, 2000), ph=(5.0, 8.0), soils=["alluvial", "clay", "loamy", "black"],
                      npk=(120, 60, 40)),
    "wheat":     dict(hindi="Gehun", data_name="Wheat", clf_label=None, seasons=[R], q_per_unit=10,
                      price=2585, cost_q=round(2585 / 2.09), price_src=PIB_RABI, duration=130,
                      temp=(12, 25), water=(350, 550), ph=(6.0, 7.8), soils=["alluvial", "loamy", "black", "clay"],
                      npk=(120, 60, 40)),
    "maize":     dict(hindi="Makka", data_name="Maize", clf_label="maize", seasons=[K, R], q_per_unit=10,
                      price=2410, cost_q=1544, price_src=PIB_KHARIF, duration=110,
                      temp=(20, 32), water=(500, 1000), ph=(5.5, 7.5), soils=["alluvial", "loamy", "red", "black"],
                      npk=(120, 60, 40)),
    "jowar":     dict(hindi="Jowar", data_name="Jowar", clf_label=None, seasons=[K, R], q_per_unit=10,
                      price=4023, cost_q=2682, price_src=PIB_KHARIF, duration=110,
                      temp=(25, 32), water=(400, 700), ph=(6.0, 8.0), soils=["black", "alluvial", "red", "loamy"],
                      npk=(80, 40, 40)),
    "bajra":     dict(hindi="Bajra", data_name="Bajra", clf_label=None, seasons=[K, Z], q_per_unit=10,
                      price=2900, cost_q=1858, price_src=PIB_KHARIF, duration=90,
                      temp=(25, 35), water=(350, 650), ph=(6.5, 8.2), soils=["sandy", "loamy", "alluvial", "red"],
                      npk=(60, 30, 30)),
    "ragi":      dict(hindi="Ragi/Mandua", data_name="Ragi", clf_label=None, seasons=[K], q_per_unit=10,
                      price=5205, cost_q=3470, price_src=PIB_KHARIF, duration=110,
                      temp=(20, 30), water=(450, 750), ph=(5.0, 7.5), soils=["red", "laterite", "loamy"],
                      npk=(60, 30, 30)),
    "barley":    dict(hindi="Jau", data_name="Barley", clf_label=None, seasons=[R], q_per_unit=10,
                      price=2150, cost_q=round(2150 / 1.58), price_src=PIB_RABI, duration=120,
                      temp=(12, 22), water=(250, 450), ph=(6.5, 8.5), soils=["loamy", "alluvial", "sandy"],
                      npk=(60, 30, 20)),
    "arhar":     dict(hindi="Arhar/Tur", data_name="Arhar/Tur", clf_label="pigeonpeas", seasons=[K], q_per_unit=10,
                      price=8450, cost_q=5496, price_src=PIB_KHARIF, duration=160,
                      temp=(20, 32), water=(600, 1200), ph=(6.0, 7.5), soils=["black", "red", "loamy", "alluvial"],
                      npk=(20, 50, 20)),
    "moong":     dict(hindi="Moong", data_name="Moong(Green Gram)", clf_label="mungbean", seasons=[K, Z], q_per_unit=10,
                      price=8780, cost_q=5438, price_src=PIB_KHARIF, duration=70,
                      temp=(25, 35), water=(350, 650), ph=(6.2, 7.5), soils=["loamy", "sandy", "alluvial", "red"],
                      npk=(20, 40, 20)),
    "urad":      dict(hindi="Urad", data_name="Urad", clf_label="blackgram", seasons=[K, Z], q_per_unit=10,
                      price=8200, cost_q=5418, price_src=PIB_KHARIF, duration=80,
                      temp=(25, 35), water=(400, 750), ph=(6.0, 7.5), soils=["loamy", "black", "alluvial", "clay"],
                      npk=(20, 40, 20)),
    "gram":      dict(hindi="Chana", data_name="Gram", clf_label="chickpea", seasons=[R], q_per_unit=10,
                      price=5875, cost_q=round(5875 / 1.59), price_src=PIB_RABI, duration=110,
                      temp=(15, 27), water=(250, 450), ph=(6.0, 8.0), soils=["black", "loamy", "alluvial", "sandy"],
                      npk=(20, 40, 20)),
    "masoor":    dict(hindi="Masoor", data_name="Masoor", clf_label="lentil", seasons=[R], q_per_unit=10,
                      price=7000, cost_q=round(7000 / 1.89), price_src=PIB_RABI, duration=120,
                      temp=(12, 25), water=(250, 400), ph=(6.0, 8.0), soils=["loamy", "alluvial", "clay"],
                      npk=(20, 40, 20)),
    "soybean":   dict(hindi="Soyabean", data_name="Soyabean", clf_label=None, seasons=[K], q_per_unit=10,
                      price=5708, cost_q=3805, price_src=PIB_KHARIF, duration=100,
                      temp=(20, 30), water=(450, 1000), ph=(6.0, 7.5), soils=["black", "loamy", "alluvial"],
                      npk=(20, 60, 40)),
    "groundnut": dict(hindi="Moongfali", data_name="Groundnut", clf_label=None, seasons=[K, Z], q_per_unit=10,
                      price=7517, cost_q=5011, price_src=PIB_KHARIF, duration=110,
                      temp=(22, 32), water=(500, 900), ph=(6.0, 7.5), soils=["sandy", "red", "loamy", "laterite"],
                      npk=(20, 40, 40)),
    "mustard":   dict(hindi="Sarson", data_name="Rapeseed &Mustard", clf_label=None, seasons=[R], q_per_unit=10,
                      price=6200, cost_q=round(6200 / 1.93), price_src=PIB_RABI, duration=120,
                      temp=(10, 25), water=(250, 450), ph=(6.0, 8.2), soils=["alluvial", "loamy", "sandy"],
                      npk=(80, 40, 40)),
    "sesamum":   dict(hindi="Til", data_name="Sesamum", clf_label=None, seasons=[K, Z], q_per_unit=10,
                      price=10346, cost_q=6897, price_src=PIB_KHARIF, duration=90,
                      temp=(25, 35), water=(300, 600), ph=(5.5, 8.0), soils=["sandy", "loamy", "red", "black"],
                      npk=(40, 20, 20)),
    "sunflower": dict(hindi="Surajmukhi", data_name="Sunflower", clf_label=None, seasons=[K, R], q_per_unit=10,
                      price=8343, cost_q=5562, price_src=PIB_KHARIF, duration=95,
                      temp=(20, 30), water=(400, 600), ph=(6.0, 8.0), soils=["black", "loamy", "alluvial", "red"],
                      npk=(60, 60, 40)),
    "cotton":    dict(hindi="Kapas", data_name="Cotton(lint)", clf_label="cotton", seasons=[K], q_per_unit=5,
                      price=8267, cost_q=5511, price_src=PIB_KHARIF, duration=170,
                      temp=(21, 34), water=(700, 1300), ph=(6.0, 8.0), soils=["black", "alluvial", "red"],
                      npk=(100, 50, 50)),
    "sugarcane": dict(hindi="Ganna", data_name="Sugarcane", clf_label=None, seasons=[K, Z], q_per_unit=10,
                      price=365, cost_q=182, price_src=PIB_FRP, duration=330,
                      temp=(20, 35), water=(1500, 2500), ph=(6.0, 8.0), soils=["alluvial", "black", "loamy"],
                      npk=(250, 100, 120)),
    "potato":    dict(hindi="Aloo", data_name="Potato", clf_label=None, seasons=[R], q_per_unit=10,
                      price=1100, cost_q=None, cost_ha_assumed=145000, duration=100,
                      price_src="ASSUMPTION: typical mandi price, no MSP exists - enter your local price",
                      temp=(14, 24), water=(450, 700), ph=(5.0, 6.8), soils=["loamy", "sandy", "alluvial"],
                      npk=(150, 80, 100)),
    "onion":     dict(hindi="Pyaaz", data_name="Onion", clf_label=None, seasons=[R, K], q_per_unit=10,
                      price=1400, cost_q=None, cost_ha_assumed=120000, duration=130,
                      price_src="ASSUMPTION: typical mandi price, no MSP exists - enter your local price",
                      temp=(13, 28), water=(350, 600), ph=(6.0, 7.5), soils=["loamy", "alluvial", "red", "black"],
                      npk=(100, 50, 80)),
}

# How far the realised selling price can fall below the reference price in a bad year (ASSUMPTION).
# Paddy/wheat/sugarcane have large-scale procurement; pulses/oilseeds partial; coarse cereals very little,
# so their mandi price is often below MSP; vegetables have no support at all.
PRICE_RISK = {
    "rice": 0.05, "wheat": 0.05, "sugarcane": 0.03, "cotton": 0.10,
    "maize": 0.20, "jowar": 0.25, "bajra": 0.25, "ragi": 0.20, "barley": 0.15,
    "arhar": 0.15, "moong": 0.15, "urad": 0.15, "gram": 0.15, "masoor": 0.15,
    "soybean": 0.15, "groundnut": 0.15, "mustard": 0.15, "sesamum": 0.15, "sunflower": 0.15,
    "potato": 0.40, "onion": 0.45,
}

# Realised mandi price as a fraction of the 2026-27 MSP when the user gives no price. EVERY MSP crop has a sourced
# decision: either a discount here, or an entry in PRICE_AT_MSP below saying why the MSP is realistic
# (tests/test_reference_audit.py enforces this). Evidence checked Sep 2026, ratio = mandi price / MSP of the same
# season. Kharif crops: live Agmarknet-fed rates, late Sep 2026 (pre-harvest; harvest-time prices are usually
# lower, so these are not pessimistic). Rabi crops: harvest-time evidence. User-entered prices always win.
# "Agmarknet via farmer.in" = median of the day's live mandi modal rates as aggregated on farmer.in/mandi-bhav.
PRICE_REALISATION = {
    "jowar": (0.92, "Rs 3,705 = median of 26 live mandi rates vs MSP Rs 4,023, 25 Sep 2026 (Agmarknet via "
                    "farmer.in); Maharashtra, the largest producer, averaged Rs 3,195 (0.79) (kisandeals)"),
    "soybean": (0.82, "Indore APMC average Rs 4,700 vs MSP Rs 5,708, 24 Sep 2026 (Agmarknet via CommodityOnline); "
                      "Sep 2025 MP mandi was Rs 4,080 vs MSP Rs 5,328 (0.77, Global Agriculture)"),
    "maize": (0.80, "Rs 1,940 = median of 69 live mandi rates vs MSP Rs 2,410, 25 Sep 2026 (Agmarknet via "
                    "farmer.in); Apr 2026: Rs 1,689 vs Rs 2,400 (Crop Weather Watch Group via Down To Earth)"),
    "bajra": (0.72, "Rs 2,100 = median of 32 live mandi rates vs MSP Rs 2,900, 25 Sep 2026 (Agmarknet via "
                    "farmer.in); Apr 2026: Rs 2,161 vs Rs 2,775 (Crop Weather Watch Group via Down To Earth)"),
    "ragi": (0.63, "Rs 3,092 vs MSP Rs 4,886, Apr 2026 (Ministry of Agriculture Crop Weather Watch Group via "
                   "Down To Earth); only 2 live mandi rates in Sep 2026"),
    "arhar": (0.85, "Rs 7,168 = median of 40 live mandi rates vs MSP Rs 8,450, 25 Sep 2026 (Agmarknet via "
                    "farmer.in)"),
    "urad": (0.87, "Rs 7,100 = median of 33 live mandi rates vs MSP Rs 8,200, 13 Sep 2026 (Agmarknet via "
                   "farmer.in)"),
    "moong": (0.85, "Rs 7,435 average modal price vs MSP Rs 8,780, 13 Sep 2026 (Agmarknet via farmer.in)"),
    "groundnut": (0.95, "Rs 7,112 = median of 35 live mandi rates vs MSP Rs 7,517, 25 Sep 2026 (Agmarknet via "
                        "farmer.in)"),
    "sunflower": (0.87, "Rs 7,264 average modal price vs MSP Rs 8,343, 25 Sep 2026 (Agmarknet via farmer.in)"),
    "gram": (0.85, "Rs 5,000 vs MSP Rs 5,875 at the Apr 2026 rabi harvest (Crop Weather Watch Group via Down To "
                   "Earth)"),
    "masoor": (0.87, "Rs 6,100 UP average (24 Feb 2026) and Rs 6,120 Damoh MP (4 Feb 2026) vs MSP Rs 7,000 "
                     "(Agmarknet via CommodityOnline)"),
}

# MSP crops kept at the full MSP/FRP, with the reason (evidence that farmers realise it).
PRICE_AT_MSP = {
    "rice": "Open-ended procurement of paddy at MSP by FCI/state agencies; foodgrain procurement 1,175 lakh t "
            "from 1.84 crore farmers in 2024-25 (PIB MSP backgrounder, 10 Oct 2025). Where procurement is weak, "
            "enter your local price.",
    "wheat": "Open-ended procurement at MSP: FCI bought 266 lakh t from 22 lakh farmers in RMS 2024-25 (PIB, "
             "10 Oct 2025). Where procurement is weak, the open "
             "market paid Rs 2,000-2,100 vs Rs 2,585 at the Apr 2026 harvest (Down To Earth) - enter your price.",
    "cotton": "Rs 8,785 average modal price vs MSP Rs 8,267, 25 Sep 2026 (Agmarknet via farmer.in); CCI buys at "
              "MSP when prices fall below it.",
    "mustard": "Rs 7,000 = median of 56 live mandi rates vs MSP Rs 6,200, 25 Sep 2026 (Agmarknet via farmer.in); "
               "the only rabi crop at/above MSP at the Apr 2026 harvest (Down To Earth).",
    "sesamum": "Rs 11,954 all-India average vs MSP Rs 10,346, 25 Sep 2026 (Agmarknet via kisandeals).",
    "barley": "Rs 2,235 = median of 13 live mandi rates vs MSP Rs 2,150, 25 Sep 2026 (Agmarknet via farmer.in).",
    "sugarcane": "FRP is legally binding on sugar mills (Sugarcane Control Order, 1966).",
}

# user season -> government data season labels
DATA_SEASONS = {K: ["Kharif", "Autumn"], R: ["Rabi", "Winter"], Z: ["Summer"]}
WHOLE_YEAR_CROPS = {"sugarcane"}      # recorded as 'Whole Year' in the data

SEASONS = [K, R, Z]
SOIL_TYPES = ["alluvial", "black", "red", "laterite", "sandy", "loamy", "clay"]
IRRIGATION = ["none", "limited", "canal", "borewell", "drip"]
IRRIGATION_CAPACITY_MM = {"none": 0, "limited": 200, "canal": 450, "borewell": 550, "drip": 500}
IRRIGATION_EFFICIENCY = {"none": 1.0, "limited": 1.0, "canal": 0.95, "borewell": 1.0, "drip": 1.25}

# Fertiliser product prices, Rs/kg (subsidised MRP; EXTERNAL_DATA but check local rate)
FERTILISER = {
    "urea": {"N": 0.46, "P": 0.0, "K": 0.0, "price_per_kg": 266.5 / 45, "bag_kg": 45},
    "dap": {"N": 0.18, "P": 0.46, "K": 0.0, "price_per_kg": 1350 / 50, "bag_kg": 50},
    "mop": {"N": 0.0, "P": 0.0, "K": 0.60, "price_per_kg": 1700 / 50, "bag_kg": 50},
}
FERTILISER_SRC = "Subsidised MRP: Urea Rs 266.50/45 kg, DAP Rs 1350/50 kg, MOP ~Rs 1700/50 kg (varies by company/state)"

# Soil Health Card fertility classes, available nutrient kg/ha (N: alkaline KMnO4, P: Olsen, K: NH4OAc)
SOIL_TEST_CLASSES = {"N": (280, 560), "P": (10, 25), "K": (110, 280)}

# Split of the A2+FL cost into heads when only a total is known (ASSUMPTION, typical CACP cost structure).
# Fertiliser is NOT here - it is computed from the fertiliser plan.
COST_SHARES = {"labour": 0.35, "machinery": 0.18, "seeds": 0.10, "pesticide": 0.06, "irrigation": 0.07, "other": 0.10}
FERTILISER_SHARE_OF_A2FL = 0.14

HA_PER_ACRE = 0.4047
